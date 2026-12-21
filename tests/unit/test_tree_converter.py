import json

import pytest

from xml2json.core.exceptions import SecurityViolationError, XmlSyntaxError
from xml2json.core.options import ConversionOptions, EmptyElementAs, NamespaceMode
from xml2json.core.tree_converter import TreeConverter


@pytest.fixture
def conv() -> TreeConverter:
    return TreeConverter()


def test_attributes_and_children(conv):
    out = conv.convert('<livre id="7"><titre>Dune</titre></livre>')
    assert out == {"livre": {"@id": "7", "titre": "Dune"}}


def test_attribute_and_text_on_same_element(conv):
    out = conv.convert('<titre lang="fr">Dune</titre>')
    assert out == {"titre": {"@lang": "fr", "#text": "Dune"}}


def test_repeated_elements_become_a_list(conv):
    out = conv.convert("<l><a>1</a><a>2</a></l>")
    assert out == {"l": {"a": ["1", "2"]}}


def test_single_element_is_scalar_by_default(conv):
    assert conv.convert("<l><a>1</a></l>") == {"l": {"a": "1"}}


def test_force_list_makes_single_element_a_list(conv):
    opts = ConversionOptions(force_list=["a"])
    assert conv.convert("<l><a>1</a></l>", opts) == {"l": {"a": ["1"]}}


@pytest.mark.parametrize(
    "mode, expected",
    [
        (EmptyElementAs.NULL, None),
        (EmptyElementAs.EMPTY_STRING, ""),
        (EmptyElementAs.EMPTY_OBJECT, {}),
    ],
)
def test_empty_element_policy(conv, mode, expected):
    out = conv.convert("<r><a/></r>", ConversionOptions(empty_as=mode))
    assert out == {"r": {"a": expected}}


def test_pretty_printed_whitespace_is_ignored(conv):
    xml = "<r>\n  <a>1</a>\n  <b>2</b>\n</r>"
    assert conv.convert(xml) == {"r": {"a": "1", "b": "2"}}


def test_mixed_content_text_goes_to_text_key(conv):
    out = conv.convert("<p>Bonjour <b>toi</b> !</p>")
    assert out == {"p": {"b": "toi", "#text": "Bonjour !"}}


def test_comments_are_ignored(conv):
    assert conv.convert("<r><!-- note --><a>1</a></r>") == {"r": {"a": "1"}}


def test_custom_attribute_prefix(conv):
    out = conv.convert('<a id="1"/>', ConversionOptions(attr_prefix="_"))
    assert out == {"a": {"_id": "1"}}


NS_XML = '<root xmlns:b="http://b.org/ns"><b:item>1</b:item></root>'


@pytest.mark.parametrize(
    "mode, key",
    [
        (NamespaceMode.PREFIX, "b:item"),
        (NamespaceMode.URI, "{http://b.org/ns}item"),
        (NamespaceMode.STRIP, "item"),
    ],
)
def test_namespace_modes(conv, mode, key):
    out = conv.convert(NS_XML, ConversionOptions(namespace_mode=mode))
    assert out == {"root": {key: "1"}}


def test_default_namespace_has_no_prefix(conv):
    out = conv.convert('<root xmlns="http://d.org"><item/></root>')
    assert out == {"root": {"item": None}}


def test_namespaced_attribute(conv):
    out = conv.convert('<r xmlns:x="http://x"><a x:id="1"/></r>')
    assert out == {"r": {"a": {"@x:id": "1"}}}


def test_result_is_json_serializable(conv):
    out = conv.convert('<l><a n="1">é</a><a/></l>')
    assert json.loads(json.dumps(out, ensure_ascii=False)) == out


def test_syntax_errors_propagate(conv):
    with pytest.raises(XmlSyntaxError):
        conv.convert("<a><b></a>")


def test_security_rules_apply_through_the_converter(conv):
    xml = '<!DOCTYPE r [<!ENTITY e "x">]><r>&e;</r>'
    with pytest.raises(SecurityViolationError):
        conv.convert(xml)