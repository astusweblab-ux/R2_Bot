#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Скрипт для подготовки датасета для обучения YOLO
Собирает сырые скриншоты, помогает в разметке, конвертирует в формат YOLO
"""

import os
import sys
import cv2
import numpy as np
import shutil
import random
from pathlib import Path
from datetime import datetime
from typing import List, Tuple, Dict, Optional
import argparse
import json
import xml.etree.ElementTree as ET

# Добавляем путь к проекту
sys.path.append(str(Path(__file__).parent.parent))

from src.utils.logger import Logger
from src.utils.helpers import ensure_dir, list_files


class DatasetPreparator:
    """
    Класс для подготовки датасета для обучения YOLO
    """
    
    # Классы объектов в R2 Online
    DEFAULT_CLASSES = [
        'player',        # Игрок (свой)
        'enemy',         # Враг (другой игрок)
        'monster',       # Монстр
        'npc',           # NPC
        'item',          # Предмет для лута
        'hp_potion',     # Зелье здоровья
        'mp_potion',     # Зелье маны
        'skill_button',  # Кнопка скила
        'portal',        # Портал
        'chest',         # Сундук
        'resource',      # Ресурс для сбора
        'quest_marker',  # Маркер квеста
        'hp_bar',        # Полоска HP
        'mp_bar',        # Полоска MP
        'exp_bar',       # Полоска опыта
        'minimap',       # Миникарта
        'buff_icon',     # Иконка баффа
        'debuff_icon',   # Иконка дебаффа
    ]
    
    def __init__(self, dataset_path: str = "data"):
        """
        Инициализация подготовщика датасета
        
        Args:
            dataset_path: Путь к папке с датасетом
        """
        self.logger = Logger("DatasetPreparator")
        
        # Основные пути
        self.dataset_path = Path(dataset_path)
        self.raw_path = self.dataset_path / "raw"
        self.annotated_path = self.dataset_path / "annotated"
        
        # Пути для YOLO формата
        self.train_img_path = self.dataset_path / "train" / "images"
        self.train_label_path = self.dataset_path / "train" / "labels"
        self.val_img_path = self.dataset_path / "val" / "images"
        self.val_label_path = self.dataset_path / "val" / "labels"
        self.test_img_path = self.dataset_path / "test" / "images"
        self.test_label_path = self.dataset_path / "test" / "labels"
        
        # Создаем все папки
        self._create_directories()
        
        # Загружаем или создаем файл классов
        self.classes = self._load_or_create_classes()
        
        self.logger.info(f"DatasetPreparator инициализирован. Путь: {self.dataset_path}")
        self.logger.info(f"Классов: {len(self.classes)}")
    
    def _create_directories(self):
        """Создает структуру папок для датасета"""
        dirs = [
            self.raw_path,
            self.annotated_path,
            self.train_img_path,
            self.train_label_path,
            self.val_img_path,
            self.val_label_path,
            self.test_img_path,
            self.test_label_path,
        ]
        
        for dir_path in dirs:
            ensure_dir(dir_path)
        
        self.logger.info("Структура папок создана")
    
    def _load_or_create_classes(self) -> List[str]:
        """
        Загружает или создает файл с классами
        
        Returns:
            List[str]: Список классов
        """
        classes_file = self.dataset_path / "classes.txt"
        
        if classes_file.exists():
            with open(classes_file, 'r', encoding='utf-8') as f:
                classes = [line.strip() for line in f.readlines()]
            self.logger.info(f"Загружено {len(classes)} классов из {classes_file}")
        else:
            classes = self.DEFAULT_CLASSES.copy()
            with open(classes_file, 'w', encoding='utf-8') as f:
                for cls in classes:
                    f.write(f"{cls}\n")
            self.logger.info(f"Создан файл классов с {len(classes)} классами")
        
        return classes
    
    def collect_screenshots(self, source_dir: Optional[str] = None, 
                           move: bool = False, max_files: int = 0):
        """
        Собирает скриншоты из указанной папки или из папки загрузок
        
        Args:
            source_dir: Исходная папка (если None, ищет в Downloads)
            move: Переместить файлы (иначе копировать)
            max_files: Максимальное количество файлов (0 - все)
        """
        if source_dir is None:
            # Ищем в папке Downloads пользователя
            downloads = Path.home() / "Downloads"
            if downloads.exists():
                source_dir = downloads
            else:
                self.logger.error("Не указана исходная папка")
                return
        
        source_path = Path(source_dir)
        if not source_path.exists():
            self.logger.error(f"Папка не найдена: {source_path}")
            return
        
        # Ищем изображения
        image_extensions = ['*.png', '*.jpg', '*.jpeg', '*.bmp', '*.tiff']
        image_files = []
        
        for ext in image_extensions:
            image_files.extend(source_path.glob(ext))
        
        if max_files > 0:
            random.shuffle(image_files)
            image_files = image_files[:max_files]
        
        self.logger.info(f"Найдено {len(image_files)} изображений в {source_path}")
        
        # Копируем или перемещаем
        func = shutil.move if move else shutil.copy2
        copied = 0
        
        for img_file in image_files:
            try:
                # Генерируем уникальное имя
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")[:-3]
                new_name = f"r2_{timestamp}_{img_file.name}"
                dest = self.raw_path / new_name
                
                func(str(img_file), str(dest))
                copied += 1
                
                if copied % 10 == 0:
                    self.logger.info(f"Обработано {copied}/{len(image_files)}")
                    
            except Exception as e:
                self.logger.error(f"Ошибка копирования {img_file}: {e}")
        
        self.logger.success(f"Собрано {copied} скриншотов в {self.raw_path}")
    
    def split_dataset(self, train_ratio: float = 0.7, 
                     val_ratio: float = 0.2, test_ratio: float = 0.1):
        """
        Разделяет датасет на train/val/test
        
        Args:
            train_ratio: Доля тренировочных данных
            val_ratio: Доля валидационных данных
            test_ratio: Доля тестовых данных
        """
        # Проверяем сумму
        if abs(train_ratio + val_ratio + test_ratio - 1.0) > 0.001:
            self.logger.error("Сумма долей должна быть равна 1.0")
            return
        
        # Получаем все размеченные изображения
        annotated_images = list(self.annotated_path.glob("*.png")) + \
                          list(self.annotated_path.glob("*.jpg"))
        
        if not annotated_images:
            self.logger.warning("Нет размеченных изображений. Использую сырые.")
            annotated_images = list(self.raw_path.glob("*.png")) + \
                              list(self.raw_path.glob("*.jpg"))
        
        if not annotated_images:
            self.logger.error("Нет изображений для разделения")
            return
        
        # Перемешиваем
        random.shuffle(annotated_images)
        
        # Вычисляем индексы
        total = len(annotated_images)
        train_idx = int(total * train_ratio)
        val_idx = train_idx + int(total * val_ratio)
        
        train_images = annotated_images[:train_idx]
        val_images = annotated_images[train_idx:val_idx]
        test_images = annotated_images[val_idx:]
        
        self.logger.info(f"Всего изображений: {total}")
        self.logger.info(f"Train: {len(train_images)}")
        self.logger.info(f"Val: {len(val_images)}")
        self.logger.info(f"Test: {len(test_images)}")
        
        # Копируем изображения
        self._copy_images(train_images, self.train_img_path)
        self._copy_images(val_images, self.val_img_path)
        self._copy_images(test_images, self.test_img_path)
        
        # Копируем соответствующие аннотации
        self._copy_labels(train_images, self.train_label_path)
        self._copy_labels(val_images, self.val_label_path)
        self._copy_labels(test_images, self.test_label_path)
        
        self.logger.success("Датасет разделен успешно")
    
    def _copy_images(self, images: List[Path], dest_dir: Path):
        """Копирует изображения в целевую папку"""
        ensure_dir(dest_dir)
        
        for img_path in images:
            dest = dest_dir / img_path.name
            shutil.copy2(img_path, dest)
    
    def _copy_labels(self, images: List[Path], dest_dir: Path):
        """Копирует файлы аннотаций для изображений"""
        ensure_dir(dest_dir)
        
        for img_path in images:
            # Ищем файл аннотации с тем же именем
            label_path = img_path.with_suffix('.txt')
            
            # Проверяем в разных папках
            possible_paths = [
                label_path,
                self.annotated_path / label_path.name,
                self.annotated_path / f"{img_path.stem}.txt"
            ]
            
            for path in possible_paths:
                if path.exists():
                    dest = dest_dir / path.name
                    shutil.copy2(path, dest)
                    break
    
    def create_yaml_config(self) -> str:
        """
        Создает YAML конфиг для YOLO
        
        Returns:
            str: Путь к созданному YAML файлу
        """
        yaml_path = self.dataset_path / "dataset.yaml"
        
        # Создаем словарь с конфигурацией
        config = {
            'path': str(self.dataset_path.absolute()),
            'train': 'train/images',
            'val': 'val/images',
            'test': 'test/images' if any(self.test_img_path.glob("*.*")) else '',
            'nc': len(self.classes),
            'names': self.classes
        }
        
        # Сохраняем в YAML
        import yaml
        with open(yaml_path, 'w', encoding='utf-8') as f:
            yaml.dump(config, f, default_flow_style=False, allow_unicode=True)
        
        self.logger.success(f"YAML конфиг создан: {yaml_path}")
        
        # Показываем содержимое
        self.logger.info("=" * 40)
        self.logger.info("СОДЕРЖИМОЕ YAML:")
        self.logger.info("=" * 40)
        for key, value in config.items():
            self.logger.info(f"{key}: {value}")
        self.logger.info("=" * 40)
        
        return str(yaml_path)
    
    def create_annotation_guide(self):
        """Создает инструкцию по разметке данных"""
        guide_path = self.dataset_path / "ANNOTATION_GUIDE.txt"
        
        guide_content = f"""
