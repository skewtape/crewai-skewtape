"""Made with skewtape (https://skewtape.com).

A real crew calls the sample backtest tool on the pinned sample, over the network, with no key: CrewAI's own loop
runs the tool, and the agent is shown the README's result block. Run with: pytest -m network.
"""

import os
import sys
from pathlib import Path

import pytest

os.environ.setdefault("CREWAI_DISABLE_TELEMETRY", "true")
os.environ.setdefault("OTEL_SDK_DISABLED", "true")
sys.path.insert(0, str(Path(__file__).parents[1] / "unit_tests"))

from test_crew import act, crew_with, final

from crewai_skewtape import SkewtapeBacktestTool

pytestmark = pytest.mark.network


def test_a_crew_runs_the_sample_backtest():
    readme = (Path(__file__).parents[2] / "README.md").read_text()
    block = readme.split("```text\n", 1)[1].split("\n```", 1)[0]
    crew, scripted = crew_with(
        [act("skewtape_backtest_across_venues", {"carry_hours": 6}), final("read")], [SkewtapeBacktestTool()]
    )
    assert "read" in crew.kickoff().raw
    assert block in scripted.seen[-1]
