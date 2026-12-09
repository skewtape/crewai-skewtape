"""What every API tool shares: the client on the user's own key, errors an agent can act on, JSON output and
the cap on how many rows one call returns. The same as langchain-skewtape's (skewtape/langchain-skewtape,
src/langchain_skewtape/api.py, MIT), with CrewAI's BaseTool and ToolFailure in place of LangChain's.

Made with skewtape (https://skewtape.com): prediction-market data for builders.
"""

from __future__ import annotations

import asyncio
import dataclasses
import datetime as dt
import enum
import json
from collections.abc import Callable, Iterable
from fractions import Fraction
from typing import Any

from crewai.tools import BaseTool, EnvVar, ToolFailure, ToolFailureReason
from crewai.types.callback import SerializableCallable
from pydantic import ConfigDict, Field, SecretStr, ValidationError
from skewtape import (
    AuthenticationError,
    BacktestError,
    BlockedError,
    ConfigurationError,
    ForbiddenPlanError,
    InvalidQuoteInputError,
    InvalidRequestError,
    NotFoundError,
    QuotaExceededError,
    QuoteError,
    RateLimitError,
    RuleMismatchError,
    ServerError,
    Skewtape,
    SkewtapeError,
    VenueUnreachableError,
)

# Rows one call returns unless asked, and the most it ever returns: an agent narrows its filters instead of
# paging the whole API.
DEFAULT_LIMIT = 20
MAX_LIMIT = 100


def error_text(exc: BaseException) -> str:
    """One sentence an agent can act on, starting with "error <code>:", never a stack trace."""
    message = getattr(exc, "message", None) or str(exc)
    if isinstance(exc, ForbiddenPlanError):
        text = f"error plan_required: this needs the {exc.plan or 'a higher'} plan ({message})"
        return text + (f"; upgrade at {exc.upgrade_url}" if exc.upgrade_url else "")
    if isinstance(exc, BlockedError):
        reason = exc.block_reason_code or "blocked"
        return f"error blocked: skewtape does not serve this data here ({reason}): {message}"
    if isinstance(exc, AuthenticationError):
        return f"error unauthorized: the API key was refused ({message}); check SKEWTAPE_API_KEY"
    if isinstance(exc, ConfigurationError) and message.startswith("no API key"):
        return "error unauthorized: no API key; set SKEWTAPE_API_KEY or pass api_key"
    if isinstance(exc, QuotaExceededError):
        text = "error quota_exceeded: the plan's monthly quota is used up"
        text += f" until {exc.resets_at}" if exc.resets_at else ""
        return text + (f"; upgrade at {exc.upgrade_url}" if exc.upgrade_url else "")
    if isinstance(exc, RateLimitError):
        wait = exc.retry_after if exc.retry_after is not None else 1
        return f"error rate_limited: too many requests; retry after {wait:g} s"
    if isinstance(exc, NotFoundError):
        return f"error not_found: {message}"
    if isinstance(exc, RuleMismatchError):
        return f"error rule_mismatch: {message}; pass allow_rule_mismatch=true to quote anyway"
    if isinstance(exc, VenueUnreachableError):
        return f"error venue_unreachable: {message}"
    if isinstance(exc, (InvalidRequestError, InvalidQuoteInputError, ConfigurationError, ValueError)):
        return f"error invalid_input: {message}"
    if isinstance(exc, BacktestError):
        return f"error backtest_error ({exc.code or 'backtest'}): {message}"
    if isinstance(exc, ServerError):
        request = f" (request {exc.request_id})" if exc.request_id else ""
        return f"error server_error: skewtape could not answer{request}; try again later"
    if isinstance(exc, QuoteError):
        return f"error quote_error: {message}"
    if isinstance(exc, SkewtapeError):
        return f"error {exc.code or 'skewtape_error'}: {message}"
    return f"error: {type(exc).__name__}: {message}"


def validation_text(exc: ValidationError) -> str:
    """A tool's input that does not fit its schema, as one line."""
    parts = [f"{'.'.join(str(p) for p in e['loc']) or 'input'}: {e['msg']}" for e in exc.errors()]
    return "error invalid_input: " + "; ".join(parts)


