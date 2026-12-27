# XML to JSON Conversion Platform

![CI](https://github.com/RhachiBadr/xml2json-platform/actions/workflows/ci.yml/badge.svg)
![Python](https://img.shields.io/badge/python-3.11%2B-blue)
![License](https://img.shields.io/badge/license-MIT-green)

Service Python de **conversion et de validation de documents XML** (DTD et XSD) vers JSON.
Il s'utilise par une **API REST**, un **client Python**, une **interface web** ou en
**flux** pour traiter des fichiers volumineux avec une mémoire constante.

## Sommaire

- [Pourquoi ce projet](#pourquoi-ce-projet)
- [Fonctionnalités](#fonctionnalités)
- [Architecture](#architecture)
- [Démarrage rapide](#démarrage-rapide)
- [Référence de l'API](#référence-de-lapi)
- [Convention de conversion](#convention-de-conversion)
- [Validation XSD et DTD](#validation-xsd-et-dtd)
- [Gros fichiers et streaming](#gros-fichiers-et-streaming)
- [Client Python](#client-python)
- [Interface web](#interface-web)
- [Sécurité](#sécurité)
- [Configuration](#configuration)
- [Qualité et tests](#qualité-et-tests)
- [Décisions de conception](#décisions-de-conception)
- [Limites connues](#limites-connues)
- [Feuille de route](#feuille-de-route)
- [Structure du projet](#structure-du-projet)

## Pourquoi ce projet

Convertir du XML en JSON n'a rien de mécanique : les deux formats ne décrivent pas les
données de la même façon. Ce projet fait des choix explicites, documentés et configurables
pour chaque difficulté.

| Difficulté | Choix du projet |
|---|---|
| Attributs et éléments enfants n'existent pas côté JSON | Les attributs sont préfixés (`@id`) |
| Un élément avec attributs **et** texte | Le texte est rangé dans une clé dédiée (`#text`) |
| Un élément répété devient une liste, mais pas s'il est seul | Liste automatique dès 2 occurrences, `force_list` pour l'imposer |
| Contenu mixte (texte entremêlé d'éléments) | Le texte est regroupé dans `#text` |
| Éléments vides | `null`, `""` ou `{}` selon l'option |
| Espaces de noms | Préfixe conservé, URI complète ou suppression |
| Documents hostiles (XXE, Billion Laughs) | Parseur durci, déclarations d'entités refusées |
| Documents de plusieurs Go | Lecture en flux, un enregistrement à la fois |

## Fonctionnalités

- **Conversion** XML vers JSON avec une convention claire et configurable.
- **Validation** par **XSD** ou **DTD**, avec rapports précis : gravité, ligne, colonne, chemin.
- **Trois modes d'envoi** : contenu XML dans une requête JSON, fichiers (avec téléchargement du
  résultat en `.json`), et flux NDJSON pour les gros documents.
- **Mode strict** : refuser la conversion d'un document qui ne respecte pas son schéma.
- **Sécurité** : XXE et Billion Laughs bloqués, limites de taille, noms de fichiers non fiables.
- **Client Python** et **interface web** Streamlit construits sur l'API.
- Documentation **OpenAPI** générée automatiquement (`/docs`).

![Interface web](docs/ui.png)

## Architecture

```mermaid
flowchart LR
    UI[Interface Streamlit] --> SDK[Client Python]
    SDK -->|HTTP| API
    X[curl, scripts, autres applications] -->|HTTP| API[API FastAPI]
    API --> S[ConversionService]
    S --> P[SecureXmlParser<br/>lxml durci]
    S --> V[Validateurs<br/>XSD et DTD]
    S --> T[TreeConverter<br/>en mémoire]
    S --> R[StreamingConverter<br/>en flux]
    T --> M[ElementMapper]
    R --> M
```

| Couche | Rôle | Dépend de |
|---|---|---|
| `core` | Parseur sécurisé, conversion, flux, validation, exceptions | lxml, pydantic |
| `services` | Orchestration : valider puis convertir, mesurer le temps | `core` |
| `api` | Routes HTTP, schémas, gestion centralisée des erreurs | `services` |
| `sdk` | Client Python de l'API | httpx |
| `ui` | Interface web | `sdk`, streamlit |

Le noyau ne connaît ni FastAPI ni HTTP : l'API n'est qu'un adaptateur. `SecureXmlParser` est
l'**unique** point d'entrée du XML, ce qui centralise la sécurité.

## Démarrage rapide

Prérequis : Python 3.11 ou plus récent.

```bash
git clone https://github.com/RhachiBadr/xml2json-platform.git
cd xml2json-platform
python -m venv .venv
source .venv/bin/activate          # Windows : .venv\Scripts\activate
pip install -e ".[dev]"
pytest
```

Lancer l'API :

```bash
uvicorn xml2json.api.main:app
```

La documentation interactive est sur http://127.0.0.1:8000/docs (et `/redoc`).

Premier appel :

```bash
curl -X POST http://127.0.0.1:8000/api/v1/convert \
  -H "Content-Type: application/json" \
  -d '{"xml": "<livre id=\"7\"><titre>Dune</titre></livre>"}'
```

Extensions optionnelles : `pip install -e ".[client]"` (client Python) et
`pip install -e ".[ui]"` (interface web).

## Référence de l'API

Toutes les routes sont préfixées par `/api/v1`, sauf `/health`.

| Méthode | Route | Rôle |
|---|---|---|
| POST | `/api/v1/convert` | Convertit du XML envoyé dans un corps JSON |
| POST | `/api/v1/validate` | Valide du XML (corps JSON) par un XSD ou une DTD |
| POST | `/api/v1/convert/file` | Convertit un fichier envoyé (`multipart/form-data`) |
| POST | `/api/v1/validate/file` | Valide un fichier envoyé avec son schéma |
| POST | `/api/v1/convert/stream` | Convertit un gros fichier en flux NDJSON |
| GET | `/health` | Indique que le service répond |

### Erreurs

Toutes les erreurs ont la même forme :

```json
{
  "error": {
    "code": "xml_syntax_error",
    "message": "XML mal formé : ...",
    "details": {"line": 3, "column": 7}
  }
}
```

| Statut | Code | Signification |
|---|---|---|
| 400 | `xml_syntax_error` | Le document n'est pas du XML bien formé (position dans `details`) |
| 400 | `security_violation` | Entité déclarée, référence externe interdite |
| 413 | `input_too_large` | Document, schéma ou corps de requête trop gros |
| 422 | `schema_validation_error` | Mode strict : document non conforme (liste dans `details.issues`) |
| 422 | `invalid_schema` | Le XSD ou la DTD fourni est invalide ou dangereux |
| 422 | `invalid_request` | Champ manquant, inconnu ou valeur d'option invalide |

### `POST /api/v1/convert`

| Champ | Type | Obligatoire | Description |
|---|---|---|---|
| `xml` | chaîne | oui | Le document XML |
| `schema` | objet `{kind, content}` | non | `kind` vaut `xsd` ou `dtd`, `content` est le texte du schéma |
| `options` | objet | non | Voir [Convention de conversion](#convention-de-conversion) |
| `strict` | booléen | non | Refuse un document invalide (défaut : `false`) |

```bash
curl -X POST http://127.0.0.1:8000/api/v1/convert \
  -H "Content-Type: application/json" \
  -d '{"xml": "<l><a>1</a></l>", "options": {"force_list": ["a"]}}'
```

```json
{
  "data": {"l": {"a": ["1"]}},
  "validation": null,
  "duration_ms": 0.31,
  "input_bytes": 16
}
```

Sans `strict`, un document qui ne respecte pas le schéma est **converti quand même**, et le
rapport de validation est joint à la réponse.

### `POST /api/v1/validate`

Mêmes champs `xml` et `schema` (ici obligatoire). La réponse est toujours **200**, même pour un
document invalide ou mal formé : c'est le résultat de la validation, pas une erreur.

```json
{
  "is_valid": false,
  "issues": [
    {
      "severity": "error",
      "message": "Element 'livre': The attribute 'id' is required but missing.",
      "line": 1,
      "column": 0,
      "path": "/livre"
    }
  ],
  "truncated": false
}
```

| Champ d'un problème | Description |
|---|---|
| `severity` | `warning`, `error` ou `fatal` (document mal formé) |
| `message` | Message du validateur (libxml2) |
| `line`, `column` | Position dans le document |
| `path` | Chemin du nœud concerné, quand il est connu |

Le rapport est limité à 100 problèmes ; `truncated` vaut alors `true`.

### `POST /api/v1/convert/file`

Envoi `multipart/form-data` :

| Champ | Description |
|---|---|
| `file` | Le document XML (obligatoire) |
| `schema_file` | Un schéma `.xsd` ou `.dtd` (le type est déduit de l'extension) |
| `options` | Les options, **au format JSON texte** |
| `strict` | `true` ou `false` |

Paramètre de requête `download=true` : la réponse est alors le **JSON converti seul**, servi
comme fichier à télécharger (`Content-Disposition: attachment`, nom nettoyé).

```bash
curl -X POST "http://127.0.0.1:8000/api/v1/convert/file?download=true" \
  -F "file=@livre.xml" -F "schema_file=@livre.xsd" -F "strict=true" \
  -o livre.json
```

### `POST /api/v1/validate/file`

Champs `file` et `schema_file`, tous deux obligatoires. Réponse identique à `/validate`.

### `POST /api/v1/convert/stream`

Pour les gros fichiers (jusqu'à 1 Go par défaut). Champs : `file`, `record_tag` (le nom de
l'élément qui représente un enregistrement) et `options` (facultatif). La réponse est du
**NDJSON** (`application/x-ndjson`) : **une ligne JSON par enregistrement**.

```bash
curl -X POST http://127.0.0.1:8000/api/v1/convert/stream \
  -F "file=@catalogue.xml" -F "record_tag=product" -o catalogue.ndjson
```

```text
{"@id": "0", "name": "Produit 0", "price": {"@currency": "EUR", "#text": "0.99"}, "tags": {"tag": ["a", "b"]}}
{"@id": "1", "name": "Produit 1", "price": {"@currency": "EUR", "#text": "1.99"}, "tags": {"tag": ["a", "b"]}}
```

Gestion des erreurs, qui dépend du moment où elles surviennent :

- **Erreur précoce** (XML mal formé dès le début, entité interdite, option invalide) : vraie
  réponse HTTP 4xx avec l'enveloppe d'erreur habituelle.
- **Erreur tardive** (document coupé ou cassé plus loin, après le début du flux) : le statut 200
  est déjà parti. L'erreur est donnée par la **dernière ligne** du flux, au format
  `{"error": {"code": ..., "message": ..., "details": ...}}`. Le client Python la transforme en
  exception.

## Convention de conversion

| XML | JSON |
|---|---|
| `<titre>Dune</titre>` | `"titre": "Dune"` |
| attribut `id="7"` | `"@id": "7"` |
| attribut et texte sur le même élément | `{"@lang": "fr", "#text": "Dune"}` |
| éléments répétés | liste |
| élément vide | `null` (ou `""`, `{}`) |
| commentaires, instructions de traitement | ignorés |
| espaces d'indentation | ignorés |

Exemple complet :

```xml
<bibliotheque xmlns:m="http://exemple.org/meta">
  <livre id="7" m:statut="disponible">
    <titre lang="fr">Dune</titre>
    <auteur>Frank Herbert</auteur>
    <auteur>Autre personne</auteur>
    <resume/>
  </livre>
</bibliotheque>
```

```json
{
  "bibliotheque": {
    "livre": {
      "@id": "7",
      "@m:statut": "disponible",
      "titre": {"@lang": "fr", "#text": "Dune"},
      "auteur": ["Frank Herbert", "Autre personne"],
      "resume": null
    }
  }
}
```

### Options

| Option | Défaut | Valeurs | Effet |
|---|---|---|---|
| `attr_prefix` | `"@"` | texte non vide | Préfixe des attributs |
| `text_key` | `"#text"` | texte | Clé du texte quand l'élément a aussi des attributs ou des enfants |
| `namespace_mode` | `"prefix"` | `prefix`, `uri`, `strip` | `b:item`, `{http://...}item`, ou `item` |
| `empty_as` | `"null"` | `null`, `empty_string`, `empty_object` | Valeur d'un élément vide |
| `force_list` | `[]` | noms d'éléments | Impose une liste, même pour une seule occurrence |
| `coerce_types` | `false` | booléen | **Réservée** : typage selon l'XSD, pas encore implémenté |

Les options sont validées : un champ inconnu ou une combinaison incohérente (par exemple une
`text_key` qui commence par le préfixe des attributs) est refusé avec un message clair.

## Validation XSD et DTD

- Le schéma est fourni avec la requête, en texte ou en fichier (`.xsd`, `.dtd`).
- Un document **mal formé** n'est pas une erreur de la validation : il produit un rapport avec
  un problème `fatal`.
- Un document **conforme à la syntaxe mais invalide** produit un rapport `is_valid: false`.
- Avec `strict`, la conversion est refusée (422) et les problèmes sont dans `details.issues`.
- Les schémas XSD doivent être **autonomes** : `include`, `import` et `redefine` avec
  `schemaLocation` sont refusés, tout comme les DTD qui référencent des ressources externes
  (`SYSTEM`, `PUBLIC`).

## Gros fichiers et streaming

En mode arbre, lxml garde tout le document en mémoire, puis le résultat JSON s'y ajoute. En
mode flux, le service lit le fichier par blocs de 64 Ko, convertit **un enregistrement à la
fois**, l'écrit en sortie, puis **libère** la mémoire correspondante.

Mesures sur 300 000 enregistrements (fichier de 40 Mo), trois répétitions, poste Windows :

| Mode | Temps | Pic de mémoire |
|---|---|---|
| Arbre en mémoire | 8,4 à 8,8 s | 974 Mo |
| Flux (streaming) | 7,2 à 7,5 s | **34 Mo** |

Sur un fichier de 1,5 million d'enregistrements (203 Mo), le pic du mode flux reste à **34 Mo** :
la mémoire ne dépend plus de la taille du document. Via l'API (`/convert/stream`), le même
fichier de 40 Mo est converti en 17 s, envoi et réception compris (mesure unique).

Pour reproduire :

```bash
python benchmarks/bench_streaming.py generate --records 300000
python benchmarks/bench_streaming.py compare
python benchmarks/profile_streaming.py data/small.xml     # profilage
```

## Client Python

```bash
pip install -e ".[client]"
```

```python
from xml2json.sdk import Schema, Xml2JsonClient

with Xml2JsonClient("http://127.0.0.1:8000") as client:
    result = client.convert('<livre id="7"><titre>Dune</titre></livre>')
    print(result.data, result.duration_ms)

    report = client.validate(xml, Schema.from_file("livre.xsd"))
    print(report.is_valid, report.issues)

    client.convert_file_to("livre.xml", "livre.json", schema_path="livre.xsd")

    for record in client.stream_records("catalogue.xml", "product"):
        ...  # un enregistrement à la fois, mémoire constante
```

| Méthode | Rôle |
|---|---|
| `convert(xml, schema=, options=, strict=)` | Conversion d'un texte XML |
| `validate(xml, schema)` | Validation d'un texte XML |
| `convert_file(path, schema_path=, ...)` | Conversion d'un fichier |
| `convert_file_to(path, destination, ...)` | Conversion avec écriture du `.json` |
| `validate_file(path, schema_path)` | Validation d'un fichier |
| `stream_records(path, record_tag, options=)` | Flux d'enregistrements (générateur) |
| `health()` | État du service |

Les erreurs du service deviennent des exceptions : `ApiError` (avec `status_code`, `code` et
`details`), `StreamInterruptedError` pour une erreur survenue en cours de flux, et
`ConnectionFailedError` si le service est injoignable.

## Interface web

```bash
pip install -e ".[ui]"
uvicorn xml2json.api.main:app                 # terminal 1
streamlit run src/xml2json/ui/app.py          # terminal 2
```

L'interface, ouverte sur http://localhost:8501, utilise le client Python et propose :

- **Convertir** : envoi d'un fichier ou texte collé, XML et JSON côte à côte, rapport de
  validation, téléchargement du JSON ;
- **Valider** : vérification d'un document par rapport à un schéma ;
- **Gros fichiers** : lecture en flux depuis un chemin local, aperçu et export NDJSON.

## Sécurité

| Menace | Protection |
|---|---|
| XXE (lecture de fichiers locaux, accès réseau) | Entités non résolues, réseau désactivé, déclarations d'entités refusées |
| Billion Laughs (explosion mémoire) | Mêmes protections |
| Fichier énorme | Taille vérifiée pendant la lecture (`max + 1` octets), y compris sur les envois |
| Corps de requête gigantesque | Contrôle de `Content-Length` avant lecture |
| Schéma qui charge des ressources externes | `schemaLocation`, `SYSTEM` et `PUBLIC` refusés |
| Nom de fichier malveillant | Jamais utilisé pour accéder au disque, nettoyé dans l'en-tête de téléchargement |
| Faux type MIME ou fausse extension | Ignorés : seul le contenu est jugé, par le parseur durci |

Chaque protection a au moins un test automatisé.

## Configuration

| Variable d'environnement | Défaut | Rôle |
|---|---|---|
| `XML2JSON_MAX_XML_BYTES` | 10 Mo | Taille maximale d'un document traité en mémoire |
| `XML2JSON_MAX_SCHEMA_BYTES` | 1 Mo | Taille maximale d'un schéma |
| `XML2JSON_MAX_STREAM_BYTES` | 1 Go | Taille maximale d'un fichier traité en flux |

## Qualité et tests

```bash
ruff check .                                              # analyse statique
pytest --cov=xml2json --cov-report=term-missing           # tests et couverture
```

- Tests **unitaires** (parseur, conversion, validateurs, flux, options, aides de l'interface) et
  tests d'**intégration** (API complète, client Python branché sur l'application).
- Couverture supérieure à 98 %. L'interface Streamlit est exclue du calcul et testée
  manuellement ; sa logique pure est testée à part.
- Un test de non-régression vérifie que le flux **libère** réellement la mémoire.
- Intégration continue GitHub Actions : lint et tests sur plusieurs versions de Python.

## Décisions de conception

- **lxml plutôt qu'ElementTree** : seul lxml valide par XSD et DTD, et offre l'analyse en flux.
- **Moteur de conversion écrit pour ce projet** (plutôt qu'une bibliothèque toute faite) : la
  convention est entièrement maîtrisée, documentée et testée.
- **Un seul point d'entrée pour le XML** (`SecureXmlParser`) : la sécurité n'est configurée qu'à
  un endroit.
- **Le flux n'est pas un simple « autre convertisseur »** : il produit une suite
  d'enregistrements, pas un seul dictionnaire. Il a donc son propre contrat, mais partage les
  règles de conversion (`ElementMapper`) avec le mode arbre.
- **Exceptions métier dans le noyau, codes HTTP dans l'API** : un seul fichier décide des
  réponses, et le noyau reste indépendant du web.
- **Mesurer avant d'optimiser** : le profilage a désigné l'extraction du texte et l'encodeur
  JSON, pas l'hypothèse de départ ; un test de bout en bout a révélé un coût de threads par
  ligne dans l'endpoint de flux (envoi par blocs de 64 Ko depuis).

## Limites connues

- L'ordre entre éléments de noms différents n'est pas conservé ; le contenu mixte est regroupé.
- Les valeurs restent des chaînes : `coerce_types` (typage d'après l'XSD) n'est pas implémentée.
- Les XSD en plusieurs fichiers (`include`, `import` avec `schemaLocation`) ne sont pas pris en
  charge.
- Dans un flux NDJSON, un enregistrement dont le seul contenu serait un élément `<error>`
  ressemblerait à une ligne d'erreur.
- Un seul processus serveur ; pas d'authentification.
- L'envoi de fichiers dans l'interface web passe par la mémoire du navigateur et de
  Streamlit : les gros fichiers passent par l'onglet « flux », avec un chemin local.

## Feuille de route

- [ ] Historique des conversions, statistiques et métriques (format Prometheus)
- [ ] Traitement par lots asynchrone
- [ ] Conteneurisation Docker
- [ ] Typage des valeurs guidé par l'XSD (`coerce_types`)
- [ ] Support de schémas XSD en plusieurs fichiers
- [ ] Autres formats de sortie (CSV, YAML)

## Structure du projet

```text
src/xml2json/
├── core/        parseur sécurisé, conversion, flux, validateurs, exceptions
├── services/    orchestration (ConversionService)
├── api/         application FastAPI, routes, schémas, erreurs, envois de fichiers
├── sdk/         client Python
├── ui/          interface Streamlit
└── config.py    configuration par variables d'environnement
tests/           tests unitaires et d'intégration
benchmarks/      mesures de performance et de mémoire
examples/        exemples de documents et de client
.github/         intégration continue
```

## Licence

MIT, voir [LICENSE](LICENSE).