"""Made with skewtape (https://skewtape.com). The README's numbers cannot drift from its own result block."""

import re
import runpy
from pathlib import Path

from crewai_skewtape import SkewtapeToolkit

README = (Path(__file__).parents[2] / "README.md").read_text()


def result_block() -> list[str]:
    match = re.search(r"```text\n(.*?)\n```", README, re.DOTALL)
    assert match, "the README has no result block"
    return match.group(1).splitlines()


def test_the_result_block_has_the_four_report_lines():
    lines = result_block()
    assert len(lines) == 4
    assert lines[0].startswith("skewtape sample 2026-12-22 (static, dated): ")
    assert lines[1].startswith("matched events read: ")
    assert lines[2].startswith("links resolving alike with common hours: ")
    assert lines[3].startswith("across ")


def test_the_sentence_in_cents_matches_the_block():
    lines = result_block()
    links, hours = re.search(r"common hours: (\d+); hours: (\d+)", lines[2]).groups()
    before, after = re.search(r"median gap ([\d.]+) before fees, ([\d.]+) after", lines[3]).groups()
    sentence = re.search(
        r"On the sample of 22 Dec 2026: (\d+) links across venues, (\d+) hours, and a median gap of ([\d.]+)¢ before fees and ([\d.]+)¢ after",
        README,
    )
    assert sentence, "the README's sentence in cents is missing or reworded"
    assert sentence.groups() == (links, hours, f"{float(before) * 100:.2f}", f"{float(after) * 100:.2f}")


def test_the_crew_example_names_tools_that_exist_and_the_live_check_uses_the_same():
    section = README.split("\n## In a crew\n")[1].split("\n## ")[0]
    code = section.split("```python\n")[1].split("```")[0]
    compile(code, "README.md", "exec")
    named = set(re.findall(r'"(skewtape_\w+)"', code))
    assert len(named) == 8, "the note says up to 8 on one agent"
    assert named <= {tool.name for tool in SkewtapeToolkit().get_tools()}
    assert "tools=[t for t in toolkit.get_tools() if t.name in selection]" in code
    script = Path(__file__).parents[2] / "scripts" / "live_check.py"
    assert named == set(runpy.run_path(str(script), run_name="not_main")["SELECTION"])
