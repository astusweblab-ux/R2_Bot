#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Модуль для поиска объектов по шаблону (template matching)
Используется как запасной вариант когда нейросеть не может обнаружить объект
"""

import cv2
import numpy as np
from pathlib import Path
from typing import Optional, List, Tuple, Dict, Union
from ..utils.logger import Logger
from ..utils.helpers import ensure_dir


class TemplateMatcher:
    """
    Класс для поиска объектов на изображении по шаблону
    Поддерживает мультимасштабный поиск и различные методы сопоставления
    """
    
    # Доступные методы сопоставления
    METHODS = {
        'sqdiff': cv2.TM_SQDIFF,
        'sqdiff_normed': cv2.TM_SQDIFF_NORMED,
        'ccorr': cv2.TM_CCORR,
        'ccorr_normed': cv2.TM_CCORR_NORMED,
        'ccoeff': cv2.TM_CCOEFF,
        'ccoeff_normed': cv2.TM_CCOEFF_NORMED,
    }
    
    def __init__(self, templates_dir: str = "templates", debug: bool = False):
        """
        Инициализация матчера шаблонов
        
        Args:
            templates_dir: Папка с шаблонами
            debug: Режим отладки
        """
        self.logger = Logger("TemplateMatcher")
        self.templates_dir = Path(templates_dir)
        self.debug = debug
        
        # Создаем папку если её нет
        ensure_dir(self.templates_dir)
        
        # Загружаем шаблоны
        self.templates = self._load_templates()
        
        # ============= НОВЫЙ КОД: Для выбора области =============
        self.selected_roi = None
        self.selecting = False
        # =========================================================
        
        self.logger.info(f"Матчер шаблонов инициализирован. Загружено шаблонов: {len(self.templates)}")
    
    def _load_templates(self) -> Dict[str, Dict]:
        """
        Загружает все шаблоны из папки templates
        
        Returns:
            Dict: Словарь с шаблонами
        """
        templates = {}
        
        # Поддерживаемые форматы изображений
        extensions = ['.png', '.jpg', '.jpeg', '.bmp']
        
        for ext in extensions:
            for template_path in self.templates_dir.glob(f"*{ext}"):
                name = template_path.stem
                
                # Загружаем изображение
                img = cv2.imread(str(template_path))
                if img is None:
                    self.logger.warning(f"Не удалось загрузить шаблон: {template_path}")
                    continue
                
                # Конвертируем в grayscale
                if len(img.shape) == 3:
                    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
                else:
                    gray = img
                
                templates[name] = {
                    'path': template_path,
                    'image': img,
                    'gray': gray,
                    'size': gray.shape[::-1],
                    'name': name
                }
                
                self.logger.debug(f"Загружен шаблон: {name} ({gray.shape})")
        
        return templates
    
    def add_template(self, name: str, image: np.ndarray, save: bool = True):
        """
        Добавляет новый шаблон
        
        Args:
            name: Имя шаблона
            image: Изображение шаблона
            save: Сохранить на диск
        """
        # Конвертируем в grayscale
        if len(image.shape) == 3:
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        else:
            gray = image.copy()
        
        self.templates[name] = {
            'image': image.copy(),
            'gray': gray,
            'size': gray.shape[::-1],
            'name': name
        }
        
        if save:
            path = self.templates_dir / f"{name}.png"
            cv2.imwrite(str(path), image)
            self.logger.info(f"Шаблон сохранен: {path}")
    
    # ============= НОВЫЙ КОД: Выбор области мышью =============
    
    def select_roi(self, image: np.ndarray, window_name: str = "Select ROI") -> Optional[Tuple[int, int, int, int]]:
        """
        Позволяет пользователю выбрать область мышью
        
        Args:
            image: Изображение для выбора
            window_name: Имя окна
            
        Returns:
            Optional[Tuple[int, int, int, int]]: Координаты (x, y, w, h) или None
        """
        self.logger.info("Выберите область мышью. Нажмите SPACE для подтверждения, ESC для отмены")
        
        # Копируем изображение для отображения
        display_img = image.copy()
        
        # Переменные для хранения состояния
        roi = []
        selecting = False
        start_point = None
        
        def mouse_callback(event, x, y, flags, param):
            nonlocal selecting, start_point, roi, display_img
            
            if event == cv2.EVENT_LBUTTONDOWN:
                # Начало выделения
                selecting = True
                start_point = (x, y)
                roi = []
                
            elif event == cv2.EVENT_MOUSEMOVE and selecting:
                # Обновляем отображение при движении мыши
                display_img = image.copy()
                cv2.rectangle(display_img, start_point, (x, y), (0, 255, 0), 2)
                cv2.imshow(window_name, display_img)
                
            elif event == cv2.EVENT_LBUTTONUP:
                # Конец выделения
                selecting = False
                end_point = (x, y)
                
                x1, y1 = start_point
                x2, y2 = end_point
                
                # Нормализуем координаты
                x = min(x1, x2)
                y = min(y1, y2)
                w = abs(x2 - x1)
                h = abs(y2 - y1)
                
                if w > 10 and h > 10:  # Минимальный размер
                    roi = (x, y, w, h)
                    
                    # Рисуем финальный прямоугольник
                    display_img = image.copy()
                    cv2.rectangle(display_img, (x, y), (x + w, y + h), (0, 255, 0), 2)
                    cv2.imshow(window_name, display_img)
                    self.logger.info(f"Выбрана область: x={x}, y={y}, w={w}, h={h}")
        
        # Создаем окно и устанавливаем callback
        cv2.namedWindow(window_name)
        cv2.setMouseCallback(window_name, mouse_callback)
        
        while True:
            cv2.imshow(window_name, display_img)
            key = cv2.waitKey(1) & 0xFF
            
            if key == 32:  # SPACE - подтвердить
                cv2.destroyWindow(window_name)
                if roi:
                    return roi
                else:
                    self.logger.warning("Область не выбрана")
                    return None
                    
            elif key == 27:  # ESC - отмена
                cv2.destroyWindow(window_name)
                self.logger.info("Выбор отменен")
                return None
    
    def create_template_from_roi(self, image: np.ndarray, name: str) -> bool:
        """
        Создает шаблон из выбранной области
        
        Args:
            image: Исходное изображение
            name: Имя шаблона
            
        Returns:
            bool: True если успешно
        """
        roi = self.select_roi(image, f"Select ROI for {name}")
        
        if roi is None:
            return False
        
        x, y, w, h = roi
        template = image[y:y+h, x:x+w].copy()
        
        self.add_template(name, template)
        self.logger.success(f"Шаблон '{name}' создан из области ({x}, {y}, {w}, {h})")
        
        return True
    
    def batch_create_templates(self, image_paths: List[str]):
        """
        Пакетное создание шаблонов из нескольких изображений
        
        Args:
            image_paths: Список путей к изображениям
        """
        for img_path in image_paths:
            image = cv2.imread(img_path)
            if image is None:
                self.logger.error(f"Не удалось загрузить {img_path}")
                continue
            
            self.logger.info(f"Обработка {img_path}")
            
            while True:
                name = input("Введите имя шаблона (или 'skip' для пропуска, 'quit' для выхода): ").strip()
                
                if name.lower() == 'quit':
                    return
                if name.lower() == 'skip':
                    break
                if name:
                    if self.create_template_from_roi(image, name):
                        break
                    else:
                        self.logger.warning("Попробуйте снова")
    
    # ============================================================
    
    def match(self,
             image: np.ndarray,
             template_name: Optional[str] = None,
             method: str = 'ccoeff_normed',
             threshold: float = 0.8,
             max_results: int = 10,
             scale_range: Tuple[float, float] = (0.5, 1.5),
             scale_step: float = 0.1) -> List[Dict]:
        """
        Ищет шаблон на изображении
        
        Args:
            image: Изображение для поиска
            template_name: Имя шаблона (если None, ищет все шаблоны)
            method: Метод сопоставления
            threshold: Порог уверенности
            max_results: Максимальное количество результатов
            scale_range: Диапазон масштабирования (min, max)
            scale_step: Шаг масштабирования
            
        Returns:
            List[Dict]: Список найденных объектов
        """
        if image is None:
            self.logger.error("Изображение отсутствует")
            return []
        
        # Конвертируем в grayscale
        if len(image.shape) == 3:
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        else:
            gray = image.copy()
        
        results = []
        
        # Выбираем шаблоны для поиска
        templates_to_search = {}
        if template_name:
            if template_name in self.templates:
                templates_to_search[template_name] = self.templates[template_name]
            else:
                self.logger.warning(f"Шаблон '{template_name}' не найден")
                return []
        else:
            templates_to_search = self.templates
        
        # Получаем метод сопоставления
        match_method = self.METHODS.get(method, cv2.TM_CCOEFF_NORMED)
        
        for tpl_name, tpl_data in templates_to_search.items():
            tpl_gray = tpl_data['gray']
            tpl_h, tpl_w = tpl_gray.shape
            
            # Мультимасштабный поиск
            scales = np.arange(scale_range[0], scale_range[1], scale_step)
            
            for scale in scales:
                # Изменяем размер шаблона
                if scale != 1.0:
                    new_w = int(tpl_w * scale)
                    new_h = int(tpl_h * scale)
                    
                    if new_w < 10 or new_h < 10:
                        continue
                    
                    scaled_tpl = cv2.resize(tpl_gray, (new_w, new_h))
                else:
                    scaled_tpl = tpl_gray
                
                # Проверяем что шаблон меньше изображения
                if scaled_tpl.shape[0] > gray.shape[0] or scaled_tpl.shape[1] > gray.shape[1]:
                    continue
                
                # Выполняем сопоставление
                result = cv2.matchTemplate(gray, scaled_tpl, match_method)
                
                # Находим лучшие совпадения
                if method in ['sqdiff', 'sqdiff_normed']:
                    # Для этих методов меньшее значение = лучшее совпадение
                    min_val, max_val, min_loc, max_loc = cv2.minMaxLoc(result)
                    
                    # Конвертируем в уверенность (1 - min_val для sqdiff_normed)
                    if method == 'sqdiff_normed':
                        confidence = 1 - min_val
                    else:
                        confidence = 1 / (1 + min_val)  # Приблизительная конвертация
                    
                    top_left = min_loc
                else:
                    # Для остальных методов большее значение = лучшее совпадение
                    min_val, max_val, min_loc, max_loc = cv2.minMaxLoc(result)
                    confidence = max_val
                    top_left = max_loc
                
                if confidence >= threshold:
                    bottom_right = (top_left[0] + new_w, top_left[1] + new_h)
                    
                    results.append({
                        'class': tpl_name,
                        'template': tpl_name,
                        'confidence': float(confidence),
                        'bbox': (top_left[0], top_left[1], bottom_right[0], bottom_right[1]),
                        'center': (top_left[0] + new_w//2, top_left[1] + new_h//2),
                        'scale': scale,
                        'method': method
                    })
        
        # Сортируем по уверенности
        results.sort(key=lambda x: x['confidence'], reverse=True)
        
        # Убираем дубликаты (NMS)
        results = self._non_max_suppression(results, threshold=0.3)
        
        return results[:max_results]
    
    def _non_max_suppression(self, detections: List[Dict], threshold: float = 0.3) -> List[Dict]:
        """
        Non-Maximum Suppression - удаляет дублирующиеся рамки
        
        Args:
            detections: Список детекций
            threshold: Порог IoU
            
        Returns:
            List[Dict]: Отфильтрованные детекции
        """
        if not detections:
            return []
        
        # Конвертируем в удобный формат
        boxes = []
        scores = []
        
        for det in detections:
            x1, y1, x2, y2 = det['bbox']
            boxes.append([x1, y1, x2, y2])
            scores.append(det['confidence'])
        
        boxes = np.array(boxes)
        scores = np.array(scores)
        
        # Сортируем по уверенности
        idxs = np.argsort(scores)[::-1]
        
        keep = []
        while len(idxs) > 0:
            # Берем первый (лучший) индекс
            i = idxs[0]
            keep.append(i)
            
            if len(idxs) == 1:
                break
            
            # Вычисляем IoU с остальными
            iou = self._compute_iou(boxes[i], boxes[idxs[1:]])
            
            # Оставляем только те, у которых IoU < threshold
            idxs = idxs[1:][iou < threshold]
        
        return [detections[i] for i in keep]
    
    def _compute_iou(self, box1: np.ndarray, boxes: np.ndarray) -> np.ndarray:
        """
        Вычисляет IoU между одним боксом и множеством других
        
        Args:
            box1: Первый бокс
            boxes: Массив боксов
            
        Returns:
            np.ndarray: Массив IoU
        """
        # Координаты пересечений
        x1 = np.maximum(box1[0], boxes[:, 0])
        y1 = np.maximum(box1[1], boxes[:, 1])
        x2 = np.minimum(box1[2], boxes[:, 2])
        y2 = np.minimum(box1[3], boxes[:, 3])
        
        # Площади пересечений
        intersection = np.maximum(0, x2 - x1) * np.maximum(0, y2 - y1)
        
        # Площади боксов
        area1 = (box1[2] - box1[0]) * (box1[3] - box1[1])
        area_boxes = (boxes[:, 2] - boxes[:, 0]) * (boxes[:, 3] - boxes[:, 1])
        
        # Площади объединений
        union = area1 + area_boxes - intersection
        
        return intersection / (union + 1e-6)
    
    def match_all(self,
                 image: np.ndarray,
                 threshold: float = 0.8) -> Dict[str, List[Dict]]:
        """
        Ищет все шаблоны на изображении
        
        Args:
            image: Изображение
            threshold: Порог уверенности
            
        Returns:
            Dict: Результаты по каждому классу
        """
        results = {}
        
        for tpl_name in self.templates:
            matches = self.match(image, template_name=tpl_name, threshold=threshold)
            if matches:
                results[tpl_name] = matches
        
        return results
    
    def save_template_from_bbox(self, 
                               image: np.ndarray,
                               bbox: Tuple[int, int, int, int],
                               name: str):
        """
        Сохраняет шаблон из выделенной области
        
        Args:
            image: Изображение
            bbox: Координаты (x1, y1, x2, y2)
            name: Имя шаблона
        """
        x1, y1, x2, y2 = bbox
        template = image[y1:y2, x1:x2].copy()
        
        self.add_template(name, template)
        self.logger.info(f"Шаблон '{name}' создан из области {bbox}")
    
    def get_template_info(self, name: str) -> Optional[Dict]:
        """
        Возвращает информацию о шаблоне
        
        Args:
            name: Имя шаблона
            
        Returns:
            Dict: Информация о шаблоне или None
        """
        return self.templates.get(name)
    
    def list_templates(self) -> List[str]:
        """
        Возвращает список доступных шаблонов
        
        Returns:
            List[str]: Имена шаблонов
        """
        return list(self.templates.keys())
    
    def remove_template(self, name: str):
        """
        Удаляет шаблон
        
        Args:
            name: Имя шаблона
        """
        if name in self.templates:
            del self.templates[name]
            
            # Удаляем файл
            path = self.templates_dir / f"{name}.png"
            if path.exists():
                path.unlink()
                self.logger.info(f"Шаблон удален: {name}")
    
    def draw_matches(self, image: np.ndarray, matches: List[Dict]) -> np.ndarray:
        """
        Рисует найденные совпадения на изображении
        
        Args:
            image: Исходное изображение
            matches: Список совпадений
            
        Returns:
            np.ndarray: Изображение с рамками
        """
        img = image.copy()
        
        for match in matches:
            x1, y1, x2, y2 = match['bbox']
            confidence = match['confidence']
            class_name = match['class']
            
            # Цвет в зависимости от уверенности
            if confidence > 0.9:
                color = (0, 255, 0)  # Зеленый
            elif confidence > 0.7:
                color = (0, 255, 255)  # Желтый
            else:
                color = (0, 165, 255)  # Оранжевый
            
            # Рисуем рамку
            cv2.rectangle(img, (x1, y1), (x2, y2), color, 2)
            
            # Подпись
            label = f"{class_name}: {confidence:.2f}"
            cv2.putText(img, label, (x1, y1 - 5),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)
        
        return img
    
    def cleanup(self):
        """Очистка ресурсов"""
        if self.debug:
            cv2.destroyAllWindows()
        self.logger.info("Ресурсы очищены")


# Функция для создания шаблонов из игры
def create_templates_from_game():
    """
    Утилита для создания шаблонов из игры
    Запускает захват экрана и позволяет выделять области для шаблонов
    """
    import mss
    
    logger = Logger("TemplateCreator")
    matcher = TemplateMatcher()
    
    logger.info("Режим создания шаблонов")
    logger.info("Нажмите 's' для сохранения области, 'q' для выхода")
    
    with mss.mss() as sct:
        monitor = sct.monitors[1]
        
        while True:
            # Захватываем экран
            screenshot = sct.grab(monitor)
            frame = np.array(screenshot)
            frame = cv2.cvtColor(frame, cv2.COLOR_BGRA2BGR)
            
            # Показываем
            cv2.imshow('Create Templates', frame)
            
            key = cv2.waitKey(1) & 0xFF
            
            if key == ord('q'):
                break
            elif key == ord('s'):
                name = input("Введите имя шаблона: ").strip()
                if name:
                    matcher.create_template_from_roi(frame, name)
            
            cv2.waitKey(30)
    
    cv2.destroyAllWindows()


if __name__ == "__main__":
    # Тестирование
    create_templates_from_game()