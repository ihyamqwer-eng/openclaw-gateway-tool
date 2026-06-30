@echo off
chcp 65001 >nul 2>&1
setlocal EnableDelayedExpansion

set LOG=%~dp0restart-log.txt
set PORT=18789

echo [%time%] ===== Gateway Restart ===== > "%LOG%"

:: Step 1: Stop gateway
echo [%time%] Stopping gateway... >> "%LOG%"
openclaw gateway stop >> "%LOG%" 2>&1
timeout /t 3 /nobreak >nul

:: Step 2: Kill remaining processes on port
echo [%time%] Killing remaining processes... >> "%LOG%"
for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":%PORT%" ^| findstr LISTENING') do (
    echo [%time%]   Kill PID: %%a >> "%LOG%"
    taskkill /PID %%a /F >nul 2>&1
)
timeout /t 2 /nobreak >nul

:: Step 3: Start gateway
echo [%time%] Starting gateway... >> "%LOG%"
openclaw gateway start >> "%LOG%" 2>&1

:: Step 4: Verify with TCP check
timeout /t 5 /nobreak >nul
echo [%time%] Verifying... >> "%LOG%"

set RETRY=0
:CHECK_LOOP
if !RETRY! GEQ 20 goto FAIL
powershell -Command "$t=New-Object Net.Sockets.TcpClient;try{$t.Connect('127.0.0.1',%PORT%);$t.Close();exit 0}catch{exit 1}" >nul 2>&1
if !ERRORLEVEL!==0 goto OK
set /a RETRY+=1
timeout /t 1 /nobreak >nul
goto CHECK_LOOP

:OK
echo [%time%] Gateway OK on port %PORT% >> "%LOG%"
echo [%time%] ===== Done ===== >> "%LOG%"
goto END

:FAIL
echo [%time%] FAILED - gateway not responding >> "%LOG%"
echo [%time%] ===== FAILED ===== >> "%LOG%"

:END
endlocal
