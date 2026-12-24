"""Client Python pour l'API XML to JSON."""
from __future__ import annotations

import json
from collections.abc import Iterator, Mapping
from contextlib import ExitStack
from pathlib import Path
from typing import Any

import httpx

from xml2json.sdk.errors import (
    ApiError,
    ConnectionFailedError,
    StreamInterruptedError,
)
from xml2json.sdk.models import ConversionResponse, Schema, ValidationReport

PathLike = str | Path
_XML_MIME = "application/xml"


def _as_text(xml: str | bytes) -> str:
    if isinstance(xml, str):
        return xml
    try:
        return xml.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ValueError(
            "Le XML en octets doit être en UTF-8 ; utilisez convert_file() "
            "pour les autres encodages."
        ) from exc


def _options_payload(options: Mapping[str, Any]) -> dict[str, Any]:
    """Rend les options sérialisables en JSON (les ensembles deviennent des listes)."""
    return {
        key: sorted(value) if isinstance(value, (set, frozenset)) else value
        for key, value in options.items()
    }


def _file_part(stack: ExitStack, path: PathLike) -> tuple[str, Any, str]:
    file_path = Path(path)
    return (file_path.name, stack.enter_context(file_path.open("rb")), _XML_MIME)


def _parse_error(response: httpx.Response) -> ApiError:
    try:
        error = response.json()["error"]
        return ApiError(
            response.status_code,
            str(error["code"]),
            str(error["message"]),
            error.get("details") or {},
        )
    except (ValueError, KeyError, TypeError):
        text = response.text.strip()[:200]
        return ApiError(response.status_code, "http_error", text or response.reason_phrase)


def _is_error_line(record: Any) -> bool:
    return (
        isinstance(record, dict)
        and set(record) == {"error"}
        and isinstance(record["error"], dict)
        and {"code", "message"} <= set(record["error"])
    )


class Xml2JsonClient:
    """Client synchrone de l'API de conversion et de validation XML."""

    def __init__(
        self,
        base_url: str = "http://127.0.0.1:8000",
        *,
        timeout: float = 60.0,
        http_client: httpx.Client | None = None,
    ) -> None:
        self._owns_client = http_client is None
        if http_client is None:
            http_client = httpx.Client(base_url=base_url, timeout=timeout)
        self._client = http_client

    def close(self) -> None:
        if self._owns_client:
            self._client.close()

    def __enter__(self) -> "Xml2JsonClient":
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.close()

    # --- API publique ---------------------------------------------------

    def health(self) -> dict[str, str]:
        return self._request("GET", "/health").json()

    def convert(
        self,
        xml: str | bytes,
        *,
        schema: Schema | None = None,
        options: Mapping[str, Any] | None = None,
        strict: bool = False,
    ) -> ConversionResponse:
        payload: dict[str, Any] = {"xml": _as_text(xml), "strict": strict}
        if options:
            payload["options"] = _options_payload(options)
        if schema is not None:
            payload["schema"] = schema.to_payload()
        response = self._request("POST", "/api/v1/convert", json=payload)
        return ConversionResponse.from_dict(response.json())

    def validate(self, xml: str | bytes, schema: Schema) -> ValidationReport:
        payload = {"xml": _as_text(xml), "schema": schema.to_payload()}
        response = self._request("POST", "/api/v1/validate", json=payload)
        return ValidationReport.from_dict(response.json())

    def convert_file(
        self,
        path: PathLike,
        *,
        schema_path: PathLike | None = None,
        options: Mapping[str, Any] | None = None,
        strict: bool = False,
    ) -> ConversionResponse:
        response = self._post_file(
            "/api/v1/convert/file", path, schema_path, options=options, strict=strict
        )
        return ConversionResponse.from_dict(response.json())

    def convert_file_to(
        self,
        path: PathLike,
        destination: PathLike,
        *,
        schema_path: PathLike | None = None,
        options: Mapping[str, Any] | None = None,
        strict: bool = False,
    ) -> Path:
        """Convertit un fichier et enregistre le JSON obtenu dans `destination`."""
        response = self._post_file(
            "/api/v1/convert/file",
            path,
            schema_path,
            options=options,
            strict=strict,
            params={"download": "true"},
        )
        target = Path(destination)
        target.write_bytes(response.content)
        return target

    def validate_file(self, path: PathLike, schema_path: PathLike) -> ValidationReport:
        response = self._post_file("/api/v1/validate/file", path, schema_path)
        return ValidationReport.from_dict(response.json())

    def stream_records(
        self,
        path: PathLike,
        record_tag: str,
        *,
        options: Mapping[str, Any] | None = None,
    ) -> Iterator[Any]:
        """Produit un enregistrement JSON par élément `record_tag`, au fil de l'eau.

        Les erreurs détectées dès le début lèvent `ApiError` ; une erreur survenue
        après le début du flux lève `StreamInterruptedError`.
        """
        form = {"record_tag": record_tag}
        if options:
            form["options"] = json.dumps(_options_payload(options))

        with ExitStack() as stack:
            files = {"file": _file_part(stack, path)}
            try:
                response = stack.enter_context(
                    self._client.stream(
                        "POST", "/api/v1/convert/stream", files=files, data=form
                    )
                )
                if response.is_error:
                    response.read()
                    raise _parse_error(response)
                for line in response.iter_lines():
                    if not line.strip():
                        continue
                    record = json.loads(line)
                    if _is_error_line(record):
                        error = record["error"]
                        raise StreamInterruptedError(
                            response.status_code,
                            str(error["code"]),
                            str(error["message"]),
                            error.get("details") or {},
                        )
                    yield record
            except httpx.TransportError as exc:
                raise ConnectionFailedError(f"Connexion interrompue : {exc}") from exc

    # --- interne --------------------------------------------------------

    def _request(self, method: str, url: str, **kwargs: Any) -> httpx.Response:
        try:
            response = self._client.request(method, url, **kwargs)
        except httpx.TransportError as exc:
            raise ConnectionFailedError(f"Impossible de joindre le service : {exc}") from exc
        if response.is_error:
            raise _parse_error(response)
        return response

    def _post_file(
        self,
        url: str,
        path: PathLike,
        schema_path: PathLike | None,
        *,
        options: Mapping[str, Any] | None = None,
        strict: bool | None = None,
        params: dict[str, str] | None = None,
    ) -> httpx.Response:
        data: dict[str, str] = {}
        if strict is not None:
            data["strict"] = "true" if strict else "false"
        if options:
            data["options"] = json.dumps(_options_payload(options))

        with ExitStack() as stack:
            files = {"file": _file_part(stack, path)}
            if schema_path is not None:
                files["schema_file"] = _file_part(stack, schema_path)
            return self._request("POST", url, files=files, data=data, params=params)