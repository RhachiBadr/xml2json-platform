"""Convertisseur XML -> dict qui travaille sur l'arbre complet en mémoire."""
from __future__ import annotations

from typing import Any

from xml2json.core.converter import Converter
from xml2json.core.mapping import ElementMapper
from xml2json.core.options import ConversionOptions
from xml2json.core.parser import SecureXmlParser


class TreeConverter(Converter):
    """Simple et rapide pour les documents de taille raisonnable.

    Limites assumées :
    - l'ordre entre éléments de noms différents n'est pas conservé ;
    - dans un contenu mixte, le texte est regroupé dans `text_key` ;
    - `coerce_types` est ignoré pour l'instant (viendra avec l'XSD).
    """

    def __init__(self, parser: SecureXmlParser | None = None) -> None:
        self._parser = parser or SecureXmlParser()

    def convert(
        self,
        source: bytes | str,
        options: ConversionOptions | None = None,
    ) -> dict[str, Any]:
        mapper = ElementMapper(options or ConversionOptions())
        root = self._parser.parse(source).getroot()
        return {mapper.name(root.tag, root.nsmap): mapper.element(root)}