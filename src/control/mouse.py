#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Модуль для эмуляции движений мыши
Поддерживает человеческие траектории, случайные отклонения, клики и скролл
"""

import time
import ctypes
import math
import random
from ctypes import wintypes
from typing import Tuple, Optional, List, Dict
from ..utils.logger import Logger


class MouseController:
    """
    Класс для управления мышью с имитацией человеческого поведения
    Поддерживает плавные движения, случайные траектории и естественные задержки
    """
    
    # Константы для mouse_event
    MOUSEEVENTF_MOVE = 0x0001
    MOUSEEVENTF_LEFTDOWN = 0x0002
    MOUSEEVENTF_LEFTUP = 0x0004
    MOUSEEVENTF_RIGHTDOWN = 0x0008
    MOUSEEVENTF_RIGHTUP = 0x0010
    MOUSEEVENTF_MIDDLEDOWN = 0x0020
    MOUSEEVENTF_MIDDLEUP = 0x0040
    MOUSEEVENTF_WHEEL = 0x0800
    MOUSEEVENTF_ABSOLUTE = 0x8000
    
    def __init__(self, 
                 speed: float = 0.5,
                 human_like: bool = True,
                 screen_width: int = 1920,
                 screen_height: int = 1080):
        """
        Инициализация контроллера мыши
        
        Args:
            speed: Скорость движения мыши (0.1 - медленно, 2.0 - быстро)
            human_like: Имитировать человеческое поведение
            screen_width: Ширина экрана
            screen_height: Высота экрана
        """
        self.logger = Logger("Mouse")
        self.user32 = ctypes.windll.user32
        
        # Параметры
        self.speed = speed
        self.human_like = human_like
        self.screen_width = screen_width
        self.screen_height = screen_height
        
        # Состояние
        self.is_moving = False
        self.last_position = self.get_position()
        
        # Статистика
        self.total_moves = 0
        self.total_clicks = 0
        
        self.logger.info(f"Контроллер мыши инициализирован. Скорость: {speed}")
    
    def get_position(self) -> Tuple[int, int]:
        """
        Возвращает текущую позицию курсора
        
        Returns:
            Tuple[int, int]: (x, y)
        """
        point = wintypes.POINT()
        self.user32.GetCursorPos(ctypes.byref(point))
        return (point.x, point.y)
    
    def move_to(self, 
                x: int, 
                y: int, 
                duration: Optional[float] = None,
                smooth: bool = True) -> bool:
        """
        Перемещает курсор в указанные координаты
        
        Args:
            x: Координата X
            y: Координата Y
            duration: Длительность движения (если None - автоматически)
            smooth: Плавное движение
            
        Returns:
            bool: True если успешно
        """
        try:
            current_x, current_y = self.get_position()
            
            # Если уже на месте
            if current_x == x and current_y == y:
                return True
            
            self.is_moving = True
            
            if smooth and self.human_like:
                # Человеческое движение
                self._human_move(x, y, duration)
            else:
                # Мгновенное перемещение
                self.user32.SetCursorPos(x, y)
            
            self.last_position = (x, y)
            self.total_moves += 1
            
            self.logger.debug(f"Мышь перемещена: ({x}, {y})")
            return True
            
        except Exception as e:
            self.logger.error(f"Ошибка перемещения мыши: {e}")
            return False
        finally:
            self.is_moving = False
    
    def _human_move(self, target_x: int, target_y: int, duration: Optional[float] = None):
        """
        Имитирует человеческое движение мыши с плавной траекторией
        
        Args:
            target_x: Целевая координата X
            target_y: Целевая координата Y
            duration: Длительность движения
        """
        start_x, start_y = self.get_position()
        
        # Вычисляем расстояние
        distance = math.sqrt((target_x - start_x) ** 2 + (target_y - start_y) ** 2)
        
        # Определяем количество шагов
        if duration:
            steps = int(duration * 60)  # 60 FPS
        else:
            # Автоматическое количество шагов в зависимости от расстояния
            steps = max(10, min(50, int(distance / 10)))
        
        # Генерируем контрольные точки для кривой Безье
        points = self._generate_bezier_points(
            start_x, start_y,
            target_x, target_y,
            steps
        )
        
        # Двигаемся по точкам
        for i, (px, py) in enumerate(points):
            # Вычисляем прогресс
            t = (i + 1) / steps
            
            # Добавляем случайное дрожание (меньше к концу)
            if t < 0.8:
                jitter_x = random.randint(-2, 2)
                jitter_y = random.randint(-2, 2)
            else:
                jitter_x = random.randint(-1, 1)
                jitter_y = random.randint(-1, 1)
            
            final_x = int(px + jitter_x)
            final_y = int(py + jitter_y)
            
            self.user32.SetCursorPos(final_x, final_y)
            
            # Динамическая задержка - быстрее в середине, медленнее в начале и конце
            if t < 0.2 or t > 0.8:
                delay = 0.01 / self.speed
            else:
                delay = 0.005 / self.speed
            
            time.sleep(delay)
    
    def _generate_bezier_points(self, 
                                start_x: int, 
                                start_y: int,
                                end_x: int, 
                                end_y: int,
                                steps: int) -> List[Tuple[float, float]]:
        """
        Генерирует точки для кривой Безье с случайными контрольными точками
        
        Args:
            start_x: Начальная X
            start_y: Начальная Y
            end_x: Конечная X
            end_y: Конечная Y
            steps: Количество шагов
            
        Returns:
            List[Tuple[float, float]]: Список точек
        """
        points = []
        
        # Генерируем случайные контрольные точки для кривой
        dx = end_x - start_x
        dy = end_y - start_y
        distance = math.sqrt(dx ** 2 + dy ** 2)
        
        # Контрольные точки с отклонением
        ctrl1_x = start_x + dx * 0.25 + random.randint(-int(distance * 0.1), int(distance * 0.1))
        ctrl1_y = start_y + dy * 0.25 + random.randint(-int(distance * 0.1), int(distance * 0.1))
        
        ctrl2_x = start_x + dx * 0.75 + random.randint(-int(distance * 0.1), int(distance * 0.1))
        ctrl2_y = start_y + dy * 0.75 + random.randint(-int(distance * 0.1), int(distance * 0.1))
        
        # Вычисляем точки кривой Безье 3-го порядка
        for i in range(steps):
            t = (i + 1) / steps
            
            # Формула кубической кривой Безье
            x = (1 - t) ** 3 * start_x + \
                3 * (1 - t) ** 2 * t * ctrl1_x + \
                3 * (1 - t) * t ** 2 * ctrl2_x + \
                t ** 3 * end_x
            
            y = (1 - t) ** 3 * start_y + \
                3 * (1 - t) ** 2 * t * ctrl1_y + \
                3 * (1 - t) * t ** 2 * ctrl2_y + \
                t ** 3 * end_y
            
            points.append((x, y))
        
        return points
    
    def move_relative(self, dx: int, dy: int, smooth: bool = True) -> bool:
        """
        Перемещает мышь относительно текущей позиции
        
        Args:
            dx: Смещение по X
            dy: Смещение по Y
            smooth: Плавное движение
            
        Returns:
            bool: True если успешно
        """
        x, y = self.get_position()
        return self.move_to(x + dx, y + dy, smooth=smooth)
    
    def click(self, button: str = 'left', clicks: int = 1, delay: float = 0.1) -> bool:
        """
        Выполняет клик мышью
        
        Args:
            button: Кнопка ('left', 'right', 'middle')
            clicks: Количество кликов
            delay: Задержка между кликами
            
        Returns:
            bool: True если успешно
        """
        try:
            for i in range(clicks):
                if button == 'left':
                    self.user32.mouse_event(self.MOUSEEVENTF_LEFTDOWN, 0, 0, 0, 0)
                    time.sleep(self._get_click_delay())
                    self.user32.mouse_event(self.MOUSEEVENTF_LEFTUP, 0, 0, 0, 0)
                elif button == 'right':
                    self.user32.mouse_event(self.MOUSEEVENTF_RIGHTDOWN, 0, 0, 0, 0)
                    time.sleep(self._get_click_delay())
                    self.user32.mouse_event(self.MOUSEEVENTF_RIGHTUP, 0, 0, 0, 0)
                elif button == 'middle':
                    self.user32.mouse_event(self.MOUSEEVENTF_MIDDLEDOWN, 0, 0, 0, 0)
                    time.sleep(self._get_click_delay())
                    self.user32.mouse_event(self.MOUSEEVENTF_MIDDLEUP, 0, 0, 0, 0)
                
                if i < clicks - 1:
                    time.sleep(delay)
            
            self.total_clicks += clicks
            self.logger.debug(f"Клик: {button} x{clicks}")
            return True
            
        except Exception as e:
            self.logger.error(f"Ошибка клика: {e}")
            return False
    
    def _get_click_delay(self) -> float:
        """Возвращает задержку для клика"""
        if self.human_like:
            return random.uniform(0.03, 0.08)
        return 0.02
    
    def double_click(self, button: str = 'left') -> bool:
        """
        Двойной клик
        
        Args:
            button: Кнопка
            
        Returns:
            bool: True если успешно
        """
        return self.click(button, clicks=2, delay=0.1)
    
    def scroll(self, amount: int, direction: str = 'vertical') -> bool:
        """
        Прокручивает колесико мыши
        
        Args:
            amount: Величина прокрутки (положительное - вверх/вправо)
            direction: Направление ('vertical', 'horizontal')
            
        Returns:
            bool: True если успешно
        """
        try:
            if direction == 'vertical':
                self.user32.mouse_event(self.MOUSEEVENTF_WHEEL, 0, 0, amount, 0)
            else:
                # Горизонтальный скролл (требуется Windows Vista+)
                self.user32.mouse_event(self.MOUSEEVENTF_WHEEL, 0, 0, amount << 16, 0)
            
            self.logger.debug(f"Скролл: {amount} ({direction})")
            return True
            
        except Exception as e:
            self.logger.error(f"Ошибка скролла: {e}")
            return False
    
    def drag_to(self, 
                x: int, 
                y: int, 
                button: str = 'left',
                smooth: bool = True) -> bool:
        """
        Перетаскивает объект (нажимает кнопку, двигает, отпускает)
        
        Args:
            x: Целевая координата X
            y: Целевая координата Y
            button: Кнопка для перетаскивания
            smooth: Плавное движение
            
        Returns:
            bool: True если успешно
        """
        try:
            # Нажимаем кнопку
            if button == 'left':
                self.user32.mouse_event(self.MOUSEEVENTF_LEFTDOWN, 0, 0, 0, 0)
            elif button == 'right':
                self.user32.mouse_event(self.MOUSEEVENTF_RIGHTDOWN, 0, 0, 0, 0)
            
            time.sleep(0.1)
            
            # Перемещаем
            self.move_to(x, y, smooth=smooth)
            
            time.sleep(0.1)
            
            # Отпускаем
            if button == 'left':
                self.user32.mouse_event(self.MOUSEEVENTF_LEFTUP, 0, 0, 0, 0)
            elif button == 'right':
                self.user32.mouse_event(self.MOUSEEVENTF_RIGHTUP, 0, 0, 0, 0)
            
            self.logger.debug(f"Перетаскивание в ({x}, {y})")
            return True
            
        except Exception as e:
            self.logger.error(f"Ошибка перетаскивания: {e}")
            return False
    
    def click_at(self, x: int, y: int, button: str = 'left') -> bool:
        """
        Перемещает мышь в точку и кликает
        
        Args:
            x: Координата X
            y: Координата Y
            button: Кнопка
            
        Returns:
            bool: True если успешно
        """
        if self.move_to(x, y):
            time.sleep(self._get_click_delay())
            return self.click(button)
        return False
    
    def get_screen_size(self) -> Tuple[int, int]:
        """
        Возвращает размер экрана
        
        Returns:
            Tuple[int, int]: (ширина, высота)
        """
        return (self.screen_width, self.screen_height)
    
    def set_speed(self, speed: float):
        """
        Устанавливает скорость движения
        
        Args:
            speed: Скорость (0.1 - медленно, 2.0 - быстро)
        """
        self.speed = max(0.1, min(2.0, speed))
        self.logger.info(f"Скорость мыши установлена: {self.speed}")
    
    def set_human_like(self, enabled: bool):
        """
        Включает/выключает имитацию человеческого поведения
        
        Args:
            enabled: True для включения
        """
        self.human_like = enabled
        self.logger.info(f"Человеческое поведение: {'включено' if enabled else 'выключено'}")
    
    def get_stats(self) -> Dict:
        """
        Возвращает статистику
        
        Returns:
            Dict: Статистика
        """
        return {
            'total_moves': self.total_moves,
            'total_clicks': self.total_clicks,
            'current_position': self.get_position(),
            'speed': self.speed,
            'human_like': self.human_like
        }


# Функция для тестирования
def test_mouse():
    """Тестирует работу мыши"""
    logger = Logger("Test")
    mouse = MouseController()
    
    logger.info("Тестирование мыши...")
    
    # Получаем размер экрана
    width, height = mouse.get_screen_size()
    logger.info(f"Размер экрана: {width}x{height}")
    
    # Двигаем в разные углы
    logger.info("Движение в углы...")
    mouse.move_to(100, 100)
    time.sleep(1)
    mouse.move_to(width - 100, 100)
    time.sleep(1)
    mouse.move_to(width - 100, height - 100)
    time.sleep(1)
    mouse.move_to(100, height - 100)
    time.sleep(1)
    
    # Возвращаем в центр
    logger.info("Возврат в центр...")
    mouse.move_to(width // 2, height // 2)
    
    # Клики
    logger.info("Клики...")
    mouse.click('left')
    time.sleep(0.5)
    mouse.double_click('left')
    time.sleep(0.5)
    mouse.click('right')
    
    # Скролл
    logger.info("Скролл...")
    mouse.scroll(120)  # Вверх
    time.sleep(1)
    mouse.scroll(-120)  # Вниз
    
    logger.success("Тест завершен")


if __name__ == "__main__":
    test_mouse()