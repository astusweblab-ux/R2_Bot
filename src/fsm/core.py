from src.utils.logger import Logger
from config.settings import BOT_CONFIG
import time

class Action:
    """Базовый класс для всех действий"""
    
    def __init__(self, name):
        self.name = name
        self.logger = Logger(name)
        self.start_time = None
    
    def execute(self):
        """Выполняет действие"""
        self.start_time = time.time()
        self.logger.info(f"Начало действия: {self.name}")
    
    def finish(self):
        """Завершает действие"""
        duration = time.time() - self.start_time if self.start_time else 0
        self.logger.info(f"Завершено действие: {self.name} ({duration:.2f}с)")

class IdleAction(Action):
    """Состояние ожидания"""
    
    def __init__(self):
        super().__init__("Ожидание")
    
    def execute(self):
        super().execute()
        time.sleep(0.5)
        self.finish()

class CombatAction(Action):
    """Состояние боя"""
    
    def __init__(self):
        super().__init__("Бой")
        self.skill_rotation = BOT_CONFIG.get('skill_rotation', ['1', '2', '3', '4'])
        self.skill_index = 0
    
    def execute(self):
        super().execute()
        
        current_skill = self.skill_rotation[self.skill_index]
        self.logger.info(f"Используем скил: {current_skill}")
        
        self.skill_index = (self.skill_index + 1) % len(self.skill_rotation)
        
        self.finish()

class LootAction(Action):
    """Состояние сбора лута"""
    
    def __init__(self):
        super().__init__("Сбор лута")
    
    def execute(self):
        super().execute()
        self.logger.info("Собираем лут (клавиша E)")
        time.sleep(0.2)
        self.finish()

class FleeAction(Action):
    """Состояние бегства"""
    
    def __init__(self):
        super().__init__("Бегство")
    
    def execute(self):
        super().execute()
        self.logger.warning("Телепортируемся! HP критическое")
        time.sleep(1)
        self.finish()

class ReturnAction(Action):
    """Состояние возврата"""
    
    def __init__(self):
        super().__init__("Возврат")
        self.home_x = BOT_CONFIG.get('home_x', 1000.0)
        self.home_y = BOT_CONFIG.get('home_y', 2000.0)
    
    def execute(self):
        super().execute()
        self.logger.info(f"Возвращаемся на точку фарма ({self.home_x}, {self.home_y})")
        self.finish()

class FSM:
    """
    Конечный автомат для принятия решений
    """
    
    def __init__(self, memory, keyboard):
        self.logger = Logger("FSM")
        self.memory = memory
        self.keyboard = keyboard
        self.current_state = "idle"
        self.last_state_change = time.time()
        
        self.actions = {
            'idle': IdleAction(),
            'combat': CombatAction(),
            'loot': LootAction(),
            'flee': FleeAction(),
            'return': ReturnAction(),
        }
        
        self.logger.info("Конечный автомат инициализирован")
        self.logger.info(f"Доступные состояния: {', '.join(self.actions.keys())}")
    
    def decide(self, game_state):
        """
        Принимает решение на основе состояния игры
        
        Args:
            game_state: Словарь с состоянием игры
            
        Returns:
            Action: Действие для выполнения
        """
        
        if not game_state.get('connected', False):
            self.logger.warning("Нет подключения к игре")
            return self.actions['idle']
        
        if game_state['hp'] < BOT_CONFIG.get('hp_flee_threshold', 30):
            new_state = 'flee'
        elif game_state['hp'] > 0 and game_state['hp'] < 100:
            new_state = 'combat'
        else:
            new_state = 'idle'
        
        if new_state != self.current_state:
            self.logger.info(f"Смена состояния: {self.current_state} -> {new_state}")
            self.current_state = new_state
            self.last_state_change = time.time()
        
        return self.actions.get(self.current_state, self.actions['idle'])