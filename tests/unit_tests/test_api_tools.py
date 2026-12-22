"""Made with skewtape (https://skewtape.com). Every API tool on a fake transport: its answer, its request, the
cap on rows, and each error the API answers, as text an agent can act on. No network, no key."""

import json

import pytest
from ask import ask, failure
from crewai.tools import ToolFailure
from fake_api import BUNDLE_ID, ERRORS, FakeApi, body

from crewai_skewtape import (
    API_TOOLS,
    MAX_LIMIT,
    OPT_IN_TOOLS,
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
    SkewtapeToolkit,
    SkewtapeTradesBacktestTool,
    SkewtapeVenuesTool,
    SkewtapeWatchFeedTool,
)

TRADE = {
    "venue": "polymarket",
    "market_id": "0x8b2e5f0c4d7a19e3b6f2c8a0d4e7b1f39c5a2d8e6b0f4c7a1d9e3b5f8c2a6d40",
    "token_id": "yes",
    "side": "buy",
    "ts": "2026-11-02T12:00:00Z",
    "size": 10,
    "price": 0.45,
}

# Each HTTP tool, an input it takes, and what its answer must hold.
CASES = {
    SkewtapeVenuesTool: ({}, "polymarket"),
    SkewtapeSearchMarketsTool: (
        {"q": "rain", "venue": "kalshi", "status": ["open"], "limit": 5},
        "Testville",
    ),
    SkewtapeGetMarketTool: ({"venue": "kalshi", "market_id": "KXTEST-RAIN-26NOV03"}, "KXTEST-RAIN-26NOV03"),
    SkewtapeMatchedEventsTool: ({"resolution_equal": True, "same_day": True, "limit": 5}, "st_evt_00412"),
    SkewtapeGetMatchedEventTool: ({"event_id": "st_evt_00412"}, "Testville"),
    SkewtapeFillsTool: ({"since": "2026-11-01T00:00:00Z", "venue": "polymarket", "leg": "taker"}, "tx_hash"),
    SkewtapeCandlesTool: (
        {"res": "1h", "since": "2026-11-01T00:00:00Z", "event_id": "st_evt_00412"},
        "close",
    ),
    SkewtapeResolutionsTool: ({"venue": "kalshi", "market_ids": ["KXTEST-RAIN-26NOV03"]}, "resolved"),
    SkewtapeFeesTool: ({"venue": "kalshi"}, "quadratic"),
    SkewtapeQuoteTool: (
        {"event_id": "st_evt_00412", "outcome": "yes", "side": "buy", "size": 10},
        "polymarket",
    ),
    SkewtapeListBundlesTool: ({}, "history-2026-11"),
    SkewtapeDownloadUrlTool: ({"bundle": BUNDLE_ID, "path": "fills/2026-11.parquet"}, "expires_at"),
    SkewtapeTradesBacktestTool: (
        {"trades": [TRADE], "history": "none", "as_of": "2026-11-20T00:00:00Z", "on_missing_fee": "zero"},
        "totals",
    ),
}


@pytest.mark.parametrize("tool_class", list(CASES), ids=lambda c: c.__name__)
def test_each_tool_answers_json_from_the_api(tool_class):
    args, holds = CASES[tool_class]
    api = FakeApi()
    out = ask(tool_class(client=api.client()), args)
    assert not out.startswith("error"), out
    json.loads(out)
    assert holds in out
    assert api.requests, "the tool asked the API"


@pytest.mark.parametrize("error", list(ERRORS))
@pytest.mark.parametrize("tool_class", list(CASES), ids=lambda c: c.__name__)
def test_each_error_is_an_answer_the_agent_can_act_on(tool_class, error):
    args, _ = CASES[tool_class]
    out = ask(tool_class(client=FakeApi(error=error).client()), args)
    expected = {
        "forbidden_plan": "error plan_required: this needs the builder plan",
        "blocked": "error blocked: skewtape does not serve this data here (licence_undecided)",
        "unauthorized": "error unauthorized: the API key was refused",
        "rate_limited": "error rate_limited: too many requests; retry after 7 s",
        "quota_exceeded": "error quota_exceeded: the plan's monthly quota is used up until 2026-12-01",
        "invalid_request": "error invalid_input: q must be 1 to 100 characters",
        "not_found": "error not_found: No such market",
        "server_error": "error server_error: skewtape could not answer (request req-test)",
    }[error]
    assert out.startswith(expected), out
    assert "Traceback" not in out


