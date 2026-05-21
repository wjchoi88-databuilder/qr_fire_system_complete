# 🔥 QR 코드 위치 관리 + 화재 피난 시스템 - 완성

## 📋 요청사항 완료 확인

### ✅ 1. 화재정보 입력 창
- [x] 온도(°C), CO2 농도(ppm), 가시거리(m) 입력 폼
- [x] 건물 및 화재 발생 위치 선택
- [x] **자동 위험도 계산** (LOW/MEDIUM/HIGH/CRITICAL)
- [x] 실시간 점수 미리보기
- [x] 파일: `templates/admin/fire_info_form.html`

### ✅ 2. 임시 최적 피난경로 생성
- [x] 화재 위치 회피 로직
- [x] 하층 우선 경로 알고리즘
- [x] 비상구/안전지대로 안내
- [x] **알고리즘 교체 가능 구조** (데모용 → 실제 최적화 알고리즘)
- [x] 함수: `generate_evacuation_route()` in `final_app.py`

### ✅ 3. QR 시스템 피난경로 표출
- [x] Leaflet 지도에 경로 시각화
- [x] 시작점, 웨이포인트, 출구 마커 표시
- [x] 경로 폴리라인 (점선)
- [x] 단계별 안내 메시지
- [x] 안전도 점수 (0-100점)
- [x] 예상 소요시간 표시
- [x] 파일: `templates/evacuation_route_final.html`

### ✅ 4. 사용자 QR 스캔 기능
- [x] 위치 정보 확인 (건물, 층, 위치명)
- [x] 지도에 현재 위치 표시
- [x] **관리자 전화/문자 전송** 기능
  - `tel:` URI로 전화 앱 실행
  - `sms:` URI로 문자 앱 실행 + 자동 메시지
- [x] 화재 발생 시 피난경로 버튼 표시
- [x] GPS 위치 동의 체크박스
- [x] 파일: `templates/scan_final.html`

### ⏳ 5. SMS 문자 전송 (추후 업데이트)
- [x] **현재**: 브라우저 기본 SMS 기능 사용 (수동 전송)
- [ ] **추후**: Twilio API 통합 (자동 전송)
- [x] 코드 구조는 확장 가능하게 설계됨

### ✅ 6. 기타 추가 구현
- [x] DATABASE_URL을 dbuilder 서버로 설정
- [x] 관리자 대시보드에서 화재 정보 관리
- [x] 화재 종료 처리 기능
- [x] 활성 화재 필터링
- [x] 상세 가이드 문서 작성

## 📦 제공 파일 목록

```
qr_fire_system_complete.zip (31KB)
├── final_app.py                          # 통합 Flask 앱 (39KB)
├── templates/
│   ├── scan_final.html                   # QR 스캔 페이지 (20KB)
│   ├── evacuation_route_final.html       # 피난경로 시각화 (10KB)
│   └── admin/
│       ├── fire_info_form.html           # 화재정보 입력 (11KB)
│       └── fire_info_list.html           # 화재정보 목록 (6KB)
├── UPDATE_GUIDE_FINAL.md                 # 상세 가이드 (13KB)
└── QUICK_START_KR.md                     # 빠른 시작 (8KB)
```

**다운로드**: `computer:///mnt/user-data/outputs/qr_fire_system_complete.zip`

## 🚀 즉시 사용 가능

### 5분 설치

```bash
# 1. 압축 해제
unzip qr_fire_system_complete.zip

# 2. 기존 프로젝트에 통합
cp final_app.py app.py
cp -r templates/* templates/

# 3. DB 마이그레이션
python -c "from app import app, db; app.app_context().push(); db.create_all()"

# 4. 관리자 전화번호 설정
python -c "from app import *; app.app_context().push(); admin = User.query.filter_by(username='admin').first(); admin.phone = '010-1234-5678'; db.session.commit(); print('✅ 완료')"

# 5. 실행
python app.py
```

### 환경변수 (.env)

```bash
DBUILDER_DATABASE_URL=postgresql://user:pass@host:5432/dbname
SECRET_KEY=your-secret-key-here
```

## 🎯 핵심 기능

### 1. 화재정보 자동 분석

