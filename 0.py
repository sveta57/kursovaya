# batch_insert_benchmark.py
# Отдельный бенчмарк пакетной вставки: PostgreSQL vs ClickHouse
# Таблица: fact_sales_insert_test
# Столбцы: sales_sk, sales_id, customer_sk, product_sk, store_sk,
#          salesperson_sk, campaign_sk, sales_date, total_amount

import psycopg2
from psycopg2.extras import execute_values
from clickhouse_driver import Client
import pandas as pd
import time
import statistics
import random
from datetime import datetime, timedelta

print("PostgreSQL vs ClickHouse — Batch Insert Benchmark")

# ------------------------------------------------------------
# Подключения
# ------------------------------------------------------------
pg_conn = psycopg2.connect(dbname="retail", user="svetashanaeva", host="localhost")
pg_cursor = pg_conn.cursor()
ch_client = Client(host='localhost')

# ------------------------------------------------------------
# Параметры таблицы
# ------------------------------------------------------------
PG_TABLE = "fact_sales_insert_test"
CH_TABLE = "retail.fact_sales_insert_test"

INSERT_COLUMNS = (
    "(sales_sk, sales_id, customer_sk, product_sk, store_sk, "
    "salesperson_sk, campaign_sk, sales_date, total_amount)"
)

# ------------------------------------------------------------
# Генератор пакета строк
# ------------------------------------------------------------
def generate_batch(start_sk: int, n_rows: int):
    """Генерирует n_rows строк, соответствующих схеме fact_sales_normalized."""
    base_date = datetime(2024, 6, 1, 0, 0, 0)
    rows = []
    for i in range(n_rows):
        sk = start_sk + i
        sales_id = f"SALE_{sk:010d}"
        customer_sk = random.randint(1, 10_000)
        product_sk = random.randint(1, 5_000)
        store_sk = random.randint(1, 500)
        salesperson_sk = random.randint(1, 1_000)
        campaign_sk = random.randint(1, 50)
        sales_date = base_date + timedelta(
            days=random.randint(0, 210),
            seconds=random.randint(0, 86_399)
        )
        total_amount = round(random.uniform(10.0, 1000.0), 2)
        rows.append((
            sk,
            sales_id,
            customer_sk,
            product_sk,
            store_sk,
            salesperson_sk,
            campaign_sk,
            sales_date,
            total_amount,
        ))
    return rows

# ------------------------------------------------------------
# Очистка таблиц перед каждым прогоном
# ------------------------------------------------------------
def clear_tables():
    pg_cursor.execute(f"TRUNCATE TABLE {PG_TABLE};")
    pg_conn.commit()
    ch_client.execute(f"TRUNCATE TABLE {CH_TABLE}")

# ------------------------------------------------------------
# Пакетная вставка
# ------------------------------------------------------------
def pg_batch_insert(rows):
    """Эффективная пакетная вставка в PostgreSQL через execute_values."""
    sql = f"INSERT INTO {PG_TABLE} {INSERT_COLUMNS} VALUES %s"
    execute_values(pg_cursor, sql, rows)
    pg_conn.commit()

def ch_batch_insert(rows):
    """Пакетная вставка в ClickHouse одним вызовом."""
    sql = f"INSERT INTO {CH_TABLE} {INSERT_COLUMNS} VALUES"
    ch_client.execute(sql, rows)

# ------------------------------------------------------------
# Сценарии: малый / плотная сетка вокруг порога / большой пакет
# ------------------------------------------------------------
BATCH_SCENARIOS = [
    ("Small_1K",      1_000, "Малый пакет — ожидаем преимущество PostgreSQL (OLTP)"),
    ("Threshold_2K",  2_000, "Порог — 2K"),
    ("Threshold_3K",  3_000, "Порог — 3K"),
    ("Threshold_5K",  5_000, "Пороговый пакет — ожидаем примерное равенство"),
    ("Threshold_7K",  7_000, "Порог — 7K"),
    ("Threshold_10K", 10_000, "Порог — 10K"),
    ("Large_50K",     50_000, "Большой пакет — ожидаем преимущество ClickHouse (OLAP)"),
]

