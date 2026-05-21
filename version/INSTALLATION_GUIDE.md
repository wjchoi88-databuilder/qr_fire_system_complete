# 🔥 QR 화재 피난 시스템 - 설치 가이드

## 📦 패키지 내용

```
qr_fire_system_complete/
├── final_app.py                    # Flask 애플리케이션
├── templates/                      # HTML 템플릿
│   ├── test_page.html             # 통합 테스트 페이지
│   ├── scan_final.html            # QR 스캔 페이지
│   ├── evacuation_route_final.html # 피난경로 시각화
│   └── admin/
│       ├── fire_info_form.html    # 화재정보 입력
│       └── fire_info_list.html    # 화재정보 목록
├── requirements.txt                # Python 패키지 목록
├── install.sh                      # 자동 설치 스크립트
├── run_server.sh                   # 서버 실행 스크립트
├── INSTALLATION_GUIDE.md           # 이 문서
├── TEST_GUIDE.md                   # 테스트 가이드
└── 기타 문서들...
```

## 🚀 빠른 설치 (자동)

### 1단계: 압축 해제
```bash
unzip qr_fire_system_complete.zip
cd qr_fire_system_complete
```

### 2단계: 자동 설치 실행
```bash
chmod +x install.sh run_server.sh
bash install.sh
```

설치 스크립트가 자동으로:
- Python 버전 확인
- 가상환경 생성 (선택)
- 필수 패키지 설치
- 데이터베이스 초기화
- 테스트 데이터 생성

### 3단계: 서버 시작
```bash
bash run_server.sh
```

**서버 주소**: http://localhost:6000

---

## 📝 수동 설치

자동 설치가 작동하지 않는 경우:

### 1. 압축 해제
```bash
unzip qr_fire_system_complete.zip
cd qr_fire_system_complete
```

### 2. 가상환경 생성 (권장)
```bash
# Linux/Mac
python3 -m venv venv
source venv/bin/activate

# Windows
python -m venv venv
venv\Scripts\activate
```

### 3. 패키지 설치
```bash
pip install --upgrade pip
pip install -r requirements.txt
```

### 4. 데이터베이스 초기화
```bash
python3 -c "from final_app import app, db; app.app_context().push(); db.create_all(); print('✅ 완료')"
```

또는 Python 인터프리터에서:
```python
from final_app import app, db
with app.app_context():
    db.create_all()
    print("✅ 데이터베이스 생성 완료")
```

### 5. 서버 시작
```bash
python final_app.py
```

서버가 http://localhost:6000 에서 시작됩니다.

---

## 🔑 기본 계정

설치 시 자동으로 생성됩니다:

```
아이디: admin
비밀번호: admin123
전화번호: 010-1234-5678
역할: 관리자
```

---

## 📊 테스트 데이터

자동으로 생성되는 테스트 데이터:

### 건물
- 테스트 본관

### 위치 (5개)
1. 3층 301호 강의실
2. 3층 복도
3. 2층 계단실
4. 1층 로비
5. 1층 정문 비상구

### 화재 정보
- 위치: 301호 강의실
- 온도: 450°C
- CO2: 4000ppm
- 가시거리: 3m
- 위험도: HIGH

---

## 🧪 테스트 시작

### 통합 테스트 페이지 (추천)
**http://localhost:6000/test-page**

모든 기능을 순서대로 테스트할 수 있습니다.

### 주요 URL
- **메인**: http://localhost:6000/
- **로그인**: http://localhost:6000/login
- **대시보드**: http://localhost:6000/admin
- **화재정보 입력**: http://localhost:6000/admin/fire-info/create
- **QR 스캔**: http://localhost:6000/scan/1
- **피난경로**: http://localhost:6000/evacuation-route?location_id=1&fire_id=1

---

## ⚙️ 환경변수 설정 (선택)

`.env` 파일 생성:
```bash
# 데이터베이스 (기본값: SQLite)
DATABASE_URL=sqlite:///qr_locations.db

# PostgreSQL 사용 시
# DATABASE_URL=postgresql://user:password@localhost:5432/dbname

# Secret Key
SECRET_KEY=your-secret-key-here

# 포트 (기본값: 6000)
PORT=6000
```

---

## 🗄️ 데이터베이스

### 기본 설정
- **종류**: SQLite
- **파일**: `qr_locations.db` (자동 생성)
- **위치**: 프로젝트 루트

### PostgreSQL 사용 (프로덕션)
```bash
# 환경변수 설정
export DATABASE_URL="postgresql://user:password@host:5432/dbname"

# 또는 .env 파일에 추가
echo 'DATABASE_URL=postgresql://user:password@host:5432/dbname' > .env

# 서버 시작
python final_app.py
```

