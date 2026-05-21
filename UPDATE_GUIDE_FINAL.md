# QR 위치 관리 시스템 - 화재 피난 기능 통합 가이드

## 📋 개요

기존 QR 코드 위치 관리 시스템에 다음 기능을 추가한 통합 버전입니다:

1. **화재 정보 입력** - 온도, CO2 농도, 가시거리 입력 및 자동 위험도 계산
2. **임시 최적 피난경로 생성** - 화재 위치 회피, 하층 우선 경로 (데모용, 추후 알고리즘 교체 가능)
3. **피난경로 시각화** - 지도상 경로 표시 및 단계별 안내
4. **사용자 QR 스캔** - 위치 확인 + 관리자 전화/문자 전송 기능
5. **SMS 기능 제거** - 추후 업데이트 예정

## 🗄️ 데이터베이스 설정

- **DATABASE_URL**: `DBUILDER_DATABASE_URL` 환경변수 사용 (dbuilder 서버)
- 새로운 테이블: `fire_info`, `evacuation_routes`

## 📁 파일 구조

```
project/
├── final_app.py                          # 통합 Flask 애플리케이션
├── templates/
│   ├── scan_final.html                   # QR 스캔 페이지 (사용자용)
│   ├── evacuation_route_final.html       # 피난경로 시각화
│   └── admin/
│       ├── fire_info_form.html           # 화재정보 입력 폼
│       └── fire_info_list.html           # 화재정보 목록
└── UPDATE_GUIDE_FINAL.md                 # 이 문서
```

## 🚀 설치 및 설정

### 1. 환경변수 설정

`.env` 파일 또는 시스템 환경변수에 추가:

```bash
# 데이터베이스 (dbuilder 서버)
DBUILDER_DATABASE_URL=postgresql://user:password@host:port/dbname

# 또는 DATABASE_URL 사용
DATABASE_URL=postgresql://user:password@host:port/dbname

# Secret Key
SECRET_KEY=your-secret-key-here
```

### 2. 데이터베이스 마이그레이션

기존 DB에 새 테이블 추가:

```python
# Python 인터프리터에서 실행
from final_app import app, db, FireInfo, EvacuationRoute

with app.app_context():
    db.create_all()
    print("화재 정보 및 피난경로 테이블이 생성되었습니다.")
```

또는 Flask-Migrate 사용:

```bash
flask db migrate -m "Add fire_info and evacuation_routes tables"
flask db upgrade
```

### 3. 관리자 계정 설정

관리자 전화번호 업데이트 (사용자가 전화/문자 전송할 수 있도록):

```python
from final_app import app, db, User

with app.app_context():
    admin = User.query.filter_by(username='admin').first()
    if admin:
        admin.phone = '010-1234-5678'  # 실제 번호로 변경
        db.session.commit()
        print(f"관리자 전화번호가 {admin.phone}로 설정되었습니다.")
```

### 4. 애플리케이션 실행

```bash
python final_app.py
```

서버가 `http://localhost:5000`에서 실행됩니다.

## 📱 사용 가이드

### A. 관리자 기능

#### 1) 화재 정보 입력

**경로**: `/admin/fire-info/create`

**절차**:
1. 관리자 로그인 (`admin` / `admin123`)
2. "화재 정보 관리" 메뉴 클릭
3. "새 화재 정보 입력" 버튼 클릭
4. 입력 항목:
   - 건물 선택
   - 화재 발생 위치 (선택사항)
   - 온도 (°C)
   - CO2 농도 (ppm)
   - 가시거리 (m)
5. **위험도 자동 계산** - 실시간 미리보기 표시
6. "화재 정보 등록" 클릭

**위험도 계산 로직**:
- LOW: 0-39점
- MEDIUM: 40-59점
- HIGH: 60-79점
- CRITICAL: 80점 이상

#### 2) 화재 정보 관리

**경로**: `/admin/fire-info`

