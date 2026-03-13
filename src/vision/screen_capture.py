#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Модуль для захвата экрана игры
Использует MSS для максимальной производительности
Поддерживает захват области, сохранение скриншотов и подсчет FPS
"""

import os
import time
import cv2
import numpy as np
import mss
from pathlib import Path
from datetime import datetime
from typing import Optional, Tuple, Dict, List, Union
from ..utils.logger import Logger
from ..utils.helpers import ensure_dir


class ScreenCaptureError(Exception):
    """Исключение для ошибок захвата экрана"""
    pass


class ScreenCapture:
    """
    Класс для быстрого захвата экрана с помощью MSS
    Оптимизирован для игр - минимальная задержка, максимальный FPS
    """
    
    def __init__(self, 
                 region: Optional[Dict[str, int]] = None,
                 fps: int = 30,
                 monitor: int = 1,
                 save_screenshots: bool = False,
                 screenshot_dir: str = "data/raw",
                 target_window_title: Optional[str] = None):
        """
        Инициализация захвата экрана
        
        Args:
            region: Область захвата {'top': 0, 'left': 0, 'width': 1920, 'height': 1080}
                   Если None - захватывает весь монитор
            fps: Целевой FPS (кадров в секунду)
            monitor: Номер монитора (1 - основной)
            save_screenshots: Сохранять ли скриншоты
            screenshot_dir: Папка для сохранения скриншотов
            target_window_title: Заголовок окна для захвата (если нужно конкретное окно)
        """
        self.logger = Logger("ScreenCapture")
        
        # Инициализируем MSS
        self.sct = mss.mss()
        
        # Определяем регион захвата
        if region is None:
            # Захватываем весь монитор
            self.region = self.sct.monitors[monitor]
            self.logger.info(f"Захват всего монитора {monitor}")
        else:
            self.region = region
            self.logger.info(f"Захват области: {region}")
        
        # Если нужно захватывать конкретное окно
        self.target_window_title = target_window_title
        if target_window_title:
            self._find_window()
        
        # Параметры захвата
        self.fps = fps
        self.frame_time = 1.0 / fps
        self.last_capture = 0
        
        # Сохранение скриншотов
        self.save_screenshots = save_screenshots
        self.screenshot_dir = Path(screenshot_dir)
        if save_screenshots:
            ensure_dir(self.screenshot_dir)
            self.logger.info(f"Скриншоты будут сохраняться в: {self.screenshot_dir}")
        
        # Статистика
        self.frame_count = 0
        self.fps_start_time = time.time()
        self.actual_fps = 0
        self.capture_times = []
        
        # Кэш последнего кадра
        self.last_frame = None
        self.last_frame_time = 0
        
        # ============= НОВЫЙ КОД: Запись видео =============
        self.recording = False
        self.video_writer = None
        self.video_path = None
        self.recording_start_time = 0
        self.recorded_frames = 0
        # ===================================================
        
        self.logger.info(f"Захват экрана инициализирован. Целевой FPS: {fps}")
        self.logger.info(f"Размер захвата: {self.region['width']}x{self.region['height']}")
    
    def _find_window(self):
        """Находит окно по заголовку и устанавливает регион захвата"""
        try:
            import win32gui
            import win32con
            
            def callback(hwnd, windows):
                if win32gui.IsWindowVisible(hwnd) and win32gui.IsWindowEnabled(hwnd):
                    window_text = win32gui.GetWindowText(hwnd)
                    if self.target_window_title.lower() in window_text.lower():
                        rect = win32gui.GetWindowRect(hwnd)
                        windows.append({
                            'hwnd': hwnd,
                            'title': window_text,
                            'rect': rect
                        })
                return True
            
            windows = []
            win32gui.EnumWindows(callback, windows)
            
            if windows:
                # Берем первое найденное окно
                window = windows[0]
                rect = window['rect']
                
                self.region = {
                    'top': rect[1],
                    'left': rect[0],
                    'width': rect[2] - rect[0],
                    'height': rect[3] - rect[1]
                }
                
                self.logger.success(f"Найдено окно: {window['title']}")
                self.logger.info(f"Регион окна: {self.region}")
            else:
                self.logger.warning(f"Окно '{self.target_window_title}' не найдено")
                
        except ImportError:
            self.logger.warning("win32gui не доступен, захват окна невозможен")
        except Exception as e:
            self.logger.error(f"Ошибка поиска окна: {e}")
    
    def capture(self) -> Optional[np.ndarray]:
        """
        Захватывает один кадр с ограничением FPS
        
        Returns:
            numpy.ndarray: Изображение в формате BGR или None если слишком рано
        """
        current_time = time.time()
        
        # Ограничение FPS
        if current_time - self.last_capture < self.frame_time:
            return None
        
        try:
            # Захватываем экран
            screenshot = self.sct.grab(self.region)
            
            # Конвертируем в numpy array и меняем порядок цветов (BGRA -> BGR)
            frame = np.array(screenshot)
            frame = cv2.cvtColor(frame, cv2.COLOR_BGRA2BGR)
            
            # Обновляем статистику
            self.last_capture = current_time
            self.frame_count += 1
            self.capture_times.append(time.time() - current_time)
            
            # Сохраняем в кэш
            self.last_frame = frame
            self.last_frame_time = current_time
            
            # ============= НОВЫЙ КОД: Запись видео =============
            if self.recording and self.video_writer:
                self.video_writer.write(frame)
                self.recorded_frames += 1
            # ===================================================
            
            # Подсчет реального FPS каждую секунду
            if current_time - self.fps_start_time >= 1.0:
                self.actual_fps = self.frame_count
                self.logger.debug(f"Реальный FPS: {self.actual_fps}")
                self.frame_count = 0
                self.fps_start_time = current_time
                
                # Среднее время захвата
                if self.capture_times:
                    avg_capture = sum(self.capture_times) / len(self.capture_times) * 1000
                    self.logger.debug(f"Среднее время захвата: {avg_capture:.2f} мс")
                    self.capture_times = []
            
            # Сохраняем скриншот если нужно
            if self.save_screenshots and self.frame_count % 30 == 0:
                self.save_screenshot(frame)
            
            return frame
            
        except Exception as e:
            self.logger.error(f"Ошибка захвата экрана: {e}")
            return None
    
    # ============= НОВЫЙ КОД: Методы для записи видео =============
    
    def start_recording(self, output_file: Optional[str] = None, fps: Optional[int] = None):
        """
        Начинает запись видео
        
        Args:
            output_file: Путь для сохранения видео (если None - генерируется автоматически)
            fps: FPS для записи (если None - используется целевой FPS захвата)
            
        Returns:
            bool: True если запись начата успешно
        """
        if self.recording:
            self.logger.warning("Запись уже идет")
            return False
        
        # Генерируем имя файла
        if output_file is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_file = f"recording_{timestamp}.mp4"
        
        output_path = Path("recordings")
        ensure_dir(output_path)
        self.video_path = output_path / output_file
        
        # Определяем FPS для записи
        record_fps = fps if fps is not None else self.fps
        
        # Создаем VideoWriter
        fourcc = cv2.VideoWriter_fourcc(*'mp4v')
        frame_size = (self.region['width'], self.region['height'])
        
        self.video_writer = cv2.VideoWriter(
            str(self.video_path),
            fourcc,
            record_fps,
            frame_size
        )
        
        if not self.video_writer.isOpened():
            self.logger.error(f"Не удалось создать VideoWriter для {self.video_path}")
            return False
        
        self.recording = True
        self.recording_start_time = time.time()
        self.recorded_frames = 0
        
        self.logger.info(f"🎥 Запись видео начата: {self.video_path}")
        self.logger.info(f"   FPS: {record_fps}, Размер: {frame_size[0]}x{frame_size[1]}")
        
        return True
    
    def stop_recording(self) -> Optional[str]:
        """
        Останавливает запись видео
        
        Returns:
            Optional[str]: Путь к сохраненному видео или None
        """
        if not self.recording or not self.video_writer:
            self.logger.warning("Запись не была начата")
            return None
        
        # Освобождаем ресурсы
        self.video_writer.release()
        
        duration = time.time() - self.recording_start_time
        actual_fps = self.recorded_frames / duration if duration > 0 else 0
        
        self.logger.info(f"🎥 Запись видео остановлена: {self.video_path}")
        self.logger.info(f"   Кадров: {self.recorded_frames}, Длительность: {duration:.1f}с, FPS: {actual_fps:.1f}")
        
        self.recording = False
        self.video_writer = None
        
        return str(self.video_path)
    
    def is_recording(self) -> bool:
        """Возвращает статус записи"""
        return self.recording
    
    def get_recording_stats(self) -> Dict:
        """Возвращает статистику текущей записи"""
        if not self.recording:
            return {'recording': False}
        
        duration = time.time() - self.recording_start_time
        return {
            'recording': True,
            'path': str(self.video_path),
            'frames': self.recorded_frames,
            'duration': duration,
            'fps': self.recorded_frames / duration if duration > 0 else 0
        }
    
    # ==============================================================
    
    def capture_now(self) -> Optional[np.ndarray]:
        """
        Захватывает кадр немедленно без ограничения FPS
        
        Returns:
            numpy.ndarray: Изображение в формате BGR
        """
        try:
            screenshot = self.sct.grab(self.region)
            frame = np.array(screenshot)
            frame = cv2.cvtColor(frame, cv2.COLOR_BGRA2BGR)
            
            self.last_frame = frame
            self.last_frame_time = time.time()
            
            return frame
            
        except Exception as e:
            self.logger.error(f"Ошибка срочного захвата: {e}")
            return None
    
    def get_last_frame(self) -> Optional[np.ndarray]:
        """
        Возвращает последний захваченный кадр
        
        Returns:
            numpy.ndarray: Последний кадр или None
        """
        return self.last_frame
    
    def save_screenshot(self, frame: Optional[np.ndarray] = None, 
                        filename: Optional[str] = None) -> Optional[Path]:
        """
        Сохраняет скриншот в файл
        
        Args:
            frame: Кадр для сохранения (если None, используется последний)
            filename: Имя файла (если None, генерируется автоматически)
            
        Returns:
            Path: Путь к сохраненному файлу или None
        """
        if frame is None:
            frame = self.last_frame
            
        if frame is None:
            self.logger.warning("Нет кадра для сохранения")
            return None
        
        # Генерируем имя файла
        if filename is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")[:-3]
            filename = f"screenshot_{timestamp}.png"
        
        filepath = self.screenshot_dir / filename
        
        try:
            cv2.imwrite(str(filepath), frame)
            self.logger.debug(f"Скриншот сохранен: {filepath}")
            return filepath
        except Exception as e:
            self.logger.error(f"Ошибка сохранения скриншота: {e}")
            return None
    
    def set_region(self, region: Dict[str, int]):
        """
        Изменяет область захвата
        
        Args:
            region: Новая область {'top': 0, 'left': 0, 'width': 1920, 'height': 1080}
        """
        self.region = region
        self.logger.info(f"Область захвата изменена: {region}")
    
    def set_fps(self, fps: int):
        """
        Изменяет целевой FPS
        
        Args:
            fps: Новый FPS
        """
        self.fps = fps
        self.frame_time = 1.0 / fps
        self.logger.info(f"Целевой FPS изменен на {fps}")
    
    def get_resolution(self) -> Tuple[int, int]:
        """
        Возвращает разрешение захвата
        
        Returns:
            Tuple[int, int]: (ширина, высота)
        """
        return (self.region['width'], self.region['height'])
    
    def get_stats(self) -> Dict:
        """
        Возвращает статистику захвата
        
        Returns:
            Dict: Статистика
        """
        stats = {
            'fps_target': self.fps,
            'fps_actual': self.actual_fps,
            'resolution': self.get_resolution(),
            'total_frames': self.frame_count,
            'save_screenshots': self.save_screenshots,
            'recording': self.recording
        }
        
        if self.recording:
            stats['recording_stats'] = self.get_recording_stats()
        
        return stats
    
    def close(self):
        """Закрывает захват экрана и освобождает ресурсы"""
        # ============= НОВЫЙ КОД: Останавливаем запись =============
        if self.recording:
            self.stop_recording()
        # ===========================================================
        
        self.sct.close()
        self.logger.info("Захват экрана закрыт")
    
    def __enter__(self):
        """Поддержка контекстного менеджера"""
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Выход из контекстного менеджера"""
        self.close()