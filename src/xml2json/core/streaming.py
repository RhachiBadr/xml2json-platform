"""Conversion en flux : un gros document, un enregistrement à la fois."""
from __future__ import annotations

import json
from collections.abc import Iterable, Iterator
from typing import Any, BinaryIO, TextIO

from lxml import etree

from xml2json.core.mapping import ElementMapper
from xml2json.core.options import ConversionOptions
from xml2json.core.parser import SecureXmlParser


def release_element(el: etree._Element) -> None:
    """Libère la mémoire d'un élément traité et de ses frères précédents.

    Sans cela, lxml conserve tous les éléments déjà lus : la mémoire
    monterait comme en mode arbre, malgré le streaming.
    """
    el.clear()
    parent = el.getparent()
    if parent is not None:
        while el.getprevious() is not None:
            del parent[0]


def _matches(el: etree._Element, record_tag: str) -> bool:
    if not isinstance(el.tag, str):
        return False
    if el.tag == record_tag:
        return True
    # Un nom sans espace de noms ('p') correspond au nom local ('{uri}p').
    return "{" not in record_tag and etree.QName(el).localname == record_tag


class StreamingConverter:
    """Produit un enregistrement JSON par élément `record_tag`.

    Ce n'est pas un `Converter` : son résultat est un flux, pas un dict.
    Seuls les éléments situés hors des enregistrements restent en mémoire.
    """

    def __init__(self, parser: SecureXmlParser | None = None) -> None:
        self._parser = parser or SecureXmlParser()

    def iter_records(
        self,
        stream: BinaryIO,
        record_tag: str,
        options: ConversionOptions | None = None,
    ) -> Iterator[Any]:
        mapper = ElementMapper(options or ConversionOptions())
        current: etree._Element | None = None

        for event, el in self._parser.iterparse(stream):
            if event == "start":
                # Un enregistrement imbriqué dans un autre est ignoré :
                # seul l'enregistrement le plus externe est produit.
                if current is None and _matches(el, record_tag):
                    current = el
            elif el is current:
                yield mapper.element(el)
                current = None
                release_element(el)


def write_json_array(records: Iterable[Any], out: TextIO) -> int:
    """Écrit les enregistrements sous forme de tableau JSON, au fil de l'eau."""
    encoder = json.JSONEncoder(ensure_ascii=False)
    out.write("[")
    count = 0
    for record in records:
        if count:
            out.write(",")
        out.write(encoder.encode(record))
        count += 1
    out.write("]")
    return count


def write_ndjson(records: Iterable[Any], out: TextIO) -> int:
    """Écrit un enregistrement JSON par ligne (format adapté aux gros volumes)."""
    encoder = json.JSONEncoder(ensure_ascii=False)
    count = 0
    for record in records:
        out.write(encoder.encode(record))
        out.write("\n")
        count += 1
    return count