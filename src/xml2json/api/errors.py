"""Traduction centralisée des exceptions en réponses HTTP."""
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from xml2json.core.exceptions import (
    InputTooLargeError,
    InvalidRequestError,
    InvalidSchemaError,
    SchemaValidationError,
    SecurityViolationError,
    XmlJsonError,
    XmlSyntaxError,
)

_STATUS_BY_TYPE = (
    (InputTooLargeError, 413),
    (SchemaValidationError, 422),
    (InvalidSchemaError, 422),
    (InvalidRequestError, 422),
    (XmlSyntaxError, 400),
    (SecurityViolationError, 400),
)


def error_body(code: str, message: str, details: dict | None = None) -> dict:
    return {"error": {"code": code, "message": message, "details": details or {}}}


def _status_for(exc: XmlJsonError) -> int:
    for exc_type, status in _STATUS_BY_TYPE:
        if isinstance(exc, exc_type):
            return status
    return 400


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(XmlJsonError)
    async def handle_domain_error(request: Request, exc: XmlJsonError) -> JSONResponse:
        return JSONResponse(
            status_code=_status_for(exc),
            content=error_body(exc.code, exc.message, exc.details),
        )

    @app.exception_handler(RequestValidationError)
    async def handle_invalid_request(request: Request, exc: RequestValidationError) -> JSONResponse:
        problems = [
            {"loc": list(e["loc"]), "msg": e["msg"], "type": e["type"]}
            for e in exc.errors()
        ]
        return JSONResponse(
            status_code=422,
            content=error_body("invalid_request", "La requête est invalide.", {"errors": problems}),
        )