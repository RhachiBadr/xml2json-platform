"""Utilitaires de traitement sécurisé des fichiers importés."""
import re
from pathlib import Path
import tempfile
from typing import BinaryIO

from fastapi import UploadFile
from pydantic import ValidationError

from xml2json.core.exceptions import (
    InputTooLargeError,
    InvalidRequestError,
    InvalidSchemaError,
)
from xml2json.core.options import ConversionOptions
from xml2json.services.conversion_service import SchemaSource

_SCHEMA_KINDS = {".xsd": "xsd", ".dtd": "dtd"}


def read_limited(upload: UploadFile, max_bytes: int) -> bytes:
    """Lit au plus max_bytes octets ; lève une erreur si le fichier est plus gros.

    On lit max_bytes + 1 : recevoir un octet de trop suffit pour savoir que
    la limite est dépassée, sans jamais charger le fichier entier en mémoire.
    """
    data = upload.file.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise InputTooLargeError(
            "Le fichier dépasse la taille maximale autorisée.",
            details={"max_bytes": max_bytes},
        )
    return data


def schema_from_upload(upload: UploadFile, max_bytes: int) -> SchemaSource:
    suffix = Path(upload.filename or "").suffix.lower()
    kind = _SCHEMA_KINDS.get(suffix)
    if kind is None:
        raise InvalidSchemaError(
            "Le fichier de schéma doit avoir l'extension .xsd ou .dtd.",
            details={"allowed_extensions": sorted(_SCHEMA_KINDS)},
        )
    return SchemaSource(kind=kind, content=read_limited(upload, max_bytes))


def parse_options(raw: str | None) -> ConversionOptions:
    if not raw:
        return ConversionOptions()
    try:
        return ConversionOptions.model_validate_json(raw)
    except ValidationError as exc:
        problems = [{"loc": list(e["loc"]), "msg": e["msg"]} for e in exc.errors()]
        raise InvalidRequestError(
            "Les options de conversion sont invalides.",
            details={"errors": problems},
        ) from exc


def download_filename(original: str | None) -> str:
    """Nom du fichier .json proposé au téléchargement, nettoyé.

    Le nom envoyé par le client est une donnée non fiable : on ne garde que
    des caractères sûrs pour éviter l'injection dans l'en-tête HTTP.
    """
    stem = Path(original or "").stem
    safe = re.sub(r"[^A-Za-z0-9._-]", "_", stem)[:100].strip(".")
    return f"{safe or 'result'}.json"

def copy_limited(upload: UploadFile, max_bytes: int) -> BinaryIO:
    """Copie le fichier reçu dans un fichier temporaire dont on est propriétaire.

    Le plafond est vérifié pendant la copie, indépendamment de l'en-tête
    Content-Length. Le fichier temporaire est supprimé à sa fermeture.
    """
    tmp = tempfile.TemporaryFile()
    copied = 0
    try:
        while chunk := upload.file.read(1024 * 1024):
            copied += len(chunk)
            if copied > max_bytes:
                raise InputTooLargeError(
                    "Le fichier dépasse la taille maximale autorisée.",
                    details={"max_bytes": max_bytes},
                )
            tmp.write(chunk)
    except BaseException:
        tmp.close()
        raise
    tmp.seek(0)
    return tmp

