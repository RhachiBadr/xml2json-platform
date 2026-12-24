"""Modèles de données du client (indépendants du code serveur)."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal


@dataclass(frozen=True)
class Schema:
    """Un schéma de validation, XSD ou DTD."""

    kind: Literal["xsd", "dtd"]
    content: str

    @classmethod
    def xsd(cls, content: str) -> "Schema":
        return cls("xsd", content)

    @classmethod
    def dtd(cls, content: str) -> "Schema":
        return cls("dtd", content)

    @classmethod
    def from_file(cls, path: str | Path) -> "Schema":
        path = Path(path)
        kind = {".xsd": "xsd", ".dtd": "dtd"}.get(path.suffix.lower())
        if kind is None:
            raise ValueError("Le schéma doit avoir l'extension .xsd ou .dtd.")
        return cls(kind, path.read_text(encoding="utf-8"))

    def to_payload(self) -> dict[str, str]:
        return {"kind": self.kind, "content": self.content}


@dataclass(frozen=True)
class ValidationIssue:
    severity: str
    message: str
    line: int = 0
    column: int = 0
    path: str | None = None

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> "ValidationIssue":
        return cls(
            severity=raw["severity"],
            message=raw["message"],
            line=raw.get("line", 0),
            column=raw.get("column", 0),
            path=raw.get("path"),
        )


@dataclass(frozen=True)
class ValidationReport:
    is_valid: bool
    issues: tuple[ValidationIssue, ...] = ()
    truncated: bool = False

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> "ValidationReport":
        return cls(
            is_valid=raw["is_valid"],
            issues=tuple(ValidationIssue.from_dict(i) for i in raw.get("issues", [])),
            truncated=raw.get("truncated", False),
        )


@dataclass(frozen=True)
class ConversionResponse:
    data: dict[str, Any]
    validation: ValidationReport | None
    duration_ms: float
    input_bytes: int

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> "ConversionResponse":
        validation = raw.get("validation")
        return cls(
            data=raw["data"],
            validation=ValidationReport.from_dict(validation) if validation else None,
            duration_ms=raw["duration_ms"],
            input_bytes=raw["input_bytes"],
        )