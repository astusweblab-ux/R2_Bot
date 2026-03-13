"""
Тестовый скрипт для проверки всех установленных компонентов
"""

import sys
import os
import platform
from typing import Dict, Any


def _print(line: str, verbose: bool):
    if verbose:
        print(line)


def run_checks(verbose: bool = True) -> Dict[str, Any]:
    """
    Запускает проверки компонентов и возвращает результат
    """
    result: Dict[str, Any] = {}

    _print("=" * 50, verbose)
    _print("ПРОВЕРКА УСТАНОВКИ R2 AI BOT", verbose)
    _print("=" * 50, verbose)

    # Python
    result['python_version'] = platform.python_version()
    result['python_path'] = sys.executable
    _print(f"\n1. Python: {result['python_version']}", verbose)
    _print(f"   Path: {result['python_path']}", verbose)

    # PyTorch
    try:
        import torch
        result['torch'] = torch.__version__
        result['cuda_available'] = torch.cuda.is_available()
        _print(f"\n2. PyTorch: {result['torch']}", verbose)
        _print(f"   CUDA доступна: {result['cuda_available']}", verbose)
        if result['cuda_available']:
            result['cuda_gpu'] = torch.cuda.get_device_name(0)
            _print(f"   GPU: {result['cuda_gpu']}", verbose)
    except ImportError as e:
        result['torch_error'] = str(e)
        _print(f"\n2. PyTorch: НЕ УСТАНОВЛЕН - {e}", verbose)

    # OpenCV
    try:
        import cv2
        result['opencv'] = cv2.__version__
        _print(f"\n3. OpenCV: {result['opencv']}", verbose)
    except ImportError as e:
        result['opencv_error'] = str(e)
        _print(f"\n3. OpenCV: НЕ УСТАНОВЛЕН - {e}", verbose)

    # Ultralytics YOLO
    try:
        from ultralytics import YOLO  # noqa: F401
        result['ultralytics'] = 'OK'
        _print(f"\n4. Ultralytics YOLO: OK", verbose)
    except ImportError as e:
        result['ultralytics_error'] = str(e)
        _print(f"\n4. Ultralytics YOLO: НЕ УСТАНОВЛЕН - {e}", verbose)

    # MSS (захват экрана)
    try:
        import mss
        with mss.mss() as sct:
            result['mss_monitors'] = len(sct.monitors)
        _print(f"\n5. MSS: OK (мониторов: {result['mss_monitors']})", verbose)
    except ImportError as e:
        result['mss_error'] = str(e)
        _print(f"\n5. MSS: НЕ УСТАНОВЛЕН - {e}", verbose)

    # PyAutoGUI
    try:
        import pyautogui
        result['pyautogui'] = pyautogui.__version__
        _print(f"\n6. PyAutoGUI: {result['pyautogui']}", verbose)
    except ImportError as e:
        result['pyautogui_error'] = str(e)
        _print(f"\n6. PyAutoGUI: НЕ УСТАНОВЛЕН - {e}", verbose)

    # NumPy
    try:
        import numpy as np
        result['numpy'] = np.__version__
        _print(f"\n7. NumPy: {result['numpy']}", verbose)
    except ImportError as e:
        result['numpy_error'] = str(e)
        _print(f"\n7. NumPy: НЕ УСТАНОВЛЕН - {e}", verbose)

    # Matplotlib
    try:
        import matplotlib
        result['matplotlib'] = matplotlib.__version__
        _print(f"\n8. Matplotlib: {result['matplotlib']}", verbose)
    except ImportError as e:
        result['matplotlib_error'] = str(e)
        _print(f"\n8. Matplotlib: НЕ УСТАНОВЛЕН - {e}", verbose)

    # PyWin32
    try:
        import win32api  # noqa: F401
        result['pywin32'] = 'OK'
        _print(f"\n9. PyWin32: OK", verbose)
    except ImportError as e:
        result['pywin32_error'] = str(e)
        _print(f"\n9. PyWin32: НЕ УСТАНОВЛЕН - {e}", verbose)

    _print("\n" + "=" * 50, verbose)
    return result


if __name__ == "__main__":
    run_checks(verbose=True)
    # Не блокируемся на input при запуске под pytest
    if "PYTEST_CURRENT_TEST" not in os.environ:
        input("Нажмите Enter для выхода...")
