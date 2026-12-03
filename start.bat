@echo off
chcp 65001 >nul
setlocal
title 悠闲二手流转平台 EasySecondHand
cd /d "%~dp0"

echo ============================================
echo    悠闲二手流转平台 EasySecondHand
echo ============================================
echo.

REM ===== 检测可用 Python（真实 python / py 启动器 / 注册表 / 常见目录） =====
set "PYTHON="
call :detect_python
if defined PYTHON goto main

REM ===== 未检测到：自动下载并安装 =====
echo [自动安装] 未检测到可用的 Python，正在自动下载并安装（约 2 分钟，需联网）...
call :download_python
if errorlevel 1 goto download_fail
echo 正在静默安装 Python，请勿关闭本窗口...
"%TEMP%\python-3.12.8-amd64.exe" /quiet InstallAllUsers=0 PrependPath=0 Include_pip=1 Include_test=0 Include_launcher=0 TargetDir="%LOCALAPPDATA%\Programs\Python\Python312"
del "%TEMP%\python-3.12.8-amd64.exe" >nul 2>&1
call :detect_python
if not defined PYTHON goto install_fail
echo Python 安装完成，正在重新启动本脚本...
start "" "%~f0"
exit /b 0

:main
echo 检测到可用 Python: %PYTHON%
"%PYTHON%" --version
echo.
echo [1/2] 正在安装依赖，首次运行较慢，请耐心等待...
"%PYTHON%" -m pip install -r requirements.txt
if errorlevel 1 "%PYTHON%" -m pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
if errorlevel 1 goto piperr
echo [2/2] 正在启动服务，约 10 秒后自动打开浏览器...
echo    C端商城    : http://127.0.0.1:8000/
echo    运营控制台  : http://127.0.0.1:8000/admin
echo    演示账号    : admin / service / demo / seller   密码均为 p@ssw0rd
echo    看到 Uvicorn running 即启动成功；关闭本窗口即停止服务
echo.
start "" /min cmd /c "ping -n 11 127.0.0.1 >nul & start http://127.0.0.1:8000/"
"%PYTHON%" run.py
echo.
echo 服务已退出。若上方有红色报错，请截图或复制发给我。
pause
exit /b 0

REM ================= 子程序：检测 Python =================
:detect_python
set "PYTHON="
python -c "import sys" >nul 2>&1
if not errorlevel 1 for /f "delims=" %%p in ('python -c "import sys; print(sys.executable)"') do set "PYTHON=%%p"
if defined PYTHON exit /b 0
py -3 -c "import sys" >nul 2>&1
if not errorlevel 1 for /f "delims=" %%p in ('py -3 -c "import sys; print(sys.executable)"') do set "PYTHON=%%p"
if defined PYTHON exit /b 0
for /f "tokens=3*" %%a in ('reg query "HKCU\Software\Python\PythonCore\3.13\InstallPath" /ve 2^>nul ^| find "REG_SZ"') do if exist "%%a%%b\python.exe" set "PYTHON=%%a%%b\python.exe"
if defined PYTHON exit /b 0
for /f "tokens=3*" %%a in ('reg query "HKCU\Software\Python\PythonCore\3.12\InstallPath" /ve 2^>nul ^| find "REG_SZ"') do if exist "%%a%%b\python.exe" set "PYTHON=%%a%%b\python.exe"
if defined PYTHON exit /b 0
for /f "tokens=3*" %%a in ('reg query "HKCU\Software\Python\PythonCore\3.11\InstallPath" /ve 2^>nul ^| find "REG_SZ"') do if exist "%%a%%b\python.exe" set "PYTHON=%%a%%b\python.exe"
if defined PYTHON exit /b 0
for /f "tokens=3*" %%a in ('reg query "HKCU\Software\Python\PythonCore\3.10\InstallPath" /ve 2^>nul ^| find "REG_SZ"') do if exist "%%a%%b\python.exe" set "PYTHON=%%a%%b\python.exe"
if defined PYTHON exit /b 0
for /d %%d in ("%LOCALAPPDATA%\Programs\Python\Python*") do if exist "%%d\python.exe" set "PYTHON=%%d\python.exe"
if defined PYTHON exit /b 0
for %%d in ("C:\Python313\python.exe" "C:\Python312\python.exe" "C:\Python311\python.exe" "C:\Python310\python.exe") do if exist "%%d" set "PYTHON=%%~d"
if defined PYTHON exit /b 0
exit /b 1

REM ================= 子程序：下载 Python =================
:download_python
if exist "%TEMP%\python-3.12.8-amd64.exe" exit /b 0
curl.exe -L -s -o "%TEMP%\python-3.12.8-amd64.exe" "https://www.python.org/ftp/python/3.12.8/python-3.12.8-amd64.exe" >nul 2>&1
if exist "%TEMP%\python-3.12.8-amd64.exe" exit /b 0
powershell -NoProfile -ExecutionPolicy Bypass -Command "[Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12; Invoke-WebRequest -UseBasicParsing -Uri 'https://www.python.org/ftp/python/3.12.8/python-3.12.8-amd64.exe' -OutFile '%TEMP%\python-3.12.8-amd64.exe'"
if exist "%TEMP%\python-3.12.8-amd64.exe" exit /b 0
exit /b 1

:download_fail
echo [错误] Python 下载失败，请检查网络后重试，或手动到 https://www.python.org/downloads/ 安装。
pause
exit /b 1

:install_fail
echo [错误] Python 安装失败，请手动到 https://www.python.org/downloads/ 安装并勾选 Add to PATH。
pause
exit /b 1

:piperr
echo [错误] 依赖安装失败，请检查网络连接后重试。
pause
exit /b 1
