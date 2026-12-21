from typing import Annotated

from fastapi import APIRouter, Depends

from xml2json.api.dependencies import get_service
from xml2json.api.schemas import ConvertRequest, SchemaIn, ValidateRequest
from xml2json.core.validation import ValidationReport
from xml2json.services.conversion_service import (
    ConversionResult,
    ConversionService,
    SchemaSource,
)

router = APIRouter(prefix="/api/v1", tags=["conversion"])

ServiceDep = Annotated[ConversionService, Depends(get_service)]


def _to_source(schema: SchemaIn | None) -> SchemaSource | None:
    if schema is None:
        return None
    return SchemaSource(kind=schema.kind, content=schema.content)


@router.post("/convert", response_model=ConversionResult, summary="Convertir du XML en JSON")
def convert(body: ConvertRequest, service: ServiceDep) -> ConversionResult:
    return service.convert(
        body.xml,
        schema=_to_source(body.schema_def),
        options=body.options,
        strict=body.strict,
    )


@router.post("/validate", response_model=ValidationReport, summary="Valider du XML (XSD ou DTD)")
def validate(body: ValidateRequest, service: ServiceDep) -> ValidationReport:
    return service.validate(body.xml, _to_source(body.schema_def))