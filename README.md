# Сравнение строчного (PostgreSQL) и колоночного (ClickHouse) хранения данных

Курсовая работа: сравнительный бенчмарк PostgreSQL (row-oriented, OLTP) и ClickHouse (column-oriented, OLAP) на аналитических запросах, запросах с масштабированием и пакетной вставке.

## Что сравнивается

- **Типы запросов (Q1–Q7)**: point select, агрегация, агрегация с фильтром, count, join, сложный join, оконная функция.
- **Масштабирование (S1–S4, R1–R3)**: агрегация и range scan при 10K / 100K / 500K / 1M строк.
- **Пакетная вставка (Batch Insert)**: 1K / 2K / 3K / 5K / 7K / 10K / 50K строк — поиск порога, где меняется победитель.
- **Размер на диске**: сравнение занимаемого места.

Замеры выполняются последовательно и параллельно (5 потоков).

## Требования

- Docker (Docker Desktop для macOS/Windows)
- Python 3.10+
- `pip`

## Быстрый старт

```bash
# 1. Установить Python-зависимости
pip install -r requirements.txt

# 2. Создать .env из шаблона
cp .env.example .env

# 3. Поднять PostgreSQL и ClickHouse в Docker
docker compose up -d

# 4. Дождаться статуса healthy
docker compose ps

# 5. Наполнить таблицы 1M строк (детерминированно, seed=42)
python generate.py

# 6. Запустить бенчмарки
python q_times.py
python batch_insert.py

# 7. Построить графики
python q_times_vis.py
python batch_insert_vis.py
python sizes_vis.py