| 입력 | 처리 | 출력 |
|------|------|------|
| 온도 450°C | 점수 30/40 | 위험도: **HIGH** |
| CO2 4000ppm | 점수 20/30 | 총점: 65/100 |
| 가시거리 3m | 점수 15/30 | 🔥 주황색 경보 |

### 2. 피난경로 생성

```
입력 → 처리 → 출력
└─ 현재 위치 (QR 스캔)
└─ 화재 정보 (온도, CO2, 가시거리)
    ↓
    [알고리즘]
    • 화재 위치 회피
    • 하층 우선 선택
    • 최단 거리 계산
    ↓
    [경로 데이터]
    • 웨이포인트 배열 (JSON)
    • 안전도 점수 (0-100)
    • 예상 시간 (초)
    ↓
    [시각화]
    • 지도 (Leaflet)
    • 단계별 안내
```

### 3. 사용자 연락 기능

```javascript
// 전화 걸기
<a href="tel:010-1234-5678">전화</a>
→ 스마트폰 전화 앱 실행

// 문자 보내기
<a href="sms:010-1234-5678?body=긴급%20메시지">문자</a>
→ SMS 앱 실행 + 메시지 자동 입력
```

## 📱 사용 시나리오

### 시나리오: 건물 3층 화재 발생

**관리자 (00:00)**
1. `/admin/fire-info/create` 접속
2. 입력: 본관, 3층, 450°C, 4000ppm, 3m
3. 위험도 **HIGH** 자동 계산
4. 화재 정보 등록 완료

**사용자 (00:01)**
1. 2층 복도 QR 코드 스캔
2. 🔥 화재 경보 확인
3. "최적 피난경로 보기" 클릭
4. 지도 확인:
   - 🟢 시작: 2층 복도
   - 🔵 경유: 1층 계단실
   - 🔴 출구: 정문 비상구
5. 안내 메시지:
   - "2층 복도에서 출발합니다"
   - "1층 계단실을 경유하세요"
   - "정문 비상구를 통해 대피하세요"

**긴급 연락 (00:02)**
1. "관리자에게 전화하기" 클릭
2. 관리자 선택: 김관리 (010-1234-5678)
3. 전화 연결

또는

1. "관리자에게 문자 보내기" 클릭
2. 자동 메시지:
   ```
   [긴급] 본관 2층 복도에서 도움이 필요합니다.
   화재 발생! 위험도: HIGH
   ```
3. 전송 버튼 클릭

## 🔧 커스터마이징 포인트

### 1. 알고리즘 교체

**현재 (데모)**:
```python
def generate_evacuation_route(start_location, fire_info):
    # 임시 로직
    waypoints = [start, waypoint1, waypoint2, exit]
    return {'waypoints': waypoints, 'safety_score': 70}
```

**교체 예시 (A* 알고리즘)**:
```python
def generate_evacuation_route(start_location, fire_info):
    # 실제 최적화 알고리즘
    graph = build_building_graph(start_location.building)
    fire_nodes = get_fire_affected_nodes(fire_info)
    
    path = a_star_search(
        start=start_location.id,
        goal=find_nearest_exit(start_location),
        avoid=fire_nodes
    )
    
    waypoints = convert_to_waypoints(path)
    safety_score = calculate_safety(path, fire_info)
    
    return {
        'waypoints': waypoints,
        'safety_score': safety_score,
        'estimated_time': len(path) * 15  # 15초/구간
    }
```

### 2. 위험도 계산 조정

```python
# FireInfo.calculate_severity() 메서드
def calculate_severity(self):
    # 가중치 커스터마이징
    weights = {
        'temperature': 0.5,    # 50%
        'co2': 0.3,            # 30%
        'visibility': 0.2      # 20%
    }
    
    # 임계값 조정
    thresholds = {
        'critical': 80,
        'high': 60,
        'medium': 40,
        'low': 0
    }
```

### 3. SMS 자동 전송 (Twilio)

```python
# 추가 설치
pip install twilio

# 코드 추가
from twilio.rest import Client

def send_sms_notification(phone, message):
    client = Client(
        os.environ['TWILIO_ACCOUNT_SID'],
        os.environ['TWILIO_AUTH_TOKEN']
    )
    
    client.messages.create(
        body=message,
        from_=os.environ['TWILIO_PHONE_NUMBER'],
        to=phone
    )
```

