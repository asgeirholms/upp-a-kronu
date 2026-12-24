"""All names, numbers and accounts here are invented."""
import json
import os
import re
import sys
import zipfile
from xml.sax.saxutils import escape

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import parse_bank_xml
import parse_card_xlsx
import parse_table

NEW_KEYS = {"amount_currency", "foreign_currency", "foreign_amount"}


# ---------- synthetic files ----------

def bank_xml(records, acct="000000", encoding="iso-8859-1", declare=True, prolog=""):
    body = "".join("<Faerslur>" + "".join(f"<{k}>{escape(v)}</{k}>" for k, v in r.items()) + "</Faerslur>"
                   for r in records)
    head = f'<?xml version="1.0" encoding="{encoding}"?>' if declare else ""
    return (f"{head}{prolog}<Yfirlit><HeaderInfo><Reikningur>{acct}</Reikningur></HeaderInfo>{body}</Yfirlit>"
            ).encode(encoding)


def rec(id, date, amount, balance=None, **more):
    r = {"Radnumer": id, "Dagsetning": date, "Upphaed": amount}
    if balance is not None:
        r["Stada"] = balance
    return {**r, **more}


def card_xlsx(path, rows, formats=(), sheet="Kreditkortayfirlit", date1904=False):
    """rows: {row number: {col: value or (value, style)}}. Style 1 is a date, style 2+n is formats[n]."""
    ns = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    rel = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"

    def cell(ref, value):
        value, style = value if isinstance(value, tuple) else (value, 0)
        if value is None:
            return f'<c r="{ref}" s="{style}"/>'
        if isinstance(value, str):
            return f'<c r="{ref}" s="{style}" t="inlineStr"><is><t>{escape(value)}</t></is></c>'
        return f'<c r="{ref}" s="{style}"><v>{value}</v></c>'
    data = "".join(f'<row r="{n}">' + "".join(cell(f"{c}{n}", v) for c, v in cells.items()) + "</row>"
                   for n, cells in rows.items())
    fmts = "".join(f'<numFmt numFmtId="{170 + i}" formatCode="{escape(f, {chr(34): "&quot;"})}"/>'
                   for i, f in enumerate(formats))
    xfs = '<xf numFmtId="0"/><xf numFmtId="14"/>' + "".join(f'<xf numFmtId="{170 + i}"/>' for i in range(len(formats)))
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("xl/workbook.xml", f'<workbook xmlns="{ns}" xmlns:r="{rel}"><workbookPr date1904="{int(date1904)}"/>'
                                      f'<sheets><sheet name="{sheet}" sheetId="1" r:id="rId1"/></sheets></workbook>')
        z.writestr("xl/_rels/workbook.xml.rels", '<Relationships><Relationship Id="rId1" Target="worksheets/sheet1.xml"/></Relationships>')
        z.writestr("xl/styles.xml", f'<styleSheet xmlns="{ns}"><numFmts>{fmts}</numFmts><cellXfs>{xfs}</cellXfs></styleSheet>')
        z.writestr("xl/worksheets/sheet1.xml", f'<worksheet xmlns="{ns}"><sheetData>{data}</sheetData></worksheet>')
    return str(path)


HEADER = dict(zip("ABCDEFG", ["Dags", "Lýsing", "Gengi", "Erlend", "Upphæð", "Heimild", "Texti"]))


def purchase(date=(46027, 1), desc="Prufubúð", amount=-1000, **cells):
    return {"A": date, "B": desc, "E": amount, **cells}


def save(path, data):
    path.write_bytes(data)
    return str(path)


def run_bank(tmp_path, *files):
    out = tmp_path / "out"
    code = parse_bank_xml.main(["--out", str(out), *files])
    return code, {p.name: json.loads(p.read_text(encoding="utf-8")) for p in out.glob("*")} if out.exists() else {}


# ---------- unchanged output for valid files ----------
# Expected values were produced by the scripts in the first commit (e7897b4), before this rewrite.

