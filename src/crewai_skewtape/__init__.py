"""crewai-skewtape: skewtape's prediction-market data API and live feed as CrewAI tools, with a cross-venue
backtest on a dated sample.

Made with skewtape (https://skewtape.com): prediction-market data for builders.

The package root exports the 15 tools and no base class: `crewai tool publish` lists every exported tool class, and
the base (crewai_skewtape.api.SkewtapeApiTool) is not a tool an agent can use.
"""

from crewai_skewtape.api import DEFAULT_LIMIT, MAX_LIMIT, error_text
from crewai_skewtape.api_tools import (
    SkewtapeCandlesTool,
    SkewtapeDownloadUrlTool,
    SkewtapeFeesTool,
    SkewtapeFillsTool,
    SkewtapeGetMarketTool,
    SkewtapeGetMatchedEventTool,
    SkewtapeListBundlesTool,
    SkewtapeMatchedEventsTool,
    SkewtapeQuoteTool,
    SkewtapeResolutionsTool,
    SkewtapeSearchMarketsTool,
    SkewtapeTradesBacktestTool,
    SkewtapeVenuesTool,
)
from crewai_skewtape.backtest import BacktestResult, format_report, load_sample, run_backtest
from crewai_skewtape.feed import SkewtapeWatchFeedTool, collect_feed, stream_feed
from crewai_skewtape.sample import (
    PINNED_DATE,
    PINNED_SHA256,
    SampleError,
    fetch_sample,
    newest_sample_date,
)
from crewai_skewtape.toolkit import API_TOOLS, OPT_IN_TOOLS, SkewtapeToolkit
from crewai_skewtape.tools import SkewtapeBacktestTool

__all__ = [
    "API_TOOLS",
    "OPT_IN_TOOLS",
    "DEFAULT_LIMIT",
    "MAX_LIMIT",
    "PINNED_DATE",
    "PINNED_SHA256",
    "BacktestResult",
    "SampleError",
    "SkewtapeBacktestTool",
    "SkewtapeCandlesTool",
    "SkewtapeDownloadUrlTool",
    "SkewtapeFeesTool",
    "SkewtapeFillsTool",
    "SkewtapeGetMarketTool",
    "SkewtapeGetMatchedEventTool",
    "SkewtapeListBundlesTool",
    "SkewtapeMatchedEventsTool",
    "SkewtapeQuoteTool",
    "SkewtapeResolutionsTool",
    "SkewtapeSearchMarketsTool",
    "SkewtapeToolkit",
    "SkewtapeTradesBacktestTool",
    "SkewtapeVenuesTool",
    "SkewtapeWatchFeedTool",
    "collect_feed",
    "error_text",
    "fetch_sample",
    "format_report",
    "load_sample",
    "newest_sample_date",
    "run_backtest",
    "stream_feed",
]
