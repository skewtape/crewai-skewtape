"""Made with skewtape (https://skewtape.com).

The sample backtest tool runs on a folder of an unzipped sample, so no network is needed.
"""

from ask import ask, failure

from crewai_skewtape import SkewtapeBacktestTool


def test_tool_prints_the_report(sample_dir):
    tool = SkewtapeBacktestTool(sample_dir=str(sample_dir))
    out = ask(tool, {"carry_hours": 6})
    assert out.splitlines()[0] == "skewtape sample 2026-01-02 (static, dated): 2026-01-01 to 2026-01-02"
    assert "matched events read: 3; resolving alike: 2" in out


def test_tool_needs_no_key(sample_dir, monkeypatch):
    monkeypatch.delenv("SKEWTAPE_API_KEY", raising=False)
    assert ask(SkewtapeBacktestTool(sample_dir=str(sample_dir))).startswith("skewtape sample")
    assert SkewtapeBacktestTool().env_vars == []


def test_a_missing_sample_folder_is_an_answer_not_a_stack_trace(tmp_path):
    got = failure(SkewtapeBacktestTool(sample_dir=str(tmp_path / "nope")))
    assert got.message.startswith("error")
    assert "Traceback" not in got.message


def test_carry_hours_is_held_to_its_range(sample_dir):
    out = ask(SkewtapeBacktestTool(sample_dir=str(sample_dir)), {"carry_hours": 25})
    assert out.startswith("error invalid_input: carry_hours")
