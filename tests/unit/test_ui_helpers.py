import pytest

from xml2json.sdk import ValidationIssue, ValidationReport
from xml2json.ui.helpers import (
    build_options,
    format_size,
    issues_to_rows,
    json_download_name,
    should_preview,
    status_badge,
)

BASE = dict(attr_prefix="@", text_key="#text", namespace_mode="prefix", empty_as="null")


def test_build_options_cleans_the_force_list():
    options = build_options(**BASE, force_list_text=" item, tag ,, item ")
    assert options["force_list"] == ["item", "tag"]
    assert options["attr_prefix"] == "@"


def test_build_options_accepts_an_empty_force_list():
    assert build_options(**BASE, force_list_text="")["force_list"] == []


def test_issues_are_turned_into_table_rows():
    report = ValidationReport(
        is_valid=False,
        issues=(ValidationIssue("error", "Mauvais type", line=3, path="/livre/pages"),),
    )
    assert issues_to_rows(report) == [
        {
            "gravité": "error",
            "ligne": 3,
            "colonne": 0,
            "message": "Mauvais type",
            "chemin": "/livre/pages",
        }
    ]


def test_a_missing_path_becomes_an_empty_cell():
    report = ValidationReport(is_valid=False, issues=(ValidationIssue("fatal", "XML mal formé"),))
    assert issues_to_rows(report)[0]["chemin"] == ""


@pytest.mark.parametrize(
    "original, expected",
    [
        ("mon livre!.xml", "mon_livre_.json"),
        ("../../secret.xml", "secret.json"),
        ("", "result.json"),
    ],
)
def test_json_download_name_is_sanitized(original, expected):
    assert json_download_name(original) == expected


def test_large_documents_are_not_previewed():
    assert should_preview(1_000) is True
    assert should_preview(10_000_000) is False

def test_status_badge_reflects_the_connection_state():
    assert 'class="status ok"' in status_badge(True)
    assert "Service connecté" in status_badge(True)
    assert 'class="status ko"' in status_badge(False)
    assert "injoignable" in status_badge(False)


@pytest.mark.parametrize(
    "size, expected",
    [(0, "0 o"), (1023, "1023 o"), (2048, "2,0 Ko"), (1_572_864, "1,5 Mo")],
)
def test_format_size_uses_french_decimals(size, expected):
    assert format_size(size) == expected