OLD_BANK = json.loads("""{"account": "000000", "source_file": "old.xml", "count": 3, "transactions": [
 {"id": "101", "date": "2026-01-05", "value_date": "2026-01-06", "amount": -1234.5, "balance": 8765.5, "description": "Greiðsla", "text": "Þjónusta", "counterparty": "Prufa ehf.", "kennitala": "0000000000", "reference": "T1", "invoice_no": "9", "trans_key": "01", "text_key": "02", "currency": "ISK", "extra": {"InnUt": "U", "Banki": "0000", "Hofudbok": null, "Reikningsnumer": null, "UpphaedEngirAukastafir": null, "Greidslubanki": null, "Bunkanumer": null, "Numer": null, "AsIdentity": null}},
 {"id": "102", "date": "2026-01-05", "value_date": null, "amount": 2000.0, "balance": 10765.5, "description": null, "text": null, "counterparty": null, "kennitala": null, "reference": null, "invoice_no": null, "trans_key": null, "text_key": null, "currency": "ISK", "extra": {"InnUt": null, "Banki": null, "Hofudbok": null, "Reikningsnumer": null, "UpphaedEngirAukastafir": null, "Greidslubanki": null, "Bunkanumer": null, "Numer": null, "AsIdentity": null}},
 {"id": "103", "date": "2026-01-31", "value_date": null, "amount": -765.5, "balance": 10000.0, "description": null, "text": null, "counterparty": null, "kennitala": null, "reference": null, "invoice_no": null, "trans_key": null, "text_key": null, "currency": "ISK", "extra": {"InnUt": null, "Banki": null, "Hofudbok": null, "Reikningsnumer": null, "UpphaedEngirAukastafir": null, "Greidslubanki": null, "Bunkanumer": null, "Numer": null, "AsIdentity": null}}]}""")
OLD_CARD = json.loads("""{"account": "card-1111", "source_file": "old.xlsx", "count": 3, "transactions": [
 {"id": "card1111-2", "date": "2026-01-05", "value_date": "2026-01-05", "amount": -1000.0, "balance": null, "description": "Prufubúð", "text": "Vörukaup", "counterparty": null, "kennitala": null, "reference": "123456", "invoice_no": null, "trans_key": null, "text_key": null, "currency": "ISK", "extra": {"rate": null, "foreign_amount": null, "row": 2}},
 {"id": "card1111-3", "date": "2026-01-06", "value_date": "2026-01-06", "amount": -1390.5, "balance": null, "description": "Dæmi Inc", "text": null, "counterparty": null, "kennitala": null, "reference": "A77", "invoice_no": null, "trans_key": null, "text_key": null, "currency": "USD", "extra": {"rate": 139.05, "foreign_amount": 10.0, "row": 3}},
 {"id": "card1111-4", "date": "2026-01-07", "value_date": "2026-01-07", "amount": 1500.0, "balance": null, "description": "Beispiel", "text": null, "counterparty": null, "kennitala": null, "reference": null, "invoice_no": null, "trans_key": null, "text_key": null, "currency": "EUR", "extra": {"rate": 150.0, "foreign_amount": -10.0, "row": 4}}]}""")


def regression_bank_file(folder):
    full = dict(Vaxtadagsetning="06.01.2026", Skyring="Greiðsla", Texti="Þjónusta",
                NafnVidtakandaEdaGreidanda="Prufa ehf.", KennitalaMottakandaEdaGreidanda="0000000000",
                Tilvisun="T1", Sedilnumer="9", Faerslulykill="01", Textalykill="02", StadaMynt="ISK", InnUt="U",
                Banki="0000")
    return save(folder / "old.xml", bank_xml([
        rec("101", "05.01.2026", "-1.234,50", "8.765,50", **full),
        rec("102", "05.01.2026", "2.000", "10.765,50"),
        rec("103", "31.01.2026", "-765,50", "10.000,00", Skyring="")]))


def regression_card_file(folder):
    return card_xlsx(folder / "old.xlsx", {
        1: HEADER,
        2: purchase(F=123456, G="Vörukaup"),
        3: purchase((46028, 1), "Dæmi Inc", -1390.5, C=139.05, D=(10, 2), F="A77"),
        4: purchase((46029, 1), "Beispiel", 1500, C=150, D=(-10, 3)),
    }, formats=['"$"#,##0.00', "#,##0.00 €"])


def without_new_keys(doc):
    assert all(NEW_KEYS <= set(t) for t in doc["transactions"])
    return {**doc, "transactions": [{k: v for k, v in t.items() if k not in NEW_KEYS} for t in doc["transactions"]]}


def test_bank_output_is_unchanged_for_valid_files(tmp_path):
    code, files = run_bank(tmp_path, regression_bank_file(tmp_path))
    assert code == 0
    assert without_new_keys(files["account-000000.json"]) == OLD_BANK


