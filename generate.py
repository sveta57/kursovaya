# generate.py
# Наполняет существующие таблицы 1M строк в PostgreSQL и ClickHouse.
# Таблицы должны быть созданы заранее через schema/*.sql.
# Читает параметры подключения из .env.

import os
import random
from datetime import datetime, timedelta, date

import psycopg2
from psycopg2.extras import execute_values
from clickhouse_driver import Client
from dotenv import load_dotenv

load_dotenv()

PG_SCHEMA_FILE = "schema/postgres_schema.sql"
CH_SCHEMA_FILE = "schema/clickhouse_schema.sql"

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

N_ROWS = 1_000_000
BATCH = 50_000

SEGMENTS = ["Retail", "Wholesale", "VIP", "New"]
CATEGORIES = ["Electronics", "Clothing", "Food", "Home", "Sports"]
STORE_TYPES = ["Online", "Supermarket", "Mall", "Outlet"]
BRANDS = ["BrandA", "BrandB", "BrandC", "BrandD", "BrandE"]
ROLES = ["Manager", "Senior", "Junior", "Lead"]
WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
LOCATIONS = ["Moscow", "London", "Berlin", "Paris", "New York", "Tokyo"]

# ------------------------------------------------------------
# Генерация справочников (под реальную схему)
# ------------------------------------------------------------
def generate_dims():
    # dim_customers: customer_sk, customer_id, first_name, last_name, email,
    #                residential_location, customer_segment
    customers = []
    for i in range(1, 10_001):
        first = f"First{i}"
        last = f"Last{i}"
        customers.append((
            i,
            f"CUST_{i:06d}",
            first,
            last,
            f"customer{i}@example.com",
            random.choice(LOCATIONS),
            random.choice(SEGMENTS),
        ))

    # dim_products: product_sk, product_id, product_name, category, brand, origin_location
    products = []
    for i in range(1, 5_001):
        products.append((
            i,
            f"PROD_{i:06d}",
            f"Product_{i}",
            random.choice(CATEGORIES),
            random.choice(BRANDS),
            random.choice(LOCATIONS),
        ))

    # dim_stores: store_sk, store_id, store_name, store_type, store_location, store_manager_sk
    stores = []
    for i in range(1, 501):
        stores.append((
            i,
            f"STORE_{i:05d}",
            f"Store_{i}",
            random.choice(STORE_TYPES),
            random.choice(LOCATIONS),
            random.randint(1, 1_000),
        ))

    # dim_campaigns: campaign_sk, campaign_id, campaign_name,
    #                start_date_sk, end_date_sk, campaign_budget
    campaigns = []
    for i in range(1, 51):
        campaigns.append((
            i,
            f"CAMP_{i:04d}",
            f"Campaign_{i}",
            random.randint(1, 300),
            random.randint(50, 365),
            random.randint(1_000, 100_000),
        ))

    # dim_dates: full_date, date_sk, year, month, day, weekday, quarter
    dates_pg = []
    dates_ch = []
    base = date(2024, 1, 1)
    for i in range(1, 366):
        d = base + timedelta(days=i - 1)
        weekday = WEEKDAYS[d.weekday()]
        quarter = (d.month - 1) // 3 + 1
        dates_pg.append((d, i, d.year, d.month, d.day, weekday, quarter))
        dates_ch.append((
            datetime(d.year, d.month, d.day),
            i, d.year, d.month, d.day, weekday, quarter,
        ))

    # dim_salespersons: salesperson_sk, salesperson_id, salesperson_name, salesperson_role
    salespersons = []
    for i in range(1, 1_001):
        salespersons.append((
            i,
            f"SP_{i:05d}",
            f"Salesperson_{i}",
            random.choice(ROLES),
        ))

    return customers, products, stores, campaigns, dates_pg, dates_ch, salespersons

