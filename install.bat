@echo off
rem BuzzzHub on Windows: finds Python (or offers to install it), prepares a private environment in .venv and puts
rem a shortcut on the Desktop. Nothing is changed outside this folder, apart from that shortcut. Safe to run again.
setlocal
cd /d "%~dp0"
if not exist app.py goto notextracted

set "PY="
call :find
if defined PY goto havepython
echo BuzzzHub needs Python 3.10 or newer, and this computer does not have it.
where winget >nul 2>nul
if errorlevel 1 goto nopython
set "ANSWER="
set /p "ANSWER=Install Python now, from python.org, for your user only? [Y/N] "
if /i not "%ANSWER%"=="Y" goto nopython
call winget install --exact --id Python.Python.3.13 --source winget --scope user --accept-package-agreements --accept-source-agreements
call :find
if not defined PY goto nopython

:havepython
echo Python: %PY%
".venv\Scripts\python.exe" -c "import sys; sys.exit(sys.version_info < (3, 10))" >nul 2>nul
if not errorlevel 1 goto packages
echo Preparing a private Python environment (about a minute)...
call %PY% -m venv --clear .venv
if errorlevel 1 goto failed

:packages
".venv\Scripts\python.exe" -m pip install --quiet --disable-pip-version-check -r requirements.txt
if errorlevel 1 goto failed
".venv\Scripts\python.exe" -c "import webview, server"
if errorlevel 1 goto failed
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0create-shortcut.ps1"
if errorlevel 1 goto failed

echo.
where claude >nul 2>nul
if errorlevel 1 echo Note: the "claude" command was not found. BuzzzHub opens, but live status and messages need Claude Code: https://code.claude.com/docs/en/setup
call :webview
if errorlevel 1 echo Note: Microsoft Edge WebView2 was not found. If the window stays white, install it: https://developer.microsoft.com/microsoft-edge/webview2/
echo Done! Open "BuzzzHub" from the Desktop.
pause
exit /b 0

:find
rem Each candidate has to run: on a new Windows, "python" is only a link to the Microsoft Store.
for %%P in ("py -3" "python" "python3") do if not defined PY call :try %%~P
for /d %%D in ("%LocalAppData%\Programs\Python\Python3*" "%ProgramFiles%\Python3*") do if not defined PY call :try "%%~D\python.exe"
exit /b 0

:try
call %* -c "import sys, venv; sys.exit(sys.version_info < (3, 10))" >nul 2>nul
if not errorlevel 1 set PY=%*
exit /b 0

:webview
for %%K in ("HKLM\SOFTWARE\WOW6432Node" "HKLM\SOFTWARE" "HKCU\Software") do reg query "%%~K\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}" /v pv >nul 2>nul && exit /b 0
exit /b 1

:notextracted
echo Please extract the whole ZIP first (right-click it, "Extract All..."), then run install.bat from the new folder.
pause
exit /b 1

:nopython
echo.
echo Install Python from https://www.python.org/downloads/windows/ and run this file again.
pause
exit /b 1

:failed
echo.
echo The installation did not finish. The lines above say why.
echo Still stuck? Copy them into an issue: https://github.com/andrei-petrache/buzzzhub/issues
pause
exit /b 1
