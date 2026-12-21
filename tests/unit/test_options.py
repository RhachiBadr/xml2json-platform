import pytest
from pydantic import ValidationError

from xml2json.core.options import ConversionOptions, EmptyElementAs


def test_defaults():
    o = ConversionOptions()
    assert o.attr_prefix == "@"
    assert o.text_key == "#text"
    assert o.empty_as is EmptyElementAs.NULL
    assert o.coerce_types is False


def test_unknown_field_is_rejected():
    with pytest.raises(ValidationError):
        ConversionOptions(attr_prefx="@")


def test_empty_prefix_is_rejected():
    with pytest.raises(ValidationError):
        ConversionOptions(attr_prefix="")


def test_text_key_cannot_start_with_prefix():
    with pytest.raises(ValidationError):
        ConversionOptions(attr_prefix="#", text_key="#text")


def test_options_are_immutable():
    o = ConversionOptions()
    with pytest.raises(ValidationError):
        o.attr_prefix = "_"


def test_force_list_accepts_a_list():
    o = ConversionOptions(force_list=["item", "item"])
    assert o.force_list == frozenset({"item"})