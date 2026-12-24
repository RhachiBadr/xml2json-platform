"""Exceptions du client Python."""
from __future__ import annotations

from typing import Any


class Xml2JsonClientError(Exception):
    """Racine de toutes les erreurs du client."""


class ConnectionFailedError(Xml2JsonClientError):
    """Le service est injoignable (réseau, délai dépassé, connexion coupée)."""


class ApiError(Xml2JsonClientError):
    """Le service a répondu par une erreur."""

    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(f"[{status_code}] {code}: {message}")
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details or {}


class StreamInterruptedError(ApiError):
    """Le flux a démarré, puis s'est terminé par une ligne d'erreur."""