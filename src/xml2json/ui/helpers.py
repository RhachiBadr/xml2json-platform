"""Fonctions pures de l'interface (testables sans Streamlit)."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from xml2json.sdk import ValidationReport

PREVIEW_LIMIT_BYTES = 500_000


def build_options(
    *,
    attr_prefix: str,
    text_key: str,
    namespace_mode: str,
    empty_as: str,
    force_list_text: str,
) -> dict[str, Any]:
    """Construit le dictionnaire d'options envoyé à l'API."""
    force_list = sorted({name.strip() for name in force_list_text.split(",") if name.strip()})
    return {
        "attr_prefix": attr_prefix,
        "text_key": text_key,
        "namespace_mode": namespace_mode,
        "empty_as": empty_as,
        "force_list": force_list,
    }


def issues_to_rows(report: ValidationReport) -> list[dict[str, Any]]:
    """Transforme un rapport de validation en lignes de tableau."""
    return [
        {
            "gravité": issue.severity,
            "ligne": issue.line,
            "colonne": issue.column,
            "message": issue.message,
            "chemin": issue.path or "",
        }
        for issue in report.issues
    ]


def json_download_name(original: str | None) -> str:
    """Nom du fichier .json proposé au téléchargement, nettoyé."""
    stem = Path(original or "").stem
    safe = re.sub(r"[^A-Za-z0-9._-]", "_", stem)[:100].strip(".")
    return f"{safe or 'result'}.json"


def should_preview(size_bytes: int) -> bool:
    """Les très gros documents ne sont pas affichés dans le navigateur."""
    return size_bytes <= PREVIEW_LIMIT_BYTES

def status_badge(connected: bool) -> str:
    """Pastille HTML indiquant l'état de la connexion au service."""
    state, label = ("ok", "Service connecté") if connected else ("ko", "Service injoignable")
    return f'<span class="status {state}"><span class="dot"></span>{label}</span>'


def format_size(size_bytes: int) -> str:
    """Taille lisible, avec la virgule décimale française."""
    if size_bytes < 1024:
        return f"{size_bytes} o"
    if size_bytes < 1024**2:
        return f"{size_bytes / 1024:.1f} Ko".replace(".", ",")
    return f"{size_bytes / 1024**2:.1f} Mo".replace(".", ",")