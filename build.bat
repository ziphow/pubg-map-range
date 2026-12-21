@echo off
chcp 65001 >nul
cd /d "%~dp0"

rem 所有依赖都装在项目内的 .venv 文件夹，删除项目文件夹即可全部清除
if not exist ".venv\Scripts\python.exe" (
  echo Creating virtual environment: .venv
  python -m venv .venv
  if errorlevel 1 goto :err
)

echo Installing dependencies into .venv (using Tsinghua mirror)...
set PIP_INDEX_URL=https://pypi.tuna.tsinghua.edu.cn/simple
".venv\Scripts\python.exe" -m pip install --upgrade pip
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto :err

echo Building exe...
".venv\Scripts\python.exe" -m PyInstaller --noconfirm --clean --onefile --windowed ^
  --name "PUBG_Map_Range" ^
  --hidden-import pynput.keyboard._win32 ^
  --hidden-import pynput.mouse._win32 ^
  app.py
if errorlevel 1 goto :err

echo.
echo Done. exe: dist\PUBG_Map_Range.exe
echo All dependencies are inside .venv - delete this folder to remove everything.
pause
exit /b 0

:err
echo.
echo BUILD FAILED.
pause
exit /b 1
