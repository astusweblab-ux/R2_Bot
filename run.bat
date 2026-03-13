@echo off
title R2 Online AI Bot
color 0A
chcp 1251 >nul

:: Устанавливаем кодировку для русского языка
set PYTHONIOENCODING=utf-8

echo ========================================
echo         R2 ONLINE AI BOT LAUNCHER
echo ========================================
echo.

:: Проверяем наличие Python
python --version >nul 2>&1
if errorlevel 1 (
    echo [ОШИБКА] Python не установлен!
    echo Скачайте с: https://www.python.org/downloads/
    pause
    exit /b 1
)

:: Проверяем наличие виртуального окружения
if not exist "venv" (
    echo [1/4] Создание виртуального окружения...
    python -m venv venv
    if errorlevel 1 (
        echo [ОШИБКА] Не удалось создать виртуальное окружение
        pause
        exit /b 1
    )
    echo   Виртуальное окружение создано
) else (
    echo [1/4] Виртуальное окружение найдено
)

:: Активируем виртуальное окружение
call venv\Scripts\activate.bat

:: Проверяем и устанавливаем зависимости
echo [2/4] Проверка зависимостей...

:: Проверяем наличие pip
python -m pip install --upgrade pip >nul 2>&1

:: Проверяем наличие requirements.txt
if not exist "requirements.txt" (
    echo [ОШИБКА] Файл requirements.txt не найден!
    pause
    exit /b 1
)

:: Устанавливаем зависимости
echo   Установка пакетов (это может занять несколько минут)...
pip install -r requirements.txt --quiet

if errorlevel 1 (
    echo [ОШИБКА] Не удалось установить зависимости
    echo   Попробуйте установить вручную: pip install -r requirements.txt
    pause
    exit /b 1
)

echo   Зависимости установлены

:: Проверяем наличие папок
echo [3/4] Проверка структуры проекта...

if not exist "models" mkdir models
if not exist "logs" mkdir logs
if not exist "data" mkdir data
if not exist "templates" mkdir templates

echo   Структура проекта в порядке

:: Очищаем экран
cls

:: Меню
echo ========================================
echo             ГЛАВНОЕ МЕНЮ
echo ========================================
echo.
echo [1] Запустить бота
echo [2] Режим сбора данных (автоматический)
echo [3] Режим сбора данных (ручной)
echo [4] Обучение нейросети
echo [5] Тестирование детектора
echo [6] Подготовка датасета
echo [7] Настройки
echo [8] Режим наблюдения (без действий)
echo [0] Выход
echo ========================================
echo.

set /p choice="Выберите действие (0-8): "

if "%choice%"=="1" (
    echo.
    echo [4/4] Запуск бота...
    echo Для остановки нажмите Ctrl+C
    echo ========================================
    python main.py
    goto end
)

if "%choice%"=="8" (
    echo.
    echo [4/4] Запуск режима наблюдения...
    echo Для остановки нажмите Ctrl+C
    echo ========================================
    python main.py --observe
    goto end
)

if "%choice%"=="2" (
    echo.
    echo [4/4] Запуск автоматического сбора данных...
    set /p interval="Интервал между скриншотами (сек, Enter=5): "
    if "%interval%"=="" set interval=5
    set /p max="Максимальное количество (0 - без лимита, Enter=0): "
    if "%max%"=="" set max=0
    python scripts/capture_screenshots.py --output data/raw --interval %interval% --max %max%
    goto end
)

if "%choice%"=="3" (
    echo.
    echo [4/4] Запуск ручного сбора данных...
    echo Нажимайте SPACE для сохранения скриншота, ESC для выхода
    python scripts/capture_screenshots.py --output data/raw --manual
    goto end
)

