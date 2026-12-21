"""Tests for the architecture diagram: the lists NODES and EDGES, and the two outputs.

The tests of the lists read the files of the repo and the project config. They
need no data folder, so they pass on a fresh clone. The tests of the writers
use a temporary folder.
"""

import re

import matplotlib

matplotlib.use("Agg")   # draws to memory, so no window opens

import matplotlib.pyplot as plt
import pytest

from epf import architecture
from epf.architecture import (
    CODE_KINDS,
    COMMAND,
    DATA,
    DOCUMENT_PATH,
    EDGES,
    END_MARKER,
    KINDS,
    MAX_LABEL_LINES,
    MAX_LINE_LENGTH,
    NODES,
    PICTURE_PATH,
    POSITIONS,
    START_MARKER,
    draw,
    label_text,
    mermaid_text,
    write_mermaid,
)
from epf.config import REPO_ROOT, load_config

GUARD = 'if __name__ == "__main__":'
DIAGRAM_COMMAND = "src/epf/architecture.py"   # draws the picture and is not a box of it
PNG_START = b"\x89PNG"
OLD_DOCUMENT = (f"# Title\n\nBefore the block.\n\n{START_MARKER}\n```mermaid\nflowchart LR\n"
                f"    old --> block\n```\n{END_MARKER}\n\nAfter the block.\n")


@pytest.fixture(autouse=True)
def close_figures():
    """Close the figures a test opened."""
    yield
    plt.close("all")


def node_ids() -> list[str]:
    """The ids of all nodes, in the order of the list."""
    return [node.id for node in NODES]


def node_of(node_id: str) -> architecture.Node:
    """The node with an id. Fails with the id when no node has it."""
    found = [node for node in NODES if node.id == node_id]
    assert len(found) == 1, node_id
    return found[0]


def block_of(document: str) -> str:
    """The text between the two marker lines of a document."""
    return document.split(START_MARKER)[1].split(END_MARKER)[0]


# The lists: what a node names.

def test_every_node_names_a_path_or_a_config_key_and_has_a_known_kind():
    for node in NODES:
        assert node.paths or node.key, node.id
        assert node.kind in KINDS, node.id


def test_every_path_of_a_node_exists_under_the_repo_root():
    missing = [path for node in NODES for path in node.paths if not (REPO_ROOT / path).exists()]

    assert missing == []


def test_every_config_key_of_a_node_is_a_key_under_paths():
    folders = load_config()["paths"]

    assert [node.id for node in NODES if node.key and node.key not in folders] == []


def test_a_folder_that_git_ignores_is_named_by_its_config_key_and_not_by_a_path():
    ignored = (REPO_ROOT / ".gitignore").read_text(encoding="utf-8")
    # /data/* and not /data/ since the two LoRA adapters are committed (DECISIONS entry 147).
    assert "/data/*" in ignored.splitlines()

    assert [path for node in NODES for path in node.paths if path.startswith("data/")] == []


def test_every_path_of_a_command_node_is_a_module_with_a_main_guard():
    commands = [path for node in NODES if node.kind == COMMAND for path in node.paths]

    assert commands
    for path in commands:
        assert GUARD in (REPO_ROOT / path).read_text(encoding="utf-8"), path


def test_every_module_with_a_main_guard_but_the_diagram_command_is_named_by_a_command_node():
    modules = [*(REPO_ROOT / "src" / "epf").rglob("*.py"), *(REPO_ROOT / "scripts").glob("*.py")]
    with_guard = {path.relative_to(REPO_ROOT).as_posix() for path in modules
                  if GUARD in path.read_text(encoding="utf-8")}
    named = {path for node in NODES if node.kind == COMMAND for path in node.paths}

    assert DIAGRAM_COMMAND in with_guard
    assert DIAGRAM_COMMAND not in named
    assert with_guard - named == {DIAGRAM_COMMAND}


# The lists: ids, arrows and places.

def test_ids_are_unique_and_hold_letters_digits_and_underscores_only():
    ids = node_ids()

    assert len(ids) == len(set(ids))
    assert [node_id for node_id in ids if not re.fullmatch(r"[A-Za-z0-9_]+", node_id)] == []


def test_every_edge_joins_two_known_ids():
    ids = set(node_ids())

    assert [edge for edge in EDGES if edge.source not in ids or edge.target not in ids] == []


def test_every_node_is_an_end_of_at_least_one_edge():
    ends = {end for edge in EDGES for end in (edge.source, edge.target)}

    assert set(node_ids()) - ends == set()


def test_every_node_has_a_position_and_no_two_nodes_share_one():
    assert set(POSITIONS) == set(node_ids())
    assert len(set(POSITIONS.values())) == len(POSITIONS)