def test_card_output_is_unchanged_for_valid_files(tmp_path):
    assert parse_card_xlsx.main(["--card-id", "1111", regression_card_file(tmp_path)]) == 0
    doc = json.loads((tmp_path / "old.json").read_text(encoding="utf-8"))
    assert without_new_keys(doc) == OLD_CARD
    assert [(t["foreign_currency"], t["foreign_amount"], t["amount_currency"]) for t in doc["transactions"]] == [
        (None, None, "ISK"), ("USD", 10.0, "ISK"), ("EUR", -10.0, "ISK")]


# ---------- bank XML ----------

def test_missing_balance_stays_missing(tmp_path, capsys):
    code, files = run_bank(tmp_path, save(tmp_path / "a.xml", bank_xml([rec("1", "05.01.2026", "-100")])))
    assert code == 0 and files["account-000000.json"]["transactions"][0]["balance"] is None
    assert "no balance in file" in capsys.readouterr().out


def test_real_zero_balance_is_kept(tmp_path):
    _, rows = parse_bank_xml.parse(save(tmp_path / "a.xml", bank_xml([rec("1", "05.01.2026", "-100", "0,00")])))
    assert rows[0]["balance"] == 0.0


def test_ids_sort_as_numbers(tmp_path):
    _, rows = parse_bank_xml.parse(save(tmp_path / "a.xml", bank_xml([
        rec("9", "05.01.2026", "-100", "900"), rec("10", "05.01.2026", "-100", "800")])))
    assert [r["id"] for r in rows] == ["9", "10"] and rows[-1]["balance"] == 800


def test_balance_chain_decides_order_within_a_day(tmp_path):
    # Newest first in the file, and the ids do not follow the order of the transactions.
    _, rows = parse_bank_xml.parse(save(tmp_path / "a.xml", bank_xml([
        rec("1", "06.01.2026", "50", "350"), rec("2", "05.01.2026", "-500", "300"),
        rec("5", "05.01.2026", "-200", "800"), rec("9", "04.01.2026", "1.000", "1.000")])))
    assert [r["balance"] for r in rows] == [1000, 800, 300, 350]


def test_broken_balance_chain_is_reported(tmp_path, capsys):
    code, _ = run_bank(tmp_path, save(tmp_path / "a.xml", bank_xml([
        rec("1", "05.01.2026", "-100", "900"), rec("2", "06.01.2026", "-100"), rec("3", "07.01.2026", "-100", "650")])))
    err = capsys.readouterr().err
    assert code == 0 and "id 3: expected 700.00, file says 650.00" in err


JAN = [rec("1", "05.01.2026", "-100", "900"), rec("2", "31.01.2026", "-100", "800")]
FEB = [rec("2", "31.01.2026", "-100", "800"), rec("3", "01.02.2026", "-100", "700")]


def test_two_files_for_one_account_are_merged(tmp_path, capsys):
    feb, jan = save(tmp_path / "feb.xml", bank_xml(FEB)), save(tmp_path / "jan.xml", bank_xml(JAN))
    code, files = run_bank(tmp_path, feb, jan)
    doc = files["account-000000.json"]
    assert code == 0 and [t["id"] for t in doc["transactions"]] == ["1", "2", "3"] and doc["count"] == 3
    out = capsys.readouterr().out
    assert "dropped 1 duplicate" in out and "running balance OK" in out


def test_same_id_with_different_content_stops(tmp_path, capsys):
    other = [rec("1", "01.02.2026", "-5", "795")]
    code, files = run_bank(tmp_path, save(tmp_path / "jan.xml", bank_xml(JAN)), save(tmp_path / "feb.xml", bank_xml(other)))
    assert code == 1 and files == {} and "id 1 is a different transaction" in capsys.readouterr().err


def test_replacing_output_from_another_file_warns(tmp_path, capsys):
    run_bank(tmp_path, save(tmp_path / "jan.xml", bank_xml(JAN)))
    assert "replacing" not in capsys.readouterr().err
    run_bank(tmp_path, save(tmp_path / "feb.xml", bank_xml(FEB)))
    assert "made from jan.xml" in capsys.readouterr().err