if "%choice%"=="4" (
    echo.
    echo [4/4] Запуск обучения...
    echo.
    echo Доступные модели:
    echo   [1] YOLOv8n (Nano) - самая быстрая
    echo   [2] YOLOv8s (Small) - быстрая
    echo   [3] YOLOv8m (Medium) - средняя
    echo   [4] YOLOv8l (Large) - точная
    echo   [5] YOLOv8x (X-Large) - самая точная
    echo.
    set /p model="Выберите модель (1-5, Enter=1): "
    if "%model%"=="1" set model_name=yolov8n.pt
    if "%model%"=="2" set model_name=yolov8s.pt
    if "%model%"=="3" set model_name=yolov8m.pt
    if "%model%"=="4" set model_name=yolov8l.pt
    if "%model%"=="5" set model_name=yolov8x.pt
    if "%model%"=="" set model_name=yolov8n.pt
    
    set /p epochs="Количество эпох (Enter=100): "
    if "%epochs%"=="" set epochs=100
    
    set /p batch="Размер батча (Enter=16): "
    if "%batch%"=="" set batch=16
    
    python scripts/train_model.py --dataset data --model %model_name% --epochs %epochs% --batch %batch%
    goto end
)

if "%choice%"=="5" (
    echo.
    echo [4/4] Запуск тестирования детектора...
    echo.
    echo Режимы тестирования:
    echo   [1] Тест на изображении
    echo   [2] Тест на видео
    echo   [3] Live тест (с экрана)
    echo.
    set /p test_mode="Выберите режим (1-3): "
    
    if "%test_mode%"=="1" (
        set /p image_path="Путь к изображению: "
        python scripts/test_detector.py --image "%image_path%"
    )
    if "%test_mode%"=="2" (
        set /p video_path="Путь к видео: "
        python scripts/test_detector.py --video "%video_path%"
    )
    if "%test_mode%"=="3" (
        python scripts/test_detector.py --live
    )
    goto end
)

if "%choice%"=="6" (
    echo.
    echo [4/4] Подготовка датасета...
    echo.
    echo Действия:
    echo   [1] Собрать скриншоты из папки
    echo   [2] Разделить датасет
    echo   [3] Создать YAML конфиг
    echo   [4] Создать инструкцию по разметке
    echo   [5] Проверить датасет
    echo   [6] Аугментировать датасет
    echo   [7] Конвертировать VOC (XML -> YOLO)
    echo   [8] Конвертировать COCO (JSON -> YOLO)
    echo.
    set /p prep_action="Выберите действие (1-8): "
    
    if "%prep_action%"=="1" (
        set /p source="Путь к папке со скриншотами: "
        python scripts/prepare_dataset.py --collect "%source%"
    )
    if "%prep_action%"=="2" (
        python scripts/prepare_dataset.py --split
    )
    if "%prep_action%"=="3" (
        python scripts/prepare_dataset.py --yaml
    )
    if "%prep_action%"=="4" (
        python scripts/prepare_dataset.py --guide
    )
    if "%prep_action%"=="5" (
        python scripts/prepare_dataset.py --verify
    )
    if "%prep_action%"=="6" (
        set /p factor="Фактор аугментации (Enter=2): "
        if "%factor%"=="" set factor=2
        python scripts/prepare_dataset.py --augment %factor%
    )
    if "%prep_action%"=="7" (
        set /p voc_dir="Путь к папке с XML (VOC): "
        python scripts/prepare_dataset.py --convert-voc "%voc_dir%"
    )
    if "%prep_action%"=="8" (
        set /p coco_json="Путь к JSON (COCO): "
        python scripts/prepare_dataset.py --convert-coco "%coco_json%"
    )
    goto end
)

if "%choice%"=="7" (
    echo.
    echo [4/4] Настройки...
    echo.
    echo Открыть файл настроек?
    set /p open="Открыть config/settings.py? (y/n): "
    if "%open%"=="y" (
        notepad config/settings.py
    )
    goto menu
)

if "%choice%"=="0" (
    echo.
    echo Выход...
    exit /b 0
)

:end
echo.
echo ========================================
echo         РАБОТА ЗАВЕРШЕНА
echo ========================================
echo.
pause

:: Деактивируем виртуальное окружение
deactivate
