# XML to JSON Conversion Platform

![CI](https://github.com/RhachiBadr/xml2json-platform/actions/workflows/ci.yml/badge.svg)
![Python](https://img.shields.io/badge/python-3.11%2B-blue)
![License](https://img.shields.io/badge/license-MIT-green)

Service Python de **conversion et de validation de documents XML** (DTD et XSD) vers JSON,
exposé par une **API REST** (FastAPI) et capable de traiter des fichiers volumineux en
**streaming** avec une mémoire constante.

## Fonctionnalités

- Conversion XML vers JSON avec une convention claire et configurable (attributs, texte,
  listes, éléments vides, espaces de noms).
- Validation par **XSD** ou **DTD**, avec rapports d'erreurs précis (ligne, colonne, chemin).
- Trois modes d'utilisation : contenu XML dans une requête JSON, envoi de fichiers
  (avec téléchargement du résultat en `.json`), et flux NDJSON pour les gros documents.
- **Sécurité** : parseur durci contre XXE et Billion Laughs, limites de taille, noms de
  fichiers non fiables nettoyés.
- Documentation OpenAPI générée automatiquement (`/docs`).

## Architecture

```mermaid
flowchart LR
    C[Clients<br/>curl, scripts, UI] -->|HTTP| A[API FastAPI]
    A --> S[ConversionService]
    S --> P[SecureXmlParser<br/>lxml durci]
    S --> V[Validateurs<br/>XSD et DTD]
    S --> T[TreeConverter]
    S --> R[StreamingConverter]
    T --> M[ElementMapper]
    R --> M
```

Le noyau (`xml2json.core`) ne dépend ni de FastAPI ni de HTTP : l'API n'est qu'un adaptateur.
`SecureXmlParser` est l'unique point d'entrée du XML, ce qui centralise la sécurité.

## Démarrage rapide

```bash
git clone https://github.com/RhachiBadr/xml2json-platform.git
cd xml2json-platform
python -m venv .venv
source .venv/bin/activate          # Windows : .venv\Scripts\activate
pip install -e ".[dev]"
pytest
uvicorn xml2json.api.main:app --reload
```

La documentation interactive est disponible sur http://127.0.0.1:8000/docs.

## Convention de conversion

| XML | JSON |
|---|---|
| `<titre>Dune</titre>` | `"titre": "Dune"` |
| attribut `id="7"` | `"@id": "7"` |
| attribut et texte sur un même élément | `{"@lang": "fr", "#text": "Dune"}` |
| éléments répétés | liste (`force_list` pour imposer une liste) |
| élément vide | `null`, `""` ou `{}` selon l'option `empty_as` |
| espace de noms | préfixe, URI complète ou supprimé (`namespace_mode`) |
| commentaires, instructions de traitement | ignorés |

## API

| Méthode | Route | Rôle |
|---|---|---|
| POST | `/api/v1/convert` | Convertit du XML envoyé en JSON (corps JSON) |
| POST | `/api/v1/validate` | Valide du XML par rapport à un XSD ou une DTD |
| POST | `/api/v1/convert/file` | Convertit un fichier envoyé (`?download=true` pour télécharger) |
| POST | `/api/v1/validate/file` | Valide un fichier envoyé avec son schéma |
| POST | `/api/v1/convert/stream` | Convertit un gros fichier en flux NDJSON |
| GET | `/health` | Vérifie que le service répond |

```bash
curl -X POST http://127.0.0.1:8000/api/v1/convert \
  -H "Content-Type: application/json" \
  -d '{"xml": "<livre id=\"7\"><titre>Dune</titre></livre>"}'
```

```json
{
  "data": {"livre": {"@id": "7", "titre": "Dune"}},
  "validation": null,
  "duration_ms": 0.27,
  "input_bytes": 41
}
```

Flux d'un gros fichier, un enregistrement JSON par ligne :

```bash
curl -X POST http://127.0.0.1:8000/api/v1/convert/stream \
  -F "file=@catalogue.xml" -F "record_tag=product" -o catalogue.ndjson
```

Toutes les erreurs suivent la même enveloppe :
`{"error": {"code": "...", "message": "...", "details": {...}}}`.
Dans un flux NDJSON, une erreur survenue après le début de la réponse est signalée par la
**dernière ligne** du flux.

## Configuration

| Variable d'environnement | Défaut | Rôle |
|---|---|---|
| `XML2JSON_MAX_XML_BYTES` | 10 Mo | Taille maximale d'un document traité en mémoire |
| `XML2JSON_MAX_SCHEMA_BYTES` | 1 Mo | Taille maximale d'un schéma |
| `XML2JSON_MAX_STREAM_BYTES` | 1 Go | Taille maximale d'un fichier traité en flux |

## Performances

Mesuré sur 300 000 enregistrements (fichier de 40 Mo), trois répétitions, poste Windows :

| Mode | Temps | Pic de mémoire |
|---|---|---|
| Arbre en mémoire | 8,4 à 8,8 s | 974 Mo |
| Flux (streaming) | 7,2 à 7,5 s | **34 Mo** |

Sur un fichier de 1,5 million d'enregistrements (203 Mo), le pic de mémoire du mode flux reste
à 34 Mo : il ne dépend plus de la taille du document.
Reproduire : `python benchmarks/bench_streaming.py generate` puis `compare`.

## Sécurité

- Entités XML non résolues, accès réseau désactivé, déclarations d'entités refusées (XXE,
  Billion Laughs).
- Schémas XSD avec `schemaLocation` et DTD avec `SYSTEM`/`PUBLIC` refusés.
- Limites de taille vérifiées pendant la lecture, y compris sur les fichiers envoyés.
- Noms de fichiers fournis par le client jamais utilisés pour accéder au disque, et nettoyés
  avant d'apparaître dans un en-tête HTTP.

## Structure du projet

```
src/xml2json/
├── core/        parseur sécurisé, conversion, flux, validateurs, exceptions
├── services/    orchestration (ConversionService)
├── api/         application FastAPI, routes, schémas, gestion d'erreurs
└── config.py    configuration par variables d'environnement
tests/           tests unitaires et d'intégration
benchmarks/      mesures de performance et de mémoire
```

## Limites connues et suite

- Les schémas XSD doivent être autonomes (pas d'`include` ni d'`import` avec `schemaLocation`).
- L'ordre entre éléments de noms différents n'est pas conservé ; le contenu mixte est regroupé.
- L'option `coerce_types` (typage des valeurs d'après l'XSD) n'est pas encore implémentée.
- Prévu : historique des conversions, statistiques, métriques, traitement par lots
  asynchrone, client Python, interface web, conteneurisation Docker.

## Licence

MIT, voir [LICENSE](LICENSE).