@pytest.mark.parametrize("bad,message", [
    (rec("2", "05.01.2026", "-1000.50"), "Upphaed"),
    (rec("2", "2026-01-05", "-100"), "Dagsetning"),
    (rec("2", "31.02.2026", "-100"), "Dagsetning"),
    (rec("2", "05.01.2026", ""), "Upphaed"),
    (rec("", "05.01.2026", "-100"), "Radnumer"),
    (rec("2", "05.01.2026", "-100", "1,000.00"), "Stada")])
def test_malformed_row_stops_everything(tmp_path, capsys, bad, message):
    good = save(tmp_path / "good.xml", bank_xml(JAN, acct="111111"))
    code, files = run_bank(tmp_path, good, save(tmp_path / "bad.xml", bank_xml([JAN[0], bad])))
    err = capsys.readouterr().err
    assert code == 1 and files == {}
    assert "bad.xml" in err and "row 2" in err and message in err


def test_short_date_is_padded(tmp_path):
    _, rows = parse_bank_xml.parse(save(tmp_path / "a.xml", bank_xml([rec("1", "5.1.2026", "-1")])))
    assert rows[0]["date"] == "2026-01-05"


@pytest.mark.parametrize("data", [
    bank_xml([rec("1", "05.01.2026", "-1", Skyring="Þjónusta")], encoding="utf-8"),
    bank_xml([rec("1", "05.01.2026", "-1", Skyring="Þjónusta")], encoding="utf-8", declare=False),
    b"\xef\xbb\xbf" + bank_xml([rec("1", "05.01.2026", "-1", Skyring="Þjónusta")], encoding="utf-8"),
    bank_xml([rec("1", "05.01.2026", "-1", Skyring="Þjónusta")], encoding="utf-16"),
    bank_xml([rec("1", "05.01.2026", "-1", Skyring="Þjónusta")]),
    bank_xml([rec("1", "05.01.2026", "-1", Skyring="Þjónusta")], declare=False)])
def test_encodings(tmp_path, data):
    _, rows = parse_bank_xml.parse(save(tmp_path / "a.xml", data))
    assert rows[0]["description"] == "Þjónusta"


@pytest.mark.parametrize("encoding", ["iso-8859-1", "utf-16"])
def test_doctype_is_refused(tmp_path, capsys, encoding):
    data = bank_xml([rec("1", "05.01.2026", "-1")], encoding=encoding, prolog='<!DOCTYPE x [<!ENTITY a "b">]>')
    code, files = run_bank(tmp_path, save(tmp_path / "a.xml", data))
    assert code == 1 and files == {} and "DOCTYPE" in capsys.readouterr().err


def test_other_layout_and_unsafe_account_are_refused(tmp_path, capsys):
    assert run_bank(tmp_path, save(tmp_path / "a.xml", b"<x><faersla/></x>"))[0] == 1
    assert run_bank(tmp_path, save(tmp_path / "b.xml", bank_xml(JAN, acct="../../evil")))[0] == 1


# ---------- card xlsx ----------

@pytest.mark.parametrize("code,expected", [
    ("[$-40F]#,##0", None), ("[$£-809]#,##0.00", "GBP"), ("[$kr-406]#,##0", "DKK"), ("[$kr.-406] #,##0", "DKK"),
    ("[$kr-41D]#,##0", "SEK"), ("[$kr-414]#,##0", "NOK"), ("[$kr-40F]#,##0", "ISK"), ('#,##0 "DKK"', "DKK"),
    ("[$CHF] #,##0", "CHF"), ("[$€-2] #,##0", "EUR"), ("[$$-409]#,##0.00", "USD"), ('"$"#,##0.00', "USD"),
    ("[$$-1009]#,##0", "CAD"), ("[$$-FFFF]#,##0", None), ('#,##0 "kr"', None), ("#,##0.00", None),
    ("[Red]#,##0.00 €", "EUR")])
def test_currency_from_format(code, expected):
    assert parse_card_xlsx.currency_from_format(code) == expected


def test_currency_from_cell_formats(tmp_path):
    path = card_xlsx(tmp_path / "c.xlsx", {
        1: HEADER, 2: purchase(D=(1000, 2)), 3: purchase(D=(50, 3)), 4: purchase(D=(50, 2)), 5: purchase(D=(None, 3))},
        formats=["[$-40F]#,##0", "[$£-809]#,##0"])
    rows = parse_card_xlsx.parse(path)
    assert [r["currency"] for r in rows] == ["ISK", "GBP", "unknown", "ISK"]


