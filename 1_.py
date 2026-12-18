import psycopg2
from clickhouse_driver import Client
import pandas as pd
import time
import statistics
from concurrent.futures import ThreadPoolExecutor, as_completed

pg_conn = psycopg2.connect(dbname="retail", user="svetashanaeva", host="localhost")
pg_cursor = pg_conn.cursor()
ch_client = Client(host='localhost')

# ------------------------------------------------------------
# Группа 1: разные типы запросов (Q1–Q7)
# ------------------------------------------------------------
QUERY_TYPES = {
    "Q1_Point_select": {
        "pg": "select * from fact_sales_normalized where sales_sk = 500000;",
        "ch": "select * from retail.fact_sales_normalized where sales_sk = 500000;"
    },
    "Q2_Simple_Aggregation": {
        "pg": """select category, sum(total_amount) as revenue from fact_sales_denormalized
                 group by category order by revenue desc;""",
        "ch": """select category, sum(total_amount) as revenue from retail.fact_sales_denormalized 
                 group by category order by revenue desc;"""
    },
    "Q3_Aggregation_With_Filter": {
        "pg": """select customer_segment, count(*), avg(total_amount) from fact_sales_denormalized 
                 where sales_date >= '2024-06-01' and sales_date < '2025-01-01' group by customer_segment;""",
        "ch": """select customer_segment, count(), avg(total_amount) from retail.fact_sales_denormalized 
                 where sales_date >= '2024-06-01' and sales_date < '2025-01-01' group by customer_segment;"""
    },
    "Q4_count_All": {
        "pg": "select count(*) from fact_sales_denormalized;",
        "ch": "select count() from retail.fact_sales_denormalized;"
    },
    "Q5_Simple_join": {
        "pg": """select c.customer_segment, count(f.sales_sk) as orders from fact_sales_normalized f 
                 join dim_customers c on f.customer_sk = c.customer_sk group by c.customer_segment;""",
        "ch": """select c.customer_segment, count(f.sales_sk) as orders from retail.fact_sales_normalized f 
                 join retail.dim_customers c on f.customer_sk = c.customer_sk group by c.customer_segment;"""
    },
    "Q6_Complex_join": {
        "pg": """select c.customer_segment, p.category, s.store_type, sum(f.total_amount) from fact_sales_normalized f 
                 join dim_customers c on f.customer_sk = c.customer_sk join dim_products p on f.product_sk = p.product_sk 
                 join dim_stores s on f.store_sk = s.store_sk group by c.customer_segment, p.category, s.store_type 
                 order by sum(f.total_amount) desc limit 20;""",
        "ch": """select c.customer_segment, p.category, s.store_type, sum(f.total_amount) from retail.fact_sales_normalized f 
                 join retail.dim_customers c on f.customer_sk = c.customer_sk join retail.dim_products p on f.product_sk = p.product_sk 
                 join retail.dim_stores s on f.store_sk = s.store_sk group by c.customer_segment, p.category, s.store_type 
                 order by sum(f.total_amount) desc limit 20;"""
    },
    "Q7_Window_Function": {
        "pg": """select campaign_sk, sum(total_amount), dense_rank() over (order by sum(total_amount) desc) as rank 
                 from fact_sales_normalized where sales_date >= '2024-09-01' and sales_date < '2025-01-01' group by campaign_sk;""",
        "ch": """select campaign_sk, sum(total_amount), dense_rank() over (order by sum(total_amount) desc) as campaign_rank 
                 from retail.fact_sales_normalized where sales_date >= '2024-09-01' and sales_date < '2025-01-01' group by campaign_sk order by campaign_rank;"""
    },
}

# ------------------------------------------------------------
# Группа 2: масштабирование
#   S* — агрегация (читается мало колонок)
#   R* — range scan всех колонок (читается всё)
# ------------------------------------------------------------
SCALE_QUERIES = {
    "S1_Scale_10K": {
        "pg": "select category, sum(total_amount) from fact_sales_denormalized where sales_sk <= 10000 group by category;",
        "ch": "select category, sum(total_amount) from retail.fact_sales_denormalized where sales_sk <= 10000 group by category;"
    },
    "S2_Scale_100K": {
        "pg": "select category, sum(total_amount) from fact_sales_denormalized where sales_sk <= 100000 group by category;",
        "ch": "select category, sum(total_amount) from retail.fact_sales_denormalized where sales_sk <= 100000 group by category;"
    },
    "S3_Scale_500K": {
        "pg": "select category, sum(total_amount) from fact_sales_denormalized where sales_sk <= 500000 group by category;",
        "ch": "select category, sum(total_amount) from retail.fact_sales_denormalized where sales_sk <= 500000 group by category;"
    },
    "S4_Scale_1M": {
        "pg": "select category, sum(total_amount) from fact_sales_denormalized group by category;",
        "ch": "select category, sum(total_amount) from retail.fact_sales_denormalized group by category;"
    },

    "R1_RangeScan_10K": {
        "pg": "select * from fact_sales_normalized where sales_sk <= 10000;",
        "ch": "select * from retail.fact_sales_normalized where sales_sk <= 10000;"
    },
    "R2_RangeScan_100K": {
        "pg": "select * from fact_sales_normalized where sales_sk <= 100000;",
        "ch": "select * from retail.fact_sales_normalized where sales_sk <= 100000;"
    },
    "R3_RangeScan_500K": {
        "pg": "select * from fact_sales_normalized where sales_sk <= 500000;",
        "ch": "select * from retail.fact_sales_normalized where sales_sk <= 500000;"
    },
}

NUM_RUNS = 20
WARMUP_RUNS = 2
NUM_THREADS = 5
PARALLEL_RUNS = 5

