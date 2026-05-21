# 🔥 QR 화재 피난 시스템 - localhost:6000 테스트 가이드

## ✅ 서버 상태

**서버가 성공적으로 실행되었습니다!**

```
🔥 QR 화재 피난 시스템 시작
============================================================
서버 주소: http://localhost:6000
관리자 로그인: http://localhost:6000/login
  - 아이디: admin
  - 비밀번호: admin123
화재 정보 입력: http://localhost:6000/admin/fire-info/create
테스트용 QR 스캔: http://localhost:6000/scan/1
============================================================
```

## 🚀 빠른 접속

### 📋 테스트 페이지 (추천)
**http://localhost:6000/test-page**

→ 모든 기능을 한 페이지에서 테스트할 수 있는 통합 테스트 페이지

### 주요 URL

| 기능 | URL | 설명 |
|------|-----|------|
| **테스트 페이지** | http://localhost:6000/test-page | 통합 테스트 페이지 |
| 메인 | http://localhost:6000/ | 시스템 개요 |
| 로그인 | http://localhost:6000/login | 관리자 로그인 |
| 대시보드 | http://localhost:6000/admin | 관리자 대시보드 |
| 화재정보 입력 | http://localhost:6000/admin/fire-info/create | 화재 정보 등록 |
| 화재정보 목록 | http://localhost:6000/admin/fire-info | 화재 목록 |
| QR 스캔 (301호) | http://localhost:6000/scan/1 | 사용자 QR 스캔 |
| 피난경로 | http://localhost:6000/evacuation-route?location_id=1&fire_id=1 | 피난경로 시각화 |

## 🔑 로그인 정보

```
아이디: admin
비밀번호: admin123
전화번호: 010-1234-5678
```

## 📊 테스트 데이터

시스템이 자동으로 다음 테스트 데이터를 생성했습니다:

### 건물
- **이름**: 테스트 본관
- **주소**: 서울시 강남구 테스트로 123

### 위치 (5개)
1. **3층 301호 강의실** (위도: 37.5665, 경도: 126.9780)
2. **3층 복도** (위도: 37.5666, 경도: 126.9781)
3. **2층 계단실** (위도: 37.5667, 경도: 126.9782)
4. **1층 로비** (위도: 37.5668, 경도: 126.9783)
5. **1층 정문 비상구** (위도: 37.5669, 경도: 126.9784)

### 화재 정보
- **발생 위치**: 3층 301호 강의실
- **온도**: 450°C
- **CO2 농도**: 4000 ppm
- **가시거리**: 3 m
- **위험도**: HIGH (자동 계산)
- **상태**: 활성화됨

## 🧪 테스트 시나리오

### 시나리오 1: 관리자 - 화재 정보 입력

1. **로그인**
   - URL: http://localhost:6000/login
   - 아이디: `admin` / 비밀번호: `admin123`

2. **화재 정보 입력**
   - URL: http://localhost:6000/admin/fire-info/create
   - 건물: 테스트 본관 선택
   - 화재 위치: 3층 - 301호 강의실 선택
   - 온도: `450` (°C)
   - CO2: `4000` (ppm)
   - 가시거리: `3` (m)

3. **실시간 위험도 확인**
   - 입력 중 자동으로 위험도 계산
   - 온도 점수: 30/40
   - CO2 점수: 20/30
   - 가시거리 점수: 15/30
   - **총점: 65/100 → 위험도: HIGH** ⚠️

4. **등록 완료**
   - "화재 정보 등록" 버튼 클릭
   - 자동으로 목록 페이지로 이동

### 시나리오 2: 사용자 - QR 스캔 및 피난

1. **QR 스캔 (3층 복도)**
   - URL: http://localhost:6000/scan/2
   
2. **확인 사항**
   - ✅ 위치 정보 표시: 테스트 본관 - 3층 - 복도
   - ✅ 🔥 화재 경보 배너 (빨간색, 깜박임)
   - ✅ 위험도 표시: HIGH
   - ✅ 화재 데이터: 온도 450°C, CO2 4000ppm, 가시거리 3m
   - ✅ 관리자 연락처 목록

3. **관리자 연락 테스트**
   - **전화 걸기**:
     - "관리자에게 전화하기" 버튼 클릭
     - `tel:010-1234-5678` URI 실행
     - (스마트폰에서는 전화 앱 자동 실행)
   
   - **문자 보내기**:
     - "관리자에게 문자 보내기" 버튼 클릭
     - 메시지 자동 생성:
       ```
       [긴급] 테스트 본관 3층 복도에서 도움이 필요합니다.
       화재 발생! 위험도: HIGH
       ```
     - `sms:010-1234-5678?body=...` URI 실행
     - (스마트폰에서는 SMS 앱 자동 실행)

4. **피난경로 확인**
   - "최적 피난경로 보기" 버튼 클릭
   - 피난경로 페이지로 이동