def test_card_text_cells(tmp_path):
    path = card_xlsx(tmp_path / "c.xlsx", {
        1: HEADER, 2: purchase("01.02.2026", amount="-1.000,00"), 3: purchase("31.01.2026", desc=1234, amount="1.000")})
    rows = parse_card_xlsx.parse(path)
    assert [(r["date"], r["amount"], r["description"]) for r in rows] == [
        ("2026-01-31", 1000.0, "1234"), ("2026-02-01", -1000.0, "Prufubúð")]


def test_card_rows_keep_statement_order(tmp_path):
    path = card_xlsx(tmp_path / "c.xlsx", {1: HEADER, 9: purchase(), 10: purchase()})
    assert [r["id"] for r in parse_card_xlsx.parse(path)] == ["card0000-9", "card0000-10"]


def test_locale_date_format_and_1904_dates(tmp_path):
    path = card_xlsx(tmp_path / "c.xlsx", {1: HEADER, 2: purchase((46027, 2))}, formats=["[$-40F]d.m.yyyy"])
    assert parse_card_xlsx.parse(path)[0]["date"] == "2026-01-05"
    path = card_xlsx(tmp_path / "d.xlsx", {1: HEADER, 2: purchase((46027 - 1462, 1))}, date1904=True)
    assert parse_card_xlsx.parse(path)[0]["date"] == "2026-01-05"


def test_total_rows_are_skipped_and_listed(tmp_path, capsys):
    path = card_xlsx(tmp_path / "c.xlsx", {
        1: HEADER, 2: purchase(desc="TOTAL bensín"), 3: {"A": "Samtals", "E": -1000}, 4: {"B": "Total", "E": -1000},
        5: {"E": -1000}})
    assert parse_card_xlsx.main([path]) == 0
    doc = json.loads((tmp_path / "c.json").read_text(encoding="utf-8"))
    assert [t["description"] for t in doc["transactions"]] == ["TOTAL bensín"]
    err = capsys.readouterr().err
    assert "row 3: total row" in err and "row 4: total row" in err and "row 5: no date" in err


@pytest.mark.parametrize("bad,message", [
    (purchase(amount=None), "(amount)"), (purchase(amount="1000.50"), "(amount)"), (purchase("á morgun"), "(date)"),
    (purchase(46027), "(date)")])
def test_malformed_card_row(tmp_path, capsys, bad, message):
    path = card_xlsx(tmp_path / "c.xlsx", {1: HEADER, 2: purchase(), 3: bad})
    assert parse_card_xlsx.main([path]) == 1
    err = capsys.readouterr().err
    assert "c.xlsx" in err and "row 3" in err and message in err
    assert not (tmp_path / "c.json").exists()


def test_header_row_option(tmp_path, capsys):
    path = card_xlsx(tmp_path / "c.xlsx", {1: {"A": "Yfirlit"}, 4: HEADER, 5: purchase(), 6: purchase()})
    assert parse_card_xlsx.main([path]) == 1
    assert parse_card_xlsx.main(["--header-row", "4", path]) == 0
    assert json.loads((tmp_path / "c.json").read_text(encoding="utf-8"))["count"] == 2
    capsys.readouterr()
    assert parse_card_xlsx.main(["--header-row", "5", path]) == 1
    assert "row 5 looks like a transaction" in capsys.readouterr().err


def test_xlsx_with_doctype_is_refused(tmp_path, capsys):
    path = tmp_path / "c.xlsx"
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("xl/workbook.xml", '<!DOCTYPE x [<!ENTITY a "b">]><x/>')
    assert parse_card_xlsx.main([str(path)]) == 1
    assert "DOCTYPE" in capsys.readouterr().err


# ---------- profiles ----------

CSV = ("Dagsetning;Skýring;Tilvísun;Upphæð;Staða\n"
       "06.01.2026;Prufa ehf.;T2;-250,50;749,50\n"
       "05.01.2026;Dæmi slf.;T1;1.000,00;1.000,00\n"
       "Samtals;;;749,50;\n")


def table(tmp_path, text, profile="example-csv", *flags, encoding="utf-8", **changes):
    source = save(tmp_path / "s.csv", text.encode(encoding))
    if changes:
        base = json.loads(open(os.path.join(ROOT, "banks", profile + ".json"), encoding="utf-8").read())
        profile = str(tmp_path / "p.json")
        with open(profile, "w", encoding="utf-8") as f:
            json.dump({**base, **changes}, f)
    code = parse_table.main(["--profile", profile, "--account", "main", *flags, source])
    out = tmp_path / "s.json"
    return code, json.loads(out.read_text(encoding="utf-8")) if out.exists() else None


