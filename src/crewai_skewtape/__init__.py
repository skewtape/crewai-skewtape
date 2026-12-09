"""crewai-skewtape: skewtape's prediction-market data API and live feed as CrewAI tools, with a cross-venue
backtest on a dated sample.

Made with skewtape (https://skewtape.com): prediction-market data for builders.
"""

from crewai_skewtape.api import DEFAULT_LIMIT, MAX_LIMIT, SkewtapeApiTool, error_text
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
from crewai_skewtape.toolkit import API_TOOLS, SkewtapeToolkit
from crewai_skewtape.tools import SkewtapeBacktestTool

__all__ = [
    "API_TOOLS",
    "DEFAULT_LIMIT",
    "MAX_LIMIT",
    "PINNED_DATE",
    "PINNED_SHA256",
    "BacktestResult",
    "SampleError",
    "SkewtapeApiTool",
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
