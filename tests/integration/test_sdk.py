import json

import httpx
import pytest
from fastapi.testclient import TestClient

from xml2json.api.main import create_app
from xml2json.sdk import (
    ApiError,
    ConnectionFailedError,
    Schema,
    StreamInterruptedError,
    Xml2JsonClient,
)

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
CATALOG = (
    b'<catalog><product id="1"><name>A</name></product>'
    b'<product id="2"><name>B</name></product></catalog>'
)


@pytest.fixture
def client() -> Xml2JsonClient:
    return Xml2JsonClient(http_client=TestClient(create_app()))


def write(tmp_path, name: str, content: str | bytes):
    path = tmp_path / name
    if isinstance(content, str):
        path.write_text(content, encoding="utf-8")
    else:
        path.write_bytes(content)
    return path


def test_health(client):
    assert client.health() == {"status": "ok"}


def test_convert_returns_a_typed_response(client):
    response = client.convert(VALID)
    assert response.data == {"livre": {"@id": "7", "titre": "Dune"}}
    assert response.validation is None
    assert response.duration_ms >= 0


def test_convert_accepts_options_given_as_sets(client):
    response = client.convert("<l><a>1</a></l>", options={"force_list": {"a"}})
    assert response.data == {"l": {"a": ["1"]}}


def test_convert_with_schema_reports_problems_without_raising(client):
    response = client.convert(MISSING_ID, schema=Schema.xsd(XSD))
    assert response.validation.is_valid is False
    assert response.validation.issues[0].severity == "error"


def test_strict_mode_raises_an_api_error_with_details(client):
    with pytest.raises(ApiError) as info:
        client.convert(MISSING_ID, schema=Schema.xsd(XSD), strict=True)
    assert info.value.status_code == 422
    assert info.value.code == "schema_validation_error"
    assert len(info.value.details["issues"]) > 0


def test_malformed_xml_raises_an_api_error_with_position(client):
    with pytest.raises(ApiError) as info:
        client.convert("<a><b></a>")
    assert info.value.status_code == 400
    assert info.value.code == "xml_syntax_error"
    assert info.value.details["line"] == 1


def test_validate_returns_a_report(client):
    assert client.validate(VALID, Schema.xsd(XSD)).is_valid is True
    assert client.validate(MISSING_ID, Schema.xsd(XSD)).is_valid is False


def test_convert_file_with_a_schema_file(client, tmp_path):
    xml = write(tmp_path, "livre.xml", VALID)
    xsd = write(tmp_path, "livre.xsd", XSD)
    response = client.convert_file(xml, schema_path=xsd)
    assert response.validation.is_valid is True
    assert response.data["livre"]["titre"] == "Dune"


def test_validate_file(client, tmp_path):
    xml = write(tmp_path, "livre.xml", MISSING_ID)
    xsd = write(tmp_path, "livre.xsd", XSD)
    assert client.validate_file(xml, xsd).is_valid is False


def test_convert_file_to_writes_a_json_file(client, tmp_path):
    xml = write(tmp_path, "livre.xml", VALID)
    target = client.convert_file_to(xml, tmp_path / "out.json")
    assert json.loads(target.read_text(encoding="utf-8")) == {
        "livre": {"@id": "7", "titre": "Dune"}
    }


def test_stream_records_yields_one_record_per_element(client, tmp_path):
    path = write(tmp_path, "catalog.xml", CATALOG)
    assert list(client.stream_records(path, "product")) == [
        {"@id": "1", "name": "A"},
        {"@id": "2", "name": "B"},
    ]


def test_stream_early_error_raises_an_api_error(client, tmp_path):
    path = write(tmp_path, "bad.xml", b"<r><p>1</p><b></r>")
    with pytest.raises(ApiError) as info:
        list(client.stream_records(path, "p"))
    assert info.value.status_code == 400


def test_stream_late_error_raises_after_the_records(client, tmp_path):
    path = write(tmp_path, "cut.xml", b"<r>" + b"<p>1</p>" * 20000)
    received = []
    with pytest.raises(StreamInterruptedError) as info:
        for record in client.stream_records(path, "p"):
            received.append(record)
    assert len(received) > 10000
    assert info.value.code == "xml_syntax_error"


def test_schema_from_file_infers_the_kind(tmp_path):
    write(tmp_path, "a.dtd", "<!ELEMENT a EMPTY>")
    assert Schema.from_file(tmp_path / "a.dtd").kind == "dtd"
    with pytest.raises(ValueError):
        Schema.from_file(tmp_path / "a.txt")


def test_unreachable_service_raises_connection_failed():
    with Xml2JsonClient("http://127.0.0.1:9", timeout=1.0) as unreachable:
        with pytest.raises(ConnectionFailedError):
            unreachable.health()


def test_non_json_errors_are_wrapped():
    transport = httpx.MockTransport(lambda request: httpx.Response(502, text="Bad Gateway"))
    http = httpx.Client(base_url="http://x", transport=transport)
    with pytest.raises(ApiError) as info:
        Xml2JsonClient(http_client=http).health()
    assert info.value.status_code == 502
    assert info.value.code == "http_error"


def test_injected_http_client_is_not_closed_by_the_context_manager():
    http = TestClient(create_app())
    with Xml2JsonClient(http_client=http):
        pass
    assert not http.is_closed