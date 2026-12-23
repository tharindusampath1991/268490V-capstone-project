"""Fill the template of docs/MODEL_NOTES.md with the generated tables and the saved printed output.

Usage: python assemble_notes.py SCRATCH_FOLDER OUTPUT_FILE
"""
import re
import sys
from pathlib import Path

scratch, output = Path(sys.argv[1]), Path(sys.argv[2])


def text(name: str) -> str:
    return (scratch / name).read_text(encoding="utf-8").replace("\r\n", "\n")


def without_warnings(content: str) -> str:
    keep = [line for line in content.splitlines()
            if "Warning" not in line and "warnings.warn" not in line and line.strip()]
    return "\n".join(keep)


fragments = {}
for block in re.split(r"<!-- (\w+) -->\n", text("fragments.md"))[1:]:
    pass
parts = re.split(r"<!-- (\w+) -->\n", text("fragments.md"))
for name, body in zip(parts[1::2], parts[2::2]):
    table = [line for line in body.splitlines() if line.startswith("|")]
    fragments[name] = "\n".join(table)

hardware = re.search(r"hardware: \['(.*)'\]", text("fragments.md")).group(1)
values = {
    **fragments,
    "hardware": f"All runs were made on one laptop. The results rows name it as `{hardware}`.",
    "season_evidence": text("season_evidence.txt").strip(),
    "timing_first": text("timing_DE_LU.txt").strip(),
    "timing_second": without_warnings(text("timing_more.txt")),
    "forward_checks": text("forward_checks.txt").strip(),
    "qa_comparison": text("qa_comparison.txt").strip(),
    "run_twice": text("run_twice.txt").strip(),
}
template = text("model_notes_template.md")
missing = [name for name in re.findall(r"\{\{(\w+)\}\}", template) if not values.get(name)]
if missing:
    sys.exit(f"No content for {missing}")
filled = re.sub(r"\{\{(\w+)\}\}", lambda match: values[match.group(1)], template)
output.write_text(filled, encoding="utf-8", newline="\n")
print(f"wrote {output} with {filled.count(chr(10))} lines, {len(re.findall(r'[{][{]', filled))} placeholders left")
