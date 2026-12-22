"""The API tools: every skewtape SDK call an agent can use, on the user's own key.

Made with skewtape (https://skewtape.com): prediction-market data for builders.

Each tool is one SDK call (skewtape on PyPI). Lists return at most `limit` rows (20 unless asked, 100 at most)
with "more" when the filters left rows out. Nothing here places, routes or signs an order.
"""

from __future__ import annotations

import datetime as dt
from typing import Any, Literal

from pydantic import BaseModel, Field

from crewai_skewtape.api import (
    DEFAULT_LIMIT,
    MAX_LIMIT,
    SkewtapeApiTool,
    UncachedSkewtapeApiTool,
    as_json,
    page,
)
from crewai_skewtape.fields import (
    Amount,
    Categories,
    Count,
    EventSort,
    Flag,
    MarketIds,
    MarketSort,
    Number,
    Order,
    ResolutionSort,
    Size,
    Statuses,
    Text,
    When,
)

LIMIT = Field(
    default=DEFAULT_LIMIT,
    ge=1,
    le=MAX_LIMIT,
    description=f"Rows to return, 1 to {MAX_LIMIT} (default {DEFAULT_LIMIT}).",
)
VENUE = Field(
    default=None,
    description='A venue id, as skewtape_venues lists them (for example polymarket); "" for any.',
)
ORDER = Field(default=None, description='asc (the default) or desc; "" for the default.')
MAX_BACKTEST_TRADES = 50


def _some(**kwargs: Any) -> dict[str, Any]:
    """The arguments that were given: the SDK reads a missing filter as no filter."""
    return {k: v for k, v in kwargs.items() if v is not None}


def _number(value: Any) -> Any:
    """A size or price as the SDK reads it exactly: a float becomes its shortest decimal string."""
    return repr(value) if isinstance(value, float) else value


# ---- venues ----------------------------------------------------------------------------------------------


class NoInput(BaseModel):
    """No input."""


class SkewtapeVenuesTool(SkewtapeApiTool):
    """The venues skewtape covers, with their rights and flags."""

    name: str = "skewtape_venues"
    description: str = (
        "List the prediction-market venues skewtape covers, with what each one's data may be used for. "
        "Use a venue's id in the other skewtape tools."
    )
    args_schema: type[BaseModel] = NoInput

    def call(self) -> str:
        return as_json({"count": len(rows := self.sk().venues()), "items": rows})


# ---- markets -----------------------------------------------------------------------------------------------


class SearchMarketsInput(BaseModel):
    venue: Text = VENUE
    q: Text = Field(
        default=None,
        min_length=1,
        max_length=100,
        description='Keywords in the question, up to 100 characters; "" for any.',
    )
    status: Statuses = Field(default=None, description="Any of open, closed, resolved, voided; [] for all.")
    category: Categories = Field(default=None, description="Exact category labels, up to 20; [] for all.")
    venue_event_id: Text = Field(default=None, description='The venue\'s own event id (with venue), or "".')
    close_after: When = Field(
        default=None, description='Markets closing at or after this time (ISO 8601), or "".'
    )
    close_before: When = Field(
        default=None, description='Markets closing before this time (ISO 8601), or "".'
    )
    sort: MarketSort = Field(default=None, description='What to sort by, or "".')
    order: Order = ORDER
    limit: int = LIMIT


class SkewtapeSearchMarketsTool(SkewtapeApiTool):
    """Markets from every venue in one schema, by keyword and filters."""

    name: str = "skewtape_search_markets"
    description: str = (
        "Search prediction markets across venues in one schema: by keywords in the question, venue, status, "
        "category or close time. Returns each market's venue, id, question, outcomes and times."
    )
    args_schema: type[BaseModel] = SearchMarketsInput

    def call(self, limit: int = DEFAULT_LIMIT, **filters: Any) -> str:
        return page(lambda n: self.sk().markets(**_some(**filters), limit=n, page_size=n), limit)


class GetMarketInput(BaseModel):
    venue: str = Field(description="The market's venue id.")
    market_id: str = Field(description="The market's id on that venue.")


