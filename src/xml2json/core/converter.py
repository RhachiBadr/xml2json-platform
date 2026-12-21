"""Contrat commun à tous les convertisseurs XML -> dict JSON-compatible."""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from xml2json.core.options import ConversionOptions


class Converter(ABC):
    """Un convertisseur transforme du XML en structure compatible JSON.

    Les implémentations (mémoire, streaming...) sont interchangeables :
    les services dépendent de ce contrat, pas d'une classe précise.
    """

    @abstractmethod
    def convert(
        self,
        source: bytes | str,
        options: ConversionOptions | None = None,
    ) -> dict[str, Any]:
        ...