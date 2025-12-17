#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
УВМ (ваш вариант) - ассемблер и интерпретатор с GUI
Этапы 1-6: CLI, Tkinter GUI, Web/WASM
"""
from __future__ import annotations
import argparse
import csv
import json
import sys
import os
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

# =============================
# Битовые помощники
# =============================

def set_bits(value: int, start: int, end: int, field: int) -> int:
    """Вставить field в value в биты [start..end] (включительно)."""
    width = end - start + 1
    mask = ((1 << width) - 1) << start
    return (value & ~mask) | ((field & ((1 << width) - 1)) << start)


def get_bits(value: int, start: int, end: int) -> int:
    width = end - start + 1
    return (value >> start) & ((1 << width) - 1)

# =============================
# ISA и кодировки
# =============================

OP_BY_NAME = {
    'LDC': 227,
    'LD':  143,
    'ST':  3,
    'OR':  48,
    'ADD': 200,  # Дополнительные инструкции для примеров
    'SUB': 201,
}

NAME_BY_OP = {v: k for k, v in OP_BY_NAME.items()}

@dataclass
class IR:
    """Промежуточное представление инструкции."""
    A: int              # код операции
    B: int = 0          # поле B
    C: Optional[int] = None  # поле C
    D: Optional[int] = None  # поле D
    size: int = 4       # размер в байтах
    
    def fields(self) -> Dict[str, Any]:
        d: Dict[str, Any] = {"A": self.A, "B": self.B}
        if self.C is not None: d["C"] = self.C
        if self.D is not None: d["D"] = self.D
        return d

# =============================
# Ассемблер CSV/JSON → IR → бинарник
# =============================

class Assembler:
    def parse_csv(self, csv_content: str) -> List[IR]:
        """Парсинг CSV формата."""
        import io
        
        ir: List[IR] = []
        reader = csv.DictReader(io.StringIO(csv_content))
        
        for row in reader:
            op = row.get('op', '').upper()
            if op not in OP_BY_NAME:
                raise ValueError(f"Неизвестная операция: {op}")
            
            A = OP_BY_NAME[op]
            B = int(row.get('B', 0))
            C = row.get('C')
            D = row.get('D')
            
            # Определяем размер команды
            size = 5 if op in ['ST', 'OR'] else 4
            
            ir.append(IR(
                A=A,
                B=B,
                C=int(C) if C is not None else None,
                D=int(D) if D is not None else None,
                size=size
            ))
        
        return ir
    
    def parse_json(self, data: List[Dict[str, Any]]) -> List[IR]:
        """Парсинг JSON формата (альтернативный)."""
        ir: List[IR] = []
        
        for item in data:
            if 'op' in item:
                op = str(item['op']).upper()
                if op not in OP_BY_NAME:
                    raise ValueError(f"Неизвестная операция: {op}")
                A = OP_BY_NAME[op]
            else:
                A = int(item.get('A', 0))
            
            B = int(item.get('B', 0))
            C = item.get('C')
            D = item.get('D')
            
            # Определяем размер команды
            op_name = NAME_BY_OP.get(A, '')
            size = 5 if op_name in ['ST', 'OR'] else 4
            
            ir.append(IR(
                A=A,
                B=B,
                C=int(C) if C is not None else None,
                D=int(D) if D is not None else None,
                size=size
            ))
        
        return ir
    
    def encode_one(self, ir: IR) -> bytes:
        """Кодирование одной инструкции в бинарный формат."""
        if ir.A == 227:  # LDC
            # A(8) | B(19) | C(4)
            value = 0
            value = set_bits(value, 0, 7, ir.A)    # биты 0-7
            value = set_bits(value, 8, 26, ir.B)   # биты 8-26
            value = set_bits(value, 27, 30, ir.C or 0)  # биты 27-30
            return value.to_bytes(4, 'little')
        
        elif ir.A == 143:  # LD
            # A(8) | B(13) | C(4) | D(4)
            value = 0
            value = set_bits(value, 0, 7, ir.A)    # биты 0-7
            value = set_bits(value, 8, 20, ir.B)   # биты 8-20
            value = set_bits(value, 21, 24, ir.C or 0)  # биты 21-24
            value = set_bits(value, 25, 28, ir.D or 0)  # биты 25-28
            return value.to_bytes(4, 'little')
        
        elif ir.A == 3:  # ST
            # A(8) | B(21) | C(4)
            value = 0
            value = set_bits(value, 0, 7, ir.A)    # биты 0-7
            value = set_bits(value, 8, 28, ir.B)   # биты 8-28
            value = set_bits(value, 29, 32, ir.C or 0)  # биты 29-32
            return value.to_bytes(5, 'little')
        
        elif ir.A == 48:  # OR
            # A(8) | B(4) | C(4) | D(21)
            value = 0
            value = set_bits(value, 0, 7, ir.A)    # биты 0-7
            value = set_bits(value, 8, 11, ir.B)   # биты 8-11
            value = set_bits(value, 12, 15, ir.C or 0)  # биты 12-15
            value = set_bits(value, 16, 36, ir.D or 0)  # биты 16-36
            return value.to_bytes(5, 'little')
        
        else:
            # Для ADD/SUB используем упрощенный формат
            return bytes([ir.A, ir.B, ir.C or 0, ir.D or 0])
    
    def encode(self, ir_list: List[IR]) -> bytes:
        """Кодирование списка инструкций."""
        out = bytearray()
        for instr in ir_list:
            out += self.encode_one(instr)
        return bytes(out)
    
    def decode_one(self, data: bytes) -> IR:
        """Декодирование одной инструкции."""
        if len(data) == 4:
            value = int.from_bytes(data, 'little')
            A = get_bits(value, 0, 7)
            
            if A == 227:  # LDC
                B = get_bits(value, 8, 26)
                C = get_bits(value, 27, 30)
                return IR(A=A, B=B, C=C, size=4)
            
            elif A == 143:  # LD
                B = get_bits(value, 8, 20)
                C = get_bits(value, 21, 24)
                D = get_bits(value, 25, 28)
                return IR(A=A, B=B, C=C, D=D, size=4)
        
        elif len(data) == 5:
            value = int.from_bytes(data, 'little')
            A = get_bits(value, 0, 7)
            
            if A == 3:  # ST
                B = get_bits(value, 8, 28)
                C = get_bits(value, 29, 32)
                return IR(A=A, B=B, C=C, size=5)
            
            elif A == 48:  # OR
                B = get_bits(value, 8, 11)
                C = get_bits(value, 12, 15)
                D = get_bits(value, 16, 36)
                return IR(A=A, B=B, C=C, D=D, size=5)
        
        # Для простых команд
        elif len(data) == 1:
            return IR(A=data[0], size=1)
        
        raise ValueError("Невозможно декодировать инструкцию")

# =============================
# Интерпретатор
# =============================

class UVM:
    """Учебная Виртуальная Машина."""
    def __init__(self, data_mem_size: int = 1<<16, reg_count: int = 32):
        self.code: bytes = b''
        self.pc: int = 0
        self.data: List[int] = [0] * data_mem_size
        self.reg: List[int] = [0] * reg_count
        self.halted: bool = False
        self.asm = Assembler()
    
    def load_code(self, code: bytes):
        self.code = bytes(code)
        self.pc = 0
        self.halted = False
    
    def reset(self):
        """Сброс состояния ВМ."""
        self.pc = 0
        self.halted = False
        self.reg = [0] * len(self.reg)
        self.data = [0] * len(self.data)
    
    def fetch_instr(self) -> Optional[bytes]:
        """Извлечение следующей инструкции."""
        if self.pc >= len(self.code):
            return None
        
        # Проверяем первый байт, чтобы определить размер
        if self.pc < len(self.code):
            A = self.code[self.pc]
            if A in [3, 48]:  # 5-байтовые инструкции
                if self.pc + 5 <= len(self.code):
                    instr = self.code[self.pc:self.pc+5]
                    self.pc += 5
                    return instr
            elif A in [227, 143]:  # 4-байтовые инструкции
                if self.pc + 4 <= len(self.code):
                    instr = self.code[self.pc:self.pc+4]
                    self.pc += 4
                    return instr
            else:  # Простые 1-байтовые инструкции
                instr = self.code[self.pc:self.pc+1]
                self.pc += 1
                return instr
        
        return None
    
    def step(self) -> bool:
        """Выполнение одной инструкции."""
        if self.halted:
            return False
        
        instr_bytes = self.fetch_instr()
        if not instr_bytes:
            self.halted = True
            return False
        
        ir = self.asm.decode_one(instr_bytes)
        
        # Выполнение инструкции
        if ir.A == 227:  # LDC: reg[C] = B
            if ir.C is not None:
                self.reg[ir.C] = ir.B
        
        elif ir.A == 143:  # LD: reg[D] = mem[reg[C] + B]
            if ir.C is not None and ir.D is not None:
                addr = self.reg[ir.C] + ir.B
                if 0 <= addr < len(self.data):
                    self.reg[ir.D] = self.data[addr]
        
        elif ir.A == 3:  # ST: mem[B] = reg[C]
            if ir.C is not None:
                if 0 <= ir.B < len(self.data):
                    self.data[ir.B] = self.reg[ir.C]
        
        elif ir.A == 48:  # OR: reg[B] = reg[C] | mem[D]
            if ir.B is not None and ir.C is not None and ir.D is not None:
                if 0 <= ir.D < len(self.data):
                    self.reg[ir.B] = self.reg[ir.C] | self.data[ir.D]
        
        elif ir.A == 200:  # ADD (дополнительная)
            if ir.B is not None and ir.C is not None:
                self.reg[ir.B] = (self.reg[ir.B] + self.reg[ir.C]) & 0xFFFFFFFF
        
        elif ir.A == 201:  # SUB (дополнительная)
            if ir.B is not None and ir.C is not None:
                self.reg[ir.B] = (self.reg[ir.B] - self.reg[ir.C]) & 0xFFFFFFFF
        
        else:
            # Неизвестная инструкция
            self.halted = True
            return False
        
        return True
    
    def run(self, max_steps: int = 10000) -> int:
        """Выполнение программы."""
        steps = 0
        while not self.halted and steps < max_steps:
            if not self.step():
                break
            steps += 1
        return steps

# =============================
# Утилиты печати и дампов
# =============================

def pretty_ir(ir_list: List[IR]) -> str:
    lines: List[str] = []
    for i, ir in enumerate(ir_list):
        op_name = NAME_BY_OP.get(ir.A, f"UNK({ir.A})")
        fields = []
        
        if ir.A == 227:  # LDC
            fields.append(f"B={ir.B}")
            if ir.C is not None:
                fields.append(f"C={ir.C}")
        elif ir.A == 143:  # LD
            fields.append(f"B={ir.B}")
            if ir.C is not None:
                fields.append(f"C={ir.C}")
            if ir.D is not None:
                fields.append(f"D={ir.D}")
        elif ir.A == 3:  # ST
            fields.append(f"B={ir.B}")
            if ir.C is not None:
                fields.append(f"C={ir.C}")
        elif ir.A == 48:  # OR
            fields.append(f"B={ir.B}")
            if ir.C is not None:
                fields.append(f"C={ir.C}")
            if ir.D is not None:
                fields.append(f"D={ir.D}")
        elif ir.A in [200, 201]:  # ADD/SUB
            fields.append(f"B={ir.B}")
            if ir.C is not None:
                fields.append(f"C={ir.C}")
        
        lines.append(f"{i:03}: {op_name} {', '.join(fields)}")
    return '\n'.join(lines)


def hexdump(code: bytes) -> str:
    return ' '.join(f"{b:02X}" for b in code)


def dump_csv(data: List[int], start: int, end: int, path: str):
    """Дамп памяти в CSV."""
    if start > end:
        start, end = end, start
    
    with open(path, 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(['addr', 'value'])
        for addr in range(start, end + 1):
            writer.writerow([addr, data[addr]])


def dump_json(data: List[int], start: int, end: int, path: str):
    """Дамп памяти в JSON."""
    if start > end:
        start, end = end, start
    
    result = {
        "memory": [
            {"addr": addr, "value": data[addr]}
            for addr in range(start, end + 1)
        ]
    }
    
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(result, f, indent=2)

# =============================
# Tkinter GUI
# =============================

def run_gui():
    """Запуск GUI на Tkinter."""
    try:
        import tkinter as tk
        from tkinter import ttk, filedialog, messagebox, scrolledtext
    except ImportError:
        print("Tkinter не установлен. Установите его для использования GUI.")
        print("На Ubuntu/Debian: sudo apt-get install python3-tk")
        print("На Windows: обычно установлен по умолчанию")
        return
    
    class UVMGUI:
        def __init__(self, root):
            self.root = root
            self.root.title("УВМ - Учебная Виртуальная Машина")
            self.root.geometry("1200x800")
            
            # Создаем ВМ
            self.vm = UVM()
            
            # Создаем интерфейс
            self.create_widgets()
            
        def create_widgets(self):
            # Главный фрейм
            main_frame = ttk.Frame(self.root, padding="10")
            main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
            
            # Настройка grid
            self.root.columnconfigure(0, weight=1)
            self.root.rowconfigure(0, weight=1)
            main_frame.columnconfigure(1, weight=1)
            main_frame.rowconfigure(1, weight=1)
            
            # Панель инструментов
            toolbar = ttk.Frame(main_frame)
            toolbar.grid(row=0, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(0, 10))
            
            ttk.Button(toolbar, text="Загрузить CSV", command=self.load_csv).pack(side=tk.LEFT, padx=2)
            ttk.Button(toolbar, text="Загрузить JSON", command=self.load_json).pack(side=tk.LEFT, padx=2)
            ttk.Button(toolbar, text="Сохранить программу", command=self.save_program).pack(side=tk.LEFT, padx=2)
            ttk.Button(toolbar, text="Выполнить", command=self.run_program).pack(side=tk.LEFT, padx=2)
            ttk.Button(toolbar, text="Шаг", command=self.step_program).pack(side=tk.LEFT, padx=2)
            ttk.Button(toolbar, text="Сброс", command=self.reset_vm).pack(side=tk.LEFT, padx=2)
            ttk.Button(toolbar, text="Сохранить дамп", command=self.save_dump).pack(side=tk.LEFT, padx=2)
            
            # Редактор кода
            code_frame = ttk.LabelFrame(main_frame, text="Исходный код (CSV)", padding="5")
            code_frame.grid(row=1, column=0, sticky=(tk.W, tk.E, tk.N, tk.S), padx=(0, 5))
            code_frame.columnconfigure(0, weight=1)
            code_frame.rowconfigure(0, weight=1)
            
            self.code_text = scrolledtext.ScrolledText(code_frame, width=40, height=30)
            self.code_text.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
            
            # Загружаем пример по умолчанию
            default_code = """op,B,C,D
