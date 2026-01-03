import easyocr
from PIL import Image, ImageEnhance
import re
import os
import time
from openai import OpenAI
import base64

# ========== НАСТРОЙКИ ==========
API_KEY = "withoukey"
screenshot_folder = r'C:\Users\inkon\AppData\Roaming\.vimeworld\minigames_new_anticheat\screenshots'

MIN_X, MAX_X = -792.7, -768.3
MIN_Z, MAX_Z = 752.3, 776.6

client = OpenAI(api_key=API_KEY)
reader = easyocr.Reader(['en'], gpu=False, verbose=False)

# ========== ФУНКЦИИ ==========

def get_latest_screenshot(folder):
    """Находит последний скриншот"""
    files = [f for f in os.listdir(folder) if f.endswith('.png')]
    if not files:
        return None
    latest = max(files, key=lambda f: os.path.getmtime(os.path.join(folder, f)))
    return os.path.join(folder, latest)

def fix_coordinates(numbers):
    """Исправляет координаты Minecraft, добавляя точки"""
    fixed = []
    
    for num_str in numbers:
        try:
            num = float(num_str)
            
            # Если число слишком большое (больше 100000), вставляем точку
            if abs(num) >= 100000:
                if num < 0:
                    # -791341 -> -791.341
                    s = str(int(abs(num)))
                    if len(s) >= 6:
                        fixed_num = -float(s[:3] + '.' + s[3:])
                        fixed.append(fixed_num)
                    else:
                        fixed.append(num)
                else:
                    # 765976 -> 765.976
                    s = str(int(num))
                    if len(s) >= 6:
                        fixed_num = float(s[:3] + '.' + s[3:])
                        fixed.append(fixed_num)
                    else:
                        fixed.append(num)
            else:
                fixed.append(num)
        except (ValueError, IndexError):
            continue
    
    return fixed

def parse_ocr_text_smart(text):
    """Умный парсинг OCR текста"""
    
    # Заменяем частые ошибки OCR
    text = text.replace('_', '-')
    text = text.replace('|', '/')
    text = text.replace(',', '.')
    text = text.replace('O', '0')
    text = text.replace('l', '1')
    
    print(f"   📝 Исправленный: {text}")
    
    # Извлекаем все числа (включая с минусом)
    numbers = re.findall(r'-?\d+\.?\d*', text)
    
    print(f"   🔢 Числа: {numbers}")
    
    if len(numbers) >= 3:
        # Исправляем координаты (добавляем точки если нужно)
        fixed_numbers = fix_coordinates(numbers[:3])
        
        print(f"   ✨ Исправлено: {fixed_numbers}")
        
        if len(fixed_numbers) >= 3:
            x, y, z = fixed_numbers[0], fixed_numbers[1], fixed_numbers[2]
            
            # Проверяем разумность координат
            if -30000 < x < 30000 and 0 < y < 320 and -30000 < z < 30000:
                return (x, y, z)
    
    return None

def read_coords_easyocr_final(image_path):
    """Финальная версия чтения координат"""
    
    screenshot = Image.open(image_path)
    
    # Регион который лучше всего показал себя
    region = (0, 160, 500, 200)
    
    print(f"   🔍 Область: {region}")
    
    coords_area = screenshot.crop(region)
    coords_area = coords_area.convert('L')
    
    enhancer = ImageEnhance.Contrast(coords_area)
    coords_area = enhancer.enhance(4.0)
    
    coords_area = coords_area.point(lambda x: 255 if x > 80 else 0, '1')
    coords_area = coords_area.convert('RGB')
    
    # Увеличиваем в 2 раза
    coords_area = coords_area.resize((coords_area.width * 2, coords_area.height * 2))
    
    coords_area.save('current_ocr.png')
    
    # Читаем текст
    result = reader.readtext('current_ocr.png', detail=0)
    text = ' '.join(result)
    
    print(f"   📖 OCR: {text}")
    
    # Парсим с исправлением
    coords = parse_ocr_text_smart(text)
    
    return coords

