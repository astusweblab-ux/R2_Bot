#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Модуль детекции объектов с использованием YOLO (Ultralytics)
Поддерживает загрузку моделей, инференс, визуализацию результатов
"""

import os
import time
import cv2
import numpy as np
import torch
from pathlib import Path
from typing import Optional, List, Tuple, Dict, Union, Any
from ..utils.logger import Logger
from ..utils.helpers import ensure_dir


class YOLODetector:
    """
    Класс для детекции объектов с помощью YOLO
    Поддерживает загрузку предобученных моделей и дообученных на R2 Online
    """
    
    # Предобученные модели YOLO
    PRETRAINED_MODELS = {
        'yolov8n': 'yolov8n.pt',  # Nano (самая быстрая)
        'yolov8s': 'yolov8s.pt',  # Small
        'yolov8m': 'yolov8m.pt',  # Medium
        'yolov8l': 'yolov8l.pt',  # Large
        'yolov8x': 'yolov8x.pt',  # X-Large (самая точная)
    }
    
    def __init__(self,
                 model_path: Optional[str] = None,
                 confidence_threshold: float = 0.5,
                 iou_threshold: float = 0.45,
                 device: str = 'auto',
                 classes: Optional[List[str]] = None,
                 half_precision: bool = False,
                 max_detections: int = 100):
        """
        Инициализация детектора YOLO
        
        Args:
            model_path: Путь к модели (если None, загружается yolov8n)
            confidence_threshold: Порог уверенности
            iou_threshold: Порог IoU для NMS
            device: Устройство ('cuda', 'cpu', 'auto')
            classes: Список классов для детекции
            half_precision: Использовать половинную точность (FP16)
            max_detections: Максимальное количество детекций
        """
        self.logger = Logger("YOLODetector")
        
        # Параметры детекции
        self.confidence_threshold = confidence_threshold
        self.iou_threshold = iou_threshold
        self.classes = classes
        self.max_detections = max_detections
        
        # Определяем устройство
        self.device = self._setup_device(device)
        
        # Загружаем модель
        self.model = self._load_model(model_path)
        
        # Настройка половинной точности
        self.half_precision = half_precision and self.device == 'cuda'
        if self.half_precision:
            self.model = self.model.half()
            self.logger.info("Используется половинная точность (FP16)")
        
        # Кэш для результатов
        self.last_detections = []
        self.last_frame = None
        self.inference_time = 0
        self.total_inferences = 0
        
        # Цвета для классов (для визуализации)
        self.class_colors = self._generate_colors()
        
        self.logger.success(f"Детектор YOLO инициализирован на устройстве: {self.device}")
    
    def _setup_device(self, device: str) -> str:
        """
        Настраивает устройство для инференса
        
        Args:
            device: Желаемое устройство
            
        Returns:
            str: Фактическое устройство
        """
        if device == 'auto':
            if torch.cuda.is_available():
                device = 'cuda'
                gpu_name = torch.cuda.get_device_name(0)
                gpu_memory = torch.cuda.get_device_properties(0).total_memory / 1e9
                self.logger.info(f"CUDA доступна: {gpu_name} ({gpu_memory:.1f} GB)")
            else:
                device = 'cpu'
                self.logger.info("CUDA не найдена, используется CPU")
        
        return device
    
    def _load_model(self, model_path: Optional[str]) -> Any:
        """
        Загружает модель YOLO
        
        Args:
            model_path: Путь к модели
            
        Returns:
            Модель YOLO
        """
        try:
            from ultralytics import YOLO
            
            if model_path and Path(model_path).exists():
                # Загружаем пользовательскую модель
                self.logger.info(f"Загрузка модели из: {model_path}")
                model = YOLO(model_path)
                self.logger.success(f"Модель загружена: {Path(model_path).name}")
            else:
                # Загружаем предобученную модель
                if model_path in self.PRETRAINED_MODELS:
                    model_name = self.PRETRAINED_MODELS[model_path]
                else:
                    model_name = self.PRETRAINED_MODELS['yolov8n']
                
                self.logger.info(f"Загрузка предобученной модели: {model_name}")
                model = YOLO(model_name)
                self.logger.success(f"Предобученная модель загружена: {model_name}")
            
            # Перемещаем на устройство
            if self.device != 'cpu':
                model.to(self.device)
            
            # Получаем информацию о классах
            if hasattr(model, 'names'):
                self.class_names = model.names
                self.logger.info(f"Классы модели: {len(self.class_names)}")
            else:
                self.class_names = {}
            
            return model
            
        except ImportError as e:
            self.logger.error(f"Ultralytics YOLO не установлена: {e}")
            self.logger.error("Установите: pip install ultralytics")
            raise
        except Exception as e:
            self.logger.error(f"Ошибка загрузки модели: {e}")
            raise
    
    def detect(self,
              image: np.ndarray,
              return_image: bool = False) -> Union[List[Dict], Tuple[List[Dict], np.ndarray]]:
        """
        Детектирует объекты на изображении
        
        Args:
            image: Изображение (BGR или RGB)
            return_image: Возвращать изображение с рамками
            
        Returns:
            List[Dict]: Список детекций или (детекции, изображение)
        """
        if image is None:
            self.logger.error("Изображение отсутствует")
            return [] if not return_image else ([], None)
        
        start_time = time.time()
        
        try:
            # Выполняем инференс
            results = self.model(
                image,
                conf=self.confidence_threshold,
                iou=self.iou_threshold,
                max_det=self.max_detections,
                device=self.device,
                verbose=False
            )
            
            # Обрабатываем результаты
            detections = self._process_results(results[0] if results else None)
            
            # Обновляем статистику
            self.inference_time = time.time() - start_time
            self.total_inferences += 1
            self.last_detections = detections
            self.last_frame = image.copy()
            
            if self.total_inferences % 100 == 0:
                avg_time = self.inference_time / self.total_inferences * 1000
                self.logger.debug(f"Среднее время инференса: {avg_time:.2f} мс")
            
            if return_image:
                # Рисуем рамки на изображении
                vis_image = self.draw_detections(image, detections)
                return detections, vis_image
            
            return detections
            
        except Exception as e:
            self.logger.error(f"Ошибка детекции: {e}")
            return [] if not return_image else ([], image)
    
    def _process_results(self, results) -> List[Dict]:
        """
        Обрабатывает результаты YOLO
        
        Args:
            results: Результаты от YOLO
            
        Returns:
            List[Dict]: Список детекций
        """
        detections = []
        
        if results is None or results.boxes is None:
            return detections
        
        boxes = results.boxes
        
        for i, box in enumerate(boxes):
            # Координаты бокса
            xyxy = box.xyxy[0].cpu().numpy()
            x1, y1, x2, y2 = map(int, xyxy)
            
            # Уверенность и класс
            confidence = float(box.conf[0].cpu().numpy())
            class_id = int(box.cls[0].cpu().numpy())
            class_name = self.class_names.get(class_id, f"class_{class_id}")
            
            # Фильтруем по классам если нужно
            if self.classes and class_name not in self.classes:
                continue
            
            detection = {
                'id': i,
                'class': class_name,
                'class_id': class_id,
                'confidence': confidence,
                'bbox': (x1, y1, x2, y2),
                'center': ((x1 + x2) // 2, (y1 + y2) // 2),
                'width': x2 - x1,
                'height': y2 - y1,
                'area': (x2 - x1) * (y2 - y1)
            }
            
            # Добавляем ключевые точки если есть
            if hasattr(box, 'keypoints') and box.keypoints is not None:
                keypoints = box.keypoints[0].cpu().numpy()
                detection['keypoints'] = keypoints.tolist()
            
            detections.append(detection)
        
        return detections
    
    def detect_batch(self, images: List[np.ndarray]) -> List[List[Dict]]:
        """
        Детектирует объекты на нескольких изображениях
        
        Args:
            images: Список изображений
            
        Returns:
            List[List[Dict]]: Список детекций для каждого изображения
        """
        if not images:
            return []
        
        try:
            # Выполняем батч-инференс
            results = self.model(
                images,
                conf=self.confidence_threshold,
                iou=self.iou_threshold,
                max_det=self.max_detections,
                device=self.device,
                verbose=False
            )
            
            all_detections = []
            for result in results:
                detections = self._process_results(result)
                all_detections.append(detections)
            
            return all_detections
            
        except Exception as e:
            self.logger.error(f"Ошибка батч-детекции: {e}")
            return [[] for _ in images]
    
    def detect_from_screen(self, screen_capture, return_image: bool = False):
        """
        Детектирует объекты на скриншоте экрана
        
        Args:
            screen_capture: Объект ScreenCapture
            return_image: Возвращать изображение с рамками
        """
        frame = screen_capture.capture()
        if frame is not None:
            return self.detect(frame, return_image)
        return [] if not return_image else ([], None)
    
    def draw_detections(self,
                        image: np.ndarray,
                        detections: List[Dict],
                        draw_labels: bool = True,
                        draw_centers: bool = True) -> np.ndarray:
        """
        Рисует рамки детекций на изображении
        
        Args:
            image: Исходное изображение
            detections: Список детекций
            draw_labels: Рисовать подписи
            draw_centers: Рисовать центры
            
        Returns:
            np.ndarray: Изображение с рамками
        """
        img = image.copy()
        
        for det in detections:
            x1, y1, x2, y2 = det['bbox']
            class_name = det['class']
            confidence = det['confidence']
            
            # Получаем цвет для класса
            color = self.class_colors.get(class_name, (0, 255, 0))
            
            # Рисуем рамку
            cv2.rectangle(img, (x1, y1), (x2, y2), color, 2)
            
            # Рисуем центр
            if draw_centers and 'center' in det:
                cx, cy = det['center']
                cv2.circle(img, (cx, cy), 4, (0, 0, 255), -1)
            
            # Рисуем подпись
            if draw_labels:
                label = f"{class_name} {confidence:.2f}"
                
                # Размер текста
                (w, h), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 2)
                
                # Фон для текста
                cv2.rectangle(img, (x1, y1 - h - 10), (x1 + w, y1), color, -1)
                
                # Текст
                cv2.putText(img, label, (x1 + 2, y1 - 5),
                           cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 2)
            
            # Рисуем ключевые точки если есть
            if 'keypoints' in det:
                for kp in det['keypoints']:
                    if len(kp) >= 2:
                        cv2.circle(img, (int(kp[0]), int(kp[1])), 3, (255, 255, 0), -1)
        
        return img
    
    def _generate_colors(self) -> Dict[str, Tuple[int, int, int]]:
        """
        Генерирует цвета для классов
        
        Returns:
            Dict: Словарь цветов для классов
        """
        colors = {}
        
        # Предопределенные цвета для основных классов
        predefined = {
            'player': (255, 0, 0),      # Синий
            'enemy': (0, 0, 255),       # Красный
            'monster': (0, 255, 0),     # Зеленый
            'npc': (255, 255, 0),       # Голубой
            'item': (0, 255, 255),      # Желтый
            'hp_potion': (0, 255, 0),   # Зеленый
            'mp_potion': (255, 0, 255), # Пурпурный
            'portal': (255, 128, 0),    # Оранжевый
            'chest': (128, 0, 128),     # Фиолетовый
            'resource': (0, 128, 255),  # Оранжево-желтый
        }
        
        # Генерируем случайные цвета для остальных
        for i, (class_name, color) in enumerate(predefined.items()):
            colors[class_name] = color
        
        return colors
    
    def get_objects_by_class(self, class_name: str) -> List[Dict]:
        """
        Возвращает детекции определенного класса
        
        Args:
            class_name: Имя класса
            
        Returns:
            List[Dict]: Детекции указанного класса
        """
        return [d for d in self.last_detections if d['class'] == class_name]
    
    def get_nearest_object(self,
                          class_name: str,
                          reference_point: Optional[Tuple[int, int]] = None) -> Optional[Dict]:
        """
        Возвращает ближайший объект указанного класса
        
        Args:
            class_name: Имя класса
            reference_point: Точка отсчета (по умолчанию центр экрана)
            
        Returns:
            Dict: Ближайший объект или None
        """
        objects = self.get_objects_by_class(class_name)
        
        if not objects:
            return None
        
        if reference_point is None:
            # По умолчанию центр экрана (960, 540 для Full HD)
            reference_point = (960, 540)
        
        # Сортируем по расстоянию
        objects.sort(key=lambda obj: self._distance(obj['center'], reference_point))
        
        return objects[0]
    
    def _distance(self, p1: Tuple[int, int], p2: Tuple[int, int]) -> float:
        """Вычисляет евклидово расстояние"""
        return ((p1[0] - p2[0]) ** 2 + (p1[1] - p2[1]) ** 2) ** 0.5
    
    def get_stats(self) -> Dict:
        """
        Возвращает статистику детектора
        
        Returns:
            Dict: Статистика
        """
        return {
            'device': self.device,
            'total_inferences': self.total_inferences,
            'avg_inference_time': self.inference_time / max(1, self.total_inferences) * 1000,
            'confidence_threshold': self.confidence_threshold,
            'model_classes': len(self.class_names),
            'half_precision': self.half_precision,
        }
    
    def save_detection(self,
                      image: np.ndarray,
                      detections: List[Dict],
                      save_path: str):
        """
        Сохраняет изображение с детекциями
        
        Args:
            image: Исходное изображение
            detections: Список детекций
            save_path: Путь для сохранения
        """
        vis_image = self.draw_detections(image, detections)
        cv2.imwrite(save_path, vis_image)
        self.logger.info(f"Изображение с детекциями сохранено: {save_path}")
    
    def export_to_onnx(self, export_path: str = "models/model.onnx"):
        """
        Экспортирует модель в формат ONNX
        
        Args:
            export_path: Путь для сохранения
        """
        try:
            self.logger.info(f"Экспорт модели в ONNX: {export_path}")
            
            # Убеждаемся что папка существует
            ensure_dir(Path(export_path).parent)
            
            # Экспортируем
            self.model.export(format='onnx', imgsz=[640, 640])
            
            self.logger.success(f"Модель экспортирована: {export_path}")
        except Exception as e:
            self.logger.error(f"Ошибка экспорта: {e}")
    
    def export_to_torchscript(self, export_path: str = "models/model.torchscript"):
        """
        Экспортирует модель в TorchScript
        
        Args:
            export_path: Путь для сохранения
        """
        try:
            self.logger.info(f"Экспорт модели в TorchScript: {export_path}")
            
            ensure_dir(Path(export_path).parent)
            
            # Экспортируем
            self.model.export(format='torchscript', imgsz=[640, 640])
            
            self.logger.success(f"Модель экспортирована: {export_path}")
        except Exception as e:
            self.logger.error(f"Ошибка экспорта: {e}")
    
    def cleanup(self):
        """Очистка ресурсов"""
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
        self.logger.info("Ресурсы детектора очищены")
    
    def __del__(self):
        """Деструктор"""
        self.cleanup()