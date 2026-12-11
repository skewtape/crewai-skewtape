"""Made with skewtape (https://skewtape.com). The schemas as CrewAI sends them to Anthropic: strict, with every
property required, and refused with more than 16 union-typed parameters. And what a model that must fill every
property gets for the ones it leaves blank."""

from typing import Any

import pytest
from ask import ask
from crewai.utilities.agent_utils import convert_tools_to_openai_schema
from crewai.utilities.pydantic_schema_utils import sanitize_tool_params_for_anthropic_strict
from fake_api import FakeApi

from crewai_skewtape import SkewtapeToolkit


def strict_schemas() -> dict[str, dict[str, Any]]:
    """Each tool's input_schema, built by the two steps of CrewAI's Anthropic path."""
    tools = SkewtapeToolkit(client=FakeApi().client(), allow_download_links=True).get_tools()
    return {
        f["function"]["name"]: sanitize_tool_params_for_anthropic_strict(f["function"]["parameters"])
        for f in convert_tools_to_openai_schema(tools)[0]
    }


def union_typed(node: Any) -> int:
    """The parameters of a union type at any depth: anyOf, oneOf, or a list of types."""
    if isinstance(node, list):
        return sum(union_typed(item) for item in node)
    if not isinstance(node, dict):
        return 0
    here = "anyOf" in node or "oneOf" in node or isinstance(node.get("type"), list)
    return int(here) + sum(union_typed(value) for value in node.values())


def test_no_parameter_of_any_tool_is_union_typed():
    schemas = strict_schemas()
    assert len(schemas) == 15
    assert {name: union_typed(s) for name, s in schemas.items() if union_typed(s)} == {}


@pytest.mark.parametrize(
    ("name", "given", "path"),
    [
        ("skewtape_search_markets", {}, "/v1/markets"),
        ("skewtape_matched_events", {}, "/v1/matched_events"),
        ("skewtape_fills", {"since": "2026-11-01T00:00:00Z"}, "/v1/fills"),
        (
            "skewtape_candles",
            {"res": "1d", "since": "2026-11-01T00:00:00Z", "event_id": "e1"},
            "/v1/candles",
        ),
        ("skewtape_resolutions", {}, "/v1/resolutions"),
        ("skewtape_fees", {}, "/v1/fees"),
    ],
)
def test_blank_arguments_make_the_same_call_as_leaving_them_out(name, given, path):
    properties = strict_schemas()[name]["properties"]

    def asked(args: dict[str, Any]) -> dict[str, str]:
        api = FakeApi()
        tool = next(t for t in SkewtapeToolkit(client=api.client()).get_tools() if t.name == name)
        answer = ask(tool, args)
        assert not answer.startswith("error"), answer
        params = api.params(path)
        params.pop("to", None)  # "now" when no until is given, so it differs from one call to the next
        return params

    tool = next(t for t in SkewtapeToolkit().get_tools() if t.name == name)
    blank = {
        field: [] if properties[field]["type"] == "array" else ""
        for field, info in tool.args_schema.model_fields.items()
        if info.default is None and field not in given
    }
    assert blank, "the tool has optional arguments"
    assert asked({**given, **blank}) == asked(given)


def test_a_blank_or_a_value_is_read_as_what_it_says():
    tools = {t.name: t for t in SkewtapeToolkit(allow_download_links=True).get_tools()}
    events = tools["skewtape_matched_events"].args_schema
    given = events.model_validate({"resolution_equal": "true", "same_day": "false", "min_confidence": "0.8"})
    assert (given.resolution_equal, given.same_day, given.min_confidence) == (True, False, 0.8)
    blank = events.model_validate({"resolution_equal": "", "same_day": "", "min_confidence": "", "sort": ""})
    assert (blank.resolution_equal, blank.same_day, blank.min_confidence, blank.sort) == (None,) * 4
    # Python callers give what they gave before.
    assert events.model_validate({"resolution_equal": True, "min_confidence": 0.8}).min_confidence == 0.8
    assert events.model_validate({"venue": None}).venue is None
    quote = tools["skewtape_quote"].args_schema
    base = {"event_id": "e1", "outcome": "yes", "side": "buy"}
    assert quote.model_validate({**base, "size": 10}).size == 10
    assert quote.model_validate({**base, "size": "2.5"}).size == "2.5"
    trade = tools["skewtape_backtest"].args_schema.model_validate(
        {
            "trades": [
                {
                    "venue": "kalshi",
                    "market_id": "m",
                    "token_id": "t",
                    "side": "buy",
                    "ts": "2026-11-01T00:00:00Z",
                    "size": "2",
                    "size_raw": "",
                    "price": "",
                    "notional_raw": "",
                    "decimals": "",
                    "fee_category": "",
                }
            ],
            "as_of": "",
        }
    )
    assert trade.as_of is None
    assert trade.trades[0].model_dump(exclude_none=True, exclude_defaults=True).keys() == {
        "venue",
        "market_id",
        "token_id",
        "side",
        "ts",
        "size",
    }


@pytest.mark.parametrize(
    ("name", "args"),
    [
        ("skewtape_search_markets", {"q": "x" * 101}),
        ("skewtape_search_markets", {"category": ["c"] * 21}),
        ("skewtape_matched_events", {"min_confidence": "1.5"}),
        ("skewtape_resolutions", {"venue": "kalshi", "market_ids": ["m"] * 101}),
    ],
)
def test_the_bounds_hold_as_before(name, args):
    api = FakeApi()
    tool = next(t for t in SkewtapeToolkit(client=api.client()).get_tools() if t.name == name)
    assert ask(tool, args).startswith("error invalid_input")
    assert api.requests == []
