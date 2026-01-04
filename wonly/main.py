"""
wonly/main.py v3 - УМНЫЙ Зигзаг бот

Сам определяет:
1. Где я стою (X, Z)
2. Куда мне идти (к ближайшему краю)
3. Поворачивает камеру и ПРОВЕРЯЕТ что повернул
4. Только потом идёт и копает
"""

import warnings
warnings.filterwarnings("ignore")

import time
from datetime import datetime
import pyautogui
import pygetwindow as gw
import re
import cv2
import pytesseract

from pico_controller import PicoController
from findcoordinates import read_coordinates
from findblocks import get_all_block_info

pytesseract.pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe'

# ========== НАСТРОЙКИ ==========

PICO_PORT = "COM4"

# Границы шахты
MIN_X = -792.7
MAX_X = -768.3
MIN_Z = 752.3
MAX_Z = 776.7

BOTTOM_Y = 34

# Целевые yaw для направлений
TARGET_YAW = {
    'east': -90,
    'west': 90,
    'south': 0,
    'north': 180,
}

# Еда
EAT_SLOT = 9
EAT_INTERVAL = 210

# Инструменты
TOOL_SLOTS = {
    'cobweb': 1,
    'wool': 5,
    'bone_block': 2,
}

CHECK_INTERVAL = 0.1
TEMP_SCREENSHOT = "current_screen.png"