# Количество прогонов на сценарий (ключи должны совпадать с BATCH_SCENARIOS)
BATCH_RUNS = {
    "Small_1K": 10,
    "Threshold_2K": 7,
    "Threshold_3K": 7,
    "Threshold_5K": 7,
    "Threshold_7K": 7,
    "Threshold_10K": 5,
    "Large_50K": 3,
}

# ------------------------------------------------------------
# Основной цикл бенчмарка
# ------------------------------------------------------------
results = []

for scenario_name, batch_size, description in BATCH_SCENARIOS:
    print(f"\nСценарий: {scenario_name} ({batch_size} строк) — {description}")

    runs = BATCH_RUNS[scenario_name]
    scenario_times = {"PostgreSQL": [], "ClickHouse": []}

    for db_name in ["PostgreSQL", "ClickHouse"]:
        print(f"  Тестируем {db_name}")

        # Прогрев (одна вставка, затем очистка)
        clear_tables()
        warmup_rows = generate_batch(1, batch_size)
        if db_name == "PostgreSQL":
            pg_batch_insert(warmup_rows)
        else:
            ch_batch_insert(warmup_rows)

        for run_idx in range(runs):
            clear_tables()
            rows = generate_batch(1, batch_size)

            start = time.perf_counter()
            if db_name == "PostgreSQL":
                pg_batch_insert(rows)
            else:
                ch_batch_insert(rows)
            end = time.perf_counter()

            elapsed_ms = (end - start) * 1000
            scenario_times[db_name].append(elapsed_ms)
            print(f"    Прогон {run_idx + 1}/{runs}: {elapsed_ms:.2f} мс")

        median_ms = statistics.median(scenario_times[db_name])
        mean_ms = statistics.mean(scenario_times[db_name])
        std_dev = (
            statistics.stdev(scenario_times[db_name])
            if len(scenario_times[db_name]) > 1 else 0.0
        )
        rows_per_sec = batch_size / (median_ms / 1000) if median_ms > 0 else 0

        print(f"    {db_name}: медиана {median_ms:.2f} мс, "
              f"среднее {mean_ms:.2f} мс +- {std_dev:.2f}, "
              f"пропускная способность {rows_per_sec:.0f} строк/сек")

        results.append({
            "test_type": "BatchInsert",
            "query": f"BatchInsert_{scenario_name}",
            "database": db_name,
            "batch_size": batch_size,
            "runs": runs,
            "median_ms": median_ms,
            "mean_ms": mean_ms,
            "std_dev_ms": std_dev,
            "rows_per_sec": rows_per_sec,
        })

# ------------------------------------------------------------
# Сохранение и вывод сводки
# ------------------------------------------------------------
df = pd.DataFrame(results)
df.to_csv("batch_insert_results.csv", index=False)
print("\nРезультаты сохранены в batch_insert_results.csv")

print("\nСводная таблица (медиана, мс):")
pivot = df.pivot_table(
    index=["query", "batch_size"],
    columns="database",
    values="median_ms"
)
if "PostgreSQL" in pivot.columns and "ClickHouse" in pivot.columns:
    pivot["Ratio (PG/CH)"] = pivot["PostgreSQL"] / pivot["ClickHouse"]
    pivot["Winner"] = pivot["Ratio (PG/CH)"].apply(
        lambda x: "ClickHouse" if x > 1 else "PostgreSQL"
    )
    print(pivot.to_string())

print("\nСводная таблица (строк/сек):")
pivot_qps = df.pivot_table(
    index=["query", "batch_size"],
    columns="database",
    values="rows_per_sec"
)
print(pivot_qps.to_string())

pg_cursor.close()
pg_conn.close()