def read_coords_gpt4_backup(image_path):
    """GPT-4 резервный метод"""
    
    screenshot = Image.open(image_path)
    coords_area = screenshot.crop((0, 0, 600, 300))
    coords_area.save('temp_gpt.png')
    
    with open('temp_gpt.png', "rb") as f:
        base64_image = base64.b64encode(f.read()).decode('utf-8')
    
    try:
        response = client.chat.completions.create(
            model="gpt-4o",
            messages=[{
                "role": "user",
                "content": [
                    {"type": "text", "text": "Find 'XYZ:' line in Minecraft F3. Extract three numbers. Return: X: [num] Y: [num] Z: [num]"},
                    {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{base64_image}"}}
                ]
            }],
            max_tokens=100
        )
        
        text = response.choices[0].message.content
        
        x_match = re.search(r'X[:\s]+([-\d.]+)', text)
        y_match = re.search(r'Y[:\s]+([-\d.]+)', text)
        z_match = re.search(r'Z[:\s]+([-\d.]+)', text)
        
        if x_match and y_match and z_match:
            return (float(x_match.group(1)), float(y_match.group(1)), float(z_match.group(1)))
    except Exception as e:
        print(f"   ⚠️ GPT-4 ошибка: {e}")
    
    return None

def check_in_mine(coords):
    """Проверка нахождения в шахте"""
    if not coords:
        return False
    x, y, z = coords
    return MIN_X <= x <= MAX_X and MIN_Z <= z <= MAX_Z

# ========== ГЛАВНЫЙ ЦИКЛ ==========

def mining_bot_loop():
    """Основной цикл бота"""
    
    last_gpt_check = 0
    ocr_fail_count = 0
    total_checks = 0
    ocr_success = 0
    gpt_calls = 0
    
    print("="*60)
    print("🤖 ФИНАЛЬНЫЙ БОТ - Мониторинг шахты")
    print("="*60)
    print(f"📍 Границы шахты:")
    print(f"   X: {MIN_X} ... {MAX_X}")
    print(f"   Z: {MIN_Z} ... {MAX_Z}")
    print("="*60)
    
    while True:
        current_time = time.time()
        total_checks += 1
        
        latest_screenshot = get_latest_screenshot(screenshot_folder)
        if not latest_screenshot:
            print("⚠️ Скриншоты не найдены")
            time.sleep(1.5)
            continue
        
        print(f"\n🔄 Проверка #{total_checks}")
        
        # ===== EasyOCR =====
        start_time = time.time()
        coords = read_coords_easyocr_final(latest_screenshot)
        ocr_time = time.time() - start_time
        
        if coords:
            ocr_fail_count = 0
            ocr_success += 1
            in_mine = check_in_mine(coords)
            
            status = "🟢" if in_mine else "🔴"
            print(f"{status} [OCR] X={coords[0]:.1f} Y={coords[1]:.1f} Z={coords[2]:.1f} | Шахта: {in_mine} | ⏱️{ocr_time:.2f}с")
            
            if not in_mine:
                print(f"   🚨 ВНЕ ГРАНИЦ!")
                if coords[0] < MIN_X or coords[0] > MAX_X:
                    print(f"      X: {coords[0]:.1f} (нужно: {MIN_X}...{MAX_X})")
                if coords[2] < MIN_Z or coords[2] > MAX_Z:
                    print(f"      Z: {coords[2]:.1f} (нужно: {MIN_Z}...{MAX_Z})")
            
        else:
            ocr_fail_count += 1
            print(f"   ⚠️ OCR провал ({ocr_fail_count}/3)")
            
            # ===== GPT-4 резерв =====
            if ocr_fail_count >= 3 or (current_time - last_gpt_check > 60):
                print("   🤖 GPT-4...")
                gpt_calls += 1
                start_time = time.time()
                coords = read_coords_gpt4_backup(latest_screenshot)
                gpt_time = time.time() - start_time
                
                if coords:
                    in_mine = check_in_mine(coords)
                    status = "🟢" if in_mine else "🔴"
                    print(f"{status} [GPT-4] X={coords[0]:.1f} Y={coords[1]:.1f} Z={coords[2]:.1f} | Шахта: {in_mine} | ⏱️{gpt_time:.2f}с")
                    ocr_fail_count = 0
                else:
                    print("   ❌ GPT-4 не помог")
                
                last_gpt_check = current_time
        
        # Статистика
        if total_checks % 10 == 0:
            ocr_rate = (ocr_success / total_checks) * 100
            print(f"\n📊 Статистика:")
            print(f"   Проверок: {total_checks}")
            print(f"   OCR: {ocr_success} ({ocr_rate:.0f}%)")
            print(f"   GPT-4: {gpt_calls} вызовов (~${gpt_calls * 0.002:.3f})")
        
        time.sleep(1.5)

# Запуск
if __name__ == "__main__":
    try:
        mining_bot_loop()
    except KeyboardInterrupt:
        print("\n⏹️ Бот остановлен")