@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Installing dependencies...
python -m pip install -r requirements.txt
echo Building exe...
python -m PyInstaller --noconfirm --clean --onefile --windowed ^
  --name "PUBG_Map_Range" ^
  --hidden-import pynput.keyboard._win32 ^
  --hidden-import pynput.mouse._win32 ^
  app.py
echo.
echo Done. exe located in dist\PUBG_Map_Range.exe
pause
