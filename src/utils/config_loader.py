#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Модуль для загрузки и валидации конфигурационных файлов
Поддерживает Python, YAML и JSON форматы
"""

import os
import sys
import json
import yaml
import importlib.util
from pathlib import Path
from typing import Any, Dict, Optional, Union
from dataclasses import dataclass, field
from .logger import Logger


class ConfigError(Exception):
    """Исключение для ошибок конфигурации"""
    pass


@dataclass
class ConfigSchema:
    """Схема конфигурации для валидации"""
    
    required_fields: Dict[str, type] = field(default_factory=dict)
    optional_fields: Dict[str, Any] = field(default_factory=dict)
    nested_schemas: Dict[str, 'ConfigSchema'] = field(default_factory=dict)
    
    def validate(self, config: Dict, path: str = "") -> bool:
        """
        Валидирует конфигурацию по схеме
        
        Args:
            config: Словарь конфигурации
            path: Текущий путь для вложенных структур
            
        Returns:
            bool: True если валидация пройдена
            
        Raises:
            ConfigError: Если конфигурация не соответствует схеме
        """
        # Проверяем обязательные поля
        for field_name, field_type in self.required_fields.items():
            current_path = f"{path}.{field_name}" if path else field_name
            
            if field_name not in config:
                raise ConfigError(f"Отсутствует обязательное поле: {current_path}")
            
            if not isinstance(config[field_name], field_type):
                raise ConfigError(
                    f"Поле {current_path} должно быть типа {field_type.__name__}, "
                    f"получен {type(config[field_name]).__name__}"
                )
        
        # Проверяем опциональные поля
        for field_name, default_value in self.optional_fields.items():
            if field_name not in config:
                config[field_name] = default_value
        
        # Проверяем вложенные схемы
        for field_name, schema in self.nested_schemas.items():
            if field_name in config:
                schema.validate(config[field_name], f"{path}.{field_name}" if path else field_name)
        
        return True


class ConfigLoader:
    """
    Класс для загрузки конфигурационных файлов разных форматов
    Поддерживает Python, YAML и JSON
    """
    
    def __init__(self, config_path: Optional[str] = None):
        """
        Инициализация загрузчика конфигурации
        
        Args:
            config_path: Путь к файлу конфигурации по умолчанию
        """
        self.logger = Logger("ConfigLoader")
        self.config_path = config_path
        self.config = None
        self.schema = None
    
    def load_config(self, config_path: Optional[str] = None, 
                   format: Optional[str] = None) -> Dict[str, Any]:
        """
        Загружает конфигурацию из файла
        
        Args:
            config_path: Путь к файлу конфигурации
            format: Формат файла ('py', 'yaml', 'yml', 'json')
            
        Returns:
            Dict: Загруженная конфигурация
            
        Raises:
            ConfigError: Если файл не найден или имеет неверный формат
        """
        path = config_path or self.config_path
        if not path:
            raise ConfigError("Не указан путь к файлу конфигурации")
        
        path = Path(path)
        if not path.exists():
            raise ConfigError(f"Файл конфигурации не найден: {path}")
        
        # Определяем формат по расширению если не указан
        if format is None:
            format = path.suffix.lower().lstrip('.')
        
        self.logger.info(f"Загрузка конфигурации из {path} (формат: {format})")
        
        try:
            if format in ('py', 'python'):
                config = self._load_python(path)
            elif format in ('yaml', 'yml'):
                config = self._load_yaml(path)
            elif format == 'json':
                config = self._load_json(path)
            else:
                raise ConfigError(f"Неподдерживаемый формат: {format}")
            
            self.config = config
            self.logger.success(f"Конфигурация загружена: {len(config)} параметров")
            return config
            
        except Exception as e:
            raise ConfigError(f"Ошибка загрузки конфигурации: {e}")
    
    def _load_python(self, path: Path) -> Dict[str, Any]:
        """
        Загружает конфигурацию из Python файла
        
        Args:
            path: Путь к файлу
            
        Returns:
            Dict: Конфигурация
        """
        # Загружаем модуль
        spec = importlib.util.spec_from_file_location("config_module", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        
        # Ищем CONFIG или собираем из переменных в верхнем регистре
        if hasattr(module, 'CONFIG'):
            return module.CONFIG
        else:
            # Собираем все переменные в верхнем регистре
            config = {}
            for key in dir(module):
                if key.isupper() and not key.startswith('_'):
                    config[key.lower()] = getattr(module, key)
            return config
    
    def _load_yaml(self, path: Path) -> Dict[str, Any]:
        """
        Загружает конфигурацию из YAML файла
        
        Args:
            path: Путь к файлу
        """
        with open(path, 'r', encoding='utf-8') as f:
            return yaml.safe_load(f)
    
    def _load_json(self, path: Path) -> Dict[str, Any]:
        """
        Загружает конфигурацию из JSON файла
        
        Args:
            path: Путь к файлу
        """
        with open(path, 'r', encoding='utf-8') as f:
            return json.load(f)
    
    def save_config(self, config: Dict[str, Any], path: str, format: str = 'py'):
        """
        Сохраняет конфигурацию в файл
        
        Args:
            config: Словарь конфигурации
            path: Путь для сохранения
            format: Формат файла
        """
        path = Path(path)
        path.parent.mkdir(exist_ok=True)
        
        self.logger.info(f"Сохранение конфигурации в {path}")
        
        if format == 'py':
            self._save_python(config, path)
        elif format in ('yaml', 'yml'):
            self._save_yaml(config, path)
        elif format == 'json':
            self._save_json(config, path)
        else:
            raise ConfigError(f"Неподдерживаемый формат: {format}")
        
        self.logger.success(f"Конфигурация сохранена")
    
    def _save_python(self, config: Dict[str, Any], path: Path):
        """Сохраняет в Python формате"""
        with open(path, 'w', encoding='utf-8') as f:
            f.write("# Автоматически сгенерированный конфигурационный файл\n")
            f.write("# -*- coding: utf-8 -*-\n\n")
            
            for key, value in config.items():
                if isinstance(value, dict):
                    f.write(f"\n# {key.upper()}\n")
                    f.write(f"{key.upper()} = {repr(value)}\n")
                else:
                    f.write(f"{key.upper()} = {repr(value)}\n")
    
    def _save_yaml(self, config: Dict[str, Any], path: Path):
        """Сохраняет в YAML формате"""
        with open(path, 'w', encoding='utf-8') as f:
            yaml.dump(config, f, allow_unicode=True, default_flow_style=False)
    
    def _save_json(self, config: Dict[str, Any], path: Path):
        """Сохраняет в JSON формате"""
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(config, f, indent=2, ensure_ascii=False)
    
    def set_schema(self, schema: ConfigSchema):
        """
        Устанавливает схему для валидации
        
        Args:
            schema: Схема конфигурации
        """
        self.schema = schema
    
    def validate(self, config: Optional[Dict] = None) -> bool:
        """
        Валидирует конфигурацию по схеме
        
        Args:
            config: Конфигурация для валидации (если None, используется загруженная)
        """
        if self.schema is None:
            self.logger.warning("Схема не установлена, валидация пропущена")
            return True
        
        config = config or self.config
        if config is None:
            raise ConfigError("Нет конфигурации для валидации")
        
        try:
            self.schema.validate(config)
            self.logger.success("Конфигурация прошла валидацию")
            return True
        except ConfigError as e:
            self.logger.error(f"Ошибка валидации: {e}")
            return False
    
    def get(self, key: str, default: Any = None) -> Any:
        """
        Получает значение из конфигурации по ключу (поддерживает вложенные ключи через точку)
        
        Args:
            key: Ключ (например 'ai.model_path')
            default: Значение по умолчанию
            
        Returns:
            Any: Значение из конфигурации
        """
        if self.config is None:
            return default
        
        # Разделяем ключ на части
        parts = key.split('.')
        value = self.config
        
        for part in parts:
            if isinstance(value, dict):
                value = value.get(part)
                if value is None:
                    return default
            else:
                return default
        
        return value
    
    def reload(self) -> Dict[str, Any]:
        """
        Перезагружает конфигурацию
        
        Returns:
            Dict: Обновленная конфигурация
        """
        if self.config_path:
            return self.load_config(self.config_path)
        else:
            raise ConfigError("Не указан путь к файлу конфигурации")


# Создаем схему для R2 Online бота
R2_BOT_SCHEMA = ConfigSchema(
    required_fields={
        'game_region': dict,
        'model_path': str,
        'classes': list,
    },
    optional_fields={
        'confidence_threshold': 0.5,
        'device': 'auto',
        'capture_fps': 30,
        'target_fps': 10,
        'log_to_file': True,
        'debug_mode': False,
    },
    nested_schemas={
        'ai': ConfigSchema(
            required_fields={'model_path': str},
            optional_fields={
                'confidence_threshold': 0.5,
                'device': 'auto',
                'input_size': 640,
            }
        ),
        'combat': ConfigSchema(
            optional_fields={
                'attack_range': 50,
                'hp_flee_threshold': 30,
                'skill_rotation': ['1', '2', '3', '4'],
            }
        )
    }
)