from fastapi import Request

from xml2json.config import Settings
from xml2json.services.conversion_service import ConversionService


def get_service(request: Request) -> ConversionService:
    return request.app.state.service


def get_app_settings(request: Request) -> Settings:
    return request.app.state.settings

