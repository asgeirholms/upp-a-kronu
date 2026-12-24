import datetime
import os
import re
import sys
import xml.etree.ElementTree as ET
import zipfile

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
from parse_card_xlsx import load_rows
from xlsx_writer import write_xlsx


def write(tmp_path, rows, headers=("a", "b", "c"), sheet="Fix list"):
    path = str(tmp_path / "out.xlsx")
    write_xlsx(path, list(headers), rows, sheet=sheet)
    with zipfile.ZipFile(path) as z:
        parts = {n: z.read(n).decode("utf-8") for n in z.namelist()}
    for text in parts.values():
        ET.fromstring(text.encode("utf-8"))
    return path, parts


def number_format(parts, ref):
    style = int(re.search(rf'<c r="{ref}"[^>]* s="(\d+)"', parts["xl/worksheets/sheet1.xml"]).group(1))
    cell_xfs = parts["xl/styles.xml"].split("<cellXfs")[1]
    format_id = re.findall(r'<xf numFmtId="(\d+)"', cell_xfs)[style]
    return dict(re.findall(r'numFmtId="(\d+)" formatCode="([^"]+)"', parts["xl/styles.xml"])).get(format_id)


def test_nan_and_infinity_become_blank(tmp_path):
    path, parts = write(tmp_path, [[float("nan"), float("inf"), 5]])
    assert "nan" not in parts["xl/worksheets/sheet1.xml"] and "inf<" not in parts["xl/worksheets/sheet1.xml"]
    assert load_rows(path)[1][1] == {"C": 5.0}


def test_control_characters_and_markup(tmp_path):
    path, _ = write(tmp_path, [["a\x00\x0bb", "<Þ & \"æ\">", "=1+1"]])
    assert load_rows(path)[1][1] == {"A": "ab", "B": "<Þ & \"æ\">", "C": "=1+1"}


@pytest.mark.parametrize("name,expected", [
    ('Fix "list"', 'Fix "list"'), ("a/b\\c:d*e?f[g]", "a-b-c-d-e-f-g-"), ("x" * 40, "x" * 31),
    ("'quoted'", "quoted"), ("", "Sheet1")])
def test_sheet_name_is_valid(tmp_path, name, expected):
    _, parts = write(tmp_path, [[1]], sheet=name)
    sheet = next(e for e in ET.fromstring(parts["xl/workbook.xml"].encode()).iter() if e.tag.endswith("}sheet"))
    assert sheet.get("name") == expected


def test_dates_are_real_dates(tmp_path):
    path, parts = write(tmp_path, [["2026-01-05", datetime.date(2026, 1, 6), datetime.datetime(2026, 1, 7, 12)],
                                   ["2026-02-30", "see 2026-01-05", None]])
    sheet = parts["xl/worksheets/sheet1.xml"]
    assert '<v>46027</v>' in sheet and '<v>46029.5</v>' in sheet
    assert number_format(parts, "A2") == "yyyy-mm-dd"
    rows = load_rows(path)
    assert rows[1][1] == {"A": "2026-01-05", "B": "2026-01-06", "C": "2026-01-07"}
    assert rows[2][1] == {"A": "2026-02-30", "B": "see 2026-01-05"}


def test_decimals_are_visible(tmp_path):
    _, parts = write(tmp_path, [[1234.56, 1235, 1235.0]])
    assert number_format(parts, "A2") == "#,##0.00"
    assert number_format(parts, "B2") == number_format(parts, "C2") == "#,##0"


def test_overlong_text_is_cut_to_excels_limit(tmp_path):
    path, _ = write(tmp_path, [["x" * 40000]])
    assert len(load_rows(path)[1][1]["A"]) == 32767
