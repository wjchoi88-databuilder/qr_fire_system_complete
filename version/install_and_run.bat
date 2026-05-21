@echo off
echo ========================================
echo QR ?? ?? ??? ?? ? ??
echo ========================================
echo.

cd /d "%~dp0"

echo [1/5] ?? ???? ??...
if exist venv rmdir /s /q venv

echo [2/5] ???? ??...
python -m venv venv

echo [3/5] ???? ???...
call venv\Scripts\activate.bat

echo [4/5] ??? ??...
pip install --upgrade pip
pip install Flask Flask-SQLAlchemy Flask-Login Flask-Limiter qrcode[pil] pandas openpyxl Pillow Werkzeug SQLAlchemy

echo [5/5] ?? ??...
python -c "import qrcode; print('? qrcode ?? ??!')"

echo.
echo ========================================
echo ?? ??! ?? ?? ?...
echo ========================================
echo.

python final_app.py
pause