### 시나리오 3: 피난경로 시각화

1. **피난경로 페이지**
   - URL: http://localhost:6000/evacuation-route?location_id=2&fire_id=1

2. **확인 사항**
   - ✅ 화재 경보 헤더
   - ✅ 안전도 점수 (예: 68점)
   - ✅ 예상 소요시간 (예: 2분 30초)
   - ✅ Leaflet 지도 표시
   - ✅ 경로 마커:
     - 🟢 시작점: 3층 복도
     - 🔵 웨이포인트: 2층 계단실
     - 🔵 웨이포인트: 1층 로비
     - 🔴 비상구: 1층 정문 비상구
   - ✅ 경로 폴리라인 (점선)
   - ✅ 단계별 안내 메시지:
     1. "3층 복도에서 출발합니다"
     2. "2층 계단실을 경유하세요"
     3. "1층 로비를 경유하세요"
     4. "비상구를 통해 건물 밖으로 대피하세요"

3. **추가 기능**
   - "119 신고하기" 버튼 → `tel:119` URI
   - "경로 인쇄하기" 버튼 → 브라우저 인쇄

## ✅ 기능 체크리스트

테스트하면서 확인:

- [ ] **화재정보 입력**: 온도/CO2/가시거리 입력 및 자동 위험도 계산
- [ ] **임시 피난경로 생성**: 화재 회피 + 하층 우선 알고리즘
- [ ] **피난경로 시각화**: 지도에 경로 표시 + 단계별 안내
- [ ] **관리자 전화**: `tel:` URI로 전화 앱 실행
- [ ] **관리자 문자**: `sms:` URI로 SMS 앱 실행 + 메시지 자동 생성
- [ ] **GPS 위치**: 동의 체크 시 현재 위치 표시
- [ ] **QR 코드 생성**: 각 위치별 QR 코드 자동 생성
- [ ] **화재 경보**: 활성 화재 발생 시 경보 배너 표시
- [ ] **안전도 점수**: 피난경로의 안전도 0-100점 계산
- [ ] **예상 시간**: 피난 예상 소요시간 표시

## 🔧 추가 테스트

### API 테스트
```bash
# 시스템 상태 확인
curl http://localhost:6000/test

# 건물별 위치 조회
curl http://localhost:6000/api/locations-by-building/1
```

### 다양한 위치에서 피난경로 테스트

```
301호에서: http://localhost:6000/evacuation-route?location_id=1&fire_id=1
복도에서:   http://localhost:6000/evacuation-route?location_id=2&fire_id=1
계단실에서: http://localhost:6000/evacuation-route?location_id=3&fire_id=1
```

## 📱 모바일 테스트

스마트폰에서 테스트하려면:

1. 같은 네트워크(Wi-Fi)에 연결
2. PC의 로컬 IP 확인: `ifconfig` 또는 `ip addr`
3. 스마트폰 브라우저에서:
   ```
   http://<PC_IP>:6000/scan/1
   ```
4. QR 스캔 페이지에서 전화/문자 버튼 동작 확인

## 🛑 서버 종료

```bash
pkill -f final_app.py
```

## 📂 파일 위치

```
/mnt/user-data/outputs/
├── final_app.py                    # Flask 애플리케이션
├── templates/
│   ├── test_page.html              # 테스트 페이지
│   ├── scan_final.html             # QR 스캔 페이지
│   ├── evacuation_route_final.html # 피난경로 시각화
│   └── admin/
│       ├── fire_info_form.html     # 화재정보 입력
│       └── fire_info_list.html     # 화재정보 목록
├── server.log                      # 서버 로그
└── qr_locations.db                 # SQLite 데이터베이스
```

## 🐛 문제 해결

### 서버가 응답하지 않으면

```bash
# 프로세스 확인
ps aux | grep final_app.py

# 로그 확인
tail -f /mnt/user-data/outputs/server.log

# 서버 재시작
pkill -f final_app.py
cd /mnt/user-data/outputs
python final_app.py
```

### 데이터베이스 초기화

```python
from final_app import app, db
with app.app_context():
    db.drop_all()
    db.create_all()
    print("데이터베이스가 초기화되었습니다.")
```

## 🎉 테스트 완료 후

모든 기능이 정상 동작하는지 확인했다면:

1. **배포 준비**:
   - `final_app.py`를 프로덕션 서버에 배포
   - PostgreSQL 데이터베이스 설정
   - HTTPS 인증서 설정

2. **알고리즘 교체**:
   - `generate_evacuation_route()` 함수를 실제 최적화 알고리즘으로 교체
   - A*, Dijkstra 등 구현

3. **SMS 통합**:
   - Twilio API 추가
   - 자동 SMS 전송 구현

---

**테스트 시작**: http://localhost:6000/test-page

**서버 상태**: ✅ 실행 중 (Port 6000)

**버전**: 1.0 Final

**날짜**: 2026-02-16
