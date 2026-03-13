#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Скрипт для захвата скриншотов из игры для создания датасета
Запускает захват экрана с заданным интервалом
"""

import os
import sys
import time
import cv2
import numpy as np
from pathlib import Path
from datetime import datetime
import argparse
import threading
from queue import Queue
from typing import Optional, Dict

# Добавляем путь к проекту
sys.path.append(str(Path(__file__).parent.parent))

from src.utils.logger import Logger
from src.vision.screen_capture import ScreenCapture
from src.utils.helpers import ensure_dir


class ScreenshotCollector:
    """
    Класс для сбора скриншотов для обучения
    Позволяет захватывать экран с заданным интервалом
    """
    
    def __init__(self, output_dir: str = "data/raw", 
                 interval: float = 5.0,
                 region: Optional[Dict] = None,
                 max_screenshots: int = 0,
                 auto_stop: bool = False):
        """
        Инициализация коллектора скриншотов
        
        Args:
            output_dir: Папка для сохранения
            interval: Интервал между скриншотами (сек)
            region: Область захвата
            max_screenshots: Максимальное количество скриншотов
            auto_stop: Автоматически останавливаться
        """
        self.logger = Logger("ScreenshotCollector")
        
        # Настройки
        self.output_dir = Path(output_dir)
        ensure_dir(self.output_dir)
        
        self.interval = interval
        self.max_screenshots = max_screenshots
        self.auto_stop = auto_stop
        
        # Захват экрана
        self.screen = ScreenCapture(region=region, fps=30)
        
        # Состояние
        self.is_running = False
        self.collected = 0
        self.start_time = None
        self.last_capture = 0
        
        # Очередь для асинхронного сохранения
        self.save_queue = Queue()
        self.save_thread = None
        
        self.logger.info(f"ScreenshotCollector инициализирован")
        self.logger.info(f"Папка сохранения: {self.output_dir}")
        self.logger.info(f"Интервал: {interval} сек")
    
    def start(self):
        """Запускает сбор скриншотов"""
        self.is_running = True
        self.start_time = time.time()
        self.collected = 0
        
        # Запускаем поток для сохранения
        self.save_thread = threading.Thread(target=self._save_worker)
        self.save_thread.daemon = True
        self.save_thread.start()
        
        self.logger.info("Сбор скриншотов запущен")
        self.logger.info("Нажмите Ctrl+C для остановки")
        
        try:
            self._capture_loop()
        except KeyboardInterrupt:
            self.logger.info("\nПолучен сигнал остановки")
        finally:
            self.stop()
    
    def _capture_loop(self):
        """Основной цикл захвата"""
        while self.is_running:
            current_time = time.time()
            
            # Проверяем интервал
            if current_time - self.last_capture >= self.interval:
                # Захватываем кадр
                frame = self.screen.capture_now()
                
                if frame is not None:
                    # Добавляем в очередь на сохранение
                    self.save_queue.put(frame)
                    self.collected += 1
                    self.last_capture = current_time
                    
                    # Прогресс
                    elapsed = current_time - self.start_time
                    rate = self.collected / elapsed if elapsed > 0 else 0
                    
                    self.logger.info(f"[{self.collected}] Скриншот захвачен "
                                    f"(прошло: {elapsed:.1f}с, темп: {rate:.2f}/сек)")
                    
                    # Проверяем лимит
                    if self.max_screenshots > 0 and self.collected >= self.max_screenshots:
                        self.logger.info(f"Достигнут лимит в {self.max_screenshots} скриншотов")
                        if self.auto_stop:
                            self.is_running = False
                            break
            
            # Небольшая задержка
            time.sleep(0.1)
    
    def _save_worker(self):
        """Поток для асинхронного сохранения"""
        while True:
            try:
                frame = self.save_queue.get(timeout=1.0)
                self._save_screenshot(frame)
                self.save_queue.task_done()
            except:
                if not self.is_running and self.save_queue.empty():
                    break
    
    def _save_screenshot(self, frame: np.ndarray):
        """
        Сохраняет скриншот в файл
        
        Args:
            frame: Кадр для сохранения
        """
        # Генерируем имя файла
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")[:-3]
        filename = f"r2_{timestamp}.png"
        filepath = self.output_dir / filename
        
        # Сохраняем
        cv2.imwrite(str(filepath), frame)
    
    def stop(self):
        """Останавливает сбор скриншотов"""
        self.is_running = False
        
        # Ждем завершения сохранения
        if self.save_thread and self.save_thread.is_alive():
            self.save_queue.join()
        
        self.screen.close()
        
        elapsed = time.time() - self.start_time if self.start_time else 0
        self.logger.success(f"Сбор завершен. Сохранено {self.collected} скриншотов")
        self.logger.success(f"Время работы: {elapsed:.1f} сек")
        self.logger.success(f"Средний темп: {self.collected/elapsed:.2f}/сек" if elapsed > 0 else "N/A")
    
    def get_stats(self) -> Dict:
        """
        Возвращает статистику
        
        Returns:
            Dict: Статистика
        """
        elapsed = time.time() - self.start_time if self.start_time else 0
        return {
            'collected': self.collected,
            'elapsed': elapsed,
            'rate': self.collected / elapsed if elapsed > 0 else 0,
            'queue_size': self.save_queue.qsize()
        }


class ManualCollector:
    """
    Ручной сбор скриншотов с возможностью выбора области
    Позволяет нажимать клавишу для сохранения кадра
    """
    
    def __init__(self, output_dir: str = "data/raw"):
        """
        Инициализация ручного коллектора
        
        Args:
            output_dir: Папка для сохранения
        """
        self.logger = Logger("ManualCollector")
        
        self.output_dir = Path(output_dir)
        ensure_dir(self.output_dir)
        
        self.screen = ScreenCapture(fps=30)
        self.collected = 0
        
        self.logger.info("Ручной сборщик инициализирован")
        self.logger.info(f"Папка сохранения: {self.output_dir}")
    
    def start(self):
        """Запускает ручной сбор"""
        self.logger.info("Ручной сбор запущен")
        self.logger.info("Нажмите SPACE для сохранения скриншота")
        self.logger.info("Нажмите ESC для выхода")
        
        try:
            self._capture_loop()
        except KeyboardInterrupt:
            self.logger.info("\nПолучен сигнал остановки")
        finally:
            self.screen.close()
            cv2.destroyAllWindows()
    
    def _capture_loop(self):
        """Цикл захвата с отображением"""
        cv2.namedWindow('Capture', cv2.WINDOW_NORMAL)
        
        while True:
            # Захватываем кадр
            frame = self.screen.capture_now()
            
            if frame is None:
                time.sleep(0.01)
                continue
            
            # Добавляем информацию на кадр
            info_frame = frame.copy()
            cv2.putText(info_frame, f"Saved: {self.collected}", 
                       (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)
            cv2.putText(info_frame, "SPACE - save, ESC - exit", 
                       (10, 60), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
            
            # Показываем
            cv2.imshow('Capture', info_frame)
            
            # Обрабатываем клавиши
            key = cv2.waitKey(1) & 0xFF
            
            if key == 27:  # ESC
                break
            elif key == 32:  # SPACE
                self._save_screenshot(frame)
                self.collected += 1
                self.logger.info(f"Сохранен скриншот #{self.collected}")
    
    def _save_screenshot(self, frame: np.ndarray):
        """
        Сохраняет скриншот
        
        Args:
            frame: Кадр
        """
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")[:-3]
        filename = f"r2_manual_{timestamp}.png"
        filepath = self.output_dir / filename
        
        cv2.imwrite(str(filepath), frame)


def main():
    """Главная функция"""
    parser = argparse.ArgumentParser(description='Сбор скриншотов для обучения')
    
    parser.add_argument('--output', type=str, default='data/raw',
                       help='Папка для сохранения')
    parser.add_argument('--interval', type=float, default=5.0,
                       help='Интервал между скриншотами (сек)')
    parser.add_argument('--max', type=int, default=0,
                       help='Максимальное количество скриншотов')
    parser.add_argument('--manual', action='store_true',
                       help='Ручной режим (с нажатием клавиши)')
    parser.add_argument('--auto-stop', action='store_true',
                       help='Автоматическая остановка при достижении лимита')
    
    args = parser.parse_args()
    
    if args.manual:
        # Ручной режим
        collector = ManualCollector(output_dir=args.output)
        collector.start()
    else:
        # Автоматический режим
        collector = ScreenshotCollector(
            output_dir=args.output,
            interval=args.interval,
            max_screenshots=args.max,
            auto_stop=args.auto_stop
        )
        collector.start()


if __name__ == "__main__":
    main()
