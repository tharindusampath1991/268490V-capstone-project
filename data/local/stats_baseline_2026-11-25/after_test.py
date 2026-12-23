"""Checks after the one test run of mstl_182. Reads results and forecast files, writes nothing."""
import pandas as pd

from epf.config import load_config
from epf.data.market_time import hourly_index
from epf.evaluation.cutoff import cut_columns, day_inputs
from epf.models.stats import StatsModel

ZONES = ["DE_LU", "FR", "ES", "SE_1", "SE_2", "SE_3", "SE_4"]
TZ = "Europe/Berlin"
rows = pd.read_csv("reports/results/backtest_core.csv", float_precision="round_trip")
test = rows[rows["split"] == "test"]
print("1. Rows of the test split per model and experiment")
print(test.groupby(["model", "experiment"]).size().to_string())
new = test[test["model"] == "mstl_182"]
print("   run started:", new["run_started_utc"].unique().tolist(), "| history_days", new["history_days"].unique().tolist(),
      "| refit", new["refit_every_days"].unique().tolist(), "| seed", new["seed"].unique().tolist(),
      "| days", new["days"].unique().tolist(), "| empty", new["empty_forecasts"].unique().tolist())

print("\n2. naive_mae of the new rows against the mae of the saved naive test rows")
naive = test[test["model"] == "naive"].set_index(["experiment", "zone"])["mae"]
equal = [row["naive_mae"] == naive[(row["experiment"], row["zone"])] for _, row in new.iterrows()]
print(f"   equal in {sum(equal)} of {len(equal)} rows")

print("\n3. Validation against test, mstl_182")
validation = rows[(rows["split"] == "validation") & (rows["model"] == "mstl_182")]
for experiment in ("H", "Q"):
    table = pd.DataFrame({
        "val rel MAE": validation[validation["experiment"] == experiment].set_index("zone")["relative_mae"],
        "test rel MAE": new[new["experiment"] == experiment].set_index("zone")["relative_mae"],
        "val MAE": validation[validation["experiment"] == experiment].set_index("zone")["mae"],
        "test MAE": new[new["experiment"] == experiment].set_index("zone")["mae"],
        "val naive MAE": validation[validation["experiment"] == experiment].set_index("zone")["naive_mae"],
        "test naive MAE": new[new["experiment"] == experiment].set_index("zone")["naive_mae"],
        "test RMSE": new[new["experiment"] == experiment].set_index("zone")["rmse"],
        "test seconds": new[new["experiment"] == experiment].set_index("zone")["wall_seconds"],
    }).loc[ZONES]
    table.loc["mean"] = table.mean()
    print(f"   experiment {experiment}")
    print(table.round(4).to_string())
print(f"   test run: sum of day loops {new['wall_seconds'].sum():.0f} s, peak memory {new['peak_memory_mb'].max():.0f} MB")

print("\n4. Two forecasts made again from a table that ends at the price cut, DE_LU, experiment H")
config = load_config()
price = pd.read_parquet("data/processed/hourly/DE_LU.parquet")
saved = pd.read_parquet("data/forecasts/mstl_182/H/test/DE_LU.parquet")
settings = config["models"]["mstl_182"]
columns = cut_columns(config)


def inputs_for(day: str):
    """Inputs of a delivery day from a table that holds no row from 00:00 of that day on."""
    start, end = pd.Timestamp(day, tz=TZ), pd.Timestamp(day, tz=TZ) + pd.DateOffset(days=1)
    return day_inputs(price[price.index < start], start, end, hourly_index(start, end), columns,
                      settings["history_days"])


# The first test day is a fit day. The fit days follow every 7 days.
for fit_day, day in (("2026-08-22", "2026-08-22"), ("2026-10-24", "2026-10-25"), ("2026-10-24", "2026-10-29")):
    model = StatsModel("mstl_182", settings)
    model.fit(inputs_for(fit_day))
    again = model.predict(inputs_for(day))
    difference = (again - saved.loc[again.index, "forecast"]).abs().max()
    print(f"   fit day {fit_day}, delivery day {day}: {len(again)} hours, last price seen "
          f"{inputs_for(day).prices.index.max()}, largest difference to the saved forecast {difference:.2e}")