LDC,100,1,
LDC,200,2,
LDC,59,3,
ST,150,3,
LDC,0,4,
LDC,7,5,
LDC,1,6,
LABEL,loop,,
LD,0,1,7,
OR,7,7,150,
ST,0,1,7,
ADD,1,6,1,
ADD,4,6,4,
SUB,5,6,5,
LD,0,5,8,
ST,0,8,"""
            self.code_text.insert("1.0", default_code)
            
            # Панель вывода
            output_frame = ttk.LabelFrame(main_frame, text="Вывод", padding="5")
            output_frame.grid(row=1, column=1, sticky=(tk.W, tk.E, tk.N, tk.S))
            output_frame.columnconfigure(0, weight=1)
            output_frame.rowconfigure(0, weight=1)
            
            self.output_text = scrolledtext.ScrolledText(output_frame, width=60, height=30)
            self.output_text.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
            
            # Панель состояния
            status_frame = ttk.Frame(main_frame)
            status_frame.grid(row=2, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(10, 0))
            
            self.status_label = ttk.Label(status_frame, text="Готов")
            self.status_label.pack(side=tk.LEFT)
            
            # Панель памяти
            memory_frame = ttk.LabelFrame(main_frame, text="Память (0-50)", padding="5")
            memory_frame.grid(row=3, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(10, 0))
            
            self.memory_text = scrolledtext.ScrolledText(memory_frame, width=120, height=10)
            self.memory_text.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
            memory_frame.columnconfigure(0, weight=1)
            memory_frame.rowconfigure(0, weight=1)
            
        def load_csv(self):
            filepath = filedialog.askopenfilename(
                title="Выберите CSV файл",
                filetypes=[("CSV files", "*.csv"), ("All files", "*.*")]
            )
            if filepath:
                try:
                    with open(filepath, 'r', encoding='utf-8') as f:
                        content = f.read()
                    self.code_text.delete("1.0", tk.END)
                    self.code_text.insert("1.0", content)
                    self.status_label.config(text=f"Загружен: {os.path.basename(filepath)}")
                except Exception as e:
                    messagebox.showerror("Ошибка", f"Не удалось загрузить файл: {e}")
        
        def load_json(self):
            filepath = filedialog.askopenfilename(
                title="Выберите JSON файл",
                filetypes=[("JSON files", "*.json"), ("All files", "*.*")]
            )
            if filepath:
                try:
                    with open(filepath, 'r', encoding='utf-8') as f:
                        data = json.load(f)
                    # Конвертируем JSON в CSV для отображения
                    csv_lines = ["op,B,C,D"]
                    for item in data:
                        if 'op' in item:
                            line = f"{item['op']},{item.get('B', '')},{item.get('C', '')},{item.get('D', '')}"
                        else:
                            line = f",{item.get('A', '')},{item.get('B', '')},{item.get('C', '')},{item.get('D', '')}"
                        csv_lines.append(line)
                    
                    self.code_text.delete("1.0", tk.END)
                    self.code_text.insert("1.0", "\n".join(csv_lines))
                    self.status_label.config(text=f"Загружен: {os.path.basename(filepath)}")
                except Exception as e:
                    messagebox.showerror("Ошибка", f"Не удалось загрузить файл: {e}")
        
        def save_program(self):
            filepath = filedialog.asksaveasfilename(
                title="Сохранить программу",
                defaultextension=".csv",
                filetypes=[("CSV files", "*.csv"), ("All files", "*.*")]
            )
            if filepath:
                try:
                    content = self.code_text.get("1.0", tk.END)
                    with open(filepath, 'w', encoding='utf-8') as f:
                        f.write(content)
                    self.status_label.config(text=f"Сохранено: {os.path.basename(filepath)}")
                except Exception as e:
                    messagebox.showerror("Ошибка", f"Не удалось сохранить файл: {e}")
        
        def run_program(self):
            try:
                content = self.code_text.get("1.0", tk.END)
                
                # Парсинг и ассемблирование
                asm = Assembler()
                ir = asm.parse_csv(content)
                code = asm.encode(ir)
                
                # Загрузка и выполнение
                self.vm.reset()
                self.vm.load_code(code)
                steps = self.vm.run()
                
                # Вывод результатов
                self.output_text.delete("1.0", tk.END)
                self.output_text.insert("1.0", f"Выполнено инструкций: {steps}\n\n")
                self.output_text.insert(tk.END, "Промежуточное представление:\n")
                self.output_text.insert(tk.END, pretty_ir(ir) + "\n\n")
                self.output_text.insert(tk.END, "Байт-код:\n")
                self.output_text.insert(tk.END, hexdump(code) + "\n")
                
                # Обновление отображения памяти
                self.update_memory_display()
                
                self.status_label.config(text=f"Выполнено: {steps} инструкций")
                
            except Exception as e:
                messagebox.showerror("Ошибка", str(e))
        
        def step_program(self):
            try:
                if not self.vm.code:
                    content = self.code_text.get("1.0", tk.END)
                    asm = Assembler()
                    ir = asm.parse_csv(content)
                    code = asm.encode(ir)
                    self.vm.load_code(code)
                
                if not self.vm.halted:
                    self.vm.step()
                    self.output_text.delete("1.0", tk.END)
                    self.output_text.insert("1.0", f"PC: {self.vm.pc}\n")
                    self.output_text.insert(tk.END, f"Halted: {self.vm.halted}\n\n")
                    
                    # Показать регистры
                    self.output_text.insert(tk.END, "Регистры (0-15):\n")
                    for i in range(16):
                        self.output_text.insert(tk.END, f"R{i:2}: {self.vm.reg[i]:10}  ")
                        if (i + 1) % 4 == 0:
                            self.output_text.insert(tk.END, "\n")
                    
                    self.update_memory_display()
                    self.status_label.config(text=f"Выполнен шаг, PC={self.vm.pc}")
                else:
                    self.status_label.config(text="Программа завершена")
                    
            except Exception as e:
                messagebox.showerror("Ошибка", str(e))
        
        def reset_vm(self):
            self.vm.reset()
            self.output_text.delete("1.0", tk.END)
            self.output_text.insert("1.0", "ВМ сброшена\n")
            self.update_memory_display()
            self.status_label.config(text="ВМ сброшена")
        
        def save_dump(self):
            filepath = filedialog.asksaveasfilename(
                title="Сохранить дамп памяти",
                defaultextension=".csv",
                filetypes=[("CSV files", "*.csv"), ("JSON files", "*.json"), ("All files", "*.*")]
            )
            if filepath:
                try:
                    if filepath.endswith('.json'):
                        dump_json(self.vm.data, 0, 127, filepath)
                    else:
                        dump_csv(self.vm.data, 0, 127, filepath)
                    self.status_label.config(text=f"Дамп сохранен: {os.path.basename(filepath)}")
                except Exception as e:
                    messagebox.showerror("Ошибка", f"Не удалось сохранить дамп: {e}")
        
        def update_memory_display(self):
            """Обновление отображения памяти."""
            self.memory_text.delete("1.0", tk.END)
            
            # Показываем первые 50 ячеек
            for addr in range(0, 51, 5):
                line = f"{addr:3}: "
                for i in range(5):
                    if addr + i < len(self.vm.data):
                        line += f"{self.vm.data[addr + i]:8} "
                self.memory_text.insert(tk.END, line + "\n")
    
    root = tk.Tk()
    app = UVMGUI(root)
    root.mainloop()

# =============================
# Web/WASM версия (PyScript)
# =============================

def create_web_version():
    """Создание файлов для Web/WASM версии."""
    web_dir = "web"
    os.makedirs(web_dir, exist_ok=True)
    
    # HTML файл с PyScript
    html_content = """<!DOCTYPE html>