class SkewtapeGetMarketTool(SkewtapeApiTool):
    """One market."""

    name: str = "skewtape_get_market"
    description: str = "Read one prediction market by its venue and market id."
    args_schema: type[BaseModel] = GetMarketInput

    def call(self, venue: str, market_id: str) -> str:
        return as_json(self.sk().markets.get(venue, market_id))


# ---- matched events --------------------------------------------------------------------------------------

LINK_FLAG = Field(
    default=None,
    description='"true" keeps events whose every link has this flag, "false" one link without; "" for no filter.',
)


class MatchedEventsInput(BaseModel):
    min_confidence: Number = Field(
        default=None, ge=0, le=1, description='The least match confidence, 0 to 1, as "0.8"; "" for any.'
    )
    resolution_equal: Flag = Field(
        default=None, description='"true" keeps events whose markets resolve alike; "" for no filter.'
    )
    venue: Text = Field(default=None, description='Events with a member on this venue, or "".')
    status: Text = Field(default=None, description='The event\'s status, as the API names it, or "".')
    matched_after_resolution: Flag = Field(
        default=None,
        description='"false" keeps events published while a member was still open (for backtests); "" for all.',
    )
    same_subject: Flag = LINK_FLAG
    same_measure: Flag = LINK_FLAG
    same_comparator: Flag = LINK_FLAG
    same_threshold: Flag = LINK_FLAG
    same_day: Flag = LINK_FLAG
    same_time: Flag = LINK_FLAG
    same_source: Flag = LINK_FLAG
    same_outcomes: Flag = LINK_FLAG
    same_void_rules: Flag = LINK_FLAG
    same_other_terms: Flag = LINK_FLAG
    sort: EventSort = Field(default=None, description='What to sort by, or "".')
    order: Order = ORDER
    limit: int = LIMIT


class SkewtapeMatchedEventsTool(SkewtapeApiTool):
    """Matched events: the same question listed on several venues."""

    name: str = "skewtape_matched_events"
    description: str = (
        "List matched events: one question listed on several prediction-market venues, with each member "
        "market and whether they resolve alike. Filter by venue, confidence, status or link flags."
    )
    args_schema: type[BaseModel] = MatchedEventsInput

    def call(self, limit: int = DEFAULT_LIMIT, **filters: Any) -> str:
        return page(lambda n: self.sk().events(**_some(**filters), limit=n, page_size=n), limit)


class GetMatchedEventInput(BaseModel):
    event_id: str = Field(description="The matched event's id.")


class SkewtapeGetMatchedEventTool(SkewtapeApiTool):
    """One matched event."""

    name: str = "skewtape_get_matched_event"
    description: str = "Read one matched event, with its member markets on each venue, by its id."
    args_schema: type[BaseModel] = GetMatchedEventInput

    def call(self, event_id: str) -> str:
        return as_json(self.sk().events.get(event_id))


# ---- history: fills, candles, resolutions, fees ---------------------------------------------------------------


class FillsInput(BaseModel):
    since: dt.datetime = Field(description="From this time (ISO 8601, UTC if no zone).")
    until: When = Field(default=None, description='Up to this time (ISO 8601); "" for now.')
    venue: Text = VENUE
    market_id: Text = Field(default=None, description='A market id (with venue), or "".')
    event_id: Text = Field(default=None, description='A matched event id, for all its members, or "".')
    leg: Literal["maker", "taker", "all"] = Field(default="maker", description="Which leg of each fill.")
    limit: int = LIMIT


class SkewtapeFillsTool(SkewtapeApiTool):
    """Trade-level fills."""

    name: str = "skewtape_fills"
    description: str = (
        "List trade-level fills (time, price, size, side) for a market, a matched event or a venue, "
        "between two times."
    )
    args_schema: type[BaseModel] = FillsInput

    def call(self, since: dt.datetime, limit: int = DEFAULT_LIMIT, **filters: Any) -> str:
        return page(lambda n: self.sk().fills(since=since, **_some(**filters), limit=n, page_size=n), limit)


