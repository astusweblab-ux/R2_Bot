#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Вспомогательные функции для бота
Содержит утилиты для математики, времени, работы с изображениями и т.д.
"""

import math
import os
import time
import random
import hashlib
import json
from typing import Tuple, List, Optional, Union, Any
from pathlib import Path
from datetime import datetime, timedelta
import numpy as np


# ============================================================================
# МАТЕМАТИЧЕСКИЕ ФУНКЦИИ
# ============================================================================

def distance(p1: Tuple[float, float], p2: Tuple[float, float]) -> float:
    """
    Вычисляет евклидово расстояние между двумя точками
    
    Args:
        p1: Первая точка (x, y)
        p2: Вторая точка (x, y)
    
    Returns:
        float: Расстояние
    """
    return math.sqrt((p1[0] - p2[0])**2 + (p1[1] - p2[1])**2)


def distance_3d(p1: Tuple[float, float, float], 
                p2: Tuple[float, float, float]) -> float:
    """
    Вычисляет 3D расстояние между точками
    
    Args:
        p1: Первая точка (x, y, z)
        p2: Вторая точка (x, y, z)
    
    Returns:
        float: Расстояние
    """
    return math.sqrt((p1[0] - p2[0])**2 + 
                     (p1[1] - p2[1])**2 + 
                     (p1[2] - p2[2])**2)


def manhattan_distance(p1: Tuple[float, float], 
                       p2: Tuple[float, float]) -> float:
    """
    Вычисляет манхэттенское расстояние
    
    Args:
        p1: Первая точка (x, y)
        p2: Вторая точка (x, y)
    
    Returns:
        float: Манхэттенское расстояние
    """
    return abs(p1[0] - p2[0]) + abs(p1[1] - p2[1])


def angle_between(p1: Tuple[float, float], 
                  p2: Tuple[float, float]) -> float:
    """
    Вычисляет угол между двумя точками в радианах
    
    Args:
        p1: Первая точка
        p2: Вторая точка
    
    Returns:
        float: Угол в радианах
    """
    return math.atan2(p2[1] - p1[1], p2[0] - p1[0])


def normalize_angle(angle: float) -> float:
    """
    Нормализует угол в диапазон [-π, π]
    
    Args:
        angle: Угол в радианах
    
    Returns:
        float: Нормализованный угол
    """
    while angle > math.pi:
        angle -= 2 * math.pi
    while angle < -math.pi:
        angle += 2 * math.pi
    return angle


def clamp(value: float, min_value: float, max_value: float) -> float:
    """
    Ограничивает значение диапазоном
    
    Args:
        value: Значение
        min_value: Минимум
        max_value: Максимум
    
    Returns:
        float: Ограниченное значение
    """
    return max(min_value, min(value, max_value))


def lerp(a: float, b: float, t: float) -> float:
    """
    Линейная интерполяция
    
    Args:
        a: Начальное значение
        b: Конечное значение
        t: Коэффициент (0-1)
    
    Returns:
        float: Интерполированное значение
    """
    return a + (b - a) * t


def inverse_lerp(a: float, b: float, value: float) -> float:
    """
    Обратная линейная интерполяция
    
    Args:
        a: Начальное значение
        b: Конечное значение
        value: Значение между a и b
    
    Returns:
        float: Коэффициент (0-1)
    """
    if abs(b - a) < 1e-6:
        return 0.0
    return (value - a) / (b - a)


def remap(value: float, from_min: float, from_max: float, 
          to_min: float, to_max: float) -> float:
    """
    Перемаппинг значения из одного диапазона в другой
    
    Args:
        value: Значение для перемаппинга
        from_min: Минимум исходного диапазона
        from_max: Максимум исходного диапазона
        to_min: Минимум целевого диапазона
        to_max: Максимум целевого диапазона
    
    Returns:
        float: Значение в целевом диапазоне
    """
    t = inverse_lerp(from_min, from_max, value)
    return lerp(to_min, to_max, t)


# ============================================================================
# ФУНКЦИИ ВРЕМЕНИ
# ============================================================================

def timestamp() -> float:
    """Возвращает текущий timestamp"""
    return time.time()


def format_time(seconds: float) -> str:
    """
    Форматирует время в ЧЧ:ММ:СС
    
    Args:
        seconds: Количество секунд
    
    Returns:
        str: Отформатированное время
    """
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    
    if hours > 0:
        return f"{hours:02d}:{minutes:02d}:{secs:02d}"
    else:
        return f"{minutes:02d}:{secs:02d}"


def sleep_ms(milliseconds: int):
    """Спит указанное количество миллисекунд"""
    time.sleep(milliseconds / 1000.0)


def random_delay(min_delay: float = 0.1, max_delay: float = 0.5) -> None:
    """
    Случайная задержка (для имитации человеческого поведения)
    
    Args:
        min_delay: Минимальная задержка в секундах
        max_delay: Максимальная задержка в секундах
    """
    time.sleep(random.uniform(min_delay, max_delay))


def wait_until(condition_func, timeout: float = 10.0, 
               check_interval: float = 0.1) -> bool:
    """
    Ожидает выполнения условия
    
    Args:
        condition_func: Функция, возвращающая bool
        timeout: Таймаут в секундах
        check_interval: Интервал проверки
    
    Returns:
        bool: True если условие выполнено, False если таймаут
    """
    start_time = time.time()
    while time.time() - start_time < timeout:
        if condition_func():
            return True
        time.sleep(check_interval)
    return False


# ============================================================================
# РАБОТА СО СЛУЧАЙНЫМИ ЧИСЛАМИ
# ============================================================================

def random_point_in_circle(center_x: float, center_y: float, 
                           radius: float) -> Tuple[float, float]:
    """
    Генерирует случайную точку внутри круга
    
    Args:
        center_x: X центра
        center_y: Y центра
        radius: Радиус
    
    Returns:
        Tuple[float, float]: Случайная точка
    """
    angle = random.uniform(0, 2 * math.pi)
    r = radius * math.sqrt(random.uniform(0, 1))
    x = center_x + r * math.cos(angle)
    y = center_y + r * math.sin(angle)
    return (x, y)


def random_point_in_rect(x1: float, y1: float, 
                         x2: float, y2: float) -> Tuple[float, float]:
    """
    Генерирует случайную точку внутри прямоугольника
    
    Args:
        x1: Левая граница
        y1: Верхняя граница
        x2: Правая граница
        y2: Нижняя граница
    
    Returns:
        Tuple[float, float]: Случайная точка
    """
    x = random.uniform(x1, x2)
    y = random.uniform(y1, y2)
    return (x, y)


def random_between(a: float, b: float) -> float:
    """Случайное число между a и b"""
    return random.uniform(a, b)


def random_choice_with_weights(items: List[Any], 
                               weights: List[float]) -> Any:
    """
    Случайный выбор с весами
    
    Args:
        items: Список элементов
        weights: Список весов
    
    Returns:
        Any: Выбранный элемент
    """
    return random.choices(items, weights=weights)[0]


# ============================================================================
# РАБОТА С КОЛЛЕКЦИЯМИ
# ============================================================================

def flatten_list(nested_list: List) -> List:
    """Разворачивает вложенный список"""
    result = []
    for item in nested_list:
        if isinstance(item, list):
            result.extend(flatten_list(item))
        else:
            result.append(item)
    return result


def chunk_list(lst: List, chunk_size: int) -> List[List]:
    """Разбивает список на чанки"""
    return [lst[i:i + chunk_size] for i in range(0, len(lst), chunk_size)]


def safe_get(data: dict, path: str, default: Any = None) -> Any:
    """
    Безопасное получение значения из словаря по пути
    
    Args:
        data: Словарь
        path: Путь через точку (например 'ai.model.path')
        default: Значение по умолчанию
    
    Returns:
        Any: Значение или default
    """
    keys = path.split('.')
    value = data
    
    for key in keys:
        if isinstance(value, dict):
            value = value.get(key)
            if value is None:
                return default
        else:
            return default
    
    return value


def merge_dicts(dict1: dict, dict2: dict) -> dict:
    """
    Рекурсивно объединяет два словаря
    
    Args:
        dict1: Первый словарь
        dict2: Второй словарь
    
    Returns:
        dict: Объединенный словарь
    """
    result = dict1.copy()
    
    for key, value in dict2.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = merge_dicts(result[key], value)
        else:
            result[key] = value
    
    return result


# ============================================================================
# РАБОТА С ФАЙЛАМИ
# ============================================================================

def ensure_dir(path: Union[str, Path]) -> Path:
    """Создает директорию если её нет"""
    path = Path(path)
    path.mkdir(parents=True, exist_ok=True)
    return path


def list_files(directory: Union[str, Path], pattern: str = "*") -> List[Path]:
    """Возвращает список файлов в директории"""
    directory = Path(directory)
    return list(directory.glob(pattern))


def get_file_hash(filepath: Union[str, Path], algorithm: str = 'md5') -> str:
    """
    Вычисляет хеш файла
    
    Args:
        filepath: Путь к файлу
        algorithm: Алгоритм хеширования
    
    Returns:
        str: Хеш файла
    """
    hash_func = hashlib.new(algorithm)
    
    with open(filepath, 'rb') as f:
        for chunk in iter(lambda: f.read(4096), b''):
            hash_func.update(chunk)
    
    return hash_func.hexdigest()


def safe_filename(filename: str) -> str:
    """
    Преобразует строку в безопасное имя файла
    
    Args:
        filename: Исходное имя
    
    Returns:
        str: Безопасное имя файла
    """
    # Заменяем недопустимые символы
    invalid_chars = '<>:"/\\|?*'
    for char in invalid_chars:
        filename = filename.replace(char, '_')
    
    # Удаляем пробелы в начале и конце
    filename = filename.strip()
    
    # Ограничиваем длину
    if len(filename) > 255:
        name, ext = os.path.splitext(filename)
        filename = name[:250] + ext
    
    return filename


# ============================================================================
# ФУНКЦИИ ДЛЯ РАБОТЫ С ИЗОБРАЖЕНИЯМИ
# ============================================================================

def rgb_to_bgr(rgb_color: Tuple[int, int, int]) -> Tuple[int, int, int]:
    """Конвертирует RGB в BGR"""
    return (rgb_color[2], rgb_color[1], rgb_color[0])


def bgr_to_rgb(bgr_color: Tuple[int, int, int]) -> Tuple[int, int, int]:
    """Конвертирует BGR в RGB"""
    return (bgr_color[2], bgr_color[1], bgr_color[0])


def hex_to_rgb(hex_color: str) -> Tuple[int, int, int]:
    """
    Конвертирует HEX в RGB
    
    Args:
        hex_color: HEX цвет (например '#FF0000')
    
    Returns:
        Tuple[int, int, int]: RGB цвет
    """
    hex_color = hex_color.lstrip('#')
    return tuple(int(hex_color[i:i+2], 16) for i in (0, 2, 4))


def rgb_to_hex(rgb_color: Tuple[int, int, int]) -> str:
    """Конвертирует RGB в HEX"""
    return '#{:02x}{:02x}{:02x}'.format(*rgb_color)


def calculate_iou(box1: Tuple[int, int, int, int], 
                  box2: Tuple[int, int, int, int]) -> float:
    """
    Вычисляет Intersection over Union для двух bounding box'ов
    
    Args:
        box1: Первый бокс (x1, y1, x2, y2)
        box2: Второй бокс (x1, y1, x2, y2)
    
    Returns:
        float: IoU значение
    """
    # Координаты пересечения
    x1 = max(box1[0], box2[0])
    y1 = max(box1[1], box2[1])
    x2 = min(box1[2], box2[2])
    y2 = min(box1[3], box2[3])
    
    # Площадь пересечения
    intersection = max(0, x2 - x1) * max(0, y2 - y1)
    
    # Площади боксов
    area1 = (box1[2] - box1[0]) * (box1[3] - box1[1])
    area2 = (box2[2] - box2[0]) * (box2[3] - box2[1])
    
    # Площадь объединения
    union = area1 + area2 - intersection
    
    if union == 0:
        return 0.0
    
    return intersection / union


def point_in_box(point: Tuple[int, int], 
                 box: Tuple[int, int, int, int]) -> bool:
    """
    Проверяет, находится ли точка внутри бокса
    
    Args:
        point: Точка (x, y)
        box: Бокс (x1, y1, x2, y2)
    
    Returns:
        bool: True если точка внутри
    """
    x, y = point
    x1, y1, x2, y2 = box
    return x1 <= x <= x2 and y1 <= y <= y2


# ============================================================================
# ДЕКОРАТОРЫ
# ============================================================================

def timer(func):
    """Декоратор для измерения времени выполнения функции"""
    def wrapper(*args, **kwargs):
        start = time.time()
        result = func(*args, **kwargs)
        end = time.time()
        print(f"{func.__name__} выполнилась за {end - start:.3f} сек")
        return result
    return wrapper


def retry(max_attempts: int = 3, delay: float = 1.0):
    """
    Декоратор для повторных попыток выполнения функции
    
    Args:
        max_attempts: Максимальное количество попыток
        delay: Задержка между попытками
    """
    def decorator(func):
        def wrapper(*args, **kwargs):
            for attempt in range(max_attempts):
                try:
                    return func(*args, **kwargs)
                except Exception as e:
                    if attempt == max_attempts - 1:
                        raise
                    print(f"Попытка {attempt + 1} не удалась: {e}")
                    time.sleep(delay)
            return None
        return wrapper
    return decorator


# ============================================================================
# ФУНКЦИИ ДЛЯ РАБОТЫ С JSON
# ============================================================================

def load_json(filepath: Union[str, Path]) -> dict:
    """Загружает JSON из файла"""
    with open(filepath, 'r', encoding='utf-8') as f:
        return json.load(f)


def save_json(data: dict, filepath: Union[str, Path], pretty: bool = True):
    """Сохраняет данные в JSON файл"""
    with open(filepath, 'w', encoding='utf-8') as f:
        if pretty:
            json.dump(data, f, indent=2, ensure_ascii=False)
        else:
            json.dump(data, f, ensure_ascii=False)


# ============================================================================
# КЛАСС ДЛЯ РАБОТЫ С ИСТОРИЕЙ
# ============================================================================

class History:
    """Класс для хранения истории значений"""
    
    def __init__(self, max_size: int = 100):
        self.max_size = max_size
        self.values = []
        self.timestamps = []
    
    def add(self, value: Any):
        """Добавляет значение в историю"""
        self.values.append(value)
        self.timestamps.append(time.time())
        
        if len(self.values) > self.max_size:
            self.values.pop(0)
            self.timestamps.pop(0)
    
    def get(self, index: int = -1) -> Any:
        """Получает значение по индексу"""
        if not self.values:
            return None
        return self.values[index]
    
    def get_all(self) -> List:
        """Возвращает все значения"""
        return self.values.copy()
    
    def average(self) -> float:
        """Среднее значение"""
        if not self.values:
            return 0.0
        return sum(self.values) / len(self.values)
    
    def min(self) -> float:
        """Минимальное значение"""
        if not self.values:
            return 0.0
        return min(self.values)
    
    def max(self) -> float:
        """Максимальное значение"""
        if not self.values:
            return 0.0
        return max(self.values)
    
    def clear(self):
        """Очищает историю"""
        self.values.clear()
        self.timestamps.clear()
    
    def __len__(self):
        return len(self.values)
    
    def __repr__(self):
        return f"History(size={len(self.values)}, max_size={self.max_size})"
