"""Options de conversion XML -> JSON (la « convention » du projet)."""
from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, ConfigDict, model_validator


class NamespaceMode(str, Enum):
    PREFIX = "prefix"   # {"ns:item": ...}
    URI = "uri"         # {"{http://exemple}item": ...}
    STRIP = "strip"     # {"item": ...} (risque de collisions)


class EmptyElementAs(str, Enum):
    NULL = "null"
    EMPTY_STRING = "empty_string"
    EMPTY_OBJECT = "empty_object"


class ConversionOptions(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    attr_prefix: str = "@"
    text_key: str = "#text"
    namespace_mode: NamespaceMode = NamespaceMode.PREFIX
    empty_as: EmptyElementAs = EmptyElementAs.NULL
    coerce_types: bool = False
    force_list: frozenset[str] = frozenset()

    @model_validator(mode="after")
    def _check_conventions(self) -> "ConversionOptions":
        if not self.attr_prefix:
            raise ValueError(
                "attr_prefix ne peut pas être vide : risque de collision "
                "entre attributs et éléments enfants"
            )
        if self.text_key.startswith(self.attr_prefix):
            raise ValueError("text_key ne doit pas commencer par attr_prefix")
        return self