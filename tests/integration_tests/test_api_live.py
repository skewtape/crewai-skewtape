"""Made with skewtape (https://skewtape.com).

The toolkit on skewtape's live API with a real key: skipped unless SKEWTAPE_API_KEY is set. Run with:

    SKEWTAPE_API_KEY=... pytest -m network tests/integration_tests/test_api_live.py

Two calls are asked for by name, since each reaches beyond skewtape's API:
- the quote reads the venues' order books from this machine: SKEWTAPE_LIVE_QUOTE=1;
- a download link works for an hour and is logged against the account: SKEWTAPE_LIVE_DOWNLOAD_LINK=1.

What a plan does not include answers "error plan_required" (or "error blocked" where the data policy withholds a
venue): that is a correct answer, so those tests accept it.
"""

import datetime as dt
import json
import os

import pytest
from ask import ask

from crewai_skewtape import SkewtapeToolkit

pytestmark = [
    pytest.mark.network,
    pytest.mark.skipif(not os.environ.get("SKEWTAPE_API_KEY"), reason="needs SKEWTAPE_API_KEY (a real key)"),
]
PLAN_OR_POLICY = ("error plan_required", "error blocked")
LIVE_QUOTE = os.environ.get("SKEWTAPE_LIVE_QUOTE") == "1"
LIVE_DOWNLOAD_LINK = os.environ.get("SKEWTAPE_LIVE_DOWNLOAD_LINK") == "1"


@pytest.fixture(scope="module")
def tools():
    toolkit = SkewtapeToolkit(allow_download_links=LIVE_DOWNLOAD_LINK)
    yield {t.name: t for t in toolkit.get_tools()}
    toolkit.close()


def answer(out: str, allowed: tuple[str, ...] = ()) -> dict | None:
    if allowed and out.startswith(allowed):
        return None
    assert not out.startswith("error"), out
    return json.loads(out)


def test_venues_and_markets(tools):
    assert answer(ask(tools["skewtape_venues"]))["count"] > 0
    markets = answer(ask(tools["skewtape_search_markets"], {"status": ["open"], "limit": 3}))
    assert markets["count"] <= 3
    first = markets["items"][0]
    one = answer(
        ask(tools["skewtape_get_market"], {"venue": first["venue"], "market_id": first["market_id"]})
    )
    assert one["market_id"] == first["market_id"]


def test_matched_events_and_their_history(tools):
    events = answer(ask(tools["skewtape_matched_events"], {"limit": 2}), PLAN_OR_POLICY)
    if events is None:
        pytest.skip("this key's plan has no matched events")
    event_id = events["items"][0]["event_id"]
    assert answer(ask(tools["skewtape_get_matched_event"], {"event_id": event_id}))["event_id"] == event_id
    since = (dt.datetime.now(dt.UTC) - dt.timedelta(days=2)).isoformat()
    for name, args in (
        ("skewtape_fills", {"since": since, "event_id": event_id, "limit": 5}),
        ("skewtape_candles", {"res": "1h", "since": since, "event_id": event_id, "limit": 5}),
    ):
        out = answer(ask(tools[name], args), PLAN_OR_POLICY)
        assert out is None or out["count"] <= 5
    # The quote reads the venues' order books from this machine: only where that is allowed, by name.
    if LIVE_QUOTE:
        quote = ask(
            tools["skewtape_quote"], {"event_id": event_id, "outcome": "yes", "side": "buy", "size": 1}
        )
        # A named error (venue_unreachable, rule_mismatch) is an answer; a stack trace or an unnamed one is not.
        assert not quote.startswith("error:"), quote


def test_resolutions_fees_and_bundles(tools):
    resolutions = answer(ask(tools["skewtape_resolutions"], {"limit": 3}), PLAN_OR_POLICY)
    assert resolutions is None or resolutions["count"] <= 3
    assert answer(ask(tools["skewtape_fees"], {"limit": 3}))["count"] <= 3
    bundles = answer(ask(tools["skewtape_list_bundles"]), PLAN_OR_POLICY)
    # A download link works for an hour and is logged against the account: only where it is asked for, by name.
    if LIVE_DOWNLOAD_LINK and bundles and bundles["items"] and bundles["items"][0]["files"]:
        bundle = bundles["items"][0]
        url = answer(
            ask(tools["skewtape_download_url"], {"bundle": bundle["id"], "path": bundle["files"][0]["path"]})
        )
        assert url["url"].startswith("https://")


def test_the_download_link_tool_is_in_the_run_only_when_asked_for(tools):
    assert ("skewtape_download_url" in tools) is LIVE_DOWNLOAD_LINK


def test_watch_feed_for_five_seconds(tools):
    out = answer(
        ask(tools["skewtape_watch_feed"], {"topics": ["trades"], "seconds": 5, "max_messages": 5}),
        PLAN_OR_POLICY,
    )
    assert out is None or out["count"] <= 5