def test_a_list_returns_at_most_its_limit_and_says_when_there_is_more():
    api = FakeApi(repeat=3)  # 6 markets on the server
    out = json.loads(ask(SkewtapeSearchMarketsTool(client=api.client()), {"limit": 4}))
    assert (out["count"], out["more"], len(out["items"])) == (4, True, 4)
    assert api.params("/v1/markets")["limit"] == "5", "one row more than the limit is asked for"
    out = json.loads(ask(SkewtapeSearchMarketsTool(client=FakeApi().client()), {"limit": 4}))
    assert (out["count"], out["more"]) == (2, False)


def test_the_default_is_20_rows_and_no_call_returns_more_than_the_cap():
    api = FakeApi()
    ask(SkewtapeFeesTool(client=api.client()))
    assert api.params("/v1/fees")["limit"] == "21"
    tool = SkewtapeFeesTool(client=api.client())
    tool.call(limit=100_000)  # past the schema, as code could call it
    assert api.params("/v1/fees")["limit"] == str(MAX_LIMIT + 1)
    assert ask(SkewtapeFeesTool(client=api.client()), {"limit": MAX_LIMIT + 1}).startswith(
        "error invalid_input: limit"
    )


def test_the_filters_reach_the_api():
    api = FakeApi()
    ask(
        SkewtapeSearchMarketsTool(client=api.client()),
        {"q": "rain", "venue": "kalshi", "status": ["open", "closed"]},
    )
    sent = api.requests[-1].url.params
    assert (sent["q"], sent["venue"], sent.get_list("status")) == ("rain", "kalshi", ["open", "closed"])
    ask(SkewtapeResolutionsTool(client=api.client()), {"venue": "kalshi", "market_ids": ["A", "B"]})
    assert api.requests[-1].url.params.get_list("market_id") == ["A", "B"]
    ask(SkewtapeFillsTool(client=api.client()), {"since": "2026-11-01T00:00:00Z", "event_id": "st_evt_00412"})
    assert api.params("/v1/fills")["event_id"] == "st_evt_00412"


def test_the_quote_reads_the_books_and_names_the_venue_it_could_not_reach():
    out = json.loads(ask(SkewtapeQuoteTool(client=FakeApi().client()), CASES[SkewtapeQuoteTool][0]))
    assert out["plan"] == "venue"
    assert [leg["venue"] for leg in out["legs"]] == ["polymarket"]
    assert [(s["venue"], s["reason"]) for s in out["skipped"]] == [("kalshi", "venue_unreachable")]


def _member(venue: str, market_id: str, names: list[str], event_names: list[str]) -> dict:
    """A quote context member whose outcomes are names, mapped to the event's event_names, on the fixture's
    Polymarket tokens."""
    base = next(m for m in body("quote_context")["members"] if m["venue"] == "polymarket")
    tokens = [{**t, "label": n} for t, n in zip(base["tokens"], names, strict=True)]
    return {
        **base,
        "venue": venue,
        "market_id": market_id,
        "tokens": tokens,
        "outcome_map": dict(zip(names, event_names, strict=True)),
    }


def _context(*members: dict) -> dict:
    return {**body("quote_context"), "members": list(members)}


POLYMARKET_ID = "0x8b2e5f0c4d7a19e3b6f2c8a0d4e7b1f39c5a2d8e6b0f4c7a1d9e3b5f8c2a6d40"
LIMITLESS_ID = "0xabababababababababababababababababababababababababababababababab"


def test_the_quote_takes_a_polymarket_first_event_by_its_team_names():
    # The first active member names the outcomes: the teams, as Polymarket labels them.
    teams = ["Northside", "Southside"]
    context = _context(
        _member("polymarket", POLYMARKET_ID, teams, teams),
        _member("limitless", LIMITLESS_ID, ["Yes", "No"], teams),
    )
    tool = SkewtapeQuoteTool(client=FakeApi(quote=context).client())
    out = json.loads(
        ask(tool, {"event_id": "st_evt_00412", "outcome": "Northside", "side": "buy", "size": 10})
    )
    assert [leg["venue"] for leg in out["legs"]] == ["polymarket"]


