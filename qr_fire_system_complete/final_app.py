#!/usr/bin/env python3
"""
QR 위치 관리 시스템 + 화재정보 기반 피난경로 안내 시스템
- 사용자: QR 스캔 시 위치 확인 + 관리자 전화/문자 전송
- 관리자: 화재정보 입력, 임시 최적 피난경로 생성, 경로 시각화
- SMS 기능은 추후 업데이트 예정
"""

import os
import re
import base64
import qrcode
import pandas as pd
import logging
import random
import json
from io import BytesIO
from datetime import datetime, timezone, timedelta
from typing import List, Dict, Optional
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify, send_file
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from sqlalchemy import text

# 로깅 설정
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# 한국 시간대 (KST = UTC+9)
KST = timezone(timedelta(hours=9))

def get_kst_now():
    """한국 시간(KST) 반환"""
    return datetime.now(KST)


# Flask 앱 초기화
app = Flask(__name__)
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'your-secret-key-here')

# 세션 보안 설정
app.config['SESSION_COOKIE_SECURE'] = (os.environ.get('SESSION_COOKIE_SECURE','0') == '1')  # 로컬 HTTP 개발이면 0 권장
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(hours=2)
app.config['WTF_CSRF_ENABLED'] = False

# 데이터베이스 설정 - dbuilder 서버 사용
if 'DATABASE_URL' in os.environ:
    database_url = os.environ['DATABASE_URL']
    if database_url.startswith('postgres://'):
        database_url = database_url.replace('postgres://', 'postgresql://', 1)
    app.config['SQLALCHEMY_DATABASE_URI'] = database_url
else:
    # 로컬 테스트용 - dbuilder 서버 URL 사용
    app.config['SQLALCHEMY_DATABASE_URI'] = os.environ.get(
        'DBUILDER_DATABASE_URL',
        'sqlite:///qr_locations.db'  # fallback
    )

app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# 파일 업로드 설정
UPLOAD_FOLDER = os.path.join(os.path.dirname(__file__), 'static', 'floorplans')
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp'}
MAX_FILE_SIZE = 10 * 1024 * 1024  # 10MB

# 업로드 폴더 생성
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = MAX_FILE_SIZE

db = SQLAlchemy(app)

# Flask-Limiter 초기화
limiter = Limiter(
    app=app,
    key_func=get_remote_address,
    default_limits=["200 per day", "50 per hour"],
    storage_uri="memory://",
)

# Flask-Login 초기화
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'
login_manager.login_message = '이 페이지에 접근하려면 로그인이 필요합니다.'

# Jinja2 템플릿 필터
@app.template_filter('tokst')
def to_kst_filter(dt):
    """UTC datetime을 KST로 변환"""
    if dt is None:
        return ''
    if dt.tzinfo is not None:
        return dt.astimezone(KST)
    return dt.replace(tzinfo=timezone.utc).astimezone(KST)

@app.template_filter('strftime')
def strftime_filter(dt, format_string):
    """datetime을 지정된 형식으로 포맷"""
    if dt is None:
        return ''
    return dt.strftime(format_string)


# ==================== 데이터베이스 모델 ====================

class User(UserMixin, db.Model):
    """관리자 사용자 모델"""
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    email = db.Column(db.String(120))
    phone = db.Column(db.String(20))  # 관리자 전화번호
    role = db.Column(db.String(20), default='viewer')
    created_at = db.Column(db.DateTime, default=get_kst_now)
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
    
    def has_permission(self, permission):
        permissions = {
            'admin': ['view', 'create', 'edit', 'delete'],
            'editor': ['view', 'create', 'edit'],
            'viewer': ['view']
        }
        return permission in permissions.get(self.role, [])


class Building(db.Model):
    """건물 정보 모델"""
    __tablename__ = 'buildings'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    address = db.Column(db.String(500))
    description = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=get_kst_now)
    
    locations = db.relationship('Location', backref='building', lazy=True, cascade='all, delete-orphan')
    fire_infos = db.relationship('FireInfo', backref='building', lazy=True, cascade='all, delete-orphan')
    
    def __repr__(self):
        return f'<Building {self.name}>'


class Location(db.Model):
    """위치 정보 모델"""
    __tablename__ = 'locations'

    id = db.Column(db.Integer, primary_key=True)
    building_id = db.Column(db.Integer, db.ForeignKey('buildings.id'), nullable=False)
    floor_number = db.Column(db.String(10), nullable=False)
    place_name = db.Column(db.String(200), nullable=False)
    place_description = db.Column(db.Text)
    latitude = db.Column(db.Float)
    longitude = db.Column(db.Float)

    # --- 평면도(실내지도) 좌표: 상가/건물 평면도 기반 피난경로용 (선택)
    plan_x = db.Column(db.Float)          # 평면도 X (px 또는 정규화)
    plan_y = db.Column(db.Float)          # 평면도 Y
    plan_floor = db.Column(db.String(10)) # 평면도 층(없으면 floor_number 사용)

    qr_code = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=get_kst_now)

    scan_logs = db.relationship('ScanLog', backref='location', lazy=True)

    def __repr__(self):
        return f'<Location {self.place_name}>'



class ScanLog(db.Model):
    """QR 스캔 로그 모델"""
    __tablename__ = 'scan_logs'
    
    id = db.Column(db.Integer, primary_key=True)
    location_id = db.Column(db.Integer, db.ForeignKey('locations.id'), nullable=False)
    scan_time = db.Column(db.DateTime, default=get_kst_now, nullable=False)
    ip_address = db.Column(db.String(45))
    user_agent = db.Column(db.String(500))
    consent_given = db.Column(db.Boolean, default=False)
    latitude = db.Column(db.Float)
    longitude = db.Column(db.Float)
    
    def __repr__(self):
        return f'<ScanLog {self.id} - Location {self.location_id}>'


class LiveLocation(db.Model):
    """실시간 위치 추적 모델"""
    __tablename__ = 'live_locations'
    
    id = db.Column(db.Integer, primary_key=True)
    session_id = db.Column(db.String(100), unique=True, nullable=False)
    location_id = db.Column(db.Integer, db.ForeignKey('locations.id'))
    latitude = db.Column(db.Float)
    longitude = db.Column(db.Float)
    last_updated = db.Column(db.DateTime, default=get_kst_now, onupdate=get_kst_now)
    
    def __repr__(self):
        return f'<LiveLocation {self.session_id}>'


