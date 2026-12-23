"""Compare the numbers in the tables of DECISIONS and README with backtest_core.csv. Writes nothing."""
import re

import pandas as pd

ZONES = ["DE_LU", "FR", "ES", "SE_1", "SE_2", "SE_3", "SE_4"]
rows = pd.read_csv("reports/results/backtest_core.csv", float_precision="round_trip")


def cell(model, split, experiment, zone, column):
    match = rows[(rows["model"] == model) & (rows["split"] == split)
                 & (rows["experiment"] == experiment) & (rows["zone"] == zone)]
    assert len(match) == 1, (model, split, experiment, zone, len(match))
    return match.iloc[0][column]


def table_rows(text, start):
    """The cells of the markdown table that follows the heading or sentence start."""
    lines = text[text.index(start):].splitlines()
    first = next(i for i, line in enumerate(lines) if line.startswith("|"))
    out = []
    for line in lines[first + 2:]:
        if not line.startswith("|"):
            break
        out.append([part.strip().strip("`") for part in line.strip("|").split("|")])
    return out


wrong = 0
decisions = open("docs/DECISIONS.md", encoding="utf-8").read()
readme = open("README.md", encoding="utf-8").read()

checked = 0
for name, *values in table_rows(decisions, "## 64."):
    relative = [cell(name, "validation", "H", zone, "relative_mae") for zone in ZONES]
    seconds = sum(cell(name, "validation", "H", zone, "wall_seconds") for zone in ZONES)
    expected = [f"{value:.4f}" for value in relative] + [f"{sum(relative) / 7:.4f}", f"{seconds:.1f}"]
    wrong += sum(a != b for a, b in zip(values, expected))
    checked += len(expected)
print(f"DECISIONS entry 64 table: {checked} cells checked, {wrong} wrong so far")

before = wrong
for zone, *values in table_rows(decisions, "## 67."):
    if zone == "Mean":
        expected = [f"{sum(cell('mstl_182', 'test', e, z, 'relative_mae') for z in ZONES) / 7:.4f}" for e in "HQ"]
        values = [values[0], values[3]]
    else:
        expected = [f"{cell('mstl_182', 'test', e, zone, c):.{d}f}" for e in "HQ"
                    for c, d in (("relative_mae", 4), ("mae", 2), ("rmse", 2))]
    wrong += sum(a != b for a, b in zip(values, expected))
    checked += len(expected)
print(f"DECISIONS entry 67 table: {wrong - before} wrong")

before = wrong
for label, *values in table_rows(readme, "Relative MAE of `mstl_182`"):
    zone = label.split(" ")[0]
    pairs = [("validation", "H"), ("validation", "Q"), ("test", "H"), ("test", "Q")]
    if zone == "Mean":
        expected = [f"{sum(cell('mstl_182', s, e, z, 'relative_mae') for z in ZONES) / 7:.4f}" for s, e in pairs]
    else:
        expected = [f"{cell('mstl_182', s, e, zone, 'relative_mae'):.4f}" for s, e in pairs]
    wrong += sum(a != b for a, b in zip(values, expected))
    checked += len(expected)
print(f"README table: {wrong - before} wrong")

q = [cell("mstl_182", "validation", "Q", zone, "relative_mae") for zone in ZONES]
q_seconds = sum(cell("mstl_182", "validation", "Q", zone, "wall_seconds") for zone in ZONES)
entry_66 = decisions[decisions.index("## 66."):decisions.index("## 67.")]
found = re.findall(r"0\.\d{4}", entry_66)
expected = [f"{value:.4f}" for value in q] + [f"{sum(q) / 7:.4f}"]
print(f"DECISIONS entry 66: relative MAE values {found == expected}, seconds {f'{q_seconds:.0f}' in entry_66}")
test_seconds = rows[(rows["model"] == "mstl_182") & (rows["split"] == "test")]["wall_seconds"].sum()
print(f"DECISIONS entry 67: seconds {f'{test_seconds:.0f}' in decisions}")
print(f"cells checked in tables: {checked}, wrong: {wrong}")
print("rows per model, split and experiment:")
print(rows.groupby(["split", "experiment"])["model"].agg(["count", "nunique"]).to_string())
