"""The cards an Agent answer is made of: the only shapes the engine may return and the
panel may render. Strict models: an unknown type, an extra field or a wrong value type
is rejected, so a model's answer that strays from the schema becomes an error card
instead of reaching the screen."""
from __future__ import annotations

from typing import Annotated, Literal, Optional, Union

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)


class TextCard(_Strict):
    type: Literal["text"] = "text"
    text: str = Field(min_length=1, max_length=4000)


class ListCard(_Strict):
    type: Literal["list"] = "list"
    title: str = Field(min_length=1, max_length=200)
    items: list[Annotated[str, Field(min_length=1, max_length=600)]] = Field(min_length=1, max_length=12)


class DraftCard(_Strict):
    type: Literal["draft"] = "draft"
    title: str = Field(min_length=1, max_length=200)
    body: str = Field(min_length=1, max_length=4000)
    copy_key: Literal["headline", "primary", "cta", "script", "caption"]


class ErrorCard(_Strict):
    type: Literal["error"] = "error"
    code: str = Field(min_length=1, max_length=64, pattern=r"^[a-z0-9_]+$")
    fix_view: Optional[str] = Field(default=None, max_length=40, pattern=r"^[a-z0-9-]+$")


Card = Annotated[Union[TextCard, ListCard, DraftCard, ErrorCard], Field(discriminator="type")]


class Answer(_Strict):
    """What the model is asked to return: one to six cards."""
    cards: list[Card] = Field(min_length=1, max_length=6)


CARD_SCHEMA: dict = TypeAdapter(Card).json_schema()
CARDS_SCHEMA: dict = Answer.model_json_schema()
