# Учебная Виртуальная Машина (УВМ)

Полная реализация ассемблера и интерпретатора для учебной виртуальной машины с поддержкой всех этапов (1-6).

## Особенности
- Этап 1: Парсинг CSV/JSON, промежуточное представление
- Этап 2: Генерация машинного кода, тестовые последовательности
- Этап 3: Интерпретатор, модель памяти, команды LDC/LD/ST
- Этап 4: АЛУ с командой OR (побитовое ИЛИ)
- Этап 5: Примеры программ, тестовая задача
- Этап 6: Кроссплатформенное GUI (Tkinter, Web/WASM)

# Учебная Виртуальная Машина (УВМ)

Полная реализация ассемблера и интерпретатора для учебной виртуальной машины с поддержкой всех этапов (1-6).

## Быстрый старт
# 1. Создать тестовые файлы
python uvm_complete.py create-tests

# 2. Протестировать LDC команду
python uvm_complete.py assemble examples/test_ldc.csv test.bin --test

# 3. Запустить программу
python uvm_complete.py run test.bin --dump-csv output.csv --range 0:50 --test

# 4. Открыть GUI
python uvm_complete.py gui


## Этап 1-2: Ассемблер
Создание тестовых файлов
# Создает папку examples/ с тестовыми программами
python uvm_complete.py create-tests

##Ассемблирование из CSV
# Базовый синтаксис
python uvm_complete.py assemble <входной_файл.csv> <выходной_файл.bin> [опции]

# Примеры:
python uvm_complete.py assemble examples/test_ldc.csv ldc.bin
python uvm_complete.py assemble examples/test_ld.csv ld.bin
python uvm_complete.py assemble examples/test_st.csv st.bin
python uvm_complete.py assemble examples/test_or.csv or.bin

# С тестовым выводом (показывает IR)
python uvm_complete.py assemble examples/test_ldc.csv test.bin --test

# С выводом байт-кода
python uvm_complete.py assemble examples/test_ldc.csv test.bin --test --bytes

##Ассемблирование из JSON
# Создайте файл program.json
echo [ > program.json
echo "  {\"op\": \"LDC\", \"B\": 222, \"C\": 5}," >> program.json
echo "  {\"op\": \"ST\", \"B\": 100, \"C\": 5}" >> program.json
echo ] >> program.json

# Ассемблировать JSON
python uvm_complete.py assemble program.json program.bin --format json --test

##Проверка тестовых последовательностей
# Проверка всех тестовых команд из спецификации
python uvm_complete.py assemble examples/test_ldc.csv test1.bin --test --bytes
python uvm_complete.py assemble examples/test_ld.csv test2.bin --test --bytes  
python uvm_complete.py assemble examples/test_st.csv test3.bin --test --bytes
python uvm_complete.py assemble examples/test_or.csv test4.bin --test --bytes

 Ожидаемый вывод байт-кода:
 LDC: 0xE3, 0xDE, 0x00, 0x28
 LD:  0x8F, 0xA8, 0x40, 0x19
 ST:  0x03, 0xBE, 0x01, 0x00, 0x00
 OR:  0x30, 0xB3, 0x96, 0x00, 0x00
 
##Этап 3: Интерпретатор
Запуск программ
# Базовый синтаксис
python uvm_complete.py run <файл.bin> [опции]

# Простой запуск
python uvm_complete.py run test.bin

# С тестовым выводом (показывает статистику)
python uvm_complete.py run test.bin --test

# С дампом памяти в CSV
python uvm_complete.py run test.bin --dump-csv memory.csv --range 0:127 --test

# С дампом памяти в JSON
python uvm_complete.py run test.bin --dump-json memory.json --range 0:50 --test

# С другим диапазоном адресов
python uvm_complete.py run test.bin --dump-csv dump.csv --range 100:200 --test

##Пример: Копирование массива
# Создайте файл copy_array.csv
echo op,B,C,D > copy_array.csv
echo LDC,10,1, >> copy_array.csv
echo LDC,20,2, >> copy_array.csv
echo LDC,4,3, >> copy_array.csv
echo ST,100,1, >> copy_array.csv
echo ST,104,2, >> copy_array.csv
echo ST,108,3, >> copy_array.csv
echo LD,0,1,4 >> copy_array.csv

# Ассемблировать и запустить
python uvm_complete.py assemble copy_array.csv copy.bin
python uvm_complete.py run copy.bin --dump-csv result.csv --range 100:120 --test

##Этап 4: АЛУ (команда OR)
Тестирование команды OR
# Тест из спецификации
python uvm_complete.py assemble examples/test_or.csv or_test.bin --test --bytes
python uvm_complete.py run or_test.bin --dump-csv or_result.csv --range 0:200 --test

# Простой пример OR
echo op,B,C,D > simple_or.csv
echo LDC,255,1, >> simple_or.csv
echo LDC,170,2, >> simple_or.csv
echo ST,100,2, >> simple_or.csv
echo OR,1,1,100 >> simple_or.csv

python uvm_complete.py assemble simple_or.csv simple_or.bin
python uvm_complete.py run simple_or.bin --dump-csv or_out.csv --range 0:150 --test

