"""
main.py - Мониторинг шахты
Делает скриншот ТОЛЬКО окна Minecraft (javaw.exe)!
"""

import warnings
warnings.filterwarnings("ignore")

import time
from datetime import datetime
import pyautogui
import pygetwindow as gw

# Импортируем наши модули
from findcoordinates import read_coordinates, check_in_bounds
from findblocks import get_all_block_info

# ========== НАСТРОЙКИ ==========

# Название окна Minecraft
MC_WINDOW_TITLE = "VimeWorld"  # Часть названия окна

# Границы шахты
MIN_X, MAX_X = -792.7, -768.3
MIN_Z, MAX_Z = 752.3, 776.6

# Интервал проверки (секунды)
CHECK_INTERVAL = 2.0

# Временный файл для скриншота
TEMP_SCREENSHOT = "current_screen.png"


# ========== МОНИТОРИНГ ==========

class MiningMonitor:
    def __init__(self):
        self.total_checks = 0
        self.successful_coords = 0
        self.successful_blocks = 0
        self.start_time = time.time()
        self.last_block = None
        self.last_coords = None
        self.mc_window = None  # Окно Minecraft
    
    def find_minecraft_window(self):
        """Ищет окно Minecraft"""
        try:
            # Ищем окно VimeWorld (твой сервер)
            windows = gw.getWindowsWithTitle("VimeWorld")
            if windows:
                return windows[0]
            
            # Или ищем Minecraft но НЕ Chrome
            all_windows = gw.getAllWindows()
            for w in all_windows:
                title = w.title.lower()
                if 'minecraft' in title and 'chrome' not in title and 'firefox' not in title:
                    return w
            
            # Пробуем найти по javaw (но это может быть любое Java приложение)
            # windows = gw.getWindowsWithTitle("javaw")
            # if windows:
            #     return windows[0]
                
        except Exception as e:
            print(f"⚠️ Ошибка поиска окна: {e}")
        
        return None
    
    def take_screenshot(self):
        """Делает скриншот окна Minecraft"""
        
        if not self.mc_window:
            self.mc_window = self.find_minecraft_window()
        
        if not self.mc_window:
            return None
        
        try:
            # Получаем координаты окна
            x, y, w, h = self.mc_window.left, self.mc_window.top, self.mc_window.width, self.mc_window.height
            
            # Скриншот только этого региона
            img = pyautogui.screenshot(region=(x, y, w, h))
            img.save(TEMP_SCREENSHOT)
            return TEMP_SCREENSHOT
            
        except Exception as e:
            # Окно могло закрыться/переместиться
            self.mc_window = None
            return None
    
    def coords_are_valid(self, coords):
        """Проверяет адекватность координат"""
        if not coords:
            return False
        
        x, y, z = coords
        
        # Только базовая проверка Y
        if not (0 < y < 320):
            return False
        
        return True
    
    def print_stats(self):
        runtime = time.time() - self.start_time
        coords_rate = (self.successful_coords / self.total_checks * 100) if self.total_checks > 0 else 0
        blocks_rate = (self.successful_blocks / self.total_checks * 100) if self.total_checks > 0 else 0
        
        print(f"\n{'='*50}")
        print(f"📊 СТАТИСТИКА")
        print(f"{'='*50}")
        print(f"   ⏱️  Время: {runtime/60:.1f} мин")
        print(f"   🔄 Проверок: {self.total_checks}")
        print(f"   📍 Координаты: {self.successful_coords} ({coords_rate:.0f}%)")
        print(f"   🧱 Блоки: {self.successful_blocks} ({blocks_rate:.0f}%)")
        print(f"{'='*50}\n")
    
    def run(self):
        print("="*50)
        print("🔍 МОНИТОРИНГ ШАХТЫ (окно Minecraft)")
        print("="*50)
        print(f"📍 X: {MIN_X} ... {MAX_X}")
        print(f"   Z: {MIN_Z} ... {MAX_Z}")
        print(f"⏱️  Интервал: {CHECK_INTERVAL} сек")
        print("="*50)
        
        # Ищем окно Minecraft
        print("🔎 Ищу окно Minecraft...")
        self.mc_window = self.find_minecraft_window()
        
        if not self.mc_window:
            print("❌ Окно Minecraft не найдено!")
            print("   Запусти игру и попробуй снова.")
            return
        
        print(f"✅ Найдено: {self.mc_window.title}")
        print(f"   Размер: {self.mc_window.width}x{self.mc_window.height}")
        print("="*50)
        print("▶️  Поехали! Ctrl+C для остановки\n")
        
        while True:
            self.total_checks += 1
            
            # Делаем скриншот окна Minecraft
            screenshot = self.take_screenshot()
            
            if not screenshot:
                print(f"[{datetime.now().strftime('%H:%M:%S')}] ⚠️ Не могу сделать скриншот")
                time.sleep(CHECK_INTERVAL)
                continue
            
            timestamp = datetime.now().strftime("%H:%M:%S")
            
            # Читаем координаты
            coords = read_coordinates(screenshot, debug=False)
            
            # Фильтруем OCR ошибки
            if coords and not self.coords_are_valid(coords):
                coords = None  # Отбрасываем невалидные
            
            # Читаем блок
            block_info = get_all_block_info(screenshot, debug=False)
            
            # Формируем вывод
            parts = [f"[{timestamp}]"]
            
            if coords:
                self.successful_coords += 1
                self.last_coords = coords  # Запоминаем для фильтра
                x, y, z = coords
                
                in_bounds = check_in_bounds(coords, MIN_X, MAX_X, MIN_Z, MAX_Z)
                icon = "🟢" if in_bounds else "🔴"
                
                parts.append(f"{icon} X={x:.1f} Y={y:.1f} Z={z:.1f}")
                
                if not in_bounds:
                    parts.append("⚠️ВНЕ!")
            else:
                parts.append("❌ coords?")
            
            if block_info:
                self.successful_blocks += 1
                block = block_info['block']
                tool = block_info['tool']
                slot = block_info['slot']
                
                if block != self.last_block:
                    parts.append(f"| 🧱 {block}→{tool}[{slot}]")
                    self.last_block = block
            
            print(" ".join(parts))
            
            if self.total_checks % 30 == 0:
                self.print_stats()
            
            time.sleep(CHECK_INTERVAL)


if __name__ == "__main__":
    monitor = MiningMonitor()
    
    try:
        monitor.run()
    except KeyboardInterrupt:
        print("\n\n⏹️  Остановлено")
        monitor.print_stats()