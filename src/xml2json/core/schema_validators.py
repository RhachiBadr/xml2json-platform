"""Validateurs XSD et DTD basés sur lxml."""
from __future__ import annotations

import io
import re

from lxml import etree

from xml2json.core.exceptions import (
    InputTooLargeError,
    InvalidSchemaError,
    SecurityViolationError,
    XmlSyntaxError,
)
from xml2json.core.parser import SecureXmlParser
from xml2json.core.validation import (
    ValidationIssue,
    ValidationReport,
    Validator,
)

_XSD_NS = "http://www.w3.org/2001/XMLSchema"
_LOCATION_TAGS = {f"{{{_XSD_NS}}}{name}" for name in ("include", "import", "redefine", "override")}
_EXTERNAL_DTD_REF = re.compile(r"\b(SYSTEM|PUBLIC)\b")
_MAX_DTD_CHARS = 1_000_000


def _build_report(is_valid: bool, log, max_issues: int) -> ValidationReport:
    entries = list(log)
    issues = [
        ValidationIssue(
            severity=entry.level_name.lower() if entry.level_name else "error",
            message=entry.message,
            line=entry.line,
            column=entry.column,
            path=entry.path,
        )
        for entry in entries[:max_issues]
    ]
    return ValidationReport(
        is_valid=is_valid,
        issues=issues,
        truncated=len(entries) > max_issues,
    )


class XsdValidator(Validator):
    """Valide un document par rapport à un schéma XSD autonome."""

    def __init__(
        self,
        schema: bytes | str,
        *,
        parser: SecureXmlParser | None = None,
        max_issues: int = 100,
    ) -> None:
        self._parser = parser or SecureXmlParser()
        self._max_issues = max_issues

        try:
            schema_tree = self._parser.parse(schema)
        except XmlSyntaxError as exc:
            raise InvalidSchemaError(
                f"Le XSD n'est pas du XML bien formé : {exc.message}",
                details=exc.details,
            ) from exc

        self._reject_external_references(schema_tree)

        try:
            self._schema = etree.XMLSchema(schema_tree)
        except etree.XMLSchemaParseError as exc:
            raise InvalidSchemaError(
                "Le schéma XSD est invalide.",
                details={"errors": [e.message for e in exc.error_log]},
            ) from exc

    @staticmethod
    def _reject_external_references(tree: etree._ElementTree) -> None:
        for el in tree.iter():
            if el.tag in _LOCATION_TAGS and el.get("schemaLocation"):
                raise SecurityViolationError(
                    "Le XSD référence un fichier externe (schemaLocation), ce qui est interdit.",
                    details={"schemaLocation": el.get("schemaLocation")},
                )

    def validate(self, source: bytes | str) -> ValidationReport:
        try:
            tree = self._parser.parse(source)
        except XmlSyntaxError as exc:
            return ValidationReport.from_syntax_error(exc)

        is_valid = self._schema.validate(tree)
        return _build_report(is_valid, self._schema.error_log, self._max_issues)


class DtdValidator(Validator):
    """Valide un document par rapport à une DTD fournie séparément."""

    def __init__(
        self,
        dtd: bytes | str,
        *,
        parser: SecureXmlParser | None = None,
        max_issues: int = 100,
    ) -> None:
        self._parser = parser or SecureXmlParser()
        self._max_issues = max_issues

        try:
            text = dtd.decode("utf-8") if isinstance(dtd, bytes) else dtd
        except UnicodeDecodeError as exc:
            raise InvalidSchemaError("La DTD doit être encodée en UTF-8.") from exc

        if len(text) > _MAX_DTD_CHARS:
            raise InputTooLargeError("La DTD dépasse la taille maximale autorisée.")
        if _EXTERNAL_DTD_REF.search(text):
            raise SecurityViolationError(
                "La DTD référence une ressource externe (SYSTEM/PUBLIC), ce qui est interdit."
            )

        try:
            self._dtd = etree.DTD(io.StringIO(text))
        except etree.DTDParseError as exc:
            raise InvalidSchemaError(
                "La DTD est invalide.",
                details={"errors": [e.message for e in exc.error_log]},
            ) from exc

    def validate(self, source: bytes | str) -> ValidationReport:
        try:
            tree = self._parser.parse(source)
        except XmlSyntaxError as exc:
            return ValidationReport.from_syntax_error(exc)

        is_valid = self._dtd.validate(tree)
        return _build_report(is_valid, self._dtd.error_log, self._max_issues)