"""SkewtapeToolkit: every skewtape tool an agent can use, on one client and the user's own key.

Made with skewtape (https://skewtape.com): prediction-market data for builders.
"""

from __future__ import annotations

from typing import Any

from crewai.tools import BaseTool
from pydantic import SecretStr
from skewtape import ConfigurationError, Skewtape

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
from crewai_skewtape.feed import SkewtapeWatchFeedTool
from crewai_skewtape.tools import SkewtapeBacktestTool

# Every API tool in the spec's order. A toolkit holds all of them but one unless asked: a download link works for
# an hour and is logged against the account, so an agent gets skewtape_download_url only from a toolkit built
# with allow_download_links=True.
API_TOOLS = (
    SkewtapeVenuesTool,
    SkewtapeSearchMarketsTool,
    SkewtapeGetMarketTool,
    SkewtapeMatchedEventsTool,
    SkewtapeGetMatchedEventTool,
    SkewtapeFillsTool,
    SkewtapeCandlesTool,
    SkewtapeResolutionsTool,
    SkewtapeFeesTool,
    SkewtapeQuoteTool,
    SkewtapeListBundlesTool,
    SkewtapeDownloadUrlTool,
    SkewtapeTradesBacktestTool,
    SkewtapeWatchFeedTool,
)
OPT_IN_TOOLS = (SkewtapeDownloadUrlTool,)


class SkewtapeToolkit:
    """skewtape's prediction-market data API and live feed as CrewAI tools.

        toolkit = SkewtapeToolkit()  # the key from SKEWTAPE_API_KEY, or SkewtapeToolkit(api_key=...)
        agent = Agent(role=..., goal=..., backstory=..., tools=toolkit.get_tools())

    The tools share one client (pass client= to give your own). The sample backtest needs no key; the others
    use the account's plan, and a call the plan does not allow answers which plan it needs. Nothing here
    places, routes or signs an order.

    The tool that gives a bundle file's download link (skewtape_download_url) is left out unless the toolkit is
    built with allow_download_links=True: the link works for an hour and is logged against the account.
    """

    def __init__(
        self,
        *,
        api_key: str | None = None,
        client: Any = None,
        sample_dir: str | None = None,
        allow_download_links: bool = False,
    ) -> None:
        self.api_key = api_key
        self.client = client
        self.sample_dir = sample_dir
        self.allow_download_links = allow_download_links
        self._owned = False

    def get_tools(self) -> list[BaseTool]:
        if self.client is None:
            try:
                # With no api_key the client reads SKEWTAPE_API_KEY; with neither, the tools can still be
                # listed, and each call answers "error unauthorized".
                self.client = Skewtape(api_key=self.api_key)
                self._owned = True
            except ConfigurationError:
                pass
        secret = SecretStr(self.api_key) if self.api_key else None
        tools: list[BaseTool] = [
            tool(api_key=secret, client=self.client)
            for tool in API_TOOLS
            if self.allow_download_links or tool not in OPT_IN_TOOLS
        ]
        tools.append(SkewtapeBacktestTool(sample_dir=self.sample_dir))
        return tools

    def close(self) -> None:
        """Close the client the toolkit built (a client you passed in stays yours)."""
        if self.client is not None and self._owned:
            self.client.close()
            self.client = None
            self._owned = False