class CandlesInput(BaseModel):
    res: Literal["1m", "1h", "1d"] = Field(description="Candle size: 1m, 1h or 1d.")
    since: dt.datetime = Field(description="From this time (ISO 8601, UTC if no zone).")
    until: When = Field(default=None, description='Up to this time (ISO 8601); "" for now.')
    venue: Text = VENUE
    market_id: Text = Field(default=None, description='A market id (with venue), or "".')
    event_id: Text = Field(default=None, description='A matched event id, for all its members, or "".')
    limit: int = LIMIT


class SkewtapeCandlesTool(SkewtapeApiTool):
    """Price candles."""

    name: str = "skewtape_candles"
    description: str = (
        "List 1m, 1h or 1d price candles for a market, a matched event or a venue, between two times."
    )
    args_schema: type[BaseModel] = CandlesInput

    def call(self, res: str, since: dt.datetime, limit: int = DEFAULT_LIMIT, **filters: Any) -> str:
        return page(
            lambda n: self.sk().candles(res=res, since=since, **_some(**filters), limit=n, page_size=n), limit
        )


class ResolutionsInput(BaseModel):
    venue: Text = VENUE
    market_ids: MarketIds = Field(default=None, description="Up to 100 market ids (with venue); [] for all.")
    created_since: When = Field(
        default=None, description='Resolution events recorded since this time (ISO 8601), or "".'
    )
    resolved_after: When = Field(
        default=None, description='Resolved at or after this time (ISO 8601), or "".'
    )
    resolved_before: When = Field(default=None, description='Resolved before this time (ISO 8601), or "".')
    sort: ResolutionSort = Field(default=None, description='What to sort by, or "".')
    order: Order = ORDER
    limit: int = LIMIT


class SkewtapeResolutionsTool(SkewtapeApiTool):
    """How and when markets resolved."""

    name: str = "skewtape_resolutions"
    description: str = (
        "List how, when and on what source prediction markets resolved, by venue, market or time."
    )
    args_schema: type[BaseModel] = ResolutionsInput

    def call(self, limit: int = DEFAULT_LIMIT, market_ids: list[str] | None = None, **filters: Any) -> str:
        return page(
            lambda n: self.sk().resolutions(**_some(market_id=market_ids, **filters), limit=n, page_size=n),
            limit,
        )


class FeesInput(BaseModel):
    venue: Text = VENUE
    limit: int = LIMIT


class SkewtapeFeesTool(SkewtapeApiTool):
    """The fee schedule."""

    name: str = "skewtape_fees"
    description: str = (
        "List the venues' fee schedule rows: formula, rates and the period each row is in force."
    )
    args_schema: type[BaseModel] = FeesInput

    def call(self, limit: int = DEFAULT_LIMIT, **filters: Any) -> str:
        return page(lambda n: self.sk().fees(**_some(**filters), limit=n, page_size=n), limit)


# ---- quote -------------------------------------------------------------------------------------------------


class QuoteInput(BaseModel):
    event_id: str = Field(description="The matched event to quote.")
    outcome: str = Field(
        description=(
            "The outcome to buy or sell, by the event's own name for it: its first active member's outcome labels, "
            "such as Yes and No or the two teams. An unknown name answers with the event's names."
        )
    )
    side: Literal["buy", "sell"] = Field(description="buy or sell.")
    size: Size = Field(description="Contracts, a decimal with up to six places.")
    allow_rule_mismatch: bool = Field(default=False, description="Quote even when the members' rules differ.")


class SkewtapeQuoteTool(UncachedSkewtapeApiTool):
    """What a size would cost across the venues of a matched event, fees included."""

    name: str = "skewtape_quote"
    description: str = (
        "Quote a size on a matched event across its venues, fees included: the cheapest venue or split, every "
        "venue alone and the warnings. Reads the venues' order books now; it places nothing. Amounts are in "
        "micro-units (millionths). Outcomes are named by the event's first active member, as its venue labels "
        "them; skewtape_get_matched_event shows each member's outcomes."
    )
    args_schema: type[BaseModel] = QuoteInput

    def call(
        self, event_id: str, outcome: str, side: str, size: Any, allow_rule_mismatch: bool = False
    ) -> str:
        result = self.sk().quote(
            event_id, outcome=outcome, side=side, size=_number(size), allow_rule_mismatch=allow_rule_mismatch
        )
        return as_json(result)


