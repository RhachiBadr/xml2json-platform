"""Configuration du service, surchargeable par variables d'environnement."""
from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache

_DEFAULT_MAX_XML_BYTES = 10 * 1024 * 1024
_DEFAULT_MAX_SCHEMA_BYTES = 1024 * 1024
_DEFAULT_MAX_STREAM_BYTES = 1024 * 1024 * 1024
_MULTIPART_OVERHEAD_BYTES = 64 * 1024


@dataclass(frozen=True)
class Settings:
    max_xml_bytes: int = _DEFAULT_MAX_XML_BYTES
    max_schema_bytes: int = _DEFAULT_MAX_SCHEMA_BYTES
    max_stream_bytes: int = _DEFAULT_MAX_STREAM_BYTES

    @property
    def max_body_bytes(self) -> int:
        return self.max_xml_bytes + self.max_schema_bytes + _MULTIPART_OVERHEAD_BYTES

    @property
    def max_stream_body_bytes(self) -> int:
        return self.max_stream_bytes + _MULTIPART_OVERHEAD_BYTES


@lru_cache
def get_settings() -> Settings:
    return Settings(
        max_xml_bytes=int(os.getenv("XML2JSON_MAX_XML_BYTES", _DEFAULT_MAX_XML_BYTES)),
        max_schema_bytes=int(os.getenv("XML2JSON_MAX_SCHEMA_BYTES", _DEFAULT_MAX_SCHEMA_BYTES)),
        max_stream_bytes=int(os.getenv("XML2JSON_MAX_STREAM_BYTES", _DEFAULT_MAX_STREAM_BYTES)),
    )