import pytest

from xml2json.core.converter import Converter
from xml2json.core.exceptions import (
    InvalidSchemaError,
    SchemaValidationError,
    XmlSyntaxError,
)
from xml2json.core.options import ConversionOptions
from xml2json.services.conversion_service import ConversionService, SchemaSource

XSD = SchemaSource(
    kind="xsd",
    content=b"""<?xml version="1.0"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema">
  <xs:element name="livre">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="titre" type="xs:string"/>
      </xs:sequence>
      <xs:attribute name="id" type="xs:integer" use="required"/>
    </xs:complexType>
  </xs:element>
</xs:schema>""",
)

DTD = SchemaSource(
    kind="dtd",
    content="<!ELEMENT livre (titre)>\n<!ATTLIST livre id CDATA #REQUIRED>\n<!ELEMENT titre (#PCDATA)>\n",
)

VALID = '<livre id="7"><titre>Dune</titre></livre>'
MISSING_ID = "<livre><titre>Dune</titre></livre>"


@pytest.fixture
def service() -> ConversionService:
    return ConversionService()


def test_convert_without_schema(service):
    xml = "<a>é</a>"
    result = service.convert(xml)
    assert result.data == {"a": "é"}
    assert result.validation is None
    assert result.duration_ms >= 0
    assert result.input_bytes == len(xml.encode("utf-8"))


def test_convert_with_valid_xsd(service):
    result = service.convert(VALID, schema=XSD)
    assert result.validation.is_valid is True
    assert result.data == {"livre": {"@id": "7", "titre": "Dune"}}


def test_non_strict_converts_invalid_document_with_report(service):
    result = service.convert(MISSING_ID, schema=XSD)
    assert result.validation.is_valid is False
    assert result.data == {"livre": {"titre": "Dune"}}


def test_strict_rejects_invalid_document(service):
    with pytest.raises(SchemaValidationError) as info:
        service.convert(MISSING_ID, schema=XSD, strict=True)
    assert len(info.value.details["issues"]) > 0


def test_strict_with_malformed_xml_raises_syntax_error(service):
    with pytest.raises(XmlSyntaxError):
        service.convert("<livre><titre></livre>", schema=XSD, strict=True)


def test_malformed_xml_raises_even_when_not_strict(service):
    with pytest.raises(XmlSyntaxError):
        service.convert("<livre><titre></livre>", schema=XSD)


def test_convert_with_dtd(service):
    result = service.convert(VALID, schema=DTD)
    assert result.validation.is_valid is True


def test_validate_returns_report(service):
    report = service.validate(MISSING_ID, DTD)
    assert report.is_valid is False


def test_options_are_passed_to_converter(service):
    result = service.convert('<a id="1"/>', options=ConversionOptions(attr_prefix="_"))
    assert result.data == {"a": {"_id": "1"}}


def test_invalid_schema_error_propagates(service):
    with pytest.raises(InvalidSchemaError):
        service.convert(VALID, schema=SchemaSource(kind="xsd", content=b"<root/>"))


def test_service_accepts_any_converter():
    class FakeConverter(Converter):
        def convert(self, source, options=None):
            return {"fake": True}

    result = ConversionService(converter=FakeConverter()).convert("<a/>")
    assert result.data == {"fake": True}