=========================================================
        ИНСТРУКЦИЯ ПО РАЗМЕТКЕ ДАННЫХ ДЛЯ YOLO
=========================================================

1. УСТАНОВКА LABELIMG
---------------------
pip install labelImg

Или скачайте с: https://github.com/tzutalin/labelImg

2. ЗАПУСК РАЗМЕТКИ
------------------
labelImg

3. НАСТРОЙКИ В LABELIMG
----------------------
- Open Dir: {self.raw_path}
- Change Save Dir: {self.annotated_path}
- View -> Auto Saving mode (включить)
- View -> Display Labels (включить)
- Format: YOLO

4. КЛАССЫ ДЛЯ РАЗМЕТКИ
----------------------
{chr(10).join([f'   {i}: {name}' for i, name in enumerate(self.classes)])}

5. ГОРЯЧИЕ КЛАВИШИ
------------------
w - создать рамку
d - следующий файл
a - предыдущий файл
ctrl+s - сохранить
space - отметить как завершенный
del - удалить выделенную рамку
ctrl+z - отменить

6. ПРАВИЛА РАЗМЕТКИ
-------------------
✓ Рамка должна плотно облегать объект
✓ Не размечайте частично видимые объекты (<50%)
✓ Размечайте ВСЕ объекты на изображении
✓ Для перекрывающихся объектов - размечайте оба
✓ Используйте осмысленные имена классов

