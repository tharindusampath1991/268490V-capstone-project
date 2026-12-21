"""The architecture diagram: the lists NODES and EDGES, written as Mermaid text and as a PNG.

Usage, from the repo root:
    .venv\\Scripts\\python -m epf.architecture

NODES holds one entry per box and EDGES one entry per arrow. Both pictures
come from these two lists: the Mermaid block of docs/architecture.md and
docs/architecture.png. POSITIONS places the boxes of the PNG on a grid.
Mermaid places its boxes itself.

The picture shows the six steps of the project and the files between them:
download, build, backtest, compare, daily update and dashboard. Steps 1 to 4
are the pipeline of the experiments. Step 5 forecasts the next day from live
data, and step 6 is the page that shows the forecasts. One box stands for all
the modules of its step. A label says what the step does and names no module.
The modules of every box are listed in docs/architecture.md, and a test
compares that page with the paths of NODES.

A node has one of four kinds:
    command    a step: modules with a __main__ guard, run from the command line
    module     code that a step imports
    data       files that a step writes
    document   a text file that a person writes
A tracked file or folder is named by its path from the repo root. A folder
that git ignores is named by its key under paths in the config, and {folder}
in its label is filled with the config value. The first line of a label is
its title.

An arrow into a data box is a write. An arrow out of a data or document box
is a read. An arrow out of the module box points to a step that imports it.

An outside service is not a node. The label of the node that calls it names
it. This module has a __main__ guard and is not a node either: it draws the
picture and is no step of the pipeline. The command runs no model and opens
no data file. It reads the config for the folder names.
"""

from pathlib import Path
from typing import NamedTuple

import matplotlib
import matplotlib.pyplot as plt
from matplotlib.figure import Figure
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Patch

from epf.config import REPO_ROOT, load_config
from epf.eda.price_plots import BLUE, DPI, INK, INK_SOFT, SURFACE

DOCUMENT_PATH = REPO_ROOT / "docs" / "architecture.md"
PICTURE_PATH = REPO_ROOT / "docs" / "architecture.png"
START_MARKER = "<!-- diagram:start -->"
END_MARKER = "<!-- diagram:end -->"

COMMAND, MODULE, DATA, DOCUMENT = "command", "module", "data", "document"
CODE_KINDS = (COMMAND, MODULE)   # drawn with square corners. The other kinds get round corners.
KINDS = {                        # kind to its line in the legend of the PNG
    COMMAND: "step: commands that are run from the command line",
    MODULE: "code: modules that a step imports",
    DATA: "data: files that a step writes",
    DOCUMENT: "document: a text file that a person writes",
}
MERMAID_SHAPES = {               # kind to what stands before and after a label in Mermaid
    COMMAND: ('["', '"]'),       # rectangle
    MODULE: ('[["', '"]]'),      # rectangle with double sides
    DATA: ('[("', '")]'),        # cylinder
    DOCUMENT: ('[/"', '"/]'),    # parallelogram
}
ORANGE = "#eb6834"
COLOURS = {                      # kind to the colour of the edge and of the fill of its box
    COMMAND: (BLUE, "#dbe9fa"),
    MODULE: (BLUE, SURFACE),
    DATA: (ORANGE, "#fde3d6"),
    DOCUMENT: (ORANGE, SURFACE),
}
TITLE = "Architecture: from the downloads to the dashboard, in six steps"
NOTE = ("Follow the numbers 1 to 6. An arrow into a data box is a write, and an arrow out of one "
        "is a read.\nThe files of every box are listed in docs/architecture.md. Both pictures are "
        "written by python -m epf.architecture.")

MAX_LABEL_LINES = 5   # the title and at most four lines under it, so that a label fits its box
MAX_LINE_LENGTH = 30  # characters, so that a line fits the width of a box

CELL_WIDTH = 2.6      # inches from one column of the grid to the next
CELL_HEIGHT = 1.75    # inches from one row of the grid to the next
BOX_WIDTH = 2.2       # inches
BOX_HEIGHT = 1.2
ROUNDING = 0.16       # inches, the corner of a data box
TOP = 0.95            # inches above the grid, for the title and the note
BOTTOM = 0.7          # inches below the grid, for the legend
LINE_HEIGHT = 0.17    # inches from one line of a label to the next
TITLE_GAP = 0.03      # inches between the title of a label and its other lines
TITLE_SIZE = 10.5     # points
BODY_SIZE = 9
LEGEND_COLUMNS = 2