##Этап 5: Тестовая задача
Задача: Побитовое ИЛИ над вектором длины 7
# 1. Использовать готовый пример
python uvm_complete.py assemble examples/vector_or.csv vector.bin
python uvm_complete.py run vector.bin --dump-csv vector_result.csv --range 100:107 --test

# 2. Создать свою версию
echo op,B,C,D > my_vector.csv
echo LDC,10,1, >> my_vector.csv
echo LDC,20,2, >> my_vector.csv
echo LDC,30,3, >> my_vector.csv
echo LDC,40,4, >> my_vector.csv
echo LDC,50,5, >> my_vector.csv
echo LDC,60,6, >> my_vector.csv
echo LDC,70,7, >> my_vector.csv
echo LDC,59,10, >> my_vector.csv
echo ST,150,10, >> my_vector.csv
echo LDC,0,20, >> my_vector.csv
echo LDC,7,21, >> my_vector.csv
echo LDC,1,22, >> my_vector.csv
echo LD,0,1,30 >> my_vector.csv
echo OR,30,30,150 >> my_vector.csv

python uvm_complete.py assemble my_vector.csv my_vector.bin
python uvm_complete.py run my_vector.bin --dump-csv my_result.csv --range 0:200 --test

###Три примера вычислений
# Пример 1: Сумма трех чисел
python uvm_complete.py assemble examples/sum3.csv sum3.bin
python uvm_complete.py run sum3.bin --dump-csv sum_result.csv --range 200:202 --test

# Пример 2: Вычитание
python uvm_complete.py assemble examples/subtract.csv sub.bin
python uvm_complete.py run sub.bin --dump-csv sub_result.csv --range 200:202 --test

# Пример 3: Побитовые операции
python uvm_complete.py assemble examples/bitwise.csv bit.bin
python uvm_complete.py run bit.bin --dump-csv bit_result.csv --range 200:202 --test

##Этап 6: GUI и Web версии
Tkinter GUI (Windows/Linux/macOS)
# Запуск графического интерфейса
python uvm_complete.py gui

Возможности GUI:

    - Редактор исходного кода в CSV формате

    - Загрузка/сохранение программ

    - Пошаговое выполнение команд

    - Просмотр памяти и регистров в реальном времени

    - Сохранение дампов памяти в CSV/JSON

    - Визуализация состояния ВМ

###Web/WASM версия
# Создание Web версии
python uvm_complete.py web

# Затем откройте в браузере:
# file:///путь/к/проекту/web/index.html
# Или запустите локальный сервер:
python -m http.server 8000
# И откройте http://localhost:8000/web/

##Сборка дистрибутивов
# Собрать все версии (требует PyInstaller)
python uvm_complete.py build --all

# Создает:
# - web/          Web версия
# - dist/uvm      Исполняемый файл (Linux/macOS)
# - dist/uvm.exe  Исполняемый файл (Windows)

# Только Web версия
python uvm_complete.py web

# Только исполняемый файл (установите PyInstaller)
pip install pyinstaller
pyinstaller --onefile uvm_complete.py

###Форматы файлов
##CSV формат 
op,B,C,D
LDC,222,5,
LD,168,10,12
ST,446,0,
OR,3,11,150

##JSON формат
[
  {"op": "LDC", "B": 222, "C": 5},
  {"op": "LD", "B": 168, "C": 10, "D": 12},
  {"op": "ST", "B": 446, "C": 0},
  {"op": "OR", "B": 3, "C": 11, "D": 150}
]

##Поддерживаемые команды
Команда	Описание	Пример CSV	Пример JSON
LDC	Загрузка константы	LDC,222,5,	{"op": "LDC", "B": 222, "C": 5}
LD	Чтение из памяти	LD,168,10,12	{"op": "LD", "B": 168, "C": 10, "D": 12}
ST	Запись в память	ST,446,0,	{"op": "ST", "B": 446, "C": 0}
OR	Побитовое ИЛИ	OR,3,11,150	{"op": "OR", "B": 3, "C": 11, "D": 150}
ADD	Сложение (доп.)	ADD,1,2,3	{"op": "ADD", "B": 1, "C": 2, "D": 3}
SUB	Вычитание (доп.)	SUB,1,2,3	{"op": "SUB", "B": 1, "C": 2, "D": 3}

###Примеры программ
##1. Простая инициализация памяти
op,B,C,D
LDC,255,1,
ST,100,1,
LDC,170,2,
ST,101,2,
LD,0,1,3,
OR,3,3,101,
ST,102,3

##2. Обработка массива
op,B,C,D
LDC,100,1,
LDC,7,2,
LDC,0,3,
LDC,1,4,
LDC,59,5,
ST,200,5,
LD,0,1,6,
OR,6,6,200,
ST,0,1,6,
ADD,1,4,1,
ADD,3,4,3,
SUB,2,4,2,
LD,0,2,7,
ST,0,7

##3. Арифметические операции
op,B,C,D
LDC,10,1,
LDC,20,2,
LDC,30,3,
ADD,1,2,1,
ADD,1,3,1,
ST,300,1,
LDC,100,4,
SUB,4,1,4,
ST,301,4


### Требования
- Python 3.7+
- Для GUI: Tkinter (обычно установлен по умолчанию)
- Для Web версии: браузер с поддержкой WebAssembly

### Установка
# Клонирование репозитория
git clone <репозиторий>
cd uvm-project