def test_table_csv(tmp_path, capsys):
    code, doc = table(tmp_path, CSV)
    captured = capsys.readouterr()
    assert code == 0 and doc["account"] == "main" and doc["count"] == 2
    assert [(t["date"], t["amount"], t["balance"], t["description"]) for t in doc["transactions"]] == [
        ("2026-01-05", 1000.0, 1000.0, "Dæmi slf."), ("2026-01-06", -250.5, 749.5, "Prufa ehf.")]
    assert set(doc["transactions"][0]) == set(OLD_BANK["transactions"][0]) | NEW_KEYS
    assert "running balance OK" in captured.out and "Dæmi slf." in captured.out
    assert "row 4: total row" in captured.err and "not been tested" in captured.err


def test_table_preview_is_five_rows_and_check_writes_nothing(tmp_path, capsys):
    text = CSV.splitlines()[0] + "\n" + "".join(f"0{d}.01.2026;Prufa {d};;-1,00;\n" for d in range(1, 9))
    code, doc = table(tmp_path, text, "example-csv", "--check")
    assert code == 0 and doc is None
    assert re.findall(r"Prufa (\d)", capsys.readouterr().out) == list("12345")


def test_table_refuses_other_headings(tmp_path, capsys):
    code, doc = table(tmp_path, CSV.replace("Upphæð", "Amount"))
    err = capsys.readouterr().err
    assert code == 1 and doc is None and "'Upphæð' is missing" in err and "Amount" in err
    assert table(tmp_path, CSV.replace("Staða", "Upphæð"))[0] == 1


@pytest.mark.parametrize("row", ["05.01.2026;x;;-1000.50;", "2026-01-05;x;;-1,00;", "05.01.2026;x;;;", "05.01.2026;x;-1,00",
                                 "05.01.2026;x;y;z;-1,00;1,00", '05.01.2026;"x'])
def test_table_malformed_row(tmp_path, capsys, row):
    code, doc = table(tmp_path, CSV.replace("Samtals;;;749,50;", row))
    err = capsys.readouterr().err
    assert code == 1 and doc is None and "s.csv" in err and re.search(r"(row|line) 4", err)


def test_table_header_row_and_currency_columns(tmp_path):
    text = ("Yfirlit\tprufa\n\nDate\tAmount\tCcy\tOrig\tOrigCcy\n"
            "2026-01-05\t1,390.50\tISK\t10.00\tUSD\n2026-01-06\t-5.00\tISK\t\t\n")
    code, doc = table(tmp_path, text, delimiter="\t", header_row=3, decimal=".", date_format="YYYY-MM-DD",
                      negate_amount=True, encoding="utf-8",
                      columns={"date": "Date", "amount": "Amount", "currency": "Ccy", "foreign_amount": "Orig",
                               "foreign_currency": "OrigCcy"})
    assert code == 0
    assert [(t["amount"], t["currency"], t["amount_currency"], t["foreign_currency"], t["foreign_amount"])
            for t in doc["transactions"]] == [(-1390.5, "USD", "ISK", "USD", 10.0), (5.0, "ISK", "ISK", None, None)]


@pytest.mark.parametrize("changes", [
    {"typo": 1}, {"columns": {"date": "Dagsetning"}}, {"columns": {"date": "Dagsetning", "debit": "Upphæð"}},
    {"decimal": ";"}, {"format": "pdf"}, {"header_row": "1"}, {"columns": {"date": "Dagsetning", "amonut": "Upphæð"}}])
def test_bad_profile(tmp_path, capsys, changes):
    assert table(tmp_path, CSV, **changes) == (1, None)
    assert "error in profile" in capsys.readouterr().err


def test_table_xlsx_profile(tmp_path):
    path = card_xlsx(tmp_path / "s.xlsx", {
        1: {"A": "Yfirlit"}, 4: {"A": "Date", "B": "Amount", "C": "Explanation"},
        5: {"A": (46027, 1), "B": -500, "C": "Prufa"}, 6: {"A": "06.01.2026", "B": 700.5, "C": "Dæmi"}}, sheet="Hvað sem er")
    assert parse_table.main(["--profile", "example-arion-xlsx", "--account", "main", path]) == 0
    doc = json.loads((tmp_path / "s.json").read_text(encoding="utf-8"))
    assert [(t["date"], t["amount"]) for t in doc["transactions"]] == [("2026-01-05", -500.0), ("2026-01-06", 700.5)]


