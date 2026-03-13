#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Модуль для обработки изображений
Содержит функции предобработки, поиска объектов по цвету, анализа HP бара и т.д.
"""

import cv2
import numpy as np
from typing import Optional, Tuple, List, Dict, Union
from ..utils.logger import Logger
from ..utils.helpers import clamp


class ImageProcessor:
    """
    Класс для обработки изображений перед подачей в нейросеть
    Содержит методы для предобработки, улучшения качества, поиска объектов
    """
    
    def __init__(self, debug: bool = False):
        """
        Инициализация процессора изображений
        
        Args:
            debug: Режим отладки (сохранять промежуточные результаты)
        """
        self.logger = Logger("ImageProcessor")
        self.debug = debug
        self.logger.info("Процессор изображений инициализирован")
    
    def preprocess(self, 
                   image: np.ndarray, 
                   target_size: Optional[Tuple[int, int]] = None,
                   normalize: bool = True,
                   enhance: bool = False) -> np.ndarray:
        """
        Предобработка изображения для нейросети
        
        Args:
            image: Входное изображение (BGR или RGB)
            target_size: Целевой размер (ширина, высота)
            normalize: Нормализовать значения в [0, 1]
            enhance: Улучшать качество изображения
            
        Returns:
            np.ndarray: Обработанное изображение
        """
        if image is None:
            self.logger.error("Изображение отсутствует")
            return None
        
        # Копируем чтобы не изменять оригинал
        img = image.copy()
        
        # Конвертация цветовых пространств
        if len(img.shape) == 2:
            # Если изображение grayscale, конвертируем в RGB
            img = cv2.cvtColor(img, cv2.COLOR_GRAY2RGB)
        elif img.shape[2] == 4:
            # Если BGRA, конвертируем в RGB
            img = cv2.cvtColor(img, cv2.COLOR_BGRA2RGB)
        elif img.shape[2] == 3:
            # Если BGR, конвертируем в RGB
            img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        
        # Улучшение качества
        if enhance:
            img = self.enhance_image(img)
        
        # Изменение размера
        if target_size:
            img = cv2.resize(img, target_size, interpolation=cv2.INTER_LINEAR)
        
        # Нормализация
        if normalize:
            img = img.astype(np.float32) / 255.0
        
        if self.debug:
            self.logger.debug(f"Изображение обработано: {img.shape}, диапазон: [{img.min():.2f}, {img.max():.2f}]")
        
        return img
    
    def enhance_image(self, image: np.ndarray) -> np.ndarray:
        """
        Улучшает качество изображения
        
        Args:
            image: Входное изображение
            
        Returns:
            np.ndarray: Улучшенное изображение
        """
        # Повышение контраста (CLAHE)
        lab = cv2.cvtColor(image, cv2.COLOR_RGB2LAB)
        l, a, b = cv2.split(lab)
        
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
        l = clahe.apply(l)
        
        enhanced = cv2.merge([l, a, b])
        enhanced = cv2.cvtColor(enhanced, cv2.COLOR_LAB2RGB)
        
        # Увеличение резкости
        kernel = np.array([[-1, -1, -1],
                           [-1,  9, -1],
                           [-1, -1, -1]])
        enhanced = cv2.filter2D(enhanced, -1, kernel)
        
        return enhanced
    
    def find_hp_bar(self, 
                    image: np.ndarray, 
                    region: Optional[Tuple[int, int, int, int]] = None,
                    debug: bool = False) -> Optional[float]:
        """
        Находит полоску HP по цвету и возвращает процент здоровья
        
        Args:
            image: Изображение (BGR)
            region: Область поиска (x1, y1, x2, y2)
            debug: Режим отладки
            
        Returns:
            float: Процент HP (0-100) или None если не найдено
        """
        try:
            # Вырезаем область поиска
            if region:
                x1, y1, x2, y2 = region
                img_region = image[y1:y2, x1:x2]
            else:
                # По умолчанию ищем в верхней части экрана
                height, width = image.shape[:2]
                img_region = image[height//20:height//8, width//4:3*width//4]
                x1, y1 = width//4, height//20
            
            # Конвертируем в HSV для лучшего поиска по цвету
            hsv = cv2.cvtColor(img_region, cv2.COLOR_BGR2HSV)
            
            # Маски для разных цветов HP
            # Зеленый (полное здоровье)
            green_lower = np.array([40, 40, 40])
            green_upper = np.array([80, 255, 255])
            
            # Желтый (среднее здоровье)
            yellow_lower = np.array([20, 40, 40])
            yellow_upper = np.array([40, 255, 255])
            
            # Красный (мало здоровья)
            red_lower1 = np.array([0, 40, 40])
            red_upper1 = np.array([10, 255, 255])
            red_lower2 = np.array([160, 40, 40])
            red_upper2 = np.array([180, 255, 255])
            
            # Создаем маски
            green_mask = cv2.inRange(hsv, green_lower, green_upper)
            yellow_mask = cv2.inRange(hsv, yellow_lower, yellow_upper)
            red_mask1 = cv2.inRange(hsv, red_lower1, red_upper1)
            red_mask2 = cv2.inRange(hsv, red_lower2, red_upper2)
            red_mask = cv2.bitwise_or(red_mask1, red_mask2)
            
            # Объединяем все маски
            hp_mask = cv2.bitwise_or(green_mask, yellow_mask)
            hp_mask = cv2.bitwise_or(hp_mask, red_mask)
            
            # Убираем шум
            kernel = np.ones((3, 3), np.uint8)
            hp_mask = cv2.morphologyEx(hp_mask, cv2.MORPH_OPEN, kernel)
            hp_mask = cv2.morphologyEx(hp_mask, cv2.MORPH_CLOSE, kernel)
            
            # Находим контуры
            contours, _ = cv2.findContours(hp_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            
            if not contours:
                if debug:
                    self.logger.debug("HP бар не найден")
                return None
            
            # Берем самый большой контур
            largest_contour = max(contours, key=cv2.contourArea)
            x, y, w, h = cv2.boundingRect(largest_contour)
            
            # Анализируем цвета внутри полоски
            roi = img_region[y:y+h, x:x+w]
            roi_hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
            
            # Считаем пиксели каждого цвета
            green_pixels = cv2.countNonZero(cv2.inRange(roi_hsv, green_lower, green_upper))
            yellow_pixels = cv2.countNonZero(cv2.inRange(roi_hsv, yellow_lower, yellow_upper))
            red_pixels = cv2.countNonZero(cv2.inRange(roi_hsv, red_lower1, red_upper1)) + \
                        cv2.countNonZero(cv2.inRange(roi_hsv, red_lower2, red_upper2))
            
            total_pixels = w * h
            
            if total_pixels == 0:
                return None
            
            # Вычисляем процент здоровья (зеленый = 100%, желтый = 50%, красный = 0%)
            hp_percent = (green_pixels * 1.0 + yellow_pixels * 0.5) / total_pixels * 100
            
            if debug:
                self.logger.debug(f"HP: {hp_percent:.1f}% (G:{green_pixels}, Y:{yellow_pixels}, R:{red_pixels})")
                
                # Рисуем рамку для отладки
                debug_img = image.copy()
                cv2.rectangle(debug_img, 
                            (x1 + x, y1 + y), 
                            (x1 + x + w, y1 + y + h), 
                            (0, 255, 0), 2)
                cv2.imshow('HP Bar Detection', debug_img)
                cv2.waitKey(1)
            
            return clamp(hp_percent, 0, 100)
            
        except Exception as e:
            self.logger.error(f"Ошибка поиска HP: {e}")
            return None
    
    def find_by_color(self, 
                      image: np.ndarray,
                      target_color: Tuple[int, int, int],
                      tolerance: int = 30,
                      min_area: int = 100) -> List[Dict]:
        """
        Находит области указанного цвета
        
        Args:
            image: Изображение
            target_color: Цель в BGR
            tolerance: Допуск по цвету
            min_area: Минимальная площадь области
            
        Returns:
            List[Dict]: Список найденных областей
        """
        # Конвертируем в HSV
        hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
        target_hsv = cv2.cvtColor(np.uint8([[target_color]]), cv2.COLOR_BGR2HSV)[0][0]
        
        # Создаем маску
        lower = np.array([max(0, target_hsv[0] - tolerance), 
                          max(0, target_hsv[1] - tolerance), 
                          max(0, target_hsv[2] - tolerance)])
        upper = np.array([min(180, target_hsv[0] + tolerance), 
                          min(255, target_hsv[1] + tolerance), 
                          min(255, target_hsv[2] + tolerance)])
        
        mask = cv2.inRange(hsv, lower, upper)
        
        # Убираем шум
        kernel = np.ones((5, 5), np.uint8)
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)
        
        # Находим контуры
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        results = []
        for contour in contours:
            area = cv2.contourArea(contour)
            if area >= min_area:
                x, y, w, h = cv2.boundingRect(contour)
                results.append({
                    'bbox': (x, y, x + w, y + h),
                    'center': (x + w//2, y + h//2),
                    'area': area,
                    'width': w,
                    'height': h
                })
        
        return results
    
    def find_text_areas(self, image: np.ndarray) -> List[Dict]:
        """
        Находит области с текстом на изображении
        
        Args:
            image: Изображение
            
        Returns:
            List[Dict]: Список областей с текстом
        """
        # Конвертируем в grayscale
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        
        # Применяем адаптивный порог
        binary = cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
                                       cv2.THRESH_BINARY_INV, 11, 2)
        
        # Морфологические операции для объединения букв
        kernel = np.ones((3, 3), np.uint8)
        binary = cv2.morphologyEx(binary, cv2.MORPH_CLOSE, kernel, iterations=2)
        
        # Находим контуры
        contours, _ = cv2.findContours(binary, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        results = []
        for contour in contours:
            area = cv2.contourArea(contour)
            if area > 100 and area < 10000:  # Фильтруем по размеру
                x, y, w, h = cv2.boundingRect(contour)
                
                # Проверяем соотношение сторон (текст обычно широкий)
                aspect_ratio = w / h
                if 1.5 < aspect_ratio < 10:
                    results.append({
                        'bbox': (x, y, x + w, y + h),
                        'center': (x + w//2, y + h//2),
                        'area': area,
                        'aspect_ratio': aspect_ratio
                    })
        
        return results
    
    def draw_detections(self, 
                        image: np.ndarray, 
                        detections: List[Dict],
                        colors: Optional[Dict] = None) -> np.ndarray:
        """
        Рисует рамки детекций на изображении
        
        Args:
            image: Исходное изображение
            detections: Список детекций
            colors: Словарь цветов для классов
            
        Returns:
            np.ndarray: Изображение с рамками
        """
        img = image.copy()
        
        for det in detections:
            # Получаем координаты
            if 'bbox' in det:
                x1, y1, x2, y2 = det['bbox']
            elif all(k in det for k in ['x1', 'y1', 'x2', 'y2']):
                x1, y1, x2, y2 = det['x1'], det['y1'], det['x2'], det['y2']
            else:
                continue
            
            # Выбираем цвет
            class_name = det.get('class', 'unknown')
            if colors and class_name in colors:
                color = colors[class_name]
            else:
                color = (0, 255, 0)  # Зеленый по умолчанию
            
            # Рисуем рамку
            cv2.rectangle(img, (x1, y1), (x2, y2), color, 2)
            
            # Рисуем центр
            if 'center' in det:
                cx, cy = det['center']
                cv2.circle(img, (cx, cy), 3, (0, 0, 255), -1)
            
            # Добавляем подпись
            label = f"{class_name} {det.get('confidence', 0):.2f}"
            (w, h), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)
            
            # Фон для текста
            cv2.rectangle(img, (x1, y1 - h - 5), (x1 + w + 5, y1), color, -1)
            
            # Текст
            cv2.putText(img, label, (x1 + 2, y1 - 2),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
        
        return img
    
    def resize_with_aspect(self, 
                          image: np.ndarray, 
                          target_size: Tuple[int, int]) -> Tuple[np.ndarray, float]:
        """
        Изменяет размер с сохранением пропорций
        
        Args:
            image: Изображение
            target_size: Целевой размер (ширина, высота)
            
        Returns:
            Tuple[np.ndarray, float]: Измененное изображение и масштаб
        """
        h, w = image.shape[:2]
        target_w, target_h = target_size
        
        scale = min(target_w / w, target_h / h)
        new_w = int(w * scale)
        new_h = int(h * scale)
        
        resized = cv2.resize(image, (new_w, new_h))
        
        # Создаем холст нужного размера
        canvas = np.zeros((target_h, target_w, 3), dtype=np.uint8)
        
        # Вставляем изображение в центр
        y_offset = (target_h - new_h) // 2
        x_offset = (target_w - new_w) // 2
        canvas[y_offset:y_offset+new_h, x_offset:x_offset+new_w] = resized
        
        return canvas, scale
    
    def extract_roi(self, 
                    image: np.ndarray, 
                    bbox: Tuple[int, int, int, int],
                    padding: int = 0) -> Optional[np.ndarray]:
        """
        Извлекает область интереса с отступами
        
        Args:
            image: Изображение
            bbox: Координаты (x1, y1, x2, y2)
            padding: Отступы со всех сторон
            
        Returns:
            np.ndarray: Вырезанная область
        """
        x1, y1, x2, y2 = bbox
        h, w = image.shape[:2]
        
        # Добавляем отступы
        x1 = max(0, x1 - padding)
        y1 = max(0, y1 - padding)
        x2 = min(w, x2 + padding)
        y2 = min(h, y2 + padding)
        
        return image[y1:y2, x1:x2].copy()
    
    def cleanup(self):
        """Очистка ресурсов"""
        if self.debug:
            cv2.destroyAllWindows()
        self.logger.info("Ресурсы очищены")