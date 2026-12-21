"""Exceptions métier du noyau.

Le noyau ne connaît ni HTTP ni FastAPI : ces exceptions décrivent
*ce qui s'est mal passé*. C'est la couche API qui les traduira
en codes de réponse (400, 413, 422...).
"""
from __future__ import annotations

from typing import Any


class XmlJsonError(Exception):
    """Racine de toutes les erreurs du projet."""

    code = "xml_json_error"

    def __init__(self, message: str, *, details: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.details = details or {}


class XmlSyntaxError(XmlJsonError):
    """Le document n'est pas du XML bien formé."""

    code = "xml_syntax_error"


class SchemaValidationError(XmlJsonError):
    """Le document est bien formé mais ne respecte pas sa DTD ou son XSD."""

    code = "schema_validation_error"


class SecurityViolationError(XmlJsonError):
    """Le document tente une opération interdite (entité externe, accès réseau...)."""

    code = "security_violation"

class InputTooLargeError(XmlJsonError):
    """Le document dépasse la taille maximale autorisée."""

    code = "input_too_large"

class InvalidSchemaError(XmlJsonError):
    """Le schéma fourni (XSD ou DTD) est lui-même invalide."""

    code = "invalid_schema"

class InvalidRequestError(XmlJsonError):
    """Un paramètre de la requête est invalide."""

    code = "invalid_request"