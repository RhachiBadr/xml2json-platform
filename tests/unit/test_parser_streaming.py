from io import BytesIO

import pytest

from xml2json.core.exceptions import (
    InputTooLargeError,
    SecurityViolationError,
    XmlSyntaxError,
)
from xml2json.core.parser import SecureXmlParser


def events_of(xml: bytes, **kwargs):
    parser = kwargs.pop("parser", SecureXmlParser())
    return [(event, el.tag) for event, el in parser.iterparse(BytesIO(xml), **kwargs)]


def test_iterparse_yields_start_and_end_events():
    assert events_of(b"<a><b/></a>") == [
        ("start", "a"), ("start", "b"), ("end", "b"), ("end", "a"),
    ]


def test_chunk_boundaries_do_not_change_the_events():
    xml = b'<root a="1"><item>x</item><item>y</item></root>'
    assert events_of(xml, chunk_size=7) == events_of(xml)


def test_malformed_xml_raises_syntax_error():
    with pytest.raises(XmlSyntaxError):
        events_of(b"<r><a>1</a><b></r>")


def test_truncated_document_raises_syntax_error():
    with pytest.raises(XmlSyntaxError):
        events_of(b"<r><a>1</a>")


def test_empty_stream_raises_syntax_error():
    with pytest.raises(XmlSyntaxError):
        events_of(b"")


def test_stream_over_limit_is_rejected():
    parser = SecureXmlParser(max_bytes=10)
    with pytest.raises(InputTooLargeError):
        events_of(b"<a>" + b"x" * 100 + b"</a>", parser=parser)


def test_entity_declaration_is_blocked_in_streaming_mode():
    xml = b'<!DOCTYPE r [<!ENTITY e "x">]><r>&e;</r>'
    with pytest.raises(SecurityViolationError):
        events_of(xml)