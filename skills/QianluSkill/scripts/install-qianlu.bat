@echo off
setlocal EnableExtensions
rem NoProfile 避免加载用户 PS 配置；ExecutionPolicy Bypass 仅限本次脚本执行，不影响系统策略

set "SCRIPT_DIR=%~dp0"
set "LOCAL_PS1=%SCRIPT_DIR%install-qianlu.ps1"

if exist "%LOCAL_PS1%" goto run_local

:download_remote
set "PS1_URL=https://res.qianlu.net/cli/latest/install-qianlu.ps1"
set "TEMP_PS1=%TEMP%\install-qianlu-%RANDOM%%RANDOM%.ps1"

echo Downloading qianlu installer...
curl -fsSL -o "%TEMP_PS1%" "%PS1_URL%?t=%RANDOM%%RANDOM%"
if errorlevel 1 (
    echo Failed to download installer from %PS1_URL%
    exit /b 1
)

echo Running installer...
powershell -NoProfile -ExecutionPolicy Bypass -File "%TEMP_PS1%" %*
set "EXIT_CODE=%ERRORLEVEL%"
del "%TEMP_PS1%" 2>nul
exit /b %EXIT_CODE%

:run_local
powershell -NoProfile -ExecutionPolicy Bypass -File "%LOCAL_PS1%" %*
exit /b %ERRORLEVEL%
