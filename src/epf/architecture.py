"""The architecture diagram: one list of boxes and arrows, written as Mermaid text and as a PNG.

Usage, from the repo root:
    .venv\\Scripts\\python -m epf.architecture

NODES holds one entry per box and EDGES one entry per arrow. Both pictures
come from these two lists: the Mermaid block of docs/architecture.md and
docs/architecture.png. POSITIONS places the boxes of the PNG on a grid.
Mermaid places its boxes itself.

A node has one of four kinds:
    command    modules with a __main__ guard, run from the command line
    module     modules that a command imports
    data       a folder or files of data or results
    document   a text file that a person reads or writes
A tracked file or folder is named by its path from the repo root. A folder
that git ignores is named by its key under paths in the config, and {folder}
in its label is filled with the config value. The first line of a label is
its title. A module path in a label is written from src/epf/.

An arrow into a data or document box is a write. An arrow out of one is a
read. An arrow out of a module box points to the code that imports it. The
lists hold the main reads, writes and imports, not every import.

An outside service is not a node. The label of the node that calls it names
it. The command runs no model and opens no data file. It reads the config
for the folder names.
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
    COMMAND: "command: modules that are run from the command line",
    MODULE: "module: code that a command imports",
    DATA: "data: a folder or files of data or results",
    DOCUMENT: "document: a text file that a person reads or writes",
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
TITLE = "Architecture: the commands, the modules they import and the files they read and write"
NOTE = ("An arrow into a data or document box is a write, and an arrow out of one is a read. An "
        "arrow out of a module box points to the code that imports it.\nModule paths are written "
        "from src/epf/. Both pictures are written by python -m epf.architecture from its lists "
        "NODES and EDGES.")

CELL_WIDTH = 2.1      # inches from one column of the grid to the next
CELL_HEIGHT = 1.7     # inches from one row of the grid to the next
BOX_WIDTH = 1.8       # inches
BOX_HEIGHT = 1.15
ROUNDING = 0.16       # inches, the corner of a data box
TOP = 0.95            # inches above the grid, for the title and the note
BOTTOM = 0.45         # inches below the grid, for the legend
LINE_HEIGHT = 0.145   # inches from one line of a label to the next
TITLE_GAP = 0.03      # inches between the title of a label and its other lines
TITLE_SIZE = 9        # points
BODY_SIZE = 7.5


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
    Node("config", "Config\nconfig/config.yaml\nzones, dates, folders, models.\n"
         "Every command reads it.", DOCUMENT, ("config/config.yaml",)),
    Node("downloads", "Download commands\ndata/download_prices.py\ndata/download_forecasts.py\n"
         "data/download_actual_load.py\ndata/download_weather.py\ncall ENTSO-E and Open-Meteo",
         COMMAND, ("src/epf/data/download_prices.py", "src/epf/data/download_forecasts.py",
                   "src/epf/data/download_actual_load.py", "src/epf/data/download_weather.py")),
    Node("raw", "Raw downloads\n{folder}\none Parquet file per dataset,\nzone and year",
         DATA, key="raw"),
    Node("checks", "Data checks\nscripts/check_coverage.py\ncalls ENTSO-E\n"
         "data/crosscheck_prices.py\ncalls Energy-Charts",
         COMMAND, ("scripts/check_coverage.py", "src/epf/data/crosscheck_prices.py")),
    Node("check_reports", "Check reports\ndocs/coverage_gate.md\ndocs/price_crosscheck.md",
         DOCUMENT, ("docs/coverage_gate.md", "docs/price_crosscheck.md")),
    Node("approved_gaps", "Approved gaps\nconfig/approved_gaps.yaml\nthe columns and empty values\n"
         "that each table may have", DOCUMENT, ("config/approved_gaps.yaml",)),
    Node("build", "Build\ndata/build_dataset.py\ndata/clean.py\ndata/validate.py\n"
         "cleans, writes, validates",
         COMMAND, ("src/epf/data/build_dataset.py", "src/epf/data/clean.py",
                   "src/epf/data/validate.py")),
    Node("processed", "Modelling tables\n{folder}\nhourly, quarter_hour and\n"
         "weather, one file per zone", DATA, key="processed"),
    Node("eda", "EDA figures\neda/price_figures.py\neda/driver_figures.py\ntrain days only",
         COMMAND, ("src/epf/eda/price_figures.py", "src/epf/eda/driver_figures.py")),
    Node("figures", "Figures\nreports/figures\nPNG files", DATA, ("reports/figures",)),
    Node("features", "Feature command\nfeatures/build.py\nprints the counts and\n"
         "saves a copy of the frames", COMMAND, ("src/epf/features/build.py",)),
    Node("feature_frames", "Feature frames\n{folder}\nfor inspection. The backtest\n"
         "never reads them.", DATA, key="features"),
    Node("cutoff", "Leakage rule\nevaluation/cutoff.py\nwhat a model may see for\n"
         "one delivery day", MODULE, ("src/epf/evaluation/cutoff.py",)),
    Node("backtest", "Backtest\nevaluation/backtest.py\nevaluation/quantiles.py\n"
         "one forecast per zone and\ndelivery day",
         COMMAND, ("src/epf/evaluation/backtest.py", "src/epf/evaluation/quantiles.py")),
    Node("models", "Models\nmodels/naive.py, stats.py,\nlgbm.py, chronos2.py,\n"
         "timesfm25.py, zero_shot.py\nweights from Hugging Face",
         MODULE, ("src/epf/models/naive.py", "src/epf/models/stats.py", "src/epf/models/lgbm.py",
                  "src/epf/models/chronos2.py", "src/epf/models/timesfm25.py",
                  "src/epf/models/zero_shot.py")),
    Node("builder", "Feature builder\nfeatures/builder.py\nthe features of one\ndelivery day",
         MODULE, ("src/epf/features/builder.py",)),
    Node("forecasts", "Forecasts\n{folder}\nforecast and actual price\nper market time unit",
         DATA, key="forecasts"),
    Node("results", "Results files\nreports/results/\nbacktest_core.csv\ndaily_core.csv\n"
         "quantile_core.csv",
         DATA, ("reports/results/backtest_core.csv", "reports/results/daily_core.csv",
                "reports/results/quantile_core.csv")),
    Node("firmness", "Firmness\nevaluation/firmness.py\nprints, writes no file",
         COMMAND, ("src/epf/evaluation/firmness.py",)),
    Node("comparison_figures", "Comparison figures\nevaluation/\ncomparison_figures.py",
         COMMAND, ("src/epf/evaluation/comparison_figures.py",)),
    Node("tables", "Results table\nevaluation/tables.py\nprints, writes no file",
         COMMAND, ("src/epf/evaluation/tables.py",)),
    Node("comparison", "Comparison\nevaluation/comparison.py",
         COMMAND, ("src/epf/evaluation/comparison.py",)),
    Node("comparison_file", "Comparison file\nreports/results/\ncomparison_core.md",
         DOCUMENT, ("reports/results/comparison_core.md",)),
    Node("architecture", "Architecture\narchitecture.py\nwrites both pictures",
         COMMAND, ("src/epf/architecture.py",)),
    Node("architecture_doc", "This diagram\ndocs/architecture.md\ndocs/architecture.png",
         DOCUMENT, ("docs/architecture.md", "docs/architecture.png")),
]

EDGES = [
    Edge("config", "downloads"),
    Edge("downloads", "raw"),
    Edge("raw", "checks"),
    Edge("checks", "raw"),
    Edge("checks", "check_reports"),
    Edge("raw", "build"),
    Edge("approved_gaps", "build"),
    Edge("build", "processed"),
    Edge("processed", "eda"),
    Edge("eda", "figures"),
    Edge("processed", "features"),
    Edge("builder", "features"),
    Edge("features", "feature_frames"),
    Edge("processed", "backtest"),
    Edge("cutoff", "backtest", "cut inputs"),
    Edge("builder", "models", "features"),
    Edge("models", "backtest", "forecast"),
    Edge("backtest", "forecasts"),
    Edge("backtest", "results"),
    Edge("forecasts", "firmness"),
    Edge("results", "firmness"),
    Edge("forecasts", "comparison_figures"),
    Edge("results", "comparison_figures"),
    Edge("comparison_figures", "figures"),
    Edge("results", "tables"),
    Edge("results", "comparison"),
    Edge("comparison", "comparison_file"),
    Edge("architecture", "architecture_doc"),
]

POSITIONS = {   # id to (column, row). Column 0 is at the left and row 0 at the top.
    "config": (0, 1), "downloads": (0, 2),
    "check_reports": (1, 0), "checks": (1, 1), "raw": (1, 2), "architecture": (1, 4),
    "build": (2, 2), "approved_gaps": (2, 3), "architecture_doc": (2, 4),
    "eda": (3, 0), "processed": (3, 2), "features": (3, 3), "feature_frames": (3, 4),
    "cutoff": (4, 1), "backtest": (4, 2), "models": (4, 3), "builder": (4, 4),
    "forecasts": (5, 1), "firmness": (5, 2), "results": (5, 3), "comparison": (5, 4),
    "figures": (6, 0), "comparison_figures": (6, 2), "tables": (6, 3), "comparison_file": (6, 4),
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
    ax.text(0.2, 0.5, NOTE, va="top", fontsize=8, color=INK_SOFT, linespacing=1.35)
    keys = [Patch(facecolor=fill, edgecolor=edge_colour, label=KINDS[kind])
            for kind, (edge_colour, fill) in COLOURS.items()]
    ax.legend(handles=keys, loc="lower left", ncols=len(keys), frameon=False, fontsize=8,
              labelcolor=INK_SOFT)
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