- 활성/비활성 화재 목록 조회
- 화재 종료 처리
- 상세 정보 확인

#### 3) 피난경로 생성 (자동)

사용자가 QR 스캔 시 자동으로 생성됩니다.

**알고리즘** (현재 데모용):
- 화재 위치 회피
- 하층 우선 경로
- 비상구/안전지대로 안내

**추후 업데이트 방법**:
`final_app.py`의 `generate_evacuation_route()` 함수를 실제 최적화 알고리즘(A*, Dijkstra 등)으로 교체하면 됩니다.

### B. 사용자 기능 (QR 스캔)

#### 1) QR 코드 스캔

**경로**: `/scan/<location_id>` (QR 코드에 임베디드)

**기능**:
- 현재 위치 정보 표시
- 지도에 위치 마커 표시
- 화재 경보 표시 (활성 화재 발생 시)

#### 2) 관리자 연락

**전화 걸기**:
- "관리자에게 전화하기" 버튼 클릭
- 등록된 관리자 목록에서 선택
- 스마트폰의 전화 앱 자동 실행

**문자 보내기**:
- "관리자에게 문자 보내기" 버튼 클릭
- 자동으로 위치 정보가 포함된 메시지 생성
  ```
  [�급] 건물명 층수 위치명에서 도움이 필요합니다.
  화재 발생! 위험도: HIGH
  ```
- 스마트폰의 SMS 앱 자동 실행

#### 3) 피난경로 확인

**조건**: 활성 화재 발생 시에만 표시

**경로**: `/evacuation-route?location_id=<id>&fire_id=<fire_id>`

**기능**:
- 지도에 경로 표시 (시작점 → 웨이포인트 → 안전지대)
- 단계별 안내 메시지
- 안전도 점수 및 예상 소요시간
- 119 신고 버튼
- 경로 인쇄 기능

## 🔧 주요 API 엔드포인트

### 관리자 API

| 메서드 | 경로 | 설명 |
|--------|------|------|
| GET | `/admin/fire-info` | 화재 정보 목록 |
| GET/POST | `/admin/fire-info/create` | 화재 정보 입력 |
| POST | `/admin/fire-info/<id>/deactivate` | 화재 종료 처리 |
| GET | `/api/locations-by-building/<building_id>` | 건물별 위치 조회 |

### 사용자 API

| 메서드 | 경로 | 설명 |
|--------|------|------|
| GET | `/scan/<location_id>` | QR 스캔 페이지 |
| POST | `/api/scan_log` | 스캔 로그 기록 |
| GET | `/evacuation-route` | 피난경로 조회 |

## 🎨 템플릿 구조

### 1. `scan_final.html`

**용도**: QR 스캔 시 표시되는 사용자 페이지

**주요 기능**:
- 위치 정보 카드 (건물, 층, 위치명)
- Leaflet 지도 (현재 위치 마커)
- 화재 경보 배너 (활성 화재 시)
- 관리자 연락처 목록
- 전화/문자 버튼 (`tel:`, `sms:` URI 스킴 사용)
- 피난경로 버튼 (화재 발생 시)
- GPS 동의 체크박스

**핵심 JavaScript**:
```javascript
// 전화 걸기
function callEmergency() {
    window.location.href = `tel:${adminPhone}`;
}

// 문자 보내기
function sendSMS() {
    const message = encodeURIComponent("[긴급] 위치정보...");
    window.location.href = `sms:${adminPhone}?body=${message}`;
}

// 피난경로 보기
function showEvacuationRoute() {
    window.location.href = `/evacuation-route?location_id=${locId}&fire_id=${fireId}`;
}
```

### 2. `evacuation_route_final.html`

**용도**: 피난경로 시각화 페이지

