#!/usr/bin/env python3
"""
QR 위치 관리 시스템 + 화재정보 기반 피난경로 안내 시스템
- 사용자: QR 스캔 시 현재 위치 기반 최적 피난경로 자동 안내
- 관리자: 화재정보 입력, 피난경로 생성, 경로 시각화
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
app.config['SESSION_COOKIE_SECURE'] = (os.environ.get('SESSION_COOKIE_SECURE','0') == '1')
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(hours=2)
app.config['WTF_CSRF_ENABLED'] = False

# 데이터베이스 설정
if 'DATABASE_URL' in os.environ:
    database_url = os.environ['DATABASE_URL']
    if database_url.startswith('postgres://'):
        database_url = database_url.replace('postgres://', 'postgresql://', 1)
    app.config['SQLALCHEMY_DATABASE_URI'] = database_url
else:
    app.config['SQLALCHEMY_DATABASE_URI'] = os.environ.get(
        'DBUILDER_DATABASE_URL',
        'sqlite:///qr_locations.db'
    )

app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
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
    phone = db.Column(db.String(20))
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

    # 평면도(실내지도) 좌표
    plan_x = db.Column(db.Float)
    plan_y = db.Column(db.Float)
    plan_floor = db.Column(db.String(10))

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
    location_id = db.Column(db.Integer, db.ForeignKey('locations.id'))
    temperature = db.Column(db.Float, nullable=False)
    co2_concentration = db.Column(db.Float, nullable=False)
    visibility = db.Column(db.Float, nullable=False)
    severity = db.Column(db.String(20))
    reported_at = db.Column(db.DateTime, default=get_kst_now)
    reported_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    is_active = db.Column(db.Boolean, default=True)
    
    evacuation_routes = db.relationship('EvacuationRoute', backref='fire_info', lazy=True)
    
    def calculate_severity(self):
        """화재 위험도 자동 계산"""
        score = 0
        
        if self.temperature >= 600:
            score += 40
        elif self.temperature >= 400:
            score += 30
        elif self.temperature >= 200:
            score += 20
        else:
            score += 10
        
        if self.co2_concentration >= 5000:
            score += 40
        elif self.co2_concentration >= 3000:
            score += 30
        elif self.co2_concentration >= 1000:
            score += 20
        else:
            score += 10
        
        if self.visibility <= 3:
            score += 20
        elif self.visibility <= 5:
            score += 15
        elif self.visibility <= 10:
            score += 10
        else:
            score += 5
        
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
    route_json = db.Column(db.Text)
    safety_score = db.Column(db.Float)
    estimated_time = db.Column(db.Integer)
    created_at = db.Column(db.DateTime, default=get_kst_now)
    
    start_location = db.relationship('Location', foreign_keys=[start_location_id])
    
    def __repr__(self):
        return f'<EvacuationRoute {self.id}>'


class AdminAction(db.Model):
    """관리자 활동 로그"""
    __tablename__ = 'admin_actions'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    action_type = db.Column(db.String(50))
    description = db.Column(db.Text)
    timestamp = db.Column(db.DateTime, default=get_kst_now)
    ip_address = db.Column(db.String(45))
    
    user = db.relationship('User', backref='actions')


# ==================== 헬퍼 함수 ====================

def generate_qr_code_base64(data: str) -> str:
    """QR 코드 생성 및 Base64 인코딩"""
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
        return ""


def log_admin_action(action_type: str, description: str):
    """관리자 활동 로그 기록"""
    if current_user.is_authenticated:
        action = AdminAction(
            user_id=current_user.id,
            action_type=action_type,
            description=description,
            ip_address=request.remote_addr
        )
        db.session.add(action)
        db.session.commit()


def calculate_optimal_route(start_location: Location, fire_location: Location, building_id: int) -> Dict:
    """
    최적 피난 경로 계산
    
    Args:
        start_location: 시작 위치 (현재 QR 스캔 위치)
        fire_location: 화재 발생 위치
        building_id: 건물 ID
        
    Returns:
        경로 정보 딕셔너리
    """
    # 건물의 모든 위치 조회
    all_locations = Location.query.filter_by(building_id=building_id).all()
    
    # 비상구/출구 찾기 (이름에 '비상구', '출구', '로비' 포함)
    exits = [loc for loc in all_locations 
             if any(keyword in loc.place_name for keyword in ['비상구', '출구', '로비', '정문'])]
    
    if not exits:
        # 비상구가 없으면 1층 위치를 출구로 간주
        exits = [loc for loc in all_locations if '1층' in loc.floor_number or loc.floor_number == '1']
    
    # 화재 위치로부터의 거리 계산 (간단한 휴리스틱)
    def calculate_distance(loc1, loc2):
        """두 위치 간 거리 계산 (층수 + 평면 거리)"""
        floor_diff = abs(int(re.sub(r'\D', '', loc1.floor_number or '0') or 0) - 
                        int(re.sub(r'\D', '', loc2.floor_number or '0') or 0))
        
        # 평면 거리 (plan_x, plan_y가 있으면 사용)
        plan_dist = 0
        if loc1.plan_x and loc1.plan_y and loc2.plan_x and loc2.plan_y:
            plan_dist = ((loc1.plan_x - loc2.plan_x)**2 + (loc1.plan_y - loc2.plan_y)**2)**0.5
        
        return floor_diff * 10 + plan_dist
    
    # 시작 위치에서 가장 가까운 비상구 찾기 (화재 위치 회피)
    best_exit = None
    best_score = float('inf')
    
    for exit_loc in exits:
        # 화재로부터의 거리 (멀수록 좋음)
        fire_distance = calculate_distance(exit_loc, fire_location)
        # 현재 위치로부터의 거리 (가까울수록 좋음)
        start_distance = calculate_distance(start_location, exit_loc)
        
        # 점수 계산: 가까우면서도 화재로부터 먼 곳
        score = start_distance - (fire_distance * 0.3)
        
        if score < best_score:
            best_score = score
            best_exit = exit_loc
    
    # 경로 생성: 시작 -> 계단/복도 -> 출구
    route_locations = [start_location]
    
    # 중간 경로 찾기 (계단, 복도)
    intermediate_locs = [loc for loc in all_locations 
                        if any(keyword in loc.place_name for keyword in ['계단', '복도', '통로'])]
    
    # 현재 층에서 출구 층으로 가는 중간 위치 추가
    current_floor = int(re.sub(r'\D', '', start_location.floor_number or '0') or 0)
    exit_floor = int(re.sub(r'\D', '', best_exit.floor_number or '0') or 0)
    
    if current_floor > exit_floor and intermediate_locs:
        # 계단 찾기
        stairs = [loc for loc in intermediate_locs if '계단' in loc.place_name]
        if stairs:
            # 가장 가까운 계단 선택
            nearest_stair = min(stairs, key=lambda loc: calculate_distance(start_location, loc))
            if nearest_stair not in route_locations:
                route_locations.append(nearest_stair)
    
    # 최종 출구 추가
    if best_exit and best_exit not in route_locations:
        route_locations.append(best_exit)
    
    # 안전도 점수 계산 (0-100)
    safety_score = max(0, min(100, 100 - (calculate_distance(best_exit, fire_location) * 2)))
    
    # 예상 소요 시간 계산 (초)
    estimated_time = len(route_locations) * 30  # 각 구간당 30초 가정
    
    return {
        'route_locations': route_locations,
        'safety_score': safety_score,
        'estimated_time': estimated_time,
        'exit_location': best_exit
    }


@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


def check_permission(permission):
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


# ==================== 라우트 ====================

@app.route('/')
def index():
    """메인 페이지"""
    return render_template('index.html')


@app.route('/scan/<int:location_id>')
@limiter.limit("10 per minute")
def scan_location(location_id):
    """
    QR 코드 스캔 시 자동으로 최적 피난 경로 안내
    """
    # 디버그 모드 체크
    debug_mode = request.args.get('debug') == '1'
    
    try:
        location = Location.query.get_or_404(location_id)
        building = Building.query.get(location.building_id)
        
        # 스캔 로그 기록
        scan_log = ScanLog(
            location_id=location_id,
            ip_address=request.remote_addr,
            user_agent=request.headers.get('User-Agent', '')[:500],
            consent_given=True
        )
        db.session.add(scan_log)
        db.session.commit()
        
        logger.info("="*60)
        logger.info(f"🔍 QR 스캔 시작")
        logger.info(f"  - 위치 ID: {location_id}")
        logger.info(f"  - 위치명: {location.place_name}")
        logger.info(f"  - 건물: {building.name}")
        logger.info(f"  - 층: {location.floor_number}")
        
        # 현재 건물에서 활성화된 화재 정보 조회
        active_fire = FireInfo.query.filter_by(
            building_id=location.building_id,
            is_active=True
        ).order_by(FireInfo.reported_at.desc()).first()
        
        if not active_fire:
            # 화재가 없는 경우 - 일반 위치 확인 페이지
            logger.info("❌ 활성 화재 없음 - 일반 위치 확인 페이지")
            logger.info("="*60)
            
            if debug_mode:
                return render_template(
                    'debug.html',
                    location=location,
                    building=building,
                    fire_info=None,
                    fire_location=None,
                    route_locations=None,
                    estimated_time=None,
                    safety_score=None,
                    scan_time=get_kst_now()
                )
            
            return render_template(
                'scan_result.html',
                location=location,
                building=building,
                has_fire=False
            )
        
        logger.info(f"✅ 활성 화재 발견")
        logger.info(f"  - 화재 ID: {active_fire.id}")
        logger.info(f"  - 온도: {active_fire.temperature}°C")
        logger.info(f"  - CO2: {active_fire.co2_concentration} ppm")
        logger.info(f"  - 가시거리: {active_fire.visibility}m")
        logger.info(f"  - 위험도: {active_fire.severity}")
        
        # 화재가 있는 경우 - 최적 피난 경로 자동 계산
        fire_location = Location.query.get(active_fire.location_id) if active_fire.location_id else location
        
        logger.info(f"🔥 화재 위치: {fire_location.place_name} ({fire_location.floor_number})")
        
        # 최적 경로 계산
        logger.info("🛤️ 경로 계산 시작...")
        route_info = calculate_optimal_route(location, fire_location, building.id)
        
        logger.info(f"✅ 경로 계산 완료")
        logger.info(f"  - 경로 지점: {len(route_info['route_locations'])}개")
        logger.info(f"  - 예상 시간: {route_info['estimated_time']}초 ({route_info['estimated_time']//60}분)")
        logger.info(f"  - 안전도: {route_info['safety_score']:.1f}%")
        
        # 경로 출력
        logger.info("📍 경로 상세:")
        for i, loc in enumerate(route_info['route_locations'], 1):
            logger.info(f"  {i}. {loc.place_name} ({loc.floor_number})")
        
        # 피난 경로 데이터베이스에 저장
        route_json = json.dumps({
            'locations': [loc.id for loc in route_info['route_locations']],
            'location_details': [
                {
                    'id': loc.id,
                    'name': loc.place_name,
                    'floor': loc.floor_number,
                    'description': loc.place_description
                }
                for loc in route_info['route_locations']
            ]
        }, ensure_ascii=False)
        
        evacuation_route = EvacuationRoute(
            fire_info_id=active_fire.id,
            start_location_id=location.id,
            route_json=route_json,
            safety_score=route_info['safety_score'],
            estimated_time=route_info['estimated_time']
        )
        db.session.add(evacuation_route)
        db.session.commit()
        
        logger.info("💾 피난 경로 저장 완료")
        
        # 디버그 모드인 경우
        if debug_mode:
            logger.info("🔍 디버그 모드 - 디버그 페이지 렌더링")
            logger.info("="*60)
            return render_template(
                'debug.html',
                location=location,
                building=building,
                fire_info=active_fire,
                fire_location=fire_location,
                route_locations=route_info['route_locations'],
                exit_location=route_info['exit_location'],
                safety_score=route_info['safety_score'],
                estimated_time=route_info['estimated_time'],
                scan_time=get_kst_now()
            )
        
        # 피난 경로 안내 페이지 렌더링
        logger.info("🚨 피난 경로 안내 페이지 렌더링")
        logger.info("="*60)
        
        return render_template(
            'evacuation_guide.html',
            location=location,
            building=building,
            fire_info=active_fire,
            fire_location=fire_location,
            route_locations=route_info['route_locations'],
            exit_location=route_info['exit_location'],
            safety_score=route_info['safety_score'],
            estimated_time=route_info['estimated_time'],
            scan_time=get_kst_now()
        )
        
    except Exception as e:
        logger.error("="*60)
        logger.error(f"❌ QR 스캔 처리 실패: {e}", exc_info=True)
        logger.error("="*60)
        return f"""
        <html>
        <head><title>오류 발생</title></head>
        <body style='font-family: Arial; padding: 40px;'>
            <h1 style='color: red;'>⚠️ 오류 발생</h1>
            <p><strong>오류 내용:</strong> {str(e)}</p>
            <p>터미널 로그를 확인하세요.</p>
            <a href='/admin/fire-info' style='padding: 10px 20px; background: #667eea; color: white; text-decoration: none; border-radius: 5px; display: inline-block; margin-top: 20px;'>화재 정보 관리</a>
            <a href='/scan/1?debug=1' style='padding: 10px 20px; background: #48bb78; color: white; text-decoration: none; border-radius: 5px; display: inline-block; margin-top: 20px; margin-left: 10px;'>디버그 모드</a>
        </body>
        </html>
        """, 500


# ==================== 관리자 라우트 ====================

@app.route('/login', methods=['GET', 'POST'])
@limiter.limit("5 per minute")
def login():
    """관리자 로그인"""
    if current_user.is_authenticated:
        return redirect(url_for('admin_dashboard'))
    
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        user = User.query.filter_by(username=username).first()
        
        if user and user.check_password(password):
            login_user(user)
            log_admin_action('login', f'User {username} logged in')
            next_page = request.args.get('next')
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
    total_buildings = Building.query.count()
    total_locations = Location.query.count()
    total_scans = ScanLog.query.count()
    active_fires = FireInfo.query.filter_by(is_active=True).count()
    
    recent_scans = ScanLog.query.order_by(ScanLog.scan_time.desc()).limit(10).all()
    recent_fires = FireInfo.query.order_by(FireInfo.reported_at.desc()).limit(5).all()
    
    return render_template(
        'admin/dashboard.html',
        total_buildings=total_buildings,
        total_locations=total_locations,
        total_scans=total_scans,
        active_fires=active_fires,
        recent_scans=recent_scans,
        recent_fires=recent_fires
    )


@app.route('/admin/buildings')
@check_permission('view')
def admin_buildings():
    """건물 관리"""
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
    
    return render_template('admin/create_building.html')


@app.route('/admin/locations')
@check_permission('view')
def admin_locations():
    """위치 관리"""
    locations = Location.query.all()
    buildings = Building.query.all()
    return render_template('admin/locations.html', locations=locations, buildings=buildings)


@app.route('/admin/fire-info')
@check_permission('view')
def admin_fire_info():
    """화재 정보 관리"""
    fire_infos = FireInfo.query.order_by(FireInfo.reported_at.desc()).all()
    return render_template('admin/fire_info.html', fire_infos=fire_infos)


@app.route('/admin/fire-info/create', methods=['GET', 'POST'])
@check_permission('create')
def create_fire_info():
    """화재 정보 생성"""
    if request.method == 'POST':
        building_id = request.form.get('building_id')
        location_id = request.form.get('location_id') or None
        temperature = float(request.form.get('temperature'))
        co2_concentration = float(request.form.get('co2_concentration'))
        visibility = float(request.form.get('visibility'))
        
        fire_info = FireInfo(
            building_id=building_id,
            location_id=location_id,
            temperature=temperature,
            co2_concentration=co2_concentration,
            visibility=visibility,
            reported_by=current_user.id,
            is_active=True
        )
        fire_info.severity = fire_info.calculate_severity()
        
        db.session.add(fire_info)
        db.session.commit()
        
        log_admin_action('create_fire_info', f'Created fire info for building {building_id}')
        flash(f'화재 정보가 등록되었습니다. (위험도: {fire_info.severity})', 'success')
        return redirect(url_for('admin_fire_info'))
    
    buildings = Building.query.all()
    locations = Location.query.all()
    return render_template('admin/create_fire_info.html', buildings=buildings, locations=locations)


@app.route('/admin/fire-info/<int:fire_id>/deactivate', methods=['POST'])
@check_permission('edit')
def deactivate_fire_info(fire_id):
    """화재 정보 비활성화"""
    fire_info = FireInfo.query.get_or_404(fire_id)
    fire_info.is_active = False
    db.session.commit()
    
    log_admin_action('deactivate_fire', f'Deactivated fire info {fire_id}')
    flash('화재 정보가 비활성화되었습니다.', 'success')
    return redirect(url_for('admin_fire_info'))


@app.route('/admin/qr-codes')
@check_permission('view')
def admin_qr_codes():
    """QR 코드 관리"""
    locations = Location.query.all()
    return render_template('admin/qr_codes.html', locations=locations)


@app.route('/admin/qr-codes/generate/<int:location_id>')
@check_permission('create')
def generate_qr_code_admin(location_id):
    """QR 코드 생성"""
    location = Location.query.get_or_404(location_id)
    
    qr_url = url_for('scan_location', location_id=location.id, _external=True)
    qr_code_base64 = generate_qr_code_base64(qr_url)
    
    if qr_code_base64:
        location.qr_code = qr_code_base64
        db.session.commit()
        
        log_admin_action('generate_qr', f'Generated QR code for location {location_id}')
        flash('QR 코드가 생성되었습니다.', 'success')
    else:
        flash('QR 코드 생성에 실패했습니다.', 'danger')
    
    return redirect(url_for('admin_qr_codes'))


# ==================== API 엔드포인트 ====================

@app.route('/api/locations/<int:building_id>')
def api_get_locations(building_id):
    """특정 건물의 위치 목록 조회"""
    locations = Location.query.filter_by(building_id=building_id).all()
    return jsonify([
        {
            'id': loc.id,
            'floor_number': loc.floor_number,
            'place_name': loc.place_name,
            'place_description': loc.place_description
        }
        for loc in locations
    ])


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
    with app.app_context():
        db.create_all()

        # 스키마 보강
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
            logger.warning(f"스키마 자동 보강 실패: {_e}")

        # 기본 관리자 계정 생성
        if not User.query.filter_by(username='admin').first():
            admin = User(
                username='admin',
                email='admin@example.com',
                phone='010-1234-5678',
                role='admin'
            )
            admin.set_password('admin123')
            db.session.add(admin)
            db.session.commit()
            logger.info("기본 관리자 계정 생성: admin/admin123")

        # 테스트 데이터 생성
        if Building.query.count() == 0:
            test_building = Building(
                name='테스트 본관',
                address='서울시 강남구 테스트로 123',
                description='화재 피난 시스템 테스트용 건물'
            )
            db.session.add(test_building)
            db.session.commit()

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
            logger.info(f"테스트 위치 {len(test_locations)}개 생성")

            # 테스트 화재 정보
            test_fire = FireInfo(
                building_id=test_building.id,
                location_id=test_locations[0].id,
                temperature=450.0,
                co2_concentration=4000.0,
                visibility=3.0,
                reported_by=1
            )
            test_fire.severity = test_fire.calculate_severity()
            test_fire.is_active = True
            db.session.add(test_fire)
            db.session.commit()
            logger.info(f"테스트 화재 정보 생성 (위험도: {test_fire.severity})")

    port = int(os.environ.get('PORT', 8080))
    logger.info(f"\n{'='*60}")
    logger.info("🔥 QR 화재 피난 시스템 시작 (자동 경로 안내)")
    logger.info(f"{'='*60}")
    logger.info(f"서버 주소: http://localhost:{port}")
    logger.info(f"관리자 로그인: http://localhost:{port}/login")
    logger.info("  - 아이디: admin / 비밀번호: admin123")
    logger.info(f"화재 정보 입력: http://localhost:{port}/admin/fire-info/create")
    logger.info(f"QR 스캔 테스트: http://localhost:{port}/scan/1")
    logger.info(f"{'='*60}\n")

    app.run(host='0.0.0.0', port=port, debug=True)