# The lists: the daily update job and its files.

def test_the_daily_update_is_a_command_node_whose_path_is_the_update_module():
    update = node_of("update")

    assert update.kind == COMMAND
    assert update.paths == ("src/epf/live/update.py",)
    assert update.key == ""


def test_the_live_files_are_a_data_node_named_by_the_config_key_live_and_by_no_path():
    live = node_of("live")

    assert live.kind == DATA
    assert live.key == "live"
    assert live.paths == ()
    assert load_config()["paths"]["live"] in label_text(live, load_config())


def test_the_update_gets_the_rule_and_the_models_and_writes_the_live_files():
    labels = {(edge.source, edge.target): edge.label for edge in EDGES}

    assert ("update", "live") in labels
    # The update job uses the leakage rule and the model as the backtest does.
    assert labels[("rule_and_models", "update")] == labels[("rule_and_models", "backtest")]
    assert labels[("rule_and_models", "update")] == "cut inputs, forecast"


def test_no_arrow_leads_from_the_live_files_to_a_box_of_the_frozen_files():
    frozen = ("raw", "processed", "results", "report")

    assert "live" in node_ids()
    assert set(frozen) < set(node_ids())
    assert [edge for edge in EDGES if edge.source == "live" and edge.target in frozen] == []
    # The update job writes the live files and no other box.
    assert [edge.target for edge in EDGES if edge.source == "update"] == ["live"]


def test_the_update_and_the_live_files_stand_in_the_top_row_right_of_the_module_box():
    assert POSITIONS["rule_and_models"] == (2, 0)
    assert POSITIONS["update"] == (3, 0)
    assert POSITIONS["live"] == (4, 0)


# The lists: the dashboard page.

def test_the_dashboard_is_a_command_node_whose_path_is_the_page():
    dashboard = node_of("dashboard")

    assert dashboard.kind == COMMAND
    assert dashboard.paths == ("src/epf/dashboard/app.py",)
    assert dashboard.key == ""


def test_the_dashboard_reads_the_live_files_and_the_results_and_writes_no_box():
    labels = {(edge.source, edge.target): edge.label for edge in EDGES}

    assert labels[("live", "dashboard")] == ""
    assert labels[("results", "dashboard")] == ""
    assert sorted(edge.source for edge in EDGES if edge.target == "dashboard") == [
        "live", "results"]
    # The page only reads: no arrow leads out of it.
    assert [edge.target for edge in EDGES if edge.source == "dashboard"] == []


def test_the_dashboard_stands_under_the_live_files():
    assert POSITIONS["live"] == (4, 0)
    assert POSITIONS["dashboard"] == (4, 1)


# The labels.

def test_the_label_of_an_ignored_folder_is_built_from_the_config_value():
    raw = next(node for node in NODES if node.key == "raw")

    label = label_text(raw, {"paths": {"raw": "elsewhere/raw_files"}})

    assert "elsewhere/raw_files" in label
    assert "{" not in label


def test_the_label_of_a_node_with_a_config_key_shows_the_folder_of_that_key():
    config = load_config()
    with_key = [node for node in NODES if node.key]

    assert with_key
    for node in with_key:
        assert config["paths"][node.key] in label_text(node, config), node.id


def test_every_label_is_short_enough_to_read_in_a_small_picture():
    config = load_config()

    for node in NODES:
        lines = label_text(node, config).splitlines()
        assert len(lines) <= MAX_LABEL_LINES, node.id
        assert [line for line in lines if len(line) > MAX_LINE_LENGTH] == [], node.id


def test_no_label_holds_a_character_that_ends_a_mermaid_label():
    config = load_config()

    assert [node.id for node in NODES if '"' in label_text(node, config)] == []


# The Mermaid text.

def test_mermaid_text_is_a_left_to_right_flowchart_with_every_node_and_edge():
    config = load_config()

    lines = mermaid_text(config).splitlines()

    assert lines[0] == "flowchart LR"
    assert len(lines) == 1 + len(NODES) + len(EDGES)
    for node, line in zip(NODES, lines[1:]):
        assert line.strip().startswith(node.id)
        assert label_text(node, config).replace("\n", "<br/>") in line
    for edge, line in zip(EDGES, lines[1 + len(NODES):]):
        assert line.split()[0] == edge.source and line.split()[-1] == edge.target
        assert edge.label in line


