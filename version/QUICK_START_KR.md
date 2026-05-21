# QR 화재 피난 시스템 - 빠른 시작 가이드

## ✨ 구현된 기능

### 1️⃣ 화재 정보 입력
- 온도(°C), CO2 농도(ppm), 가시거리(m) 입력
- **자동 위험도 계산**: LOW → MEDIUM → HIGH → CRITICAL
- 실시간 점수 미리보기

### 2️⃣ 임시 최적 피난경로 생성
- 화재 위치 회피
- 하층 우선 경로
- 비상구로 안내
- **알고리즘 교체 가능** (데모용 → 실제 A*/Dijkstra)

### 3️⃣ 피난경로 시각화
- Leaflet 지도에 경로 표시
- 단계별 안내 메시지
- 안전도 점수 (0-100점)
- 예상 소요시간

### 4️⃣ 사용자 QR 스캔 페이지
- 위치 정보 확인
- **관리자 전화/문자 전송** (`tel:`, `sms:` URI 사용)
- 화재 발생 시 피난경로 버튼 표시
- GPS 위치 동의 체크박스

### 5️⃣ SMS 기능
- 현재: 브라우저 기본 기능 사용 (수동 전송)
- 추후: Twilio API 통합 예정

## 📦 패키지 내용

```
qr_fire_system_complete.zip
├── final_app.py                          # 통합 Flask 앱
├── templates/
│   ├── scan_final.html                   # QR 스캔 페이지
│   ├── evacuation_route_final.html       # 피난경로 시각화
│   └── admin/
│       ├── fire_info_form.html           # 화재정보 입력
│       └── fire_info_list.html           # 화재정보 목록
└── UPDATE_GUIDE_FINAL.md                 # 상세 가이드
```

## 🚀 5분 빠른 시작

### 1단계: 파일 배치

```bash
# ZIP 압축 해제
unzip qr_fire_system_complete.zip

# 기존 프로젝트에 통합
cp final_app.py /your/project/app.py
cp -r templates/* /your/project/templates/
```

### 2단계: 환경변수 설정

```bash
# .env 파일 생성
cat > .env << EOF
DBUILDER_DATABASE_URL=postgresql://user:pass@host:5432/dbname
SECRET_KEY=your-secret-key-here
EOF
```

### 3단계: DB 마이그레이션

```bash
python
>>> from app import app, db
>>> with app.app_context():
...     db.create_all()
...     print("✅ 테이블 생성 완료")
```

### 4단계: 관리자 전화번호 설정

```bash
python
>>> from app import app, db, User
>>> with app.app_context():
...     admin = User.query.filter_by(username='admin').first()
...     admin.phone = '010-1234-5678'
...     db.session.commit()
...     print(f"✅ 관리자 전화번호: {admin.phone}")
```

### 5단계: 실행

```bash
python app.py
# 서버 시작: http://localhost:5000
```

## 📱 사용 시나리오

### 관리자: 화재 신고

1. 로그인 (`http://localhost:5000/login`)
2. "화재 정보 입력" 클릭 (`/admin/fire-info/create`)
3. 입력:
   - 건물: `본관`
   - 온도: `450°C`
   - CO2: `4000 ppm`
   - 가시거리: `3 m`
4. 위험도 자동 계산: **HIGH** ⚠️
5. "화재 정보 등록" 클릭

### 사용자: QR 스캔 및 대피

1. QR 코드 스캔 → `/scan/<location_id>` 페이지 열림
2. 화재 경보 확인 ⚠️
3. "최적 피난경로 보기" 클릭
4. 지도에서 경로 확인:
   - 🟢 시작점
   - 🔵 웨이포인트
   - 🔴 비상구
5. 단계별 안내:
   - "3층 복도를 경유하세요"
   - "2층 계단실을 경유하세요"
   - "비상구를 통해 건물 밖으로 대피하세요"

### 사용자: 긴급 연락

1. QR 스캔 페이지에서 "관리자에게 전화하기" 클릭
2. 등록된 관리자 선택
3. 전화 앱 자동 실행 → 통화

또는

1. "관리자에게 문자 보내기" 클릭
2. SMS 앱에 자동 메시지 생성:
   ```
   [긴급] 본관 3층 301호에서 도움이 필요합니다.
   화재 발생! 위험도: HIGH
   ```
3. 전송 버튼 클릭

## 🎯 핵심 기능 설명

### 화재 위험도 자동 계산

