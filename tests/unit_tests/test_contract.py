"""Made with skewtape (https://skewtape.com).

The contract with the other skewtape toolkits (langchain-skewtape 0.2.0, the Eliza plugin): the same 15 tool
names, row caps and inputs, so an agent moves between frameworks and finds the same tools. The expected values
are eng5's toolkit spec, copied here as data. Change them here only when that spec changes.
"""

import json

from crewai.tools import BaseTool
from crewai.utilities.string_utils import sanitize_tool_name

from crewai_skewtape import API_TOOLS, DEFAULT_LIMIT, MAX_LIMIT, SkewtapeToolkit

NAMES = [
    "skewtape_venues",
    "skewtape_search_markets",
    "skewtape_get_market",
    "skewtape_matched_events",
    "skewtape_get_matched_event",
    "skewtape_fills",
    "skewtape_candles",
    "skewtape_resolutions",
    "skewtape_fees",
    "skewtape_quote",
    "skewtape_list_bundles",
    "skewtape_download_url",
    "skewtape_backtest",
    "skewtape_watch_feed",
    "skewtape_backtest_across_venues",
]

# Each tool's required inputs and the inputs it may take, from the spec's table.
INPUTS = {
    "skewtape_venues": (set(), set()),
    "skewtape_search_markets": (
        set(),
        {
            "venue",
            "q",
            "status",
            "category",
            "venue_event_id",
            "close_after",
            "close_before",
            "sort",
            "order",
            "limit",
        },
    ),
    "skewtape_get_market": ({"venue", "market_id"}, set()),
    "skewtape_matched_events": (
        set(),
        {
            "min_confidence",
            "resolution_equal",
            "venue",
            "status",
            "matched_after_resolution",
            "sort",
            "order",
            "limit",
        }
        | {
            f"same_{w}"
            for w in (
                "subject",
                "measure",
                "comparator",
                "threshold",
                "day",
                "time",
                "source",
                "outcomes",
                "void_rules",
                "other_terms",
            )
        },
    ),
    "skewtape_get_matched_event": ({"event_id"}, set()),
    "skewtape_fills": ({"since"}, {"until", "venue", "market_id", "event_id", "leg", "limit"}),
    "skewtape_candles": ({"res", "since"}, {"until", "venue", "market_id", "event_id", "limit"}),
    "skewtape_resolutions": (
        set(),
        {
            "venue",
            "market_ids",
            "created_since",
            "resolved_after",
            "resolved_before",
            "sort",
            "order",
            "limit",
        },
    ),
    "skewtape_fees": (set(), {"venue", "limit"}),
    "skewtape_quote": ({"event_id", "outcome", "side", "size"}, {"allow_rule_mismatch"}),
    "skewtape_list_bundles": (set(), set()),
    "skewtape_download_url": ({"bundle", "path"}, set()),
    "skewtape_backtest": ({"trades"}, {"as_of", "history", "candle_res", "lookback_hours", "on_missing_fee"}),
    "skewtape_watch_feed": ({"topics"}, {"venues", "markets", "events", "seconds", "max_messages"}),
    "skewtape_backtest_across_venues": (set(), {"carry_hours"}),
}


def test_the_fifteen_names_are_the_toolkits_when_download_links_are_allowed():
    assert [t.name for t in SkewtapeToolkit(allow_download_links=True).get_tools()] == NAMES


def test_the_default_toolkit_leaves_the_download_link_tool_out_and_keeps_the_rest_in_order():
    names = [t.name for t in SkewtapeToolkit().get_tools()]
    assert names == [n for n in NAMES if n != "skewtape_download_url"]
    assert len(names) == 14


def test_a_name_survives_crewais_own_sanitising():
    assert all(sanitize_tool_name(n) == n for n in NAMES)


def test_each_tools_inputs_are_the_specs():
    for tool in SkewtapeToolkit(allow_download_links=True).get_tools():
        required, optional = INPUTS[tool.name]
        schema = tool.args_schema.model_json_schema()
        assert set(schema.get("required", [])) - {"limit"} == required, tool.name
        assert set(schema["properties"]) == required | optional, tool.name


def test_every_list_takes_a_limit_of_1_to_100_and_defaults_to_20():
    assert (DEFAULT_LIMIT, MAX_LIMIT) == (20, 100)
    lists = [t for t in API_TOOLS if "limit" in t.model_fields["args_schema"].default.model_fields]
    assert {t.model_fields["name"].default for t in lists} == {
        "skewtape_search_markets",
        "skewtape_matched_events",
        "skewtape_fills",
        "skewtape_candles",
        "skewtape_resolutions",
        "skewtape_fees",
    }
    for t in lists:
        field = t.model_fields["args_schema"].default.model_fields["limit"]
        assert field.default == 20
        assert [getattr(m, "ge", None) for m in field.metadata if hasattr(m, "ge")] == [1]
        assert [getattr(m, "le", None) for m in field.metadata if hasattr(m, "le")] == [100]


def test_the_feeds_bounds_are_the_specs():
    tools = {t.name: t for t in SkewtapeToolkit().get_tools()}
    props = tools["skewtape_watch_feed"].args_schema.model_json_schema()["properties"]
    assert (props["seconds"]["default"], props["seconds"]["maximum"]) == (10, 60)
    assert (props["max_messages"]["default"], props["max_messages"]["maximum"]) == (20, 100)


def test_the_key_is_in_no_dump_no_repr_and_no_trace():
    secret = "st_live_do_not_print_0123456789"
    for tool in SkewtapeToolkit(api_key=secret, allow_download_links=True).get_tools():
        assert secret not in repr(tool) and secret not in str(tool)
        assert secret not in json.dumps(tool.model_dump(mode="json"), default=str)
        assert secret not in tool.model_dump_json()
        assert "client" not in tool.model_dump() and "api_key" not in tool.model_dump()


def test_no_tool_places_signs_or_routes_an_order():
    for tool in SkewtapeToolkit(allow_download_links=True).get_tools():
        assert isinstance(tool, BaseTool)
        assert not any(w in tool.name for w in ("route", "order", "place", "sign", "trade_execution"))


def test_crewais_own_discovery_finds_the_fifteen_tools_and_nothing_else():
    """What `crewai tool publish` would list: every exported tool class, so no base class may be exported."""
    from pathlib import Path

    from crewai.utilities import project_utils

    found = project_utils.extract_available_exports(str(Path(__file__).parents[2] / "src"))
    classes = {e["name"] for e in found}
    assert classes == {type(t).__name__ for t in SkewtapeToolkit(allow_download_links=True).get_tools()}
    assert len(found) == 15
    metadata = project_utils.extract_tools_metadata(str(Path(__file__).parents[2] / "src"))
    assert sorted(m["humanized_name"] for m in metadata) == sorted(NAMES)
    assert all(m["description"] for m in metadata)
