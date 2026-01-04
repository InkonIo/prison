"""
findcoordinates.py - Чтение координат игрока из F3 экрана Minecraft
"""

import easyocr
from PIL import Image, ImageEnhance
import re
import os

# Инициализация OCR (один раз)
reader = easyocr.Reader(['en'], gpu=False, verbose=False)


def fix_coordinates(numbers):
    """
    Исправляет координаты Minecraft, добавляя точки
    OCR часто читает -791.341 как -791341
    """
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


def parse_ocr_text(text, debug=True):
    """
    Умный парсинг OCR текста для извлечения координат
    """
    
    # Заменяем частые ошибки OCR
    text = text.replace('_', '-')
    text = text.replace('|', '/')
    text = text.replace(',', '.')
    text = text.replace('O', '0')
    text = text.replace('l', '1')
    
    if debug:
        print(f"   📝 Исправленный: {text}")
    
    # Извлекаем все числа (включая с минусом)
    numbers = re.findall(r'-?\d+\.?\d*', text)
    
    if debug:
        print(f"   🔢 Числа: {numbers}")
    
    if len(numbers) >= 3:
        # Исправляем координаты (добавляем точки если нужно)
        fixed_numbers = fix_coordinates(numbers[:3])
        
        if debug:
            print(f"   ✨ Исправлено: {fixed_numbers}")
        
        if len(fixed_numbers) >= 3:
            x, y, z = fixed_numbers[0], fixed_numbers[1], fixed_numbers[2]
            
            # АВТОИСПРАВЛЕНИЕ X: если положительный ~785-795, OCR потерял минус
            if 700 < x < 900:
                x = -x
            
            # АВТОИСПРАВЛЕНИЕ Y: если > 320, OCR потерял точку (63001 -> 63.001)
            if y > 320:
                y_str = str(int(y))
                if len(y_str) >= 4:
                    y = float(y_str[:2] + '.' + y_str[2:])
            
            # АВТОИСПРАВЛЕНИЕ Z: если > 1000, OCR потерял точку (765468 -> 765.468)
            if z > 1000:
                z_str = str(int(z))
                if len(z_str) >= 6:
                    z = float(z_str[:3] + '.' + z_str[3:])
            
            # Проверяем разумность координат
            if -30000 < x < 30000 and 0 < y < 320 and -30000 < z < 30000:
                return (x, y, z)
    
    return None


def read_coordinates(image_path, debug=True):
    """
    Читает координаты игрока из скриншота F3
    
    Args:
        image_path: путь к скриншоту
        debug: выводить отладочную информацию
    
    Returns:
        tuple: (x, y, z) или None если не удалось прочитать
    """
    
    screenshot = Image.open(image_path)
    
    # Регион с координатами XYZ (левая часть экрана)
    # Строка XYZ обычно около Y=160-200
    region = (0, 180, 500, 220)
    
    if debug:
        print(f"   🔍 Область: {region}")
    
    coords_area = screenshot.crop(region)
    coords_area = coords_area.convert('L')
    
    # Повышаем контраст
    enhancer = ImageEnhance.Contrast(coords_area)
    coords_area = enhancer.enhance(4.0)
    
    # Бинаризация (чёрно-белое)
    coords_area = coords_area.point(lambda x: 255 if x > 80 else 0, '1')
    coords_area = coords_area.convert('RGB')
    
    # Увеличиваем в 2 раза для лучшего OCR
    coords_area = coords_area.resize((coords_area.width * 2, coords_area.height * 2))
    
    # Сохраняем для отладки
    coords_area.save('debug_coords.png')
    
    # OCR
    result = reader.readtext('debug_coords.png', detail=0)
    text = ' '.join(result)
    
    if debug:
        print(f"   📖 OCR: {text}")
    
    # Парсим координаты
    coords = parse_ocr_text(text, debug)
    
    return coords


def check_in_bounds(coords, min_x, max_x, min_z, max_z):
    """
    Проверяет находится ли игрок в заданных границах
    
    Args:
        coords: (x, y, z) координаты
        min_x, max_x: границы по X
        min_z, max_z: границы по Z
    
    Returns:
        bool: True если в границах
    """
    if not coords:
        return False
    
    x, y, z = coords
    return min_x <= x <= max_x and min_z <= z <= max_z