<html lang="ru">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>УВМ - Web версия</title>
    <link rel="stylesheet" href="https://pyscript.net/releases/2024.1.1/core.css">
    <script type="module" src="https://pyscript.net/releases/2024.1.1/core.js"></script>
    <style>
        body {
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            max-width: 1200px;
            margin: 0 auto;
            padding: 20px;
            background: #f5f5f5;
        }
        .container {
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 20px;
            margin-top: 20px;
        }
        .panel {
            background: white;
            border-radius: 8px;
            padding: 20px;
            box-shadow: 0 2px 10px rgba(0,0,0,0.1);
        }
        textarea, pre {
            width: 100%;
            min-height: 300px;
            font-family: 'Courier New', monospace;
            font-size: 14px;
            padding: 10px;
            border: 1px solid #ddd;
            border-radius: 4px;
            background: #fafafa;
        }
        button {
            background: #4CAF50;
            color: white;
            border: none;
            padding: 10px 20px;
            border-radius: 4px;
            cursor: pointer;
            margin: 5px;
            font-size: 14px;
        }
        button:hover {
            background: #45a049;
        }
        .status {
            margin: 10px 0;
            padding: 10px;
            background: #e8f5e8;
            border-radius: 4px;
        }
        h1, h2 {
            color: #333;
        }
    </style>
