"""Run one zone twice in memory and compare with the saved row. Writes nothing.

Usage: python run_twice.py ZONE MODEL [MODEL ...]
"""
import sys

import pandas as pd

from epf.config import load_config, ordered_zones
from epf.evaluation.backtest import backtest_zone, build_model

config = load_config()
zone = next(zone for zone in ordered_zones(config) if zone.key == sys.argv[1])
saved = pd.read_csv("reports/results/backtest_core.csv", float_precision="round_trip")
print(f"{'model':16s} {'zone':6s} {'MAE run 1':>20s} {'MAE run 2':>20s} {'MAE saved':>20s} "
      f"{'largest forecast difference':>28s} {'run 1 = saved':>14s}")
for name in sys.argv[2:]:
    outcomes = [backtest_zone(config, zone, "H", "validation", build_model(config, name),
                              {"model": name, "split": "validation"}) for _ in range(2)]
    first, second = (outcome.scored["forecast"] for outcome in outcomes)
    row = saved[(saved["model"] == name) & (saved["zone"] == zone.key)
                & (saved["experiment"] == "H") & (saved["split"] == "validation")].iloc[-1]
    mae_1, mae_2 = outcomes[0].row["mae"], outcomes[1].row["mae"]
    print(f"{name:16s} {zone.key:6s} {mae_1:20.15f} {mae_2:20.15f} {row['mae']:20.15f} "
          f"{(first - second).abs().max():28.3e} {str(mae_1 == row['mae']):>14s}", flush=True)
