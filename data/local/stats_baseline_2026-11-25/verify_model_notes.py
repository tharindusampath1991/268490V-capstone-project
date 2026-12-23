"""Compare every table cell and the key numbers of docs/MODEL_NOTES.md with the results file. Writes nothing."""
import re

import pandas as pd

ZONES = ["DE_LU", "FR", "ES", "SE_1", "SE_2", "SE_3", "SE_4"]
rows = pd.read_csv("reports/results/backtest_core.csv", float_precision="round_trip")
notes = open("docs/MODEL_NOTES.md", encoding="utf-8").read()


def cell(model, split, experiment, zone, column):
    match = rows[(rows["model"] == model) & (rows["split"] == split)
                 & (rows["experiment"] == experiment) & (rows["zone"] == zone)]
    assert len(match) == 1
    return match.iloc[0][column]


def table_after(start):
    lines = notes[notes.index(start):].splitlines()
    first = next(i for i, line in enumerate(lines) if line.startswith("|"))
    out = []
    for line in lines[first + 2:]:
        if not line.startswith("|"):
            break
        out.append([part.strip().strip("`") for part in line.strip("|").split("|")])
    return out


checked = wrong = 0


def compare(found, expected):
    global checked, wrong
    checked += len(expected)
    wrong += sum(a != b for a, b in zip(found, expected)) + abs(len(found) - len(expected))


for start, metric, digits in (("Relative MAE:", "relative_mae", 4), ("MAE in EUR/MWh:", "mae", 2),
                              ("RMSE in EUR/MWh:", "rmse", 2)):
    body = table_after(start)
    assert len(body) == 16, len(body)
    for name, *values in body:
        numbers = [cell(name, "validation", "H", zone, metric) for zone in ZONES]
        expected = [f"{value:.{digits}f}" for value in numbers]
        if metric == "relative_mae":
            expected += [f"{sum(numbers) / 7:.4f}", f"{(sum(numbers) - numbers[4]) / 6:.4f}"]
        compare(values, expected)

for name, history, started, loops, fastest, slowest, per_fit, peak, command in table_after("Time and memory. \"Day loops per fit\""):
    seconds = [cell(name, "validation", "H", zone, "wall_seconds") for zone in ZONES]
    memory = max(cell(name, "validation", "H", zone, "peak_memory_mb") for zone in ZONES)
    compare([history, started, loops, fastest, slowest, per_fit, peak],
            [str(cell(name, "validation", "H", "DE_LU", "history_days")),
             cell(name, "validation", "H", "DE_LU", "run_started_utc")[11:19],
             f"{sum(seconds):.1f}", f"{min(seconds):.1f}", f"{max(seconds):.1f}", f"{sum(seconds) / 63:.2f}",
             f"{memory:.0f}"])

sections = {("validation", "Q"): "### 10. Experiment Q, validation", ("validation", "H"): "For comparison, `mstl_182`",
            ("test", "H"): "Experiment H:", ("test", "Q"): "Experiment Q:"}
for (split, experiment), start in sections.items():
    body = table_after(start)
    assert len(body) == 8, (start, len(body))
    means = []
    for zone, relative, mae, rmse, naive, seconds, memory, mtus in body[:7]:
        numbers = [cell("mstl_182", split, experiment, zone, c) for c in ("relative_mae", "mae", "rmse", "naive_mae")]
        means.append(numbers)
        compare([relative, mae, rmse, naive, seconds, memory, mtus],
                [f"{numbers[0]:.4f}", f"{numbers[1]:.2f}", f"{numbers[2]:.2f}", f"{numbers[3]:.2f}",
                 f"{cell('mstl_182', split, experiment, zone, 'wall_seconds'):.1f}",
                 f"{cell('mstl_182', split, experiment, zone, 'peak_memory_mb'):.0f}",
                 str(cell("mstl_182", split, experiment, zone, "mtus"))])
    frame = pd.DataFrame(means).mean()
    compare(body[7][1:5], [f"{frame[0]:.4f}", f"{frame[1]:.2f}", f"{frame[2]:.2f}", f"{frame[3]:.2f}"])
print(f"table cells checked: {checked}, wrong: {wrong}")


def total(split, experiment=None, model="mstl_182", column="wall_seconds"):
    part = rows[(rows["model"] == model) & (rows["split"] == split)]
    return part[part["experiment"] == experiment][column].sum() if experiment else part[column].sum()


def mean_relative(split, experiment):
    part = rows[(rows["model"] == "mstl_182") & (rows["split"] == split) & (rows["experiment"] == experiment)]
    return part["relative_mae"].mean()


validation = rows[(rows["split"] == "validation") & (rows["experiment"] == "H") & (rows["model"] != "naive")]
claims = {
    "validation H mean": f"{mean_relative('validation', 'H'):.4f} on validation H",
    "validation Q mean": f"{mean_relative('validation', 'Q'):.4f} on validation Q",
    "test H mean": f"{mean_relative('test', 'H'):.4f} on test H",
    "test Q mean": f"{mean_relative('test', 'Q'):.4f} on test Q",
    "Q validation loops": f"The day loops sum to {total('validation', 'Q'):.0f} seconds",
    "test loops": f"{total('test', 'H'):.0f} seconds on H and {total('test', 'Q'):.0f} seconds on Q, {total('test'):.0f} seconds in all",
    "15 settings loops": f"The day loops of the 15 settings sum to {validation['wall_seconds'].sum():.0f} seconds",
    "rows": f"holds {len(rows)} rows",
    "lowest relative MAE": f"any zone is {validation['relative_mae'].min():.4f}",
    "peak memory test": f"The peak memory was {rows[(rows['model'] == 'mstl_182') & (rows['split'] == 'test')]['peak_memory_mb'].max():.0f} MB",
}
for name, sentence in claims.items():
    print(f"{'ok   ' if sentence in notes else 'WRONG'} {name}: {sentence}")
print("placeholders left:", notes.count("{{"), "| lines:", notes.count("\n"))