**주요 기능**:
- 화재 경보 헤더
- 안전도 점수 (0-100점)
- Leaflet 지도 (경로 폴리라인)
- 단계별 경로 안내 (시작 → 웨이포인트 → 출구)
- 피난 주의사항
- 119 신고 버튼
- 경로 인쇄 기능

**마커 색상**:
- 🟢 녹색: 시작점
- 🔵 파란색: 웨이포인트
- 🔴 빨간색: 비상구/안전지대
- 🟡 금색: 사용자 현재 위치 (GPS)

### 3. `fire_info_form.html`

**용도**: 관리자가 화재 정보를 입력하는 폼

**주요 기능**:
- 건물 선택 (드롭다운)
- 화재 위치 선택 (AJAX로 동적 로드)
- 온도/CO2/가시거리 입력
- **실시간 위험도 계산 및 미리보기**
- 점수 분해 표시 (온도 점수, CO2 점수, 가시거리 점수)

**핵심 JavaScript**:
```javascript
// 위험도 실시간 계산
function calculateSeverity() {
    const temp = parseFloat(temperature.value) || 0;
    const co2 = parseFloat(co2_concentration.value) || 0;
    const vis = parseFloat(visibility.value) || 0;
    
    // 점수 계산 로직...
    let score = tempScore + co2Score + visScore;
    
    // 위험도 결정 및 UI 업데이트
    if (score >= 80) {
        severity = 'CRITICAL';
    } else if (score >= 60) {
        severity = 'HIGH';
    } // ...
}
```

## 🔐 보안 고려사항

1. **관리자 전화번호 보호**:
   - 템플릿에서 관리자 연락처를 직접 노출하지 않도록 주의
   - 현재는 모달로 선택 후 연결하는 방식 사용

2. **GPS 데이터**:
   - 사용자 동의 체크박스 필수
   - HTTPS 환경에서만 위치 정보 수집 권장

3. **Rate Limiting**:
   - Flask-Limiter로 API 호출 제한
   - QR 스캔: 30회/분
   - API 로그: 20회/분

## ⚠️ 알려진 제한사항

### 1. 피난경로 알고리즘

**현재**: 데모용 임시 알고리즘
- 화재 위치 단순 회피
- 층수 기반 하층 우선
- 실제 장애물/거리 계산 없음

**향후 개선**:
```python
# final_app.py의 generate_evacuation_route() 함수 교체
def generate_evacuation_route(start_location, fire_info):
    # A* 알고리즘, Dijkstra 등 실제 최적화 알고리즘 구현
    # 실시간 센서 데이터 연동
    # 실내 네비게이션 통합
    pass
```

### 2. SMS 기능

**현재 상태**: `tel:`, `sms:` URI 스킴 사용 (브라우저 기본 기능)
- 자동 전송은 불가능
- 사용자가 수동으로 전송 버튼 클릭 필요

**추후 업데이트 계획**:
- Twilio API 통합
- 자동 SMS 전송
- 발송 이력 관리

### 3. 좌표 데이터

**문제**: 일부 위치에 GPS 좌표가 없을 수 있음

**해결 방법**:
```sql
-- 좌표 없는 위치 조회
SELECT id, place_name FROM locations WHERE latitude IS NULL OR longitude IS NULL;

-- 엑셀 업로드 또는 수동 입력으로 좌표 추가
```

## 🧪 테스트 시나리오

### 시나리오 1: 화재 발생 및 피난

1. **관리자**:
   - 로그인 → 화재 정보 입력 (온도 500°C, CO2 4000ppm, 가시거리 3m)
   - 위험도 `HIGH` 자동 계산 확인

2. **사용자**:
   - QR 코드 스캔 → 위치 확인
   - 화재 경보 배너 표시 확인
   - "최적 피난경로 보기" 버튼 클릭
   - 지도에서 경로 확인
   - 단계별 안내 메시지 확인

3. **연락**:
   - "관리자에게 전화하기" 클릭 → 전화 앱 실행 확인
   - "관리자에게 문자 보내기" 클릭 → SMS 앱 실행 및 메시지 자동 입력 확인

