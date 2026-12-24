import pytest
from fastapi.testclient import TestClient

from xml2json.api.main import create_app
from xml2json.config import Settings
from xml2json.core.exceptions import XmlJsonError

XSD = """<?xml version="1.0"?>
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

VALID = '<livre id="7"><titre>Dune</titre></livre>'
MISSING_ID = "<livre><titre>Dune</titre></livre>"


@pytest.fixture
def client() -> TestClient:
    return TestClient(create_app())


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_convert_simple_document(client):
    response = client.post("/api/v1/convert", json={"xml": VALID})
    assert response.status_code == 200
    body = response.json()
    assert body["data"] == {"livre": {"@id": "7", "titre": "Dune"}}
    assert body["validation"] is None


def test_convert_with_options(client):
    response = client.post(
        "/api/v1/convert",
        json={"xml": "<l><a>1</a></l>", "options": {"force_list": ["a"]}},
    )
    assert response.status_code == 200
    assert response.json()["data"] == {"l": {"a": ["1"]}}


def test_convert_non_strict_returns_report_for_invalid_document(client):
    response = client.post(
        "/api/v1/convert",
        json={"xml": MISSING_ID, "schema": {"kind": "xsd", "content": XSD}},
    )
    assert response.status_code == 200
    assert response.json()["validation"]["is_valid"] is False


def test_convert_strict_rejects_invalid_document(client):
    response = client.post(
        "/api/v1/convert",
        json={"xml": MISSING_ID, "schema": {"kind": "xsd", "content": XSD}, "strict": True},
    )
    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "schema_validation_error"
    assert len(error["details"]["issues"]) > 0


def test_convert_malformed_xml_returns_400_with_position(client):
    response = client.post("/api/v1/convert", json={"xml": "<a><b></a>"})
    assert response.status_code == 400
    error = response.json()["error"]
    assert error["code"] == "xml_syntax_error"
    assert error["details"]["line"] == 1


def test_convert_entity_declaration_is_a_security_error(client):
    xml = '<!DOCTYPE r [<!ENTITY e "x">]><r>&e;</r>'
    response = client.post("/api/v1/convert", json={"xml": xml})
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "security_violation"


def test_convert_invalid_schema_returns_422(client):
    response = client.post(
        "/api/v1/convert",
        json={"xml": VALID, "schema": {"kind": "xsd", "content": "<root/>"}},
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_schema"


def test_document_over_limit_returns_413():
    small = TestClient(create_app(settings=Settings(max_xml_bytes=50)))
    response = small.post("/api/v1/convert", json={"xml": "<a>" + "x" * 100 + "</a>"})
    assert response.status_code == 413
    assert response.json()["error"]["code"] == "input_too_large"


def test_body_over_limit_is_rejected_by_middleware():
    small = TestClient(create_app(settings=Settings(max_xml_bytes=10)))
    huge = "<a>" + "x" * (2 * 1024 * 1024) + "</a>"
    response = small.post("/api/v1/convert", json={"xml": huge})
    assert response.status_code == 413
    assert response.json()["error"]["code"] == "input_too_large"


def test_validate_valid_document(client):
    response = client.post(
        "/api/v1/validate",
        json={"xml": VALID, "schema": {"kind": "xsd", "content": XSD}},
    )
    assert response.status_code == 200
    assert response.json()["is_valid"] is True


def test_validate_invalid_document_is_still_http_200(client):
    response = client.post(
        "/api/v1/validate",
        json={"xml": MISSING_ID, "schema": {"kind": "xsd", "content": XSD}},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["is_valid"] is False
    assert len(body["issues"]) > 0


def test_invalid_option_value_uses_the_error_envelope(client):
    response = client.post(
        "/api/v1/convert",
        json={"xml": VALID, "options": {"attr_prefix": ""}},
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_request"


def test_unknown_field_is_rejected(client):
    response = client.post("/api/v1/convert", json={"xml": VALID, "foo": 1})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_request"


def test_openapi_documents_the_endpoints(client):
    response = client.get("/openapi.json")
    assert response.status_code == 200
    assert "/api/v1/convert" in response.json()["paths"]

def test_unmapped_domain_errors_default_to_400():
    class BrokenService:
        def convert(self, *args, **kwargs):
            raise XmlJsonError("boom")

    client = TestClient(create_app(service=BrokenService()))
    response = client.post("/api/v1/convert", json={"xml": "<a/>"})
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "xml_json_error"

    