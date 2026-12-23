"""QA of the validation comparison, experiment H. Reads results and forecast files, writes nothing."""
import numpy as np
import pandas as pd

ZONES = ["DE_LU", "FR", "ES", "SE_1", "SE_2", "SE_3", "SE_4"]
TZ = "Europe/Berlin"
START, END = pd.Timestamp("2026-06-23", tz=TZ), pd.Timestamp("2026-08-22", tz=TZ)
rows = pd.read_csv("reports/results/backtest_core.csv", float_precision="round_trip")
rows = rows[(rows["split"] == "validation") & (rows["experiment"] == "H")]
daily = pd.read_csv("reports/results/daily_core.csv", float_precision="round_trip")
daily = daily[(daily["split"] == "validation") & (daily["experiment"] == "H")]
models = [name for name in rows["model"].unique() if name != "naive"]


def forecasts(model: str, zone: str) -> pd.DataFrame:
    return pd.read_parquet(f"data/forecasts/{model}/H/validation/{zone}.parquet")


print("1. Recompute from the forecast files, without the harness metrics")
worst, outside, wrong_actual = 0.0, 0, 0
for model in models:
    for zone in ZONES:
        frame, reference = forecasts(model, zone), forecasts("naive", zone)
        price = pd.read_parquet(f"data/processed/hourly/{zone}.parquet")["price"]
        outside += int(((frame.index < START) | (frame.index >= END)).sum()) + int(len(frame) != 1440)
        wrong_actual += int((frame["actual"] != price.reindex(frame.index)).sum())
        mae = (frame["actual"] - frame["forecast"]).abs().mean()
        relative = mae / (reference["actual"] - reference["forecast"]).abs().mean()
        saved = rows[(rows["model"] == model) & (rows["zone"] == zone)].iloc[0]
        worst = max(worst, abs(mae - saved["mae"]) / saved["mae"],
                    abs(relative - saved["relative_mae"]) / saved["relative_mae"])
print(f"   {len(models) * len(ZONES)} model and zone pairs. Largest relative difference of MAE and relative MAE "
      f"to the saved rows: {worst:.1e}")
print(f"   forecasts outside the validation days or not 1440 per zone: {outside}. "
      f"Actual prices that differ from the processed table: {wrong_actual}")
by_day = daily.groupby(["model", "zone"])["mae"].mean()
pooled = rows.set_index(["model", "zone"])["mae"]
print(f"   mean of the 60 daily MAE values against the pooled MAE, largest relative difference: "
      f"{((by_day - pooled).abs() / pooled).max():.1e}. Days per model and zone: "
      f"{daily.groupby(['model', 'zone']).size().unique().tolist()}")

print("\n2. Are mstl_182 and mstl_364 really different runs?")
for zone in ZONES:
    a, b, c = (forecasts(name, zone)["forecast"] for name in ("mstl_182", "mstl_364", "mstl_91"))
    print(f"   {zone:6s} largest forecast difference 182 vs 364: {(a - b).abs().max():9.4f}   "
          f"182 vs 91: {(a - c).abs().max():9.4f}")

print("\n3. Mean relative MAE over the seven zones, by half of the validation days")
day_mae = daily.pivot_table(index="delivery_day", columns=["model", "zone"], values="mae")
halves = {"first 30 days": day_mae.iloc[:30], "last 30 days": day_mae.iloc[30:], "all 60 days": day_mae}
table = {}
for label, part in halves.items():
    means = part.mean()
    table[label] = pd.Series({model: np.mean([means[(model, zone)] / means[("naive", zone)] for zone in ZONES])
                              for model in models})
print(pd.DataFrame(table).sort_values("all 60 days").round(4).to_string())

print("\n4. How often is each setting the best of the 15 in a zone, and its rank by the median over zones")
relative = rows[rows["model"] != "naive"].pivot(index="model", columns="zone", values="relative_mae")[ZONES]
best = relative.idxmin().value_counts()
summary = pd.DataFrame({"zones won": best, "median over zones": relative.median(axis=1),
                        "mean": relative.mean(axis=1)}).fillna({"zones won": 0})
print(summary.sort_values("mean").round(4).to_string())
print("   best setting per zone:", relative.idxmin().to_dict())

print("\n5. Bootstrap over the 60 validation days (2000 resamples of whole days, seed 42):")
print("   difference in mean relative MAE over the seven zones, other setting minus mstl_182")
rng = np.random.default_rng(42)
draws = rng.integers(0, 60, size=(2000, 60))


def mean_relative(model: str, picks: np.ndarray) -> np.ndarray:
    values = []
    for zone in ZONES:
        own, naive = day_mae[(model, zone)].to_numpy()[picks], day_mae[("naive", zone)].to_numpy()[picks]
        values.append(own.mean(axis=1) / naive.mean(axis=1))
    return np.mean(values, axis=0)


base = mean_relative("mstl_182", draws)
for other in ("mstl_364", "mstl_91", "mstl_56", "arima_28", "arima_small_28", "ets_56"):
    difference = mean_relative(other, draws) - base
    low, high = np.percentile(difference, [2.5, 97.5])
    print(f"   {other:15s} mean {difference.mean():+.4f}   95% interval {low:+.4f} to {high:+.4f}   "
          f"share of resamples where mstl_182 is better: {(difference > 0).mean():.1%}")
