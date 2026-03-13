#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Скрипт для обучения YOLO модели на датасете R2 Online
Запускает тренировку с различными параметрами
"""

import os
import sys
import argparse
from pathlib import Path

# Добавляем путь к проекту
sys.path.append(str(Path(__file__).parent.parent))

from src.utils.logger import Logger
from src.ai.trainer import YOLOTrainer, train_r2_model


def parse_args():
    """Парсит аргументы командной строки"""
    parser = argparse.ArgumentParser(description='Обучение YOLO модели для R2 Online')
    
    # Основные параметры
    parser.add_argument('--dataset', type=str, default='data',
                       help='Путь к датасету')
    parser.add_argument('--model', type=str, default='yolov8n.pt',
                       help='Базовая модель (yolov8n/s/m/l/x.pt)')
    parser.add_argument('--project', type=str, default='r2_bot',
                       help='Имя проекта')
    
    # Параметры обучения
    parser.add_argument('--epochs', type=int, default=100,
                       help='Количество эпох')
    parser.add_argument('--batch', type=int, default=16,
                       help='Размер батча')
    parser.add_argument('--imgsz', type=int, default=640,
                       help='Размер изображения')
    parser.add_argument('--lr', type=float, default=0.01,
                       help='Скорость обучения')
    parser.add_argument('--patience', type=int, default=20,
                       help='Терпение для early stopping')
    
    # Дополнительные параметры
    parser.add_argument('--resume', type=str,
                       help='Возобновить обучение с чекпоинта')
    parser.add_argument('--validate', action='store_true',
                       help='Только валидация (без обучения)')
    parser.add_argument('--export', type=str, choices=['onnx', 'torchscript'],
                       help='Экспортировать модель после обучения')
    parser.add_argument('--device', type=str, default='auto',
                       help='Устройство (cuda/cpu/auto)')
    parser.add_argument('--workers', type=int, default=8,
                       help='Количество рабочих процессов')
    parser.add_argument('--no-augment', action='store_true',
                       help='Отключить аугментацию')
    
    return parser.parse_args()


def main():
    """Главная функция"""
    args = parse_args()
    
    logger = Logger("TrainScript")
    
    # Если нужно только возобновить обучение
    if args.resume:
        logger.info(f"Возобновление обучения с чекпоинта: {args.resume}")
        
        trainer = YOLOTrainer(
            dataset_path=args.dataset,
            model_name=args.model,
            project_name=args.project,
            device=args.device
        )
        
        trainer.resume_training(args.resume, additional_epochs=args.epochs)
        return
    
    # Если нужно только валидация
    if args.validate:
        logger.info("Режим валидации")
        
        trainer = YOLOTrainer(
            dataset_path=args.dataset,
            model_name=args.model,
            project_name=args.project,
            device=args.device
        )
        
        # Ищем лучшую модель
        model_path = Path(args.dataset) / "r2_best.pt"
        if not model_path.exists():
            model_path = Path("models") / "r2_best.pt"
        
        if model_path.exists():
            data_yaml = Path(args.dataset) / "dataset.yaml"
            if data_yaml.exists():
                trainer.validate(str(model_path), str(data_yaml))
            else:
                logger.error("YAML файл датасета не найден")
        else:
            logger.error("Модель не найдена")
        
        return
    
    # Полное обучение
    logger.info("=" * 60)
    logger.info("ЗАПУСК ОБУЧЕНИЯ YOLO МОДЕЛИ")
    logger.info("=" * 60)
    logger.info(f"Датасет: {args.dataset}")
    logger.info(f"Модель: {args.model}")
    logger.info(f"Эпохи: {args.epochs}")
    logger.info(f"Батч: {args.batch}")
    logger.info(f"Размер: {args.imgsz}")
    logger.info(f"Устройство: {args.device}")
    logger.info("=" * 60)
    
    try:
        # Создаем тренер
        trainer = YOLOTrainer(
            dataset_path=args.dataset,
            model_name=args.model,
            project_name=args.project,
            device=args.device
        )
        
        # Подготавливаем датасет
        data_yaml = trainer.prepare_dataset()
        
        if not data_yaml:
            logger.error("Не удалось подготовить датасет")
            return
        
        # Обучаем
        results = trainer.train(
            data_yaml=data_yaml,
            epochs=args.epochs,
            batch_size=args.batch,
            image_size=args.imgsz,
            learning_rate=args.lr,
            patience=args.patience,
            workers=args.workers,
            augment=not args.no_augment
        )
        
        # Валидируем
        if results and trainer.best_model_path:
            trainer.validate(
                model_path=trainer.best_model_path,
                data_yaml=data_yaml
            )
        
        # Экспортируем если нужно
        if args.export and trainer.best_model_path:
            export_path = trainer.export_model(
                model_path=trainer.best_model_path,
                format=args.export,
                image_size=args.imgsz
            )
            logger.success(f"Модель экспортирована: {export_path}")
        
        # Копируем лучшую модель в папку models
        if trainer.best_model_path:
            import shutil
            models_dir = Path("models")
            models_dir.mkdir(exist_ok=True)
            
            dest = models_dir / "r2_best.pt"
            shutil.copy2(trainer.best_model_path, dest)
            logger.success(f"Лучшая модель сохранена в: {dest}")
        
        logger.success("Обучение завершено успешно!")
        
    except KeyboardInterrupt:
        logger.warning("\nОбучение прервано пользователем")
    except Exception as e:
        logger.error(f"Ошибка обучения: {e}")
        import traceback
        traceback.print_exc()
        return 1
    
    return 0


if __name__ == "__main__":
    sys.exit(main())