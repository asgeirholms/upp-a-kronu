"""The rules file is well formed, and both documents show the same figures and status."""
import datetime
import os
import re

import pytest

import common

YEARS = (2026, 2027)
RULES = {y: common.read_json(os.path.join(common.WORKSPACE, "rules", f"is-{y}.json")) for y in YEARS}
ENTRIES = RULES[2027]["entries"]  # the year the documents cover
KEYS = {"id", "topic", "title_is", "title_en", "value", "unit", "effective", "status", "sources",
        "checked"}
LABELS = {
    "is": {"enacted": "Lög", "published": "Birt", "unchanged": "Óbreytt",
           "unconfirmed": "Óstaðfest", "proposed": "Í undirbúningi"},
    "en": {"enacted": "Law", "published": "Published", "unchanged": "Unchanged",
           "unconfirmed": "Unconfirmed", "proposed": "Proposed"},
}
DOCS = {"is": "skattar-2027.md", "en": "tax-2027.md"}


def read_doc(lang):
    with open(os.path.join(common.WORKSPACE, "docs", DOCS[lang]), encoding="utf-8") as f:
        return f.read()


def number(value, lang):
    text = f"{value:,.2f}".rstrip("0").rstrip(".")
    return text.translate(str.maketrans(",.", ".,")) if lang == "is" else text


@pytest.mark.parametrize("year", YEARS)
def test_shape(year):
    rules = RULES[year]
    assert (rules["year"], rules["country"]) == (year, "IS")
    assert len({e["id"] for e in rules["entries"]}) == len(rules["entries"])
    for entry in rules["entries"]:
        assert set(entry) == KEYS | {f"value_{year - 1}"}, entry["id"]
        assert entry["status"] in LABELS["is"], entry["id"]
        assert entry["sources"] and all(s.startswith("https://") for s in entry["sources"])
        datetime.date.fromisoformat(entry["checked"])
        if entry["effective"]:
            datetime.date.fromisoformat(entry["effective"])


@pytest.mark.parametrize("year", YEARS)
def test_unchanged_entries_have_the_same_value_as_the_year_before(year):
    for entry in RULES[year]["entries"]:
        if entry["status"] == "unchanged" and entry["unit"] != "date":
            assert entry["value"] == entry[f"value_{year - 1}"], entry["id"]


@pytest.mark.parametrize("year", YEARS)
def test_a_missing_value_is_never_presented_as_settled(year):
    for entry in RULES[year]["entries"]:
        if entry["value"] is None:
            assert entry["status"] in ("unconfirmed", "proposed"), entry["id"]


def test_the_two_files_agree_on_the_2026_figures():
    in_2026 = {e["id"]: e["value"] for e in RULES[2026]["entries"]}
    # Act 100/2026 changed the accounts limits from financial year 2026. There value_2026 in the 2027
    # file is the old limit, as docs/tax-2027.md explains.
    shared = [e for e in ENTRIES if e["id"] in in_2026 and not e["id"].startswith("accounts-")]
    assert len(shared) > 60
    for entry in shared:
        assert entry["value_2026"] == in_2026[entry["id"]], entry["id"]


@pytest.mark.parametrize("lang", ["is", "en"])
def test_document_rows_match_the_rules_file(lang):
    doc = read_doc(lang)
    rows = {line.split("|")[1].strip(): line for line in doc.splitlines() if line.startswith("| ")}
    for entry in ENTRIES:
        row = rows.get(entry[f"title_{lang}"])
        assert row, entry["id"]
        cells = [c.strip() for c in row.split("|")]
        assert cells[4] == LABELS[lang][entry["status"]], entry["id"]
        assert set(re.findall(r"\]\((https://[^)]+)\)", cells[5])) == set(entry["sources"])
        if isinstance(entry["value"], (int, float)):
            assert cells[2].startswith(number(entry["value"], lang)), entry["id"]
        if entry["status"] == "unconfirmed" and entry["value"] is not None:
            assert {"is": "ekki staðfest", "en": "not confirmed"}[lang] in cells[2]


def test_documents_say_they_are_not_advice():
    icelandic, english = read_doc("is")[:900], read_doc("en")[:900]
    assert "ekki bókarar eða skattaráðgjafar" in icelandic and "Þú berð ábyrgð" in icelandic
    assert "not accountants or tax advisers" in english and "You are responsible" in english