# ------------------------------------------------------------
# Универсальный раннер одного запроса (последовательно)
# ------------------------------------------------------------
def run_sequential(query_name, query_pair):
    for db_name, query in [("PostgreSQL", query_pair["pg"]), ("ClickHouse", query_pair["ch"])]:
        print(f"  {db_name}")
        times = []

        for _ in range(WARMUP_RUNS):
            if db_name == "PostgreSQL":
                pg_cursor.execute(query); pg_cursor.fetchall()
            else:
                ch_client.execute(query)

        for _ in range(NUM_RUNS):
            start = time.perf_counter()
            if db_name == "PostgreSQL":
                pg_cursor.execute(query); pg_cursor.fetchall()
            else:
                ch_client.execute(query)
            times.append((time.perf_counter() - start) * 1000)

        median_time = statistics.median(times)
        mean_time = statistics.mean(times)
        std_dev = statistics.stdev(times)

        print(f"    медиана {median_time:.2f} мс | среднее {mean_time:.2f} ± {std_dev:.2f}")

        results.append({
            "test_type": "Sequential",
            "query": query_name,
            "database": db_name,
            "median_ms": median_time,
            "mean_ms": mean_time,
            "std_dev_ms": std_dev,
            "threads": 1,
            "throughput_qps": 1000 / median_time if median_time > 0 else 0
        })

# ------------------------------------------------------------
# Универсальный раннер одного запроса (параллельно)
# ------------------------------------------------------------
def run_pg_query(query, run_id):
    conn = psycopg2.connect(dbname="retail", user="svetashanaeva", host="localhost")
    cursor = conn.cursor()
    times = []
    for _ in range(PARALLEL_RUNS):
        start = time.perf_counter()
        cursor.execute(query); cursor.fetchall()
        times.append((time.perf_counter() - start) * 1000)
    cursor.close(); conn.close()
    return times

def run_ch_query(query, run_id):
    client = Client(host='localhost')
    times = []
    for _ in range(PARALLEL_RUNS):
        start = time.perf_counter()
        client.execute(query)
        times.append((time.perf_counter() - start) * 1000)
    return times

def run_parallel(query_name, query_pair):
    for db_name, query in [("PostgreSQL", query_pair["pg"]), ("ClickHouse", query_pair["ch"])]:
        print(f"  {db_name} ({NUM_THREADS} потоков)")
        all_times = []
        start_total = time.perf_counter()

        with ThreadPoolExecutor(max_workers=NUM_THREADS) as executor:
            if db_name == "PostgreSQL":
                futures = [executor.submit(run_pg_query, query, i) for i in range(NUM_THREADS)]
            else:
                futures = [executor.submit(run_ch_query, query, i) for i in range(NUM_THREADS)]
            for future in as_completed(futures):
                all_times.extend(future.result())

        total_time_ms = (time.perf_counter() - start_total) * 1000
        median_time = statistics.median(all_times)
        mean_time = statistics.mean(all_times)
        std_dev = statistics.stdev(all_times)
        throughput = (NUM_THREADS * PARALLEL_RUNS) / (total_time_ms / 1000)

        print(f"    медиана {median_time:.2f} мс | общее {total_time_ms:.0f} мс | {throughput:.1f} запр/с")

        results.append({
            "test_type": "Parallel",
            "query": query_name,
            "database": db_name,
            "median_ms": median_time,
            "mean_ms": mean_time,
            "std_dev_ms": std_dev,
            "threads": NUM_THREADS,
            "throughput_qps": throughput,
            "total_time_ms": total_time_ms
        })

# ------------------------------------------------------------
# Сводка по блоку
# ------------------------------------------------------------
def print_summary(title, test_type):
    print(f"\n{'-' * 70}")
    print(f"СВОДКА: {title} ({test_type})")
    print(f"{'-' * 70}")
    subset = df[df['test_type'] == test_type]
    if subset.empty:
        print("  нет данных")
        return
    pivot = subset.pivot_table(index=['query', 'threads'], columns='database', values='median_ms')
    if 'PostgreSQL' in pivot.columns and 'ClickHouse' in pivot.columns:
        pivot['Ratio (PG/CH)'] = pivot['PostgreSQL'] / pivot['ClickHouse']
        pivot['Winner'] = pivot['Ratio (PG/CH)'].apply(lambda x: 'ClickHouse' if x > 1 else 'PostgreSQL')
        print(pivot.to_string())

# ------------------------------------------------------------
# Основной цикл
# ------------------------------------------------------------
results = []

for block_title, query_dict in [("ТИПЫ ЗАПРОСОВ (Q1–Q7)", QUERY_TYPES),
                                 ("МАСШТАБИРОВАНИЕ (S1–S4, R1–R3)", SCALE_QUERIES)]:
    print(f"\n{'=' * 70}")
    print(f"БЛОК: {block_title}")
    print(f"{'=' * 70}")

    print("\nТЕСТ 1: Последовательное выполнение")
    for query_name, query_pair in query_dict.items():
        print(f"\n {query_name}")
        run_sequential(query_name, query_pair)
    df = pd.DataFrame(results)
    df.to_csv("results.csv", index=False)
    print_summary(block_title, "Sequential")

    print(f"\nТЕСТ 2: Параллельное выполнение ({NUM_THREADS} потоков)")
    for query_name, query_pair in query_dict.items():
        print(f"\n {query_name}")
        run_parallel(query_name, query_pair)
    df = pd.DataFrame(results)
    df.to_csv("results.csv", index=False)
    print_summary(block_title, "Parallel")

pg_cursor.close()
pg_conn.close()