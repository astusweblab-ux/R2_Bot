#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Главный файл AI бота для R2 Online с использованием нейросети YOLO
"""

import os
import sys
import time
import argparse
import csv
from pathlib import Path

# Добавляем путь к проекту
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from src.utils.logger import Logger
from src.utils.config_loader import ConfigLoader, R2_BOT_SCHEMA
from src.vision.screen_capture import ScreenCapture
from src.vision.image_processor import ImageProcessor
from src.ai.detector import YOLODetector
from src.control.game_controller import GameController
from src.decision.fsm import BotFSM
from src.decision.strategy import StrategyManager
from src.utils.helpers import History
from src.memory.reader import MemoryReader

class R2AIBot:
    """
    Главный класс AI бота для R2 Online
    Использует нейросеть YOLO для распознавания объектов
    """
    
    def __init__(self, config_path="config/settings.py"):
        """
        Инициализация бота
        
        Args:
            config_path: путь к файлу конфигурации
        """
        # Загружаем конфигурацию
        self.config_loader = ConfigLoader()
        self.config_loader.set_schema(R2_BOT_SCHEMA)
        self.config = self.config_loader.load_config(config_path)
        self.config_loader.validate(self.config)
        
        # Инициализируем логгер
        self.logger = Logger(
            "R2AIBot", 
            log_to_file=self.config.get('log_to_file', True),
            log_file=self.config.get('log_file', "logs/bot.log")
        )
        
        self.logger.info("=" * 60)
        self.logger.info("ЗАПУСК R2 ONLINE AI БОТА (НЕЙРОСЕТЬ YOLO)")
        self.logger.info("=" * 60)
        
        # Проверяем наличие CUDA
        self._check_cuda()
        
        # Инициализируем все компоненты
        self._init_components()

        # Управление работой
        self.running = True
        self.paused = False
        self.last_action_time = 0
        self.observation_mode = self.config.get('observation_mode', False)
        self.last_buff_time = 0
        self.memory_reader = None

        # Горячие клавиши
        self._setup_hotkeys()

        # Контроль фокуса окна
        self._last_focus_check = 0
        self._focus_lost_logged = False

        # Метрики производительности
        self.loop_times = History(max_size=120)
        self.capture_times = History(max_size=120)
        self.process_times = History(max_size=120)
        self.detect_times = History(max_size=120)
        self.hp_history = History(max_size=5)
        self.last_stats_time = time.time()

        # Счетчики за интервал
        self._interval_start = time.time()
        self._interval_actions = {}
        self._interval_errors = 0
        self._low_fps_start = None

        # Метрики в файл
        self.metrics_log = None
        self.metrics_csv = None
        self.metrics_writer = None
        self._init_metrics_logging()
        
    def _check_cuda(self):
        """Проверяет наличие CUDA для ускорения нейросети"""
        try:
            import torch
            if torch.cuda.is_available():
                self.logger.success(f"✓ CUDA доступна: {torch.cuda.get_device_name(0)}")
                self.logger.info(f"  CUDA версия: {torch.version.cuda}")
                self.device = 'cuda'
            else:
                self.logger.warning("⚠ CUDA не найдена, будет использован CPU")
                self.logger.warning("  Обучение будет медленным!")
                self.device = 'cpu'
        except ImportError:
            self.logger.warning("⚠ PyTorch не установлен")
            self.device = 'cpu'
    
    def _init_components(self):
        """Инициализирует все компоненты бота"""
        
        # 1. Захват экрана
        self.logger.info("Инициализация захвата экрана...")
        self.screen_capture = ScreenCapture(
            region=self.config.get('game_region'),
            fps=self.config.get('capture_fps', 30),
            save_screenshots=self.config.get('save_screenshots', False),
            monitor=self.config.get('monitor', 1),
            target_window_title=self.config.get('target_window_title')
        )
        
        # 2. Обработчик изображений
        self.logger.info("Инициализация обработчика изображений...")
        self.image_processor = ImageProcessor()
        
        # 3. Нейросеть YOLO для детекции
        self.logger.info("Загрузка нейросети YOLO...")
        model_path = self.config.get('model_path', 'models/r2_bot_model.pt')
        self.detector = YOLODetector(
            model_path=model_path,
            confidence_threshold=self.config.get('confidence_threshold', 0.5),
            iou_threshold=self.config.get('iou_threshold', 0.45),
            device=self.device,
            classes=self.config.get('classes', None)
        )
        
        # 4. Контроллер игры
        self.logger.info("Инициализация контроллера...")
        self.controller = GameController(
            key_bindings=self.config.get('key_bindings', {}),
            mouse_speed=self.config.get('mouse_speed', 0.5),
            human_like=self.config.get('human_like', True),
            skill_keys=self.config.get('skill_keys'),
            skill_row_modifiers=self.config.get('skill_row_modifiers')
        )
        
        # 5. Менеджер стратегий
        self.logger.info("Инициализация стратегий...")
        self.strategy_manager = StrategyManager(self.config)
        
        # 6. Конечный автомат
        self.logger.info("Инициализация FSM...")
        self.fsm = BotFSM(
            config=self.config,
            controller=self.controller,
            strategy_manager=self.strategy_manager
        )

        # 7. Чтение памяти (опционально)
        if self.config.get('memory_reader_enabled', False):
            self.logger.info("Инициализация чтения памяти...")
            try:
                self.memory_reader = MemoryReader(
                    addresses=self.config.get('memory_addresses', {}),
                    process_names=self.config.get('memory_process_names', None)
                )
            except Exception as e:
                self.logger.warning(f"MemoryReader недоступен: {e}")
                self.memory_reader = None
        
        self.logger.success("✓ Все компоненты успешно инициализированы")
        self.logger.info("=" * 60)

    def _setup_hotkeys(self):
        """Настройка горячих клавиш (пауза/стоп/скрин/запись)"""
        if not self.config.get('enable_hotkeys', True):
            return
        try:
            import keyboard
        except Exception as e:
            self.logger.warning(f"Горячие клавиши недоступны: {e}")
            return

        hotkeys = self.config.get('hotkeys', {})

        if hotkeys.get('pause'):
            keyboard.add_hotkey(hotkeys['pause'], self.toggle_pause)
            self.logger.info(f"Hotkey pause: {hotkeys['pause']}")
        if hotkeys.get('stop'):
            keyboard.add_hotkey(hotkeys['stop'], self.request_stop)
            self.logger.info(f"Hotkey stop: {hotkeys['stop']}")
        if hotkeys.get('screenshot'):
            keyboard.add_hotkey(hotkeys['screenshot'], self.save_debug_screenshot)
            self.logger.info(f"Hotkey screenshot: {hotkeys['screenshot']}")
        if hotkeys.get('record_toggle'):
            keyboard.add_hotkey(hotkeys['record_toggle'], self.toggle_recording)
            self.logger.info(f"Hotkey record: {hotkeys['record_toggle']}")

    def _init_metrics_logging(self):
        """Инициализация логирования метрик в файл и CSV"""
        if not self.config.get('enable_metrics_logging', True):
            return
        try:
            log_path = Path(self.config.get('metrics_log_file', 'logs/metrics.log'))
            csv_path = Path(self.config.get('metrics_csv_file', 'logs/metrics.csv'))
            log_path.parent.mkdir(exist_ok=True)
            csv_path.parent.mkdir(exist_ok=True)

            self.metrics_log = open(log_path, 'a', encoding='utf-8')
            new_csv = not csv_path.exists()
            self.metrics_csv = open(csv_path, 'a', encoding='utf-8', newline='')
            self.metrics_writer = csv.writer(self.metrics_csv)
            if new_csv:
                self.metrics_writer.writerow([
                    'timestamp',
                    'state',
                    'mode',
                    'fps',
                    'loop_ms',
                    'capture_ms',
                    'detect_ms',
                    'process_ms',
                    'detections'
                ])
                self.metrics_csv.flush()
        except Exception as e:
            self.logger.warning(f"Не удалось инициализировать лог метрик: {e}")
    
    def _process_frame(self, frame):
        """
        Обрабатывает один кадр
        
        Args:
            frame: изображение с экрана
            
        Returns:
            dict: результаты обработки
        """
        if frame is None:
            return None
        
        # Предобработка изображения
        vision_cfg = self.config.get('vision', {})
        processed = self.image_processor.preprocess(
            frame,
            target_size=vision_cfg.get('input_size'),
            normalize=vision_cfg.get('normalize', True),
            enhance=vision_cfg.get('enhance', False)
        )
        
        # Детекция объектов нейросетью
        detect_start = time.time()
        detections = self.detector.detect(processed)
        detect_end = time.time()
        self.detect_times.add(detect_end - detect_start)
        
        # Поиск HP бара
        hp_percent = self.image_processor.find_hp_bar(frame)
        if hp_percent is not None:
            self.hp_history.add(hp_percent)
            hp_smoothed = self.hp_history.average()
        else:
            hp_smoothed = None
        
        # Обогащаем детекции информацией
        now = time.time()
        buff_cfg = self.config.get('buff', {})
        buff_duration = buff_cfg.get('duration', 300)
        buff_cooldown = buff_cfg.get('cooldown', 30)
        buffs_active = (now - self.last_buff_time) < buff_duration if self.last_buff_time else False
        buffs_ready = (now - self.last_buff_time) >= buff_cooldown if self.last_buff_time else True

        # Дополняем состоянием из памяти (если доступно)
        mem_state = None
        if self.memory_reader and self.memory_reader.connected:
            try:
                mem_state = self.memory_reader.read_all()
            except Exception:
                mem_state = None

        # Предпочитаем HP из памяти, если он доступен
        mem_hp = mem_state.get('hp') if mem_state else None

        game_state = {
            'detections': detections,
            'hp': mem_hp if mem_hp is not None and mem_hp > 0 else (hp_smoothed if hp_smoothed is not None else 100),
            'mp': mem_state.get('mp') if mem_state else None,
            'x': mem_state.get('x') if mem_state else None,
            'y': mem_state.get('y') if mem_state else None,
            'z': mem_state.get('z') if mem_state else None,
            'buffs_active': buffs_active,
            'buffs_ready': buffs_ready,
            'navigation': self.config.get('navigation', {}),
            'frame': frame,
            'timestamp': now
        }
        
        # Принимаем решение
        action = self.fsm.decide(game_state)

        # Выполняем действие с ограничением по частоте
        if action and not self.paused and not self.observation_mode:
            now = time.time()
            if now - self.last_action_time >= self.config.get('action_interval', 0.2):
                try:
                    action.execute()
                    self._interval_actions[action.name] = self._interval_actions.get(action.name, 0) + 1
                    if action.name == "Баффы":
                        self.last_buff_time = now
                except Exception as e:
                    self.logger.error(f"Ошибка выполнения действия {action.name}: {e}")
                    self._interval_errors += 1
                finally:
                    self.last_action_time = now
        
        return {
            'detections': detections,
            'action': action.name if action else None,
            'hp': hp_percent
        }

    def _is_game_window_focused(self) -> bool:
        """Проверяет, находится ли окно игры в фокусе"""
        title = self.config.get('target_window_title')
        if not title:
            return True
        try:
            import pygetwindow as gw
            active = gw.getActiveWindow()
            if not active or not active.title:
                return False
            return title.lower() in active.title.lower()
        except Exception as e:
            self.logger.warning(f"Не удалось проверить активное окно: {e}")
            return True

    def toggle_pause(self):
        """Переключает паузу"""
        self.paused = not self.paused
        if self.paused:
            self.fsm.pause()
            self.logger.warning("Пауза включена")
        else:
            self.fsm.resume()
            self.logger.info("Пауза выключена")

    def request_stop(self):
        """Запрашивает остановку"""
        self.running = False
        self.logger.warning("Запрошена остановка бота")

    def save_debug_screenshot(self):
        """Сохраняет текущий кадр в data/raw"""
        try:
            if self.screen_capture.last_frame is not None:
                self.screen_capture.save_screenshot(self.screen_capture.last_frame)
                self.logger.info("Скриншот сохранен по hotkey")
        except Exception as e:
            self.logger.error(f"Не удалось сохранить скриншот: {e}")

    def toggle_recording(self):
        """Включает/выключает запись видео"""
        try:
            if self.screen_capture.is_recording():
                self.screen_capture.stop_recording()
            else:
                self.screen_capture.start_recording()
        except Exception as e:
            self.logger.error(f"Ошибка управления записью: {e}")
    
    def run(self):
        """Запускает основной цикл бота"""
        self.logger.info("🚀 Запуск основного цикла...")
        self.logger.info("Для остановки нажмите Ctrl+C")
        
        frame_count = 0
        fps_counter = 0
        fps_time = time.time()
        stats = {'detections': 0, 'actions': {}}
        
        try:
            while self.running:
                loop_start = time.time()

                # Проверяем фокус окна игры (не чаще 2 раз в сек)
                now = time.time()
                if now - self._last_focus_check > 0.5:
                    self._last_focus_check = now
                    if self.config.get('pause_on_focus_lost', True):
                        if not self._is_game_window_focused():
                            if not self.paused:
                                self.paused = True
                                self.fsm.pause()
                                if not self._focus_lost_logged:
                                    self.logger.warning("Окно игры не в фокусе. Автопауза.")
                                    self._focus_lost_logged = True
                        else:
                            if self._focus_lost_logged:
                                self.logger.info("Окно игры в фокусе. Автовозобновление.")
                            self._focus_lost_logged = False
                            if self.paused:
                                self.paused = False
                                self.fsm.resume()

                # Захватываем кадр
                capture_start = time.time()
                frame = self.screen_capture.capture()
                capture_end = time.time()
                self.capture_times.add(capture_end - capture_start)
                
                if frame is None:
                    time.sleep(0.01)
                    continue
                
                # Обрабатываем кадр
                process_start = time.time()
                result = self._process_frame(frame)
                process_end = time.time()
                self.process_times.add(process_end - process_start)
                
                if result:
                    frame_count += 1
                    fps_counter += 1
                    stats['detections'] = len(result.get('detections', []))
                    
                    # Считаем FPS
                    if time.time() - fps_time >= 1.0:
                        self.logger.debug(f"FPS: {fps_counter} | Детекций: {stats['detections']}")
                        fps_counter = 0
                        fps_time = time.time()

                    # Сохраняем скриншоты для обучения если нужно
                    if self.config.get('save_training_data', False) and frame_count % 100 == 0:
                        self.screen_capture.save_screenshot(frame, f"frame_{frame_count}")
                
                # Небольшая задержка для контроля FPS
                time.sleep(1.0 / self.config.get('target_fps', 10))

                loop_end = time.time()
                self.loop_times.add(loop_end - loop_start)

                # Периодический вывод метрик
                if loop_end - self.last_stats_time >= 1.0:
                    self.last_stats_time = loop_end
                    loop_ms = self.loop_times.average() * 1000
                    cap_ms = self.capture_times.average() * 1000
                    proc_ms = self.process_times.average() * 1000
                    det_ms = self.detect_times.average() * 1000
                    state = self.fsm.get_current_state() if self.fsm else "unknown"
                    if self.observation_mode:
                        pause_flag = "OBSERVE"
                    else:
                        pause_flag = "PAUSED" if self.paused else "RUN"
                    loop_fps = 1000.0 / loop_ms if loop_ms > 0 else 0.0
                    self.logger.info(
                        f"State: {state} | Mode: {pause_flag} | "
                        f"Loop: {loop_ms:.1f}ms | Capture: {cap_ms:.1f}ms | "
                        f"Detect: {det_ms:.1f}ms | Process: {proc_ms:.1f}ms"
                    )

                    # Лог метрик в файл/CSV
                    if self.metrics_log or self.metrics_csv:
                        ts = time.strftime('%Y-%m-%d %H:%M:%S')
                        detections_count = stats.get('detections', 0)
                        if self.metrics_log:
                            self.metrics_log.write(
                                f"[{ts}] state={state} mode={pause_flag} "
                                f"fps={loop_fps:.1f} loop_ms={loop_ms:.1f} "
                                f"capture_ms={cap_ms:.1f} detect_ms={det_ms:.1f} "
                                f"process_ms={proc_ms:.1f} detections={detections_count}\n"
                            )
                            self.metrics_log.flush()
                        if self.metrics_csv:
                            self.metrics_writer.writerow([
                                ts,
                                state,
                                pause_flag,
                                f"{loop_fps:.1f}",
                                f"{loop_ms:.1f}",
                                f"{cap_ms:.1f}",
                                f"{det_ms:.1f}",
                                f"{proc_ms:.1f}",
                                detections_count
                            ])
                            self.metrics_csv.flush()

                # Минутная сводка действий/ошибок
                if loop_end - self._interval_start >= 60.0:
                    top_actions = sorted(
                        self._interval_actions.items(),
                        key=lambda x: x[1],
                        reverse=True
                    )[:5]
                    actions_str = ", ".join([f"{k}:{v}" for k, v in top_actions]) or "none"
                    self.logger.info(
                        f"Actions/min: {actions_str} | Errors/min: {self._interval_errors}"
                    )

                    # Автостоп по количеству ошибок
                    if self.config.get('auto_stop_on_errors', True):
                        limit = self.config.get('error_limit_per_min', 20)
                        if self._interval_errors >= limit:
                            self.logger.error(
                                f"Слишком много ошибок за минуту: {self._interval_errors} >= {limit}. Остановка."
                            )
                            self.running = False
                    
                    self._interval_start = loop_end
                    self._interval_actions = {}
                    self._interval_errors = 0

                # Автостоп по низкому FPS
                if self.config.get('auto_stop_on_low_fps', True):
                    min_fps = self.config.get('min_fps_threshold', 5)
                    grace = self.config.get('low_fps_grace_seconds', 10)
                    # Рассчитываем фактический FPS цикла
                    loop_ms = self.loop_times.average() * 1000
                    if loop_ms > 0:
                        loop_fps = 1000.0 / loop_ms
                        if loop_fps < min_fps:
                            if self._low_fps_start is None:
                                self._low_fps_start = loop_end
                            elif loop_end - self._low_fps_start >= grace:
                                self.logger.error(
                                    f"Низкий FPS {loop_fps:.1f} < {min_fps} более {grace}s. Остановка."
                                )
                                self.running = False
                        else:
                            self._low_fps_start = None
                
        except KeyboardInterrupt:
            self.logger.info("\n🛑 Получен сигнал остановки")
        except Exception as e:
            self.logger.error(f"❌ Критическая ошибка: {e}")
            import traceback
            traceback.print_exc()
        finally:
            self.cleanup()
    
    def cleanup(self):
        """Очистка ресурсов"""
        self.logger.info("Очистка ресурсов...")
        self.screen_capture.close()
        self.controller.release_all_keys()
        self.detector.cleanup()
        if self.memory_reader:
            self.memory_reader.close()
        if self.metrics_log:
            self.metrics_log.close()
        if self.metrics_csv:
            self.metrics_csv.close()
        self.logger.success("✓ Бот остановлен")
        self.logger.info("=" * 60)

def main():
    """Точка входа"""
    parser = argparse.ArgumentParser(description='R2 Online AI Bot with YOLO')
    parser.add_argument('--config', type=str, default='config/settings.py',
                       help='Путь к файлу конфигурации')
    parser.add_argument('--train', action='store_true',
                       help='Режим сбора данных для обучения')
    parser.add_argument('--detect', action='store_true',
                       help='Режим тестирования детекции')
    parser.add_argument('--observe', action='store_true',
                       help='Режим наблюдения (без действий)')
    
    args = parser.parse_args()
    
    if args.train:
        # Режим сбора данных
        from scripts.capture_screenshots import main as capture_main
        capture_main()
    elif args.detect:
        # Режим тестирования детектора
        from scripts.test_detector import main as test_main
        test_main()
    else:
        # Обычный режим
        bot = R2AIBot(config_path=args.config)
        if args.observe:
            bot.observation_mode = True
        bot.run()

if __name__ == "__main__":
    main()