---

## 📱 기능 테스트

### 1. 관리자 - 화재정보 입력
1. http://localhost:6000/login 로그인
2. http://localhost:6000/admin/fire-info/create 접속
3. 화재 정보 입력:
   - 온도: 450
   - CO2: 4000
   - 가시거리: 3
4. 실시간 위험도 확인: HIGH

### 2. 사용자 - QR 스캔
1. http://localhost:6000/scan/2 접속
2. 화재 경보 확인
3. "관리자에게 전화하기" 클릭 → tel: URI 동작
4. "관리자에게 문자 보내기" 클릭 → sms: URI 동작
5. "최적 피난경로 보기" 클릭

### 3. 피난경로 시각화
1. 지도에 경로 표시 확인
2. 안전도 점수 확인
3. 단계별 안내 메시지 확인

---

## 🛑 서버 제어

### 서버 종료
```bash
# Ctrl+C (실행 중인 터미널)

# 또는 프로세스 종료
pkill -f final_app.py
```

### 서버 재시작
```bash
bash run_server.sh
```

### 로그 확인
서버 실행 중 콘솔에 표시되거나:
```bash
python final_app.py 2>&1 | tee server.log
```

---

## 🐛 문제 해결

### "ModuleNotFoundError: No module named 'qrcode'"
```bash
pip install -r requirements.txt
```

### "Address already in use" (포트 6000 사용 중)
```bash
# 프로세스 확인
lsof -i :6000

# 프로세스 종료
kill -9 <PID>

# 또는 다른 포트 사용
export PORT=6001
python final_app.py
```

### 데이터베이스 오류
```bash
# 데이터베이스 삭제 후 재생성
rm qr_locations.db

# 재초기화
python -c "from final_app import app, db; app.app_context().push(); db.create_all()"
```

### 템플릿 없음 오류
```bash
# 디렉토리 구조 확인
ls -la templates/
ls -la templates/admin/

# 파일이 없으면 ZIP 압축 다시 해제
```

---

## 📦 배포

### 프로덕션 환경 설정

1. **환경변수 설정**
```bash
export DATABASE_URL="postgresql://user:password@host:5432/dbname"
export SECRET_KEY="$(python -c 'import secrets; print(secrets.token_hex(32))')"
export FLASK_ENV=production
export PORT=6000
```

2. **WSGI 서버 사용** (Gunicorn)
```bash
pip install gunicorn

gunicorn -w 4 -b 0.0.0.0:6000 final_app:app
```

3. **HTTPS 설정**
- Nginx 리버스 프록시 사용
- Let's Encrypt 인증서 설치

---

## 🔒 보안 권장사항

1. **비밀번호 변경**
```python
from final_app import app, db, User
with app.app_context():
    admin = User.query.filter_by(username='admin').first()
    admin.set_password('새로운_강력한_비밀번호')
    db.session.commit()
```

2. **SECRET_KEY 변경**
```bash
export SECRET_KEY="$(python -c 'import secrets; print(secrets.token_hex(32))')"
```

3. **HTTPS 사용** (프로덕션 필수)

4. **Rate Limiting 조정** (필요시 final_app.py 수정)

---

## 📚 추가 문서

- **테스트 가이드**: `TEST_GUIDE.md`
- **상세 가이드**: `UPDATE_GUIDE_FINAL.md`
- **빠른 시작**: `QUICK_START_KR.md`
- **구현 요약**: `IMPLEMENTATION_SUMMARY.md`

---

## 🆘 지원

### 문제 발생 시
1. `TEST_GUIDE.md` 확인
2. 서버 로그 확인
3. 데이터베이스 재생성
4. 패키지 재설치

### 시스템 요구사항
- **Python**: 3.8 이상
- **OS**: Linux, macOS, Windows
- **RAM**: 최소 512MB
- **디스크**: 100MB 이상

---

## ✅ 설치 완료 체크리스트

- [ ] Python 3.8+ 설치 확인
- [ ] 패키지 설치 완료
- [ ] 데이터베이스 초기화 완료
- [ ] 서버 시작 성공
- [ ] http://localhost:6000 접속 가능
- [ ] 관리자 로그인 성공
- [ ] 테스트 페이지 확인
- [ ] QR 스캔 페이지 동작 확인
- [ ] 화재정보 입력 테스트
- [ ] 피난경로 시각화 확인

---

## 🎉 설치 완료!

**테스트 시작**: http://localhost:6000/test-page

**버전**: 1.0 Final  
**포트**: 6000  
**날짜**: 2026-02-16
