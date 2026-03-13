#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Модуль для логирования с цветным выводом в консоль и записью в файл
Поддерживает разные уровни логирования и цветовое кодирование
"""

import os
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Optional, Union
import traceback

class Logger:
    """
    Класс для цветного логирования в консоль и файл
    
    Пример использования:
        logger = Logger("MyModule", log_to_file=True)
        logger.info("Информационное сообщение")
        logger.success("Успешная операция")
        logger.warning("Предупреждение")
        logger.error("Ошибка")
        logger.debug("Отладочная информация")
    """
    
    # ANSI цветовые коды для консоли
    COLORS = {
        'INFO': '\033[94m',      # Синий
        'SUCCESS': '\033[92m',    # Зеленый
        'WARNING': '\033[93m',    # Желтый
        'ERROR': '\033[91m',      # Красный
        'DEBUG': '\033[96m',      # Голубой
        'CRITICAL': '\033[95m',   # Пурпурный
        'RESET': '\033[0m',       # Сброс цвета
        'BOLD': '\033[1m',        # Жирный
        'UNDERLINE': '\033[4m',   # Подчеркнутый
    }
    
    # Эмодзи для разных уровней
    EMOJI = {
        'INFO': 'ℹ️',
        'SUCCESS': '✅',
        'WARNING': '⚠️',
        'ERROR': '❌',
        'DEBUG': '🔍',
        'CRITICAL': '‼️',
        'START': '🚀',
        'STOP': '🛑',
        'WAIT': '⏳',
        'DONE': '✨',
    }
    
    # Уровни логирования (числовые значения)
    LEVELS = {
        'DEBUG': 10,
        'INFO': 20,
        'SUCCESS': 25,
        'WARNING': 30,
        'ERROR': 40,
        'CRITICAL': 50,
    }
    
    def __init__(self, 
                 name: str, 
                 log_to_file: bool = False, 
                 log_file: Optional[str] = None,
                 log_level: str = 'INFO',
                 max_log_size: int = 10 * 1024 * 1024,  # 10 MB
                 backup_count: int = 5):
        """
        Инициализация логгера
        
        Args:
            name: Имя модуля (будет отображаться в логах)
            log_to_file: Сохранять ли логи в файл
            log_file: Путь к файлу логов (если None, создается автоматически)
            log_level: Уровень логирования (DEBUG, INFO, WARNING, ERROR)
            max_log_size: Максимальный размер файла лога в байтах
            backup_count: Количество сохраняемых бэкапов
        """
        self.name = name
        self.log_to_file = log_to_file
        self.log_level = log_level.upper()
        self.max_log_size = max_log_size
        self.backup_count = backup_count
        
        # Создаем папку для логов если нужно
        if log_to_file:
            if log_file is None:
                # Автоматическое имя файла
                timestamp = datetime.now().strftime('%Y%m%d')
                log_dir = Path('logs')
                log_dir.mkdir(exist_ok=True)
                log_file = str(log_dir / f'bot_{timestamp}.log')
            
            self.log_file = Path(log_file)
            self.log_file.parent.mkdir(exist_ok=True)
            
            # Проверяем размер файла и делаем ротацию если нужно
            self._check_rotation()
            
            # Открываем файл для записи
            self.file_handler = open(self.log_file, 'a', encoding='utf-8')
        else:
            self.file_handler = None
        
        # Статистика
        self.stats = {
            'info': 0,
            'success': 0,
            'warning': 0,
            'error': 0,
            'debug': 0,
            'critical': 0,
            'start_time': time.time()
        }
        
        # Логируем запуск
        self._log('INFO', f"Логгер инициализирован для модуля '{name}'", show_stats=False)
    
    def _check_rotation(self):
        """Проверяет размер файла и выполняет ротацию если нужно"""
        if self.log_file.exists() and self.log_file.stat().st_size > self.max_log_size:
            # Делаем ротацию файлов
            for i in range(self.backup_count - 1, 0, -1):
                old_file = self.log_file.with_suffix(f'.log.{i}')
                new_file = self.log_file.with_suffix(f'.log.{i+1}')
                if old_file.exists():
                    old_file.rename(new_file)
            
            # Переименовываем текущий файл
            if self.log_file.exists():
                self.log_file.rename(self.log_file.with_suffix('.log.1'))
    
    def _log(self, level: str, message: str, show_stats: bool = True):
        """
        Внутренний метод для записи лога
        
        Args:
            level: Уровень логирования
            message: Сообщение
            show_stats: Показывать ли статистику
        """
        # Проверяем уровень логирования
        if self.LEVELS.get(level, 0) < self.LEVELS.get(self.log_level, 20):
            return
        
        timestamp = datetime.now().strftime('%H:%M:%S.%f')[:-3]
        date_str = datetime.now().strftime('%Y-%m-%d')
        emoji = self.EMOJI.get(level, '•')
        color = self.COLORS.get(level, self.COLORS['RESET'])
        
        # Обновляем статистику
        level_lower = level.lower()
        if level_lower in self.stats:
            self.stats[level_lower] += 1
        
        # Форматируем сообщение для консоли (с цветом)
        console_message = (f"{color}[{timestamp}][{emoji} {level}][{self.name}] "
                          f"{message}{self.COLORS['RESET']}")
        
        # Выводим в консоль
        print(console_message)
        sys.stdout.flush()
        
        # Записываем в файл если нужно (без цветов)
        if self.file_handler:
            plain_message = f"[{date_str} {timestamp}][{level}][{self.name}] {message}\n"
            self.file_handler.write(plain_message)
            self.file_handler.flush()
            
            # Проверяем размер файла
            if self.log_file.stat().st_size > self.max_log_size:
                self.file_handler.close()
                self._check_rotation()
                self.file_handler = open(self.log_file, 'a', encoding='utf-8')
        
        # Для критических ошибок печатаем стек-трейс
        if level == 'CRITICAL':
            traceback.print_exc()
    
    def info(self, message: str):
        """Информационное сообщение"""
        self._log('INFO', message)
    
    def success(self, message: str):
        """Сообщение об успехе"""
        self._log('SUCCESS', message)
    
    def warning(self, message: str):
        """Предупреждение"""
        self._log('WARNING', message)
    
    def error(self, message: str):
        """Ошибка"""
        self._log('ERROR', message)
    
    def debug(self, message: str):
        """Отладочное сообщение"""
        self._log('DEBUG', message)
    
    def critical(self, message: str):
        """Критическая ошибка"""
        self._log('CRITICAL', message)
    
    def start(self, message: str):
        """Сообщение о начале процесса"""
        self._log('INFO', f"{self.EMOJI['START']} {message}")
    
    def stop(self, message: str):
        """Сообщение об окончании процесса"""
        self._log('INFO', f"{self.EMOJI['STOP']} {message}")
    
    def done(self, message: str):
        """Сообщение о завершении"""
        self._log('SUCCESS', f"{self.EMOJI['DONE']} {message}")
    
    def wait(self, message: str):
        """Сообщение об ожидании"""
        self._log('INFO', f"{self.EMOJI['WAIT']} {message}")
    
    def progress(self, current: int, total: int, message: str = ""):
        """
        Отображает прогресс
        
        Args:
            current: Текущее значение
            total: Общее значение
            message: Дополнительное сообщение
        """
        percentage = (current / total) * 100
        bar_length = 30
        filled = int(bar_length * current // total)
        bar = '█' * filled + '░' * (bar_length - filled)
        
        msg = f"[{bar}] {current}/{total} ({percentage:.1f}%)"
        if message:
            msg += f" - {message}"
        
        print(f"\r{msg}", end='', flush=True)
        
        if current == total:
            print()  # Новая строка в конце
    
    def stats(self):
        """Выводит статистику"""
        elapsed = time.time() - self.stats['start_time']
        hours = int(elapsed // 3600)
        minutes = int((elapsed % 3600) // 60)
        seconds = int(elapsed % 60)
        
        self.info("=" * 50)
        self.info("СТАТИСТИКА ЛОГГЕРА")
        self.info(f"Время работы: {hours:02d}:{minutes:02d}:{seconds:02d}")
        self.info(f"INFO: {self.stats['info']}")
        self.info(f"SUCCESS: {self.stats['success']}")
        self.info(f"WARNING: {self.stats['warning']}")
        self.info(f"ERROR: {self.stats['error']}")
        self.info(f"DEBUG: {self.stats['debug']}")
        self.info(f"CRITICAL: {self.stats['critical']}")
        self.info("=" * 50)
    
    def __del__(self):
        """Закрываем файл при удалении объекта"""
        if self.file_handler:
            self.file_handler.close()
    
    def __enter__(self):
        """Поддержка контекстного менеджера"""
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Выход из контекстного менеджера"""
        if self.file_handler:
            self.file_handler.close()


# Функция для быстрого создания логгера
def get_logger(name: str, **kwargs) -> Logger:
    """
    Быстрое создание логгера
    
    Args:
        name: Имя модуля
        **kwargs: Дополнительные параметры для Logger
        
    Returns:
        Logger: Объект логгера
    """
    return Logger(name, **kwargs)