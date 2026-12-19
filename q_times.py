import os
import time
import statistics
import threading
import pandas as pd
from dotenv import load_dotenv
import psycopg2
from clickhouse_driver import Client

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

QUERY_TYPES = {
    "Q1_Point_select": (
        "select * from fact_sales_normalized where sales_sk = 500000",
        f"select * from {CH_DB}.fact_sales_normalized where sales_sk = 500000"
    ),
    "Q2_Simple_Aggregation": (
        "select category, sum(total_amount) as revenue from fact_sales_denormalized group by category order by revenue desc",
        f"select category, sum(total_amount) as revenue from {CH_DB}.fact_sales_denormalized group by category order by revenue desc"
    ),
    "Q3_Aggregation_With_Filter": (
        "select customer_segment, count(*), avg(total_amount) from fact_sales_denormalized where sales_date >= '2024-06-01' and sales_date < '2025-01-01' group by customer_segment",
        f"select customer_segment, count(), avg(total_amount) from {CH_DB}.fact_sales_denormalized where sales_date >= '2024-06-01' and sales_date < '2025-01-01' group by customer_segment"
    ),
    "Q4_count_All": (
        "select count(*) from fact_sales_denormalized",
        f"select count() from {CH_DB}.fact_sales_denormalized"
    ),
    "Q5_Simple_join": (
        "select c.customer_segment, count(f.sales_sk) as orders from fact_sales_normalized f join dim_customers c on f.customer_sk = c.customer_sk group by c.customer_segment",
        f"select c.customer_segment, count(f.sales_sk) as orders from {CH_DB}.fact_sales_normalized f join {CH_DB}.dim_customers c on f.customer_sk = c.customer_sk group by c.customer_segment"
    ),
    "Q6_Complex_join": (
        "select c.customer_segment, p.category, s.store_type, sum(f.total_amount) from fact_sales_normalized f join dim_customers c on f.customer_sk = c.customer_sk join dim_products p on f.product_sk = p.product_sk join dim_stores s on f.store_sk = s.store_sk group by c.customer_segment, p.category, s.store_type order by sum(f.total_amount) desc limit 20",
        f"select c.customer_segment, p.category, s.store_type, sum(f.total_amount) from {CH_DB}.fact_sales_normalized f join {CH_DB}.dim_customers c on f.customer_sk = c.customer_sk join {CH_DB}.dim_products p on f.product_sk = p.product_sk join {CH_DB}.dim_stores s on f.store_sk = s.store_sk group by c.customer_segment, p.category, s.store_type order by sum(f.total_amount) desc limit 20"
    ),
    "Q7_Window_Function": (
        "select campaign_sk, sum(total_amount), dense_rank() over (order by sum(total_amount) desc) as rank from fact_sales_normalized where sales_date >= '2024-09-01' and sales_date < '2025-01-01' group by campaign_sk",
        f"select campaign_sk, sum(total_amount), dense_rank() over (order by sum(total_amount) desc) as campaign_rank from {CH_DB}.fact_sales_normalized where sales_date >= '2024-09-01' and sales_date < '2025-01-01' group by campaign_sk order by campaign_rank"
    ),
}

SCALE_QUERIES = {
    "S1_Scale_10K": (
        "select category, sum(total_amount) from fact_sales_denormalized where sales_sk <= 10000 group by category",
        f"select category, sum(total_amount) from {CH_DB}.fact_sales_denormalized where sales_sk <= 10000 group by category"
    ),
    "S2_Scale_100K": (
        "select category, sum(total_amount) from fact_sales_denormalized where sales_sk <= 100000 group by category",
        f"select category, sum(total_amount) from {CH_DB}.fact_sales_denormalized where sales_sk <= 100000 group by category"
    ),
    "S3_Scale_500K": (
        "select category, sum(total_amount) from fact_sales_denormalized where sales_sk <= 500000 group by category",
        f"select category, sum(total_amount) from {CH_DB}.fact_sales_denormalized where sales_sk <= 500000 group by category"
    ),
    "S4_Scale_1M": (
        "select category, sum(total_amount) from fact_sales_denormalized group by category",
        f"select category, sum(total_amount) from {CH_DB}.fact_sales_denormalized group by category"
    ),
    "R1_RangeScan_10K": (
        "select * from fact_sales_normalized where sales_sk <= 10000",
        f"select * from {CH_DB}.fact_sales_normalized where sales_sk <= 10000"
    ),
    "R2_RangeScan_100K": (
        "select * from fact_sales_normalized where sales_sk <= 100000",
        f"select * from {CH_DB}.fact_sales_normalized where sales_sk <= 100000"
    ),
    "R3_RangeScan_500K": (
        "select * from fact_sales_normalized where sales_sk <= 500000",
        f"select * from {CH_DB}.fact_sales_normalized where sales_sk <= 500000"
    ),
}

NUM_RUNS = 20
WARMUP_RUNS = 2
NUM_THREADS = 5
PARALLEL_RUNS = 5