</head>
<body>
    <h1>📟 Учебная Виртуальная Машина (Web версия)</h1>
    
    <div class="container">
        <div class="panel">
            <h2>Исходный код (CSV)</h2>
            <textarea id="code" rows="15">op,B,C,D
LDC,100,1,
LDC,200,2,
LDC,59,3,
ST,150,3,
LDC,0,4,
LDC,7,5,
LDC,1,6,
LD,0,1,7,
OR,7,7,150,
ST,0,1,7</textarea>
            
            <div>
                <button id="run-btn" py-click="run_program">▶ Выполнить</button>
                <button id="step-btn" py-click="step_program">⏭ Шаг</button>
                <button id="reset-btn" py-click="reset_vm">🔄 Сброс</button>
            </div>
            
            <div class="status" id="status">Готов к выполнению</div>
        </div>
        
        <div class="panel">
            <h2>Вывод</h2>
            <pre id="output"></pre>
            
            <h2>Память (0-50)</h2>
            <pre id="memory"></pre>
        </div>
    </div>
    
    <py-script>
import csv
import io
import json

# Импортируем функции из основного модуля
def set_bits(value, start, end, field):
    width = end - start + 1
    mask = ((1 << width) - 1) << start
    return (value & ~mask) | ((field & ((1 << width) - 1)) << start)