def test_the_quote_takes_a_limitless_first_event_by_its_labels():
    context = _context(
        _member("limitless", LIMITLESS_ID, ["Yes", "No"], ["Yes", "No"]),
        _member("polymarket", POLYMARKET_ID, ["1", "2"], ["Yes", "No"]),
    )
    tool = SkewtapeQuoteTool(client=FakeApi(quote=context).client())
    out = json.loads(ask(tool, {"event_id": "st_evt_00412", "outcome": "Yes", "side": "buy", "size": 10}))
    assert [leg["venue"] for leg in out["legs"]] == ["polymarket"]
    # A name the event does not use is an answer naming the ones it does.
    out = ask(tool, {"event_id": "st_evt_00412", "outcome": "yes", "side": "buy", "size": 10})
    assert out.startswith("error invalid_input:"), out
    assert "Yes, No" in out


def test_the_backtest_replays_the_trades_it_is_given():
    out = json.loads(
        ask(SkewtapeTradesBacktestTool(client=FakeApi().client()), CASES[SkewtapeTradesBacktestTool][0])
    )
    assert len(out["trades"]) == 1
    assert out["as_of"].startswith("2026-11-20")


def test_the_backtest_takes_at_most_50_trades():
    out = ask(SkewtapeTradesBacktestTool(client=FakeApi().client()), {"trades": [TRADE] * 51})
    assert out.startswith("error invalid_input: trades")


def test_no_key_is_an_answer_too(monkeypatch):
    monkeypatch.delenv("SKEWTAPE_API_KEY", raising=False)
    assert ask(SkewtapeVenuesTool()).startswith("error unauthorized: no API key; set SKEWTAPE_API_KEY")


def test_a_bad_input_is_an_answer_not_an_exception():
    out = ask(SkewtapeCandlesTool(client=FakeApi().client()), {"res": "5m", "since": "2026-11-01T00:00:00Z"})
    assert out.startswith("error invalid_input: res")


def test_an_unexpected_failure_is_named_without_a_stack_trace():
    class Broken:
        def venues(self):
            raise RuntimeError("socket gone")

    assert ask(SkewtapeVenuesTool(client=Broken())) == "error: RuntimeError: socket gone"


def test_a_failure_says_whether_it_is_worth_trying_again():
    retryable = {"rate_limited": True, "server_error": True, "not_found": False, "forbidden_plan": False}
    for error, again in retryable.items():
        got = failure(SkewtapeVenuesTool(client=FakeApi(error=error).client()))
        assert isinstance(got, ToolFailure)
        assert got.retryable is again, error
        assert got.code is None, "the code is in the line, which CrewAI would extend with it a second time"
        assert got.as_agent_message() == got.message


def test_a_failure_is_never_cached_and_an_answer_is():
    from crewai_skewtape.api import cache_answer

    assert cache_answer({}, '{"count":0}') is True
    assert cache_answer({}, "error rate_limited: too many requests; retry after 1 s") is False
    assert cache_answer({}, ToolFailure(message="error: x")) is False
    assert SkewtapeVenuesTool().cache_function is cache_answer
    assert SkewtapeQuoteTool().cache_function({}, '{"plan":"venue"}') is False, "a quote moves"
    assert SkewtapeWatchFeedTool().cache_function({}, '{"count":1}') is False, "the feed moves"


def test_never_cache_is_crewais_own_function_and_ours_when_it_has_none(monkeypatch):
    from crewai.tools import base_tool

    from crewai_skewtape import api

    # Its own, when there is one: a checkpoint restore knows it by name (it exists from crewai 1.15.33 on).
    if hasattr(base_tool, "_never_cache_function"):
        assert api.find_never_cache() is base_tool._never_cache_function
        assert api.NEVER_CACHE is base_tool._never_cache_function
        # A release that renames or drops it must not stop `import crewai_skewtape`: ours takes its place.
        monkeypatch.delattr(base_tool, "_never_cache_function")
    assert api.find_never_cache() is api.never_cache
    assert api.never_cache({}, "{}") is False
    assert api.never_cache() is False


