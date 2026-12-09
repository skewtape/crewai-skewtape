"""Made with skewtape (https://skewtape.com). What an agent reads from a tool, for the tests."""

from typing import Any

from crewai.tools import BaseTool, ToolFailure


def ask(tool: BaseTool, args: dict[str, Any] | None = None) -> str:
    """The tool's answer as text: a result as it is, a failure as its one line."""
    result = tool.run(**(args or {}))
    return result.message if isinstance(result, ToolFailure) else result


def failure(tool: BaseTool, args: dict[str, Any] | None = None) -> ToolFailure:
    """The tool's answer, which must be a failure."""
    result = tool.run(**(args or {}))
    assert isinstance(result, ToolFailure), result
    return result
