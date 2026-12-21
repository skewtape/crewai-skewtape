# crewai-skewtape

Prediction-market data for builders. [CrewAI](https://docs.crewai.com) tools, made with [skewtape](https://skewtape.com): the data API and live feed (markets, trades, candles and matched events across venues in one schema), and a cross-venue backtest tool.

```bash
pip install crewai-skewtape
```

You need Python 3.11 to 3.13, and for the data tools a skewtape API key from the dashboard, in `SKEWTAPE_API_KEY`. The cross-venue backtest on the free sample needs no key: see [Backtest across venues, in five minutes](#backtest-across-venues-in-five-minutes).

## The toolkit

```python
from crewai_skewtape import SkewtapeToolkit

tools = SkewtapeToolkit().get_tools()  # the key from SKEWTAPE_API_KEY, or SkewtapeToolkit(api_key=...)
```

The tools share one client of skewtape's [Python SDK](https://pypi.org/project/skewtape/); pass `client=` to give your own, and `toolkit.close()` ends the one the toolkit built. What a call may read is your plan's: a call the plan does not include answers which plan it needs. Each tool is a CrewAI `BaseTool` (`SkewtapeFillsTool`, and so on), so you can also build one alone: `SkewtapeFillsTool(api_key=...)`.

| Tool | What it does |
|---|---|
| `skewtape_venues` | The venues skewtape covers, with what each one's data may be used for. |
| `skewtape_search_markets` | Markets across venues, by keywords in the question, venue, status, category or close time. |
| `skewtape_get_market` | One market, by venue and market id. |
| `skewtape_matched_events` | Matched events: one question on several venues, with each member market and whether they resolve alike. |
| `skewtape_get_matched_event` | One matched event, with its members. |
| `skewtape_fills` | Trade-level fills for a market, a matched event or a venue, between two times. |
| `skewtape_candles` | 1m, 1h or 1d candles for a market, a matched event or a venue. |
| `skewtape_resolutions` | How, when and on what source markets resolved. |
| `skewtape_fees` | The venues' fee schedule rows. |
| `skewtape_quote` | What a size would cost across a matched event's venues, fees included. It reads the venues' order books from your machine, and places nothing. |
| `skewtape_list_bundles` | The History snapshot and monthly Deltas bundles your plan may download. |
| `skewtape_download_url` | A bundle file's download link, valid for an hour. Only in a toolkit built with `allow_download_links=True`: see below. |
| `skewtape_backtest` | Your own trades (up to 50) replayed on skewtape's history: P&L before and after fees. |
| `skewtape_watch_feed` | The live feed for up to 60 seconds and 100 messages: what arrived. |
| `skewtape_backtest_across_venues` | The cross-venue backtest on the free, dated sample (no key). |

A download link works for an hour and is logged against your account, and anyone holding it can fetch the paid file, so `SkewtapeToolkit().get_tools()` leaves that tool out (14 tools, `skewtape_list_bundles` among them). Ask for it by name: `SkewtapeToolkit(allow_download_links=True).get_tools()`, or build `SkewtapeDownloadUrlTool(...)` yourself. Its `bundle` is the bundle's id, such as `skewtape-history-2026-11`, as `skewtape_list_bundles` lists it; the bundle's name is answered `not_found`.

Lists return 20 rows unless you ask for another `limit`, and 100 at most, with `"more": true` when your filters left rows out: narrow them rather than page on. Every answer is JSON text; amounts in a quote are in millionths.

Nothing here places, routes or signs an order.

## In a crew

The crew needs a model and your own key for it (CrewAI reads it from the environment, as its docs say):

```python
from crewai import Agent, Crew, Task
from crewai_skewtape import SkewtapeToolkit

# One agent takes a named selection of the tools: see "With Claude models" below.
selection = {
    "skewtape_venues",
    "skewtape_search_markets",
    "skewtape_get_market",
    "skewtape_matched_events",
    "skewtape_get_matched_event",
    "skewtape_fills",
    "skewtape_candles",
    "skewtape_resolutions",
}
toolkit = SkewtapeToolkit()
analyst = Agent(
    role="Prediction-market analyst",
    goal="Answer questions about prediction markets from skewtape's data.",
    backstory="You read the data before you answer, and you say what it does not show.",
    tools=[t for t in toolkit.get_tools() if t.name in selection],
)
task = Task(
    description="Which matched events on Polymarket resolve alike on every venue?",
    expected_output="A short list with each event's question and its venues.",
    agent=analyst,
)
print(Crew(agents=[analyst], tasks=[task]).kickoff().raw)
```

CrewAI reuses a tool's answer for the same arguments within one run, except for `skewtape_quote` and `skewtape_watch_feed`, whose answers move, and except for an error, which is never reused.

### With Claude models

CrewAI sends tools to the model in strict form, and Claude caps the total size of the strict tool schemas in one request. Give one agent up to 8 skewtape tools, and split the rest across agents in the crew. With Claude Sonnet 5.5 the 8 above were accepted, and 11 or more were refused (`The compiled grammar is too large`); your own tools on the same agent count toward the cap too. Other models are not tested yet.

## What an answer looks like

<!-- recorded answers: start -->
Recorded on 09 Dec 2026 at 11:52 UTC with crewai-skewtape 0.1.0 and skewtape 0.1.13, on skewtape's live API (fields cut to fit; a Polymarket row keeps its ids and numbers, never its text). Static: a new run gives new answers.

`skewtape_venues` with `{}`:

```json
{
 "count": 8,
 "venues": [
  "hyperliquid",
  "kalshi",
  "limitless",
  "myriad",
  "opinion",
  "polymarket",
  "polymarket_us",
  "predictfun"
 ]
}
```

`skewtape_search_markets` with `{"venue": "kalshi", "status": ["open"], "limit": 10}`:

```json
{
 "count": 10,
 "more": true,
 "items": [
  {
   "venue": "kalshi",
   "market_id": "AMAZONFTC-29DEC31",
   "question": "Will a court find that Amazon has illegally maintained a monopoly?",
   "status": "open",
   "close_at": "2030-01-01T18:58:00+00:00"
  },
  {
   "venue": "kalshi",
   "market_id": "BEYONCEGENRE-30-AFA",
   "question": "Where will the next Beyonce album chart?",
   "status": "open",
   "close_at": "2030-01-01T15:00:00+00:00"
  }
 ]
}
```

`skewtape_matched_events` with `{"resolution_equal": true, "limit": 1}`:

```json
{
 "count": 1,
 "more": true,
 "items": [
  {
   "event_id": "st_evt_00005",
   "resolution_equal": true,
   "confidence": 0.93,
   "status": "approved",
   "members": [
    {
     "venue": "limitless",
     "market_id": "0x5877de88f5842e8c7a5a0f1d4bf37ac4b604bdfb754f372db46680bf8f59a82c",
     "status": "active"
    },
    {
     "venue": "polymarket",
     "market_id": "0x76e7f72aef4e8533e5f3e6672f223899682d52849e022cac8592a7a4f56cb1a7",
     "status": "active"
    }
   ]
  }
 ]
}
```

`skewtape_candles` with `{"res": "1d", "since": "2026-12-06T11:52:18+00:00", "event_id": "st_evt_00005", "limit": 2}`:

```json
{
 "count": 2,
 "more": true,
 "items": [
  {
   "venue": "polymarket",
   "market_id": "0x76e7f72aef4e8533e5f3e6672f223899682d52849e022cac8592a7a4f56cb1a7",
   "token_id": "110019173159497601890185982110288059630145133550736057426590379802485059775937",
   "res": "1d",
   "ts": "2026-12-07T00:00:00+00:00",
   "open": 0.86,
   "close": 0.87,
   "volume": 2269.742671
  },
  {
   "venue": "polymarket",
   "market_id": "0x76e7f72aef4e8533e5f3e6672f223899682d52849e022cac8592a7a4f56cb1a7",
   "token_id": "110019173159497601890185982110288059630145133550736057426590379802485059775937",
   "res": "1d",
   "ts": "2026-12-08T00:00:00+00:00",
   "open": 0.86,
   "close": 0.85,
   "volume": 130.886364
  }
 ]
}
```

`skewtape_watch_feed` with `{"topics": ["trades"], "seconds": 5, "max_messages": 3}`:

```json
{
 "count": 3,
 "stopped": "max_messages",
 "kinds": [
  "trade",
  "trade",
  "trade"
 ]
}
```

<!-- recorded answers: end -->

An error is an answer too, never a stack trace: the tool returns CrewAI's `ToolFailure`, whose message is one line the agent reads, and whose `retryable` says whether trying again can help (a rate limit or a server error: yes). From the same run:

```
error plan_required: this needs the builder plan (This requires the builder plan.)
error rate_limited: too many requests; retry after 7 s
```

The codes: `plan_required` (with the plan the call needs), `blocked` (the data policy withholds this venue here), `unauthorized` (a refused key, or none), `rate_limited` (with the wait), `quota_exceeded` (with when it resets), `invalid_input`, `not_found`, `server_error` (with the request id), `venue_unreachable` and `rule_mismatch` (the quote), `backtest_error`.

## The live feed

`skewtape_watch_feed` listens for a short, bounded time, since an agent cannot hold a socket open. Its topics are `markets`, `trades`, `resolutions`, `matched_events` and `event_spread`, filtered by venue, market or matched event, on the Builder or Pro plan.

To keep the stream yourself, `stream_feed` gives the SDK's own: it reconnects by itself and resumes where it stopped.

```python
from crewai_skewtape import stream_feed

with stream_feed(["trades"], venues=["polymarket"]) as stream:
    for message in stream:
        print(message["kind"], message.get("seq"))
```

`collect_feed(stream, seconds=10, max_messages=20)` reads one for a bounded time, as the tool does.

## Or through skewtape's MCP server

skewtape also runs a remote MCP server at `https://api.skewtape.com/mcp` (Streamable HTTP; see [its docs](https://docs.skewtape.com/mcp)). CrewAI connects an agent to one through its `mcps` field ([CrewAI's MCP docs](https://docs.crewai.com/en/mcp/overview)):

```python
import os

from crewai import Agent
from crewai.mcp import MCPServerHTTP

analyst = Agent(
    role="Prediction-market analyst",
    goal="Answer questions about prediction markets from skewtape's data.",
    backstory="You read the data before you answer.",
    mcps=[
        MCPServerHTTP(
            url="https://api.skewtape.com/mcp",
            headers={"X-API-Key": os.environ["SKEWTAPE_API_KEY"]},
            streamable=True,
        )
    ],
)
```

The server's tools are `search_docs` and `read_doc` (free) and `get_markets`, `get_matched_events`, `get_fills`, `get_candles`, `get_resolutions` and `get_event_spread` (on the Builder or Pro plan). This package adds the quote, the bundles, the backtests and the live feed, and runs in your own process.

## Backtest across venues, in five minutes

When two venues list the same event and their markets resolve alike, a Yes on one and a No on the other pay one dollar together. `skewtape_backtest_across_venues` measures how far those two prices stray from one dollar, hour by hour, before and after each venue's taker fee.

On the sample of 7 Dec 2026: 61 links across venues, 844 hours, and a median gap of 1.00¢ before fees and 0.75¢ after.

It reads one static, dated sample of one past week. No key, no account, no live prices.

```text
skewtape sample 2026-12-07 (static, dated): 2026-11-30 to 2026-12-07
matched events read: 261; resolving alike: 238
links resolving alike with common hours: 61; hours: 844 (605 with a carried price)
across 59 links with every fee known: median gap 0.0100 before fees, 0.0075 after (2 links with a fee unknown, left out)
```

The tool needs no model key to run:

```bash
pip install crewai-skewtape
python -c "from crewai_skewtape import SkewtapeBacktestTool; print(SkewtapeBacktestTool().run())"
```

The first call downloads the sample (8 MB) once, checks its sha256 and each file's checksum, and reads it. The second call reads the saved copy, kept in `~/.cache/crewai-skewtape` (under `$XDG_CACHE_HOME` when that is set), after checking that it is still the one its zip held.

To read a sample you unzipped yourself, of any date, download it and point the tool at the folder. This one is the newest sample, which needs no key:

```bash
curl -L -o sample.zip https://api.skewtape.com/sample/latest
unzip sample.zip
python -c "from crewai_skewtape import SkewtapeBacktestTool; print(SkewtapeBacktestTool(sample_dir='skewtape-sample-DATE').run())"
```

Use the folder name `unzip` made for `skewtape-sample-DATE`. It prints that sample's own date and figures, so they differ from the block above.

### What it measures

- **Link:** two members of one matched event, on different venues.
- **Gap:** one dollar less the cheaper of Yes on one and No on the other, in dollars per contract. The gap after fees adds each venue's taker fee, from the sample's fee schedule.
- **Carried price:** in an hour with no trade, a token keeps its last close for up to 6 hours. The report counts those hours apart. `carry_hours=0` reads traded hours only.
- **A fee unknown** leaves that link's after-fee figures empty. It is never counted as zero.

It is notebook 01 of the skewtape sample, as a function. The code is `src/crewai_skewtape/backtest.py`, the same as in [langchain-skewtape](https://github.com/skewtape/langchain-skewtape).

## Limits

- **Your plan decides** what the data tools read; the free sample backtest needs none. Live data is billed by plan: see [skewtape.com](https://skewtape.com).
- **Bounded calls.** A list returns 100 rows at most, the feed listens 60 seconds at most, and a backtest takes 50 trades at most.
- **The quote reads order books now,** from your machine, so it changes from one call to the next. It places nothing.
- **The sample is one week.** Seven days and about 260 matched events, hourly candles, fees from the schedule rather than each fill: too short to draw a rule about the market from.
- **The sample's date is pinned.** The code pins the sample of 2026-12-07 and its sha256, and that sample is kept for good. Other dates stay unless withdrawn: when one is gone, `fetch_sample` says so, and `newest_sample_date()` tells you the newest. Pass a date and its sha256 to use another.
- **Licence of the data.** The code is MIT. The data keeps its own licence: the sample's is personal and research use, and ships in the zip as `LICENSE.md`, with `ATTRIBUTION.md`.

## Tests

```bash
pip install -e . pytest
pytest                 # unit tests, no network: every tool on a fake transport, and a real crew on a scripted model
pytest -m network      # the pinned sample, and the live API when SKEWTAPE_API_KEY is set
```

The network tests read the pinned sample once (8 MB) from `api.skewtape.com/sample/{date}`, and need no key. The live API tests run only with `SKEWTAPE_API_KEY` set. CI runs the network tests on every push to main and every pull request.

**The live run, with your own key:**

```bash
SKEWTAPE_API_KEY=... pytest -m network tests/integration_tests/test_api_live.py
```

It reads each data tool once on the live API and accepts a plan refusal as a correct answer. Two calls are left out unless asked for by name, since each reaches beyond skewtape's API: `SKEWTAPE_LIVE_QUOTE=1` adds a quote (it reads the venues' order books from your machine), and `SKEWTAPE_LIVE_DOWNLOAD_LINK=1` adds a download link (it is logged against your account).

**Recording the answers above:** `SKEWTAPE_API_KEY=... python scripts/record_answers.py` prints the block between the markers, dated; `--write` puts it in this file, and `--quote` adds a quote.

## About

[skewtape](https://skewtape.com) is one API, one MCP server and one schema across the prediction-market venues. This package is built on its [Python SDK](https://pypi.org/project/skewtape/) (`skewtape`, installed with it), and keeps the CrewAI glue and the cross-venue backtest. Its tools, names, caps and answers are the same as [langchain-skewtape](https://github.com/skewtape/langchain-skewtape)'s. A release is a tag: see [RELEASING.md](RELEASING.md). This package is not endorsed by CrewAI.