def test_the_toolkit_has_every_tool_on_one_client_and_no_order_tool():
    api = FakeApi()
    client = api.client()
    tools = SkewtapeToolkit(client=client, allow_download_links=True).get_tools()
    names = [t.name for t in tools]
    assert names == [c.model_fields["name"].default for c in API_TOOLS] + ["skewtape_backtest_across_venues"]
    assert len(set(names)) == len(names) == 15
    assert all(getattr(t, "client", client) is client for t in tools)
    assert not [n for n in names if any(w in n for w in ("route", "order", "place", "sign"))]
    assert SkewtapeWatchFeedTool in API_TOOLS


def test_the_toolkit_takes_a_key():
    tools = SkewtapeToolkit(api_key="test-key").get_tools()
    assert tools[0].client is tools[1].client is not None


def test_the_toolkit_reads_the_key_from_the_environment_and_gives_every_tool_one_client(monkeypatch):
    monkeypatch.setenv("SKEWTAPE_API_KEY", "test-key")
    toolkit = SkewtapeToolkit()
    tools = toolkit.get_tools()
    clients = {id(t.client) for t in tools if hasattr(t, "client")}
    assert len(clients) == 1 and toolkit.client is not None
    toolkit.close()
    assert toolkit.client is None


def test_the_toolkit_lists_its_tools_with_no_key_and_each_call_says_so(monkeypatch):
    monkeypatch.delenv("SKEWTAPE_API_KEY", raising=False)
    tools = SkewtapeToolkit().get_tools()
    assert len(tools) == 14
    assert ask(tools[0]).startswith("error unauthorized: no API key")


def test_a_client_that_is_passed_in_stays_the_callers():
    client = FakeApi().client()
    toolkit = SkewtapeToolkit(client=client)
    toolkit.get_tools()
    toolkit.close()
    assert toolkit.client is client, "close() ends only a client the toolkit built"


def test_arun_answers_the_same_and_runs_the_sdk_call_off_the_event_loop():
    import asyncio
    import threading

    seen: dict[str, int] = {}

    class Client:
        def venues(self):
            seen["thread"] = threading.get_ident()
            return []

    async def go():
        seen["loop"] = threading.get_ident()
        return await SkewtapeVenuesTool(client=Client()).arun()

    assert asyncio.run(go()) == '{"count":0,"items":[]}'
    assert seen["thread"] != seen["loop"], "the synchronous SDK call must not block the agent's event loop"


def test_every_api_tool_names_the_key_it_reads_and_the_sample_tool_needs_none():
    for tool in SkewtapeToolkit(client=FakeApi().client()).get_tools()[:-1]:
        assert [(e.name, e.required) for e in tool.env_vars] == [("SKEWTAPE_API_KEY", False)], tool.name


def test_a_download_link_is_given_only_to_a_toolkit_that_allows_it():
    client = FakeApi().client()
    default = {t.name for t in SkewtapeToolkit(client=client).get_tools()}
    allowed = {t.name for t in SkewtapeToolkit(client=client, allow_download_links=True).get_tools()}
    assert "skewtape_download_url" not in default
    assert "skewtape_list_bundles" in default, "listing the bundles gives no link"
    assert allowed - default == {"skewtape_download_url"}
    assert OPT_IN_TOOLS == (SkewtapeDownloadUrlTool,)


def test_the_download_link_tool_built_by_hand_works_whatever_the_toolkit_allows():
    tool = SkewtapeDownloadUrlTool(client=FakeApi().client())
    out = ask(tool, {"bundle": BUNDLE_ID, "path": "fills/2026-11.parquet"})
    # The SDK reads the time as a datetime, so it is written back as +00:00, not as Z.
    assert json.loads(out)["expires_at"] == "2026-11-14T16:00:00+00:00"


def test_the_download_link_asks_for_a_bundle_by_its_id_and_a_name_is_not_found():
    tool = SkewtapeDownloadUrlTool(client=FakeApi().client())
    out = ask(tool, {"bundle": "history", "path": "fills/2026-11.parquet"})
    assert out.startswith("error not_found: No such bundle")
    assert BUNDLE_ID in tool.args_schema.model_json_schema()["properties"]["bundle"]["description"]


def test_the_download_tool_tells_the_agent_what_a_link_allows_and_what_a_bundle_is():
    # The agent reads this text: the warning is the one in langchain-skewtape's and the README.
    text = SkewtapeDownloadUrlTool().description
    assert (
        "works for an hour, is logged against the account, and lets anyone who holds it fetch the file"
        in text
    )
    assert BUNDLE_ID in text, "the bundle is named by its id, with an example"
