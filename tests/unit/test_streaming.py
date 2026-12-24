import json
from io import BytesIO, StringIO

from lxml import etree

from xml2json.core.options import ConversionOptions
from xml2json.core.parser import SecureXmlParser
from xml2json.core.streaming import (
    StreamingConverter,
    release_element,
    write_json_array,
    write_ndjson,
)
from xml2json.core.tree_converter import TreeConverter

CATALOG = b"""<catalog>
  <meta>x</meta>
  <product id="1"><name>A</name><tag>t1</tag><tag>t2</tag></product>
  <product id="2"><name>B</name></product>
</catalog>"""


def records_of(xml: bytes, tag: str, options=None):
    return list(StreamingConverter().iter_records(BytesIO(xml), tag, options))


def test_records_match_the_tree_conversion():
    expected = TreeConverter().convert(CATALOG)["catalog"]["product"]
    assert records_of(CATALOG, "product") == expected


def test_options_are_applied_to_records():
    records = records_of(CATALOG, "product", ConversionOptions(attr_prefix="_"))
    assert records[0]["_id"] == "1"


def test_plain_tag_matches_the_local_name_in_a_default_namespace():
    xml = b'<c xmlns="http://x"><p id="1"/><p id="2"/></c>'
    assert records_of(xml, "p") == [{"@id": "1"}, {"@id": "2"}]


def test_namespaced_tag_can_be_matched_exactly():
    xml = b'<c xmlns="http://x"><p id="1"/></c>'
    assert records_of(xml, "{http://x}p") == [{"@id": "1"}]


def test_nested_records_only_yield_the_outermost():
    assert records_of(b"<r><a><a>1</a></a></r>", "a") == [{"a": "1"}]


def test_no_matching_element_gives_no_records():
    assert records_of(CATALOG, "inexistant") == []


def test_release_element_removes_processed_siblings():
    root = etree.fromstring("<r><a/><b/><c>text</c></r>")
    release_element(root[2])
    assert [child.tag for child in root] == ["c"]
    assert root[0].text is None


def test_write_json_array():
    out = StringIO()
    count = write_json_array([{"a": 1}, {"b": "é"}], out)
    assert count == 2
    assert json.loads(out.getvalue()) == [{"a": 1}, {"b": "é"}]


def test_write_json_array_with_no_records():
    out = StringIO()
    assert write_json_array([], out) == 0
    assert out.getvalue() == "[]"


def test_write_ndjson_one_record_per_line():
    out = StringIO()
    count = write_ndjson([{"a": 1}, {"b": "é"}], out)
    assert count == 2
    assert [json.loads(line) for line in out.getvalue().splitlines()] == [{"a": 1}, {"b": "é"}]
    assert "é" in out.getvalue()

class SpyParser(SecureXmlParser):
    """Garde une référence à la racine pour observer sa taille."""

    root = None

    def iterparse(self, stream, **kwargs):
        for event, el in super().iterparse(stream, **kwargs):
            if self.root is None:
                self.root = el
            yield event, el


def test_processed_records_are_released_from_the_tree():
    xml = b"<r>" + b"<p><a>1</a></p>" * 20000 + b"</r>"
    parser = SpyParser()
    sizes = [
        len(parser.root)
        for _ in StreamingConverter(parser).iter_records(BytesIO(xml), "p")
    ]
    assert len(sizes) == 20000
    # Sans libération, la racine garderait ses 20 000 enfants.
    assert max(sizes) < 10000