class FireInfo(db.Model):
    """화재 정보 모델"""
    __tablename__ = 'fire_info'
    
    id = db.Column(db.Integer, primary_key=True)
    building_id = db.Column(db.Integer, db.ForeignKey('buildings.id'), nullable=False)
    location_id = db.Column(db.Integer, db.ForeignKey('locations.id'))  # 화재 발생 위치
    temperature = db.Column(db.Float, nullable=False)  # 온도 (°C)
    co2_concentration = db.Column(db.Float, nullable=False)  # CO2 농도 (ppm)
    visibility = db.Column(db.Float, nullable=False)  # 가시거리 (m)
    severity = db.Column(db.String(20))  # 위험도: low, medium, high, critical
    reported_at = db.Column(db.DateTime, default=get_kst_now)
    reported_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    is_active = db.Column(db.Boolean, default=True)  # 현재 진행 중인 화재인지
    
    evacuation_routes = db.relationship('EvacuationRoute', backref='fire_info', lazy=True)
    
    def calculate_severity(self):
        """화재 위험도 자동 계산"""
        score = 0
        
        # 온도 점수 (최대 40점)
        if self.temperature >= 600:
            score += 40
        elif self.temperature >= 400:
            score += 30
        elif self.temperature >= 200:
            score += 20
        else:
            score += 10
        
        # CO2 농도 점수 (최대 30점)
        if self.co2_concentration >= 5000:
            score += 30
        elif self.co2_concentration >= 3000:
            score += 20
        elif self.co2_concentration >= 1000:
            score += 10
        else:
            score += 5
        
        # 가시거리 점수 (최대 30점, 낮을수록 위험)
        if self.visibility <= 2:
            score += 30
        elif self.visibility <= 5:
            score += 20
        elif self.visibility <= 10:
            score += 10
        else:
            score += 5
        
        # 위험도 결정
        if score >= 80:
            return 'critical'
        elif score >= 60:
            return 'high'
        elif score >= 40:
            return 'medium'
        else:
            return 'low'
    
    def __repr__(self):
        return f'<FireInfo {self.id} - {self.severity}>'


class EvacuationRoute(db.Model):
    """피난 경로 모델"""
    __tablename__ = 'evacuation_routes'
    
    id = db.Column(db.Integer, primary_key=True)
    fire_info_id = db.Column(db.Integer, db.ForeignKey('fire_info.id'), nullable=False)
    start_location_id = db.Column(db.Integer, db.ForeignKey('locations.id'), nullable=False)
    route_data = db.Column(db.Text, nullable=False)  # JSON 형태의 경로 데이터
    estimated_time = db.Column(db.Integer)  # 예상 소요 시간 (초)
    safety_score = db.Column(db.Float)  # 안전도 점수 (0-100)
    created_at = db.Column(db.DateTime, default=get_kst_now)
    
    def get_route_waypoints(self):
        """경로 데이터를 파싱하여 웨이포인트 리스트 반환"""
        try:
            return json.loads(self.route_data)
        except:
            return []
    
    def set_route_waypoints(self, waypoints: List[Dict]):
        """웨이포인트 리스트를 JSON으로 저장"""
        self.route_data = json.dumps(waypoints, ensure_ascii=False)
    
    def __repr__(self):
        return f'<EvacuationRoute {self.id}>'


# ==================== Flask-Login 설정 ====================

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


# ==================== 유틸리티 함수 ====================

def generate_qr_code_base64(data: str) -> str:
    """QR 코드를 생성하고 base64 문자열로 반환"""
    try:
        qr = qrcode.QRCode(version=1, box_size=10, border=5)
        qr.add_data(data)
        qr.make(fit=True)
        img = qr.make_image(fill_color="black", back_color="white")
        buffered = BytesIO()
        img.save(buffered, format="PNG")
        img_str = base64.b64encode(buffered.getvalue()).decode()
        return f"data:image/png;base64,{img_str}"
    except Exception as e:
        logger.error(f"QR 코드 생성 실패: {e}")
        return None


def generate_qr_code_image(data: str) -> BytesIO:
    """QR 코드를 생성하고 이미지 스트림으로 반환"""
    try:
        qr = qrcode.QRCode(version=1, box_size=10, border=5)
        qr.add_data(data)
        qr.make(fit=True)
        img = qr.make_image(fill_color="black", back_color="white")
        buffered = BytesIO()
        img.save(buffered, format="PNG")
        buffered.seek(0)
        return buffered
    except Exception as e:
        logger.error(f"QR 코드 이미지 생성 실패: {e}")
        return None


def log_admin_action(action: str, details: str = None):
    """관리자 액션 로깅"""
    user_id = current_user.id if current_user.is_authenticated else None
    username = current_user.username if current_user.is_authenticated else 'Anonymous'
    logger.info(f"Admin Action - User: {username} (ID: {user_id}), Action: {action}, Details: {details}")


def check_permission(permission: str):
    """권한 확인 데코레이터"""
    def decorator(f):
        @login_required
        def decorated_function(*args, **kwargs):
            if not current_user.has_permission(permission):
                flash('이 작업을 수행할 권한이 없습니다.', 'danger')
                return redirect(url_for('admin_dashboard'))
            return f(*args, **kwargs)
        decorated_function.__name__ = f.__name__
        return decorated_function
    return decorator


def allowed_file(filename: str) -> bool:
    """파일 확장자 검증"""
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


def get_floorplan_filename(building_id: int, floor: str) -> str:
    """평면도 파일명 생성"""
    floor_key = floor.replace(' ', '').replace('/', '_')
    return f"building_{building_id}_{floor_key}"


def list_floorplans_for_building(building_id: int) -> Dict:
    """건물의 모든 평면도 파일 목록 조회"""
    floorplans = {}
    try:
        if not os.path.exists(app.config['UPLOAD_FOLDER']):
            return floorplans
        
        for filename in os.listdir(app.config['UPLOAD_FOLDER']):
            if filename.startswith(f"building_{building_id}_"):
                # building_1_1.png -> floor = "1"
                parts = filename.rsplit('.', 1)[0].split('_', 2)
                if len(parts) >= 3:
                    floor_info = parts[2]
                    file_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
                    file_size = os.path.getsize(file_path)
                    mod_time = os.path.getmtime(file_path)
                    floorplans[floor_info] = {
                        'filename': filename,
                        'size': file_size,
                        'size_mb': f"{file_size / (1024*1024):.2f}",
                        'modified': datetime.fromtimestamp(mod_time, tz=KST).strftime('%Y-%m-%d %H:%M:%S')
                    }
    except Exception as e:
        logger.error(f"평면도 목록 조회 실패: {e}")
    
    return floorplans


