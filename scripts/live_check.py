"""Run one crew on a live model with the full toolkit, to see that the model accepts the tools' schemas.

    pip install -e . "crewai[anthropic]"
    MODEL=anthropic/claude-sonnet-5-5 python scripts/live_check.py

Made with skewtape (https://skewtape.com). It needs SKEWTAPE_API_KEY and ANTHROPIC_API_KEY in the environment and
spends a few model calls. The agent gets all 15 tools, the download link among them, and is not asked for a link.
The run prints each tool call with its arguments, then the agent's answer.
"""

from __future__ import annotations

import os
import sys

from crewai import Agent, Crew, Task

from crewai_skewtape import SkewtapeToolkit


def main() -> int:
    missing = [name for name in ("SKEWTAPE_API_KEY", "ANTHROPIC_API_KEY") if not os.environ.get(name)]
    if missing:
        print(f"not set: {', '.join(missing)}", file=sys.stderr)
        return 2
    toolkit = SkewtapeToolkit(allow_download_links=True)
    try:
        agent = Agent(
            role="Market data analyst",
            goal="Answer from skewtape's tools, and say which calls failed.",
            backstory="You read prediction-market data and never ask for a download link.",
            tools=toolkit.get_tools(),
            llm=os.environ.get("MODEL", "anthropic/claude-sonnet-5-5"),
            max_iter=10,
            verbose=True,
        )
        task = Task(
            description=(
                "Make these three calls, filtering by nothing else: list the venues; search 2 open markets on "
                "kalshi; list 2 matched events whose markets resolve alike. Then report the venue ids, the "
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
