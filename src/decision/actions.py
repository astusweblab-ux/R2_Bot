#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Действия, которые может выполнять бот
Каждое действие соответствует определенному состоянию
"""

import time
import random
from typing import Dict, List, Optional, Any, Tuple
from abc import ABC, abstractmethod
from ..utils.logger import Logger
from ..utils.helpers import random_delay, clamp


class Action(ABC):
    """Базовый абстрактный класс для всех действий"""
    
    def __init__(self, name: str, controller=None):
        """
        Инициализация действия
        
        Args:
            name: Название действия
            controller: Контроллер игры
        """
        self.name = name
        self.controller = controller
        self.logger = Logger(name)
        self.start_time = None
        self.last_execution = 0
        self.execution_count = 0
        self.game_state = {}
    
    @abstractmethod
    def execute(self):
        """Выполняет действие (должен быть переопределен)"""
        pass
    
    def update(self, game_state: Dict):
        """
        Обновляет состояние игры для действия
        
        Args:
            game_state: Состояние игры
        """
        self.game_state = game_state
    
    def can_execute(self) -> bool:
        """
        Проверяет, можно ли выполнить действие
        
        Returns:
            bool: True если можно выполнять
        """
        return True
    
    def start(self):
        """Начинает выполнение действия"""
        self.start_time = time.time()
        self.logger.debug(f"▶ Начало действия: {self.name}")
    
    def finish(self):
        """Завершает выполнение действия"""
        if self.start_time:
            duration = time.time() - self.start_time
            self.logger.debug(f"✓ Завершено действие: {self.name} ({duration:.2f}с)")
        
        self.last_execution = time.time()
        self.execution_count += 1
    
    def __repr__(self) -> str:
        return f"Action(name='{self.name}')"

    def _move_towards(self, dx: float, dy: float, nav_cfg: Dict):
        """
        Простая навигация по осям (без учета поворота).
        """
        if not self.controller:
            return
        axis = nav_cfg.get('axis_mapping', {})
        step = nav_cfg.get('step_duration', 0.4)

        if abs(dx) >= abs(dy):
            if dx > 0:
                self.controller.move_direction(axis.get('x_positive', 'right'), step)
            elif dx < 0:
                self.controller.move_direction(axis.get('x_negative', 'left'), step)
        else:
            if dy > 0:
                self.controller.move_direction(axis.get('y_positive', 'forward'), step)
            elif dy < 0:
                self.controller.move_direction(axis.get('y_negative', 'back'), step)


class IdleAction(Action):
    """Действие бездействия - ничего не делаем, просто ждем"""
    
    def __init__(self, controller=None, error_mode: bool = False, paused: bool = False):
        """
        Инициализация действия бездействия
        
        Args:
            controller: Контроллер игры
            error_mode: Режим ошибки
            paused: Режим паузы
        """
        name = "Ожидание"
        if error_mode:
            name = "Ошибка"
        elif paused:
            name = "Пауза"
        
        super().__init__(name, controller)
        self.error_mode = error_mode
        self.paused = paused
    
    def execute(self):
        """Выполняет бездействие"""
        self.start()
        
        if self.error_mode:
            self.logger.warning("Режим ошибки, ожидание 5 секунд...")
            time.sleep(5)
        elif self.paused:
            self.logger.info("Пауза, ожидание...")
            time.sleep(1)
        else:
            # В режиме ожидания просто делаем небольшую паузу
            random_delay(0.5, 1.0)
        
        self.finish()


class MoveAction(Action):
    """Действие движения - перемещение по карте"""
    
    def __init__(self, controller=None):
        super().__init__("Движение", controller)
        self.target_x = None
        self.target_y = None
        self.waypoints = []
        self.current_waypoint = 0
    
    def set_target(self, x: int, y: int):
        """
        Устанавливает целевую точку
        
        Args:
            x: Координата X
            y: Координата Y
        """
        self.target_x = x
        self.target_y = y
        self.logger.info(f"Установлена цель движения: ({x}, {y})")
    
    def set_waypoints(self, waypoints: List[Tuple[int, int]]):
        """
        Устанавливает маршрут движения
        
        Args:
            waypoints: Список точек маршрута
        """
        self.waypoints = waypoints
        self.current_waypoint = 0
        self.logger.info(f"Установлен маршрут из {len(waypoints)} точек")
    
    def execute(self):
        """Выполняет движение"""
        self.start()
        
        if not self.controller:
            self.logger.warning("Контроллер не установлен")
            random_delay(0.5)
            self.finish()
            return
        
        x = self.game_state.get('x')
        y = self.game_state.get('y')
        nav_cfg = self.game_state.get('navigation', {})
        tol = nav_cfg.get('waypoint_tolerance', 30)

        if self.target_x is not None and self.target_y is not None and x is not None and y is not None:
            dx = self.target_x - x
            dy = self.target_y - y
            if abs(dx) <= tol and abs(dy) <= tol:
                self.logger.debug("Цель достигнута")
            else:
                self._move_towards(dx, dy, nav_cfg)
        else:
            # Фолбэк
            self.controller.move_forward()
            move_duration = random.uniform(1.0, 2.0)
            time.sleep(move_duration)
            self.controller.stop_moving()
        
        self.finish()


class CombatAction(Action):
    """Действие боя - атака монстров, использование навыков"""
    
    def __init__(self, controller=None, strategy_manager=None, combat_config=None):
        """
        Инициализация боевого действия
        
        Args:
            controller: Контроллер игры
            strategy_manager: Менеджер стратегий
        """
        super().__init__("Бой", controller)
        self.strategy_manager = strategy_manager
        self.combat_config = combat_config or {}
        self.current_target = None
        self.skill_index = 0
        self.last_skill_time = 0
        self.targets_history = []
        self.attack_range = self.combat_config.get('attack_range', 120)
        self.approach_target = self.combat_config.get('approach_target', True)
    
    def execute(self):
        """Выполняет боевые действия"""
        self.start()
        
        if not self.controller:
            self.logger.warning("Контроллер не установлен")
            random_delay(0.5)
            self.finish()
            return
        
        # Получаем детекции из состояния игры
        detections = self.game_state.get('detections', [])
        
        # Определяем приоритет целей
        priority = None
        if self.strategy_manager:
            priority = self.strategy_manager.get_target_priority()
        if not priority:
            priority = ['monster']

        # Выбираем цели по приоритету
        targets = [d for d in detections if d.get('class') in priority]
        if not targets:
            self.logger.debug("Нет целей для атаки")
            random_delay(0.5)
            self.finish()
            return
        
        # Выбираем цель (ближайшую)
        self.current_target = self._select_target(targets, priority)
        
        if self.current_target:
            # Наводимся на цель
            self._aim_at_target(self.current_target)

            # Приближаемся если нужно
            if self.approach_target:
                dist = self._distance(self.current_target.get('center', (0, 0)), (960, 540))
                if dist > self.attack_range:
                    self.controller.move_forward(0.4)
            
            # Используем навыки
            self._use_skills()
            
            # Обновляем историю целей
            self.targets_history.append({
                'target': self.current_target,
                'time': time.time()
            })
            if len(self.targets_history) > 10:
                self.targets_history = self.targets_history[-10:]
        
        self.finish()
    
    def _select_target(self, targets: List[Dict], priority: List[str]) -> Optional[Dict]:
        """
        Выбирает цель для атаки
        
        Args:
            monsters: Список монстров
            
        Returns:
            Optional[Dict]: Выбранная цель
        """
        if not targets:
            return None
        
        # Сортируем по расстоянию до центра экрана
        screen_center = (960, 540)  # Для Full HD
        priority_map = {name: i for i, name in enumerate(priority)}

        for target in targets:
            if 'center' not in target:
                bbox = target.get('bbox', (0, 0, 0, 0))
                target['center'] = ((bbox[0] + bbox[2]) // 2,
                                    (bbox[1] + bbox[3]) // 2)

        targets.sort(key=lambda t: (priority_map.get(t.get('class'), 999),
                                    self._distance(t['center'], screen_center)))
        
        return targets[0]
    
    def _aim_at_target(self, target: Dict):
        """
        Наводится на цель
        
        Args:
            target: Цель
        """
        center = target.get('center')
        if center and self.controller:
            x, y = center
            # Добавляем случайное смещение для естественности
            x += random.randint(-10, 10)
            y += random.randint(-10, 10)
            self.controller.look_at(x, y, duration=0.3)
    
    def _use_skills(self):
        """Использует навыки по ротации"""
        if not self.controller:
            return
        
        # Получаем ротацию навыков из стратегии
        if self.strategy_manager:
            rotation = self.strategy_manager.get_skill_rotation()
        else:
            rotation = [1, 2, 3, 4]  # Ротация по умолчанию
        
        # Используем текущий навык
        current_time = time.time()
        
        # Проверяем кулдаун
        if current_time - self.last_skill_time > 2.0:  # 2 сек кулдаун
            skill = rotation[self.skill_index % len(rotation)]
            self.controller.use_skill(skill)
            
            self.skill_index += 1
            self.last_skill_time = current_time
            random_delay(0.2, 0.4)
    
    def _distance(self, p1: Tuple[int, int], p2: Tuple[int, int]) -> float:
        """Вычисляет расстояние между точками"""
        return ((p1[0] - p2[0]) ** 2 + (p1[1] - p2[1]) ** 2) ** 0.5


class LootAction(Action):
    """Действие сбора лута - подбираем предметы"""
    
    def __init__(self, controller=None, resource_mode: bool = False):
        """
        Инициализация действия сбора
        
        Args:
            controller: Контроллер игры
            resource_mode: Режим сбора ресурсов
        """
        name = "Сбор ресурсов" if resource_mode else "Сбор лута"
        super().__init__(name, controller)
        self.resource_mode = resource_mode
        self.loot_key = 'e'
        self.collected_items = []
    
    def execute(self):
        """Выполняет сбор"""
        self.start()
        
        if not self.controller:
            self.logger.warning("Контроллер не установлен")
            random_delay(0.5)
            self.finish()
            return
        
        # Получаем детекции
        detections = self.game_state.get('detections', [])
        
        # Определяем тип предметов для сбора
        if self.resource_mode:
            items = [d for d in detections if d['class'] == 'resource']
        else:
            items = [d for d in detections if d['class'] in ['item', 'chest']]
        
        if not items:
            self.logger.debug("Нет предметов для сбора")
            random_delay(0.5)
            self.finish()
            return
        
        # Сортируем по расстоянию
        for item in items:
            if 'center' not in item:
                bbox = item.get('bbox', (0, 0, 0, 0))
                item['center'] = ((bbox[0] + bbox[2]) // 2,
                                 (bbox[1] + bbox[3]) // 2)
        
        screen_center = (960, 540)
        items.sort(key=lambda i: self._distance(i['center'], screen_center))
        
        # Подходим к ближайшему предмету
        nearest = items[0]
        self._approach_item(nearest)
        
        # Собираем
        self.controller.loot()
        self.collected_items.append({
            'item': nearest.get('class', 'unknown'),
            'time': time.time()
        })
        
        if len(self.collected_items) > 20:
            self.collected_items = self.collected_items[-20:]
        
        random_delay(0.3, 0.6)
        self.finish()
    
    def _approach_item(self, item: Dict):
        """
        Подходит к предмету
        
        Args:
            item: Предмет
        """
        if not self.controller:
            return
        
        center = item.get('center')
        if center:
            x, y = center
            # Двигаемся в сторону предмета
            if x < 900:
                self.controller.move_left(0.5)
            elif x > 1020:
                self.controller.move_right(0.5)
            
            if y < 500:
                self.controller.move_forward(0.5)
            elif y > 580:
                self.controller.move_back(0.5)
    
    def _distance(self, p1: Tuple[int, int], p2: Tuple[int, int]) -> float:
        """Вычисляет расстояние"""
        return ((p1[0] - p2[0]) ** 2 + (p1[1] - p2[1]) ** 2) ** 0.5


class FleeAction(Action):
    """Действие бегства - телепортация при опасности"""
    
    def __init__(self, controller=None):
        super().__init__("Бегство", controller)
    
    def execute(self):
        """Выполняет бегство"""
        self.start()
        
        if not self.controller:
            self.logger.warning("Контроллер не установлен")
            random_delay(0.5)
            self.finish()
            return
        
        hp = self.game_state.get('hp', 100)
        self.logger.warning(f"⚠ Критическое HP: {hp}%")
        
        # Используем телепорт
        self.controller.teleport()
        
        # Ждем телепортацию
        time.sleep(2.0)
        
        # Используем зелье лечения если есть
        hp = self.game_state.get('hp', 100)
        if hp < 50:
            self.logger.info("Использую зелье лечения")
            self.controller.use_skill(9)  # Обычно зелье на 9
        
        self.finish()


class ReturnAction(Action):
    """Действие возврата - возвращаемся на точку фарма"""
    
    def __init__(self, controller=None, config=None):
        super().__init__("Возврат", controller)
        self.config = config or {}
        nav_config = self.config.get('navigation', {})
        self.home = nav_config.get('home_position', {'x': 1000, 'y': 1000})
        self.waypoints = nav_config.get('waypoints', [])
    
    def execute(self):
        """Выполняет возврат"""
        self.start()
        
        if not self.controller:
            self.logger.warning("Контроллер не установлен")
            random_delay(0.5)
            self.finish()
            return
        
        x = self.game_state.get('x', None)
        y = self.game_state.get('y', None)
        nav_cfg = self.config.get('navigation', {})
        tol = nav_cfg.get('waypoint_tolerance', 30)
        
        self.logger.info(f"🏠 Возврат на точку фарма ({self.home['x']}, {self.home['y']})")
        if x is not None and y is not None:
            self.logger.info(f"Текущая позиция: ({x:.1f}, {y:.1f})")
            dx = self.home['x'] - x
            dy = self.home['y'] - y
            if abs(dx) <= tol and abs(dy) <= tol:
                self.logger.info("Домашняя точка достигнута")
            else:
                self._move_towards(dx, dy, nav_cfg)
        else:
            # Фолбэк
            self.controller.move_forward(2.0)
        
        self.finish()


class HealAction(Action):
    """Действие лечения - использование зелий и лечащих навыков"""
    
    def __init__(self, controller=None):
        super().__init__("Лечение", controller)
    
    def execute(self):
        """Выполняет лечение"""
        self.start()
        
        if not self.controller:
            self.logger.warning("Контроллер не установлен")
            random_delay(0.5)
            self.finish()
            return
        
        hp = self.game_state.get('hp', 100)
        self.logger.info(f"💊 Лечение (HP: {hp}%)")
        
        # Используем зелье лечения
        self.controller.use_skill(9)  # Обычно зелье на 9
        
        # Используем лечащий навык если есть
        time.sleep(1.0)
        self.controller.use_skill(8)  # Обычно лечение на 8
        
        self.finish()


class BuffAction(Action):
    """Действие баффов - применение усилений"""
    
    def __init__(self, controller=None):
        super().__init__("Баффы", controller)
        self.buff_skills = [5, 6, 7]  # Обычно баффы на 5-7
    
    def execute(self):
        """Выполняет применение баффов"""
        self.start()
        
        if not self.controller:
            self.logger.warning("Контроллер не установлен")
            random_delay(0.5)
            self.finish()
            return
        
        self.logger.info("✨ Применение баффов")
        
        for skill in self.buff_skills:
            self.controller.use_skill(skill)
            random_delay(0.5, 1.0)
        
        self.finish()


class QuestAction(Action):
    """Действие выполнения квестов"""
    
    def __init__(self, controller=None, strategy_manager=None):
        super().__init__("Квесты", controller)
        self.strategy_manager = strategy_manager
        self.current_quest = None
    
    def execute(self):
        """Выполняет квестовые действия"""
        self.start()
        
        if not self.controller:
            self.logger.warning("Контроллер не установлен")
            random_delay(0.5)
            self.finish()
            return
        
        self.logger.info("📋 Выполнение квестов")
        
        # Открываем окно квестов
        self.controller.open_quest()
        random_delay(0.5, 1.0)
        
        # Закрываем
        self.controller.keyboard.tap('esc')
        
        self.finish()


class PatrolAction(Action):
    """Действие патрулирования - движение по маршруту"""
    
    def __init__(self, controller=None, config=None):
        super().__init__("Патруль", controller)
        self.config = config or {}
        nav_config = self.config.get('navigation', {})
        self.waypoints = nav_config.get('waypoints', [
            (1000, 1000),
            (1500, 1000),
            (1500, 1500),
            (1000, 1500)
        ])
        self.current_waypoint = 0
    
    def execute(self):
        """Выполняет патрулирование"""
        self.start()
        
        if not self.controller:
            self.logger.warning("Контроллер не установлен")
            random_delay(0.5)
            self.finish()
            return
        
        if not self.waypoints:
            self.logger.warning("Нет точек маршрута")
            random_delay(0.5)
            self.finish()
            return
        
        # Двигаемся к следующей точке
        target = self.waypoints[self.current_waypoint]
        self.logger.info(f"🚶 Патруль к точке {self.current_waypoint + 1}/{len(self.waypoints)}: {target}")

        x = self.game_state.get('x', None)
        y = self.game_state.get('y', None)
        nav_cfg = self.config.get('navigation', {})
        tol = nav_cfg.get('waypoint_tolerance', 30)

        if x is not None and y is not None:
            dx = target[0] - x
            dy = target[1] - y
            if abs(dx) <= tol and abs(dy) <= tol:
                self.current_waypoint = (self.current_waypoint + 1) % len(self.waypoints)
                self.logger.info("Точка достигнута, переход к следующей")
            else:
                self._move_towards(dx, dy, nav_cfg)
        else:
            # Фолбэк
            self.controller.move_forward(2.0)
        
        self.finish()


class FollowAction(Action):
    """Действие следования - следуем за игроком или целью"""
    
    def __init__(self, controller=None):
        super().__init__("Следование", controller)
        self.target_id = None
    
    def execute(self):
        """Выполняет следование"""
        self.start()
        
        if not self.controller:
            self.logger.warning("Контроллер не установлен")
            random_delay(0.5)
            self.finish()
            return
        
        self.logger.info("👥 Следование за целью")
        
        # Выбираем цель
        self.controller.target_party_member(1)
        random_delay(0.2, 0.4)
        
        # Используем команду следования
        self.controller.follow_target()
        
        self.finish()
