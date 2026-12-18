import psycopg2
from clickhouse_driver import Client
import pandas as pd
import matplotlib.pyplot as plt
import numpy as np

print("=" * 60)
print("ЗАМЕР РАЗМЕРА ТАБЛИЦ НА ДИСКЕ")
print("=" * 60)

# ============================================
# PostgreSQL
# ============================================
print("\n📊 PostgreSQL...")
pg_conn = psycopg2.connect(dbname="retail", user="svetashanaeva", host="localhost")
pg_cursor = pg_conn.cursor()

pg_cursor.execute("""
    SELECT 
        relname as table_name,
        pg_size_pretty(pg_total_relation_size(relid)) as total_size,
        pg_size_pretty(pg_relation_size(relid)) as data_size,
        pg_size_pretty(pg_total_relation_size(relid) - pg_relation_size(relid)) as index_size,
        pg_total_relation_size(relid) as total_bytes,
        pg_relation_size(relid) as data_bytes
    FROM pg_catalog.pg_statio_user_tables
    WHERE relname LIKE 'dim_%' OR relname LIKE 'fact_%'
    ORDER BY pg_total_relation_size(relid) DESC;
""")
pg_results = pg_cursor.fetchall()
pg_cursor.close()
pg_conn.close()

print(f"✅ Получено {len(pg_results)} таблиц")

# ============================================
# ClickHouse (исправленный запрос через system.parts)
# ============================================
print("\n📊 ClickHouse...")
ch_client = Client(host='localhost')

ch_results = ch_client.execute("""
    SELECT 
        table as table_name,
        formatReadableSize(sum(bytes_on_disk)) as total_size,
        formatReadableSize(sum(data_compressed_bytes)) as compressed_size,
        formatReadableSize(sum(data_uncompressed_bytes)) as uncompressed_size,
        sum(bytes_on_disk) as total_bytes,
        sum(data_compressed_bytes) as compressed_bytes,
        sum(data_uncompressed_bytes) as uncompressed_bytes,
        if(sum(data_compressed_bytes) > 0, 
           round(sum(data_uncompressed_bytes) / sum(data_compressed_bytes), 2), 
           0) as compression_ratio
    FROM system.parts
    WHERE database = 'retail' AND active
    GROUP BY table
    ORDER BY sum(bytes_on_disk) DESC;
""")

print(f"✅ Получено {len(ch_results)} таблиц")

# ============================================
# Сводная таблица
# ============================================
data = []

for row in pg_results:
    data.append({
        "table": row[0],
        "pg_total_size": row[4],
        "pg_total_pretty": row[1],
        "pg_data_size": row[5],
        "pg_data_pretty": row[2],
        "pg_index_size": row[4] - row[5],
        "pg_index_pretty": row[3]
    })

for row in ch_results:
    for item in data:
        if item["table"] == row[0]:
            item["ch_total_size"] = row[4]
            item["ch_total_pretty"] = row[1]
            item["ch_compressed_size"] = row[5]
            item["ch_compressed_pretty"] = row[2]
            item["ch_uncompressed_size"] = row[6]
            item["ch_uncompressed_pretty"] = row[3]
            item["ch_compression_ratio"] = row[7]
            break

df = pd.DataFrame(data)

# Вычисляем коэффициент сжатия (PG/CH)
df['compression_ratio'] = df['pg_total_size'] / df['ch_total_size']

# Сохраняем в CSV
df.to_csv("disk_usage.csv", index=False)

print("\n" + "=" * 60)
print("СВОДНАЯ ТАБЛИЦА")
print("=" * 60)
print(df[['table', 'pg_total_pretty', 'ch_total_pretty', 'compression_ratio']].to_string(index=False))

# ============================================
# Визуализация
# ============================================
print("\n" + "=" * 60)
print("ПОСТРОЕНИЕ ГРАФИКОВ")
print("=" * 60)

# График 1: Сравнение размеров таблиц
fig, ax = plt.subplots(figsize=(14, 8))

tables = df['table'].values
x = np.arange(len(tables))
width = 0.35

pg_sizes = df['pg_total_size'].values / (1024 * 1024)  # в MB
ch_sizes = df['ch_total_size'].values / (1024 * 1024)  # в MB

bars1 = ax.bar(x - width/2, pg_sizes, width, label='PostgreSQL', color='#336791')
bars2 = ax.bar(x + width/2, ch_sizes, width, label='ClickHouse', color='#E24A33')

ax.set_xlabel('Таблица', fontsize=12)
ax.set_ylabel('Размер (MB)', fontsize=12)
ax.set_title('Сравнение размера таблиц на диске\nPostgreSQL vs ClickHouse', fontsize=14)
ax.set_xticks(x)
ax.set_xticklabels(tables, rotation=45, ha='right')
ax.legend()
ax.grid(axis='y', alpha=0.3)

for bar in bars1:
    height = bar.get_height()
    ax.annotate(f'{height:.1f} MB',
                xy=(bar.get_x() + bar.get_width() / 2, height),
                xytext=(0, 3),
                textcoords="offset points",
                ha='center', va='bottom', fontsize=8)

for bar in bars2:
    height = bar.get_height()
    ax.annotate(f'{height:.1f} MB',
                xy=(bar.get_x() + bar.get_width() / 2, height),
                xytext=(0, 3),
                textcoords="offset points",
                ha='center', va='bottom', fontsize=8)

plt.tight_layout()
plt.savefig("disk_usage_comparison.png", dpi=300, bbox_inches='tight')
print("✅ График сохранён: disk_usage_comparison.png")
plt.show()

# График 2: Коэффициент сжатия
fig, ax = plt.subplots(figsize=(14, 7))

ratios = df['compression_ratio'].values
colors = ['green' if r > 1 else 'red' for r in ratios]

bars = ax.bar(tables, ratios, color=colors, alpha=0.7)
ax.axhline(y=1, color='black', linestyle='--', linewidth=2, label='Одинаковый размер')
ax.set_xlabel('Таблица', fontsize=12)
ax.set_ylabel('Коэффициент сжатия (PostgreSQL/ClickHouse)', fontsize=12)
ax.set_title('Во сколько раз ClickHouse компактнее PostgreSQL\n(>1 = CH компактнее)', fontsize=14)
ax.set_xticks(x)  # ← ДОБАВИТЬ ЭТУ СТРОКУ
ax.set_xticklabels(tables, rotation=45, ha='right')
ax.legend()
ax.grid(axis='y', alpha=0.3)

for bar, ratio in zip(bars, ratios):
    height = bar.get_height()
    ax.annotate(f'{ratio:.1f}x',
                xy=(bar.get_x() + bar.get_width() / 2, height),
                xytext=(0, 3),
                textcoords="offset points",
                ha='center', va='bottom', fontsize=9)

plt.tight_layout()
plt.savefig("compression_ratio.png", dpi=300, bbox_inches='tight')
print("✅ График сохранён: compression_ratio.png")
plt.show()

# Общий размер баз
print("\n" + "=" * 60)
print("ОБЩИЙ РАЗМЕР БАЗ ДАННЫХ")
print("=" * 60)

pg_total = df['pg_total_size'].sum()
ch_total = df['ch_total_size'].sum()

print(f"PostgreSQL: {pg_total / (1024*1024):.2f} MB ({pg_total / (1024*1024*1024):.2f} GB)")
print(f"ClickHouse: {ch_total / (1024*1024):.2f} MB ({ch_total / (1024*1024*1024):.2f} GB)")
print(f"Коэффициент сжатия: {pg_total / ch_total:.2f}x")

print("\n🏁 Завершено!")