7. КОЛИЧЕСТВО ДАННЫХ
-------------------
Минимум для старта: 500-1000 изображений
Хорошо: 1500-2000 изображений
Профессионально: 5000+ изображений

8. РАЗНООБРАЗИЕ ДАННЫХ
---------------------
- Разные локации
- Разное время суток
- Разные ракурсы
- Разрежение (кадры без объектов)
- Разные размеры объектов
- Перекрытия объектов

9. ПРОВЕРКА КАЧЕСТВА
-------------------
После разметки проверьте:
- Все ли файлы размечены
- Нет ли пропущенных объектов
- Корректность классов
- Отсутствие мусорных рамок

10. КОНВЕРТАЦИЯ В YOLO ФОРМАТ
----------------------------
После разметки запустите:
python scripts/prepare_dataset.py --split

Это создаст train/val/test разделение.

=========================================================
        УДАЧНОЙ РАЗМЕТКИ!
=========================================================
"""
        
        with open(guide_path, 'w', encoding='utf-8') as f:
            f.write(guide_content)
        
        self.logger.success(f"Инструкция создана: {guide_path}")
    
    def verify_dataset(self) -> Dict:
        """
        Проверяет целостность датасета
        
        Returns:
            Dict: Статистика датасета
        """
        stats = {
            'raw': len(list(self.raw_path.glob("*.*"))),
            'annotated': len(list(self.annotated_path.glob("*.*"))),
            'train_images': len(list(self.train_img_path.glob("*.*"))),
            'train_labels': len(list(self.train_label_path.glob("*.txt"))),
            'val_images': len(list(self.val_img_path.glob("*.*"))),
            'val_labels': len(list(self.val_label_path.glob("*.txt"))),
            'test_images': len(list(self.test_img_path.glob("*.*"))),
            'test_labels': len(list(self.test_label_path.glob("*.txt"))),
        }
        
        # Проверяем соответствие изображений и аннотаций
        stats['train_match'] = stats['train_images'] == stats['train_labels']
        stats['val_match'] = stats['val_images'] == stats['val_labels']
        stats['test_match'] = stats['test_images'] == stats['test_labels']
        
        self.logger.info("=" * 40)
        self.logger.info("СТАТИСТИКА ДАТАСЕТА")
        self.logger.info("=" * 40)
        for key, value in stats.items():
            self.logger.info(f"{key}: {value}")
        self.logger.info("=" * 40)
        
        return stats
    
    def convert_voc_to_yolo(self, voc_dir: str, output_dir: Optional[str] = None) -> int:
        """
        Конвертирует аннотации из формата VOC (Pascal VOC) в YOLO формат
        
        Args:
            voc_dir: Папка с VOC аннотациями (XML файлы)
            output_dir: Папка для сохранения YOLO аннотаций
            
        Returns:
            int: Количество сконвертированных файлов
        """
        voc_path = Path(voc_dir)
        if not voc_path.exists():
            self.logger.error(f"VOC папка не найдена: {voc_path}")
            return 0
        
        if output_dir is None:
            output_dir = self.annotated_path
        else:
            output_dir = Path(output_dir)
        ensure_dir(output_dir)
        
        classes = self.classes.copy()
        class_to_id = {cls: i for i, cls in enumerate(classes)}
        
        converted = 0
        skipped = 0
        
        for xml_file in voc_path.glob("*.xml"):
            try:
                tree = ET.parse(xml_file)
                root = tree.getroot()
                
                size = root.find('size')
                if size is None:
                    skipped += 1
                    continue
                
                width = int(size.find('width').text)
                height = int(size.find('height').text)
                
                yolo_lines = []
                for obj in root.findall('object'):
                    name = obj.find('name').text.strip()
                    
                    if name not in class_to_id:
                        class_to_id[name] = len(classes)
                        classes.append(name)
                    
                    class_id = class_to_id[name]
                    
                    bbox = obj.find('bndbox')
                    xmin = float(bbox.find('xmin').text)
                    ymin = float(bbox.find('ymin').text)
                    xmax = float(bbox.find('xmax').text)
                    ymax = float(bbox.find('ymax').text)
                    
                    x_center = (xmin + xmax) / 2 / width
                    y_center = (ymin + ymax) / 2 / height
                    w = (xmax - xmin) / width
                    h = (ymax - ymin) / height
                    
                    yolo_lines.append(f"{class_id} {x_center:.6f} {y_center:.6f} {w:.6f} {h:.6f}")
                
                if yolo_lines:
                    yolo_file = output_dir / xml_file.with_suffix('.txt').name
                    with open(yolo_file, 'w', encoding='utf-8') as f:
                        f.write('\n'.join(yolo_lines))
                    
                    # Копируем соответствующее изображение
                    img_name = root.findtext('filename')
                    candidates = []
                    if img_name:
                        candidates.append(voc_path / img_name)
                    candidates.extend([
                        xml_file.with_suffix('.jpg'),
                        xml_file.with_suffix('.jpeg'),
                        xml_file.with_suffix('.png'),
                    ])
                    
                    for img_path in candidates:
                        if img_path and img_path.exists():
                            shutil.copy2(img_path, output_dir / img_path.name)
                            break
                    
                    converted += 1
                else:
                    skipped += 1
                
            except Exception as e:
                self.logger.error(f"Ошибка конвертации {xml_file}: {e}")
                skipped += 1
        
        # Обновляем classes.txt если появились новые классы
        if classes != self.classes:
            self.classes = classes
            classes_file = self.dataset_path / "classes.txt"
            with open(classes_file, 'w', encoding='utf-8') as f:
                for cls in classes:
                    f.write(f"{cls}\n")
        
        self.logger.info(f"Конвертация VOC завершена: {converted} успешно, {skipped} пропущено")
        return converted
    
    def convert_coco_to_yolo(self, coco_json: str, output_dir: Optional[str] = None) -> int:
        """
        Конвертирует аннотации из формата COCO в YOLO формат
        
        Args:
            coco_json: Путь к JSON файлу COCO
            output_dir: Папка для сохранения YOLO аннотаций
            
        Returns:
            int: Количество сконвертированных изображений
        """
        coco_path = Path(coco_json)
        if not coco_path.exists():
            self.logger.error(f"COCO файл не найден: {coco_path}")
            return 0
        
        with open(coco_path, 'r', encoding='utf-8') as f:
            coco_data = json.load(f)
        
        if output_dir is None:
            output_dir = self.annotated_path
        else:
            output_dir = Path(output_dir)
        ensure_dir(output_dir)
        
        # Категории в стабильном порядке
        categories = sorted(coco_data.get('categories', []), key=lambda c: c['id'])
        category_id_to_name = {c['id']: c['name'] for c in categories}
        
        classes = self.classes.copy()
        class_to_id = {cls: i for i, cls in enumerate(classes)}
        
        for cat in categories:
            name = cat['name']
            if name not in class_to_id:
                class_to_id[name] = len(classes)
                classes.append(name)
        
        # Обновляем classes.txt если появились новые классы
        if classes != self.classes:
            self.classes = classes
            classes_file = self.dataset_path / "classes.txt"
            with open(classes_file, 'w', encoding='utf-8') as f:
                for cls in classes:
                    f.write(f"{cls}\n")
        
        images = {img['id']: img for img in coco_data.get('images', [])}
        
        annotations_by_image = {}
        for ann in coco_data.get('annotations', []):
            image_id = ann['image_id']
            annotations_by_image.setdefault(image_id, []).append(ann)
        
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
                if category_id not in category_id_to_name:
                    continue
                
                class_name = category_id_to_name[category_id]
                class_id = class_to_id[class_name]
                
                x, y, w, h = ann['bbox']
                
                x_center = (x + w / 2) / width
                y_center = (y + h / 2) / height
                norm_w = w / width
                norm_h = h / height
                
                yolo_lines.append(f"{class_id} {x_center:.6f} {y_center:.6f} {norm_w:.6f} {norm_h:.6f}")
            
            if yolo_lines:
                img_filename = Path(img_info['file_name']).name
                txt_filename = img_filename.rsplit('.', 1)[0] + '.txt'
                
                with open(output_dir / txt_filename, 'w', encoding='utf-8') as f:
                    f.write('\n'.join(yolo_lines))
                
                # Копируем изображение если оно рядом с JSON
                img_source = coco_path.parent / img_filename
                if img_source.exists():
                    shutil.copy2(img_source, output_dir / img_filename)
                
                converted += 1
        
        self.logger.info(f"Конвертация COCO завершена: {converted} изображений")
        return converted
    
    def convert_to_yolo_format(self, voc_dir: Optional[str] = None,
                               coco_json: Optional[str] = None,
                               output_dir: Optional[str] = None):
        """
        Конвертирует аннотации в формат YOLO если они в другом формате
        """
        if not voc_dir and not coco_json:
            self.logger.warning("Не указаны источники для конвертации (VOC/COCO)")
            return
        
        if voc_dir:
            self.convert_voc_to_yolo(voc_dir, output_dir=output_dir)
        if coco_json:
            self.convert_coco_to_yolo(coco_json, output_dir=output_dir)
    
    def augment_dataset(self, augment_factor: int = 2):
        """
        Аугментирует датасет для увеличения количества данных
        
        Args:
            augment_factor: Коэффициент аугментации
        """
        self.logger.info(f"Аугментация датасета с фактором {augment_factor}")
        
        try:
            import albumentations as A
            from albumentations import DualTransform
        except ImportError:
            self.logger.error("Установите albumentations: pip install albumentations")
            return
        
        # Определяем пайплайн аугментации
        transform = A.Compose([
            A.RandomBrightnessContrast(p=0.5),
            A.HueSaturationValue(p=0.5),
            A.RGBShift(p=0.3),
            A.RandomGamma(p=0.3),
            A.GaussNoise(p=0.2),
            A.Blur(blur_limit=3, p=0.2),
            A.CLAHE(p=0.2),
        ], bbox_params=A.BboxParams(format='yolo'))
        
        # Получаем все изображения из train
        train_images = list(self.train_img_path.glob("*.*"))
        
        for img_path in train_images:
            # Загружаем изображение
            image = cv2.imread(str(img_path))
            image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
            
            # Загружаем аннотации
            label_path = self.train_label_path / img_path.with_suffix('.txt').name
            if not label_path.exists():
                continue
            
            with open(label_path, 'r') as f:
                bboxes = []
                labels = []
                for line in f:
                    parts = line.strip().split()
                    if len(parts) >= 5:
                        class_id = int(parts[0])
                        bbox = [float(x) for x in parts[1:5]]
                        bboxes.append(bbox)
                        labels.append(class_id)
            
            if not bboxes:
                continue
            
            # Создаем аугментированные версии
            for i in range(augment_factor):
                try:
                    augmented = transform(image=image, bboxes=bboxes, labels=labels)
                    
                    # Сохраняем аугментированное изображение
                    aug_img = cv2.cvtColor(augmented['image'], cv2.COLOR_RGB2BGR)
                    aug_name = f"{img_path.stem}_aug_{i}{img_path.suffix}"
                    aug_img_path = self.train_img_path / aug_name
                    cv2.imwrite(str(aug_img_path), aug_img)
                    
                    # Сохраняем аннотации
                    aug_label_path = self.train_label_path / f"{img_path.stem}_aug_{i}.txt"
                    with open(aug_label_path, 'w') as f:
                        for bbox, label in zip(augmented['bboxes'], augmented['labels']):
                            f.write(f"{label} {' '.join([str(x) for x in bbox])}\n")
                    
                except Exception as e:
                    self.logger.error(f"Ошибка аугментации {img_path}: {e}")
        
        self.logger.success(f"Аугментация завершена, создано версий: {augment_factor}")


def main():
    """Главная функция"""
    parser = argparse.ArgumentParser(description='Подготовка датасета для YOLO')
    parser.add_argument('--collect', type=str, help='Собрать скриншоты из папки')
    parser.add_argument('--move', action='store_true', help='Переместить файлы (иначе копировать)')
    parser.add_argument('--max', type=int, default=0, help='Максимальное количество файлов')
    parser.add_argument('--split', action='store_true', help='Разделить датасет')
    parser.add_argument('--guide', action='store_true', help='Создать инструкцию по разметке')
    parser.add_argument('--yaml', action='store_true', help='Создать YAML конфиг')
    parser.add_argument('--verify', action='store_true', help='Проверить датасет')
    parser.add_argument('--augment', type=int, help='Аугментировать датасет (фактор)')
    parser.add_argument('--convert-voc', type=str, help='Конвертировать VOC (папка с XML)')
    parser.add_argument('--convert-coco', type=str, help='Конвертировать COCO (JSON файл)')
    parser.add_argument('--convert-out', type=str, help='Папка для конвертированных файлов')
    parser.add_argument('--dataset', type=str, default='data', help='Путь к датасету')
    
    args = parser.parse_args()
    
    # Создаем подготовщик
    prep = DatasetPreparator(args.dataset)
    
    if args.collect:
        prep.collect_screenshots(args.collect, args.move, args.max)
    
    if args.split:
        prep.split_dataset()
    
    if args.guide:
        prep.create_annotation_guide()
    
    if args.yaml:
        prep.create_yaml_config()
    
    if args.verify:
        prep.verify_dataset()
    
    if args.augment:
        prep.augment_dataset(args.augment)

    if args.convert_voc or args.convert_coco:
        prep.convert_to_yolo_format(
            voc_dir=args.convert_voc,
            coco_json=args.convert_coco,
            output_dir=args.convert_out
        )
    
    # Если нет аргументов, показываем меню
    if len(sys.argv) == 1:
        print("\n" + "=" * 50)
        print("ПОДГОТОВКА ДАТАСЕТА ДЛЯ YOLO")
        print("=" * 50)
        print("\nДоступные команды:")
        print("  --collect ПАПКА  - собрать скриншоты из папки")
        print("  --move           - переместить (иначе копировать)")
        print("  --max ЧИСЛО      - максимальное количество файлов")
        print("  --split          - разделить на train/val/test")
        print("  --guide          - создать инструкцию по разметке")
        print("  --yaml           - создать YAML конфиг")
        print("  --verify         - проверить датасет")
        print("  --augment ЧИСЛО  - аугментировать датасет")
        print("  --convert-voc ПАПКА  - конвертировать VOC (XML)")
        print("  --convert-coco JSON  - конвертировать COCO (JSON)")
        print("  --convert-out ПАПКА  - выход для конвертации")
        print("  --dataset ПУТЬ   - путь к датасету (по умолчанию data)")
        print("\nПримеры:")
        print("  python scripts/prepare_dataset.py --collect ~/Downloads --move")
        print("  python scripts/prepare_dataset.py --split --yaml")
        print("  python scripts/prepare_dataset.py --verify")
        print("=" * 50)


if __name__ == "__main__":
    main()
