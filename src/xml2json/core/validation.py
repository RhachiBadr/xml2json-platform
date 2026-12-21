"""Modèles de rapport de validation et contrat des validateurs."""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Literal

from pydantic import BaseModel, ConfigDict

from xml2json.core.exceptions import XmlSyntaxError

Severity = Literal["warning", "error", "fatal"]


class ValidationIssue(BaseModel):
    model_config = ConfigDict(frozen=True)

    severity: Severity
    message: str
    line: int = 0
    column: int = 0
    path: str | None = None


class ValidationReport(BaseModel):
    model_config = ConfigDict(frozen=True)

    is_valid: bool
    issues: list[ValidationIssue] = []
    truncated: bool = False

    @classmethod
    def from_syntax_error(cls, exc: XmlSyntaxError) -> "ValidationReport":
        issue = ValidationIssue(
            severity="fatal",
            message=exc.message,
            line=exc.details.get("line", 0),
            column=exc.details.get("column", 0),
        )
        return cls(is_valid=False, issues=[issue])


class Validator(ABC):
    """Contrat commun : vérifier un document XML par rapport à un schéma."""

    @abstractmethod
    def validate(self, source: bytes | str) -> ValidationReport:
        ...