"""Règles de correspondance élément XML -> valeur JSON (partagées par les convertisseurs)."""
from __future__ import annotations

from typing import Any

from lxml import etree

from xml2json.core.options import ConversionOptions, EmptyElementAs, NamespaceMode


class ElementMapper:
    def __init__(self, options: ConversionOptions) -> None:
        self._opts = options

    def name(self, tag: str, owner: etree._Element) -> str:
        """Applique la politique d'espaces de noms à un nom lxml '{uri}local'.

        `owner` est l'élément dont on lit les préfixes déclarés. Son `nsmap`
        n'est calculé que si le nom est réellement dans un espace de noms.
        """
        if not tag.startswith("{"):
            return tag
        uri, local = tag[1:].split("}", 1)
        mode = self._opts.namespace_mode
        if mode is NamespaceMode.URI:
            return tag
        if mode is NamespaceMode.STRIP:
            return local
        for prefix, ns_uri in owner.nsmap.items():
            if prefix and ns_uri == uri:
                return f"{prefix}:{local}"
        return local                     # espace de noms par défaut

    def element(self, el: etree._Element) -> Any:
        opts = self._opts
        obj: dict[str, Any] = {}

        for key, value in el.attrib.items():
            obj[opts.attr_prefix + self.name(key, el)] = value

        grouped: dict[str, list[Any]] = {}
        for child in el:
            if not isinstance(child.tag, str):   # commentaire, instruction
                continue
            child_name = self.name(child.tag, child)
            grouped.setdefault(child_name, []).append(self.element(child))

        for child_name, values in grouped.items():
            if len(values) == 1 and child_name not in opts.force_list:
                obj[child_name] = values[0]
            else:
                obj[child_name] = values

        text = self._text(el)
        if not obj:                      # ni attribut, ni enfant
            return self._empty() if text is None else text
        if text is not None:
            obj[opts.text_key] = text
        return obj

    @staticmethod
    def _text(el: etree._Element) -> str | None:
        if len(el) == 0:                 # feuille : le cas le plus fréquent
            text = el.text
            if not text:
                return None
            return text.strip() or None
        parts = [el.text] + [child.tail for child in el]
        joined = " ".join(p.strip() for p in parts if p and p.strip())
        return joined or None

    def _empty(self) -> Any:
        if self._opts.empty_as is EmptyElementAs.EMPTY_STRING:
            return ""
        if self._opts.empty_as is EmptyElementAs.EMPTY_OBJECT:
            return {}
        return None