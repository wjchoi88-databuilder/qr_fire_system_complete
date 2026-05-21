# 🔥 QR 화재 피난 시스템 v1.0

## 📋 개요

QR 코드 기반 위치 관리 시스템에 화재 정보 입력 및 최적 피난경로 안내 기능을 통합한 종합 솔루션입니다.

## ✨ 주요 기능

### 1️⃣ 화재 정보 관리
- 온도(°C), CO2 농도(ppm), 가시거리(m) 입력
- **자동 위험도 계산**: LOW → MEDIUM → HIGH → CRITICAL
- 실시간 점수 미리보기
- 화재 활성화/종료 관리

### 2️⃣ 임시 최적 피난경로 생성
- 화재 위치 회피 알고리즘
- 하층 우선 경로 선택
- 비상구/안전지대로 안내
- **알고리즘 교체 가능** (데모용 → 실제 A*/Dijkstra)

### 3️⃣ 피난경로 시각화
- Leaflet 지도에 경로 표시
- 시작점(🟢), 웨이포인트(🔵), 비상구(🔴) 마커
- 안전도 점수 (0-100점)
- 예상 소요시간
- 단계별 안내 메시지

### 4️⃣ 사용자 QR 스캔
- 위치 정보 확인
- 화재 경보 표시
- **관리자 연락 기능**:
  - `tel:` URI로 전화 앱 실행
  - `sms:` URI로 문자 앱 실행 + 메시지 자동 생성
- GPS 위치 동의 및 추적

### 5️⃣ 관리자 기능
- 건물/위치 관리
- QR 코드 생성 및 다운로드
- 엑셀 일괄 업로드
- 스캔 로그 조회
- 대시보드 및 통계

## 🚀 빠른 시작

### 설치
```bash
# 1. 압축 해제
unzip qr_fire_system_complete.zip
cd qr_fire_system_complete

# 2. 자동 설치
chmod +x install.sh run_server.sh
bash install.sh

# 3. 서버 시작
bash run_server.sh
```

### 접속
- **서버**: http://localhost:6000
- **테스트 페이지**: http://localhost:6000/test-page
- **로그인**: admin / admin123

## 📦 패키지 구성

```
qr_fire_system_complete/
├── final_app.py                    # Flask 애플리케이션 (39KB)
├── templates/                      # HTML 템플릿
│   ├── test_page.html             # 통합 테스트 페이지
│   ├── scan_final.html            # QR 스캔 (사용자)
│   ├── evacuation_route_final.html # 피난경로 시각화
│   └── admin/
│       ├── fire_info_form.html    # 화재정보 입력
│       └── fire_info_list.html    # 화재정보 목록
├── requirements.txt                # Python 패키지
├── install.sh                      # 자동 설치 스크립트
├── run_server.sh                   # 서버 실행 스크립트
├── README.md                       # 이 문서
├── INSTALLATION_GUIDE.md           # 상세 설치 가이드
├── TEST_GUIDE.md                   # 테스트 가이드
├── QUICK_START_KR.md               # 빠른 시작
├── UPDATE_GUIDE_FINAL.md           # 통합 가이드
└── IMPLEMENTATION_SUMMARY.md       # 구현 요약
```

## 💻 시스템 요구사항

- **Python**: 3.8 이상
- **OS**: Linux, macOS, Windows
- **RAM**: 최소 512MB
- **디스크**: 100MB 이상

## 📊 자동 생성 테스트 데이터

### 관리자 계정
- 아이디: `admin`
- 비밀번호: `admin123`
- 전화번호: `010-1234-5678`

### 건물 및 위치
- 테스트 본관 (5개 위치)
  - 3층: 301호 강의실, 복도
  - 2층: 계단실
  - 1층: 로비, 정문 비상구

### 화재 정보
- 위치: 301호
- 온도: 450°C
- CO2: 4000ppm
- 가시거리: 3m
- 위험도: HIGH

## 🧪 테스트 시나리오

### 1. 관리자 테스트
1. 로그인 → 화재정보 입력
2. 실시간 위험도 계산 확인
3. 화재 목록 조회

### 2. 사용자 테스트
1. QR 스캔 → 위치 확인
2. 화재 경보 확인
3. 관리자 전화/문자 테스트
4. 피난경로 확인

### 3. 피난경로 테스트
1. 지도에서 경로 확인
2. 안전도 점수 확인
3. 단계별 안내 확인

## 🔧 커스터마이징

### 알고리즘 교체
`final_app.py`의 `generate_evacuation_route()` 함수를 실제 최적화 알고리즘으로 교체:

```python
def generate_evacuation_route(start_location, fire_info):
    # TODO: A*, Dijkstra 등 실제 알고리즘 구현
    pass
```

### 데이터베이스 변경
```bash
# PostgreSQL 사용
export DATABASE_URL="postgresql://user:pass@host:5432/db"
python final_app.py
```

### SMS 자동 전송 (Twilio)
```python
from twilio.rest import Client
# SMS 전송 로직 추가
```

## 📚 문서

| 문서 | 설명 |
|------|------|
| **README.md** | 프로젝트 개요 (이 문서) |
| **INSTALLATION_GUIDE.md** | 상세 설치 가이드 |
| **TEST_GUIDE.md** | 테스트 시나리오 및 체크리스트 |
| **QUICK_START_KR.md** | 5분 빠른 시작 |
| **UPDATE_GUIDE_FINAL.md** | 전체 통합 가이드 |
| **IMPLEMENTATION_SUMMARY.md** | 구현 완료 요약 |

## 🐛 문제 해결

### 포트 충돌
```bash
export PORT=6001
python final_app.py
```

### 패키지 오류
```bash
pip install -r requirements.txt
```

### 데이터베이스 초기화
```bash
rm qr_locations.db
python -c "from final_app import app, db; app.app_context().push(); db.create_all()"
```

## 🔒 보안

### 프로덕션 배포 전
1. SECRET_KEY 변경
2. 관리자 비밀번호 변경
3. HTTPS 설정
4. Rate Limiting 조정

## 📞 지원

- **테스트 페이지**: http://localhost:6000/test-page
- **API 테스트**: http://localhost:6000/test
- **문서**: 위 "문서" 섹션 참조

## 📝 라이선스

MIT License

## 🎯 로드맵

### 현재 버전 (v1.0)
- ✅ 화재정보 입력 및 자동 위험도 계산
- ✅ 임시 피난경로 생성 (데모)
- ✅ 피난경로 시각화
- ✅ QR 스캔 및 관리자 연락
- ⏳ SMS 자동 전송 (추후 업데이트)

### 향후 계획
- 🔜 실제 최적화 알고리즘 (A*, Dijkstra)
- 🔜 Twilio SMS 통합
- 🔜 실시간 센서 데이터 연동
- 🔜 다국어 지원
- 🔜 모바일 앱

## 👥 기여

이슈 및 PR 환영합니다!

## 📅 버전

- **버전**: 1.0 Final
- **날짜**: 2026-02-16
- **포트**: 6000 (기본값)

---

**시작하기**: `bash install.sh`  
**테스트**: http://localhost:6000/test-page  
**문의**: 문서 참조
