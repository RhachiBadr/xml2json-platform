import json
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, UploadFile
from fastapi.responses import Response

from xml2json.api.dependencies import get_app_settings, get_service
from xml2json.api.uploads import (
    download_filename,
    parse_options,
    read_limited,
    schema_from_upload,
)
from xml2json.config import Settings
from xml2json.core.validation import ValidationReport
from xml2json.services.conversion_service import ConversionResult, ConversionService

router = APIRouter(prefix="/api/v1", tags=["files"])

ServiceDep = Annotated[ConversionService, Depends(get_service)]
SettingsDep = Annotated[Settings, Depends(get_app_settings)]


@router.post(
    "/convert/file",
    response_model=ConversionResult,
    summary="Convertir un fichier XML en JSON",
)
def convert_file(
    service: ServiceDep,
    settings: SettingsDep,
    file: Annotated[UploadFile, File(description="Document XML.")],
    schema_file: Annotated[
        UploadFile | None, File(description="Schéma optionnel (.xsd ou .dtd).")
    ] = None,
    options: Annotated[
        str | None, Form(description="Options de conversion, au format JSON.")
    ] = None,
    strict: Annotated[bool, Form(description="Refuser un document invalide.")] = False,
    download: bool = False,
):
    xml = read_limited(file, settings.max_xml_bytes)
    schema = None
    if schema_file is not None and schema_file.filename:
        schema = schema_from_upload(schema_file, settings.max_schema_bytes)

    result = service.convert(
        xml, schema=schema, options=parse_options(options), strict=strict
    )

    if download:
        payload = json.dumps(result.data, ensure_ascii=False, indent=2).encode("utf-8")
        name = download_filename(file.filename)
        return Response(
            content=payload,
            media_type="application/json",
            headers={"Content-Disposition": f'attachment; filename="{name}"'},
        )
    return result


@router.post(
    "/validate/file",
    response_model=ValidationReport,
    summary="Valider un fichier XML (XSD ou DTD)",
)
def validate_file(
    service: ServiceDep,
    settings: SettingsDep,
    file: Annotated[UploadFile, File(description="Document XML.")],
    schema_file: Annotated[UploadFile, File(description="Schéma (.xsd ou .dtd).")],
):
    xml = read_limited(file, settings.max_xml_bytes)
    schema = schema_from_upload(schema_file, settings.max_schema_bytes)
    return service.validate(xml, schema)