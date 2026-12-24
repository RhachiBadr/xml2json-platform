"""Client Python de l'API XML to JSON (installation : pip install ".[client]")."""
from xml2json.sdk.client import Xml2JsonClient
from xml2json.sdk.errors import (
    ApiError,
    ConnectionFailedError,
    StreamInterruptedError,
    Xml2JsonClientError,
)
from xml2json.sdk.models import (
    ConversionResponse,
    Schema,
    ValidationIssue,
    ValidationReport,
)

__all__ = [
    "ApiError",
    "ConnectionFailedError",
    "ConversionResponse",
    "Schema",
    "StreamInterruptedError",
    "ValidationIssue",
    "ValidationReport",
    "Xml2JsonClient",
    "Xml2JsonClientError",
]