# ------------------------------------------------------------
# Генерация фактов
# ------------------------------------------------------------
def generate_facts(customers, products, stores, campaigns, salespersons, n_rows):
    base_date = datetime(2024, 6, 1)

    cust_map = {c[0]: c for c in customers}
    prod_map = {p[0]: p for p in products}
    store_map = {s[0]: s for s in stores}
    camp_map = {c[0]: c for c in campaigns}

    norm_rows = []
    denorm_rows = []
    for i in range(1, n_rows + 1):
        c_sk = random.randint(1, 10_000)
        p_sk = random.randint(1, 5_000)
        s_sk = random.randint(1, 500)
        sp_sk = random.randint(1, 1_000)
        camp_sk = random.randint(1, 50)
        dt = base_date + timedelta(days=random.randint(0, 210),
                                   seconds=random.randint(0, 86_399))
        amount = round(random.uniform(10.0, 1000.0), 2)
        sales_id = f"SALE_{i:010d}"

        norm_rows.append((
            i, sales_id, c_sk, p_sk, s_sk, sp_sk, camp_sk, dt, amount,
        ))
        denorm_rows.append((
            i, sales_id, c_sk, p_sk, s_sk, sp_sk, camp_sk, dt, amount,
            cust_map[c_sk][6],     # customer_segment
            prod_map[p_sk][3],     # category
            store_map[s_sk][3],    # store_type
            store_map[s_sk][4],    # store_location
            camp_map[camp_sk][2],  # campaign_name
        ))
    return norm_rows, denorm_rows

# ------------------------------------------------------------
# Проверка наличия таблиц
# ------------------------------------------------------------
def check_tables_pg(cur):
    cur.execute("""
        SELECT table_name FROM information_schema.tables
        WHERE table_schema = 'public'
    """)
    existing = {row[0] for row in cur.fetchall()}
    required = {
        "fact_sales_normalized", "fact_sales_denormalized",
        "dim_customers", "dim_products", "dim_stores",
        "dim_campaigns", "dim_dates", "dim_salespersons",
    }
    missing = required - existing
    if missing:
        raise RuntimeError(
            f"PostgreSQL: не найдены таблицы {sorted(missing)}. "
            f"Сначала примените {PG_SCHEMA_FILE}."
        )

def check_tables_ch(client):
    existing = {row[0] for row in client.execute(
        "SELECT name FROM system.tables WHERE database = %(db)s",
        {"db": CH_DB},
    )}
    required = {
        "fact_sales_normalized", "fact_sales_denormalized",
        "dim_customers", "dim_products", "dim_stores",
        "dim_campaigns", "dim_dates", "dim_salespersons",
    }
    missing = required - existing
    if missing:
        raise RuntimeError(
            f"ClickHouse: не найдены таблицы {sorted(missing)}. "
            f"Сначала примените {CH_SCHEMA_FILE}."
        )

# ------------------------------------------------------------
# PostgreSQL
# ------------------------------------------------------------
def setup_postgres(customers, products, stores, campaigns, dates_pg, salespersons,
                   norm_rows, denorm_rows):
    print("PostgreSQL: подключение...")
    conn = psycopg2.connect(**PG_CONFIG)
    conn.autocommit = True
    cur = conn.cursor()
    check_tables_pg(cur)

    cur.execute("TRUNCATE fact_sales_normalized, fact_sales_denormalized, "
                "dim_customers, dim_products, dim_stores, dim_campaigns, "
                "dim_dates, dim_salespersons;")

    execute_values(cur,
        "INSERT INTO dim_customers (customer_sk, customer_id, first_name, last_name, "
        "email, residential_location, customer_segment) VALUES %s", customers)
    execute_values(cur,
        "INSERT INTO dim_products (product_sk, product_id, product_name, category, "
        "brand, origin_location) VALUES %s", products)
    execute_values(cur,
        "INSERT INTO dim_stores (store_sk, store_id, store_name, store_type, "
        "store_location, store_manager_sk) VALUES %s", stores)
    execute_values(cur,
        "INSERT INTO dim_campaigns (campaign_sk, campaign_id, campaign_name, "
        "start_date_sk, end_date_sk, campaign_budget) VALUES %s", campaigns)
    execute_values(cur,
        "INSERT INTO dim_dates (full_date, date_sk, year, month, day, weekday, quarter) "
        "VALUES %s", dates_pg)
    execute_values(cur,
        "INSERT INTO dim_salespersons (salesperson_sk, salesperson_id, "
        "salesperson_name, salesperson_role) VALUES %s", salespersons)

    print("PostgreSQL: вставка fact_sales_normalized...")
    for i in range(0, len(norm_rows), BATCH):
        execute_values(cur,
            "INSERT INTO fact_sales_normalized (sales_sk, sales_id, customer_sk, "
            "product_sk, store_sk, salesperson_sk, campaign_sk, sales_date, total_amount) "
            "VALUES %s", norm_rows[i:i + BATCH])

    print("PostgreSQL: вставка fact_sales_denormalized...")
    for i in range(0, len(denorm_rows), BATCH):
        execute_values(cur,
            "INSERT INTO fact_sales_denormalized (sales_sk, sales_id, customer_sk, "
            "product_sk, store_sk, salesperson_sk, campaign_sk, sales_date, total_amount, "
            "customer_segment, category, store_type, store_location, campaign_name) "
            "VALUES %s", denorm_rows[i:i + BATCH])

    cur.close()
    conn.close()
    print("PostgreSQL: готово.")

