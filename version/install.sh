#!/bin/bash

echo "🔥 QR 화재 피난 시스템 설치 시작..."
echo "============================================"

# Python 버전 확인
echo ""
echo "1️⃣ Python 버전 확인..."
python3 --version || python --version

# 가상환경 생성 (선택사항)
read -p "가상환경을 생성하시겠습니까? (y/n): " create_venv
if [ "$create_venv" = "y" ]; then
    echo ""
    echo "2️⃣ 가상환경 생성..."
    python3 -m venv venv || python -m venv venv
    echo "가상환경 활성화..."
    source venv/bin/activate
else
    echo ""
    echo "2️⃣ 가상환경 건너뛰기..."
fi

# 패키지 설치
echo ""
echo "3️⃣ 패키지 설치 중..."
pip install --upgrade pip
pip install -r requirements.txt

# 데이터베이스 초기화
echo ""
echo "4️⃣ 데이터베이스 초기화..."
python3 -c "
from final_app import app, db
with app.app_context():
    db.create_all()
    print('✅ 데이터베이스 테이블 생성 완료')
" || python -c "
from final_app import app, db
with app.app_context():
    db.create_all()
    print('✅ 데이터베이스 테이블 생성 완료')
"

# 설정 안내
echo ""
echo "============================================"
echo "✅ 설치 완료!"
echo "============================================"
echo ""
echo "📌 다음 명령어로 서버를 시작하세요:"
echo ""
if [ "$create_venv" = "y" ]; then
    echo "   source venv/bin/activate  # 가상환경 활성화"
fi
echo "   python final_app.py"
echo ""
echo "또는:"
echo "   bash run_server.sh"
echo ""
echo "============================================"
echo "🌐 서버 주소: http://localhost:6000"
echo "🔑 관리자: admin / admin123"
echo "📋 테스트: http://localhost:6000/test-page"
echo "============================================"
