"""
pico_controller.py - Управление Raspberry Pi Pico
"""

import serial
import time


class PicoController:
    def __init__(self, port="COM4"):
        self.port = port
        self.ser = None
        self.connected = False
    
    def connect(self):
        """Подключение к Pico"""
        try:
            self.ser = serial.Serial(self.port, 115200, timeout=1)
            time.sleep(0.5)
            self.ser.write(b"PING\n")
            time.sleep(0.1)
            if self.ser.in_waiting:
                resp = self.ser.readline().decode().strip()
                if resp == "PONG":
                    self.connected = True
                    return True
            return False
        except Exception as e:
            print(f"❌ Ошибка Pico: {e}")
            return False
    
    def send(self, cmd):
        """Отправить команду"""
        if not self.connected:
            return False
        try:
            self.ser.write(f"{cmd}\n".encode())
            time.sleep(0.003)
            return True
        except:
            return False
    
    # === СЛОТЫ ===
    def slot(self, num):
        """Выбрать слот 1-9"""
        return self.send(f"SLOT_{num}")
    
    # === МЫШЬ ===
    def mouse_move(self, x, y):
        """Двигать мышь (камеру)"""
        return self.send(f"MOUSE_MOVE_{x}_{y}")
    
    def click_left(self):
        return self.send("CLICK_LEFT")
    
    def click_right(self):
        return self.send("CLICK_RIGHT")
    
    def hold_left(self):
        return self.send("HOLD_LEFT")
    
    def hold_right(self):
        return self.send("HOLD_RIGHT")
    
    def release(self):
        return self.send("RELEASE")
    
    # === КЛАВИШИ ===
    def key(self, k):
        """Нажать клавишу (и отпустить)"""
        return self.send(f"KEY_{k}")
    
    def hold_key(self, k):
        """Зажать клавишу"""
        return self.send(f"HOLD_KEY_{k}")
    
    def release_key(self, k):
        """Отпустить клавишу"""
        return self.send(f"RELEASE_KEY_{k}")
    
    def walk_forward(self):
        return self.key("W")
    
    def walk_back(self):
        return self.key("S")
    
    def walk_left(self):
        return self.key("A")
    
    def walk_right(self):
        return self.key("D")
    
    def jump(self):
        return self.key("SPACE")
    
    # === СТОП ===
    def stop(self):
        return self.send("STOP")
    
    def close(self):
        if self.ser:
            self.stop()
            self.ser.close()