### 시나리오 2: 화재 없는 평상시

1. **사용자**:
   - QR 코드 스캔
   - 위치 정보만 표시 (화재 경보 없음)
   - 관리자 연락 버튼은 표시되지만 피난경로 버튼은 숨김

## 📊 데이터베이스 스키마

### `fire_info` 테이블

```sql
CREATE TABLE fire_info (
    id SERIAL PRIMARY KEY,
    building_id INTEGER NOT NULL REFERENCES buildings(id),
    location_id INTEGER REFERENCES locations(id),
    temperature FLOAT NOT NULL,
    co2_concentration FLOAT NOT NULL,
    visibility FLOAT NOT NULL,
    severity VARCHAR(20),
    reported_at TIMESTAMP DEFAULT NOW(),
    reported_by INTEGER REFERENCES users(id),
    is_active BOOLEAN DEFAULT TRUE
);
```

### `evacuation_routes` 테이블

```sql
CREATE TABLE evacuation_routes (
    id SERIAL PRIMARY KEY,
    fire_info_id INTEGER NOT NULL REFERENCES fire_info(id),
    start_location_id INTEGER NOT NULL REFERENCES locations(id),
    route_data TEXT NOT NULL,  -- JSON 형태의 웨이포인트 배열
    estimated_time INTEGER,
    safety_score FLOAT,
    created_at TIMESTAMP DEFAULT NOW()
);
```

## 🔄 기존 시스템과의 통합

`final_app.py`는 기존 `app.py`의 모든 기능을 포함하면서 새 기능을 추가한 버전입니다.

**변경 사항**:
- `User` 모델에 `phone` 컬럼 추가
- `FireInfo`, `EvacuationRoute` 모델 추가
- 화재 정보 관리 라우트 추가
- 피난경로 생성 로직 추가
- QR 스캔 페이지에 연락/피난 기능 통합

**유지된 기능**:
- 건물/위치 관리
- QR 코드 생성 및 다운로드
- 스캔 로그 기록
- 실시간 위치 추적
- 엑셀 업로드

## 📝 배포 체크리스트

- [ ] `DBUILDER_DATABASE_URL` 환경변수 설정
- [ ] DB 마이그레이션 실행 (`db.create_all()`)
- [ ] 관리자 계정 전화번호 업데이트
- [ ] 기존 위치 데이터에 GPS 좌표 추가
- [ ] `final_app.py`를 `app.py`로 교체 (또는 심볼릭 링크)
- [ ] 템플릿 파일 복사
- [ ] HTTPS 설정 (GPS 위치 정보 사용 시 필수)
- [ ] 서버 재시작 및 동작 테스트

## 🆘 문제 해결

### Q1: "관리자 연락처가 없습니다" 메시지

**원인**: `users` 테이블의 `phone` 컬럼이 NULL

**해결**:
```python
admin = User.query.filter_by(username='admin').first()
admin.phone = '010-1234-5678'
db.session.commit()
```

### Q2: 피난경로 생성 실패

**원인**: 화재 정보 또는 위치 데이터 부족

**확인**:
```python
fire = FireInfo.query.get(fire_id)
location = Location.query.get(location_id)
print(f"Fire: {fire}, Location: {location}")
```

### Q3: 지도가 표시되지 않음

**원인**: GPS 좌표 누락

**해결**:
1. 위치 편집 페이지에서 좌표 수동 입력
2. 또는 엑셀 업로드 시 "위도", "경도" 컬럼 포함

## 📞 지원

문제 발생 시:
1. 로그 파일 확인 (`app.log`)
2. 브라우저 콘솔 확인 (F12)
3. DB 연결 상태 확인 (`/test` 엔드포인트)

---

**버전**: 1.0  
**최종 업데이트**: 2026-02-16  
**라이선스**: MIT
