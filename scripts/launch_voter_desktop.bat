@echo off
REM Launch DBES Voter Web/PWA as a standalone Desktop App Window on Windows
set "VOTER_URL=http://127.0.0.1:3004"

if exist "%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe" (
    start "" "%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe" --app=%VOTER_URL%
    exit /b 0
)
if exist "%ProgramFiles%\Google\Chrome\Application\chrome.exe" (
    start "" "%ProgramFiles%\Google\Chrome\Application\chrome.exe" --app=%VOTER_URL%
    exit /b 0
)
start "" "%VOTER_URL%"
