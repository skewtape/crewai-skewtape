"""Made with skewtape (https://skewtape.com). The types of the tools' optional inputs.

CrewAI sends each tool's schema in strict form: every property is required, and Anthropic refuses a request with
more than 16 parameters of a union type (a nullable one is a union). So an optional input has one type in the
schema, and an empty value of that type, "" or [], means "not given". In Python the types and the None defaults are
what they were: leaving an argument out, or passing None or a real value, does what it did.
"""

from __future__ import annotations

import datetime as dt
from typing import Annotated, Any, Literal

from pydantic import BeforeValidator, Field, WithJsonSchema
from pydantic.json_schema import SkipJsonSchema


def _blank(value: Any) -> Any:
    return None if isinstance(value, str) and not value.strip() else value


def _empty(value: Any) -> Any:
    return None if value == [] else _blank(value)


BLANK = BeforeValidator(_blank)
EMPTY = BeforeValidator(_empty)
STRING = WithJsonSchema({"type": "string"})


def _one_of(*values: str) -> WithJsonSchema:
    return WithJsonSchema({"type": "string", "enum": ["", *values]})


Text = Annotated[str | None, BLANK, STRING]
When = Annotated[dt.datetime | None, BLANK, STRING]  # no date-time format: strict mode could not send ""
Number = Annotated[float | None, BLANK, STRING]
Count = Annotated[int | None, BLANK, STRING]
Amount = Annotated[float | str | None, BLANK, STRING]
Size = Annotated[float | str, STRING]
Flag = Annotated[bool | None, BLANK, _one_of("true", "false")]
Order = Annotated[Literal["asc", "desc"] | None, BLANK, _one_of("asc", "desc")]
MarketSort = Annotated[
    Literal["venue", "close_at", "updated_at", "first_seen_at"] | None,
    BLANK,
    _one_of("venue", "close_at", "updated_at", "first_seen_at"),
]
EventSort = Annotated[Literal["event_id", "published_at"] | None, BLANK, _one_of("event_id", "published_at")]
ResolutionSort = Annotated[Literal["venue", "resolved_at"] | None, BLANK, _one_of("venue", "resolved_at")]

Statuses = Annotated[list[Literal["open", "closed", "resolved", "voided"]] | SkipJsonSchema[None], EMPTY]
Texts = Annotated[list[str] | SkipJsonSchema[None], EMPTY]
# A bound goes on the list itself: outside the validator it would be checked on the None that [] becomes.
STRINGS = WithJsonSchema({"type": "array", "items": {"type": "string"}})
Categories = Annotated[Annotated[list[str], Field(max_length=20)] | None, EMPTY, STRINGS]
MarketIds = Annotated[Annotated[list[str], Field(max_length=100)] | None, EMPTY, STRINGS]
