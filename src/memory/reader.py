import ctypes
import ctypes.wintypes
import psutil
import time
from typing import Dict, Optional, List
from src.utils.logger import Logger

# Константы Windows
PROCESS_VM_READ = 0x0010
PROCESS_VM_WRITE = 0x0020
PROCESS_VM_OPERATION = 0x0008
PROCESS_QUERY_INFORMATION = 0x0400

class MemoryReader:
    """
    Класс для чтения данных из памяти процесса R2 Online
    """
    
    def __init__(self, addresses: Optional[Dict[str, int]] = None,
                 process_names: Optional[List[str]] = None):
        self.logger = Logger("MemoryReader")
        self.process_handle = None
        self.process_id = None
        self.connected = False
        self.addresses = addresses or {}
        self.process_names = process_names or ['r2.exe', 'r2online.exe', 'r2client.exe', 'r2']
        self._connect_to_process()
    
    def _connect_to_process(self):
        """Подключается к процессу игры"""
        self.logger.info("Поиск процесса R2 Online...")
        
        try:
            # Ищем процесс по имени
            process_names = self.process_names
            found = False
            
            for proc in psutil.process_iter(['pid', 'name']):
                try:
                    proc_name = proc.info['name'].lower() if proc.info['name'] else ''
                    for name in process_names:
                        if name in proc_name:
                            self.process_id = proc.info['pid']
                            self.logger.success(f"Найден процесс: {proc.info['name']} (PID: {self.process_id})")
                            found = True
                            break
                    if found:
                        break
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    continue
            
            if not self.process_id:
                self.logger.error("Процесс R2 Online не найден")
                self.logger.warning("Убедитесь что игра запущена")
                return
            
            # Открываем процесс с правами на чтение
            self.process_handle = ctypes.windll.kernel32.OpenProcess(
                PROCESS_VM_READ | PROCESS_VM_WRITE | PROCESS_VM_OPERATION,
                False,
                self.process_id
            )
            
            if not self.process_handle:
                error_code = ctypes.GetLastError()
                self.logger.error(f"Не удалось открыть процесс (Ошибка: {error_code})")
                self.logger.warning("Запустите бота от имени администратора")
                return
            
            self.connected = True
            self.logger.success("Подключение к процессу установлено")
            
        except Exception as e:
            self.logger.error(f"Ошибка подключения: {e}")
    
    def read_int(self, address):
        """
        Читает целое число из памяти
        
        Args:
            address: Адрес в памяти
            
        Returns:
            int: Прочитанное значение или 0
        """
        if not self.connected or not self.process_handle or not address:
            return 0
        
        try:
            buffer = ctypes.c_uint32()
            bytes_read = ctypes.c_size_t()
            
            success = ctypes.windll.kernel32.ReadProcessMemory(
                self.process_handle,
                ctypes.c_void_p(address),
                ctypes.byref(buffer),
                ctypes.sizeof(buffer),
                ctypes.byref(bytes_read)
            )
            
            if success and bytes_read.value == ctypes.sizeof(buffer):
                return buffer.value
            return 0
            
        except Exception as e:
            self.logger.debug(f"Ошибка чтения по адресу {hex(address)}: {e}")
            return 0
    
    def read_float(self, address):
        """
        Читает число с плавающей точкой из памяти
        
        Args:
            address: Адрес в памяти
            
        Returns:
            float: Прочитанное значение или 0.0
        """
        if not self.connected or not self.process_handle or not address:
            return 0.0
        
        try:
            buffer = ctypes.c_float()
            bytes_read = ctypes.c_size_t()
            
            success = ctypes.windll.kernel32.ReadProcessMemory(
                self.process_handle,
                ctypes.c_void_p(address),
                ctypes.byref(buffer),
                ctypes.sizeof(buffer),
                ctypes.byref(bytes_read)
            )
            
            if success and bytes_read.value == ctypes.sizeof(buffer):
                return buffer.value
            return 0.0
            
        except Exception as e:
            self.logger.debug(f"Ошибка чтения float по адресу {hex(address)}: {e}")
            return 0.0
    
    def read_all(self):
        """
        Читает все необходимые данные из игры
        
        Returns:
            dict: Словарь с состоянием игры
        """
        game_state = {
            'hp': self.read_int(self.addresses.get('hp')),
            'mp': self.read_int(self.addresses.get('mp')),
            'x': self.read_float(self.addresses.get('pos_x')),
            'y': self.read_float(self.addresses.get('pos_y')),
            'z': self.read_float(self.addresses.get('pos_z')),
            'timestamp': time.time(),
            'connected': self.connected
        }
        
        # Логируем для отладки
        if hasattr(self, '_debug_counter'):
            self._debug_counter += 1
        else:
            self._debug_counter = 0
        
        if self._debug_counter % 50 == 0:
            self.logger.debug(f"HP: {game_state['hp']}, MP: {game_state['mp']}, "
                            f"X: {game_state['x']:.2f}, Y: {game_state['y']:.2f}")
        
        return game_state
    
    def close(self):
        """Закрывает хендл процесса"""
        if self.process_handle:
            ctypes.windll.kernel32.CloseHandle(self.process_handle)
            self.logger.info("Соединение закрыто")
            self.connected = False
