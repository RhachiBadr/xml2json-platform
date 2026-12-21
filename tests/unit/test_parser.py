import pytest

from xml2json.core.exceptions import (
    InputTooLargeError,
    SecurityViolationError,
    XmlSyntaxError,
)
from xml2json.core.parser import SecureXmlParser


@pytest.fixture
def parser() -> SecureXmlParser:
    return SecureXmlParser()


def test_parses_valid_xml(parser):
    tree = parser.parse(b'<livre id="7"><titre>Dune</titre></livre>')
    root = tree.getroot()
    assert root.tag == "livre"
    assert root.get("id") == "7"
    assert root.find("titre").text == "Dune"


def test_parses_str_with_accents(parser):
    tree = parser.parse("<titre>Éléphant</titre>")
    assert tree.getroot().text == "Éléphant"


def test_malformed_xml_reports_position(parser):
    with pytest.raises(XmlSyntaxError) as info:
        parser.parse(b"<a><b></a>")
    assert info.value.details["line"] == 1


def test_empty_document_is_rejected(parser):
    with pytest.raises(XmlSyntaxError):
        parser.parse(b"")


def test_oversized_document_is_rejected():
    small = SecureXmlParser(max_bytes=10)
    with pytest.raises(InputTooLargeError):
        small.parse("<a>" + "x" * 100 + "</a>")


def test_xxe_external_entity_is_blocked(parser, tmp_path):
    secret = tmp_path / "secret.txt"
    secret.write_text("TOP-SECRET")
    xml = (
        '<?xml version="1.0"?>'
        f'<!DOCTYPE r [<!ENTITY xxe SYSTEM "{secret.as_uri()}">]>'
        "<r>&xxe;</r>"
    )
    with pytest.raises(SecurityViolationError) as info:
        parser.parse(xml)
    assert "xxe" in info.value.details["entities"]


def test_billion_laughs_is_blocked(parser):
    xml = """<?xml version="1.0"?>
<!DOCTYPE lolz [
  <!ENTITY lol "lol">
  <!ENTITY lol2 "&lol;&lol;&lol;&lol;&lol;&lol;&lol;&lol;&lol;&lol;">
  <!ENTITY lol3 "&lol2;&lol2;&lol2;&lol2;&lol2;&lol2;&lol2;&lol2;&lol2;&lol2;">
]>
<lolz>&lol3;</lolz>"""
    with pytest.raises(SecurityViolationError):
        parser.parse(xml)


def test_entities_can_be_allowed_explicitly():
    lenient = SecureXmlParser(allow_entities=True)
    tree = lenient.parse('<!DOCTYPE r [<!ENTITY a "bonjour">]><r>ok</r>')
    assert tree.getroot().tag == "r"