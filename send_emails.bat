@echo off
rem Однократная отправка готовых писем из почтовой очереди (этап 6).
rem Для регулярной отправки добавьте этот файл в Планировщик заданий Windows.
rem Параметры команды пробрасываются: send_emails.bat --batch 50
rem После выполнения окно остаётся открытым, чтобы можно было посмотреть
rem итог и закрыть его вручную. Для Планировщика заданий запускайте с
rem параметром --no-pause, иначе задание будет ждать нажатия клавиши.
cd /d "%~dp0"
rem UTF-8 в консоли, чтобы вывод писем и логов с кириллицей не ломался.
chcp 65001 >nul
set PYTHONUTF8=1
setlocal enabledelayedexpansion

rem Разбор параметров: --no-pause отключает финальную паузу и не
rem передаётся команде. Подстановка строк в cmd для пустых переменных
rem работает непредсказуемо, поэтому разбор — через цикл FOR.
set "PAUSE_AT_END=1"
set "ARGS="
for %%A in (%*) do (
    if /i "%%~A"=="--no-pause" (
        set "PAUSE_AT_END=0"
    ) else (
        set "ARGS=!ARGS! %%~A"
    )
)

venv\Scripts\python.exe manage.py send_order_emails %ARGS%
set "EXITCODE=%ERRORLEVEL%"

if "%PAUSE_AT_END%"=="1" pause
endlocal & exit /b %EXITCODE%
