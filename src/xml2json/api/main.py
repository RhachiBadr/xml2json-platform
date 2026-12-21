from importlib.metadata import version

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from xml2json.api.errors import error_body, register_error_handlers
from xml2json.api.routers import conversion, files
from xml2json.config import Settings, get_settings
from xml2json.core.parser import SecureXmlParser
from xml2json.services.conversion_service import ConversionService


def create_app(
    *,
    settings: Settings | None = None,
    service: ConversionService | None = None,
) -> FastAPI:
    settings = settings or get_settings()

    app = FastAPI(
        title="XML to JSON Conversion Platform",
        version=version("xml2json-platform"),
        description="Conversion et validation de documents XML (DTD / XSD) vers JSON.",
    )
    app.state.settings = settings
    app.state.service = service or ConversionService(
        parser=SecureXmlParser(max_bytes=settings.max_xml_bytes)
    )

    register_error_handlers(app)

    @app.middleware("http")
    async def limit_body_size(request: Request, call_next):
        length = request.headers.get("content-length")
        if length is not None and length.isdigit() and int(length) > settings.max_body_bytes:
            return JSONResponse(
                status_code=413,
                content=error_body(
                    "input_too_large",
                    "Le corps de la requête dépasse la taille maximale autorisée.",
                    {"max_bytes": settings.max_body_bytes},
                ),
            )
        return await call_next(request)

    app.include_router(conversion.router)
    app.include_router(files.router)

    @app.get("/health", tags=["monitoring"])
    def health() -> dict[str, str]:
        return {"status": "ok"}

    return app


app = create_app()