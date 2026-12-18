import pandas as pd
import matplotlib.pyplot as plt
import numpy as np

df = pd.read_csv("benchmark_results.csv")

fig, ax = plt.subplots(figsize=(14, 7))

seq_df = df[df['test_type'] == 'Sequential']
queries = seq_df['query'].unique()
x = np.arange(len(queries))
width = 0.35

pg_times = seq_df[seq_df['database'] == 'PostgreSQL']['median_ms'].values
ch_times = seq_df[seq_df['database'] == 'ClickHouse']['median_ms'].values

bars1 = ax.bar(x - width/2, pg_times, width, label='PostgreSQL', color='#336791')
bars2 = ax.bar(x + width/2, ch_times, width, label='ClickHouse', color='#E24A33')

ax.set_xlabel('Запрос', fontsize=12)
ax.set_ylabel('Время выполнения (мс)', fontsize=12)
ax.set_title('Последовательный тест (1 пользователь)\nМедианное время выполнения, 20 запусков', fontsize=14)
ax.set_xticks(x)
ax.set_xticklabels(queries, rotation=45, ha='right')
ax.legend()
ax.grid(axis='y', alpha=0.3)
ax.set_yscale('log')

for bar in bars1:
    height = bar.get_height()
    ax.annotate(f'{height:.2f}',
                xy=(bar.get_x() + bar.get_width() / 2, height),
                xytext=(0, 3),
                textcoords="offset points",
                ha='center', va='bottom', fontsize=8)

for bar in bars2:
    height = bar.get_height()
    ax.annotate(f'{height:.2f}',
                xy=(bar.get_x() + bar.get_width() / 2, height),
                xytext=(0, 3),
                textcoords="offset points",
                ha='center', va='bottom', fontsize=8)

plt.tight_layout()
plt.savefig("sequential_test.png", dpi=300, bbox_inches='tight')
print(" График сохранён: sequential_test.png")
plt.show()

fig, ax = plt.subplots(figsize=(14, 7))

par_df = df[df['test_type'] == 'Parallel']
queries = par_df['query'].unique()
x = np.arange(len(queries))

pg_times = par_df[par_df['database'] == 'PostgreSQL']['median_ms'].values
ch_times = par_df[par_df['database'] == 'ClickHouse']['median_ms'].values

bars1 = ax.bar(x - width/2, pg_times, width, label='PostgreSQL', color='#336791')
bars2 = ax.bar(x + width/2, ch_times, width, label='ClickHouse', color='#E24A33')

ax.set_xlabel('Запрос', fontsize=12)
ax.set_ylabel('Время выполнения (мс)', fontsize=12)
ax.set_title('Параллельный тест (5 пользователей)\nМедианное время выполнения', fontsize=14)
ax.set_xticks(x)
ax.set_xticklabels(queries, rotation=45, ha='right')
ax.legend()
ax.grid(axis='y', alpha=0.3)
ax.set_yscale('log')

for bar in bars1:
    height = bar.get_height()
    ax.annotate(f'{height:.1f}',
                xy=(bar.get_x() + bar.get_width() / 2, height),
                xytext=(0, 3),
                textcoords="offset points",
                ha='center', va='bottom', fontsize=8)

for bar in bars2:
    height = bar.get_height()
    ax.annotate(f'{height:.1f}',
                xy=(bar.get_x() + bar.get_width() / 2, height),
                xytext=(0, 3),
                textcoords="offset points",
                ha='center', va='bottom', fontsize=8)

plt.tight_layout()
plt.savefig("parallel_test.png", dpi=300, bbox_inches='tight')
print(" График сохранён: parallel_test.png")
plt.show()

fig, axes = plt.subplots(1, 2, figsize=(16, 7))

ratios_seq = pg_times_seq = seq_df[seq_df['database'] == 'PostgreSQL']['median_ms'].values / seq_df[seq_df['database'] == 'ClickHouse']['median_ms'].values
colors_seq = ['green' if r > 1 else 'red' for r in ratios_seq]
bars1 = axes[0].bar(queries, ratios_seq, color=colors_seq, alpha=0.7)
axes[0].axhline(y=1, color='black', linestyle='--', linewidth=2)
axes[0].set_title('Последовательный тест\n(>1 = CH быстрее, <1 = PG быстрее)', fontsize=12)
axes[0].set_xticklabels(queries, rotation=45, ha='right')
axes[0].grid(axis='y', alpha=0.3)
for bar, ratio in zip(bars1, ratios_seq):
    axes[0].annotate(f'{ratio:.1f}x',
                xy=(bar.get_x() + bar.get_width() / 2, bar.get_height()),
                xytext=(0, 3),
                textcoords="offset points",
                ha='center', va='bottom', fontsize=9)

ratios_par = par_df[par_df['database'] == 'PostgreSQL']['median_ms'].values / par_df[par_df['database'] == 'ClickHouse']['median_ms'].values
colors_par = ['green' if r > 1 else 'red' for r in ratios_par]
bars2 = axes[1].bar(queries, ratios_par, color=colors_par, alpha=0.7)
axes[1].axhline(y=1, color='black', linestyle='--', linewidth=2)
axes[1].set_title('Параллельный тест (5 потоков)\n(>1 = CH быстрее, <1 = PG быстрее)', fontsize=12)
axes[1].set_xticklabels(queries, rotation=45, ha='right')
axes[1].grid(axis='y', alpha=0.3)
for bar, ratio in zip(bars2, ratios_par):
    axes[1].annotate(f'{ratio:.1f}x',
                xy=(bar.get_x() + bar.get_width() / 2, bar.get_height()),
                xytext=(0, 3),
                textcoords="offset points",
                ha='center', va='bottom', fontsize=9)

plt.suptitle('Сравнение производительности: во сколько раз одна СУБД быстрее другой', fontsize=14, y=1.02)
plt.tight_layout()
plt.savefig("speed_ratio_comparison.png", dpi=300, bbox_inches='tight')
print(" График сохранён: speed_ratio_comparison.png")
plt.show()

print("\n Визуализация завершена!")