def get_bits(value, start, end):
    width = end - start + 1
    return (value >> start) & ((1 << width) - 1)

OP_BY_NAME = {'LDC': 227, 'LD': 143, 'ST': 3, 'OR': 48}
NAME_BY_OP = {v: k for k, v in OP_BY_NAME.items()}

class Assembler:
    def parse_csv(self, csv_content):
        import io
        ir = []
        reader = csv.DictReader(io.StringIO(csv_content))
        
        for row in reader:
            op = row.get('op', '').upper()
            if op not in OP_BY_NAME:
                raise ValueError(f"Неизвестная операция: {op}")
            
            A = OP_BY_NAME[op]
            B = int(row.get('B', 0))
            C = row.get('C')
            D = row.get('D')
            
            size = 5 if op in ['ST', 'OR'] else 4
            
            ir.append({
                'A': A, 'B': B, 
                'C': int(C) if C is not None else None,
                'D': int(D) if D is not None else None,
                'size': size
            })
        
        return ir
    
    def encode_one(self, instr):
        A = instr['A']
        B = instr['B']
        C = instr['C'] or 0
        D = instr['D'] or 0
        
        if A == 227:  # LDC
            value = 0
            value = set_bits(value, 0, 7, A)
            value = set_bits(value, 8, 26, B)
            value = set_bits(value, 27, 30, C)
            return value.to_bytes(4, 'little')
        
        elif A == 143:  # LD
            value = 0
            value = set_bits(value, 0, 7, A)
            value = set_bits(value, 8, 20, B)
            value = set_bits(value, 21, 24, C)
            value = set_bits(value, 25, 28, D)
            return value.to_bytes(4, 'little')
        
        elif A == 3:  # ST
            value = 0
            value = set_bits(value, 0, 7, A)
            value = set_bits(value, 8, 28, B)
            value = set_bits(value, 29, 32, C)
            return value.to_bytes(5, 'little')
        
        elif A == 48:  # OR
            value = 0
            value = set_bits(value, 0, 7, A)
            value = set_bits(value, 8, 11, B)
            value = set_bits(value, 12, 15, C)
            value = set_bits(value, 16, 36, D)
            return value.to_bytes(5, 'little')
        
        return bytes()
    
    def encode(self, ir_list):
        out = bytearray()
        for instr in ir_list:
            out += self.encode_one(instr)
        return bytes(out)

