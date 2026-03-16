@echo off
REM Windows 启动脚本
echo ========================================
echo 多团队协作办公室系统
echo ========================================
echo.

REM 检查 Python
python --version >nul 2>&1
if errorlevel 1 (
    echo 错误: 未找到 Python
    echo 请先安装 Python 3.8 或更高版本
    pause
    exit /b 1
)

echo 正在启动系统...
echo.

REM 启动 Python 脚本
python start.py

pause