class Node(NamedTuple):
    """One box: its id, its label, its kind, and the paths or the config key it names."""

    id: str
    label: str
    kind: str
    paths: tuple[str, ...] = ()
    key: str = ""


class Edge(NamedTuple):
    """One arrow from the node source to the node target, with a short label or none."""

    source: str
    target: str
    label: str = ""


NODES = [
    Node("config", "Config\nconfig/config.yaml\nzones, dates, splits, models.\n"
         "Every step reads it.", DOCUMENT, ("config/config.yaml", "config/approved_gaps.yaml")),
    Node("downloads", "1. Download and check\nprices, forecasts, load and\n"
         "weather from ENTSO-E and\nOpen-Meteo, two data checks",
         COMMAND, ("src/epf/data/download_prices.py", "src/epf/data/download_forecasts.py",
                   "src/epf/data/download_actual_load.py", "src/epf/data/download_weather.py",
                   "scripts/check_coverage.py", "src/epf/data/crosscheck_prices.py")),
    Node("raw", "Raw files\n{folder}\none file per dataset,\nzone and year", DATA, key="raw"),
    Node("build", "2. Build\nclean the raw files,\nwrite the tables,\nvalidate them",
         COMMAND, ("src/epf/data/build_dataset.py", "src/epf/data/clean.py",
                   "src/epf/data/validate.py")),
    Node("processed", "Modelling tables\n{folder}\nhourly, 15-minute and\n"
         "weather, one file per zone", DATA, key="processed"),
    Node("rule_and_models", "Leakage rule and models\na model sees only what is\n"
         "known on the day before.\nnaive, MSTL, LightGBM,\nChronos-2, TimesFM",
         MODULE, ("src/epf/evaluation/cutoff.py", "src/epf/models/naive.py",
                  "src/epf/models/stats.py", "src/epf/models/lgbm.py",
                  "src/epf/models/chronos2.py", "src/epf/models/chronos2_cov.py",
                  "src/epf/models/chronos2_ft.py", "src/epf/models/timesfm25.py",
                  "src/epf/models/zero_shot.py", "src/epf/features/builder.py")),
    Node("backtest", "3. Backtest\none forecast per zone and\ndelivery day, then its score,\n"
         "and the LoRA fine-tune",
         COMMAND, ("src/epf/evaluation/backtest.py", "src/epf/evaluation/quantiles.py",
                   "src/epf/evaluation/zero_shot_quantiles.py", "src/epf/models/finetune.py",
                   "scripts/finetune_trial.py")),
    Node("results", "Forecasts and results\n{folder}\nreports/results, CSV files",
         DATA, ("reports/results/backtest_core.csv", "reports/results/daily_core.csv",
                "reports/results/quantile_core.csv"), key="forecasts"),
    Node("compare", "4. Compare\nresults table, comparison\nfile, figures, firmness,\n"
         "significance test, slices,\nwidening of the intervals",
         COMMAND, ("src/epf/evaluation/tables.py", "src/epf/evaluation/comparison.py",
                   "src/epf/evaluation/comparison_figures.py", "src/epf/evaluation/firmness.py",
                   "src/epf/evaluation/significance.py", "src/epf/evaluation/slices.py",
                   "src/epf/evaluation/diagnostic_figures.py",
                   "src/epf/evaluation/widening.py")),
    Node("report", "Comparison files\ncomparison_core.md,\nsignificance and slices\n"
         "files, result figures",
         DATA, ("reports/results/comparison_core.md",
                "reports/results/significance_core_validation.csv",
                "reports/results/significance_core_validation.md",
                "reports/results/significance_core_test.csv",
                "reports/results/significance_core_test.md",
                "reports/results/slices_core_validation.csv",
                "reports/results/slices_core_validation.md",
                "reports/results/slices_core_test.csv",
                "reports/results/slices_core_test.md", "reports/results/widening_core.csv",
                "reports/figures")),
    Node("explore", "Explore (EDA)\nprice and driver figures,\ntrain days only, and\n"
         "feature frames to look at",
         COMMAND, ("src/epf/eda/price_figures.py", "src/epf/eda/driver_figures.py",
                   "src/epf/features/build.py")),
    Node("explore_files", "EDA files\nreports/figures\n{folder}",
         DATA, ("reports/figures",), key="features"),
    Node("update", "5. Daily update\ndownload a short window\nfrom ENTSO-E, forecast the\n"
         "next day for every zone", COMMAND, ("src/epf/live/update.py",)),
    Node("live", "Live files\n{folder}\nthe raw window, the forecast\n"
         "and the status of each run", DATA, key="live"),
    Node("dashboard", "6. Dashboard\nforecast, bands and cheapest\nhours per zone, for the next\n"
         "day and for saved days", COMMAND, ("src/epf/dashboard/app.py",)),
]

