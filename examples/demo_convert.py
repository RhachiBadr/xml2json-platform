import json

from xml2json.core.options import ConversionOptions
from xml2json.core.tree_converter import TreeConverter

XML = """<?xml version="1.0" encoding="UTF-8"?>
<bibliotheque xmlns:m="http://exemple.org/meta">
  <livre id="7" m:statut="disponible">
    <titre lang="fr">Dune</titre>
    <auteur>Frank Herbert</auteur>
    <auteur>Autre personne</auteur>
    <resume/>
  </livre>
</bibliotheque>"""

result = TreeConverter().convert(XML, ConversionOptions())
print(json.dumps(result, indent=2, ensure_ascii=False))