results = []
RES = []

def posl_pg(query):
    for _ in range(WARMUP_RUNS):
        pg_cursor.execute(query)
        pg_cursor.fetchall()

    times = []
    for _ in range(NUM_RUNS):
        t0 = time.perf_counter()
        pg_cursor.execute(query)
        pg_cursor.fetchall()
        times.append((time.perf_counter() - t0) * 1000)
    return times

def posl_ch(query):
    for _ in range(WARMUP_RUNS):
        ch_client.execute(query)

    times = []
    for _ in range(NUM_RUNS):
        t0 = time.perf_counter()
        ch_client.execute(query)
        times.append((time.perf_counter() - t0) * 1000)
    return times

def parallel_pg(query, result_list):
    """Один поток: выполняет запрос PARALLEL_RUNS раз и пишет времена в result_list."""
    conn = psycopg2.connect(**PG)
    cur = conn.cursor()
    for _ in range(PARALLEL_RUNS):
        t0 = time.perf_counter()
        cur.execute(query)
        cur.fetchall()
        result_list.append((time.perf_counter() - t0) * 1000)
    cur.close()
    conn.close()

def parallel_ch(query, result_list):
    client = Client(**CH)

    for _ in range(PARALLEL_RUNS):
        t0 = time.perf_counter()
        client.execute(query)
        result_list.append((time.perf_counter() - t0) * 1000)

def run_parallel_pg(query):
    all_times = []
    threads = []
    for _ in range(NUM_THREADS):
        t = threading.Thread(target=parallel_pg, args=(query, all_times))
        t.start()
        threads.append(t)
    for t in threads:
        t.join()
    return all_times

def run_parallel_ch(query):
    all_times = []
    threads = []
    for _ in range(NUM_THREADS):
        t = threading.Thread(target=parallel_ch, args=(query, all_times))
        t.start()
        threads.append(t)
    for t in threads:
        t.join()
    return all_times

def save(title, test_type):
    df = pd.DataFrame(results)
    pd.DataFrame(RES).to_csv("results.csv", index=False)

    print(f"\nСводка: {title} / {test_type}")
    part = df[df["test_type"] == test_type]
    if part.empty:
        print("  нет данных")
        return

    pivot = part.pivot_table(index="query", columns="database", values="median_ms")
    if "PostgreSQL" in pivot.columns and "ClickHouse" in pivot.columns:
        pivot["Ratio (PG/CH)"] = pivot["PostgreSQL"] / pivot["ClickHouse"]
        winners = []
        for r in pivot["Ratio (PG/CH)"]:
            if r > 1:
                winners.append("ClickHouse")
            else:
                winners.append("PostgreSQL")
        pivot["Winner"] = winners
        print(pivot.to_string())

for title, queries in [("ТИПЫ ЗАПРОСОВ", QUERY_TYPES), ("МАСШТАБИРОВАНИЕ", SCALE_QUERIES)]:
    results = []
    print("\nБЛОК:", title)

    print("\nТЕСТ 1: последовательно")
    for q, (pg_sql, ch_sql) in queries.items():
        print(f"\n{q}:")

        pg_times = posl_pg(pg_sql)
        ch_times = posl_ch(ch_sql)

        for db_name, times in [("PostgreSQL", pg_times), ("ClickHouse", ch_times)]:
            med = statistics.median(times)
            avg = statistics.mean(times)
            sd = statistics.stdev(times)
            print(f"-{db_name}: медиана {med:.2f} мс, среднее {avg:.2f} ± {sd:.2f}")

            row = {
                "test_type": "Sequential",
                "query": q,
                "database": db_name,
                "median_ms": med,
                "mean_ms": avg,
                "std_dev_ms": sd,
                "threads": 1,
                "throughput_qps": 1000 / med if med > 0 else 0,
            }
            results.append(row)
            RES.append(row)

    save(title, "Sequential")

    print(f"\nТЕСТ 2: параллельно ({NUM_THREADS} потоков)")
    for q, (pg_sql, ch_sql) in queries.items():
        print(f"\n{q}:")

        pg_all = run_parallel_pg(pg_sql)
        ch_all = run_parallel_ch(ch_sql)

        for db_name, times in [("PostgreSQL", pg_all), ("ClickHouse", ch_all)]:
            med = statistics.median(times)
            avg = statistics.mean(times)
            sd = statistics.stdev(times)
            print(f"-{db_name}: медиана {med:.2f} мс, среднее {avg:.2f} ± {sd:.2f}")

            row = {
                "test_type": "Parallel",
                "query": q,
                "database": db_name,
                "median_ms": med,
                "mean_ms": avg,
                "std_dev_ms": sd,
                "threads": NUM_THREADS,
                "throughput_qps": 0,
            }
            results.append(row)
            RES.append(row)

    save(title, "Parallel")

pg_cursor.close()
pg_conn.close()
print("\nГотово. Результаты в results.csv")