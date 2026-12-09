"""Made with skewtape (https://skewtape.com).

CrewAI's own loop runs the tools: a real Agent, Task and Crew, with a scripted stand-in for the model, so the
tool schema, CrewAI's argument checks, its cache and its failure handling all act on them. The API behind is the
fake of the other tests. No network, no key, no model.
"""

import json
import os

import pytest
from fake_api import FakeApi
from pydantic import Field

os.environ.setdefault("CREWAI_DISABLE_TELEMETRY", "true")
os.environ.setdefault("OTEL_SDK_DISABLED", "true")

from crewai import Agent, Crew, Task
from crewai.llms.base_llm import BaseLLM

from crewai_skewtape import SkewtapeFeesTool, SkewtapeToolkit, SkewtapeVenuesTool


class ScriptedModel(BaseLLM):
    """A model that follows a script: each reply is the next entry, and what it was shown is kept."""

    script: list[str] = Field(default_factory=list)
    seen: list[str] = Field(default_factory=list)

    def call(
        self,
        messages,
        tools=None,
        callbacks=None,
        available_functions=None,
        from_task=None,
        from_agent=None,
        response_model=None,
    ):
        text = (
            messages if isinstance(messages, str) else "\n".join(str(m.get("content", "")) for m in messages)
        )
        self.seen.append(text)
        return self.script[min(len(self.seen), len(self.script)) - 1]

    def supports_function_calling(self) -> bool:
        return False


def act(tool: str, args: dict) -> str:
    return f"Thought: I need this.\nAction: {tool}\nAction Input: {json.dumps(args)}"


def final(text: str) -> str:
    return f"Thought: I now know the final answer\nFinal Answer: {text}"


def crew_with(
    script: list[str],
    tools: list,
) -> tuple[Crew, ScriptedModel]:
    scripted = ScriptedModel(model="scripted", script=script, seen=[])
    agent = Agent(
        role="Analyst",
        goal="Read skewtape.",
        backstory="Careful.",
        llm=scripted,
        tools=tools,
        allow_delegation=False,
        verbose=False,
        max_iter=6,
    )
    task = Task(description="Answer from skewtape.", expected_output="One sentence.", agent=agent)
    return Crew(agents=[agent], tasks=[task], verbose=False), scripted


def test_an_agent_calls_a_tool_and_reads_its_json():
    api = FakeApi()
    crew, scripted = crew_with(
        [act("skewtape_venues", {}), final("polymarket and kalshi")],
        SkewtapeToolkit(client=api.client()).get_tools(),
    )
    result = crew.kickoff()
    assert "polymarket and kalshi" in result.raw
    assert api.requests, "the tool asked the API"
    assert '"count"' in scripted.seen[-1] and "polymarket" in scripted.seen[-1], (
        "the agent was shown the JSON answer"
    )


def test_an_agent_is_shown_an_error_as_one_line():
    api = FakeApi(error="forbidden_plan")
    crew, scripted = crew_with(
        [
            act("skewtape_fills", {"since": "2026-11-01T00:00:00Z", "venue": "polymarket"}),
            final("it needs builder"),
        ],
        SkewtapeToolkit(client=api.client()).get_tools(),
    )
    crew.kickoff()
    assert "error plan_required: this needs the builder plan" in scripted.seen[-1]
    assert "Traceback" not in scripted.seen[-1]


def test_the_same_call_twice_in_one_run_asks_the_api_once():
    api = FakeApi()
    crew, _ = crew_with(
        [act("skewtape_fees", {"venue": "kalshi"}), act("skewtape_fees", {"venue": "kalshi"}), final("done")],
        [SkewtapeFeesTool(client=api.client())],
    )
    crew.kickoff()
    assert len([r for r in api.requests if r.url.path == "/v1/fees"]) == 1, "the answer was cached"


def test_a_failure_is_shown_whole_and_the_agent_is_told_to_change_its_input_not_to_repeat_it():
    api = FakeApi(error="rate_limited")
    crew, scripted = crew_with(
        [act("skewtape_venues", {}), act("skewtape_venues", {}), final("gave up")],
        [SkewtapeVenuesTool(client=api.client())],
    )
    crew.kickoff()
    assert "Observation: error rate_limited: too many requests; retry after 7 s" in scripted.seen[1]
    # CrewAI itself refuses the same input twice in a row: the failure is not served from the cache, and the
    # API is not asked again for it.
    assert "I tried reusing the same input" in scripted.seen[2]
    assert len([r for r in api.requests if r.url.path == "/v1/venues"]) == 1


def test_an_argument_outside_the_schema_is_refused_before_the_tool_runs():
    api = FakeApi()
    crew, scripted = crew_with(
        [act("skewtape_fees", {"limit": 5000}), final("refused")], [SkewtapeFeesTool(client=api.client())]
    )
    crew.kickoff()
    assert not [r for r in api.requests if r.url.path == "/v1/fees"], "the call never reached the API"
    assert "limit" in scripted.seen[-1]


@pytest.mark.parametrize("seconds", [1])
def test_the_feed_is_not_cached(seconds):
    from crewai_skewtape import SkewtapeWatchFeedTool

    assert SkewtapeWatchFeedTool(client=object()).cache_function({}, "{}") is False
