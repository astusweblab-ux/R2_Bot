#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Конечный автомат (FSM) для принятия решений
Определяет состояния бота и логику переходов между ними
"""

import time
from typing import Dict, List, Optional, Any, Callable
from enum import Enum
from ..utils.logger import Logger
from ..utils.helpers import clamp
from .actions import Action, IdleAction, MoveAction, CombatAction, LootAction, \
                     FleeAction, ReturnAction, HealAction, BuffAction, \
                     QuestAction, PatrolAction, FollowAction


class State(Enum):
    """Перечисление возможных состояний бота"""
    IDLE = "idle"
    MOVING = "moving"
    COMBAT = "combat"
    LOOTING = "looting"
    GATHERING = "gathering"
    FLEEING = "fleeing"
    RETURNING = "returning"
    HEALING = "healing"
    BUFFING = "buffing"
    QUESTING = "questing"
    PATROL = "patrol"
    FOLLOWING = "following"
    ERROR = "error"
    PAUSED = "paused"


class Transition:
    """Класс для описания перехода между состояниями"""
    
    def __init__(self,
                 from_state: State,
                 to_state: State,
                 condition: Callable[[Dict], bool],
                 priority: int = 0):
        """
        Инициализация перехода
        
        Args:
            from_state: Исходное состояние
            to_state: Целевое состояние
            condition: Функция-условие (принимает game_state, возвращает bool)
            priority: Приоритет перехода (чем выше, тем важнее)
        """
        self.from_state = from_state
        self.to_state = to_state
        self.condition = condition
        self.priority = priority


class FSM:
    """
    Конечный автомат для управления поведением бота
    Определяет текущее состояние и переходы между ними
    """
    
    def __init__(self,
                 config: Dict[str, Any],
                 controller=None,
                 strategy_manager=None):
        """
        Инициализация FSM
        
        Args:
            config: Конфигурация
            controller: Контроллер игры
            strategy_manager: Менеджер стратегий
        """
        self.logger = Logger("FSM")
        
        # Компоненты
        self.controller = controller
        self.strategy_manager = strategy_manager
        
        # Конфигурация
        self.config_all = config or {}
        self.config = self.config_all.get('fsm', {})
        self.state_priorities = self.config.get('state_priorities', {})
        
        # Текущее состояние
        initial_state_name = self.config.get('initial_state', 'idle')
        try:
            self.current_state = State(initial_state_name)
        except ValueError:
            self.logger.warning(f"Неизвестное начальное состояние: {initial_state_name}, используется 'idle'")
            self.current_state = State.IDLE
        self.previous_state = None
        self.state_start_time = time.time()
        self.state_duration = 0
        
        # Статистика
        self.state_history = []
        self.transition_count = 0
        self.state_times = {state: 0 for state in State}
        
        # Доступные действия
        self.actions = self._create_actions()
        
        # Переходы
        self.transitions = self._create_transitions()
        
        self.logger.info(f"FSM инициализирован. Начальное состояние: {self.current_state.value}")
    
    def _create_actions(self) -> Dict[State, Action]:
        """
        Создает действия для каждого состояния
        
        Returns:
            Dict[State, Action]: Словарь действий
        """
        return {
            State.IDLE: IdleAction(self.controller),
            State.MOVING: MoveAction(self.controller),
            State.COMBAT: CombatAction(self.controller, self.strategy_manager,
                                       self.config_all.get('combat', {})),
            State.LOOTING: LootAction(self.controller),
            State.GATHERING: LootAction(self.controller, resource_mode=True),
            State.FLEEING: FleeAction(self.controller),
            State.RETURNING: ReturnAction(self.controller, self.config_all),
            State.HEALING: HealAction(self.controller),
            State.BUFFING: BuffAction(self.controller),
            State.QUESTING: QuestAction(self.controller, self.strategy_manager),
            State.PATROL: PatrolAction(self.controller, self.config_all),
            State.FOLLOWING: FollowAction(self.controller),
            State.ERROR: IdleAction(self.controller, error_mode=True),
            State.PAUSED: IdleAction(self.controller, paused=True),
        }
    
    def _create_transitions(self) -> List[Transition]:
        """
        Создает переходы между состояниями
        
        Returns:
            List[Transition]: Список переходов
        """
        transitions = []
        
        # Переходы по умолчанию
        
        # Из любого состояния в PAUSED (по требованию)
        transitions.append(Transition(
            State.IDLE, State.PAUSED,
            lambda s: s.get('paused', False), priority=100
        ))
        
        # Из любого состояния в ERROR при ошибке
        transitions.append(Transition(
            State.IDLE, State.ERROR,
            lambda s: s.get('error', False), priority=100
        ))
        
        # FLEEING - самый высокий приоритет (опасность)
        for state in State:
            if state != State.FLEEING and state != State.PAUSED and state != State.ERROR:
                transitions.append(Transition(
                    state, State.FLEEING,
                    lambda s: s.get('hp', 100) < self._get_threshold('hp_flee', 30),
                    priority=90
                ))
        
        # HEALING - лечение
        for state in [State.IDLE, State.MOVING, State.COMBAT, State.LOOTING]:
            transitions.append(Transition(
                state, State.HEALING,
                lambda s: s.get('hp', 100) < self._get_threshold('hp_heal', 50) and
                         s.get('hp', 100) >= self._get_threshold('hp_flee', 30),
                priority=80
            ))
        
        # BUFFING - баффы
        for state in [State.IDLE, State.MOVING]:
            transitions.append(Transition(
                state, State.BUFFING,
                lambda s: not s.get('buffs_active', False) and s.get('buffs_ready', True),
                priority=70
            ))
        
        # COMBAT - бой
        for state in [State.IDLE, State.MOVING, State.PATROL]:
            transitions.append(Transition(
                state, State.COMBAT,
                lambda s: len(s.get('detections', [])) > 0 and
                         any(d['class'] in self._get_targets('priority') 
                             for d in s.get('detections', [])),
                priority=60
            ))
        
        # LOOTING - сбор лута
        for state in [State.IDLE, State.MOVING, State.COMBAT]:
            transitions.append(Transition(
                state, State.LOOTING,
                lambda s: len(s.get('detections', [])) > 0 and
                         any(d['class'] in ['item', 'chest'] 
                             for d in s.get('detections', [])),
                priority=50
            ))
        
        # GATHERING - сбор ресурсов
        for state in [State.IDLE, State.MOVING]:
            transitions.append(Transition(
                state, State.GATHERING,
                lambda s: len(s.get('detections', [])) > 0 and
                         any(d['class'] == 'resource' 
                             for d in s.get('detections', [])),
                priority=40
            ))
        
        # QUESTING - квесты
        for state in [State.IDLE, State.MOVING, State.PATROL]:
            transitions.append(Transition(
                state, State.QUESTING,
                lambda s: s.get('has_quest', False),
                priority=30
            ))
        
        # RETURNING - возврат на точку
        for state in [State.IDLE, State.MOVING, State.PATROL]:
            transitions.append(Transition(
                state, State.RETURNING,
                lambda s: self._need_return(s),
                priority=20
            ))
        
        # PATROL - патруль
        transitions.append(Transition(
            State.IDLE, State.PATROL,
            lambda s: True, priority=10
        ))
        
        # FOLLOWING - следование
        transitions.append(Transition(
            State.IDLE, State.FOLLOWING,
            lambda s: s.get('follow_target', False), priority=15
        ))
        
        # Возврат из состояний
        transitions.append(Transition(
            State.COMBAT, State.IDLE,
            lambda s: len([d for d in s.get('detections', []) 
                          if d['class'] in self._get_targets('priority')]) == 0,
            priority=0
        ))
        
        transitions.append(Transition(
            State.LOOTING, State.IDLE,
            lambda s: len([d for d in s.get('detections', []) 
                          if d['class'] in ['item', 'chest']]) == 0,
            priority=0
        ))
        
        return transitions
    
    def _get_threshold(self, key: str, default: float) -> float:
        """Получает порог из конфигурации"""
        combat_config = self.config_all.get('combat', {})
        return combat_config.get(key, default)
    
    def _get_targets(self, key: str) -> List[str]:
        """Получает список целей из конфигурации"""
        combat_config = self.config_all.get('combat', {})
        return combat_config.get(f'{key}_targets', [])
    
    def _need_return(self, game_state: Dict) -> bool:
        """Проверяет необходимость возврата на точку"""
        nav_config = self.config_all.get('navigation', {})
        home = nav_config.get('home_position', {'x': 0, 'y': 0})
        distance = nav_config.get('return_distance', 100)
        
        # Проверяем расстояние до дома
        current_pos = (game_state.get('x', 0), game_state.get('y', 0))
        home_pos = (home.get('x', 0), home.get('y', 0))

        if current_pos[0] is None or current_pos[1] is None:
            return False
        
        dist = ((current_pos[0] - home_pos[0]) ** 2 + 
                (current_pos[1] - home_pos[1]) ** 2) ** 0.5
        
        return dist > distance
    
    def decide(self, game_state: Dict) -> Action:
        """
        Принимает решение на основе состояния игры
        
        Args:
            game_state: Словарь с состоянием игры
            
        Returns:
            Action: Действие для выполнения
        """
        # Обновляем статистику времени в состоянии
        self.state_duration = time.time() - self.state_start_time
        state_name = self.current_state.value
        self.state_times[self.current_state] += self.state_duration
        
        # Ищем подходящий переход
        new_state = self._find_transition(game_state)
        
        # Если состояние изменилось
        if new_state and new_state != self.current_state:
            self._change_state(new_state, game_state)
        
        # Получаем действие для текущего состояния
        action = self.actions.get(self.current_state, self.actions[State.IDLE])
        
        # Обновляем действие с текущим состоянием игры
        action.update(game_state)
        
        return action
    
    def _find_transition(self, game_state: Dict) -> Optional[State]:
        """
        Ищет подходящий переход
        
        Args:
            game_state: Состояние игры
            
        Returns:
            Optional[State]: Новое состояние или None
        """
        # Сначала ищем переходы из текущего состояния
        candidates = []
        
        for trans in self.transitions:
            if trans.from_state == self.current_state or trans.from_state == State.IDLE:
                try:
                    if trans.condition(game_state):
                        candidates.append(trans)
                except Exception as e:
                    self.logger.error(f"Ошибка в условии перехода: {e}")
        
        # Сортируем по приоритету
        candidates.sort(key=lambda t: t.priority, reverse=True)
        
        if candidates:
            return candidates[0].to_state
        
        return None
    
    def _change_state(self, new_state: State, game_state: Dict):
        """
        Изменяет текущее состояние
        
        Args:
            new_state: Новое состояние
            game_state: Состояние игры
        """
        # Сохраняем в историю
        self.state_history.append({
            'from': self.current_state.value,
            'to': new_state.value,
            'time': time.time(),
            'duration': self.state_duration
        })
        
        # Ограничиваем историю
        if len(self.state_history) > 100:
            self.state_history = self.state_history[-100:]
        
        # Логируем смену
        self.logger.info(f"Смена состояния: {self.current_state.value} -> {new_state.value} "
                        f"(был {self.state_duration:.1f}с)")
        
        # Обновляем состояние
        self.previous_state = self.current_state
        self.current_state = new_state
        self.state_start_time = time.time()
        self.transition_count += 1
    
    def force_state(self, state_name: str, reason: str = ""):
        """
        Принудительно устанавливает состояние
        
        Args:
            state_name: Имя состояния
            reason: Причина
        """
        try:
            new_state = State(state_name)
            self.logger.warning(f"Принудительная смена состояния: {self.current_state.value} -> "
                               f"{new_state.value} ({reason})")
            self.current_state = new_state
            self.state_start_time = time.time()
        except ValueError:
            self.logger.error(f"Неизвестное состояние: {state_name}")
    
    def pause(self):
        """Приостанавливает работу бота"""
        if self.current_state != State.PAUSED:
            self.force_state('paused', 'Пользовательская пауза')
    
    def resume(self):
        """Возобновляет работу бота"""
        if self.current_state == State.PAUSED and self.previous_state:
            self.current_state = self.previous_state
            self.state_start_time = time.time()
            self.logger.info(f"Работа возобновлена: {self.current_state.value}")
    
    def get_current_state(self) -> str:
        """
        Возвращает текущее состояние
        
        Returns:
            str: Имя текущего состояния
        """
        return self.current_state.value
    
    def get_state_duration(self) -> float:
        """
        Возвращает время в текущем состоянии
        
        Returns:
            float: Время в секундах
        """
        return time.time() - self.state_start_time
    
    def get_stats(self) -> Dict:
        """
        Возвращает статистику FSM
        
        Returns:
            Dict: Статистика
        """
        return {
            'current_state': self.current_state.value,
            'state_duration': self.get_state_duration(),
            'previous_state': self.previous_state.value if self.previous_state else None,
            'transition_count': self.transition_count,
            'state_times': {k.value: v for k, v in self.state_times.items()},
            'recent_history': self.state_history[-10:]
        }
    
    def reset(self):
        """Сбрасывает FSM в начальное состояние"""
        initial_state_name = self.config.get('initial_state', 'idle')
        try:
            self.current_state = State(initial_state_name)
        except ValueError:
            self.current_state = State.IDLE
        self.previous_state = None
        self.state_start_time = time.time()
        self.logger.info("FSM сброшен")


# Совместимость с ранними импортами
BotFSM = FSM


# Функция для тестирования
def test_fsm():
    """Тестирует FSM"""
    logger = Logger("Test")
    
    # Создаем конфиг
    config = {
        'fsm': {
            'initial_state': 'idle',
            'combat': {
                'hp_flee': 30,
                'hp_heal': 50,
                'priority_targets': ['monster'],
            },
            'navigation': {
                'home_position': {'x': 1000, 'y': 1000},
                'return_distance': 100,
            }
        }
    }
    
    # Создаем FSM
    fsm = FSM(config)
    
    # Тестовые состояния игры
    test_states = [
        {'hp': 100, 'detections': []},
        {'hp': 100, 'detections': [{'class': 'monster', 'confidence': 0.9}]},
        {'hp': 40, 'detections': [{'class': 'monster', 'confidence': 0.9}]},
        {'hp': 20, 'detections': [{'class': 'monster', 'confidence': 0.9}]},
        {'hp': 100, 'detections': [{'class': 'item', 'confidence': 0.9}]},
    ]
    
    for i, state in enumerate(test_states):
        logger.info(f"\nТест {i+1}: HP={state['hp']}, "
                   f"детекций={len(state.get('detections', []))}")
        
        action = fsm.decide(state)
        logger.info(f"Состояние: {fsm.get_current_state()}, "
                   f"Действие: {action.name if action else 'None'}")
        
        time.sleep(0.5)
    
    logger.success("Тест FSM завершен")


if __name__ == "__main__":
    test_fsm()
