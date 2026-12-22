"""Run one crew on a live model with the README's selection of tools, to see that the model accepts their schemas.

    pip install -e . "crewai[anthropic]"
    MODEL=anthropic/claude-sonnet-5-5 python scripts/live_check.py

Made with skewtape (https://skewtape.com). The model is MODEL, which CrewAI reads from the environment (the one
above when it is not set). It needs SKEWTAPE_API_KEY, and ANTHROPIC_API_KEY for a Claude model, and spends a few
model calls. The agent gets the 8 tools of the README's crew: Claude caps the total size of strict tool schemas.
The run prints each tool call with its arguments, then the agent's answer.
"""

from __future__ import annotations

import os
import sys

from crewai import Agent, Crew, Task

from crewai_skewtape import SkewtapeToolkit

SELECTION = (
    "skewtape_venues",
    "skewtape_search_markets",
    "skewtape_get_market",
    "skewtape_matched_events",
    "skewtape_get_matched_event",
    "skewtape_fills",
    "skewtape_candles",
    "skewtape_resolutions",
)


def main() -> int:
    model = os.environ.setdefault("MODEL", "anthropic/claude-sonnet-5-5")
    needed = ["SKEWTAPE_API_KEY"] + (["ANTHROPIC_API_KEY"] if model.startswith("anthropic/") else [])
    missing = [name for name in needed if not os.environ.get(name)]
    if missing:
        print(f"not set: {', '.join(missing)}", file=sys.stderr)
        return 2
    toolkit = SkewtapeToolkit()
    try:
        agent = Agent(
            role="Market data analyst",
            goal="Answer from skewtape's tools, and say which calls failed.",
            backstory="You read prediction-market data before you answer.",
            tools=[t for t in toolkit.get_tools() if t.name in SELECTION],
            max_iter=10,
            verbose=True,
        )
        task = Task(
            description=(
                "Make these three calls, filtering by nothing else: list the venues; search 2 open markets on "
                "polymarket; list 2 matched events whose markets resolve alike. Then report the venue ids, the "
                "market ids and the event ids, and every call that answered an error."
            ),
            expected_output="The ids, and the errors if any.",
            agent=agent,
        )
        print(Crew(agents=[agent], tasks=[task], verbose=True).kickoff())
    finally:
        toolkit.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
