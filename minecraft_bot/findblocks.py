"""
findblocks.py - Определение блоков из F3 экрана Minecraft
Читает строку "Targeted Block:" и определяет тип блока
"""

import easyocr
from PIL import Image, ImageEnhance
import re

# Инициализация OCR (один раз)
reader = easyocr.Reader(['en'], gpu=False, verbose=False)

# ========== БЛОКИ ШАХТЫ И ИНСТРУМЕНТЫ ==========

# Какой инструмент для какого блока
BLOCK_TOOLS = {
    # Паутина - меч (самый частый блок)
    'web': 'sword',
    'cobweb': 'sword',
    
    # Шерсть - ножницы или руки
    'wool': 'shears',
    
    # Кость - кирка
    'bone_block': 'pickaxe',
    'bone': 'pickaxe',
    
    # Камень/руда - кирка
    'stone': 'pickaxe',
    'cobblestone': 'pickaxe',
    'ore': 'pickaxe',
    
    # Дерево - топор
    'log': 'axe',
    'planks': 'axe',
    'wood': 'axe',
    
    # Земля/песок - лопата
    'dirt': 'shovel',
    'sand': 'shovel',
    'gravel': 'shovel',
}

# Слоты инструментов (настрой под свой инвентарь!)
TOOL_SLOTS = {
    'sword': 1,      # Меч для паутины
    'pickaxe': 2,    # Кирка для камня/кости
    'shovel': 3,     # Лопата для земли
    'axe': 4,        # Топор для дерева
    'shears': 5,     # Ножницы для шерсти
}


def read_targeted_block(image_path, debug=True):
    """
    Читает блок под прицелом из F3 экрана
    
    Ищет строку типа:
    - "Targeted Block: minecraft:cobweb"
    - "Targeted Block: minecraft:wool[color=white]"
    - "Targeted Block: minecraft:bone_block[axis=y]"
    
    Returns:
        dict: {'block': 'cobweb', 'full': 'minecraft:cobweb', 'properties': {}}
        или None если не найден
    """
    
    screenshot = Image.open(image_path)
    width = screenshot.width
    
    # Область 3 работает лучше всего (width-400, 180, width, 300)
    # Сразу берём её для скорости
    
    regions = [
        (width - 400, 220, width, 340),       # Рабочая область
    ]
    
    for i, region in enumerate(regions):
        result = _try_read_block(screenshot, region, debug, i)
        if result:
            return result
    
    if debug:
        print("   ❌ Блок не найден")
    
    return None


def _try_read_block(screenshot, region, debug, attempt):
    """Пробует прочитать блок из конкретной области"""
    import numpy as np
    
    block_area = screenshot.crop(region)
    
    # Обработка изображения
    block_area = block_area.convert('L')
    
    enhancer = ImageEnhance.Contrast(block_area)
    block_area = enhancer.enhance(4.0)
    
    # Бинаризация
    block_area = block_area.point(lambda x: 255 if x > 80 else 0, '1')
    block_area = block_area.convert('RGB')
    
    # Увеличиваем для лучшего OCR
    block_area = block_area.resize((block_area.width * 2, block_area.height * 2))
    
    # Сохраняем только если debug
    if debug:
        debug_path = f'debug_block_{attempt}.png'
        block_area.save(debug_path)
    
    # OCR напрямую из numpy array (быстрее чем из файла)
    img_array = np.array(block_area)
    result = reader.readtext(img_array, detail=0)
    text = ' '.join(result).lower()
    
    if debug:
        print(f"   🔍 Область {attempt}: {region}")
        print(f"   📖 OCR: {text}")
    
    # Парсим блок
    block_info = _parse_block_text(text, debug)
    
    if block_info:
        if debug:
            print(f"   ✅ Найден блок: {block_info['block']}")
        return block_info
    
    return None


