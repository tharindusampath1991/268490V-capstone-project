"""Print the validation comparison of experiment H from backtest_core.csv. Writes nothing."""
import sys

import pandas as pd

ZONES = ["DE_LU", "FR", "ES", "SE_1", "SE_2", "SE_3", "SE_4"]
rows = pd.read_csv("reports/results/backtest_core.csv", float_precision="round_trip")
rows = rows[(rows["split"] == "validation") & (rows["experiment"] == sys.argv[1])]
print(f"rows: {len(rows)}, models: {rows['model'].nunique()}, runs per model and zone: "
      f"{rows.groupby(['model', 'zone']).size().unique().tolist()}")
print(f"days {rows['days'].unique().tolist()}, mtus {rows['mtus'].unique().tolist()}, "
      f"empty forecasts {rows['empty_forecasts'].unique().tolist()}, seed {rows['seed'].unique().tolist()}, "
      f"refit {rows['refit_every_days'].unique().tolist()}")
naive = rows[rows["model"] == "naive"].set_index("zone")["mae"]
same_reference = all(abs(row["naive_mae"] - naive[row["zone"]]) == 0 for _, row in rows.iterrows())
print(f"naive_mae of every row equals the saved naive row of its zone: {same_reference}")

for metric, digits in (("relative_mae", 4), ("mae", 2), ("rmse", 2)):
    table = rows.pivot(index="model", columns="zone", values=metric)[ZONES]
    table["mean"] = table.mean(axis=1)
    if metric == "relative_mae":
        table["mean without SE_2"] = table[[zone for zone in ZONES if zone != "SE_2"]].mean(axis=1)
        order = table.sort_values("mean").index
    print(f"\n{metric}, sorted by the mean relative MAE over the seven zones")
    print(table.loc[order].round(digits).to_string())

cost = rows.groupby("model").agg(history_days=("history_days", "first"),
                                 wall_seconds=("wall_seconds", "sum"),
                                 peak_memory_mb=("peak_memory_mb", "max"))
print("\nrun time (sum of the seven day loops, seconds) and peak memory (MB)")
print(cost.loc[order].round(1).to_string())