EDGES = [
    Edge("config", "downloads"),
    Edge("downloads", "raw"),
    Edge("raw", "build"),
    Edge("build", "processed"),
    Edge("processed", "backtest"),
    Edge("rule_and_models", "backtest", "cut inputs, forecast"),
    Edge("backtest", "results"),
    Edge("results", "compare"),
    Edge("compare", "report"),
    Edge("processed", "explore"),
    Edge("explore", "explore_files"),
    Edge("rule_and_models", "update", "cut inputs, forecast"),
    Edge("update", "live"),
    Edge("live", "dashboard"),
    Edge("results", "dashboard"),
]

POSITIONS = {   # id to (column, row). Column 0 is at the left and row 0 at the top.
    "config": (0, 0), "rule_and_models": (2, 0),                               # given to a step
    "downloads": (0, 1), "build": (1, 1), "backtest": (2, 1), "compare": (3, 1),   # the steps
    "raw": (0, 2), "processed": (1, 2), "results": (2, 2), "report": (3, 2),   # written by a step
    "explore": (1, 3), "explore_files": (2, 3),                                # the side branch
    # The daily update. Cell (3, 0) stays empty for the label of the arrow from the module
    # box, and cell (4, 1) for the arrow down to the live files.
    "update": (4, 0), "live": (4, 2),
    "dashboard": (3, 3),   # the page, one row under the two data boxes that it reads
}


def label_text(node: Node, config: dict) -> str:
    """Return the label of a node, with {folder} filled from paths of the config.

    Input: a node and the config dictionary.
    Output: the label, its lines parted by a line feed.
    """
    return node.label.format(folder=config["paths"][node.key]) if node.key else node.label


def mermaid_text(config: dict) -> str:
    """Return the Mermaid flowchart of NODES and EDGES, drawn from left to right.

    Input: the config dictionary, for the folder names.
    Output: the text without a fence: the first line, one line per node, then
        one line per edge. The lines are parted by a line feed.
    """
    lines = ["flowchart LR"]
    for node in NODES:
        opening, closing = MERMAID_SHAPES[node.kind]
        label = label_text(node, config).replace("\n", "<br/>")
        lines.append(f"    {node.id}{opening}{label}{closing}")
    for edge in EDGES:
        arrow = f'-->|"{edge.label}"|' if edge.label else "-->"
        lines.append(f"    {edge.source} {arrow} {edge.target}")
    return "\n".join(lines)


def write_mermaid(path: Path, text: str) -> None:
    """Put the Mermaid text as a fenced block between the two marker lines of a document.

    Input: the path of a Markdown file that holds START_MARKER and, after it,
        END_MARKER, and the text of mermaid_text.
    Output: nothing. What stood between the markers is replaced. Every other
        line stays as it is. The block is written with LF line ends.
    Raises ValueError when a marker is missing. The file is not written then.
    """
    before, start, rest = path.read_bytes().decode("utf-8").partition(START_MARKER)
    _, end, after = rest.partition(END_MARKER)
    if not start or not end:
        raise ValueError(f"{path.name} needs the marker line {START_MARKER} and, after it, "
                         f"the marker line {END_MARKER}.")
    block = f"{START_MARKER}\n```mermaid\n{text}\n```\n{END_MARKER}"
    path.write_bytes((before + block + after).encode("utf-8"))   # bytes, so no CRLF on Windows


def centre(node_id: str) -> tuple[float, float]:
    """Return the middle of the box of a node, in inches from the left and from the top."""
    column, row = POSITIONS[node_id]
    return (column + 0.5) * CELL_WIDTH, TOP + (row + 0.5) * CELL_HEIGHT


def draw_code_box(ax: plt.Axes, middle: tuple[float, float], label: str,
                  kind: str) -> FancyBboxPatch:
    """Draw the box of a command or a module, with square corners, and return it."""
    return _draw_box(ax, middle, label, kind, "square,pad=0")


def draw_data_box(ax: plt.Axes, middle: tuple[float, float], label: str,
                  kind: str) -> FancyBboxPatch:
    """Draw the box of data or of a document, with round corners, and return it."""
    return _draw_box(ax, middle, label, kind, f"round,pad=0,rounding_size={ROUNDING}")


