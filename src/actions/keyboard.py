import time
import ctypes
from ctypes import wintypes
from src.utils.logger import Logger

# Константы виртуальных клавиш Windows
VK_CODES = {
    'a': 0x41, 'b': 0x42, 'c': 0x43, 'd': 0x44, 'e': 0x45,
    'f': 0x46, 'g': 0x47, 'h': 0x48, 'i': 0x49, 'j': 0x4A,
    'k': 0x4B, 'l': 0x4C, 'm': 0x4D, 'n': 0x4E, 'o': 0x4F,
    'p': 0x50, 'q': 0x51, 'r': 0x52, 's': 0x53, 't': 0x54,
    'u': 0x55, 'v': 0x56, 'w': 0x57, 'x': 0x58, 'y': 0x59,
    'z': 0x5A,
    '0': 0x30, '1': 0x31, '2': 0x32, '3': 0x33, '4': 0x34,
    '5': 0x35, '6': 0x36, '7': 0x37, '8': 0x38, '9': 0x39,
    'space': 0x20, 'enter': 0x0D, 'esc': 0x1B, 'tab': 0x09,
    'shift': 0x10, 'ctrl': 0x11, 'alt': 0x12,
    'f1': 0x70, 'f2': 0x71, 'f3': 0x72, 'f4': 0x73, 'f5': 0x74,
    'f6': 0x75, 'f7': 0x76, 'f8': 0x77, 'f9': 0x78, 'f10': 0x79,
    'up': 0x26, 'down': 0x28, 'left': 0x25, 'right': 0x27,
}

# Константы для keybd_event
KEYEVENTF_KEYDOWN = 0x0000
KEYEVENTF_KEYUP = 0x0002

class KeyboardController:
    """
    Класс для эмуляции нажатий клавиатуры
    """
    
    def __init__(self):
        self.logger = Logger("Keyboard")
        self.user32 = ctypes.windll.user32
        self.pressed_keys = set()
        self.logger.info("Контроллер клавиатуры инициализирован")
    
    def press_key(self, key):
        """
        Нажимает и удерживает клавишу
        
        Args:
            key: Клавиша для нажатия
        """
        try:
            key_lower = key.lower()
            if key_lower not in VK_CODES:
                self.logger.warning(f"Неизвестная клавиша: {key}")
                return
            
            vk = VK_CODES[key_lower]
            
            if key_lower in self.pressed_keys:
                return
            
            self.user32.keybd_event(vk, 0, KEYEVENTF_KEYDOWN, 0)
            self.pressed_keys.add(key_lower)
            self.logger.debug(f"Нажата клавиша: {key}")
            
        except Exception as e:
            self.logger.error(f"Ошибка нажатия {key}: {e}")
    
    def release_key(self, key):
        """
        Отпускает клавишу
        
        Args:
            key: Клавиша для отпускания
        """
        try:
            key_lower = key.lower()
            if key_lower not in VK_CODES:
                return
            
            vk = VK_CODES[key_lower]
            
            if key_lower not in self.pressed_keys:
                return
            
            self.user32.keybd_event(vk, 0, KEYEVENTF_KEYUP, 0)
            self.pressed_keys.discard(key_lower)
            self.logger.debug(f"Отжата клавиша: {key}")
            
        except Exception as e:
            self.logger.error(f"Ошибка отжатия {key}: {e}")
    
    def tap_key(self, key, duration=0.1):
        """
        Нажимает и сразу отпускает клавишу
        
        Args:
            key: Клавиша для нажатия
            duration: Длительность нажатия в секундах
        """
        self.press_key(key)
        time.sleep(duration)
        self.release_key(key)
        self.logger.debug(f"Тап клавиши: {key}")
    
    def release_all(self):
        """Отпускает все зажатые клавиши"""
        for key in list(self.pressed_keys):
            self.release_key(key)
        self.logger.debug("Все клавиши отпущены")
    
    def move_mouse(self, x, y):
        """
        Перемещает курсор мыши в указанные координаты
        
        Args:
            x: Координата X
            y: Координата Y
        """
        try:
            self.user32.SetCursorPos(x, y)
            self.logger.debug(f"Мышь перемещена: ({x}, {y})")
        except Exception as e:
            self.logger.error(f"Ошибка перемещения мыши: {e}")