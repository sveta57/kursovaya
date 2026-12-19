import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

CSV_PATH = "batch_insert_results.csv"

print("Визуализация результатов пакетной вставки")

df = pd.read_csv(CSV_PATH)

df = df[df["test_type"] == "BatchInsert"].copy()

if df.empty:
    raise SystemExit("В CSV нет строк с test_type == 'BatchInsert'")

pivot_ms = df.pivot_table(
    index="batch_size",
    columns="database",
    values="median_ms",
    aggfunc="median"
).sort_index()

pivot_qps = df.pivot_table(
    index="batch_size",
    columns="database",
    values="rows_per_sec",
    aggfunc="median"
).sort_index()

for col in ("PostgreSQL", "ClickHouse"):
    if col not in pivot_ms.columns:
        raise SystemExit(f"В CSV нет данных для {col}")

sizes = pivot_ms.index.values.astype(float)
pg_ms = pivot_ms["PostgreSQL"].values
ch_ms = pivot_ms["ClickHouse"].values

ratio = pg_ms / ch_ms
winner = np.where(ratio > 1, "ClickHouse", "PostgreSQL")

fig, ax = plt.subplots(figsize=(10, 6))

ax.axhline(1.0, color="black", linestyle="--", linewidth=1, label="Равенство (Y = 1)")
ax.fill_between(sizes, 1.0, ratio, where=(ratio > 1), alpha=0.25, color="tab:blue",
                label="ClickHouse быстрее")
ax.fill_between(sizes, 1.0, ratio, where=(ratio < 1), alpha=0.25, color="tab:red",
                label="PostgreSQL быстрее")

ax.plot(sizes, ratio, marker="o", color="black", linewidth=2, markersize=8)

for x, y in zip(sizes, ratio):
    label = f"×{y:.2f}" if y >= 1 else f"×{1/y:.2f} PG"
    ax.annotate(label, (x, y), textcoords="offset points", xytext=(0, 10),
                ha="center", fontsize=9)

ax.set_xscale("log")
ax.set_xticks(sizes)
ax.set_xticklabels([f"{int(s)}" for s in sizes])
ax.set_xlabel("Размер пакета (строк)")
ax.set_ylabel("Отношение времени PG / CH\n(>1 — ClickHouse быстрее, <1 — PostgreSQL быстрее)")
ax.set_title("Во сколько раз ClickHouse быстрее/медленнее PostgreSQL\nв зависимости от размера пакета вставки")
ax.grid(True, which="both", alpha=0.3)
ax.legend()
plt.tight_layout()
plt.savefig("batch_insert_ratio.png", dpi=150)
plt.show()

fig2, ax2 = plt.subplots(figsize=(11, 6))

x = np.arange(len(sizes))
width = 0.38

bars_pg = ax2.bar(x - width/2, pg_ms, width, label="PostgreSQL", color="tab:red")
bars_ch = ax2.bar(x + width/2, ch_ms, width, label="ClickHouse", color="tab:blue")

for bars in (bars_pg, bars_ch):
    for bar in bars:
        h = bar.get_height()
        ax2.annotate(f"{h:.0f}", (bar.get_x() + bar.get_width()/2, h),
                     textcoords="offset points", xytext=(0, 3),
                     ha="center", fontsize=8)

ax2.set_yscale("log")
ax2.set_xticks(x)
ax2.set_xticklabels([f"{int(s)}" for s in sizes])
ax2.set_xlabel("Размер пакета (строк)")
ax2.set_ylabel("Медианное время вставки, мс (лог-шкала)")
ax2.set_title("Пакетная вставка: медианное время PostgreSQL vs ClickHouse")
ax2.grid(True, axis="y", which="both", alpha=0.3)
ax2.legend()
plt.tight_layout()
plt.savefig("batch_insert_bars.png", dpi=150)
plt.show()

summary = pivot_ms.copy()
summary["Ratio (PG/CH)"] = ratio
summary["Winner"] = winner
print("\nСводная таблица:")
print(summary.to_string())

print("\nПропускная способность (строк/сек):")
print(pivot_qps.to_string())

print("\nГрафики сохранены: batch_insert_ratio.png, batch_insert_bars.png")