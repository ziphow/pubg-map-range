@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo 即将删除以下由构建生成的文件夹/文件：
echo   .venv\      (所有 Python 依赖)
echo   build\      (PyInstaller 中间产物)
echo   dist\       (生成的 exe)
echo   *.spec      (打包配置)
echo.
echo 源码和配置不会被删除。
echo.
pause

if exist ".venv"   rmdir /s /q ".venv"
if exist "build"   rmdir /s /q "build"
if exist "dist"    rmdir /s /q "dist"
for %%f in (*.spec) do del /q "%%f"

echo.
echo 清理完成。
pause