def get_boundary_status(coords, min_x, max_x, min_z, max_z, margin=3.0):
    """
    Определяет близость к границам
    
    Returns:
        dict: {
            'in_bounds': bool,
            'near_min_x': bool,
            'near_max_x': bool,
            'near_min_z': bool,
            'near_max_z': bool,
            'suggested_direction': str or None  # 'W', 'A', 'S', 'D'
        }
    """
    
    if not coords:
        return {
            'in_bounds': False,
            'near_min_x': False,
            'near_max_x': False,
            'near_min_z': False,
            'near_max_z': False,
            'suggested_direction': None
        }
    
    x, y, z = coords
    
    in_bounds = min_x <= x <= max_x and min_z <= z <= max_z
    near_min_x = x < min_x + margin
    near_max_x = x > max_x - margin
    near_min_z = z < min_z + margin
    near_max_z = z > max_z - margin
    
    # Предлагаем направление отхода от границы
    suggested = None
    if near_min_x:
        suggested = 'D'  # Вправо (увеличить X)
    elif near_max_x:
        suggested = 'A'  # Влево (уменьшить X)
    elif near_min_z:
        suggested = 'S'  # Назад (увеличить Z)
    elif near_max_z:
        suggested = 'W'  # Вперёд (уменьшить Z)
    
    return {
        'in_bounds': in_bounds,
        'near_min_x': near_min_x,
        'near_max_x': near_max_x,
        'near_min_z': near_min_z,
        'near_max_z': near_max_z,
        'suggested_direction': suggested
    }


def get_latest_screenshot(folder):
    """Находит последний скриншот в папке"""
    
    if not os.path.exists(folder):
        return None
    
    files = [f for f in os.listdir(folder) if f.endswith('.png')]
    if not files:
        return None
    
    latest = max(files, key=lambda f: os.path.getmtime(os.path.join(folder, f)))
    return os.path.join(folder, latest)


# ========== ТЕСТ ==========

if __name__ == "__main__":
    import sys
    
    print("="*60)
    print("📍 ТЕСТ ЧТЕНИЯ КООРДИНАТ")
    print("="*60)
    
    # Границы шахты (настрой под себя)
    MIN_X, MAX_X = -792.7, -768.3
    MIN_Z, MAX_Z = 752.3, 776.6
    
    # Путь к скриншоту
    if len(sys.argv) > 1:
        screenshot_path = sys.argv[1]
    else:
        folder = r'C:\Users\inkon\Desktop\prisob\minecraft_bot'
        screenshot_path = get_latest_screenshot(folder)
        
        if not screenshot_path:
            print(f"❌ Нет скриншотов в: {folder}")
            print("Использование: python findcoordinates.py <путь_к_скриншоту>")
            sys.exit(1)
    
    print(f"📁 Скриншот: {screenshot_path}")
    print(f"📍 Границы шахты: X({MIN_X}...{MAX_X}), Z({MIN_Z}...{MAX_Z})")
    print("-"*60)
    
    # Читаем координаты
    coords = read_coordinates(screenshot_path, debug=True)
    
    print("-"*60)
    
    if coords:
        x, y, z = coords
        print(f"\n✅ КООРДИНАТЫ:")
        print(f"   X: {x:.3f}")
        print(f"   Y: {y:.3f}")
        print(f"   Z: {z:.3f}")
        
        # Проверяем границы
        status = get_boundary_status(coords, MIN_X, MAX_X, MIN_Z, MAX_Z)
        
        if status['in_bounds']:
            print(f"\n🟢 В ШАХТЕ")
        else:
            print(f"\n🔴 ВНЕ ШАХТЫ!")
            if x < MIN_X:
                print(f"   X слишком мал: {x:.1f} < {MIN_X}")
            if x > MAX_X:
                print(f"   X слишком велик: {x:.1f} > {MAX_X}")
            if z < MIN_Z:
                print(f"   Z слишком мал: {z:.1f} < {MIN_Z}")
            if z > MAX_Z:
                print(f"   Z слишком велик: {z:.1f} > {MAX_Z}")
        
        if status['suggested_direction']:
            print(f"\n💡 Рекомендация: двигаться {status['suggested_direction']}")
    else:
        print("\n❌ Не удалось прочитать координаты")
        print("   Проверь файл debug_coords.png")
    
    print("\n💾 Создан файл debug_coords.png")