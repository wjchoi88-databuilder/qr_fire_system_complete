#!/bin/bash

echo "🔥 QR 화재 피난 시스템 시작..."

# 가상환경 확인
if [ -d "venv" ]; then
    echo "가상환경 활성화 중..."
    source venv/bin/activate
fi

# 환경변수 설정
export PORT=6000
export FLASK_ENV=development

# 서버 시작
echo ""
echo "============================================"
echo "서버 시작 중... (Port 6000)"
echo "============================================"
echo ""

python final_app.py