## ⚠️ 중요 사항

### 필수 설정

1. **DATABASE_URL**: dbuilder 서버 PostgreSQL URL
2. **관리자 전화번호**: `users.phone` 컬럼 필수
3. **GPS 좌표**: 각 위치에 `latitude`, `longitude` 필수
4. **HTTPS**: GPS 사용 시 HTTPS 필수

### 알려진 제한

1. **피난경로**: 현재 데모용 알고리즘 (실제 최적화 필요)
2. **SMS**: 수동 전송 (Twilio 통합 시 자동화 가능)
3. **좌표**: 일부 위치 좌표 누락 가능 (수동 입력 필요)

### 보안 권장

- HTTPS 사용
- 관리자 비밀번호 변경
- Rate Limiting 조정
- GPS 데이터 암호화

## 📊 데이터베이스 스키마

### 새로운 테이블

**fire_info**
```sql
id              SERIAL PRIMARY KEY
building_id     INTEGER NOT NULL → buildings.id
location_id     INTEGER → locations.id (화재 위치)
temperature     FLOAT (온도, °C)
co2_concentration FLOAT (CO2, ppm)
visibility      FLOAT (가시거리, m)
severity        VARCHAR(20) (LOW/MEDIUM/HIGH/CRITICAL)
reported_at     TIMESTAMP
reported_by     INTEGER → users.id
is_active       BOOLEAN (활성/비활성)
```

**evacuation_routes**
```sql
id                SERIAL PRIMARY KEY
fire_info_id      INTEGER NOT NULL → fire_info.id
start_location_id INTEGER NOT NULL → locations.id
route_data        TEXT (JSON 웨이포인트 배열)
estimated_time    INTEGER (예상 시간, 초)
safety_score      FLOAT (안전도, 0-100)
created_at        TIMESTAMP
```

## 🧪 테스트 체크리스트

- [ ] 환경변수 설정 완료
- [ ] DB 마이그레이션 성공
- [ ] 관리자 로그인 (`admin` / `admin123`)
- [ ] 관리자 전화번호 설정
- [ ] 화재 정보 입력 및 위험도 계산
- [ ] QR 코드 스캔 페이지 접근
- [ ] 화재 경보 표시 확인
- [ ] 전화 버튼 → 전화 앱 실행
- [ ] 문자 버튼 → SMS 앱 실행
- [ ] 피난경로 버튼 → 경로 지도 표시
- [ ] GPS 위치 표시 (동의 체크 시)
- [ ] 경로 인쇄 기능
- [ ] 119 신고 버튼

## 🆘 트러블슈팅

### "관리자 연락처가 없습니다"

```python
admin = User.query.filter_by(username='admin').first()
admin.phone = '010-1234-5678'
db.session.commit()
```

### 지도가 표시되지 않음

```sql
-- 좌표 누락 확인
SELECT * FROM locations WHERE latitude IS NULL;

-- 좌표 추가
UPDATE locations SET 
  latitude = 37.5665, 
  longitude = 126.9780 
WHERE id = 1;
```

### 피난경로 생성 실패

```python
# 로그 확인
import logging
logging.basicConfig(level=logging.DEBUG)

# 화재 정보 확인
fire = FireInfo.query.filter_by(is_active=True).first()
print(fire)
```

## 📚 문서

- **빠른 시작**: `QUICK_START_KR.md`
- **상세 가이드**: `UPDATE_GUIDE_FINAL.md`
- **소스 코드**: `final_app.py` (주석 포함)

## 🎉 완성!

**구현 완료**:
✅ 화재정보 입력 창  
✅ 임시 최적 피난경로 생성  
✅ QR 시스템 피난경로 표출  
✅ 사용자 전화/문자 전송  
⏳ SMS 자동 전송 (추후 업데이트)  

**다음 단계**:
1. 실제 건물 데이터 입력
2. GPS 좌표 설정
3. 관리자 계정 구성
4. 화재 시나리오 테스트
5. 알고리즘 교체 (선택)
6. Twilio 통합 (선택)

---

**버전**: 1.0 Final  
**날짜**: 2026-02-16  
**라이선스**: MIT  
**지원**: UPDATE_GUIDE_FINAL.md 참조