class UVM:
    def __init__(self, data_mem_size=65536, reg_count=32):
        self.code = b''
        self.pc = 0
        self.data = [0] * data_mem_size
        self.reg = [0] * reg_count
        self.halted = False
        self.asm = Assembler()
    
    def load_code(self, code):
        self.code = bytes(code)
        self.pc = 0
        self.halted = False
    
    def reset(self):
        self.pc = 0
        self.halted = False
        self.reg = [0] * len(self.reg)
        self.data = [0] * len(self.data)
    
    def fetch_instr(self):
        if self.pc >= len(self.code):
            return None
        
        A = self.code[self.pc]
        if A in [3, 48]:
            if self.pc + 5 <= len(self.code):
                instr = self.code[self.pc:self.pc+5]
                self.pc += 5
                return instr
        elif A in [227, 143]:
            if self.pc + 4 <= len(self.code):
                instr = self.code[self.pc:self.pc+4]
                self.pc += 4
                return instr
        
        return None
    
    def step(self):
        if self.halted:
            return False
        
        instr_bytes = self.fetch_instr()
        if not instr_bytes:
            self.halted = True
            return False
        
        # Декодирование (упрощенное)
        if len(instr_bytes) == 4:
            value = int.from_bytes(instr_bytes, 'little')
            A = get_bits(value, 0, 7)
            
            if A == 227:  # LDC
                B = get_bits(value, 8, 26)
                C = get_bits(value, 27, 30)
                self.reg[C] = B
            
            elif A == 143:  # LD
                B = get_bits(value, 8, 20)
                C = get_bits(value, 21, 24)
                D = get_bits(value, 25, 28)
                addr = self.reg[C] + B
                if 0 <= addr < len(self.data):
                    self.reg[D] = self.data[addr]
        
        elif len(instr_bytes) == 5:
            value = int.from_bytes(instr_bytes, 'little')
            A = get_bits(value, 0, 7)
            
            if A == 3:  # ST
                B = get_bits(value, 8, 28)
                C = get_bits(value, 29, 32)
                if 0 <= B < len(self.data):
                    self.data[B] = self.reg[C]
            
            elif A == 48:  # OR
                B = get_bits(value, 8, 11)
                C = get_bits(value, 12, 15)
                D = get_bits(value, 16, 36)
                if 0 <= D < len(self.data):
                    self.reg[B] = self.reg[C] | self.data[D]
        
        return True
    
    def run(self, max_steps=10000):
        steps = 0
        while not self.halted and steps < max_steps:
            if not self.step():
                break
            steps += 1
        return steps

# Глобальный экземпляр ВМ
vm = UVM()

def update_status(msg):
    Element('status').write(msg)

def update_output(msg):
    Element('output').write(msg)