class SmartBot:
    def __init__(self):
        self.pico = PicoController(PICO_PORT)
        self.mc_window = None
        
        # Позиция
        self.x = -780  # Примерно центр
        self.y = BOTTOM_Y
        self.z = 764
        self.yaw = 0
        self.pitch = 0
        
        # Направление движения
        self.move_direction = None  # 'east', 'west', 'north', 'south'
        
        # Состояние
        self.current_slot = 1
        self.last_block = None
        self.phase = "init"
        self.w_pressed = False
        
        # Еда
        self.next_eat_time = time.time() + EAT_INTERVAL
        
        # Статистика
        self.tick = 0
        self.turns = 0
        self.blocks_found = 0
        self.start_time = time.time()
    
    # ========== ОКНО И СКРИНШОТЫ ==========
    
    def find_minecraft_window(self):
        try:
            for w in gw.getAllWindows():
                if w.title == "VimeWorld":
                    return w
        except:
            pass
        return None
    
    def take_screenshot(self):
        if not self.mc_window:
            self.mc_window = self.find_minecraft_window()
        if not self.mc_window:
            return None
        try:
            x, y, w, h = self.mc_window.left, self.mc_window.top, self.mc_window.width, self.mc_window.height
            img = pyautogui.screenshot(region=(x, y, w, h))
            img.save(TEMP_SCREENSHOT)
            return TEMP_SCREENSHOT
        except:
            self.mc_window = None
            return None
    
    # ========== ЧТЕНИЕ F3 ==========
    
    def read_yaw_pitch(self, screenshot):
        """Читает yaw и pitch из скриншота"""
        img = cv2.imread(screenshot)
        if img is None:
            return None, None
        
        h, w = img.shape[:2]
        roi = img[int(h*0.1):int(h*0.5), 0:int(w*0.5)]
        
        gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
        _, thresh = cv2.threshold(gray, 200, 255, cv2.THRESH_BINARY)
        
        text = pytesseract.image_to_string(thresh, config='--psm 6')
        
        # Ищем "(yaw / pitch)" 
        match = re.search(r'\(?\s*(-?\d+\.?\d*)\s*/\s*(-?\d+\.?\d*)\s*\)?', text)
        if match:
            return float(match.group(1)), float(match.group(2))
        return None, None
    
    def get_facing_from_yaw(self, yaw):
        """Определяет направление по yaw"""
        if -135 < yaw <= -45:
            return 'east'
        elif -45 < yaw <= 45:
            return 'south'
        elif 45 < yaw <= 135:
            return 'west'
        else:
            return 'north'
    
    def update_position(self):
        """Обновляет позицию и yaw"""
        screenshot = self.take_screenshot()
        if not screenshot:
            return False
        
        # Координаты
        coords = read_coordinates(screenshot, debug=False)
        if coords:
            self.x, self.y, self.z = coords
        
        # Yaw/Pitch
        yaw, pitch = self.read_yaw_pitch(screenshot)
        if yaw is not None:
            self.yaw = yaw
            self.pitch = pitch
        
        return coords is not None or yaw is not None
    
    # ========== УМНАЯ ЛОГИКА ==========
    
    def decide_direction(self):
        """
        Сам решает куда идти на основе текущей позиции.
        Зигзаг: идём по X (east/west), потом шаг по Z (south)
        """
        # Определяем где мы относительно центра по X
        center_x = (MIN_X + MAX_X) / 2  # -780.5
        
        if self.x < center_x:
            # Мы слева - идём на восток (X+)
            return 'east'
        else:
            # Мы справа - идём на запад (X-)
            return 'west'
    
    def turn_to_direction(self, target_dir):
        """
        Поворачивает камеру в нужном направлении.
        ПРОВЕРЯЕТ что повернул правильно!
        """
        target_yaw = TARGET_YAW[target_dir]
        
        print(f"   🔄 Поворачиваю к {target_dir.upper()} (yaw={target_yaw})")
        
        max_attempts = 50
        for attempt in range(max_attempts):
            # Читаем текущий yaw
            screenshot = self.take_screenshot()
            if screenshot:
                yaw, _ = self.read_yaw_pitch(screenshot)
                if yaw is not None:
                    self.yaw = yaw
                    
                    # Вычисляем разницу
                    diff = target_yaw - yaw
                    
                    # Нормализуем (-180 до 180)
                    while diff > 180: diff -= 360
                    while diff < -180: diff += 360
                    
                    # Проверяем - достигли?
                    if abs(diff) < 15:
                        print(f"   ✅ Повернул! Yaw={yaw:.0f} (цель={target_yaw})")
                        return True
                    
                    # Крутим в нужную сторону
                    speed = min(40, max(10, abs(diff) // 2))
                    if diff > 0:
                        self.pico.mouse_move(int(speed), 0)
                    else:
                        self.pico.mouse_move(int(-speed), 0)
            
            time.sleep(0.03)
        
        print(f"   ⚠️ Не удалось повернуть точно")
        return False
    
    def set_pitch(self, target_pitch):
        """Устанавливает pitch камеры"""
        print(f"   📐 Pitch → {target_pitch}")
        
        for _ in range(30):
            screenshot = self.take_screenshot()
            if screenshot:
                _, pitch = self.read_yaw_pitch(screenshot)
                if pitch is not None:
                    self.pitch = pitch
                    
                    diff = target_pitch - pitch
                    if abs(diff) < 10:
                        print(f"   ✅ Pitch={pitch:.0f}")
                        return True
                    
                    speed = min(15, max(5, abs(diff) // 3))
                    if diff > 0:
                        self.pico.mouse_move(0, int(speed))
                    else:
                        self.pico.mouse_move(0, int(-speed))
            
            time.sleep(0.03)
        
        return False
    
    # ========== ДВИЖЕНИЕ ==========
    
    def start_walking(self):
        """Зажимает W + ЛКМ"""
        if not self.w_pressed:
            print("   🚶 W + ЛКМ")
            self.pico.hold_key("W")
            self.pico.hold_left()
            self.w_pressed = True
    
    def stop_walking(self):
        """Отпускает W"""
        if self.w_pressed:
            self.pico.release_key("W")
            self.w_pressed = False
    
    def reached_edge(self):
        """Проверяет достигли ли края"""
        if self.move_direction == 'east' and self.x >= MAX_X - 1:
            return True
        elif self.move_direction == 'west' and self.x <= MIN_X + 1:
            return True
        elif self.move_direction == 'south' and self.z >= MAX_Z - 1:
            return True
        elif self.move_direction == 'north' and self.z <= MIN_Z + 1:
            return True
        return False
    
    def do_zigzag_turn(self):
        """Делает поворот зигзага: шаг на юг + разворот"""
        print(f"\n   ↓ Край! Шаг на юг...")
        
        self.stop_walking()
        
        # Шаг на юг
        self.turn_to_direction('south')
        self.set_pitch(50)
        
        # Несколько шагов
        self.pico.hold_left()
        for _ in range(20):
            self.pico.key("W")
            time.sleep(0.1)
        
        # Разворот
        if self.move_direction == 'east':
            self.move_direction = 'west'
        else:
            self.move_direction = 'east'
        
        self.turn_to_direction(self.move_direction)
        self.turns += 1
        
        print(f"   🔄 Теперь иду {self.move_direction.upper()}")
        
        self.start_walking()
    
    def switch_tool(self, block_type):
        target_slot = TOOL_SLOTS.get(block_type, 1)
        if target_slot != self.current_slot:
            self.pico.slot(target_slot)
            self.current_slot = target_slot
    
    def eat(self):
        print("\n🍖 Ем...")
        self.stop_walking()
        self.pico.release()
        time.sleep(0.3)
        
        self.pico.slot(EAT_SLOT)
        time.sleep(0.1)
        self.pico.hold_right()
        time.sleep(25)
        self.pico.release()
        
        self.pico.slot(self.current_slot)
        self.start_walking()
        self.next_eat_time = time.time() + EAT_INTERVAL
        print("✅ Поел!\n")
    
    # ========== ГЛАВНЫЙ ЦИКЛ ==========
    
    def run(self):
        print("="*50)
        print("🧠 SMART ZIGZAG BOT v3")
        print("="*50)
        
        # Pico
        print("🔌 Pico...")
        if not self.pico.connect():
            print("❌ Pico не найден!")
            return
        print("✅ OK")
        
        # Окно
        print("🔎 Minecraft...")
        self.mc_window = self.find_minecraft_window()
        if not self.mc_window:
            print("❌ Не найден!")
            return
        print(f"✅ {self.mc_window.title}")
        
        print("="*50)
        print("📍 ЭТАП 1: Сканирую позицию...")
        print("="*50)
        
        # Сканируем несколько раз
        for _ in range(10):
            self.update_position()
            time.sleep(0.2)
        
        print(f"   📍 Позиция: X={self.x:.1f} Z={self.z:.1f}")
        print(f"   📐 Камера: Yaw={self.yaw:.0f}")
        
        # Решаем куда идти
        self.move_direction = self.decide_direction()
        print(f"   🎯 Решение: идти на {self.move_direction.upper()}")
        
        print("="*50)
        print("📍 ЭТАП 2: Поворачиваю камеру...")
        print("="*50)
        
        # Поворачиваем
        self.turn_to_direction(self.move_direction)
        
        # Ставим pitch для копания
        self.set_pitch(50)
        
        print("="*50)
        print("📍 ЭТАП 3: Проверяю...")
        print("="*50)
        
        # Финальная проверка
        self.update_position()
        current_facing = self.get_facing_from_yaw(self.yaw)
        
        if current_facing == self.move_direction:
            print(f"   ✅ Всё верно! Смотрю на {current_facing.upper()}, иду на {self.move_direction.upper()}")
        else:
            print(f"   ⚠️ Смотрю на {current_facing.upper()}, но хочу на {self.move_direction.upper()}")
            print(f"   🔄 Исправляю...")
            self.turn_to_direction(self.move_direction)
        
        print("="*50)
        print("▶️  СТАРТ! Ctrl+C для остановки")
        print("="*50)
        
        # Начинаем!
        self.pico.slot(1)
        self.current_slot = 1
        time.sleep(0.1)
        
        self.start_walking()
        self.phase = "walking"
        
        try:
            while True:
                self.tick += 1
                now = time.time()
                
                # Еда
                if now >= self.next_eat_time:
                    self.eat()
                
                # Обновляем позицию
                if self.tick % 5 == 0:
                    self.update_position()
                
                # Блок
                screenshot = self.take_screenshot()
                if screenshot:
                    block_info = get_all_block_info(screenshot, debug=False)
                    if block_info:
                        self.last_block = block_info['block']
                        self.blocks_found += 1
                        self.switch_tool(block_info['block'])
                
                # === ЛОГИКА ===
                
                # Высота
                if self.y > BOTTOM_Y + 2:
                    if self.phase != "falling":
                        print(f"\n   ⬇️ Падаю с Y={self.y:.0f}")
                        self.phase = "falling"
                        self.stop_walking()
                        self.set_pitch(90)
                        self.pico.hold_left()
                else:
                    if self.phase == "falling":
                        print(f"   ✅ На дне Y={self.y:.0f}")
                        self.phase = "walking"
                        self.set_pitch(50)
                        self.turn_to_direction(self.move_direction)
                        self.start_walking()
                    
                    # Проверяем край
                    if self.reached_edge():
                        self.do_zigzag_turn()
                
                # Вывод
                if self.tick % 30 == 0:
                    ts = datetime.now().strftime("%H:%M:%S")
                    block_str = self.last_block[:6] if self.last_block else "---"
                    dir_str = "→" if self.move_direction == "east" else "←"
                    
                    print(f"[{ts}] X={self.x:.0f} Z={self.z:.0f} | {dir_str} {self.move_direction} | 🔧{self.current_slot} | 🧱{block_str}")
                
                time.sleep(CHECK_INTERVAL)
                
        except KeyboardInterrupt:
            pass
        finally:
            print("\n⏹️  Стоп!")
            self.pico.release()
            self.pico.close()
            runtime = (time.time() - self.start_time) / 60
            print(f"📊 {runtime:.1f}мин | Повороты: {self.turns} | Блоки: {self.blocks_found}")


if __name__ == "__main__":
    bot = SmartBot()
    bot.run()