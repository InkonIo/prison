"""
screencapture.py - Автоматические скриншоты экрана
Использует pyautogui
"""

import pyautogui
import time
import os


def capture_screen():
    """
    Делает скриншот всего экрана
    
    Returns:
        PIL.Image - скриншот
    """
    return pyautogui.screenshot()


def capture_and_save(path="screenshot.png"):
    """
    Делает скриншот и сохраняет в файл
    """
    img = capture_screen()
    img.save(path)
    return path


# ========== ТЕСТ ==========

if __name__ == "__main__":
    print("="*50)
    print("📸 ТЕСТ СКРИНШОТОВ (pyautogui)")
    print("="*50)
    print("\n⏳ 10 секунд - переключись на Minecraft!\n")
    
    for i in range(10, 0, -1):
        print(f"   {i}...")
        time.sleep(1)
    
    print("\n📸 Делаю 5 скриншотов...\n")
    
    for i in range(1, 6):
        img = pyautogui.screenshot()
        filename = f"game_screenshot_{i}.png"
        img.save(filename)
        size_kb = os.path.getsize(filename) / 1024
        print(f"✅ [{i}/5] {filename} ({size_kb:.0f} KB)")
        
        if i < 5:
            time.sleep(5)
    
    print("\n✅ Готово!")