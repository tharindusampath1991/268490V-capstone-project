"""Build the result tables of docs/MODEL_NOTES.md from the results files. Prints markdown.

Usage: python notes_fragments.py PROGRESS_VALIDATION PROGRESS_TEST
"""
import re
import sys
from datetime import datetime

import pandas as pd

ZONES = ["DE_LU", "FR", "ES", "SE_1", "SE_2", "SE_3", "SE_4"]
rows = pd.read_csv("reports/results/backtest_core.csv", float_precision="round_trip")


def part(split, experiment):
    return rows[(rows["split"] == split) & (rows["experiment"] == experiment)]


def markdown(frame, digits, first):
    """A frame as a markdown table. digits is one number or a dict per column."""
    lines = ["| " + " | ".join([first] + [str(c) for c in frame.columns]) + " |",
             "|" + "---|" * (len(frame.columns) + 1)]
    for name, values in frame.iterrows():
        cells = []
        for column, value in values.items():
            if isinstance(value, str):
                cells.append(value)
                continue
            places = digits[column] if isinstance(digits, dict) else digits
            cells.append("" if pd.isna(value) else f"{value:.{places}f}")
        label = name if name in ("Mean", "naive") or not re.match(r"[a-z]", name) else f"`{name}`"
        lines.append("| " + " | ".join([label] + cells) + " |")
    return "\n".join(lines)


def wall_clock(path):
    """Minutes from start to end per run label, from a progress file."""
    out, starts = {}, {}
    for line in open(path, encoding="utf-8"):
        match = re.match(r"=== (\S+)( Q| test)? (start|exit \d+ end) (?:(\d{4}-\d\d-\d\d) )?(\d\d:\d\d:\d\d)", line)
        if not match:
            continue
        label = match.group(1) + (match.group(2) or "")
        moment = datetime.strptime(match.group(5), "%H:%M:%S")
        if match.group(3) == "start":
            starts[label] = (moment, match.group(5))
        else:
            seconds = (moment - starts[label][0]).total_seconds() % 86400
            out[label] = (starts[label][1], match.group(5), seconds / 60)
    return out


validation = part("validation", "H")
order = (validation.pivot(index="model", columns="zone", values="relative_mae")[ZONES]
         .mean(axis=1).sort_values().index.tolist())

print("<!-- validation_relative -->")
table = validation.pivot(index="model", columns="zone", values="relative_mae")[ZONES]
table["Mean"] = table.mean(axis=1)
table["Mean without SE_2"] = table[[z for z in ZONES if z != "SE_2"]].mean(axis=1)
print(markdown(table.loc[order], 4, "Setting"))

for metric in ("mae", "rmse"):
    print(f"\n<!-- validation_{metric} -->")
    print(markdown(validation.pivot(index="model", columns="zone", values=metric)[ZONES].loc[order], 2, "Setting"))

print("\n<!-- validation_cost -->")
clock = wall_clock(sys.argv[1])
groups = validation.groupby("model")
cost = pd.DataFrame({
    "History days": groups["history_days"].first().astype(str),
    "Run started (UTC)": groups["run_started_utc"].first().str.slice(11, 19),
    "Day loops, sum (s)": groups["wall_seconds"].sum(),
    "Fastest zone (s)": groups["wall_seconds"].min(),
    "Slowest zone (s)": groups["wall_seconds"].max(),
    "Day loops per fit (s)": groups["wall_seconds"].sum() / 63,
    "Peak memory (MB)": groups["peak_memory_mb"].max(),
}).loc[order]
cost["Command, start to end (min)"] = [f"{clock[name][2]:.1f}" if name in clock else "not recorded" for name in order]
print(markdown(cost, {"Day loops, sum (s)": 1, "Fastest zone (s)": 1, "Slowest zone (s)": 1,
                      "Day loops per fit (s)": 2, "Peak memory (MB)": 0}, "Setting"))
total = sum(clock[name][2] for name in order if name in clock)
print(f"\nqueue of 14 commands: first start {min(v[0] for k, v in clock.items() if ' ' not in k)}, "
      f"last end {max(v[1] for k, v in clock.items() if ' ' not in k)}, sum of the 14 commands {total:.1f} min")
print(f"sum of the day loops of the 15 settings: {validation[validation['model'] != 'naive']['wall_seconds'].sum():.0f} s")


def per_zone(split, experiment, model="mstl_182"):
    frame = part(split, experiment)
    frame = frame[frame["model"] == model].set_index("zone").loc[ZONES]
    table = frame[["relative_mae", "mae", "rmse", "naive_mae", "wall_seconds", "peak_memory_mb", "mtus"]].copy()
    table.columns = ["Relative MAE", "MAE", "RMSE", "Naive MAE", "Day loop (s)", "Peak memory (MB)", "Market time units"]
    table["Market time units"] = table["Market time units"].astype(int).astype(str)
    mean = table[["Relative MAE", "MAE", "RMSE", "Naive MAE"]].mean()
    table.loc["Mean"] = [mean["Relative MAE"], mean["MAE"], mean["RMSE"], mean["Naive MAE"], float("nan"), float("nan"), ""]
    digits = {"Relative MAE": 4, "MAE": 2, "RMSE": 2, "Naive MAE": 2, "Day loop (s)": 1, "Peak memory (MB)": 0}
    return markdown(table, digits, "Zone"), frame


for split, experiment in (("validation", "H"), ("validation", "Q"), ("test", "H"), ("test", "Q")):
    text, frame = per_zone(split, experiment)
    print(f"\n<!-- mstl_182_{split}_{experiment} -->")
    print(text)
    print(f"\nsum of the day loops: {frame['wall_seconds'].sum():.0f} s = {frame['wall_seconds'].sum() / 60:.1f} min, "
          f"run started {frame['run_started_utc'].iloc[0]}, days {frame['days'].iloc[0]}, "
          f"empty forecasts {frame['empty_forecasts'].sum()}")

print("\n<!-- clock -->")
for label, (start, end, minutes) in {**clock, **wall_clock(sys.argv[2])}.items():
    print(f"{label}: {start} to {end}, {minutes:.1f} min")

print("\n<!-- run_settings -->")
print("hardware:", rows["hardware"].unique().tolist())
print("seed:", rows["seed"].unique().tolist(), "refit:", rows["refit_every_days"].unique().tolist(),
      "data:", rows["data_start"].unique().tolist(), rows["data_end"].unique().tolist(),
      "validation_start:", rows["validation_start"].unique().tolist(), "test_start:", rows["test_start"].unique().tolist())
print("rows in backtest_core.csv:", len(rows))
print(rows.groupby(["split", "experiment"])["model"].agg(["count", "nunique"]).to_string())
print("model_params of mstl_182:", rows[rows["model"] == "mstl_182"]["model_params"].unique().tolist())
