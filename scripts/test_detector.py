#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Скрипт для тестирования детектора YOLO на изображениях или видео
Позволяет проверить качество распознавания в реальном времени
"""

import os
import sys
import time
import cv2
import numpy as np
from pathlib import Path
from datetime import datetime
import argparse
from typing import Dict

# Добавляем путь к проекту
sys.path.append(str(Path(__file__).parent.parent))

from src.utils.logger import Logger
from src.ai.detector import YOLODetector
from src.vision.screen_capture import ScreenCapture
from src.vision.image_processor import ImageProcessor


class DetectorTester:
    """Класс для тестирования детектора"""
    
    def __init__(self, model_path: str, conf_threshold: float = 0.5,
                 device: str = 'auto', save_results: bool = False):
        """
        Инициализация тестера
        
        Args:
            model_path: Путь к модели
            conf_threshold: Порог уверенности
            device: Устройство
            save_results: Сохранять результаты
        """
        self.logger = Logger("DetectorTester")
        
        # Загружаем детектор
        self.logger.info(f"Загрузка модели из {model_path}")
        self.detector = YOLODetector(
            model_path=model_path,
            confidence_threshold=conf_threshold,
            device=device
        )
        
        self.processor = ImageProcessor(debug=True)
        self.save_results = save_results
        
        if save_results:
            self.results_dir = Path("test_results")
            self.results_dir.mkdir(exist_ok=True)
            self.logger.info(f"Результаты будут сохраняться в {self.results_dir}")
        
        self.stats = {
            'total_frames': 0,
            'total_detections': 0,
            'inference_times': []
        }
    
    def test_image(self, image_path: str, show: bool = True) -> Dict:
        """
        Тестирует детектор на одном изображении
        
        Args:
            image_path: Путь к изображению
            show: Показать результат
            
        Returns:
            Dict: Результаты детекции
        """
        image = cv2.imread(image_path)
        if image is None:
            self.logger.error(f"Не удалось загрузить изображение: {image_path}")
            return {}
        
        self.logger.info(f"Тестирование на изображении: {image_path}")
        
        # Детекция
        start_time = time.time()
        detections, vis_image = self.detector.detect(image, return_image=True)
        inference_time = (time.time() - start_time) * 1000
        
        self.stats['total_frames'] += 1
        self.stats['total_detections'] += len(detections)
        self.stats['inference_times'].append(inference_time)
        
        # Логируем результаты
        self.logger.info(f"Найдено объектов: {len(detections)}")
        self.logger.info(f"Время инференса: {inference_time:.2f} мс")
        
        # Показываем классы
        class_counts = {}
        for det in detections:
            class_name = det['class']
            class_counts[class_name] = class_counts.get(class_name, 0) + 1
        
        if class_counts:
            self.logger.info("Обнаруженные классы:")
            for class_name, count in class_counts.items():
                self.logger.info(f"  {class_name}: {count}")
        
        if show:
            # Показываем изображение
            cv2.imshow('Detection Result', vis_image)
            cv2.waitKey(0)
            cv2.destroyAllWindows()
        
        if self.save_results:
            # Сохраняем результат
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            save_path = self.results_dir / f"result_{timestamp}.jpg"
            cv2.imwrite(str(save_path), vis_image)
            self.logger.info(f"Результат сохранен: {save_path}")
        
        return {
            'detections': detections,
            'image': vis_image,
            'count': len(detections),
            'time_ms': inference_time,
            'classes': class_counts
        }
    
    def test_video(self, video_path: str, show: bool = True, max_frames: int = 0):
        """
        Тестирует детектор на видео
        
        Args:
            video_path: Путь к видео
            show: Показать видео
            max_frames: Максимальное количество кадров
        """
        cap = cv2.VideoCapture(video_path)
        
        if not cap.isOpened():
            self.logger.error(f"Не удалось открыть видео: {video_path}")
            return
        
        # Получаем информацию о видео
        fps = cap.get(cv2.CAP_PROP_FPS)
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        
        self.logger.info(f"Тестирование на видео: {video_path}")
        self.logger.info(f"Размер: {width}x{height}, FPS: {fps}, Кадров: {total_frames}")
        
        frame_count = 0
        fps_counter = 0
        fps_time = time.time()
        
        while True:
            ret, frame = cap.read()
            if not ret:
                break
            
            frame_count += 1
            fps_counter += 1
            
            # Детекция
            start_time = time.time()
            detections, vis_frame = self.detector.detect(frame, return_image=True)
            inference_time = (time.time() - start_time) * 1000
            
            self.stats['total_frames'] += 1
            self.stats['total_detections'] += len(detections)
            self.stats['inference_times'].append(inference_time)
            
            # Добавляем информацию на кадр
            cv2.putText(vis_frame, f"Frame: {frame_count}/{total_frames}", 
                       (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)
            cv2.putText(vis_frame, f"Detections: {len(detections)}", 
                       (10, 60), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)
            cv2.putText(vis_frame, f"Inference: {inference_time:.1f} ms", 
                       (10, 90), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)
            
            # Считаем FPS
            if time.time() - fps_time >= 1.0:
                cv2.putText(vis_frame, f"FPS: {fps_counter}", 
                           (10, 120), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)
                fps_counter = 0
                fps_time = time.time()
            
            if show:
                cv2.imshow('Video Detection', vis_frame)
                if cv2.waitKey(1) & 0xFF == ord('q'):
                    break
            
            if max_frames > 0 and frame_count >= max_frames:
                break
        
        cap.release()
        cv2.destroyAllWindows()
        
        self.logger.success(f"Обработано кадров: {frame_count}")
    
    def test_live(self, show: bool = True, duration: int = 0):
        """
        Тестирует детектор в реальном времени с экрана
        
        Args:
            show: Показать видео
            duration: Длительность теста (0 - бесконечно)
        """
        self.logger.info("Запуск live тестирования")
        self.logger.info("Нажмите 'q' для выхода")
        
        # Захват экрана
        screen = ScreenCapture(fps=30)
        
        frame_count = 0
        fps_counter = 0
        fps_time = time.time()
        start_time = time.time()
        
        try:
            while True:
                # Захватываем кадр
                frame = screen.capture()
                if frame is None:
                    time.sleep(0.01)
                    continue
                
                frame_count += 1
                fps_counter += 1
                
                # Детекция
                det_start = time.time()
                detections, vis_frame = self.detector.detect(frame, return_image=True)
                det_time = (time.time() - det_start) * 1000
                
                self.stats['total_frames'] += 1
                self.stats['total_detections'] += len(detections)
                self.stats['inference_times'].append(det_time)
                
                # Добавляем информацию
                cv2.putText(vis_frame, f"Detections: {len(detections)}", 
                           (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)
                cv2.putText(vis_frame, f"Time: {det_time:.1f} ms", 
                           (10, 60), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)
                
                # Считаем FPS
                if time.time() - fps_time >= 1.0:
                    cv2.putText(vis_frame, f"FPS: {fps_counter}", 
                               (10, 90), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)
                    fps_counter = 0
                    fps_time = time.time()
                
                if show:
                    cv2.imshow('Live Detection', vis_frame)
                    if cv2.waitKey(1) & 0xFF == ord('q'):
                        break
                
                # Проверяем длительность
                if duration > 0 and time.time() - start_time > duration:
                    break
                
        except KeyboardInterrupt:
            self.logger.info("Тест прерван")
        finally:
            screen.close()
            cv2.destroyAllWindows()
        
        self.show_stats()
    
    def show_stats(self):
        """Показывает статистику тестирования"""
        if not self.stats['inference_times']:
            return
        
        times = self.stats['inference_times']
        avg_time = sum(times) / len(times)
        max_time = max(times)
        min_time = min(times)
        
        self.logger.info("=" * 40)
        self.logger.info("СТАТИСТИКА ТЕСТИРОВАНИЯ")
        self.logger.info("=" * 40)
        self.logger.info(f"Всего кадров: {self.stats['total_frames']}")
        self.logger.info(f"Всего детекций: {self.stats['total_detections']}")
        self.logger.info(f"Среднее время: {avg_time:.2f} мс")
        self.logger.info(f"Мин время: {min_time:.2f} мс")
        self.logger.info(f"Макс время: {max_time:.2f} мс")
        self.logger.info(f"Детекций в среднем: {self.stats['total_detections'] / max(1, self.stats['total_frames']):.1f}")
        self.logger.info("=" * 40)


def main():
    """Главная функция"""
    parser = argparse.ArgumentParser(description='Тестирование YOLO детектора')
    
    parser.add_argument('--model', type=str, default='models/r2_best.pt',
                       help='Путь к модели')
    parser.add_argument('--conf', type=float, default=0.5,
                       help='Порог уверенности')
    parser.add_argument('--device', type=str, default='auto',
                       help='Устройство')
    parser.add_argument('--save', action='store_true',
                       help='Сохранять результаты')
    
    # Режимы работы
    parser.add_argument('--image', type=str,
                       help='Путь к изображению для теста')
    parser.add_argument('--video', type=str,
                       help='Путь к видео для теста')
    parser.add_argument('--live', action='store_true',
                       help='Live тест с экрана')
    parser.add_argument('--duration', type=int, default=0,
                       help='Длительность live теста (сек)')
    
    args = parser.parse_args()
    
    # Проверяем наличие модели
    model_path = args.model
    if not Path(model_path).exists():
        # Пробуем другие пути
        alternatives = [
            Path("models/r2_best.pt"),
            Path("runs/train/exp/weights/best.pt"),
            Path("yolov8n.pt")
        ]
        
        for alt in alternatives:
            if alt.exists():
                model_path = str(alt)
                break
    
    # Создаем тестер
    tester = DetectorTester(
        model_path=model_path,
        conf_threshold=args.conf,
        device=args.device,
        save_results=args.save
    )
    
    # Выполняем тест
    if args.image:
        tester.test_image(args.image)
    elif args.video:
        tester.test_video(args.video)
    elif args.live:
        tester.test_live(duration=args.duration)
    else:
        # Если нет аргументов, показываем справку
        parser.print_help()


if __name__ == "__main__":
    main()