# ==================== 피난 경로 생성 알고리즘 ====================

def generate_evacuation_route(start_location: Location, fire_info: FireInfo) -> Dict:
    """
    임시 최적 피난 경로 생성 (데모용)
    추후 실제 최적화 알고리즘으로 교체 가능
    """
    try:
        # 화재 위치 정보
        fire_location = Location.query.get(fire_info.location_id) if fire_info.location_id else None
        
        # 임시 경로 생성 로직
        waypoints = []
        
        # 1. 시작점
        waypoints.append({
            'type': 'start',
            'location_id': start_location.id,
            'name': start_location.place_name,
            'floor': start_location.floor_number,
            'lat': start_location.latitude,
            'lng': start_location.longitude,
            'plan_x': getattr(start_location, 'plan_x', None),
            'plan_y': getattr(start_location, 'plan_y', None),
            'instruction': f'{start_location.place_name}에서 출발합니다.'
        })
        
        # 2. 화재 회피 경로 (임시)
        if fire_location:
            # 화재 위치와 반대 방향으로 이동
            avoid_instruction = f'{fire_location.place_name} 방향을 피해 이동하세요.'
        else:
            avoid_instruction = '안전한 경로로 이동합니다.'
        
        # 3. 중간 경로점 (임시로 같은 건물 내 다른 위치들 활용)
        building_locations = Location.query.filter_by(building_id=start_location.building_id).all()
        safe_locations = [loc for loc in building_locations 
                         if loc.id != start_location.id 
                         and (not fire_location or loc.id != fire_location.id)]
        
        # 층수가 낮은 순으로 정렬 (1층으로 내려가는 경로)
        safe_locations.sort(key=lambda x: _floor_to_number(x.floor_number))
        
        # 최대 3개의 중간 지점 선택
        intermediate_points = safe_locations[:3] if len(safe_locations) >= 3 else safe_locations
        
        for idx, loc in enumerate(intermediate_points):
            waypoints.append({
                'type': 'waypoint',
                'location_id': loc.id,
                'name': loc.place_name,
                'floor': loc.floor_number,
                'lat': loc.latitude,
                'lng': loc.longitude,
                'plan_x': getattr(loc, 'plan_x', None),
                'plan_y': getattr(loc, 'plan_y', None),
                'instruction': f'{loc.floor_number} {loc.place_name}을(를) 경유하세요.'
            })
        
        # 4. 출구/안전지대
        waypoints.append({
            'type': 'exit',
            'name': '비상구 / 안전지대',
            'floor': '1층',
            'lat': start_location.latitude + 0.001 if start_location.latitude else None,
            'lng': start_location.longitude + 0.001 if start_location.longitude else None,
            'plan_x': (getattr(start_location,'plan_x', None) + 80) if getattr(start_location,'plan_x', None) is not None else None,
            'plan_y': (getattr(start_location,'plan_y', None) + 0) if getattr(start_location,'plan_y', None) is not None else None,
            'instruction': '비상구를 통해 건물 밖으로 대피하세요.'
        })
        
        # 안전도 점수 계산 (화재 위험도에 따라)
        severity_scores = {'low': 85, 'medium': 70, 'high': 50, 'critical': 30}
        base_safety = severity_scores.get(fire_info.severity, 60)
        
        # 경로 길이에 따른 보정
        route_length = len(waypoints)
        safety_score = base_safety - (route_length * 2)
        safety_score = max(20, min(100, safety_score))  # 20-100 범위로 제한
        
        # 예상 소요 시간 계산 (웨이포인트당 30초 가정)
        estimated_time = route_length * 30
        
        return {
            'waypoints': waypoints,
            'safety_score': safety_score,
            'estimated_time': estimated_time,
            'fire_severity': fire_info.severity
        }
    
    except Exception as e:
        logger.error(f"피난 경로 생성 실패: {e}")
        return None


def _floor_to_number(floor_str: str) -> int:
    """층수 문자열을 숫자로 변환 (정렬용)"""
    try:
        # "1층", "2F", "B1" 등 다양한 형식 처리
        if 'B' in floor_str or 'b' in floor_str:
            return -int(''.join(filter(str.isdigit, floor_str)))
        else:
            return int(''.join(filter(str.isdigit, floor_str)))
    except:
        return 999  # 파싱 실패 시 가장def _safe_floor_key(floor_str: str) -> str:
    """평면도 파일명에 쓸 수 있도록 층 문자열을 정리"""
    if floor_str is None:
        return "unknown"
    s = str(floor_str).strip()
    # 공백 제거 + 파일명에 위험한 문자 제거
    s = s.replace(" ", "")
    s = re.sub(r"[^0-9A-Za-z가-힣_-]", "", s)
    return s or "unknown"


def _render_evacuation(route_obj, start_loc, fire_obj, wps, score, est, mode: str):
    """피난 경로 페이지 렌더링 (평면도 모드 지원)"""
    # 평면도 URL 자동 추정(파일이 있으면 사용)
    floorplan_url = None
    # plan_floor 우선, 없으면 floor_number
    floor_key = _safe_floor_key(getattr(start_loc, 'plan_floor', None) or getattr(start_loc, 'floor_number', None))
    candidate = os.path.join(app.static_folder, 'floorplans', f'building_{start_loc.building_id}_{floor_key}.png')
    if os.path.exists(candidate):
        floorplan_url = url_for('static', filename=f'floorplans/building_{start_loc.building_id}_{floor_key}.png')

    # 평면도에 그릴 수 있는지(좌표가 충분한지)
    has_plan_points = False
    try:
        pts = [p for p in (wps or []) if (p.get('plan_x') is not None and p.get('plan_y') is not None)]
        has_plan_points = len(pts) >= 2
    except Exception:
        has_plan_points = False

    # mode=floorplan 요청이지만 평면도 파일/좌표가 부족하면 지도(map)로 fallback
    view_mode = mode
    if mode == 'floorplan' and (not floorplan_url or not has_plan_points):
        view_mode = 'map'

    return render_template(
        'evacuation_route_final.html',
        route=route_obj,
        start_location=start_loc,
        fire_info=fire_obj,
        waypoints=wps,
        safety_score=score,
        estimated_time=est,
        floorplan_url=floorplan_url,
        view_mode=view_mode,
        has_plan_points=has_plan_points
    )

 #높은 층으로