def _draw_box(ax: plt.Axes, middle: tuple[float, float], label: str, kind: str,
              style: str) -> FancyBboxPatch:
    """Draw one box in the colours of its kind and write its label into its middle.

    The first line of the label is the title, in bold. The other lines stand under it.
    """
    x, y = middle
    edge_colour, fill = COLOURS[kind]
    box = FancyBboxPatch((x - BOX_WIDTH / 2, y - BOX_HEIGHT / 2), BOX_WIDTH, BOX_HEIGHT,
                         boxstyle=style, facecolor=fill, edgecolor=edge_colour, linewidth=1.2)
    ax.add_patch(box)
    title, _, body = label.partition("\n")
    split = y - LINE_HEIGHT * body.count("\n") / 2   # the title ends and the body starts here
    ax.text(x, split - TITLE_GAP, title, ha="center", va="bottom", fontsize=TITLE_SIZE,
            fontweight="bold", color=INK)
    ax.text(x, split, body, ha="center", va="top", fontsize=BODY_SIZE, color=INK,
            linespacing=1.35)
    return box


def draw_arrow(ax: plt.Axes, start: FancyBboxPatch, end: FancyBboxPatch,
               label: str) -> FancyArrowPatch:
    """Draw a straight arrow from the edge of one box to the edge of another.

    Input: the two boxes and the label of the edge. The line runs from middle
        to middle, and matplotlib cuts off the part inside the two boxes. A
        label is written half way, on a patch in the colour of the paper.
    """
    tail = (start.get_x() + start.get_width() / 2, start.get_y() + start.get_height() / 2)
    head = (end.get_x() + end.get_width() / 2, end.get_y() + end.get_height() / 2)
    arrow = FancyArrowPatch(tail, head, patchA=start, patchB=end, arrowstyle="-|>",
                            mutation_scale=13, shrinkA=2, shrinkB=2, color=INK_SOFT, linewidth=1.1)
    ax.add_patch(arrow)
    if label:
        ax.text((tail[0] + head[0]) / 2, (tail[1] + head[1]) / 2, label, ha="center", va="center",
                fontsize=BODY_SIZE, color=INK_SOFT,
                bbox={"facecolor": SURFACE, "edgecolor": "none", "pad": 1.5})
    return arrow


def draw(config: dict, path: Path | None = None) -> Figure:
    """Draw NODES as boxes on the grid of POSITIONS and EDGES as arrows between them.

    Input: the config dictionary, for the folder names, and the path of the PNG.
    Output: the figure. One unit of its axes is one inch. Writes the PNG when
        a path is given.
    """
    width = CELL_WIDTH * (1 + max(column for column, _ in POSITIONS.values()))
    height = TOP + CELL_HEIGHT * (1 + max(row for _, row in POSITIONS.values())) + BOTTOM
    figure = plt.figure(figsize=(width, height), facecolor=SURFACE)
    ax = figure.add_axes((0, 0, 1, 1), xlim=(0, width), ylim=(height, 0))
    ax.axis("off")
    boxes = {}
    for node in NODES:
        draw_box = draw_code_box if node.kind in CODE_KINDS else draw_data_box
        boxes[node.id] = draw_box(ax, centre(node.id), label_text(node, config), node.kind)
    for edge in EDGES:
        draw_arrow(ax, boxes[edge.source], boxes[edge.target], edge.label)
    ax.text(0.2, 0.2, TITLE, va="top", fontsize=12, color=INK)
    ax.text(0.2, 0.5, NOTE, va="top", fontsize=BODY_SIZE, color=INK_SOFT, linespacing=1.35)
    keys = [Patch(facecolor=fill, edgecolor=edge_colour, label=KINDS[kind])
            for kind, (edge_colour, fill) in COLOURS.items()]
    ax.legend(handles=keys, loc="lower left", ncols=LEGEND_COLUMNS, frameon=False,
              fontsize=BODY_SIZE, labelcolor=INK_SOFT)
    if path is not None:
        figure.savefig(path, dpi=DPI, facecolor=SURFACE)
    return figure


def main() -> None:
    """Write the Mermaid block into docs/architecture.md and draw docs/architecture.png."""
    matplotlib.use("Agg")   # draws to memory, so no window opens
    config = load_config()
    write_mermaid(DOCUMENT_PATH, mermaid_text(config))
    draw(config, PICTURE_PATH)
    print(f"Wrote the diagram block of {DOCUMENT_PATH}")
    print(f"Wrote {PICTURE_PATH}")


if __name__ == "__main__":
    main()
