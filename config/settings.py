# -*- coding: utf-8 -*-

"""
Централизованный конфиг проекта.
CONFIG используется напрямую ConfigLoader'ом.
"""

# Базовые классы детекции (по ТЗ)
CLASSES = [
    'player',
    'enemy',
    'monster',
    'npc',
    'item',
    'hp_potion',
    'mp_potion',
    'skill_button',
    'portal',
    'chest',
    'resource',
    'quest_marker',
    'hp_bar',
    'mp_bar',
    'minimap',
]

# Привязки клавиш
KEY_BINDINGS = {
    'move_forward': 'w',
    'move_back': 's',
    'move_left': 'a',
    'move_right': 'd',
    'jump': 'space',
    'auto_run': '=',
    'interact': 'e',
    'loot': 'e',
    'teleport': 't',
    'sit': 'x',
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
    'inventory': 'i',
    'character': 'c',
    'quest': 'q',
    'map': 'm',
    'friends': 'f',
    'guild': 'g',
    'party': 'p',
    'target_nearest': 'tab',
    'target_self': 'f1',
    'target_party1': 'f2',
    'target_party2': 'f3',
    'target_party3': 'f4',
}

# Основной конфиг
CONFIG = {
    # Игра / захват
    'game_region': {
        'top': 0,
        'left': 0,
        'width': 1920,
        'height': 1080,
    },
    'capture_fps': 30,
    'target_fps': 10,
    'save_screenshots': False,
    'save_training_data': False,
    'target_window_title': 'R2 Online',
    'monitor': 1,

    # Нейросеть
    'model_path': 'models/r2_bot_model.pt',
    'confidence_threshold': 0.5,
    'iou_threshold': 0.45,
    'device': 'auto',
    'classes': CLASSES,

    # Зрение
    'vision': {
        'input_size': None,   # Например (640, 640); None = без ресайза
        'normalize': True,
        'enhance': False,
    },

    # Управление
    'key_bindings': KEY_BINDINGS,
    'mouse_speed': 0.5,
    'human_like': True,
    'skill_keys': ['1', '2', '3', '4', '5', '6', '7', '8'],
    'skill_row_modifiers': ['', 'alt', 'ctrl', 'shift'],

    # Горячие клавиши (глобальные)
    'hotkeys': {
        'pause': 'f8',
        'stop': 'f9',
        'screenshot': 'f10',
        'record_toggle': 'f7',
    },
    'enable_hotkeys': True,

    # FSM и поведение
    'fsm': {
        'initial_state': 'idle',
        'state_priorities': {
            'fleeing': 100,
            'healing': 90,
            'combat': 80,
            'buffing': 70,
            'looting': 60,
            'gathering': 50,
            'questing': 40,
            'returning': 30,
            'patrol': 20,
            'moving': 10,
            'idle': 0,
        },
    },

    'combat': {
        'hp_flee': 30,
        'hp_heal': 50,
        'priority_targets': ['enemy', 'monster'],
        'skill_rotation': [1, 2, 3, 4],
        'attack_range': 120,
        'approach_target': True,
    },

    'buff': {
        'duration': 300,   # длительность баффов в секундах
        'cooldown': 30,    # минимальный интервал между баффами
    },

    'navigation': {
        'home_position': {'x': 1000, 'y': 1000},
        'return_distance': 100,
        'waypoints': [
            (1000, 1000),
            (1500, 1000),
            (1500, 1500),
            (1000, 1500),
        ],
        'waypoint_tolerance': 30,
        'axis_mapping': {
            'x_positive': 'right',
            'x_negative': 'left',
            'y_positive': 'forward',
            'y_negative': 'back',
        },
        'step_duration': 0.4,
    },

    'strategies': {
        'aggressive': {
            'priority': 10,
            'conditions': {'hp': {'min': 70}, 'mp': {'min': 30}},
            'skill_rotation': [1, 2, 3, 4, 5],
            'target_priority': ['enemy', 'monster'],
        },
        'defensive': {
            'priority': 8,
            'conditions': {'hp': {'min': 30, 'max': 70}},
            'skill_rotation': [8, 9, 1, 2],
            'target_priority': ['monster'],
        },
        'farming': {
            'priority': 5,
            'conditions': {'hp': {'min': 80}, 'has_quest': False},
            'skill_rotation': [1, 1, 2, 1, 3],
            'target_priority': ['monster', 'resource'],
        },
        'questing': {
            'priority': 7,
            'conditions': {'has_quest': True},
            'skill_rotation': [1, 2, 3],
            'target_priority': ['quest_marker', 'monster'],
        },
        'low_hp': {
            'priority': 20,
            'conditions': {'hp': {'max': 30}},
            'skill_rotation': [9, 8],
            'target_priority': [],
        },
    },

    # Логирование
    'log_to_file': True,
    'log_file': 'logs/bot.log',

    # Производительность
    'action_interval': 0.2,  # минимальный интервал между действиями (сек)
    'observation_mode': False,
    'enable_metrics_logging': True,
    'metrics_log_file': 'logs/metrics.log',
    'metrics_csv_file': 'logs/metrics.csv',

    # Безопасность
    'pause_on_focus_lost': True,
    'auto_stop_on_errors': True,
    'error_limit_per_min': 20,
    'auto_stop_on_low_fps': True,
    'min_fps_threshold': 5,
    'low_fps_grace_seconds': 10,

    # Память (опционально, если известны адреса)
    'memory_reader_enabled': False,
    'memory_process_names': ['r2.exe', 'r2online.exe', 'r2client.exe', 'r2'],
    'memory_addresses': {
        # 'hp': 0x00000000,
        # 'mp': 0x00000000,
        # 'pos_x': 0x00000000,
        # 'pos_y': 0x00000000,
        # 'pos_z': 0x00000000,
    },
}