def update_memory():
    memory_text = "Адрес: значение\\n"
    for addr in range(0, 51, 5):
        line = f"{addr:3}: "
        for i in range(5):
            if addr + i < len(vm.data):
                line += f"{vm.data[addr + i]:8} "
        memory_text += line + "\\n"
    Element('memory').write(memory_text)

def run_program():
    try:
        code_text = Element('code').value
        asm = Assembler()
        ir = asm.parse_csv(code_text)
        code = asm.encode(ir)
        
        vm.reset()
        vm.load_code(code)
        steps = vm.run()
        
        output = f"Выполнено инструкций: {steps}\\n\\n"
        output += "Промежуточное представление:\\n"
        for i, instr in enumerate(ir):
            op_name = NAME_BY_OP.get(instr['A'], f"UNK({instr['A']})")
            output += f"{i:03}: {op_name} B={instr['B']}"
            if instr['C'] is not None:
                output += f", C={instr['C']}"
            if instr['D'] is not None:
                output += f", D={instr['D']}"
            output += "\\n"
        
        update_output(output)
        update_memory()
        update_status(f"Выполнено: {steps} инструкций")
        
    except Exception as e:
        update_output(f"Ошибка: {e}")
        update_status("Ошибка выполнения")

def step_program():
    try:
        if not vm.code:
            code_text = Element('code').value
            asm = Assembler()
            ir = asm.parse_csv(code_text)
            code = asm.encode(ir)
            vm.load_code(code)
        
        if not vm.halted:
            vm.step()
            output = f"PC: {vm.pc}\\n"
            output += f"Halted: {vm.halted}\\n\\n"
            output += "Регистры (0-7):\\n"
            for i in range(8):
                output += f"R{i}: {vm.reg[i]:10}  "
                if (i + 1) % 4 == 0:
                    output += "\\n"
            
            update_output(output)
            update_memory()
            update_status(f"Выполнен шаг, PC={vm.pc}")
        else:
            update_status("Программа завершена")
            
    except Exception as e:
        update_output(f"Ошибка: {e}")
        update_status("Ошибка выполнения")

def reset_vm():
    vm.reset()
    update_output("ВМ сброшена\\n")
    update_memory()
    update_status("ВМ сброшена")
    </py-script>
</body>
</html>"""
    
    with open(os.path.join(web_dir, "index.html"), "w", encoding="utf-8") as f:
        f.write(html_content)
    
    print(f"Web версия создана в папке {web_dir}/")
    print(f"Откройте файл {web_dir}/index.html в браузере")

# =============================
# CLI
# =============================

def create_test_files():
    """Создание тестовых файлов из спецификации."""
    import os
    
    # Создаем папку examples если её нет
    os.makedirs("examples", exist_ok=True)
    
    # Тест 1: LDC (A=227, B=222, C=5)
    with open('examples/test_ldc.csv', 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(['op', 'B', 'C'])
        writer.writerow(['LDC', 222, 5])
    
    # Тест 2: LD (A=143, B=168, C=10, D=12)
    with open('examples/test_ld.csv', 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(['op', 'B', 'C', 'D'])
        writer.writerow(['LD', 168, 10, 12])
    
    # Тест 3: ST (A=3, B=446, C=0)
    with open('examples/test_st.csv', 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(['op', 'B', 'C'])
        writer.writerow(['ST', 446, 0])
    
    # Тест 4: OR (A=48, B=3, C=11, D=150)
    with open('examples/test_or.csv', 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(['op', 'B', 'C', 'D'])
        writer.writerow(['OR', 3, 11, 150])
    
    # Пример программы для этапа 5: побитовое ИЛИ над вектором длины 7
    vector_program = """op,B,C,D
LDC,100,1,
LDC,101,2,
LDC,102,3,
LDC,103,4,
LDC,104,5,
LDC,105,6,
LDC,106,7,
LDC,59,10,
ST,150,10,
LDC,0,20,
LDC,7,21,
LDC,1,22,
LD,0,1,30,
OR,30,30,150,
ST,0,1,30,
ADD,1,22,1,
ADD,20,22,20,
SUB,21,22,21,
LD,0,21,31,
ST,0,31,"""
    
    with open('examples/vector_or.csv', 'w', newline='', encoding='utf-8') as f:
        f.write(vector_program)
    
    # Три примера вычислений
    example1 = """op,B,C,D
LDC,10,1,
LDC,20,2,
LDC,30,3,
ADD,1,2,1,
ADD,1,3,1,
ST,200,1,"""
    
    with open('examples/sum3.csv', 'w', newline='', encoding='utf-8') as f:
        f.write(example1)
    
    example2 = """op,B,C,D
LDC,100,1,
LDC,50,2,
SUB,1,2,1,
ST,201,1,"""
    
    with open('examples/subtract.csv', 'w', newline='', encoding='utf-8') as f:
        f.write(example2)
    
    example3 = """op,B,C,D
