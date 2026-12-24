@echo off
chcp 866 >nul
title Интернет-аптека
cd /d "%~dp0"

if not exist "app\main.py" (
  echo ОШИБКА: не найдена папка app. Сначала полностью распакуйте архив.
  goto end
)

rem Окружение, скопированное с другого компьютера, не работает: проверяем его.
".venv\Scripts\python.exe" -c "import fastapi, uvicorn, sqlalchemy, jinja2, jwt" >nul 2>nul
if not errorlevel 1 goto start

set "PY="
py -3 -c "import sys; sys.exit(sys.version_info < (3, 10))" >nul 2>nul
if not errorlevel 1 set "PY=py -3"
if defined PY goto install
python -c "import sys; sys.exit(sys.version_info < (3, 10))" >nul 2>nul
if not errorlevel 1 set "PY=python"
if defined PY goto install
echo ОШИБКА: на компьютере нет Python 3.10 или новее.
echo 1. Скачайте его с https://www.python.org/downloads/
echo 2. При установке поставьте галочку "Add python.exe to PATH".
echo 3. Запустите этот файл ещё раз.
goto end

:install
echo Первый запуск: устанавливаю зависимости. Нужен интернет, подождите...
%PY% -m venv --clear .venv
if errorlevel 1 (
  echo ОШИБКА: не удалось создать окружение. Скопируйте папку на рабочий стол и повторите.
  goto end
)
".venv\Scripts\python.exe" -m pip install -q --disable-pip-version-check -r requirements.txt
if errorlevel 1 (
  echo ОШИБКА: зависимости не установились. Проверьте интернет и повторите.
  goto end
)

:start
echo Сайт: http://127.0.0.1:8000  Не закрывайте это окно.
start "" /b cmd /c "ping -n 4 127.0.0.1 >nul & start http://127.0.0.1:8000"
".venv\Scripts\python.exe" -m uvicorn app.main:app

:end
echo.
pause
