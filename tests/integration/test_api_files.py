import json

import pytest
from fastapi.testclient import TestClient

from xml2json.api.main import create_app
from xml2json.config import Settings

XSD = b"""<?xml version="1.0"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema">
  <xs:element name="livre">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="titre" type="xs:string"/>
      </xs:sequence>
      <xs:attribute name="id" type="xs:integer" use="required"/>
    </xs:complexType>
  </xs:element>
</xs:schema>"""

VALID = b'<livre id="7"><titre>Dune</titre></livre>'
MISSING_ID = b"<livre><titre>Dune</titre></livre>"
URL = "/api/v1/convert/file"


@pytest.fixture
def client() -> TestClient:
    return TestClient(create_app())


def xml_file(content: bytes = VALID, name: str = "livre.xml"):
    return ("file", (name, content, "application/xml"))


def schema_file(content: bytes = XSD, name: str = "livre.xsd"):
    return ("schema_file", (name, content, "application/xml"))


def test_upload_converts_a_file(client):
    response = client.post(URL, files=[xml_file()])
    assert response.status_code == 200
    assert response.json()["data"] == {"livre": {"@id": "7", "titre": "Dune"}}


def test_upload_respects_declared_encoding(client):
    xml = '<?xml version="1.0" encoding="ISO-8859-1"?><a>é</a>'.encode("latin-1")
    response = client.post(URL, files=[xml_file(xml)])
    assert response.status_code == 200
    assert response.json()["data"] == {"a": "é"}


def test_upload_with_schema_non_strict_reports_problems(client):
    response = client.post(URL, files=[xml_file(MISSING_ID), schema_file()])
    assert response.status_code == 200
    assert response.json()["validation"]["is_valid"] is False


def test_upload_with_schema_strict_is_rejected(client):
    response = client.post(
        URL, files=[xml_file(MISSING_ID), schema_file()], data={"strict": "true"}
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "schema_validation_error"


def test_schema_with_unknown_extension_is_rejected(client):
    response = client.post(URL, files=[xml_file(), schema_file(name="schema.txt")])
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_schema"


def test_options_are_read_from_a_json_form_field(client):
    response = client.post(
        URL,
        files=[xml_file(b'<a id="1"/>')],
        data={"options": '{"attr_prefix": "_"}'},
    )
    assert response.status_code == 200
    assert response.json()["data"] == {"a": {"_id": "1"}}


def test_invalid_options_json_is_rejected(client):
    response = client.post(URL, files=[xml_file()], data={"options": "pas du json"})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_request"


@pytest.mark.parametrize(
    "original, expected",
    [
        ("mon livre!.xml", "mon_livre_.json"),
        ("../../secret.xml", "secret.json"),
    ],
)
def test_download_returns_a_sanitized_json_attachment(client, original, expected):
    response = client.post(
        URL, files=[xml_file(name=original)], params={"download": "true"}
    )
    assert response.status_code == 200
    assert response.headers["content-disposition"] == f'attachment; filename="{expected}"'
    assert json.loads(response.content) == {"livre": {"@id": "7", "titre": "Dune"}}


def test_file_over_limit_returns_413():
    small = TestClient(create_app(settings=Settings(max_xml_bytes=50)))
    response = small.post(URL, files=[xml_file(b"<a>" + b"x" * 100 + b"</a>")])
    assert response.status_code == 413
    assert response.json()["error"]["code"] == "input_too_large"


def test_entity_declaration_in_upload_is_blocked(client):
    xml = b'<!DOCTYPE r [<!ENTITY e "x">]><r>&e;</r>'
    response = client.post(URL, files=[xml_file(xml)])
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "security_violation"


def test_missing_file_field_uses_the_error_envelope(client):
    response = client.post(URL, data={"strict": "true"})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_request"


def test_validate_file_valid_and_invalid(client):
    ok = client.post("/api/v1/validate/file", files=[xml_file(), schema_file()])
    assert ok.status_code == 200
    assert ok.json()["is_valid"] is True

    ko = client.post("/api/v1/validate/file", files=[xml_file(MISSING_ID), schema_file()])
    assert ko.status_code == 200
    assert ko.json()["is_valid"] is False