def readme_block(kind):
    text = open(os.path.join(ROOT, "banks", "README.md"), encoding="utf-8").read()
    return re.search(rf"```{kind}\n(.*?)```", text, re.S).group(1)


def test_readme_example_and_debit_credit_rules(tmp_path, capsys):
    text, profile = readme_block("csv"), json.loads(readme_block("json"))
    code, doc = table(tmp_path, text, **profile)
    assert code == 0 and [t["amount"] for t in doc["transactions"]] == [-1250.0, 20000.0]
    assert "running balance OK" in capsys.readouterr().out
    (tmp_path / "s.json").unlink()
    for broken in (text.replace(";;20.000", ";1,00;20.000"), text.replace(";1.250,00;;", ";-1.250,00;;"),
                   text.replace(";1.250,00;;", ";;;")):
        assert table(tmp_path, broken, **profile) == (1, None)


@pytest.mark.parametrize("name", [f[:-5] for f in os.listdir(os.path.join(ROOT, "banks")) if f.endswith(".json")])
def test_shipped_profiles_load(name):
    assert parse_table.load_profile(name)["status"] == "example"


def add_sheet(path, name="Febrúar"):
    with zipfile.ZipFile(path) as z:
        parts = {n: z.read(n) for n in z.namelist()}
    parts["xl/workbook.xml"] = parts["xl/workbook.xml"].replace(
        b"</sheets>", f'<sheet name="{name}" sheetId="2" r:id="rId1"/></sheets>'.encode())
    with zipfile.ZipFile(path, "w") as z:
        for n, data in parts.items():
            z.writestr(n, data)


def test_workbook_with_more_sheets_needs_a_sheet_name(tmp_path, capsys):
    path = card_xlsx(tmp_path / "st.xlsx", {1: {"A": "Dags", "B": "Upphæð"}, 2: {"A": "06.01.2026", "B": -100}}, sheet="Janúar")
    add_sheet(path)
    profile = {"format": "xlsx", "columns": {"date": "Dags", "amount": "Upphæð"}}
    for sheet, code in ((None, 1), ("Janúar", 0)):
        save(tmp_path / "p.json", json.dumps({**profile, "sheet": sheet}).encode())
        assert parse_table.main(["--profile", str(tmp_path / "p.json"), "--account", "x", path]) == code
    assert "'Janúar', 'Febrúar'" in capsys.readouterr().err


def test_table_never_replaces_another_account(tmp_path, capsys):
    save(tmp_path / "p.json", json.dumps({"format": "csv", "columns": {"date": "Dags", "amount": "Upph"}}).encode())
    out = tmp_path / "out"
    out.mkdir()

    def run(folder, name, account, amount):
        (tmp_path / folder).mkdir(exist_ok=True)
        path = save(tmp_path / folder / name, f"Dags;Upph\n05.01.2026;{amount}\n".encode())
        return parse_table.main(["--profile", str(tmp_path / "p.json"), "--account", account, "--out", str(out), path])
    assert run("x", "st.csv", "ACC-x", "-1") == 0
    assert run("x", "st.csv", "ACC-x", "-1") == 0
    assert "replacing" not in capsys.readouterr().err
    assert run("y", "st.csv", "ACC-y", "-2") == 1
    assert run("y", "st.txt", "ACC-x", "-2") == 1
    assert "made from st.csv for account ACC-x" in capsys.readouterr().err
    assert json.loads((out / "st.json").read_text(encoding="utf-8"))["transactions"][0]["amount"] == -1
    assert run("z", "st.csv", "ACC-x", "-3") == 0
    assert "replacing" in capsys.readouterr().err


def test_card_never_replaces_another_card(tmp_path, capsys):
    path = card_xlsx(tmp_path / "st.xlsx", {1: HEADER, 2: purchase()})
    assert parse_card_xlsx.main(["--card-id", "0001", path]) == 0
    before = (tmp_path / "st.json").read_bytes()
    assert parse_card_xlsx.main(["--card-id", "0002", path]) == 1
    assert (tmp_path / "st.json").read_bytes() == before
    save(tmp_path / "st.json", b"[]")
    assert parse_card_xlsx.main(["--card-id", "0001", path]) == 1
