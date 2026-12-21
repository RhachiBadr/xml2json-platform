"""Contrat d'entrée de l'API (distinct des modèles du noyau)."""
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from xml2json.core.options import ConversionOptions


class SchemaIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Literal["xsd", "dtd"] = Field(description="Type du schéma fourni.")
    content: str = Field(min_length=1, description="Contenu texte du XSD ou de la DTD.")


class ConvertRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    xml: str = Field(min_length=1, description="Document XML à convertir.")
    schema_def: SchemaIn | None = Field(
        default=None,
        alias="schema",
        description="Schéma optionnel pour valider le document avant la conversion.",
    )
    options: ConversionOptions = Field(
        default_factory=ConversionOptions,
        description="Conventions de conversion (préfixes, namespaces, éléments vides...).",
    )
    strict: bool = Field(
        default=False,
        description="Si vrai, un document invalide est refusé (422) au lieu d'être converti.",
    )


class ValidateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    xml: str = Field(min_length=1, description="Document XML à valider.")
    schema_def: SchemaIn = Field(alias="schema", description="XSD ou DTD de référence.")