def test_mermaid_text_gives_a_data_node_another_shape_than_a_code_node():
    lines = mermaid_text(load_config()).splitlines()[1:]

    def brackets(kind: str) -> set[tuple[str, str]]:
        """What stands before and after the quoted label of the nodes of one kind."""
        found = set()
        for node, line in zip(NODES, lines):
            if node.kind == kind:
                rest = line.strip().removeprefix(node.id)
                found.add((rest.split('"')[0], rest.rsplit('"', 1)[1]))
        return found

    shapes = {kind: brackets(kind) for kind in KINDS}
    assert all(len(found) == 1 for found in shapes.values())       # one shape per kind
    assert not shapes[DATA] & (shapes[CODE_KINDS[0]] | shapes[CODE_KINDS[1]])


def test_mermaid_text_writes_the_folder_of_the_config_it_is_given():
    config = load_config()
    config["paths"] = {**config["paths"], "processed": "elsewhere/tables"}

    assert "elsewhere/tables" in mermaid_text(config)


# The document.

def test_the_block_of_the_architecture_document_equals_the_mermaid_text():
    document = DOCUMENT_PATH.read_text(encoding="utf-8")

    assert block_of(document) == f"\n```mermaid\n{mermaid_text(load_config())}\n```\n"


def test_the_architecture_document_names_every_file_of_every_node():
    document = DOCUMENT_PATH.read_text(encoding="utf-8")

    assert [path for node in NODES for path in node.paths if path not in document] == []


def test_the_architecture_document_names_the_command_that_writes_it():
    document = DOCUMENT_PATH.read_text(encoding="utf-8")

    assert DIAGRAM_COMMAND in document
    assert PICTURE_PATH.relative_to(REPO_ROOT).as_posix() in document


def test_the_architecture_document_shows_the_picture():
    document = DOCUMENT_PATH.read_text(encoding="utf-8")

    assert "![Architecture](architecture.png)" in document


def test_write_mermaid_replaces_the_old_block_and_keeps_the_text_around_it(tmp_path):
    path = tmp_path / "document.md"
    path.write_bytes(OLD_DOCUMENT.encode("utf-8"))

    write_mermaid(path, "flowchart LR\n    new --> block")

    written = path.read_bytes().decode("utf-8")
    assert block_of(written) == "\n```mermaid\nflowchart LR\n    new --> block\n```\n"
    assert written.startswith(f"# Title\n\nBefore the block.\n\n{START_MARKER}\n")
    assert written.endswith(f"\n{END_MARKER}\n\nAfter the block.\n")
    assert "old --> block" not in written


def test_write_mermaid_writes_lf_line_ends_and_the_same_bytes_a_second_time(tmp_path):
    path = tmp_path / "document.md"
    path.write_bytes(OLD_DOCUMENT.encode("utf-8"))

    write_mermaid(path, "flowchart LR\n    new --> block")
    first = path.read_bytes()
    write_mermaid(path, "flowchart LR\n    new --> block")

    assert b"\r" not in first
    assert path.read_bytes() == first


@pytest.mark.parametrize("text", [
    "# Title\n\nNo marker at all.\n",
    f"# Title\n\n{START_MARKER}\nNo end marker.\n",
    f"# Title\n\n{END_MARKER}\nNo start marker.\n",
    f"# Title\n\n{END_MARKER}\nThe end marker stands first.\n{START_MARKER}\n",
])
def test_write_mermaid_refuses_a_document_without_the_two_markers(tmp_path, text):
    path = tmp_path / "document.md"
    path.write_bytes(text.encode("utf-8"))

    with pytest.raises(ValueError, match="marker"):
        write_mermaid(path, "flowchart LR")

    assert path.read_bytes() == text.encode("utf-8")


# The picture and the command.

def test_draw_writes_a_png(tmp_path):
    draw(load_config(), tmp_path / "architecture.png")

    assert (tmp_path / "architecture.png").read_bytes()[:4] == PNG_START


def test_draw_draws_one_box_per_node_and_one_arrow_per_edge(tmp_path):
    figure = draw(load_config(), tmp_path / "architecture.png")

    patches = figure.axes[0].patches
    assert len(patches) == len(NODES) + len(EDGES)


def test_main_writes_the_block_and_the_picture(tmp_path, monkeypatch, capsys):
    document, picture = tmp_path / "architecture.md", tmp_path / "architecture.png"
    document.write_bytes(OLD_DOCUMENT.encode("utf-8"))
    monkeypatch.setattr(architecture, "DOCUMENT_PATH", document)
    monkeypatch.setattr(architecture, "PICTURE_PATH", picture)

    architecture.main()

    written = document.read_bytes().decode("utf-8")
    assert block_of(written) == f"\n```mermaid\n{mermaid_text(load_config())}\n```\n"
    assert picture.read_bytes()[:4] == PNG_START
    assert str(document) in capsys.readouterr().out