# ==================== 라우트 ====================

@app.route('/')
def index():
    """메인 페이지"""
    buildings = Building.query.all()
    total_locations = Location.query.count()
    total_scans = ScanLog.query.count()
    active_fires = FireInfo.query.filter_by(is_active=True).count()
    
    return render_template('test_page.html',
                         buildings=buildings,
                         total_locations=total_locations,
                         total_scans=total_scans,
                         active_fires=active_fires)


@app.route('/test_page')
def test_page():
    """테스트 페이지"""
    return render_template('test_page.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    """로그인"""
    if current_user.is_authenticated:
        return redirect(url_for('admin_dashboard'))
    
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        user = User.query.filter_by(username=username).first()
        
        if user and user.check_password(password):
            login_user(user)
            next_page = request.args.get('next')
            log_admin_action('login', f'User {username} logged in')
            return redirect(next_page or url_for('admin_dashboard'))
        else:
            flash('아이디 또는 비밀번호가 올바르지 않습니다.', 'danger')
    
    return render_template('login.html')


@app.route('/logout')
@login_required
def logout():
    """로그아웃"""
    log_admin_action('logout', f'User {current_user.username} logged out')
    logout_user()
    return redirect(url_for('index'))


@app.route('/admin')
@login_required
def admin_dashboard():
    """관리자 대시보드"""
    stats = {
        'buildings': Building.query.count(),
        'locations': Location.query.count(),
        'users': User.query.count(),
        'scans': ScanLog.query.count(),
        'active_fires': FireInfo.query.filter_by(is_active=True).count()
    }
    
    recent_scans = ScanLog.query.order_by(ScanLog.scan_time.desc()).limit(10).all()
    recent_fires = FireInfo.query.filter_by(is_active=True).order_by(FireInfo.reported_at.desc()).limit(5).all()
    
    return render_template('admin/dashboard.html', 
                         stats=stats, 
                         recent_scans=recent_scans,
                         recent_fires=recent_fires)


# ==================== 건물 관리 ====================

@app.route('/admin/buildings')
@login_required
def admin_buildings():
    """건물 목록"""
    buildings = Building.query.all()
    return render_template('admin/buildings.html', buildings=buildings)


@app.route('/admin/buildings/create', methods=['GET', 'POST'])
@check_permission('create')
def create_building():
    """건물 생성"""
    if request.method == 'POST':
        name = request.form.get('name')
        address = request.form.get('address')
        description = request.form.get('description')
        
        building = Building(name=name, address=address, description=description)
        db.session.add(building)
        db.session.commit()
        
        log_admin_action('create_building', f'Created building: {name}')
        flash('건물이 성공적으로 생성되었습니다.', 'success')
        return redirect(url_for('admin_buildings'))
    
    return render_template('admin/building_form.html')


@app.route('/admin/buildings/<int:id>/edit', methods=['GET', 'POST'])
@check_permission('edit')
def edit_building(id):
    """건물 수정"""
    building = Building.query.get_or_404(id)
    
    if request.method == 'POST':
        building.name = request.form.get('name')
        building.address = request.form.get('address')
        building.description = request.form.get('description')
        db.session.commit()
        
        log_admin_action('edit_building', f'Edited building: {building.name}')
        flash('건물 정보가 업데이트되었습니다.', 'success')
        return redirect(url_for('admin_buildings'))
    
    return render_template('admin/building_form.html', building=building)


@app.route('/admin/buildings/<int:id>/delete', methods=['POST'])
@check_permission('delete')
def delete_building(id):
    """건물 삭제"""
    building = Building.query.get_or_404(id)
    name = building.name
    db.session.delete(building)
    db.session.commit()
    
    log_admin_action('delete_building', f'Deleted building: {name}')
    flash('건물이 삭제되었습니다.', 'success')
    return redirect(url_for('admin_buildings'))


# ==================== 평면도 관리 ====================

@app.route('/admin/floorplans')
@login_required
def admin_floorplans():
    """평면도 관리 페이지"""
    building_id = request.args.get('building_id', type=int)
    
    buildings = Building.query.all()
    selected_building = None
    floorplans = {}
    
    if building_id:
        selected_building = Building.query.get(building_id)
        if selected_building:
            floorplans = list_floorplans_for_building(building_id)
            # 건물의 모든 층 정보도 함께 표시
            locations = Location.query.filter_by(building_id=building_id).all()
            floors_in_db = set(loc.floor_number for loc in locations)
        else:
            floors_in_db = set()
    else:
        floors_in_db = set()
    
    return render_template('admin/floorplans.html',
                         buildings=buildings,
                         selected_building=selected_building,
                         floorplans=floorplans,
                         floors_in_db=sorted(floors_in_db, key=lambda x: _floor_to_number(x)))


@app.route('/admin/floorplans/upload', methods=['POST'])
@check_permission('create')
def upload_floorplan():
    """평면도 이미지 업로드"""
    try:
        building_id = request.form.get('building_id', type=int)
        floor = request.form.get('floor', '').strip()
        
        if not building_id or not floor:
            return jsonify({'success': False, 'error': '건물과 층 정보가 필요합니다.'}), 400
        
        # 건물 확인
        building = Building.query.get(building_id)
        if not building:
            return jsonify({'success': False, 'error': '해당 건물이 없습니다.'}), 404
        
        # 파일 확인
        if 'file' not in request.files:
            return jsonify({'success': False, 'error': '파일이 선택되지 않았습니다.'}), 400
        
        file = request.files['file']
        if file.filename == '':
            return jsonify({'success': False, 'error': '파일이 선택되지 않았습니다.'}), 400
        
        if not allowed_file(file.filename):
            return jsonify({'success': False, 'error': f'허용된 형식: {", ".join(ALLOWED_EXTENSIONS)}'}), 400
        
        # 파일 크기 확인
        file.seek(0, os.SEEK_END)
        file_size = file.tell()
        file.seek(0)
        
        if file_size > MAX_FILE_SIZE:
            return jsonify({'success': False, 'error': f'파일 크기는 {MAX_FILE_SIZE / (1024*1024):.0f}MB 이하여야 합니다.'}), 400
        
        # 기존 파일 삭제
        base_name = get_floorplan_filename(building_id, floor)
        for filename in os.listdir(app.config['UPLOAD_FOLDER']):
            if filename.startswith(base_name):
                try:
                    os.remove(os.path.join(app.config['UPLOAD_FOLDER'], filename))
                except Exception as e:
                    logger.error(f"기존 파일 삭제 실패: {e}")
        
        # 새 파일 저장
        ext = file.filename.rsplit('.', 1)[1].lower()
        saved_filename = f"{base_name}.{ext}"
        file_path = os.path.join(app.config['UPLOAD_FOLDER'], saved_filename)
        
        file.save(file_path)
        
        log_admin_action('upload_floorplan', f'Uploaded floorplan: {building.name} - {floor}')
        
        return jsonify({
            'success': True,
            'message': f'{building.name} {floor} 평면도가 업로드되었습니다.',
            'filename': saved_filename
        })
    
    except Exception as e:
        logger.error(f"평면도 업로드 실패: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/admin/floorplans/delete', methods=['POST'])
@check_permission('delete')
def delete_floorplan():
    """평면도 파일 삭제"""
    try:
        building_id = request.form.get('building_id', type=int)
        floor = request.form.get('floor', '').strip()
        filename = request.form.get('filename', '').strip()
        
        if not building_id or not floor or not filename:
            return jsonify({'success': False, 'error': '필수 정보가 없습니다.'}), 400
        
        building = Building.query.get(building_id)
        if not building:
            return jsonify({'success': False, 'error': '해당 건물이 없습니다.'}), 404
        
        file_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        
        # 경로 검증 (보안)
        if not os.path.abspath(file_path).startswith(os.path.abspath(app.config['UPLOAD_FOLDER'])):
            return jsonify({'success': False, 'error': '유효하지 않은 파일입니다.'}), 400
        
        if os.path.exists(file_path):
            os.remove(file_path)
            log_admin_action('delete_floorplan', f'Deleted floorplan: {building.name} - {floor}')
            return jsonify({'success': True, 'message': '평면도 파일이 삭제되었습니다.'})
        else:
            return jsonify({'success': False, 'error': '파일을 찾을 수 없습니다.'}), 404
    
    except Exception as e:
        logger.error(f"평면도 삭제 실패: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


# ==================== 위치 관리 ====================

@app.route('/admin/locations')
@login_required
def admin_locations():
    """위치 목록"""
    building_id = request.args.get('building_id', type=int)
    
    if building_id:
        locations = Location.query.filter_by(building_id=building_id).all()
        building = Building.query.get(building_id)
    else:
        locations = Location.query.all()
        building = None
    
    buildings = Building.query.all()
    return render_template('admin/locations.html', 
                         locations=locations, 
                         buildings=buildings,
                         selected_building=building)


@app.route('/admin/locations/create', methods=['GET', 'POST'])
@check_permission('create')
def create_location():
    """위치 생성"""
    if request.method == 'POST':
        building_id = request.form.get('building_id', type=int)
        floor_number = request.form.get('floor_number')
        place_name = request.form.get('place_name')
        place_description = request.form.get('place_description')
        latitude = request.form.get('latitude', type=float)
        longitude = request.form.get('longitude', type=float)
        
        location = Location(
            building_id=building_id,
            floor_number=floor_number,
            place_name=place_name,
            place_description=place_description,
            latitude=latitude,
            longitude=longitude
        )
        db.session.add(location)
        db.session.commit()
        
        # QR 코드 생성
        qr_url = url_for('scan_location', location_id=location.id, _external=True)
        location.qr_code = generate_qr_code_base64(qr_url)
        db.session.commit()
        
        log_admin_action('create_location', f'Created location: {place_name}')
        flash('위치가 성공적으로 생성되었습니다.', 'success')
        return redirect(url_for('admin_locations'))
    
    buildings = Building.query.all()
    return render_template('admin/location_form.html', buildings=buildings)


@app.route('/admin/locations/<int:id>/edit', methods=['GET', 'POST'])
@check_permission('edit')
def edit_location(id):
    """위치 수정"""
    location = Location.query.get_or_404(id)
    
    if request.method == 'POST':
        location.building_id = request.form.get('building_id', type=int)
        location.floor_number = request.form.get('floor_number')
        location.place_name = request.form.get('place_name')
        location.place_description = request.form.get('place_description')
        location.latitude = request.form.get('latitude', type=float)
        location.longitude = request.form.get('longitude', type=float)
        db.session.commit()
        
        log_admin_action('edit_location', f'Edited location: {location.place_name}')
        flash('위치 정보가 업데이트되었습니다.', 'success')
        return redirect(url_for('admin_locations'))
    
    buildings = Building.query.all()
    return render_template('admin/location_form.html', location=location, buildings=buildings)


@app.route('/admin/locations/<int:id>/delete', methods=['POST'])
@check_permission('delete')
def delete_location(id):
    """위치 삭제"""
    location = Location.query.get_or_404(id)
    name = location.place_name
    db.session.delete(location)
    db.session.commit()
    
    log_admin_action('delete_location', f'Deleted location: {name}')
    flash('위치가 삭제되었습니다.', 'success')
    return redirect(url_for('admin_locations'))


# ==================== QR 코드 관리 ====================

@app.route('/admin/qr-codes')
@login_required
def admin_qr_codes():
    """QR 코드 관리 페이지"""
    building_id = request.args.get('building_id', type=int)
    
    if building_id:
        locations = Location.query.filter_by(building_id=building_id).all()
        building = Building.query.get(building_id)
    else:
        locations = Location.query.all()
        building = None
    
    buildings = Building.query.all()
    return render_template('admin/qr_codes.html',
                         locations=locations,
                         buildings=buildings,
                         selected_building=building)


@app.route('/admin/qr-codes/export-all')
@login_required
def export_all_qr_codes():
    """모든 QR 코드를 ZIP 파일로 다운로드"""
    import zipfile
    from io import BytesIO
    
    locations = Location.query.all()
    
    # ZIP 파일 생성
    zip_buffer = BytesIO()
    with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zip_file:
        # 각 위치의 QR 코드 추가
        for location in locations:
            if location.qr_code:
                # base64 QR 코드 이미지 디코딩
                qr_data = location.qr_code.split(',')[1]
                qr_bytes = base64.b64decode(qr_data)
                
                # 파일명: "건물명_층_위치명.png"
                filename = f"{location.building.name}_{location.floor_number}_{location.place_name}.png"
                filename = filename.replace('/', '_').replace('\\', '_')
                
                zip_file.writestr(filename, qr_bytes)
        
        # 인덱스 파일 생성
        index_content = "QR 코드 목록\n\n"
        for location in locations:
            index_content += f"{location.building.name} - {location.floor_number} - {location.place_name}\n"
        
        zip_file.writestr('index.txt', index_content.encode('utf-8'))
    
    zip_buffer.seek(0)
    log_admin_action('export_qr_codes', f'Exported {len(locations)} QR codes')
    
    return send_file(
        zip_buffer,
        mimetype='application/zip',
        as_attachment=True,
        download_name='qr_codes.zip'
    )


# ==================== 화재 정보 관리 ====================

@app.route('/admin/fire-info')
@login_required
def admin_fire_info():
    """화재 정보 목록"""
    fire_infos = FireInfo.query.order_by(FireInfo.reported_at.desc()).all()
    return render_template('admin/fire_info_list.html', fire_infos=fire_infos)


@app.route('/admin/fire-info/create', methods=['GET', 'POST'])
@check_permission('edit')
def create_fire_info():
    if request.method == 'POST':
        building_id = request.form.get('building_id', type=int)
        location_id = request.form.get('location_id', type=int)

        temperature = request.form.get('temperature', type=float)
        co2 = request.form.get('co2_concentration', type=float)
        visibility = request.form.get('visibility', type=float)

        if not building_id:
            flash('건물을 선택하세요.', 'danger')
            return redirect(url_for('create_fire_info'))

        # 같은 건물의 기존 활성 화재 비활성화
        FireInfo.query.filter_by(building_id=building_id, is_active=True).update({"is_active": False})

        fire_info = FireInfo(
            building_id=building_id,
            location_id=location_id,
            temperature=temperature,
            co2_concentration=co2,
            visibility=visibility,
            is_active=True,
            reported_at=get_kst_now(),
        )

        # 위험도 자동 계산(메서드가 있으면 사용)
        try:
            fire_info.severity = fire_info.calculate_severity()
        except Exception:
            # calculate_severity가 없거나 실패해도 저장은 되게
            pass

        db.session.add(fire_info)
        db.session.commit()

        # 로그 함수가 (action, description) 시그니처라고 가정
        try:
            log_admin_action(
                'create_fire_info',
                f'Reported fire at building {building_id}, severity: {getattr(fire_info, "severity", None)}'
            )
        except Exception:
            pass

        flash(f'화재 정보가 등록되었습니다. (위험도: {getattr(fire_info, "severity", "N/A")})', 'warning')
        return redirect(url_for('admin_fire_info'))

    # GET
    buildings = Building.query.all()
    return render_template('admin/fire_info_form.html', buildings=buildings)


@app.route('/admin/fire-info/<int:id>/deactivate', methods=['POST'])
@check_permission('edit')
def deactivate_fire_info(id):
    """화재 정보 비활성화"""
    fire_info = FireInfo.query.get_or_404(id)
    fire_info.is_active = False
    db.session.commit()
    log_admin_action('deactivate_fire', f'Deactivated fire info {id}')
    flash('화재 정보가 비활성화되었습니다.', 'success')
    return redirect(url_for('admin_fire_info'))


@app.route('/api/locations-by-building/<int:building_id>')
@login_required
def get_locations_by_building(building_id):
    """건물별 위치 목록 조회 (AJAX)"""
    locations = Location.query.filter_by(building_id=building_id).all()
    return jsonify([{
        'id': loc.id,
        'name': f'{loc.floor_number} - {loc.place_name}',
        'floor': loc.floor_number,
        'latitude': loc.latitude,
        'longitude': loc.longitude
    } for loc in locations])


# ==================== 피난 경로 관리 ====================

@app.route('/evacuation-route')
def view_evacuation_route():
    """피난 경로 조회 페이지 (화재 변경 즉시 반영 + 평면도 모드 지원)

    정책:
    - 기본은 '항상 최신 화재 기준으로 새 경로 생성' (기존 route 재사용 방지)
    - route_id가 전달되어도 allow_reuse=1 인 경우에만 그대로 조회
      (그 외에는 route_id를 '시작위치 힌트'로만 사용하고 최신 활성 화재로 재계산)
    - mode=floorplan이면 평면도(실내) 표현을 우선 시도하고, 평면도 파일/좌표가 부족하면 지도(map)로 자동 fallback
    """
    route_id = request.args.get('route_id', type=int)
    location_id = request.args.get('location_id', type=int)
    fire_id = request.args.get('fire_id', type=int)
    mode = request.args.get('mode', default='map', type=str)
    allow_reuse = request.args.get('allow_reuse', default=0, type=int)

    route = None
    start_location = None
    fire_info = None

    # 0) route_id가 왔을 때
    if route_id and not location_id:
        route = EvacuationRoute.query.get_or_404(route_id)
        start_location = Location.query.get_or_404(route.start_location_id)

        if allow_reuse == 1:
            # 명시적으로 과거 경로를 그대로 보고 싶을 때
            fire_info = route.fire_info
            waypoints = route.get_route_waypoints()
            safety_score = route.safety_score
            estimated_time = route.estimated_time
            return _render_evacuation(route, start_location, fire_info, waypoints, safety_score, estimated_time, mode)

        # allow_reuse가 아니면: route_id는 '시작위치 힌트'로만 사용 → 최신 화재로 재계산
        location_id = start_location.id

    # 1) start_location 결정
    if location_id:
        start_location = Location.query.get_or_404(location_id)
    else:
        flash('잘못된 요청입니다. location_id(또는 route_id)가 필요합니다.', 'error')
        return redirect(url_for('index'))

    # 2) fire_info 결정: fire_id 우선, 없으면 최신 활성 화재
    if fire_id:
        fire_info = FireInfo.query.get_or_404(fire_id)
    else:
        fire_info = (FireInfo.query
                     .filter_by(building_id=start_location.building_id, is_active=True)
                     .order_by(FireInfo.reported_at.desc(), FireInfo.id.desc())
                     .first())

    if not fire_info:
        flash('현재 활성화된 화재 정보가 없습니다. (관리자에서 화재 정보를 입력하세요)', 'warning')
        # 활성 화재가 없더라도 경로를 보여주고 싶다면 fire_info 없이 생성 로직을 만들 수 있지만,
        # 현재는 안전을 위해 스캔 화면으로 복귀합니다.
        return redirect(url_for('scan_location', location_id=start_location.id))

    # 3) 항상 '새 경로 생성' (기존 route 재사용 방지)
    route_data = generate_evacuation_route(start_location, fire_info)
    if not route_data:
        flash('피난 경로 생성에 실패했습니다.', 'error')
        return redirect(url_for('scan_location', location_id=start_location.id))

    waypoints = route_data['waypoints']
    safety_score = route_data['safety_score']
    estimated_time = route_data['estimated_time']

    new_route = EvacuationRoute(
        fire_info_id=fire_info.id,
        start_location_id=start_location.id,
        safety_score=safety_score,
        estimated_time=estimated_time
    )
    new_route.set_route_waypoints(waypoints)
    db.session.add(new_route)
    db.session.commit()

    return _render_evacuation(new_route, start_location, fire_info, waypoints, safety_score, estimated_time, mode)
@app.route('/scan/<int:location_id>')
@limiter.limit("30 per minute")
def scan_location(location_id):
    """QR 코드 스캔 처리 - 사용자 페이지"""
    location = Location.query.get_or_404(location_id)
    
    # 활성 화재 정보 조회
    active_fire = (FireInfo.query.filter_by(
        building_id=location.building_id,
        is_active=True
    ).order_by(FireInfo.reported_at.desc(), FireInfo.id.desc()).first())
    
    # 관리자 정보 조회
    admin_users = User.query.filter(User.role.in_(['admin', 'editor'])).all()
    
    return render_template('scan_final.html', 
                         location=location,
                         active_fire=active_fire,
                         admin_users=admin_users)


@app.route('/api/scan_log', methods=['POST'])
@limiter.limit("20 per minute")
def log_scan():
    """QR 스캔 로그 기록"""
    try:
        data = request.get_json()
        location_id = data.get('location_id')
        consent = data.get('consent', False)
        latitude = data.get('latitude')
        longitude = data.get('longitude')
        
        scan_log = ScanLog(
            location_id=location_id,
            ip_address=request.remote_addr,
            user_agent=request.headers.get('User-Agent'),
            consent_given=consent,
            latitude=latitude,
            longitude=longitude
        )
        
        db.session.add(scan_log)
        db.session.commit()
        
        return jsonify({'success': True, 'scan_id': scan_log.id})
    
    except Exception as e:
        logger.error(f"스캔 로그 기록 실패: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/live_location', methods=['POST'])
@limiter.limit("100 per minute")
def update_live_location():
    """실시간 위치 업데이트"""
    try:
        data = request.get_json()
        session_id = data.get('session_id')
        latitude = data.get('latitude')
        longitude = data.get('longitude')
        location_id = data.get('location_id')
        
        live_location = LiveLocation.query.filter_by(session_id=session_id).first()
        
        if live_location:
            live_location.latitude = latitude
            live_location.longitude = longitude
            live_location.location_id = location_id
            live_location.last_updated = get_kst_now()
        else:
            live_location = LiveLocation(
                session_id=session_id,
                latitude=latitude,
                longitude=longitude,
                location_id=location_id
            )
            db.session.add(live_location)
        
        db.session.commit()
        
        return jsonify({'success': True})
    
    except Exception as e:
        logger.error(f"실시간 위치 업데이트 실패: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


# ==================== API 엔드포인트 ====================

@app.route('/api/qr-code/<int:location_id>')
@login_required
def api_get_qr_code(location_id):
    """QR 코드 조회 API"""
    location = Location.query.get_or_404(location_id)
    return jsonify({
        'location_id': location.id,
        'qr_code': location.qr_code,
        'url': url_for('scan_location', location_id=location.id, _external=True)
    })


@app.route('/api/qr-code/<int:location_id>/download')
@login_required
def download_qr_code(location_id):
    """QR 코드 이미지 다운로드"""
    location = Location.query.get_or_404(location_id)
    qr_url = url_for('scan_location', location_id=location.id, _external=True)
    qr_image = generate_qr_code_image(qr_url)
    
    if qr_image:
        filename = f"{location.building.name}_{location.floor_number}_{location.place_name}.png"
        filename = filename.replace('/', '_').replace('\\', '_')
        
        return send_file(
            qr_image,
            mimetype='image/png',
            as_attachment=True,
            download_name=filename
        )
    else:
        flash('QR 코드 생성에 실패했습니다.', 'danger')
        return redirect(url_for('admin_qr_codes'))


@app.route('/api/upload-excel', methods=['POST'])
@check_permission('create')
def upload_excel():
    """엑셀 파일로 위치 일괄 등록"""
    try:
        if 'file' not in request.files:
            return jsonify({'success': False, 'error': '파일이 없습니다.'}), 400
        
        file = request.files['file']
        if file.filename == '':
            return jsonify({'success': False, 'error': '파일이 선택되지 않았습니다.'}), 400
        
        # 엑셀 파일 읽기
        df = pd.read_excel(file)
        
        required_columns = ['건물명', '층', '위치명']
        if not all(col in df.columns for col in required_columns):
            return jsonify({'success': False, 'error': '필수 컬럼이 없습니다.'}), 400
        
        created_count = 0
        
        for _, row in df.iterrows():
            building_name = row['건물명']
            floor_number = str(row['층'])
            place_name = row['위치명']
            
            plan_x = float(row['평면X']) if '평면X' in df.columns and pd.notna(row.get('평면X')) else None
            plan_y = float(row['평면Y']) if '평면Y' in df.columns and pd.notna(row.get('평면Y')) else None
            plan_floor = str(row['평면층']) if '평면층' in df.columns and pd.notna(row.get('평면층')) else None
            # 건물 조회 또는 생성
            building = Building.query.filter_by(name=building_name).first()
            if not building:
                building = Building(name=building_name)
                db.session.add(building)
                db.session.flush()
            
            # 위치 생성
            location = Location(
                building_id=building.id,
                floor_number=floor_number,
                place_name=place_name,
                place_description=row.get('설명', ''),
                latitude=row.get('위도'),
                longitude=row.get('경도'),
                plan_x=plan_x,
                plan_y=plan_y,
                plan_floor=plan_floor
            )
            db.session.add(location)
            db.session.flush()
            
            # QR 코드 생성
            qr_url = url_for('scan_location', location_id=location.id, _external=True)
            location.qr_code = generate_qr_code_base64(qr_url)
            
            created_count += 1
        
        db.session.commit()
        log_admin_action('upload_excel', f'Uploaded {created_count} locations from Excel')
        
        return jsonify({'success': True, 'created': created_count})
    
    except Exception as e:
        logger.error(f"엑셀 업로드 실패: {e}")
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500


# ==================== 테스트 엔드포인트 ====================

@app.route('/test')
def test():
    """연결 테스트"""
    return jsonify({
        'status': 'ok',
        'timestamp': get_kst_now().isoformat(),
        'database': 'connected' if db.engine else 'not connected'
    })


# ==================== 에러 핸들러 ====================

@app.errorhandler(404)
def not_found_error(error):
    return render_template('errors/404.html'), 404


@app.errorhandler(500)
def internal_error(error):
    db.session.rollback()
    return render_template('errors/500.html'), 500


# ==================== 메인 실행 ====================


if __name__ == '__main__':
    # DB 초기화/마이그레이션/시드 데이터는 반드시 app context 안에서 수행해야 함
    with app.app_context():
        db.create_all()

        # --- 간단 스키마 보강(기존 DB에 평면도 좌표 컬럼이 없을 때 자동 추가; SQLite 전용) ---
        try:
            cols = [row[1] for row in db.session.execute(text("PRAGMA table_info(locations)")).fetchall()]
            alter_stmts = []
            if 'plan_x' not in cols:
                alter_stmts.append("ALTER TABLE locations ADD COLUMN plan_x REAL")
            if 'plan_y' not in cols:
                alter_stmts.append("ALTER TABLE locations ADD COLUMN plan_y REAL")
            if 'plan_floor' not in cols:
                alter_stmts.append("ALTER TABLE locations ADD COLUMN plan_floor VARCHAR(10)")
            for stmt in alter_stmts:
                db.session.execute(text(stmt))
            if alter_stmts:
                db.session.commit()
        except Exception as _e:
            # SQLite 외 DB 또는 권한 문제일 수 있음. 이 경우 수동 마이그레이션 필요.
            logger.warning(f"스키마 자동 보강 실패(무시 가능): {_e}")

        # 기본 관리자 계정 생성 (없을 때만)
        if not User.query.filter_by(username='admin').first():
            admin = User(
                username='admin',
                email='admin@example.com',
                phone='010-1234-5678',  # 테스트용 전화번호
                role='admin'
            )
            admin.set_password('admin123')
            db.session.add(admin)
            db.session.commit()
            logger.info("기본 관리자 계정이 생성되었습니다. (admin/admin123)")
            logger.info("관리자 전화번호: 010-1234-5678")

        # 테스트용 건물/위치 데이터 (없을 때만)
        if Building.query.count() == 0:
            test_building = Building(
                name='테스트 본관',
                address='서울시 강남구 테스트로 123',
                description='화재 피난 시스템 테스트용 건물'
            )
            db.session.add(test_building)
            db.session.commit()
            logger.info("테스트 건물이 생성되었습니다.")

            test_locations = [
                Location(
                    building_id=test_building.id,
                    floor_number='3층',
                    place_name='301호 강의실',
                    place_description='대형 강의실',
                    latitude=37.5665,
                    longitude=126.9780
                ),
                Location(
                    building_id=test_building.id,
                    floor_number='3층',
                    place_name='복도',
                    place_description='3층 중앙 복도',
                    latitude=37.5666,
                    longitude=126.9781
                ),
                Location(
                    building_id=test_building.id,
                    floor_number='2층',
                    place_name='계단실',
                    place_description='비상 계단',
                    latitude=37.5667,
                    longitude=126.9782
                ),
                Location(
                    building_id=test_building.id,
                    floor_number='1층',
                    place_name='로비',
                    place_description='1층 중앙 로비',
                    latitude=37.5668,
                    longitude=126.9783
                ),
                Location(
                    building_id=test_building.id,
                    floor_number='1층',
                    place_name='정문 비상구',
                    place_description='정문 출구',
                    latitude=37.5669,
                    longitude=126.9784
                )
            ]
            for loc in test_locations:
                db.session.add(loc)
            db.session.commit()

            # QR 코드 생성
            for loc in test_locations:
                qr_url = url_for('scan_location', location_id=loc.id, _external=True)
                loc.qr_code = generate_qr_code_base64(qr_url)
            db.session.commit()
            logger.info(f"테스트 위치 {len(test_locations)}개가 생성되었습니다.")

            # 테스트용 화재 정보 (1건)
            test_fire = FireInfo(
                building_id=test_building.id,
                location_id=test_locations[0].id,  # 301호에서 화재 발생
                temperature=450.0,
                co2_concentration=4000.0,
                visibility=3.0,
                reported_by=1  # admin (첫 유저)
            )
            test_fire.severity = test_fire.calculate_severity()
            test_fire.is_active = True
            db.session.add(test_fire)
            db.session.commit()
            logger.info(f"테스트 화재 정보가 생성되었습니다. (위험도: {test_fire.severity})")

    # --- 서버 실행(컨텍스트 밖) ---
    port = int(os.environ.get('PORT', 8080))
    logger.info(f"\n{'='*60}")
    logger.info("🔥 QR 화재 피난 시스템 시작")
    logger.info(f"{'='*60}")
    logger.info(f"서버 주소: http://localhost:{port}")
    logger.info(f"관리자 로그인: http://localhost:{port}/login")
    logger.info("  - 아이디: admin")
    logger.info("  - 비밀번호: admin123")
    logger.info(f"화재 정보 입력: http://localhost:{port}/admin/fire-info/create")
    logger.info(f"테스트용 QR 스캔: http://localhost:{port}/scan/1")
    logger.info(f"{'='*60}\n")

    app.run(host='0.0.0.0', port=port, debug=True)