def plain(value: Any) -> Any:
    """A JSON-ready copy of an SDK value: its models' to_dict, dataclasses, times and fractions."""
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, enum.Enum):
        return plain(value.value)
    if isinstance(value, (dt.datetime, dt.date)):
        return value.isoformat()
    if isinstance(value, Fraction):
        return str(value)
    to_dict = getattr(value, "to_dict", None)
    if callable(to_dict):
        return plain(to_dict())
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return {f.name: plain(getattr(value, f.name)) for f in dataclasses.fields(value)}
    if isinstance(value, dict):
        return {str(k): plain(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [plain(v) for v in value]
    return str(value)


def as_json(value: Any) -> str:
    return json.dumps(plain(value), separators=(",", ":"), ensure_ascii=False)


def capped(limit: int | None) -> int:
    """The rows a call returns: the default when none is given, never above MAX_LIMIT."""
    if limit is None:
        return DEFAULT_LIMIT
    return max(1, min(int(limit), MAX_LIMIT))


def page(fetch: Callable[[int], Iterable[Any]], limit: int | None) -> str:
    """At most limit rows, as {"count", "more", "items"}. One row more is asked for, so "more" says whether
    the filters left rows out: the agent narrows them rather than paging on."""
    n = capped(limit)
    rows = list(fetch(n + 1))
    return as_json({"count": min(len(rows), n), "more": len(rows) > n, "items": rows[:n]})


# Errors an agent may reasonably try again: a rate limit, a server fault, a venue that did not answer.
_RETRYABLE = (RateLimitError, ServerError, VenueUnreachableError)


def failure(exc: BaseException) -> ToolFailure:
    """An exception as the tool's answer: CrewAI's ToolFailure, whose message is the same one line a LangChain
    tool gives ("error <code>: ..."). The code is left out of the failure's own `code` on purpose: CrewAI
    appends it to the message it shows the agent, which would say it twice."""
    line = error_text(exc)
    details: dict[str, Any] = {"line": line}
    for field in ("code", "request_id", "docs_url"):
        value = getattr(exc, field, None)
        if value:
            details[field] = value
    return ToolFailure(
        message=line,
        reason=ToolFailureReason.TOOL_REPORTED,
        retryable=isinstance(exc, _RETRYABLE),
        details=details,
    )


def cache_answer(_args: Any = None, result: Any = None) -> bool:
    """Cache an answer for the rest of a crew run, but never a failure: a rate limit or a server fault must be
    asked again, not remembered."""
    if isinstance(result, ToolFailure):
        return False
    return not (isinstance(result, str) and result.startswith("error"))


def never_cache(_args: Any = None, _result: Any = None) -> bool:
    """Never cache. Used only where CrewAI has no function of its own for it."""
    return False


def find_never_cache() -> Callable[..., bool]:
    """CrewAI's own never-cache function when it has one, since a checkpoint restore knows it by name; else ours.

    It is a private name there (and absent before crewai 1.15.33), so it is looked up here and not imported at the
    top of the module: a release that renames it must not break `import crewai_skewtape`."""
    try:
        from crewai.tools.base_tool import _never_cache_function
    except ImportError:
        return never_cache
    return _never_cache_function


NEVER_CACHE = find_never_cache()


class AnswerTool(BaseTool):
    """A tool whose every failure is its answer: a ToolFailure whose message is "error <code>: ...", never an
    exception and never a stack trace. A subclass defines call(...), taking its schema's fields."""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    def run(self, *args: Any, **kwargs: Any) -> Any:
        # A call that does not fit the tool's schema is answered in the same form as every other error, for a
        # direct caller. (Through an agent, CrewAI checks the arguments first and says so itself.)
        if not args:
            try:
                self.args_schema.model_validate(kwargs)
            except ValidationError as exc:
                return ToolFailure(
                    message=validation_text(exc),
                    reason=ToolFailureReason.INVALID_INPUT,
                    details={"line": validation_text(exc)},
                )
        return super().run(*args, **kwargs)

    def _run(self, **kwargs: Any) -> Any:
        # Each tool's own call(...) takes its schema's fields; it is looked up here, not declared on this class,
        # so each tool keeps its own signature.
        call: Callable[..., str] = getattr(self, "call")  # noqa: B009
        try:
            return call(**kwargs)
        except Exception as exc:  # noqa: BLE001 - every failure is the agent's answer, never a stack trace
            return failure(exc)

    async def _arun(self, **kwargs: Any) -> Any:
        # The SDK is synchronous: the call runs in a thread, off the agent's event loop.
        return await asyncio.to_thread(self._run, **kwargs)


class SkewtapeApiTool(AnswerTool):
    """A tool that reads skewtape's API with the user's own key: api_key, a client, or SKEWTAPE_API_KEY.

    The key is held out of the tool's dump, repr and traces.
    """

    api_key: SecretStr | None = Field(default=None, exclude=True, repr=False)
    client: Any = Field(default=None, exclude=True, repr=False)
    env_vars: list[EnvVar] = Field(
        default_factory=lambda: [
            EnvVar(
                name="SKEWTAPE_API_KEY",
                description="Your skewtape API key (docs.skewtape.com/keys); or pass api_key.",
                required=False,
            )
        ]
    )
    cache_function: SerializableCallable = Field(default=cache_answer)

    def sk(self) -> Skewtape:
        """The client, built on first use from api_key or SKEWTAPE_API_KEY."""
        if self.client is None:
            self.client = Skewtape(api_key=self.api_key.get_secret_value() if self.api_key else None)
        return self.client


class UncachedSkewtapeApiTool(SkewtapeApiTool):
    """A tool whose answer moves (a quote, the feed): CrewAI must not reuse it for the same arguments."""

    cache_function: SerializableCallable = Field(default=NEVER_CACHE)