# ---- History and Deltas bundles ----------------------------------------------------------------------------


class SkewtapeListBundlesTool(SkewtapeApiTool):
    """The History and Deltas bundles the account may download."""

    name: str = "skewtape_list_bundles"
    description: str = (
        "List the History snapshot and monthly Deltas bundles this account's plan may download, each with its "
        "files' paths, sizes and sha256."
    )
    args_schema: type[BaseModel] = NoInput

    def call(self) -> str:
        return as_json({"count": len(rows := self.sk().download.bundles()), "items": rows})


class DownloadUrlInput(BaseModel):
    bundle: str = Field(
        description=(
            "A bundle's id (its id, not its name), such as skewtape-history-2026-11, as skewtape_list_bundles "
            "lists it."
        )
    )
    path: str = Field(description="A file's path in that bundle.")


class SkewtapeDownloadUrlTool(SkewtapeApiTool):
    """A file's download link."""

    name: str = "skewtape_download_url"
    description: str = (
        "Get the download link of one file of a History or Deltas bundle, by the bundle's id (such as "
        "skewtape-history-2026-11) and the file's path, as skewtape_list_bundles lists them. The link works for "
        "an hour, is logged against the account, and lets anyone who holds it fetch the file."
    )
    args_schema: type[BaseModel] = DownloadUrlInput

    def call(self, bundle: str, path: str) -> str:
        return as_json(self.sk().download.url(bundle, path))


# ---- backtest on the user's own trades ----------------------------------------------------------------------


class TradeInput(BaseModel):
    venue: str
    market_id: str
    token_id: str = Field(description="The outcome token traded.")
    side: Literal["buy", "sell"]
    ts: dt.datetime = Field(description="The trade's time.")
    size: Amount = Field(default=None, description='Shares (a decimal); "" to give size_raw.')
    size_raw: Count = Field(default=None, description='Size in raw units, or "".')
    price: Amount = Field(default=None, description='0 to 1; "" to price it from history.')
    notional_raw: Count = Field(default=None, description='Notional in raw units, or "".')
    role: Literal["taker", "maker"] = "taker"
    decimals: Count = Field(default=None, description='The token\'s decimals, or "".')
    fee_category: Text = Field(default=None, description='The fee category, or "".')


class BacktestTradesInput(BaseModel):
    trades: list[TradeInput] = Field(
        min_length=1, max_length=MAX_BACKTEST_TRADES, description="The trades to replay."
    )
    as_of: When = Field(default=None, description='Value positions at this time (ISO 8601); "" for now.')
    history: Literal["fills", "candles", "none"] = Field(
        default="fills", description="What prices a trade without one."
    )
    candle_res: Literal["1m", "1h", "1d"] = "1h"
    lookback_hours: float = Field(
        default=24, gt=0, le=24 * 30, description="How far back to look for a price."
    )
    on_missing_fee: Literal["error", "zero"] = "error"


class SkewtapeTradesBacktestTool(SkewtapeApiTool):
    """Fee-aware P&L of the user's own trades, on skewtape's history (sk.backtest)."""

    name: str = "skewtape_backtest"
    description: str = (
        "Replay a list of your own trades on skewtape's recorded history and return their P&L before and after "
        "fees, each position valued at its resolution or last price. Arithmetic on the record: it suggests "
        f"nothing. At most {MAX_BACKTEST_TRADES} trades."
    )
    args_schema: type[BaseModel] = BacktestTradesInput

    def call(
        self,
        trades: list[Any],
        as_of: dt.datetime | None = None,
        history: str = "fills",
        candle_res: str = "1h",
        lookback_hours: float = 24,
        on_missing_fee: str = "error",
    ) -> str:
        rows = []
        for trade in trades[:MAX_BACKTEST_TRADES]:
            data = trade.model_dump() if isinstance(trade, BaseModel) else dict(trade)
            rows.append({k: _number(v) for k, v in data.items() if v is not None})
        result = self.sk().backtest(
            rows,
            as_of=as_of,
            history=history,
            candle_res=candle_res,
            lookback=dt.timedelta(hours=lookback_hours),
            on_missing_fee=on_missing_fee,
        )
        return as_json(result)
