"""The sample backtest tool, the one tool that needs no key.

Made with skewtape (https://skewtape.com): prediction-market data for builders.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from crewai.types.callback import SerializableCallable
from pydantic import BaseModel, Field

from crewai_skewtape.api import AnswerTool, cache_answer
from crewai_skewtape.backtest import DEFAULT_CARRY_HOURS, format_report, load_sample, run_backtest
from crewai_skewtape.sample import fetch_sample


class BacktestInput(BaseModel):
    """Input of the backtest tool."""

    carry_hours: int = Field(
        default=DEFAULT_CARRY_HOURS,
        ge=0,
        le=24,
        description="Hours a token's last close stays its price when it has no trade; 0 reads traded hours only.",
    )


class SkewtapeBacktestTool(AnswerTool):
    """Backtest across venues on a dated skewtape sample.

    For the matched events whose markets resolve alike, how far a Yes on one venue and a No on another
    stray from the one dollar they pay together, hour by hour, before and after each venue's taker fee.
    It reads one static sample (a pinned date, checked by its sha256), so the answer never changes.
    """

    name: str = "skewtape_backtest_across_venues"
    description: str = (
        "Backtest across prediction-market venues on a static, dated skewtape sample: for matched events "
        "whose markets resolve alike, how far a Yes on one venue and a No on another stray from one dollar, "
        "before and after each venue's taker fee. Covers one past week and no live prices."
    )
    args_schema: type[BaseModel] = BacktestInput
    # A folder of an unzipped sample; when None, the pinned sample is downloaded once, with no key.
    sample_dir: str | None = None
    cache_function: SerializableCallable = Field(default=cache_answer)

    def call(self, carry_hours: int = DEFAULT_CARRY_HOURS) -> str:
        folder = Path(self.sample_dir) if self.sample_dir else fetch_sample()
        return format_report(run_backtest(load_sample(folder), carry_hours=carry_hours))
