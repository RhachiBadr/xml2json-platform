"""Point d'entrée unique et sécurisé pour parser du XML."""
from __future__ import annotations

from collections.abc import Iterator
from typing import Any, BinaryIO

from lxml import etree

from xml2json.core.exceptions import (
    InputTooLargeError,
    SecurityViolationError,
    XmlSyntaxError,
)


class SecureXmlParser:
    """Parse du XML avec une configuration lxml durcie.

    Défenses :
    1. taille maximale vérifiée AVANT (ou pendant, en flux) le parsing ;
    2. aucune résolution d'entité externe, aucun accès réseau ;
    3. rejet des documents qui déclarent des entités dans leur DOCTYPE
       (empêche XXE et Billion Laughs), sauf autorisation explicite.
    """

    DEFAULT_MAX_BYTES = 10 * 1024 * 1024  # 10 Mo

    def __init__(
        self,
        *,
        max_bytes: int = DEFAULT_MAX_BYTES,
        allow_entities: bool = False,
    ) -> None:
        self._max_bytes = max_bytes
        self._allow_entities = allow_entities

    def parse(self, source: bytes | str) -> etree._ElementTree:
        """Parse un document complet en mémoire et retourne son arbre."""
        data, encoding = self._to_bytes(source)

        if len(data) > self._max_bytes:
            raise InputTooLargeError(
                "Le document dépasse la taille maximale autorisée.",
                details={"size": len(data), "max_bytes": self._max_bytes},
            )

        try:
            root = etree.fromstring(
                data, parser=etree.XMLParser(**self._parser_options(encoding))
            )
        except etree.XMLSyntaxError as exc:
            raise self._syntax_error(exc) from exc

        tree = root.getroottree()
        self._enforce_entity_policy(tree)
        return tree

    def iterparse(
        self,
        stream: BinaryIO,
        *,
        chunk_size: int = 64 * 1024,
    ) -> Iterator[tuple[str, etree._Element]]:
        """Parse un flux binaire par blocs et produit des événements.

        Produit des couples ("start" | "end", élément). La mémoire n'est
        libérée que si l'appelant nettoie lui-même les éléments traités.
        """
        pull = etree.XMLPullParser(
            events=("start", "end"), **self._parser_options(None)
        )
        total = 0
        policy_checked = False
        try:
            while chunk := stream.read(chunk_size):
                total += len(chunk)
                if total > self._max_bytes:
                    raise InputTooLargeError(
                        "Le document dépasse la taille maximale autorisée.",
                        details={"max_bytes": self._max_bytes},
                    )
                pull.feed(chunk)
                for event, element in pull.read_events():
                    if not policy_checked:   # le 1er événement est la racine
                        self._enforce_entity_policy(element.getroottree())
                        policy_checked = True
                    yield event, element
            pull.close()                     # lève une erreur si le document est incomplet
            for event, element in pull.read_events():
                yield event, element
        except etree.XMLSyntaxError as exc:
            raise self._syntax_error(exc) from exc

    # --- interne --------------------------------------------------------

    @staticmethod
    def _syntax_error(exc: etree.XMLSyntaxError) -> XmlSyntaxError:
        line, column = exc.position
        return XmlSyntaxError(
            f"XML mal formé : {exc.msg}",
            details={"line": line, "column": column},
        )

    @staticmethod
    def _to_bytes(source: bytes | str) -> tuple[bytes, str | None]:
        """Une chaîne Python est encodée en UTF-8 ; on impose alors cet
        encodage au parseur, quelle que soit la déclaration du prologue."""
        if isinstance(source, str):
            return source.encode("utf-8"), "utf-8"
        return source, None

    @staticmethod
    def _parser_options(encoding: str | None) -> dict[str, Any]:
        return dict(
            resolve_entities=False,   # ne développe pas les entités
            no_network=True,          # aucun accès réseau
            load_dtd=False,           # ne charge pas de DTD externe
            dtd_validation=False,     # la validation est un autre composant
            huge_tree=False,          # garde les limites de profondeur/taille
            encoding=encoding,
        )

    def _enforce_entity_policy(self, tree: etree._ElementTree) -> None:
        if self._allow_entities:
            return
        internal_dtd = tree.docinfo.internalDTD
        if internal_dtd is None:
            return
        names = [entity.name for entity in internal_dtd.iterentities()]
        if names:
            raise SecurityViolationError(
                "Le document déclare des entités dans son DOCTYPE, ce qui est interdit.",
                details={"entities": names},
            )