LDC,255,1,
LDC,170,2,
ST,150,2,
OR,1,1,150,
ST,202,1,"""
    
    with open('examples/bitwise.csv', 'w', newline='', encoding='utf-8') as f:
        f.write(example3)
    
    print("Тестовые файлы созданы в папке examples/")

def cli(argv=None):
    parser = argparse.ArgumentParser(
        prog='uvm',
        description='Учебная Виртуальная Машина - ассемблер и интерпретатор'
    )
    subparsers = parser.add_subparsers(dest='command', required=True)
    
    # Парсер для ассемблирования
    asm_parser = subparsers.add_parser('assemble', help='Ассемблировать программу')
    asm_parser.add_argument('src', help='Исходный файл (CSV или JSON)')
    asm_parser.add_argument('out', help='Выходной бинарный файл')
    asm_parser.add_argument('--test', action='store_true', help='Тестовый вывод')
    asm_parser.add_argument('--bytes', action='store_true', help='Вывод байт-кода')
    asm_parser.add_argument('--format', choices=['csv', 'json'], default='csv',
                          help='Формат исходного файла')
    
    # Парсер для запуска
    run_parser = subparsers.add_parser('run', help='Запустить программу')
    run_parser.add_argument('bin', help='Бинарный файл программы')
    run_parser.add_argument('--dump-json', help='Путь для JSON дампа памяти')
    run_parser.add_argument('--dump-csv', help='Путь для CSV дампа памяти')
    run_parser.add_argument('--range', default='0:127', help='Диапазон адресов (A:B)')
    run_parser.add_argument('--test', action='store_true', help='Тестовый вывод')
    
    # Парсер для GUI
    gui_parser = subparsers.add_parser('gui', help='Запустить GUI (Tkinter)')
    
    # Парсер для Web версии
    web_parser = subparsers.add_parser('web', help='Создать Web/WASM версию')
    
    # Парсер для создания тестов
    test_parser = subparsers.add_parser('create-tests', help='Создать тестовые файлы')
    
    # Парсер для сборки
    build_parser = subparsers.add_parser('build', help='Сборка дистрибутивов')
    build_parser.add_argument('--all', action='store_true', help='Собрать все версии')
    
    args = parser.parse_args(argv)
    
    if args.command == 'create-tests':
        create_test_files()
        return
    
    if args.command == 'web':
        create_web_version()
        return
    
    if args.command == 'gui':
        run_gui()
        return
    
    if args.command == 'build':
        if args.all:
            print("Сборка дистрибутивов...")
            
            # 1. Создание Web версии
            create_web_version()
            
            # 2. Создание исполняемого файла с PyInstaller
            try:
                import subprocess
                print("\nСоздание исполняемого файла с PyInstaller...")
                subprocess.check_call([sys.executable, "-m", "pip", "install", "pyinstaller"])
                
                # Создаем временный файл для сборки
                with open("uvm_build.py", "w", encoding="utf-8") as f:
                    f.write("""
#!/usr/bin/env python3
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from uvm_complete import cli
if __name__ == "__main__":
    cli()
""")
                
                subprocess.check_call(["pyinstaller", "--onefile", "--name=uvm", "uvm_build.py"])
                os.remove("uvm_build.py")
                print("Исполняемый файл создан: dist/uvm")
                
            except ImportError:
                print("PyInstaller не установлен. Установите: pip install pyinstaller")
            except Exception as e:
                print(f"Ошибка при сборке: {e}")
            
            print("\nДистрибутивы созданы:")
            print("1. Web версия: папка web/")
            print("2. Исполняемый файл: dist/uvm (или dist/uvm.exe на Windows)")
            print("3. Исходный код: uvm_complete.py")
        
        else:
            print("Используйте --all для сборки всех версий")
        
        return
    
    if args.command == 'assemble':
        # Чтение исходного файла
        with open(args.src, 'r', encoding='utf-8') as f:
            content = f.read()
        
        asm = Assembler()
        
        if args.format == 'csv':
            ir = asm.parse_csv(content)
        else:  # JSON
            data = json.loads(content)
            ir = asm.parse_json(data)
        
        # Кодирование
        code = asm.encode(ir)
        
        # Сохранение
        with open(args.out, 'wb') as f:
            f.write(code)
        
        print(f"Ассемблировано команд: {len(ir)}")
        
        if args.test:
            print("\nПромежуточное представление:")
            print(pretty_ir(ir))
        
        if args.bytes:
            print("\nБайт-код:")
            print(hexdump(code))
    
    elif args.command == 'run':
        # Загрузка бинарного файла
        with open(args.bin, 'rb') as f:
            code = f.read()
        
        # Создание и запуск ВМ
        vm = UVM()
        vm.load_code(code)
        steps = vm.run()
        
        if args.test:
            print(f"Выполнено инструкций: {steps}")
            print(f"Размер кода: {len(code)} байт")
            print(f"Значение в ячейке 0: {vm.data[0]}")
        
        # Дамп памяти
        start, end = map(int, args.range.split(':'))
        
        if args.dump_json:
            dump_json(vm.data, start, end, args.dump_json)
            print(f"JSON дамп сохранен в {args.dump_json}")
        
        if args.dump_csv:
            dump_csv(vm.data, start, end, args.dump_csv)
            print(f"CSV дамп сохранен в {args.dump_csv}")

# =============================
# Точка входа
# =============================

if __name__ == '__main__':
    cli()