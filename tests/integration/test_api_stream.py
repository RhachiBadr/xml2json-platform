import json

import pytest
from fastapi.testclient import TestClient

from xml2json.api.main import create_app
from xml2json.config import Settings

URL = "/api/v1/convert/stream"

CATALOG = (
    b'<catalog><product id="1"><name>A</name></product>'
    b'<product id="2"><name>B</name></product></catalog>'
)


@pytest.fixture
def client() -> TestClient:
    return TestClient(create_app())


def post(client, xml: bytes, **form):
    return client.post(
        URL, files={"file": ("big.xml", xml, "application/xml")}, data=form
    )


def test_streams_one_json_line_per_record(client):
    response = post(client, CATALOG, record_tag="product")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/x-ndjson")
    lines = [json.loads(line) for line in response.text.splitlines()]
    assert lines == [{"@id": "1", "name": "A"}, {"@id": "2", "name": "B"}]


def test_options_are_applied(client):
    response = post(client, CATALOG, record_tag="product", options='{"attr_prefix": "_"}')
    first = json.loads(response.text.splitlines()[0])
    assert first["_id"] == "1"


def test_invalid_options_are_rejected_before_streaming(client):
    response = post(client, CATALOG, record_tag="product", options="pas du json")
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_request"


def test_no_matching_record_gives_an_empty_stream(client):
    response = post(client, CATALOG, record_tag="inexistant")
    assert response.status_code == 200
    assert response.text == ""


def test_early_syntax_error_is_a_real_http_error(client):
    response = post(client, b"<r><p>1</p><b></r>", record_tag="p")
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "xml_syntax_error"


def test_entity_declaration_is_blocked(client):
    xml = b'<!DOCTYPE r [<!ENTITY e "x">]><r><p>&e;</p></r>'
    response = post(client, xml, record_tag="p")
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "security_violation"


def test_missing_record_tag_uses_the_error_envelope(client):
    response = post(client, CATALOG)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_request"


def test_file_over_the_stream_limit_returns_413():
    small = TestClient(create_app(settings=Settings(max_stream_bytes=50)))
    response = post(small, b"<r>" + b"<p>1</p>" * 20 + b"</r>", record_tag="p")
    assert response.status_code == 413
    assert response.json()["error"]["code"] == "input_too_large"


def test_late_error_is_reported_on_the_last_line(client):
    xml = b"<r>" + b"<p>1</p>" * 20000          # document jamais fermé
    response = post(client, xml, record_tag="p")
    assert response.status_code == 200
    lines = response.text.splitlines()
    assert len(lines) > 10000
    assert json.loads(lines[0]) == "1"
    assert json.loads(lines[-1])["error"]["code"] == "xml_syntax_error"


def test_lines_are_grouped_into_large_chunks():
    from io import BytesIO

    from xml2json.api.routers.stream import _EMPTY, _ndjson_chunks

    stream = BytesIO()
    chunks = list(_ndjson_chunks(_EMPTY, iter([{"a": 1}] * 10000), stream))

    assert len(chunks) < 20
    assert "".join(chunks).count("\n") == 10000
    assert stream.closed
    