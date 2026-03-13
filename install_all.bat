@echo off
chcp 1251 >nul
title R2 Online AI Bot - Установка всего необходимого
color 0A

echo ==================================================
echo    УСТАНОВКА ВСЕГО НЕОБХОДИМОГО ДЛЯ R2 AI BOT
echo ==================================================
echo.

:: ==================================================
:: 1. ПРОВЕРКА WINDOWS
:: ==================================================
echo [1/7] Проверка системы...

ver | find "10.0" >nul
if %errorlevel% equ 0 (
    echo   ✓ Windows 10/11 обнаружена
) else (
    echo   ⚠ Не удалось определить версию Windows
)

:: ==================================================
:: 2. ПРОВЕРКА И УСТАНОВКА PYTHON
:: ==================================================
echo.
echo [2/7] Проверка Python...

python --version >nul 2>&1
if %errorlevel% equ 0 (
    python --version
    echo   ✓ Python уже установлен
) else (
    echo   ✗ Python не найден
    echo   Скачивание Python 3.9.13...
    
    if not exist "temp" mkdir temp
    cd temp
    
    powershell -Command "Invoke-WebRequest -Uri 'https://www.python.org/ftp/python/3.9.13/python-3.9.13-amd64.exe' -OutFile 'python-installer.exe'"
    
    if exist "python-installer.exe" (
        echo   Установка Python...
        start /wait python-installer.exe /quiet InstallAllUsers=1 PrependPath=1 Include_test=0
        echo   ✓ Python установлен
        cd ..
    ) else (
        echo   ✗ Ошибка загрузки Python
        echo   Скачайте вручную с python.org
        pause
        exit /b 1
    )
)

:: ==================================================
:: 3. ПРОВЕРКА CUDA (ОПЦИОНАЛЬНО)
:: ==================================================
echo.
echo [3/7] Проверка CUDA (для GPU)...

nvidia-smi >nul 2>&1
if %errorlevel% equ 0 (
    nvidia-smi --query-gpu=name --format=csv,noheader
    echo   ✓ NVIDIA GPU обнаружена
    echo   Рекомендуется установить CUDA Toolkit 11.8+
    echo   Скачать: https://developer.nvidia.com/cuda-downloads
    set USE_CUDA=1
) else (
    echo   ⚠ NVIDIA GPU не найдена, будет использован CPU
    set USE_CUDA=0
)

:: ==================================================
:: 4. СОЗДАНИЕ ВИРТУАЛЬНОГО ОКРУЖЕНИЯ
:: ==================================================
echo.
echo [4/7] Создание виртуального окружения...

if not exist "venv" (
    python -m venv venv
    echo   ✓ Виртуальное окружение создано
) else (
    echo   ✓ Виртуальное окружение уже существует
)

:: Активация
call venv\Scripts\activate.bat

:: ==================================================
:: 5. ОБНОВЛЕНИЕ PIP
:: ==================================================
echo.
echo [5/7] Обновление pip...

python -m pip install --upgrade pip >nul 2>&1
echo   ✓ pip обновлен

:: ==================================================
:: 6. УСТАНОВКА ЗАВИСИМОСТЕЙ
:: ==================================================
echo.
echo [6/7] Установка зависимостей (это займет 5-10 минут)...

:: Создаем requirements.txt если его нет
if not exist "requirements.txt" (
    echo Создание requirements.txt...
    copy con requirements.txt
    (вставьте содержимое requirements.txt из раздела 5)
    ^Z
)

:: Установка
if "%USE_CUDA%"=="1" (
    echo   Установка с поддержкой CUDA...
    pip install torch==2.0.0+cu118 torchvision==0.15.0+cu118 --index-url https://download.pytorch.org/whl/cu118
    pip install -r requirements.txt
) else (
    echo   Установка CPU версии...
    pip install -r requirements.txt
)

if %errorlevel% equ 0 (
    echo   ✓ Все зависимости установлены
) else (
    echo   ✗ Ошибка установки зависимостей
    echo   Попробуйте установить вручную: pip install -r requirements.txt
)

:: ==================================================
:: 7. ПРОВЕРКА УСТАНОВКИ
:: ==================================================
echo.
echo [7/7] Проверка установки...

echo   Проверка PyTorch:
python -c "import torch; print('   PyTorch:', torch.__version__); print('   CUDA доступна:', torch.cuda.is_available())"

echo.
echo   Проверка OpenCV:
python -c "import cv2; print('   OpenCV:', cv2.__version__)"

echo.
echo   Проверка YOLO:
python -c "from ultralytics import YOLO; print('   YOLO Ultralytics: OK')" 2>nul
if %errorlevel% neq 0 (
    echo   ⚠ YOLO не импортируется, возможно нужна переустановка
)

:: ==================================================
:: ФИНАЛЬНОЕ СООБЩЕНИЕ
:: ==================================================
echo.
echo ==================================================
echo           УСТАНОВКА ЗАВЕРШЕНА!
echo ==================================================
echo.
echo ✓ Все необходимые компоненты установлены
echo.
echo Для активации окружения каждый раз перед работой:
echo   call venv\Scripts\activate.bat
echo.
echo Для запуска бота:
echo   python main.py
echo.
echo Нажмите любую клавишу для выхода...
pause >nul

:: Деактивация
deactivate