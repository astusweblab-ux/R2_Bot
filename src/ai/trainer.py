#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Модуль для обучения YOLO модели на датасете R2 Online
Содержит функции подготовки данных, аугментации, обучения и валидации
"""

import os
import sys
import time
import yaml
import torch
import numpy as np
import xml.etree.ElementTree as ET
import json
from pathlib import Path
from typing import Optional, Dict, List, Tuple, Any
from datetime import datetime
import matplotlib.pyplot as plt

from ..utils.logger import Logger
from ..utils.helpers import ensure_dir, timer


class YOLOTrainer:
    """
    Класс для обучения YOLO модели на кастомном датасете
    Поддерживает все современные функции обучения: аугментацию, early stopping, TensorBoard
    """
    
    def __init__(self,
                 dataset_path: str = "data",
                 model_name: str = 'yolov8n.pt',
                 project_name: str = 'r2_bot',
                 device: str = 'auto',
                 seed: int = 42):
        """
        Инициализация тренера
        
        Args:
            dataset_path: Путь к датасету
            model_name: Имя базовой модели
            project_name: Имя проекта для сохранения результатов
            device: Устройство для обучения
            seed: Сид для воспроизводимости
        """
        self.logger = Logger("YOLOTrainer")
        
        # Пути
        self.dataset_path = Path(dataset_path)
        self.project_name = project_name
        self.model_name = model_name
        
        # Создаем папки для результатов
        self.results_dir = Path(f"runs/train/{project_name}_{datetime.now().strftime('%Y%m%d_%H%M%S')}")
        ensure_dir(self.results_dir)
        
        # Устанавливаем устройство
        self.device = self._setup_device(device)
        
        # Устанавливаем сид
        self.seed = seed
        torch.manual_seed(seed)
        np.random.seed(seed)
        
        # Параметры обучения
        self.training_params = {}
        self.best_model_path = None
        self.history = {}
        
        self.logger.info(f"Тренер YOLO инициализирован. Результаты будут сохранены в: {self.results_dir}")
    
    def _setup_device(self, device: str) -> str:
        """Настраивает устройство для обучения"""
        if device == 'auto':
            if torch.cuda.is_available():
                device = 'cuda'
                gpu_name = torch.cuda.get_device_name(0)
                gpu_memory = torch.cuda.get_device_properties(0).total_memory / 1e9
                self.logger.success(f"GPU найден: {gpu_name} ({gpu_memory:.1f} GB)")
                self.logger.info(f"CUDA версия: {torch.version.cuda}")
            else:
                device = 'cpu'
                self.logger.warning("GPU не найден, используется CPU (обучение будет медленным)")
        
        return device
    
    # ============= НОВЫЙ КОД: Конвертация из других форматов =============
    
    def convert_voc_to_yolo(self, voc_dir: str, output_dir: Optional[str] = None):
        """
        Конвертирует аннотации из формата VOC (Pascal VOC) в YOLO формат
        
        Args:
            voc_dir: Папка с VOC аннотациями (XML файлы)
            output_dir: Папка для сохранения YOLO аннотаций
            
        Returns:
            int: Количество сконвертированных файлов
        """
        voc_path = Path(voc_dir)
        
        if output_dir is None:
            output_dir = self.dataset_path / "annotated"
        else:
            output_dir = Path(output_dir)
        
        ensure_dir(output_dir)
        
        # Получаем список классов из classes.txt или создаем
        classes_file = self.dataset_path / "classes.txt"
        if classes_file.exists():
            with open(classes_file, 'r') as f:
                classes = [line.strip() for line in f.readlines()]
        else:
            self.logger.warning("classes.txt не найден, классы будут определены из XML")
            classes = self._extract_classes_from_voc(voc_path)
            
            # Сохраняем классы
            with open(classes_file, 'w') as f:
                for cls in classes:
                    f.write(f"{cls}\n")
        
        class_to_id = {cls: i for i, cls in enumerate(classes)}
        
        converted = 0
        skipped = 0
        
        for xml_file in voc_path.glob("*.xml"):
            try:
                # Парсим XML
                tree = ET.parse(xml_file)
                root = tree.getroot()
                
                # Получаем размер изображения
                size = root.find('size')
                if size is None:
                    skipped += 1
                    continue
                
                width = int(size.find('width').text)
                height = int(size.find('height').text)
                
                # Создаем YAML аннотацию
                yolo_lines = []
                
                for obj in root.findall('object'):
                    name = obj.find('name').text
                    
                    if name not in class_to_id:
                        self.logger.warning(f"Неизвестный класс '{name}' в {xml_file.name}")
                        continue
                    
                    class_id = class_to_id[name]
                    
                    # Получаем bounding box
                    bbox = obj.find('bndbox')
                    xmin = float(bbox.find('xmin').text)
                    ymin = float(bbox.find('ymin').text)
                    xmax = float(bbox.find('xmax').text)
                    ymax = float(bbox.find('ymax').text)
                    
                    # Конвертируем в YOLO формат
                    x_center = (xmin + xmax) / 2 / width
                    y_center = (ymin + ymax) / 2 / height
                    w = (xmax - xmin) / width
                    h = (ymax - ymin) / height
                    
                    yolo_lines.append(f"{class_id} {x_center:.6f} {y_center:.6f} {w:.6f} {h:.6f}")
                
                if yolo_lines:
                    # Сохраняем YOLO файл
                    yolo_file = output_dir / xml_file.with_suffix('.txt').name
                    with open(yolo_file, 'w') as f:
                        f.write('\n'.join(yolo_lines))
                    
                    converted += 1
                    
                    # Копируем соответствующее изображение если есть
                    img_extensions = ['.jpg', '.jpeg', '.png']
                    for ext in img_extensions:
                        img_file = xml_file.with_suffix(ext)
                        if img_file.exists():
                            dest_img = output_dir / img_file.name
                            import shutil
                            shutil.copy2(img_file, dest_img)
                            break
                else:
                    skipped += 1
                
            except Exception as e:
                self.logger.error(f"Ошибка конвертации {xml_file}: {e}")
                skipped += 1
        
        self.logger.info(f"Конвертация VOC завершена: {converted} успешно, {skipped} пропущено")
        return converted
    
    def _extract_classes_from_voc(self, voc_dir: Path) -> List[str]:
        """Извлекает классы из VOC XML файлов"""
        classes = set()
        
        for xml_file in voc_dir.glob("*.xml"):
            try:
                tree = ET.parse(xml_file)
                root = tree.getroot()
                
                for obj in root.findall('object'):
                    name = obj.find('name').text
                    if name:
                        classes.add(name)
                        
            except Exception as e:
                self.logger.error(f"Ошибка чтения {xml_file}: {e}")
        
        return sorted(list(classes))
    
    def convert_coco_to_yolo(self, coco_json: str, output_dir: Optional[str] = None):
        """
        Конвертирует аннотации из формата COCO в YOLO формат
        
        Args:
            coco_json: Путь к JSON файлу COCO
            output_dir: Папка для сохранения YOLO аннотаций
            
        Returns:
            int: Количество сконвертированных изображений
        """
        with open(coco_json, 'r', encoding='utf-8') as f:
            coco_data = json.load(f)
        
        if output_dir is None:
            output_dir = self.dataset_path / "annotated"
        else:
            output_dir = Path(output_dir)
        
        ensure_dir(output_dir)
        
        # Создаем словари для быстрого доступа
        images = {img['id']: img for img in coco_data['images']}
        categories = {cat['id']: cat['name'] for cat in coco_data['categories']}
        
        # Сохраняем классы
        classes = list(categories.values())
        classes_file = self.dataset_path / "classes.txt"
        with open(classes_file, 'w') as f:
            for cls in classes:
                f.write(f"{cls}\n")
        
        class_to_id = {name: i for i, name in enumerate(classes)}
        
        # Группируем аннотации по изображениям
        annotations_by_image = {}
        for ann in coco_data['annotations']:
            image_id = ann['image_id']
            if image_id not in annotations_by_image:
                annotations_by_image[image_id] = []
            annotations_by_image[image_id].append(ann)
        
        converted = 0
        
        for image_id, anns in annotations_by_image.items():
            if image_id not in images:
                continue
            
            img_info = images[image_id]
            width = img_info['width']
            height = img_info['height']
            
            yolo_lines = []
            
            for ann in anns:
                category_id = ann['category_id']
                if category_id not in categories:
                    continue
                
                class_name = categories[category_id]
                class_id = class_to_id[class_name]
                
                # COCO формат: [x, y, width, height] (absolute)
                x, y, w, h = ann['bbox']
                
                # Конвертируем в YOLO формат
                x_center = (x + w / 2) / width
                y_center = (y + h / 2) / height
                norm_w = w / width
                norm_h = h / height
                
                yolo_lines.append(f"{class_id} {x_center:.6f} {y_center:.6f} {norm_w:.6f} {norm_h:.6f}")
            
            if yolo_lines:
                # Сохраняем YOLO файл
                img_filename = Path(img_info['file_name']).name
                txt_filename = img_filename.rsplit('.', 1)[0] + '.txt'
                
                with open(output_dir / txt_filename, 'w') as f:
                    f.write('\n'.join(yolo_lines))
                
                # Копируем изображение если есть
                img_source = Path(coco_json).parent / img_filename
                if img_source.exists():
                    import shutil
                    shutil.copy2(img_source, output_dir / img_filename)
                
                converted += 1
        
        self.logger.info(f"Конвертация COCO завершена: {converted} изображений")
        return converted
    
    # =======================================================================
    
    def prepare_dataset(self,
                        data_yaml: Optional[str] = None,
                        train_split: float = 0.7,
                        val_split: float = 0.2,
                        test_split: float = 0.1) -> str:
        """
        Подготавливает датасет для обучения
        
        Args:
            data_yaml: Путь к YAML файлу с описанием датасета
            train_split: Доля тренировочных данных
            val_split: Доля валидационных данных
            test_split: Доля тестовых данных
            
        Returns:
            str: Путь к созданному YAML файлу
        """
        if data_yaml and Path(data_yaml).exists():
            self.logger.info(f"Используется существующий YAML: {data_yaml}")
            return data_yaml
        
        # Создаем YAML файл
        yaml_path = self.dataset_path / "dataset.yaml"
        
        # Проверяем структуру папок
        train_img_dir = self.dataset_path / "train" / "images"
        val_img_dir = self.dataset_path / "val" / "images"
        test_img_dir = self.dataset_path / "test" / "images"
        
        if not train_img_dir.exists():
            self.logger.error(f"Папка не найдена: {train_img_dir}")
            self.logger.info("Запустите prepare_dataset.py для подготовки данных")
            return None
        
        # Получаем список классов
        class_file = self.dataset_path / "classes.txt"
        if class_file.exists():
            with open(class_file, 'r') as f:
                classes = [line.strip() for line in f.readlines()]
        else:
            # Пробуем определить классы из аннотаций
            classes = self._extract_classes_from_labels()
        
        # Создаем YAML
        data_config = {
            'path': str(self.dataset_path.absolute()),
            'train': 'train/images',
            'val': 'val/images',
            'test': 'test/images' if test_img_dir.exists() else '',
            'nc': len(classes),
            'names': classes
        }
        
        with open(yaml_path, 'w') as f:
            yaml.dump(data_config, f, default_flow_style=False)
        
        self.logger.success(f"YAML файл создан: {yaml_path}")
        self.logger.info(f"Классов: {len(classes)}")
        self.logger.info(f"Train: {len(list(train_img_dir.glob('*.*')))} изображений")
        self.logger.info(f"Val: {len(list(val_img_dir.glob('*.*')))} изображений")
        
        return str(yaml_path)
    
    def _extract_classes_from_labels(self) -> List[str]:
        """
        Извлекает классы из файлов аннотаций
        
        Returns:
            List[str]: Список классов
        """
        classes = set()
        label_dirs = [
            self.dataset_path / "train" / "labels",
            self.dataset_path / "val" / "labels",
            self.dataset_path / "test" / "labels"
        ]
        
        for label_dir in label_dirs:
            if label_dir.exists():
                for label_file in label_dir.glob("*.txt"):
                    with open(label_file, 'r') as f:
                        for line in f:
                            if line.strip():
                                class_id = int(line.strip().split()[0])
                                classes.add(f"class_{class_id}")
        
        return sorted(list(classes))
    
    @timer
    def train(self,
              data_yaml: str,
              epochs: int = 100,
              batch_size: int = 16,
              image_size: int = 640,
              learning_rate: float = 0.01,
              weight_decay: float = 0.0005,
              momentum: float = 0.937,
              optimizer: str = 'auto',
              patience: int = 20,
              save_period: int = 10,
              pretrained: bool = True,
              augment: bool = True,
              workers: int = 8,
              verbose: bool = True) -> Dict[str, Any]:
        """
        Запускает обучение модели
        
        Args:
            data_yaml: Путь к YAML файлу датасета
            epochs: Количество эпох
            batch_size: Размер батча
            image_size: Размер изображения
            learning_rate: Скорость обучения
            weight_decay: Регуляризация
            momentum: Моментум
            optimizer: Оптимизатор
            patience: Терпение для early stopping
            save_period: Период сохранения чекпоинтов
            pretrained: Использовать предобученные веса
            augment: Использовать аугментацию
            workers: Количество рабочих процессов
            verbose: Подробный вывод
            
        Returns:
            Dict: Результаты обучения
        """
        try:
            from ultralytics import YOLO
            
            self.logger.info("=" * 60)
            self.logger.info("ЗАПУСК ОБУЧЕНИЯ YOLO")
            self.logger.info("=" * 60)
            self.logger.info(f"Модель: {self.model_name}")
            self.logger.info(f"Датасет: {data_yaml}")
            self.logger.info(f"Эпохи: {epochs}")
            self.logger.info(f"Батч: {batch_size}")
            self.logger.info(f"Размер: {image_size}")
            self.logger.info(f"Устройство: {self.device}")
            self.logger.info(f"Скорость обучения: {learning_rate}")
            self.logger.info("=" * 60)
            
            # Загружаем модель
            self.logger.info("Загрузка модели...")
            model = YOLO(self.model_name)
            
            # Сохраняем параметры
            self.training_params = {
                'epochs': epochs,
                'batch_size': batch_size,
                'image_size': image_size,
                'learning_rate': learning_rate,
                'weight_decay': weight_decay,
                'momentum': momentum,
                'optimizer': optimizer,
                'pretrained': pretrained,
                'augment': augment,
                'patience': patience
            }
            
            # Запускаем обучение
            start_time = time.time()
            
            results = model.train(
                data=data_yaml,
                epochs=epochs,
                batch=batch_size,
                imgsz=image_size,
                lr0=learning_rate,
                weight_decay=weight_decay,
                momentum=momentum,
                optimizer=optimizer,
                patience=patience,
                save_period=save_period,
                pretrained=pretrained,
                augment=augment,
                workers=workers,
                device=self.device,
                project=str(self.results_dir),
                name='train',
                exist_ok=True,
                verbose=verbose,
                seed=self.seed
            )
            
            training_time = time.time() - start_time
            
            # Сохраняем результаты
            self.best_model_path = self.results_dir / 'train' / 'weights' / 'best.pt'
            
            # Собираем историю обучения
            self.history = {
                'epochs': epochs,
                'training_time': training_time,
                'best_model': str(self.best_model_path),
                'metrics': self._extract_metrics(results)
            }
            
            self.logger.success("=" * 60)
            self.logger.success("ОБУЧЕНИЕ ЗАВЕРШЕНО!")
            self.logger.success(f"Время обучения: {training_time/60:.1f} минут")
            self.logger.success(f"Лучшая модель: {self.best_model_path}")
            self.logger.success("=" * 60)
            
            return self.history
            
        except ImportError as e:
            self.logger.error(f"Ultralytics YOLO не установлена: {e}")
            raise
        except Exception as e:
            self.logger.error(f"Ошибка обучения: {e}")
            raise
    
    def _extract_metrics(self, results) -> Dict[str, float]:
        """
        Извлекает метрики из результатов обучения
        
        Args:
            results: Результаты от YOLO
            
        Returns:
            Dict: Метрики
        """
        metrics = {}
        
        try:
            if hasattr(results, 'results') and hasattr(results.results, 'metrics'):
                # Для новых версий YOLO
                metric_dict = results.results.metrics
                for key, value in metric_dict.items():
                    if isinstance(value, (int, float)):
                        metrics[key] = value
        except:
            pass
        
        return metrics
    
    def resume_training(self,
                        checkpoint_path: str,
                        additional_epochs: int = 50) -> Dict[str, Any]:
        """
        Возобновляет обучение с чекпоинта
        
        Args:
            checkpoint_path: Путь к чекпоинту
            additional_epochs: Дополнительные эпохи
            
        Returns:
            Dict: Результаты обучения
        """
        try:
            from ultralytics import YOLO
            
            self.logger.info(f"Возобновление обучения с чекпоинта: {checkpoint_path}")
            
            # Загружаем модель
            model = YOLO(checkpoint_path)
            
            # Запускаем обучение
            results = model.train(
                resume=True,
                epochs=additional_epochs
            )
            
            self.logger.success("Обучение возобновлено успешно")
            
            return results
            
        except Exception as e:
            self.logger.error(f"Ошибка возобновления обучения: {e}")
            return {}
    
    def validate(self,
                model_path: str,
                data_yaml: str,
                image_size: int = 640,
                batch_size: int = 16) -> Dict[str, float]:
        """
        Валидирует модель на тестовых данных
        
        Args:
            model_path: Путь к модели
            data_yaml: Путь к YAML датасета
            image_size: Размер изображения
            batch_size: Размер батча
            
        Returns:
            Dict: Метрики валидации
        """
        try:
            from ultralytics import YOLO
            
            self.logger.info(f"Валидация модели: {model_path}")
            
            # Загружаем модель
            model = YOLO(model_path)
            
            # Запускаем валидацию
            results = model.val(
                data=data_yaml,
                imgsz=image_size,
                batch=batch_size,
                device=self.device
            )
            
            # Извлекаем метрики
            metrics = {
                'mAP50': results.box.map50,
                'mAP50-95': results.box.map,
                'precision': results.box.mp,
                'recall': results.box.mr,
            }
            
            self.logger.success("=" * 40)
            self.logger.success("РЕЗУЛЬТАТЫ ВАЛИДАЦИИ")
            self.logger.success("=" * 40)
            for key, value in metrics.items():
                self.logger.success(f"{key}: {value:.4f}")
            self.logger.success("=" * 40)
            
            return metrics
            
        except Exception as e:
            self.logger.error(f"Ошибка валидации: {e}")
            return {}
    
    def plot_training_results(self, save_path: Optional[str] = None):
        """
        Строит графики обучения
        
        Args:
            save_path: Путь для сохранения графика
        """
        results_file = self.results_dir / 'train' / 'results.csv'
        
        if not results_file.exists():
            self.logger.warning(f"Файл результатов не найден: {results_file}")
            return
        
        import pandas as pd
        
        # Загружаем результаты
        df = pd.read_csv(results_file)
        
        # Создаем графики
        fig, axes = plt.subplots(2, 3, figsize=(15, 10))
        
        # График потерь
        if 'train/box_loss' in df.columns:
            axes[0, 0].plot(df['train/box_loss'], label='Box Loss')
            axes[0, 0].set_title('Box Loss')
            axes[0, 0].legend()
        
        if 'train/cls_loss' in df.columns:
            axes[0, 1].plot(df['train/cls_loss'], label='Class Loss')
            axes[0, 1].set_title('Class Loss')
            axes[0, 1].legend()
        
        if 'train/dfl_loss' in df.columns:
            axes[0, 2].plot(df['train/dfl_loss'], label='DFL Loss')
            axes[0, 2].set_title('DFL Loss')
            axes[0, 2].legend()
        
        # Графики метрик
        if 'metrics/precision(B)' in df.columns:
            axes[1, 0].plot(df['metrics/precision(B)'], label='Precision')
            axes[1, 0].set_title('Precision')
            axes[1, 0].legend()
        
        if 'metrics/recall(B)' in df.columns:
            axes[1, 1].plot(df['metrics/recall(B)'], label='Recall')
            axes[1, 1].set_title('Recall')
            axes[1, 1].legend()
        
        if 'metrics/mAP50(B)' in df.columns:
            axes[1, 2].plot(df['metrics/mAP50(B)'], label='mAP50')
            axes[1, 2].set_title('mAP50')
            axes[1, 2].legend()
        
        plt.tight_layout()
        
        if save_path:
            plt.savefig(save_path)
            self.logger.info(f"Графики сохранены: {save_path}")
        
        plt.show()
    
    def export_model(self,
                    model_path: str,
                    format: str = 'onnx',
                    image_size: int = 640) -> str:
        """
        Экспортирует модель в другой формат
        
        Args:
            model_path: Путь к модели
            format: Формат экспорта ('onnx', 'torchscript', 'tflite')
            image_size: Размер изображения
            
        Returns:
            str: Путь к экспортированной модели
        """
        try:
            from ultralytics import YOLO
            
            self.logger.info(f"Экспорт модели в формат {format}")
            
            model = YOLO(model_path)
            
            # Экспортируем
            export_path = model.export(format=format, imgsz=image_size)
            
            self.logger.success(f"Модель экспортирована: {export_path}")
            
            return export_path
            
        except Exception as e:
            self.logger.error(f"Ошибка экспорта: {e}")
            return None
    
    def get_model_summary(self, model_path: str) -> Dict[str, Any]:
        """
        Возвращает сводку по модели
        
        Args:
            model_path: Путь к модели
            
        Returns:
            Dict: Сводка модели
        """
        try:
            from ultralytics import YOLO
            
            model = YOLO(model_path)
            
            summary = {
                'model_path': model_path,
                'task': model.task,
                'device': next(model.model.parameters()).device.type,
                'parameters': sum(p.numel() for p in model.model.parameters()),
                'layers': len(list(model.model.modules())),
                'classes': len(model.names) if hasattr(model, 'names') else 0,
            }
            
            return summary
            
        except Exception as e:
            self.logger.error(f"Ошибка получения сводки: {e}")
            return {}


# Функция для быстрого запуска обучения
def train_r2_model(dataset_path: str = "data",
                  model_name: str = 'yolov8n.pt',
                  epochs: int = 100):
    """
    Быстрый запуск обучения модели для R2 Online
    
    Args:
        dataset_path: Путь к датасету
        model_name: Имя модели
        epochs: Количество эпох
    """
    trainer = YOLOTrainer(
        dataset_path=dataset_path,
        model_name=model_name,
        project_name='r2_bot'
    )
    
    # Подготавливаем датасет
    data_yaml = trainer.prepare_dataset()
    
    if not data_yaml:
        print("❌ Ошибка подготовки датасета")
        return
    
    # Обучаем
    results = trainer.train(
        data_yaml=data_yaml,
        epochs=epochs,
        batch_size=16,
        image_size=640,
        patience=20
    )
    
    # Валидируем
    trainer.validate(
        model_path=trainer.best_model_path,
        data_yaml=data_yaml
    )
    
    # Экспортируем
    trainer.export_model(trainer.best_model_path, format='onnx')
    
    return trainer


if __name__ == "__main__":
    # Тестовый запуск
    train_r2_model()