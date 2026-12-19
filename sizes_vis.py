import os
import psycopg2
from clickhouse_driver import Client
import pandas as pd
import matplotlib.pyplot as plt
import numpy as np
from dotenv import load_dotenv

load_dotenv()

PG_CONFIG = {
    "dbname": os.getenv("PG_DBNAME", "retail"),
    "user": os.getenv("PG_USER", "postgres"),
    "password": os.getenv("PG_PASSWORD", ""),
    "host": os.getenv("PG_HOST", "localhost"),
    "port": os.getenv("PG_PORT", "5432"),
}
CH_CONFIG = {
    "host": os.getenv("CH_HOST", "localhost"),
    "port": int(os.getenv("CH_PORT", "9000")),
    "user": os.getenv("CH_USER", "default"),
    "password": os.getenv("CH_PASSWORD", ""),
}
CH_DB = os.getenv("CH_DB", "retail")

print("ЗАМЕР РАЗМЕРА ТАБЛИЦ НА ДИСКЕ")

print("\n PostgreSQL...")
pg_conn = psycopg2.connect(**PG_CONFIG)
pg_cursor = pg_conn.cursor()

pg_tables = [
    "fact_sales_normalized",
    "fact_sales_denormalized",
    "dim_customers",
    "dim_products",
    "dim_stores",
    "dim_campaigns",
    "dim_dates",
    "dim_salespersons",
]

pg_sizes = {}
for t in pg_tables:
    pg_cursor.execute(
        "SELECT pg_total_relation_size(%s) / 1024.0 / 1024.0;",
        (t,)
    )
    size_mb = pg_cursor.fetchone()[0]
    pg_sizes[t] = float(size_mb)

print(" ClickHouse...")
ch_client = Client(**CH_CONFIG)

ch_tables = [
    "fact_sales_normalized",
    "fact_sales_denormalized",
    "dim_customers",
    "dim_products",
    "dim_stores",
    "dim_campaigns",
    "dim_dates",
    "dim_salespersons",
]

ch_sizes = {}
for t in ch_tables:
    result = ch_client.execute(
        "SELECT sum(bytes_on_disk) FROM system.parts "
        "WHERE database = %(db)s AND table = %(table)s AND active",
        {"db": CH_DB, "table": t}
    )
    bytes_on_disk = result[0][0] if result and result[0][0] is not None else 0
    ch_sizes[t] = bytes_on_disk / 1024.0 / 1024.0

rows = []
for t in pg_tables:
    pg_mb = pg_sizes[t]
    ch_mb = ch_sizes.get(t, 0.0)
    ratio = pg_mb / ch_mb if ch_mb > 0 else float("inf")
    rows.append({
        "table": t,
        "PostgreSQL_MB": round(pg_mb, 2),
        "ClickHouse_MB": round(ch_mb, 2),
        "Ratio (PG/CH)": round(ratio, 2) if ratio != float("inf") else None,
    })

df = pd.DataFrame(rows)
print("\nСводная таблица (размер на диске, МБ):")
print(df.to_string(index=False))

df.to_csv("sizes_results.csv", index=False)
print("\nСохранено: sizes_results.csv")

os.makedirs("img_csv", exist_ok=True)

fig, ax = plt.subplots(figsize=(12, 6))
x = np.arange(len(df))
width = 0.38

ax.bar(x - width / 2, df["PostgreSQL_MB"], width, label="PostgreSQL", color="tab:red")
ax.bar(x + width / 2, df["ClickHouse_MB"], width, label="ClickHouse", color="tab:blue")

for i, row in df.iterrows():
    ax.annotate(f"{row['PostgreSQL_MB']:.1f}", (x[i] - width / 2, row["PostgreSQL_MB"]),
                textcoords="offset points", xytext=(0, 3), ha="center", fontsize=8)
    ax.annotate(f"{row['ClickHouse_MB']:.1f}", (x[i] + width / 2, row["ClickHouse_MB"]),
                textcoords="offset points", xytext=(0, 3), ha="center", fontsize=8)

ax.set_xticks(x)
ax.set_xticklabels(df["table"], rotation=30, ha="right")
ax.set_ylabel("Размер на диске, МБ")
ax.set_title("Сравнение размера таблиц на диске: PostgreSQL vs ClickHouse")
ax.legend()
ax.grid(True, axis="y", alpha=0.3)
plt.tight_layout()
plt.savefig("sizes_comparison.png", dpi=150)
plt.show()

pg_cursor.close()
pg_conn.close()

print("\nГотово: sizes_comparison.png")