# ------------------------------------------------------------
# ClickHouse
# ------------------------------------------------------------
def setup_clickhouse(customers, products, stores, campaigns, dates_ch, salespersons,
                     norm_rows, denorm_rows):
    print("ClickHouse: подключение...")
    client = Client(**CH_CONFIG)
    check_tables_ch(client)

    for t in ["fact_sales_normalized", "fact_sales_denormalized", "dim_customers",
              "dim_products", "dim_stores", "dim_campaigns", "dim_dates",
              "dim_salespersons"]:
        client.execute(f"TRUNCATE TABLE {CH_DB}.{t}")

    client.execute(
        f"INSERT INTO {CH_DB}.dim_customers (customer_sk, customer_id, first_name, "
        f"last_name, email, residential_location, customer_segment) VALUES", customers)
    client.execute(
        f"INSERT INTO {CH_DB}.dim_products (product_sk, product_id, product_name, "
        f"category, brand, origin_location) VALUES", products)
    client.execute(
        f"INSERT INTO {CH_DB}.dim_stores (store_sk, store_id, store_name, store_type, "
        f"store_location, store_manager_sk) VALUES", stores)
    client.execute(
        f"INSERT INTO {CH_DB}.dim_campaigns (campaign_sk, campaign_id, campaign_name, "
        f"start_date_sk, end_date_sk, campaign_budget) VALUES", campaigns)
    client.execute(
        f"INSERT INTO {CH_DB}.dim_dates (full_date, date_sk, year, month, day, weekday, "
        f"quarter) VALUES", dates_ch)
    client.execute(
        f"INSERT INTO {CH_DB}.dim_salespersons (salesperson_sk, salesperson_id, "
        f"salesperson_name, salesperson_role) VALUES", salespersons)

    print("ClickHouse: вставка fact_sales_normalized...")
    for i in range(0, len(norm_rows), BATCH):
        client.execute(
            f"INSERT INTO {CH_DB}.fact_sales_normalized (sales_sk, sales_id, customer_sk, "
            f"product_sk, store_sk, salesperson_sk, campaign_sk, sales_date, total_amount) "
            f"VALUES", norm_rows[i:i + BATCH])

    print("ClickHouse: вставка fact_sales_denormalized...")
    for i in range(0, len(denorm_rows), BATCH):
        client.execute(
            f"INSERT INTO {CH_DB}.fact_sales_denormalized (sales_sk, sales_id, customer_sk, "
            f"product_sk, store_sk, salesperson_sk, campaign_sk, sales_date, total_amount, "
            f"customer_segment, category, store_type, store_location, campaign_name) "
            f"VALUES", denorm_rows[i:i + BATCH])

    print("ClickHouse: готово.")

# ------------------------------------------------------------
# main
# ------------------------------------------------------------
if __name__ == "__main__":
    random.seed(42)
    customers, products, stores, campaigns, dates_pg, dates_ch, salespersons = generate_dims()
    norm_rows, denorm_rows = generate_facts(customers, products, stores, campaigns, salespersons, N_ROWS)

    setup_postgres(customers, products, stores, campaigns, dates_pg, salespersons,
                   norm_rows, denorm_rows)
    setup_clickhouse(customers, products, stores, campaigns, dates_ch, salespersons,
                     norm_rows, denorm_rows)

    print(f"\nГотово: {N_ROWS} строк в fact_sales_normalized и fact_sales_denormalized в обеих СУБД.")