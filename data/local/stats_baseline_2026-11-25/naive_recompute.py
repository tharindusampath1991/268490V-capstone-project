"""Recompute the naive MAE and RMSE on the validation days with a plain shift. Writes nothing."""
import numpy as np
import pandas as pd

TZ = "Europe/Berlin"
START, END = pd.Timestamp("2026-06-23", tz=TZ), pd.Timestamp("2026-08-22", tz=TZ)
saved = pd.read_csv("reports/results/backtest_core.csv", float_precision="round_trip")
saved = saved[(saved["model"] == "naive") & (saved["split"] == "validation")]
print(f"saved validation rows: {len(saved)}")
print(f"{'zone':6s} exp  {'mtus':>5s} {'MAE shift':>18s} {'MAE saved':>18s} {'RMSE shift':>18s} {'RMSE saved':>18s}  max rel diff")
worst = 0.0
for experiment, folder, lag in (("H", "hourly", 168), ("Q", "quarter_hour", 672)):
    for zone in ["DE_LU", "FR", "ES", "SE_1", "SE_2", "SE_3", "SE_4"]:
        price = pd.read_parquet(f"data/processed/{folder}/{zone}.parquet")["price"]
        error = (price - price.shift(lag))[(price.index >= START) & (price.index < END)]
        mae, rmse = error.abs().mean(), np.sqrt((error ** 2).mean())
        row = saved[(saved["zone"] == zone) & (saved["experiment"] == experiment)].iloc[0]
        diff = max(abs(mae - row["mae"]) / row["mae"], abs(rmse - row["rmse"]) / row["rmse"])
        worst = max(worst, diff)
        print(f"{zone:6s} {experiment}    {len(error):5d} {mae:18.12f} {row['mae']:18.12f} {rmse:18.12f} {row['rmse']:18.12f}  {diff:.1e}")
        assert len(error) == row["mtus"] and error.notna().all()
print(f"largest relative difference over the 14 rows: {worst:.1e}")
