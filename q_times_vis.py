import pandas as pd
import matplotlib.pyplot as plt
import numpy as np

df = pd.read_csv("results.csv")

def plot_bars(sub_df, title, filename, digits=2):
    queries = sub_df["query"].unique()
    x = np.arange(len(queries))
    width = 0.35

    pg = sub_df[sub_df["database"] == "PostgreSQL"]["median_ms"].values
    ch = sub_df[sub_df["database"] == "ClickHouse"]["median_ms"].values

    fig, ax = plt.subplots(figsize=(14, 7))
    bars1 = ax.bar(x - width/2, pg, width, label="PostgreSQL", color="#336791")
    bars2 = ax.bar(x + width/2, ch, width, label="ClickHouse", color="#E24A33")

    ax.set_xlabel("Запрос", fontsize=12)
    ax.set_ylabel("Время выполнения (мс)", fontsize=12)
    ax.set_title(title, fontsize=14)
    ax.set_xticks(x)
    ax.set_xticklabels(queries, rotation=45, ha="right")
    ax.legend()
    ax.grid(axis="y", alpha=0.3)
    ax.set_yscale("log")

    for bar in bars1:
        h = bar.get_height()
        ax.annotate(f"{h:.{digits}f}", xy=(bar.get_x() + bar.get_width()/2, h),
                    xytext=(0, 3), textcoords="offset points",
                    ha="center", va="bottom", fontsize=8)
    for bar in bars2:
        h = bar.get_height()
        ax.annotate(f"{h:.{digits}f}", xy=(bar.get_x() + bar.get_width()/2, h),
                    xytext=(0, 3), textcoords="offset points",
                    ha="center", va="bottom", fontsize=8)

    plt.tight_layout()
    plt.savefig(filename, dpi=300, bbox_inches="tight")
    print(f"График сохранён: {filename}")
    plt.show()

def plot_ratio(seq_df, par_df, title, filename):
    queries = seq_df["query"].unique()

    pg_seq = seq_df[seq_df["database"] == "PostgreSQL"]["median_ms"].values
    ch_seq = seq_df[seq_df["database"] == "ClickHouse"]["median_ms"].values
    pg_par = par_df[par_df["database"] == "PostgreSQL"]["median_ms"].values
    ch_par = par_df[par_df["database"] == "ClickHouse"]["median_ms"].values

    ratios_seq = pg_seq / ch_seq
    ratios_par = pg_par / ch_par

    fig, axes = plt.subplots(1, 2, figsize=(16, 7))

    colors_seq = ["green" if r > 1 else "red" for r in ratios_seq]
    bars1 = axes[0].bar(queries, ratios_seq, color=colors_seq, alpha=0.7)
    axes[0].axhline(y=1, color="black", linestyle="--", linewidth=2)
    axes[0].set_title("Последовательно\n(>1 = CH быстрее, <1 = PG быстрее)", fontsize=12)
    axes[0].set_xticklabels(queries, rotation=45, ha="right")
    axes[0].grid(axis="y", alpha=0.3)
    for bar, r in zip(bars1, ratios_seq):
        axes[0].annotate(f"{r:.1f}x", xy=(bar.get_x() + bar.get_width()/2, bar.get_height()),
                         xytext=(0, 3), textcoords="offset points",
                         ha="center", va="bottom", fontsize=9)

    colors_par = ["green" if r > 1 else "red" for r in ratios_par]
    bars2 = axes[1].bar(queries, ratios_par, color=colors_par, alpha=0.7)
    axes[1].axhline(y=1, color="black", linestyle="--", linewidth=2)
    axes[1].set_title("Параллельно (5 потоков)\n(>1 = CH быстрее, <1 = PG быстрее)", fontsize=12)
    axes[1].set_xticklabels(queries, rotation=45, ha="right")
    axes[1].grid(axis="y", alpha=0.3)
    for bar, r in zip(bars2, ratios_par):
        axes[1].annotate(f"{r:.1f}x", xy=(bar.get_x() + bar.get_width()/2, bar.get_height()),
                         xytext=(0, 3), textcoords="offset points",
                         ha="center", va="bottom", fontsize=9)

    plt.suptitle(title, fontsize=14, y=1.02)
    plt.tight_layout()
    plt.savefig(filename, dpi=300, bbox_inches="tight")
    print(f"График сохранён: {filename}")
    plt.show()

type_df = df[df["query"].str.startswith("Q")]
scale_df = df[df["query"].str.startswith(("S", "R"))]

type_seq = type_df[type_df["test_type"] == "Sequential"]
type_par = type_df[type_df["test_type"] == "Parallel"]
scale_seq = scale_df[scale_df["test_type"] == "Sequential"]
scale_par = scale_df[scale_df["test_type"] == "Parallel"]

plot_bars(type_seq, "Типы запросов — последовательно\nМедианное время выполнения, 20 запусков", "queries_sequential.png")
plot_bars(type_par, "Типы запросов — параллельно (5 потоков)\nМедианное время выполнения", "queries_parallel.png")
plot_ratio(type_seq, type_par, "Типы запросов: во сколько раз одна СУБД быстрее другой", "queries_ratio.png")

plot_bars(scale_seq, "Масштабирование — последовательно\nМедианное время выполнения, 20 запусков", "scale_sequential.png")
plot_bars(scale_par, "Масштабирование — параллельно (5 потоков)\nМедианное время выполнения", "scale_parallel.png")
plot_ratio(scale_seq, scale_par, "Масштабирование: во сколько раз одна СУБД быстрее другой", "scale_ratio.png")

print("\nВизуализация завершена.")