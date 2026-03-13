#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Менеджер стратегий для бота
Определяет различные тактики поведения в зависимости от ситуации
"""

import json
import time
import random
from typing import Dict, List, Optional, Any, Callable
from pathlib import Path
from ..utils.logger import Logger
from ..utils.helpers import load_json, save_json


class Strategy:
    """Класс, представляющий стратегию поведения"""
    
    def __init__(self, name: str, config: Dict[str, Any]):
        """
        Инициализация стратегии
        
        Args:
            name: Имя стратегии
            config: Конфигурация стратегии
        """
        self.name = name
        self.config = config
        self.logger = Logger(f"Strategy.{name}")
        
        # Параметры стратегии
        self.priority = config.get('priority', 0)
        self.conditions = config.get('conditions', {})
        self.actions = config.get('actions', {})
        self.skill_rotation = config.get('skill_rotation', [1, 2, 3, 4])
        self.target_priority = config.get('target_priority', ['monster'])
        
        # Статистика
        self.used_count = 0
        self.last_used = 0
    
    def check_conditions(self, game_state: Dict) -> bool:
        """
        Проверяет, выполняется ли условия для применения стратегии
        
        Args:
            game_state: Состояние игры
            
        Returns:
            bool: True если можно применять
        """
        for key, condition in self.conditions.items():
            value = game_state.get(key)
            
            if isinstance(condition, dict):
                # Диапазон значений
                if 'min' in condition and value < condition['min']:
                    return False
                if 'max' in condition and value > condition['max']:
                    return False
            elif isinstance(condition, list):
                # Список допустимых значений
                if value not in condition:
                    return False
            else:
                # Точное значение
                if value != condition:
                    return False
        
        return True
    
    def get_action(self, action_name: str) -> Optional[Dict]:
        """
        Возвращает параметры действия
        
        Args:
            action_name: Имя действия
            
        Returns:
            Optional[Dict]: Параметры действия
        """
        return self.actions.get(action_name)
    
    def get_skill_rotation(self) -> List[int]:
        """
        Возвращает ротацию навыков
        
        Returns:
            List[int]: Список номеров навыков
        """
        return self.skill_rotation
    
    def get_target_priority(self) -> List[str]:
        """
        Возвращает приоритет целей
        
        Returns:
            List[str]: Список классов в порядке приоритета
        """
        return self.target_priority
    
    def record_use(self):
        """Записывает использование стратегии"""
        self.used_count += 1
        self.last_used = time.time()
    
    def to_dict(self) -> Dict:
        """
        Конвертирует стратегию в словарь
        
        Returns:
            Dict: Словарь с данными стратегии
        """
        return {
            'name': self.name,
            'priority': self.priority,
            'conditions': self.conditions,
            'actions': self.actions,
            'skill_rotation': self.skill_rotation,
            'target_priority': self.target_priority,
            'used_count': self.used_count
        }
    
    def __repr__(self) -> str:
        return f"Strategy(name='{self.name}', priority={self.priority})"


class StrategyManager:
    """
    Менеджер стратегий - выбирает подходящую стратегию на основе ситуации
    """
    
    def __init__(self, config: Optional[Dict] = None):
        """
        Инициализация менеджера стратегий
        
        Args:
            config: Конфигурация
        """
        self.logger = Logger("StrategyManager")
        
        # Загружаем конфигурацию
        self.config = config or {}
        
        # Стратегии
        self.strategies: Dict[str, Strategy] = {}
        self.current_strategy: Optional[Strategy] = None
        self.default_strategy: Optional[Strategy] = None
        
        # Загружаем стратегии
        self._load_strategies()
        
        self.logger.info(f"Менеджер стратегий инициализирован. Загружено стратегий: {len(self.strategies)}")
    
    def _load_strategies(self):
        """Загружает стратегии из конфигурации"""
        
        # Стратегия по умолчанию
        self.default_strategy = Strategy("default", {
            'priority': 0,
            'skill_rotation': [1, 2, 3, 4],
            'target_priority': ['monster'],
            'conditions': {},
            'actions': {}
        })
        
        # Загружаем из конфига
        strategies_config = self.config.get('strategies', {})
        
        for name, strat_config in strategies_config.items():
            self.strategies[name] = Strategy(name, strat_config)
            self.logger.debug(f"Загружена стратегия: {name}")
    
    def select_strategy(self, game_state: Dict) -> Optional[Strategy]:
        """
        Выбирает подходящую стратегию на основе состояния игры
        
        Args:
            game_state: Состояние игры
            
        Returns:
            Optional[Strategy]: Выбранная стратегия
        """
        candidates = []
        
        for strategy in self.strategies.values():
            if strategy.check_conditions(game_state):
                candidates.append(strategy)
        
        if not candidates:
            return self.default_strategy
        
        # Сортируем по приоритету
        candidates.sort(key=lambda s: s.priority, reverse=True)
        
        # Если несколько с одинаковым приоритетом, выбираем случайно
        top_priority = candidates[0].priority
        top_candidates = [s for s in candidates if s.priority == top_priority]
        
        if len(top_candidates) > 1:
            selected = random.choice(top_candidates)
        else:
            selected = top_candidates[0]
        
        # Записываем использование
        selected.record_use()
        self.current_strategy = selected
        
        return selected
    
    def get_skill_rotation(self) -> List[int]:
        """
        Возвращает ротацию навыков текущей стратегии
        
        Returns:
            List[int]: Список номеров навыков
        """
        if self.current_strategy:
            return self.current_strategy.get_skill_rotation()
        return self.default_strategy.get_skill_rotation()
    
    def get_target_priority(self) -> List[str]:
        """
        Возвращает приоритет целей текущей стратегии
        
        Returns:
            List[str]: Список классов
        """
        if self.current_strategy:
            return self.current_strategy.get_target_priority()
        return self.default_strategy.get_target_priority()
    
    def get_action_params(self, action_name: str) -> Optional[Dict]:
        """
        Возвращает параметры действия из текущей стратегии
        
        Args:
            action_name: Имя действия
            
        Returns:
            Optional[Dict]: Параметры действия
        """
        if self.current_strategy:
            params = self.current_strategy.get_action(action_name)
            if params:
                return params
        
        # Ищем в дефолтной стратегии
        return self.default_strategy.get_action(action_name)
    
    def add_strategy(self, strategy: Strategy):
        """
        Добавляет новую стратегию
        
        Args:
            strategy: Стратегия
        """
        self.strategies[strategy.name] = strategy
        self.logger.info(f"Добавлена стратегия: {strategy.name}")
    
    def remove_strategy(self, name: str):
        """
        Удаляет стратегию
        
        Args:
            name: Имя стратегии
        """
        if name in self.strategies:
            del self.strategies[name]
            self.logger.info(f"Удалена стратегия: {name}")
    
    def load_from_file(self, filepath: str):
        """
        Загружает стратегии из файла
        
        Args:
            filepath: Путь к файлу
        """
        try:
            data = load_json(filepath)
            
            for name, strat_config in data.items():
                self.strategies[name] = Strategy(name, strat_config)
            
            self.logger.info(f"Загружено {len(data)} стратегий из {filepath}")
            
        except Exception as e:
            self.logger.error(f"Ошибка загрузки стратегий: {e}")
    
    def save_to_file(self, filepath: str):
        """
        Сохраняет стратегии в файл
        
        Args:
            filepath: Путь к файлу
        """
        try:
            data = {name: strat.to_dict() for name, strat in self.strategies.items()}
            save_json(data, filepath)
            self.logger.info(f"Сохранено {len(data)} стратегий в {filepath}")
            
        except Exception as e:
            self.logger.error(f"Ошибка сохранения стратегий: {e}")
    
    def get_stats(self) -> Dict:
        """
        Возвращает статистику использования стратегий
        
        Returns:
            Dict: Статистика
        """
        return {
            'total_strategies': len(self.strategies),
            'current_strategy': self.current_strategy.name if self.current_strategy else None,
            'strategies': {name: strat.to_dict() for name, strat in self.strategies.items()}
        }
    
    def reset(self):
        """Сбрасывает текущую стратегию"""
        self.current_strategy = None
        self.logger.info("Текущая стратегия сброшена")


# Функция для создания стратегий по умолчанию
def create_default_strategies() -> Dict:
    """
    Создает словарь со стратегиями по умолчанию
    
    Returns:
        Dict: Словарь стратегий
    """
    return {
        'aggressive': {
            'priority': 10,
            'conditions': {
                'hp': {'min': 70},
                'mp': {'min': 30}
            },
            'skill_rotation': [1, 2, 3, 4, 5],
            'target_priority': ['enemy', 'monster'],
            'actions': {
                'combat': {'approach': True, 'use_all_skills': True},
                'movement': {'speed': 'fast'}
            }
        },
        
        'defensive': {
            'priority': 8,
            'conditions': {
                'hp': {'min': 30, 'max': 70}
            },
            'skill_rotation': [8, 9, 1, 2],
            'target_priority': ['monster'],
            'actions': {
                'combat': {'keep_distance': True, 'use_defensive_skills': True},
                'healing': {'use_potions': True}
            }
        },
        
        'farming': {
            'priority': 5,
            'conditions': {
                'hp': {'min': 80},
                'has_quest': False
            },
            'skill_rotation': [1, 1, 2, 1, 3],
            'target_priority': ['monster', 'resource'],
            'actions': {
                'combat': {'efficient': True, 'save_mana': True},
                'loot': {'collect_all': True}
            }
        },
        
        'questing': {
            'priority': 7,
            'conditions': {
                'has_quest': True
            },
            'skill_rotation': [1, 2, 3],
            'target_priority': ['quest_marker', 'monster'],
            'actions': {
                'movement': {'follow_quest_marker': True},
                'combat': {'only_quest_mobs': True}
            }
        },
        
        'low_hp': {
            'priority': 20,
            'conditions': {
                'hp': {'max': 30}
            },
            'skill_rotation': [9, 8],
            'target_priority': [],
            'actions': {
                'flee': {'use_teleport': True},
                'heal': {'use_potions': True, 'use_healing_skills': True}
            }
        }
    }


# Функция для тестирования
def test_strategy_manager():
    """Тестирует менеджер стратегий"""
    logger = Logger("Test")
    
    # Создаем стратегии
    strategies = create_default_strategies()
    manager = StrategyManager({'strategies': strategies})
    
    # Тестовые состояния
    test_states = [
        {'hp': 100, 'mp': 100, 'has_quest': False},
        {'hp': 50, 'mp': 80, 'has_quest': False},
        {'hp': 20, 'mp': 30, 'has_quest': False},
        {'hp': 90, 'mp': 90, 'has_quest': True},
    ]
    
    for i, state in enumerate(test_states):
        logger.info(f"\nТест {i+1}: HP={state['hp']}, MP={state['mp']}, Quest={state['has_quest']}")
        
        strategy = manager.select_strategy(state)
        if strategy:
            logger.info(f"Выбрана стратегия: {strategy.name}")
            logger.info(f"Ротация навыков: {strategy.get_skill_rotation()}")
            logger.info(f"Приоритет целей: {strategy.get_target_priority()}")
    
    logger.success("Тест стратегий завершен")


if __name__ == "__main__":
    test_strategy_manager()
