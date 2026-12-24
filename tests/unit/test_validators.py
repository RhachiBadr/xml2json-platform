import pytest

from xml2json.core.exceptions import (
    InputTooLargeError,
    InvalidSchemaError,
    SecurityViolationError,
)
from xml2json.core.schema_validators import DtdValidator, XsdValidator

XSD = b"""<?xml version="1.0"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema">
  <xs:element name="livre">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="titre" type="xs:string"/>
        <xs:element name="pages" type="xs:positiveInteger" minOccurs="0"/>
      </xs:sequence>
      <xs:attribute name="id" type="xs:integer" use="required"/>
    </xs:complexType>
  </xs:element>
</xs:schema>"""

XSD_LIST = b"""<?xml version="1.0"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema">
  <xs:element name="nums">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="n" type="xs:integer" maxOccurs="unbounded"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>
</xs:schema>"""

DTD = """<!ELEMENT livre (titre, pages?)>
<!ATTLIST livre id CDATA #REQUIRED>
<!ELEMENT titre (#PCDATA)>
<!ELEMENT pages (#PCDATA)>
"""


@pytest.fixture
def xsd() -> XsdValidator:
    return XsdValidator(XSD)


@pytest.fixture
def dtd() -> DtdValidator:
    return DtdValidator(DTD)


# --- XSD -------------------------------------------------------------------

def test_xsd_valid_document(xsd):
    report = xsd.validate('<livre id="7"><titre>Dune</titre><pages>412</pages></livre>')
    assert report.is_valid is True
    assert report.issues == []


def test_xsd_missing_required_attribute(xsd):
    report = xsd.validate("<livre><titre>Dune</titre></livre>")
    assert report.is_valid is False
    assert any("id" in issue.message for issue in report.issues)


def test_xsd_wrong_type_reports_line(xsd):
    xml = '<livre id="7">\n  <titre>Dune</titre>\n  <pages>abc</pages>\n</livre>'
    report = xsd.validate(xml)
    assert report.is_valid is False
    assert report.issues[0].line == 3
    assert "abc" in report.issues[0].message


def test_xsd_unexpected_element(xsd):
    report = xsd.validate('<livre id="7"><auteur>X</auteur></livre>')
    assert report.is_valid is False
    assert "auteur" in report.issues[0].message


def test_xsd_malformed_document_gives_fatal_report(xsd):
    report = xsd.validate('<livre id="7"><titre>Dune</livre>')
    assert report.is_valid is False
    assert report.issues[0].severity == "fatal"
    assert report.issues[0].line == 1


def test_xsd_report_is_truncated():
    validator = XsdValidator(XSD_LIST, max_issues=2)
    report = validator.validate("<nums><n>a</n><n>b</n><n>c</n><n>d</n></nums>")
    assert report.is_valid is False
    assert len(report.issues) == 2
    assert report.truncated is True


def test_xsd_rejects_non_schema_document():
    with pytest.raises(InvalidSchemaError):
        XsdValidator(b"<root/>")


def test_xsd_rejects_malformed_schema():
    with pytest.raises(InvalidSchemaError):
        XsdValidator(b"<xs:schema")


def test_xsd_blocks_external_schema_location():
    evil = (
        b'<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema">'
        b'<xs:include schemaLocation="file:///etc/passwd"/></xs:schema>'
    )
    with pytest.raises(SecurityViolationError):
        XsdValidator(evil)


def test_xsd_security_errors_on_document_propagate(xsd):
    xml = '<!DOCTYPE livre [<!ENTITY e "x">]><livre id="7"/>'
    with pytest.raises(SecurityViolationError):
        xsd.validate(xml)


# --- DTD -------------------------------------------------------------------

def test_dtd_valid_document(dtd):
    report = dtd.validate('<livre id="7"><titre>Dune</titre></livre>')
    assert report.is_valid is True


def test_dtd_missing_required_attribute(dtd):
    report = dtd.validate("<livre><titre>Dune</titre></livre>")
    assert report.is_valid is False
    assert any("id" in issue.message for issue in report.issues)


def test_dtd_unexpected_element(dtd):
    report = dtd.validate('<livre id="7"><auteur>X</auteur></livre>')
    assert report.is_valid is False
    assert report.issues


def test_dtd_external_reference_is_blocked():
    evil = '<!ENTITY % ext SYSTEM "file:///etc/passwd">'
    with pytest.raises(SecurityViolationError):
        DtdValidator(evil)

def test_dtd_must_be_utf8():
    with pytest.raises(InvalidSchemaError):
        DtdValidator("<!-- é -->".encode("latin-1"))


def test_dtd_over_size_limit_is_rejected():
    with pytest.raises(InputTooLargeError):
        DtdValidator("<!-- " + "x" * 1_000_001 + " -->")


def test_dtd_with_a_syntax_error_is_rejected():
    with pytest.raises(InvalidSchemaError):
        DtdValidator("<!ELEMENT livre (titre,")


def test_dtd_malformed_document_gives_fatal_report(dtd):
    report = dtd.validate('<livre id="7"><titre>Dune</livre>')
    assert report.is_valid is False
    assert report.issues[0].severity == "fatal"