```python
# 점수 기반 위험도
0-39점   → LOW (녹색)
40-59점  → MEDIUM (노란색)
60-79점  → HIGH (주황색)
80-100점 → CRITICAL (빨간색, 깜박임)

# 점수 산출 (최대 100점)
온도 점수 (최대 40점):
  - 600°C 이상: 40점
  - 400-599°C: 30점
  - 200-399°C: 20점
  - 200°C 미만: 10점

CO2 점수 (최대 30점):
  - 5000ppm 이상: 30점
  - 3000-4999ppm: 20점
  - 1000-2999ppm: 10점
  - 1000ppm 미만: 5점

가시거리 점수 (최대 30점):
  - 2m 이하: 30점
  - 2-5m: 20점
  - 5-10m: 10점
  - 10m 초과: 5점
```

### 피난경로 알고리즘 (데모용)

```python
# 현재 구현 (데모)
1. 화재 위치 파악
2. 화재 반대 방향 선택
3. 하층으로 이동 (층수 오름차순 정렬)
4. 최대 3개 웨이포인트
5. 비상구/안전지대로 안내

# 추후 업데이트 방향
- A* 알고리즘 적용
- 실시간 센서 데이터 연동
- 복수 경로 제시
- 혼잡도 고려
```

### 관리자 연락 기능

```javascript
// 전화 걸기
window.location.href = `tel:010-1234-5678`;
// → 스마트폰 전화 앱 실행

// 문자 보내기
const message = "[긴급] 위치정보...";
window.location.href = `sms:010-1234-5678?body=${encodeURIComponent(message)}`;
// → 스마트폰 SMS 앱 실행 + 메시지 자동 입력
```

## 🔧 커스터마이징

### 알고리즘 교체

`final_app.py`의 `generate_evacuation_route()` 함수:

```python
def generate_evacuation_route(start_location, fire_info):
    """
    ⚠️ 여기를 실제 최적화 알고리즘으로 교체하세요
    """
    # TODO: A* 알고리즘 구현
    # TODO: 실시간 센서 데이터 연동
    # TODO: 장애물 회피 로직
    
    waypoints = [...]  # 경로 데이터
    safety_score = ...  # 안전도 점수
    estimated_time = ...  # 예상 시간
    
    return {
        'waypoints': waypoints,
        'safety_score': safety_score,
        'estimated_time': estimated_time
    }
```

### 위험도 계산 조정

`FireInfo.calculate_severity()` 메서드 수정:

```python
def calculate_severity(self):
    # 점수 가중치 조정
    temp_weight = 0.5  # 온도 가중치
    co2_weight = 0.3   # CO2 가중치
    vis_weight = 0.2   # 가시거리 가중치
    
    # 커스텀 로직...
```

## ⚠️ 주의사항

1. **GPS 좌표**: 위치 데이터에 `latitude`, `longitude` 필수
2. **관리자 전화번호**: `users.phone` 컬럼 설정 필수
3. **HTTPS**: GPS 위치 정보 사용 시 HTTPS 필수
4. **SMS**: 현재는 브라우저 기본 기능 (수동 전송)

## 📞 테스트 체크리스트

- [ ] 관리자 로그인 성공
- [ ] 화재 정보 입력 및 위험도 계산
- [ ] QR 코드 스캔 페이지 접근
- [ ] 화재 경보 표시 확인
- [ ] 관리자 연락처 표시
- [ ] 전화 버튼 클릭 → 전화 앱 실행
- [ ] 문자 버튼 클릭 → SMS 앱 실행
- [ ] 피난경로 버튼 클릭
- [ ] 지도에서 경로 확인
- [ ] GPS 위치 표시 (동의 체크 시)

## 🆘 문제 해결

### "관리자 연락처가 없습니다"

```python
# Python 인터프리터
admin = User.query.filter_by(role='admin').first()
admin.phone = '010-1234-5678'
db.session.commit()
```

### 지도가 표시되지 않음

```sql
-- 좌표 누락 확인
SELECT id, place_name, latitude, longitude 
FROM locations 
WHERE latitude IS NULL OR longitude IS NULL;

-- 수동 업데이트
UPDATE locations 
SET latitude = 37.5665, longitude = 126.9780 
WHERE id = 1;
```

### 피난경로 생성 실패

```python
# 화재 정보 활성화 확인
fire = FireInfo.query.filter_by(is_active=True).first()
print(f"Active fire: {fire}")

# 로그 확인
tail -f app.log
```

## 📚 추가 문서

- **상세 가이드**: `UPDATE_GUIDE_FINAL.md`
- **API 문서**: `/admin` → 대시보드 → API 문서
- **DB 스키마**: 상세 가이드 참조

## 🎉 완료!

이제 QR 코드 위치 시스템에 화재 피난 기능이 통합되었습니다.

**다음 단계**:
1. 실제 데이터 입력 (건물, 위치, GPS 좌표)
2. 관리자 계정 설정
3. 화재 시나리오 테스트
4. 알고리즘 교체 (선택사항)
5. Twilio SMS 통합 (선택사항)

---

**버전**: 1.0  
**문의**: 상세 가이드 참조  
**라이선스**: MIT
