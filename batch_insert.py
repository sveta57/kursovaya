import os
import psycopg2
from psycopg2.extras import execute_values
from clickhouse_driver import Client
import pandas as pd
import time
import statistics
import random
from datetime import datetime, timedelta
from dotenv import load_dotenv

load_dotenv()

PG = dict(
    dbname=os.getenv("PG_DBNAME", "retail"),
    user=os.getenv("PG_USER", "postgres"),
    password=os.getenv("PG_PASSWORD", ""),
    host=os.getenv("PG_HOST", "localhost"),
    port=os.getenv("PG_PORT", "5432"),
)
CH = dict(
    host=os.getenv("CH_HOST", "localhost"),
    port=int(os.getenv("CH_PORT", "9000")),
    user=os.getenv("CH_USER", "default"),
    password=os.getenv("CH_PASSWORD", ""),
)
CH_DB = os.getenv("CH_DB", "retail")

pg_conn = psycopg2.connect(**PG)
pg_cursor = pg_conn.cursor()
ch_client = Client(**CH)

PG_TABLE = "fact_sales_insert_test"
CH_TABLE = f"{CH_DB}.fact_sales_insert_test"

COLS = (
    "(sales_sk, sales_id, customer_sk, product_sk, store_sk, "
    "salesperson_sk, campaign_sk, sales_date, total_amount)"
)

def make_rows(start_sk, n):
    base = datetime(2024, 6, 1, 0, 0, 0)
    rows = []
    for i in range(n):
        sk = start_sk + i
        rows.append((
            sk,
            f"SALE_{sk:010d}",
            random.randint(1, 10_000),
            random.randint(1, 5_000),
            random.randint(1, 500),
            random.randint(1, 1_000),
            random.randint(1, 50),
            base + timedelta(days=random.randint(0, 210), seconds=random.randint(0, 86_399)),
            round(random.uniform(10.0, 1000.0), 2),
        ))
    return rows

def clear():
    pg_cursor.execute(f"TRUNCATE TABLE {PG_TABLE}")
    pg_conn.commit()
    ch_client.execute(f"TRUNCATE TABLE {CH_TABLE}")

def insert_pg(rows):
    execute_values(pg_cursor, f"INSERT INTO {PG_TABLE} {COLS} VALUES %s", rows)
    pg_conn.commit()

def insert_ch(rows):
    ch_client.execute(f"INSERT INTO {CH_TABLE} {COLS} VALUES", rows)

SCENARIOS = [
    ("Small_1K", 1_000, 10),
    ("Threshold_2K", 2_000, 7),
    ("Threshold_3K", 3_000, 7),
    ("Threshold_5K", 5_000, 7),
    ("Threshold_7K", 7_000, 7),
    ("Threshold_10K", 10_000, 5),
    ("Large_50K", 50_000, 3),
]

results = []

for name, size, runs in SCENARIOS:
    print(f"\n{name} ({size} строк)")

    # ClickHouse первым, PostgreSQL вторым
    for db in ["ClickHouse", "PostgreSQL"]:
        # warm-up
        clear()
        warm_rows = make_rows(1, size)
        if db == "PostgreSQL":
            insert_pg(warm_rows)
        else:
            insert_ch(warm_rows)

        times = []
        for _ in range(runs):
            clear()
            rows = make_rows(1, size)

            t0 = time.perf_counter()
            if db == "PostgreSQL":
                insert_pg(rows)
            else:
                insert_ch(rows)
            elapsed_ms = (time.perf_counter() - t0) * 1000
            times.append(elapsed_ms)

        # все метрики в одном блоке
        med = statistics.median(times)
        avg = statistics.mean(times)
        sd = statistics.stdev(times) if len(times) > 1 else 0.0
        rps = size / (med / 1000) if med > 0 else 0

        print(
            f"-{db}: медиана {med:.2f} мс, "
            f"среднее {avg:.2f} ± {sd:.2f} мс, "
            f"{rps:.0f} строк/сек"
        )

        results.append({
            "test_type": "BatchInsert",
            "query": f"BatchInsert_{name}",
            "database": db,
            "batch_size": size,
            "runs": runs,
            "median_ms": med,
            "mean_ms": avg,
            "std_dev_ms": sd,
            "rows_per_sec": rps,
        })

df = pd.DataFrame(results)
df.to_csv("batch_insert_results.csv", index=False)

# ОДНА сводная таблица: медиана, строк/сек, отношение и победитель
summary = df.pivot_table(
    index=["query", "batch_size"],
    columns="database",
    values=["median_ms", "rows_per_sec"],
    aggfunc="first"
)

if ("median_ms", "PostgreSQL") in summary.columns and ("median_ms", "ClickHouse") in summary.columns:
    summary["Ratio (PG/CH)"] = (
        summary[("median_ms", "PostgreSQL")] / summary[("median_ms", "ClickHouse")]
    )
    summary["Winner"] = summary["Ratio (PG/CH)"].apply(
        lambda r: "ClickHouse" if r > 1 else "PostgreSQL"
    )

# Убираем MultiIndex-колонки для красивого вывода
summary.columns = [
    f"{metric}_{db}" if db else metric
    for metric, db in summary.columns
]

print("\nСводка (одна таблица)")
print(summary.to_string())

pg_cursor.close()
pg_conn.close()
print("\nГотово. Результаты в batch_insert_results.csv")