def _parse_block_text(text, debug=False):
    """
    Парсит текст OCR и извлекает информацию о блоке
    
    Примеры входа:
    - "minecraft cobweb"
    - "minecraft wool color white"
    - "minecraft bone block axis y"
    """
    
    # Приводим к нижнему регистру
    text = text.lower()
    
    # Убираем лишние символы
    text = text.replace(':', ' ').replace('[', ' ').replace(']', ' ')
    text = text.replace('=', ' ').replace('_', ' ')
    text = text.replace('|', 'l').replace('1', 'l')  # Частые ошибки OCR
    
    if debug:
        print(f"      📝 Парсинг: {text}")
    
    # Ищем известные блоки
    block_name = None
    properties = {}
    
    # Проверяем по ключевым словам
    if 'web' in text or 'cobweb' in text:
        block_name = 'cobweb'
    elif 'wool' in text:
        block_name = 'wool'
    elif 'bone' in text:
        block_name = 'bone_block'
    elif 'stone' in text:
        block_name = 'stone'
    elif 'dirt' in text:
        block_name = 'dirt'
    elif 'sand' in text:
        block_name = 'sand'
    elif 'log' in text or 'wood' in text:
        block_name = 'log'
    elif 'plank' in text:
        block_name = 'planks'
    elif 'ore' in text:
        block_name = 'ore'
    elif 'cobble' in text:
        block_name = 'cobblestone'
    
    if block_name:
        # Ищем свойства (color, axis и т.д.)
        if 'white' in text:
            properties['color'] = 'white'
        elif 'black' in text:
            properties['color'] = 'black'
        elif 'red' in text:
            properties['color'] = 'red'
        elif 'blue' in text:
            properties['color'] = 'blue'
        elif 'green' in text:
            properties['color'] = 'green'
        elif 'yellow' in text:
            properties['color'] = 'yellow'
        elif 'orange' in text:
            properties['color'] = 'orange'
        elif 'pink' in text:
            properties['color'] = 'pink'
        elif 'gray' in text or 'grey' in text:
            properties['color'] = 'gray'
        
        if 'axis' in text:
            if 'y' in text.split('axis')[-1][:5]:
                properties['axis'] = 'y'
            elif 'x' in text.split('axis')[-1][:5]:
                properties['axis'] = 'x'
            elif 'z' in text.split('axis')[-1][:5]:
                properties['axis'] = 'z'
        
        return {
            'block': block_name,
            'full': f'minecraft:{block_name}',
            'properties': properties
        }
    
    return None


def get_tool_for_block(block_info):
    """
    Определяет какой инструмент нужен для блока
    
    Args:
        block_info: dict от read_targeted_block() или str с названием блока
    
    Returns:
        tuple: (tool_name, slot_number) например ('sword', 1)
    """
    
    if block_info is None:
        # По умолчанию меч (для паутины - самый частый блок)
        return ('sword', TOOL_SLOTS['sword'])
    
    # Если передали строку
    if isinstance(block_info, str):
        block_name = block_info
    else:
        block_name = block_info.get('block', '')
    
    # Ищем инструмент
    tool = BLOCK_TOOLS.get(block_name, 'sword')  # По умолчанию меч
    slot = TOOL_SLOTS.get(tool, 1)
    
    return (tool, slot)


def get_all_block_info(image_path, debug=True):
    """
    Полная информация о блоке под прицелом
    
    Returns:
        dict: {
            'block': 'cobweb',
            'tool': 'sword',
            'slot': 1,
            'properties': {}
        }
        или None
    """
    
    block_info = read_targeted_block(image_path, debug)
    
    if block_info:
        tool, slot = get_tool_for_block(block_info)
        return {
            'block': block_info['block'],
            'full': block_info['full'],
            'tool': tool,
            'slot': slot,
            'properties': block_info.get('properties', {})
        }
    
    return None


# ========== ТЕСТ ==========

if __name__ == "__main__":
    import sys
    
    print("="*60)
    print("🎯 ТЕСТ ОПРЕДЕЛЕНИЯ БЛОКОВ")
    print("="*60)
    
    # Путь к скриншоту
    if len(sys.argv) > 1:
        screenshot_path = sys.argv[1]
    else:
        # По умолчанию - последний скриншот
        import os
        folder = r'C:\Users\inkon\Desktop\prisob\minecraft_bot'
        
        if os.path.exists(folder):
            files = [f for f in os.listdir(folder) if f.endswith('.png')]
            if files:
                latest = max(files, key=lambda f: os.path.getmtime(os.path.join(folder, f)))
                screenshot_path = os.path.join(folder, latest)
            else:
                print("❌ Нет скриншотов в папке")
                sys.exit(1)
        else:
            print(f"❌ Папка не найдена: {folder}")
            print("Использование: python findblocks.py <путь_к_скриншоту>")
            sys.exit(1)
    
    print(f"📁 Скриншот: {screenshot_path}")
    print("-"*60)
    
    # Тест
    result = get_all_block_info(screenshot_path, debug=True)
    
    print("-"*60)
    
    if result:
        print(f"\n✅ РЕЗУЛЬТАТ:")
        print(f"   🧱 Блок: {result['full']}")
        print(f"   🔧 Инструмент: {result['tool']}")
        print(f"   🎰 Слот: {result['slot']}")
        if result['properties']:
            print(f"   📋 Свойства: {result['properties']}")
    else:
        print("\n❌ Блок не определён")
        print("   Проверь debug_block_*.png файлы")
    
    print("\n💾 Созданы файлы debug_block_0.png ... debug_block_3.png")