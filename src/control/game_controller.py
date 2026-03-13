#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Главный контроллер игры
Объединяет управление клавиатурой и мышью, предоставляет высокоуровневые команды
"""

import time
import random
from typing import Dict, List, Optional, Tuple, Any
from ..utils.logger import Logger
from ..utils.helpers import random_delay, clamp
from .keyboard import KeyboardController
from .mouse import MouseController


class GameController:
    """
    Главный контроллер для управления персонажем в игре
    Объединяет клавиатуру и мышь, предоставляет удобные методы для игровых действий
    """
    
    def __init__(self, 
                 key_bindings: Optional[Dict[str, str]] = None,
                 mouse_speed: float = 0.5,
                 human_like: bool = True,
                 skill_keys: Optional[List[str]] = None,
                 skill_row_modifiers: Optional[List[str]] = None):
        """
        Инициализация контроллера игры
        
        Args:
            key_bindings: Словарь с привязкой клавиш
            mouse_speed: Скорость мыши
            human_like: Имитировать человеческое поведение
        """
        self.logger = Logger("GameController")
        
        # Инициализируем контроллеры
        self.keyboard = KeyboardController(human_like=human_like)
        self.mouse = MouseController(speed=mouse_speed, human_like=human_like)
        
        # Привязка клавиш по умолчанию
        self.default_bindings = {
            # Движение
            'move_forward': 'w',
            'move_back': 's',
            'move_left': 'a',
            'move_right': 'd',
            'jump': 'space',
            'auto_run': '=',
            
            # Действия
            'interact': 'e',
            'loot': 'e',
            'teleport': 't',
            'sit': 'x',
            
            # Навыки
            'skill_1': '1',
            'skill_2': '2',
            'skill_3': '3',
            'skill_4': '4',
            'skill_5': '5',
            'skill_6': '6',
            'skill_7': '7',
            'skill_8': '8',
            'skill_9': '9',
            'skill_0': '0',
            
            # Интерфейс
            'inventory': 'i',
            'character': 'c',
            'quest': 'q',
            'map': 'm',
            'friends': 'f',
            'guild': 'g',
            'party': 'p',
            
            # Цели
            'target_nearest': 'tab',
            'target_self': 'f1',
            'target_party1': 'f2',
            'target_party2': 'f3',
            'target_party3': 'f4',
        }
        
        # Объединяем с пользовательскими настройками
        self.keys = self.default_bindings.copy()
        if key_bindings:
            self.keys.update(key_bindings)

        # Раскладка скиллов (4x8)
        self.skill_keys = skill_keys or ['1', '2', '3', '4', '5', '6', '7', '8']
        self.skill_row_modifiers = skill_row_modifiers or ['', 'alt', 'ctrl', 'shift']
        
        # Состояние движения
        self.moving_directions = set()
        self.is_auto_running = False
        
        # Статистика
        self.actions_count = {}
        
        self.logger.info("GameController инициализирован")
        self.logger.debug(f"Загружено привязок клавиш: {len(self.keys)}")
    
    # ============================================================================
    # ДВИЖЕНИЕ
    # ============================================================================
    
    def move_forward(self, duration: Optional[float] = None):
        """
        Движение вперед
        
        Args:
            duration: Длительность (если None - постоянно)
        """
        key = self.keys.get('move_forward', 'w')
        
        if duration:
            self.keyboard.tap(key, duration)
            self.logger.debug(f"Движение вперед {duration}с")
        else:
            self.keyboard.key_down(key)
            self.moving_directions.add('forward')
            self.logger.debug("Начало движения вперед")
        
        self._increment_action('move_forward')
    
    def move_back(self, duration: Optional[float] = None):
        """
        Движение назад
        
        Args:
            duration: Длительность
        """
        key = self.keys.get('move_back', 's')
        
        if duration:
            self.keyboard.tap(key, duration)
            self.logger.debug(f"Движение назад {duration}с")
        else:
            self.keyboard.key_down(key)
            self.moving_directions.add('back')
            self.logger.debug("Начало движения назад")
        
        self._increment_action('move_back')
    
    def move_left(self, duration: Optional[float] = None):
        """
        Движение влево
        
        Args:
            duration: Длительность
        """
        key = self.keys.get('move_left', 'a')
        
        if duration:
            self.keyboard.tap(key, duration)
            self.logger.debug(f"Движение влево {duration}с")
        else:
            self.keyboard.key_down(key)
            self.moving_directions.add('left')
            self.logger.debug("Начало движения влево")
        
        self._increment_action('move_left')
    
    def move_right(self, duration: Optional[float] = None):
        """
        Движение вправо
        
        Args:
            duration: Длительность
        """
        key = self.keys.get('move_right', 'd')
        
        if duration:
            self.keyboard.tap(key, duration)
            self.logger.debug(f"Движение вправо {duration}с")
        else:
            self.keyboard.key_down(key)
            self.moving_directions.add('right')
            self.logger.debug("Начало движения вправо")
        
        self._increment_action('move_right')
    
    def move_direction(self, direction: str, duration: Optional[float] = None):
        """
        Движение в указанном направлении
        
        Args:
            direction: Направление ('forward', 'back', 'left', 'right')
            duration: Длительность
        """
        method = {
            'forward': self.move_forward,
            'back': self.move_back,
            'left': self.move_left,
            'right': self.move_right
        }.get(direction)
        
        if method:
            method(duration)
    
    def stop_moving(self):
        """Останавливает движение во всех направлениях"""
        for direction in list(self.moving_directions):
            key = self.keys.get(f'move_{direction}')
            if key:
                self.keyboard.key_up(key)
        
        self.moving_directions.clear()
        self.is_auto_running = False
        self.logger.debug("Движение остановлено")
    
    def jump(self):
        """Прыжок"""
        key = self.keys.get('jump', 'space')
        self.keyboard.tap(key)
        self.logger.debug("Прыжок")
        self._increment_action('jump')
    
    def auto_run(self, toggle: bool = True):
        """
        Автобег
        
        Args:
            toggle: Включить/выключить
        """
        key = self.keys.get('auto_run', '=')
        
        if toggle and not self.is_auto_running:
            self.keyboard.tap(key)
            self.is_auto_running = True
            self.logger.info("Автобег включен")
        elif not toggle and self.is_auto_running:
            self.keyboard.tap(key)
            self.is_auto_running = False
            self.logger.info("Автобег выключен")
    
    # ============================================================================
    # БОЕВЫЕ ДЕЙСТВИЯ
    # ============================================================================
    
    def use_skill(self, slot: int) -> bool:
        """
        Использует навык из указанного слота
        
        Args:
            slot: Номер слота (1-10)
            
        Returns:
            bool: True если успешно
        """
        if slot < 1:
            self.logger.warning(f"Неверный номер слота: {slot}")
            return False
        
        key = self.keys.get(f'skill_{slot}')
        if key:
            self.keyboard.tap(key)
            self.logger.info(f"Использован навык {slot}")
            self._increment_action(f'skill_{slot}')
            return True

        # Маппинг 4x8: 1-8, Alt+1-8, Ctrl+1-8, Shift+1-8
        max_slots = len(self.skill_keys) * len(self.skill_row_modifiers)
        if slot > max_slots:
            self.logger.warning(f"Клавиша для слота {slot} не назначена")
            return False

        row = (slot - 1) // len(self.skill_keys)
        col = (slot - 1) % len(self.skill_keys)
        base_key = self.skill_keys[col]
        modifier = self.skill_row_modifiers[row]

        if modifier:
            self.keyboard.key_down(modifier)
            self.keyboard.tap(base_key)
            self.keyboard.key_up(modifier)
        else:
            self.keyboard.tap(base_key)

        self.logger.info(f"Использован навык {slot}")
        self._increment_action(f'skill_{slot}')
        return True
    
    def use_skill_rotation(self, slots: List[int], count: int = 1):
        """
        Использует ротацию навыков
        
        Args:
            slots: Список слотов
            count: Количество повторений
        """
        for i in range(count):
            for slot in slots:
                self.use_skill(slot)
                random_delay(0.2, 0.5)
    
    def auto_attack(self, enable: bool = True):
        """
        Включает/выключает автоатаку
        
        Args:
            enable: Включить
        """
        # В R2 Online обычно автоатака включается навыком или кликом
        if enable:
            self.use_skill(1)  # Обычно первый скил - автоатака
            self.logger.info("Автоатака включена")
        else:
            self.keyboard.tap('esc')  # Отмена цели
            self.logger.info("Автоатака выключена")
    
    # ============================================================================
    # ВЗАИМОДЕЙСТВИЕ
    # ============================================================================
    
    def interact(self):
        """Взаимодействие с объектом (E)"""
        key = self.keys.get('interact', 'e')
        self.keyboard.tap(key)
        self.logger.debug("Взаимодействие")
        self._increment_action('interact')
    
    def loot(self):
        """Сбор лута"""
        key = self.keys.get('loot', 'e')
        self.keyboard.tap(key)
        self.logger.debug("Сбор лута")
        self._increment_action('loot')
    
    def teleport(self):
        """Телепортация"""
        key = self.keys.get('teleport', 't')
        self.keyboard.tap(key)
        self.logger.info("Телепортация")
        self._increment_action('teleport')
    
    def sit(self):
        """Сесть/встать"""
        key = self.keys.get('sit', 'x')
        self.keyboard.tap(key)
        self.logger.debug("Сел/встал")
        self._increment_action('sit')
    
    # ============================================================================
    # ЦЕЛИ
    # ============================================================================
    
    def target_nearest(self):
        """Выбор ближайшей цели"""
        key = self.keys.get('target_nearest', 'tab')
        self.keyboard.tap(key)
        self.logger.debug("Выбор ближайшей цели")
        self._increment_action('target_nearest')
    
    def target_self(self):
        """Выбор себя"""
        key = self.keys.get('target_self', 'f1')
        self.keyboard.tap(key)
        self.logger.debug("Выбор себя")
        self._increment_action('target_self')
    
    def target_party_member(self, index: int):
        """
        Выбор члена группы
        
        Args:
            index: Номер в группе (1-4)
        """
        if index < 1 or index > 4:
            return
        
        key = self.keys.get(f'target_party{index}')
        if key:
            self.keyboard.tap(key)
            self.logger.debug(f"Выбор члена группы {index}")
            self._increment_action(f'target_party{index}')
    
    # ============================================================================
    # ИНТЕРФЕЙС
    # ============================================================================
    
    def open_inventory(self):
        """Открыть инвентарь"""
        key = self.keys.get('inventory', 'i')
        self.keyboard.tap(key)
        self.logger.debug("Открыт инвентарь")
        self._increment_action('inventory')
    
    def open_character(self):
        """Открыть окно персонажа"""
        key = self.keys.get('character', 'c')
        self.keyboard.tap(key)
        self.logger.debug("Открыт персонаж")
        self._increment_action('character')
    
    def open_quest(self):
        """Открыть окно квестов"""
        key = self.keys.get('quest', 'q')
        self.keyboard.tap(key)
        self.logger.debug("Открыты квесты")
        self._increment_action('quest')
    
    def open_map(self):
        """Открыть карту"""
        key = self.keys.get('map', 'm')
        self.keyboard.tap(key)
        self.logger.debug("Открыта карта")
        self._increment_action('map')
    
    # ============================================================================
    # МЫШЬ
    # ============================================================================
    
    def look_at(self, x: int, y: int, duration: Optional[float] = None):
        """
        Поворачивает камеру в указанную точку (перемещает мышь)
        
        Args:
            x: Координата X
            y: Координата Y
            duration: Длительность движения
        """
        self.mouse.move_to(x, y, duration=duration)
        self.logger.debug(f"Взгляд в ({x}, {y})")
    
    def click_on(self, x: int, y: int, button: str = 'left', move: bool = True):
        """
        Кликает в указанную точку
        
        Args:
            x: Координата X
            y: Координата Y
            button: Кнопка
            move: Перемещать мышь
        """
        if move:
            self.mouse.move_to(x, y)
            random_delay(0.1, 0.2)
        
        self.mouse.click(button)
        self.logger.debug(f"Клик {button} в ({x}, {y})")
    
    # ============================================================================
    # КОМБО-ДЕЙСТВИЯ
    # ============================================================================
    
    def attack_move(self, x: int, y: int):
        """
        Attack-move: движение с атакой всех встречных целей
        
        Args:
            x: Координата X
            y: Координата Y
        """
        # В R2 Online обычно Shift+ПКМ
        self.keyboard.key_down('shift')
        self.click_on(x, y, 'right', move=True)
        self.keyboard.key_up('shift')
        self.logger.info("Attack-move")
    
    def cast_on_self(self, skill_slot: int):
        """
        Применяет навык на себя
        
        Args:
            skill_slot: Номер навыка
        """
        # Обычно Alt+скил
        self.keyboard.key_down('alt')
        self.use_skill(skill_slot)
        self.keyboard.key_up('alt')
        self.logger.info(f"Навык {skill_slot} на себя")
    
    def follow_target(self):
        """Следовать за целью"""
        # Обычно Ctrl+F или специальная команда
        self.keyboard.combo(['ctrl', 'f'])
        self.logger.info("Следование за целью")
    
    # ============================================================================
    # ВСПОМОГАТЕЛЬНЫЕ МЕТОДЫ
    # ============================================================================
    
    def _increment_action(self, action: str):
        """Увеличивает счетчик действий"""
        self.actions_count[action] = self.actions_count.get(action, 0) + 1
    
    def release_all_keys(self):
        """Отпускает все зажатые клавиши"""
        self.keyboard.release_all()
        self.moving_directions.clear()
        self.logger.debug("Все клавиши отпущены")
    
    def reset(self):
        """Сброс состояния контроллера"""
        self.release_all_keys()
        self.is_auto_running = False
        self.actions_count.clear()
        self.logger.info("Контроллер сброшен")
    
    def get_stats(self) -> Dict:
        """
        Возвращает статистику
        
        Returns:
            Dict: Статистика действий
        """
        return {
            'actions': self.actions_count.copy(),
            'is_moving': bool(self.moving_directions),
            'is_auto_running': self.is_auto_running,
            'keyboard_stats': self.keyboard.get_stats(),
            'mouse_stats': self.mouse.get_stats()
        }
    
    def set_human_like(self, enabled: bool):
        """
        Включает/выключает имитацию человеческого поведения
        
        Args:
            enabled: True для включения
        """
        self.keyboard.set_human_like(enabled)
        self.mouse.set_human_like(enabled)
        self.logger.info(f"Человеческое поведение: {'включено' if enabled else 'выключено'}")
    
    def update_bindings(self, new_bindings: Dict[str, str]):
        """
        Обновляет привязку клавиш
        
        Args:
            new_bindings: Новые привязки
        """
        self.keys.update(new_bindings)
        self.logger.info(f"Привязка клавиш обновлена: {len(new_bindings)} изменений")


# Функция для тестирования
def test_game_controller():
    """Тестирует игровой контроллер"""
    logger = Logger("Test")
    controller = GameController()
    
    logger.info("Тестирование GameController...")
    
    # Тест движения
    logger.info("Тест движения...")
    controller.move_forward(1.0)
    time.sleep(0.5)
    controller.move_back(1.0)
    time.sleep(0.5)
    controller.move_left(1.0)
    time.sleep(0.5)
    controller.move_right(1.0)
    
    # Тест навыков
    logger.info("Тест навыков...")
    controller.use_skill(1)
    time.sleep(0.5)
    controller.use_skill_rotation([1, 2, 3, 4], 2)
    
    # Тест взаимодействия
    logger.info("Тест взаимодействия...")
    controller.interact()
    time.sleep(0.5)
    controller.loot()
    
    # Тест мыши
    logger.info("Тест мыши...")
    controller.look_at(500, 500)
    time.sleep(0.5)
    controller.click_on(600, 600)
    
    # Статистика
    stats = controller.get_stats()
    logger.info(f"Статистика: {stats['actions']}")
    
    controller.release_all_keys()
    logger.success("Тест завершен")


if __name__ == "__main__":
    test_game_controller()
