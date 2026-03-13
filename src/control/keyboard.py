#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Модуль для эмуляции нажатий клавиатуры
Использует Windows API для надежной работы в играх
Поддерживает все основные клавиши, комбинации и человеческое поведение
"""

import time
import ctypes
import random
from ctypes import wintypes
from typing import Dict, List, Optional, Tuple, Union
from ..utils.logger import Logger


# Константы виртуальных клавиш Windows
VK_CODES = {
    # Буквы
    'a': 0x41, 'b': 0x42, 'c': 0x43, 'd': 0x44, 'e': 0x45,
    'f': 0x46, 'g': 0x47, 'h': 0x48, 'i': 0x49, 'j': 0x4A,
    'k': 0x4B, 'l': 0x4C, 'm': 0x4D, 'n': 0x4E, 'o': 0x4F,
    'p': 0x50, 'q': 0x51, 'r': 0x52, 's': 0x53, 't': 0x54,
    'u': 0x55, 'v': 0x56, 'w': 0x57, 'x': 0x58, 'y': 0x59,
    'z': 0x5A,
    
    # Цифры
    '0': 0x30, '1': 0x31, '2': 0x32, '3': 0x33, '4': 0x34,
    '5': 0x35, '6': 0x36, '7': 0x37, '8': 0x38, '9': 0x39,
    
    # Функциональные
    'f1': 0x70, 'f2': 0x71, 'f3': 0x72, 'f4': 0x73, 'f5': 0x74,
    'f6': 0x75, 'f7': 0x76, 'f8': 0x77, 'f9': 0x78, 'f10': 0x79,
    'f11': 0x7A, 'f12': 0x7B,
    
    # Специальные
    'space': 0x20, 'enter': 0x0D, 'esc': 0x1B, 'tab': 0x09,
    'backspace': 0x08, 'delete': 0x2E, 'insert': 0x2D,
    'home': 0x24, 'end': 0x23, 'pageup': 0x21, 'pagedown': 0x22,
    
    # Модификаторы
    'shift': 0x10, 'ctrl': 0x11, 'alt': 0x12,
    'lshift': 0xA0, 'rshift': 0xA1, 'lctrl': 0xA2, 'rctrl': 0xA3,
    'lalt': 0xA4, 'ralt': 0xA5,
    
    # Стрелки
    'up': 0x26, 'down': 0x28, 'left': 0x25, 'right': 0x27,
    
    # NumPad
    'num0': 0x60, 'num1': 0x61, 'num2': 0x62, 'num3': 0x63,
    'num4': 0x64, 'num5': 0x65, 'num6': 0x66, 'num7': 0x67,
    'num8': 0x68, 'num9': 0x69, 'numlock': 0x90,
    
    # Прочее
    'capslock': 0x14, 'scrolllock': 0x91,
    'printscreen': 0x2C, 'pause': 0x13,
}

# Константы для keybd_event
KEYEVENTF_KEYDOWN = 0x0000
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_EXTENDEDKEY = 0x0001


class KeyboardController:
    """
    Класс для эмуляции нажатий клавиатуры через Windows API
    Поддерживает нажатие, отпускание, тапы и комбинации клавиш
    """
    
    def __init__(self, human_like: bool = True):
        """
        Инициализация контроллера клавиатуры
        
        Args:
            human_like: Имитировать человеческое поведение (случайные задержки)
        """
        self.logger = Logger("Keyboard")
        self.user32 = ctypes.windll.user32
        
        # Состояние клавиш
        self.pressed_keys = set()
        self.human_like = human_like
        
        # Статистика
        self.total_presses = 0
        self.total_releases = 0
        
        self.logger.info("Контроллер клавиатуры инициализирован")
    
    def key_down(self, key: str) -> bool:
        """
        Нажимает и удерживает клавишу
        
        Args:
            key: Клавиша (например 'w', 'space', 'ctrl')
            
        Returns:
            bool: True если успешно
        """
        try:
            key_lower = key.lower()
            
            if key_lower not in VK_CODES:
                self.logger.warning(f"Неизвестная клавиша: {key}")
                return False
            
            vk = VK_CODES[key_lower]
            
            # Не нажимаем повторно уже зажатую клавишу
            if key_lower in self.pressed_keys:
                return True
            
            # Имитация человеческой задержки
            if self.human_like:
                time.sleep(random.uniform(0.01, 0.03))
            
            # Отправляем событие нажатия
            self.user32.keybd_event(vk, 0, KEYEVENTF_KEYDOWN, 0)
            
            self.pressed_keys.add(key_lower)
            self.total_presses += 1
            
            self.logger.debug(f"Нажата клавиша: {key}")
            return True
            
        except Exception as e:
            self.logger.error(f"Ошибка нажатия {key}: {e}")
            return False
    
    def key_up(self, key: str) -> bool:
        """
        Отпускает клавишу
        
        Args:
            key: Клавиша
            
        Returns:
            bool: True если успешно
        """
        try:
            key_lower = key.lower()
            
            if key_lower not in VK_CODES:
                return False
            
            vk = VK_CODES[key_lower]
            
            # Отпускаем только если клавиша была нажата
            if key_lower not in self.pressed_keys:
                return True
            
            # Имитация человеческой задержки
            if self.human_like:
                time.sleep(random.uniform(0.01, 0.03))
            
            # Отправляем событие отпускания
            self.user32.keybd_event(vk, 0, KEYEVENTF_KEYUP, 0)
            
            self.pressed_keys.discard(key_lower)
            self.total_releases += 1
            
            self.logger.debug(f"Отжата клавиша: {key}")
            return True
            
        except Exception as e:
            self.logger.error(f"Ошибка отжатия {key}: {e}")
            return False
    
    def tap(self, key: str, duration: Optional[float] = None) -> bool:
        """
        Нажимает и отпускает клавишу (один клик)
        
        Args:
            key: Клавиша
            duration: Длительность нажатия (если None - случайная)
            
        Returns:
            bool: True если успешно
        """
        if duration is None:
            if self.human_like:
                duration = random.uniform(0.05, 0.15)
            else:
                duration = 0.05
        
        if self.key_down(key):
            time.sleep(duration)
            self.key_up(key)
            
            self.logger.debug(f"Тап клавиши: {key} ({duration:.3f}с)")
            return True
        
        return False
    
    def press(self, key: str, duration: float = 0.1) -> bool:
        """
        Алиас для tap()
        """
        return self.tap(key, duration)
    
    def combo(self, keys: List[str], duration: float = 0.05) -> bool:
        """
        Нажимает комбинацию клавиш (например Ctrl+C)
        
        Args:
            keys: Список клавиш
            duration: Задержка между нажатиями
            
        Returns:
            bool: True если успешно
        """
        try:
            # Нажимаем все клавиши по порядку
            for key in keys:
                self.key_down(key)
                time.sleep(duration)
            
            # Отпускаем в обратном порядке
            for key in reversed(keys):
                self.key_up(key)
                time.sleep(duration)
            
            self.logger.debug(f"Комбинация: {'+'.join(keys)}")
            return True
            
        except Exception as e:
            self.logger.error(f"Ошибка комбинации {keys}: {e}")
            return False
    
    def type_string(self, text: str, delay: float = 0.1) -> bool:
        """
        Печатает строку текста
        
        Args:
            text: Текст для печати
            delay: Задержка между символами
            
        Returns:
            bool: True если успешно
        """
        try:
            for char in text:
                if char.isupper():
                    # Для заглавных букв используем Shift
                    self.key_down('shift')
                    self.tap(char.lower())
                    self.key_up('shift')
                else:
                    self.tap(char)
                
                if self.human_like:
                    time.sleep(delay + random.uniform(-0.02, 0.02))
                else:
                    time.sleep(delay)
            
            self.logger.debug(f"Напечатано: {text}")
            return True
            
        except Exception as e:
            self.logger.error(f"Ошибка печати текста: {e}")
            return False
    
    def release_all(self):
        """Отпускает все зажатые клавиши"""
        for key in list(self.pressed_keys):
            self.key_up(key)
        self.logger.debug("Все клавиши отпущены")
    
    def is_pressed(self, key: str) -> bool:
        """
        Проверяет, зажата ли клавиша
        
        Args:
            key: Клавиша
            
        Returns:
            bool: True если клавиша зажата
        """
        return key.lower() in self.pressed_keys
    
    def get_pressed_keys(self) -> List[str]:
        """
        Возвращает список зажатых клавиш
        
        Returns:
            List[str]: Список зажатых клавиш
        """
        return list(self.pressed_keys)
    
    def get_stats(self) -> Dict:
        """
        Возвращает статистику
        
        Returns:
            Dict: Статистика
        """
        return {
            'total_presses': self.total_presses,
            'total_releases': self.total_releases,
            'current_pressed': len(self.pressed_keys),
            'human_like': self.human_like
        }
    
    def set_human_like(self, enabled: bool):
        """
        Включает/выключает имитацию человеческого поведения
        
        Args:
            enabled: True для включения
        """
        self.human_like = enabled
        self.logger.info(f"Человеческое поведение: {'включено' if enabled else 'выключено'}")
    
    def wait_for_key(self, key: str, timeout: Optional[float] = None) -> bool:
        """
        Ожидает нажатия клавиши
        
        Args:
            key: Клавиша
            timeout: Таймаут в секундах
            
        Returns:
            bool: True если клавиша нажата
        """
        import keyboard
        
        self.logger.info(f"Ожидание нажатия клавиши {key}...")
        
        try:
            if timeout:
                event = keyboard.read_event(timeout=timeout)
                return event is not None and event.name == key.lower()
            else:
                keyboard.wait(key)
                return True
        except:
            return False


# Класс для горячих клавиш
class HotkeyManager:
    """
    Менеджер горячих клавиш
    Позволяет регистрировать и обрабатывать комбинации клавиш
    """
    
    def __init__(self):
        self.logger = Logger("HotkeyManager")
        self.hotkeys = {}
        self.running = False
    
    def register(self, hotkey: str, callback, description: str = ""):
        """
        Регистрирует горячую клавишу
        
        Args:
            hotkey: Комбинация клавиш (например 'ctrl+shift+s')
            callback: Функция для вызова
            description: Описание
        """
        try:
            import keyboard
            
            keyboard.add_hotkey(hotkey, callback)
            self.hotkeys[hotkey] = {
                'callback': callback,
                'description': description
            }
            
            self.logger.info(f"Зарегистрирована горячая клавиша: {hotkey} - {description}")
            
        except ImportError:
            self.logger.warning("Модуль keyboard не установлен, горячие клавиши недоступны")
        except Exception as e:
            self.logger.error(f"Ошибка регистрации горячей клавиши {hotkey}: {e}")
    
    def unregister(self, hotkey: str):
        """
        Удаляет горячую клавишу
        
        Args:
            hotkey: Комбинация клавиш
        """
        try:
            import keyboard
            
            keyboard.remove_hotkey(hotkey)
            if hotkey in self.hotkeys:
                del self.hotkeys[hotkey]
                
            self.logger.info(f"Удалена горячая клавиша: {hotkey}")
            
        except Exception as e:
            self.logger.error(f"Ошибка удаления горячей клавиши: {e}")
    
    def list_hotkeys(self) -> Dict:
        """
        Возвращает список зарегистрированных горячих клавиш
        
        Returns:
            Dict: Словарь горячих клавиш
        """
        return self.hotkeys.copy()
    
    def clear(self):
        """Удаляет все горячие клавиши"""
        for hotkey in list(self.hotkeys.keys()):
            self.unregister(hotkey)


# Функция для тестирования
def test_keyboard():
    """Тестирует работу клавиатуры"""
    logger = Logger("Test")
    kb = KeyboardController()
    
    logger.info("Тестирование клавиатуры...")
    
    # Тест отдельных клавиш
    kb.tap('a')
    time.sleep(0.5)
    
    kb.tap('space')
    time.sleep(0.5)
    
    # Тест зажатия
    kb.key_down('w')
    time.sleep(1)
    kb.key_up('w')
    
    # Тест комбинации
    kb.combo(['ctrl', 'c'])
    
    # Тест печати
    kb.type_string("Hello, R2 Online!")
    
    logger.success("Тест завершен")


if __name__ == "__main__":
    test_keyboard()
