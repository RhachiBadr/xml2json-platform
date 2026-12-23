"""Orchestration : validation optionnelle, puis conversion."""
from __future__ import annotations

import time

from collections.abc import Iterator
from typing import Any, BinaryIO, Literal

from pydantic import BaseModel, ConfigDict

from xml2json.core.converter import Converter
from xml2json.core.exceptions import SchemaValidationError
from xml2json.core.options import ConversionOptions
from xml2json.core.parser import SecureXmlParser
from xml2json.core.schema_validators import DtdValidator, XsdValidator
from xml2json.core.tree_converter import TreeConverter
from xml2json.core.validation import ValidationReport, Validator
from xml2json.core.streaming import StreamingConverter


class SchemaSource(BaseModel):
    """Un schéma fourni par l'appelant : XSD ou DTD, avec son contenu."""

    model_config = ConfigDict(frozen=True)

    kind: Literal["xsd", "dtd"]
    content: bytes | str


class ConversionResult(BaseModel):
    data: dict
    validation: ValidationReport | None = None
    duration_ms: float
    input_bytes: int


class ConversionService:
    def __init__(
        self,
        *,
        parser: SecureXmlParser | None = None,
        converter: Converter | None = None,
        stream_converter: StreamingConverter | None = None,
    ) -> None:
        self._parser = parser or SecureXmlParser()
        self._converter = converter or TreeConverter(self._parser)
        self._stream_converter = stream_converter or StreamingConverter()

    def stream_records(
        self,
        stream: BinaryIO,
        record_tag: str,
        options: ConversionOptions | None = None,
    ) -> Iterator[Any]:
        """Produit les enregistrements d'un gros document, un par un."""
        return self._stream_converter.iter_records(stream, record_tag, options)

    def validate(self, xml: bytes | str, schema: SchemaSource) -> ValidationReport:
        return self._build_validator(schema).validate(xml)

    def convert(
        self,
        xml: bytes | str,
        *,
        schema: SchemaSource | None = None,
        options: ConversionOptions | None = None,
        strict: bool = False,
    ) -> ConversionResult:
        started = time.perf_counter()

        report: ValidationReport | None = None
        if schema is not None:
            report = self.validate(xml, schema)
            if strict and not report.is_valid and not self._is_syntax_failure(report):
                raise SchemaValidationError(
                    f"Le document ne respecte pas le schéma ({len(report.issues)} problème(s)).",
                    details={"issues": [issue.model_dump() for issue in report.issues]},
                )

        # Un XML mal formé lève XmlSyntaxError ici, quel que soit le mode.
        data = self._converter.convert(xml, options)

        return ConversionResult(
            data=data,
            validation=report,
            duration_ms=(time.perf_counter() - started) * 1000,
            input_bytes=len(xml.encode("utf-8")) if isinstance(xml, str) else len(xml),
        )

    # --- interne --------------------------------------------------------

    def _build_validator(self, schema: SchemaSource) -> Validator:
        if schema.kind == "xsd":
            return XsdValidator(schema.content, parser=self._parser)
        return DtdValidator(schema.content, parser=self._parser)

    @staticmethod
    def _is_syntax_failure(report: ValidationReport) -> bool:
        return any(issue.severity == "fatal" for issue in report.issues)