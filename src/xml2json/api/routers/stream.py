import json
from itertools import chain
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, UploadFile
from fastapi.responses import StreamingResponse

from xml2json.api.dependencies import get_app_settings, get_service
from xml2json.api.errors import error_body
from xml2json.api.uploads import copy_limited, parse_options
from xml2json.config import Settings
from xml2json.core.exceptions import XmlJsonError
from xml2json.services.conversion_service import ConversionService

ENDPOINT = "/api/v1/convert/stream"

router = APIRouter(tags=["streaming"])

ServiceDep = Annotated[ConversionService, Depends(get_service)]
SettingsDep = Annotated[Settings, Depends(get_app_settings)]

_EMPTY = object()


_CHUNK_CHARS = 64 * 1024


def _ndjson_chunks(first, records, stream):
    """Regroupe les lignes NDJSON en blocs d'environ 64 Ko.

    Starlette exécute chaque pas d'un générateur synchrone dans un thread :
    produire une ligne par pas coûte un aller-retour entre threads par
    enregistrement, ce qui domine le temps total.
    """
    encoder = json.JSONEncoder(ensure_ascii=False)
    buffer: list[str] = []
    size = 0
    pending = [] if first is _EMPTY else [first]
    try:
        try:
            for record in chain(pending, records):
                line = encoder.encode(record) + "\n"
                buffer.append(line)
                size += len(line)
                if size >= _CHUNK_CHARS:
                    yield "".join(buffer)
                    buffer.clear()
                    size = 0
        except XmlJsonError as exc:
            buffer.append(
                encoder.encode(error_body(exc.code, exc.message, exc.details)) + "\n"
            )
        if buffer:
            yield "".join(buffer)
    finally:
        stream.close()

@router.post(ENDPOINT, summary="Convertir un gros fichier XML en flux NDJSON")
def convert_stream(
    service: ServiceDep,
    settings: SettingsDep,
    file: Annotated[UploadFile, File(description="Document XML volumineux.")],
    record_tag: Annotated[
        str,
        Form(min_length=1, description="Nom de l'élément qui représente un enregistrement."),
    ],
    options: Annotated[
        str | None, Form(description="Options de conversion, au format JSON.")
    ] = None,
):
    opts = parse_options(options)
    stream = copy_limited(file, settings.max_stream_bytes)
    try:
        records = service.stream_records(stream, record_tag, opts)
        # Amorçage : les erreurs précoces deviennent de vraies réponses HTTP 4xx.
        first = next(records, _EMPTY)
    except BaseException:
        stream.close()
        raise
    return StreamingResponse(
        _ndjson_chunks(first, records, stream),
        media_type="application/x-ndjson",
    )