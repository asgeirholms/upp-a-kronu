"""Parse a credit-card .xlsx statement export into the normalized bank JSON schema, stdlib only.

No openpyxl needed: an .xlsx is a zip of XML parts. Foreign currency is not a column in this
layout. It is only visible in the number format of the foreign-amount cell ($, €, DKK ...),
and this reader recovers it from there. When a row has a foreign amount but no readable
currency, "currency" is "unknown".

Sheet name, header row and column order below belong to one export layout. A different bank
will differ: see company.md §4 and banks/README.md.

Usage: python3 scripts/parse_card_xlsx.py [--out PATH] [--sheet NAME] [--card-id ID]
           [--header-row N]
           [--columns date=A,description=B,rate=C,foreign_amount=D,amount=E,auth_no=F,text=G]
           statement.xlsx
  Writes PATH (file or directory) per file; default: <statement>.json next to the input.
  Total rows and rows without a date are skipped and listed.
"""
import argparse
import datetime
import os
import re
import sys
import xml.etree.ElementTree as ET
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import parse_amount, parse_date, read_json, setup_stdout, write_json
from parse_bank_xml import parse_xml, required

NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
SHEET_NAME = "Kreditkortayfirlit"  # card statement worksheet name
HEADER_ROW = 1                     # data starts on the next row
CARD_ID = "0000"                   # id prefix / account label for this card, see company.md §3
DATE_FORMAT = "DD.MM.YYYY"         # only for dates stored as text
DECIMAL = ","                      # only for amounts stored as text
COLUMNS = dict(date="A", description="B", rate="C", foreign_amount="D", amount="E", auth_no="F", text="G")

BUILTIN_DATE_FORMATS = range(14, 23)
TOTAL_ROW = re.compile(r"\s*(sub-?total|total|samtals|alls|summa|heildarupphæð)\b", re.I)
ISO_CODES = "USD|EUR|GBP|DKK|SEK|NOK|CHF|CAD|AUD|JPY|PLN|ISK"
# Excel writes currency as [$SYMBOL-LOCALE]. "$" and "kr" mean different currencies per locale.
LOCALE_CURRENCIES = {
    "$": {"": "USD", "409": "USD", "en-us": "USD", "1009": "CAD", "en-ca": "CAD", "c09": "AUD", "en-au": "AUD"},
    "kr": {"406": "DKK", "da-dk": "DKK", "41d": "SEK", "sv-se": "SEK", "414": "NOK", "nb-no": "NOK",
           "40f": "ISK", "is-is": "ISK"},
}


def currency_from_format(code):
    """'[$£-809]#,##0' -> 'GBP'. Returns None if the format names no currency that is certain."""
    for symbol, locale in re.findall(r"\[\$([^\]-]*)(?:-([^\]]*))?\]", code):
        symbol = symbol.strip().rstrip(".").lower()
        if symbol in LOCALE_CURRENCIES:
            return LOCALE_CURRENCIES[symbol].get(locale.lower())
        if symbol:
            code = symbol
            break
    code = re.sub(r"\[[^\]]*\]", "", code)
    iso = re.search(rf"(?<![A-Z])({ISO_CODES})(?![A-Z])", code.upper())
    if iso:
        return iso.group(1)
    for symbol, currency in (("€", "EUR"), ("£", "GBP"), ("$", "USD")):
        if symbol in code:
            return currency
    return None


def is_date_format(format_id, code):
    # Drop locale tags, quoted text and escaped characters: "[$-40F]d.m.yyyy" is a date.
    code = re.sub(r'\[[^\]]*\]|"[^"]*"|\\.', "", code)
    return format_id in BUILTIN_DATE_FORMATS or bool(
        re.search(r"[dmy]", code, re.I) and not re.search(r"[#0]", code))


def _read_styles(z):
    if "xl/styles.xml" not in z.namelist():
        return {}
    root = parse_xml(z.read("xl/styles.xml"))
    formats = {int(f.get("numFmtId")): (f.get("formatCode") or "") for f in root.iter(NS + "numFmt")}
    styles = {}
    cell_formats = root.find(NS + "cellXfs")
    for i, xf in enumerate(cell_formats if cell_formats is not None else ()):
        format_id = int(xf.get("numFmtId", "0"))
        code = formats.get(format_id, "")
        styles[str(i)] = (is_date_format(format_id, code), currency_from_format(code))
    return styles


def load_rows(path, sheet=None):
    """Return [(row number, {column letter: value}, {column letter: currency})].

    Date cells become 'YYYY-MM-DD'. sheet=None needs a workbook with one worksheet.
    """
    with zipfile.ZipFile(path) as z:
        wb = parse_xml(z.read("xl/workbook.xml"))
        sheets = [(s.get("name"), s.get(R + "id")) for s in wb.iter(NS + "sheet")]
        rels = {r.get("Id"): r.get("Target") for r in parse_xml(z.read("xl/_rels/workbook.xml.rels"))}
        if sheet is None and len(sheets) > 1:
            raise ValueError(f"the file has {len(sheets)} sheets, so name the one to read as 'sheet' in the "
                             f"profile. Sheets in file: {[s[0] for s in sheets]}")
        match = [s for s in sheets if sheet is None or s[0] == sheet]
        if not match:
            raise ValueError(f"sheet '{sheet}' not found; sheets in file: {[s[0] for s in sheets]}")
        target = rels[match[0][1]].lstrip("/")
        if not target.startswith("xl/"):
            target = "xl/" + target
        shared = []
        if "xl/sharedStrings.xml" in z.namelist():
            shared = ["".join(t.text or "" for t in si.iter(NS + "t"))
                      for si in parse_xml(z.read("xl/sharedStrings.xml")).iter(NS + "si")]
        styles = _read_styles(z)
        sheet_xml = parse_xml(z.read(target))

    properties = wb.find(NS + "workbookPr")
    uses_1904 = properties is not None and properties.get("date1904") in ("1", "true")
    epoch = datetime.date(1904, 1, 1) if uses_1904 else datetime.date(1899, 12, 30)

    def cell_value(cell, is_date):
        kind, v, inline = cell.get("t"), cell.find(NS + "v"), cell.find(NS + "is")
        if kind == "inlineStr" and inline is not None:
            return "".join(t.text or "" for t in inline.iter(NS + "t"))
        if v is None:
            return None
        if kind == "s":
            return shared[int(v.text)]
        if kind in ("str", "e", "d"):
            return v.text
        try:
            number = float(v.text)
            return (epoch + datetime.timedelta(days=int(number))).isoformat() if is_date else number
        except (TypeError, ValueError, OverflowError):
            return v.text

    rows = []
    for row in sheet_xml.iter(NS + "row"):
        values, currencies = {}, {}
        for cell in row.iter(NS + "c"):
            col = re.match(r"[A-Z]+", cell.get("r")).group()
            is_date, currency = styles.get(cell.get("s") or "0", (False, None))
            if currency:
                currencies[col] = currency
            values[col] = cell_value(cell, is_date)
        rows.append((int(row.get("r")), values, currencies))
    return rows


def cell_date(value, fmt=DATE_FORMAT):
    """Date cells arrive as YYYY-MM-DD from load_rows; text cells use fmt."""
    if isinstance(value, str) and re.match(r"\s*\d{4}-\d", value):
        fmt = "YYYY-MM-DD"
    return parse_date(value, fmt)


def cell_text(value):
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return "" if value is None else str(value).strip()


def is_total_row(values, date_value):
    """A total row has a label such as 'Samtals' and no date. A shop called 'Total' has a date."""
    if TOTAL_ROW.match(cell_text(date_value)):
        return True
    return not cell_text(date_value) and any(TOTAL_ROW.match(cell_text(v)) for v in values)


def foreign_side(amount, amount_currency, foreign_amount, foreign_currency):
    """Return (currency, amount) of the original purchase, or (None, None) if it was domestic."""
    if not foreign_amount or foreign_currency == amount_currency:
        return None, None
    if not foreign_currency:
        if abs(abs(foreign_amount) - abs(amount)) < 0.005:  # the bank repeated the domestic amount
            return None, None
        foreign_currency = "unknown"
    return foreign_currency, foreign_amount


def parse_row(r, v, curs, c, card_id):
    fields = {}
    for key, convert in (("date", cell_date), ("amount", lambda x: parse_amount(x, DECIMAL)),
                         ("foreign_amount", lambda x: parse_amount(x, DECIMAL))):
        try:
            fields[key] = convert(v.get(c[key]))
            if key != "foreign_amount":
                required(fields[key], "value")
        except ValueError as e:
            raise ValueError(f"row {r}, column {c[key]} ({key}): {e}") from e
    amount_currency = curs.get(c["amount"]) or "ISK"
    foreign_currency, foreign_amount = foreign_side(
        fields["amount"], amount_currency, fields["foreign_amount"], curs.get(c["foreign_amount"]))
    auth_no = v.get(c["auth_no"])
    return dict(
        id=f"card{card_id}-{r}",
        date=fields["date"], value_date=fields["date"],
        amount=fields["amount"], amount_currency=amount_currency, balance=None,
        description=cell_text(v.get(c["description"])),
        text=cell_text(v.get(c["text"])) or None,
        counterparty=None, kennitala=None,
        reference=str(int(auth_no)) if isinstance(auth_no, float) else auth_no,
        invoice_no=None, trans_key=None, text_key=None,
        currency=foreign_currency or amount_currency,
        foreign_currency=foreign_currency, foreign_amount=foreign_amount,
        extra=dict(rate=v.get(c["rate"]) or None, foreign_amount=fields["foreign_amount"], row=r),
    )


def check_above_header(rows, header_row, looks_like_transaction):
    """A header row set too low in the sheet would silently drop transactions."""
    for r, v, _ in rows:
        if r <= header_row:
            try:
                found = looks_like_transaction(v)
            except ValueError:
                continue
            if found:
                raise ValueError(f"row {r} looks like a transaction, but the header row is set to {header_row}")


def parse(path, sheet=SHEET_NAME, card_id=CARD_ID, columns=COLUMNS, header_row=HEADER_ROW, skipped=None):
    """Return the transactions. Rows left out are appended to `skipped` as text, if given."""
    skipped = [] if skipped is None else skipped
    c = columns
    rows = load_rows(path, sheet)
    check_above_header(rows, header_row, lambda v: cell_date(v.get(c["date"])) is not None
                       and parse_amount(v.get(c["amount"]), DECIMAL) is not None)
    out = []
    for r, v, curs in rows:
        if r <= header_row or not any(cell_text(x) for x in v.values()):
            continue
        if is_total_row(v.values(), v.get(c["date"])):
            skipped.append(f"row {r}: total row")
        elif not cell_text(v.get(c["date"])):
            skipped.append(f"row {r}: no date")
        else:
            out.append(parse_row(r, v, curs, c, card_id))
    out.sort(key=lambda x: (x["date"], x["extra"]["row"]))
    return out


def output_path(path, out):
    name = os.path.splitext(os.path.basename(path))[0] + ".json"
    if not out:
        return os.path.join(os.path.dirname(path), name)
    return os.path.join(out, name) if os.path.isdir(out) or out.endswith(("/", os.sep)) else out


def write_statement(dest, account, path, rows):
    """Write the result, but never over another account's or another file's transactions."""
    source = os.path.basename(path)
    if os.path.exists(dest):
        try:
            old = read_json(dest)
            made_from = old["account"], old["source_file"]
        except (ValueError, KeyError, TypeError):
            made_from = None
        if made_from != (account, source):
            raise ValueError(f"{dest} already exists and was made from "
                             + (f"{made_from[1]} for account {made_from[0]}" if made_from else "something else")
                             + ". Choose another file name with --out, or move the old file away.")
        if old.get("transactions") != rows:
            print(f"warning: replacing {dest}, which had {old.get('count')} transactions from an earlier "
                  f"{source}. If that was another period, export the whole period as one file.", file=sys.stderr)
    write_json(dest, dict(account=account, source_file=source, count=len(rows), transactions=rows))


def parse_columns(text):
    columns = dict(COLUMNS)
    for pair in text.split(","):
        key, _, letter = pair.partition("=")
        key, letter = key.strip(), letter.strip().upper()
        if key not in COLUMNS or not re.fullmatch(r"[A-Z]{1,3}", letter):
            raise argparse.ArgumentTypeError(f"{pair!r}: use name=LETTER with names {', '.join(COLUMNS)}")
        columns[key] = letter
    return columns


def main(argv):
    setup_stdout()
    ap = argparse.ArgumentParser(prog="parse_card_xlsx.py", description="Card statement .xlsx to normalized JSON.")
    ap.add_argument("--out", metavar="PATH", help="output file or folder")
    ap.add_argument("--sheet", default=SHEET_NAME, help="worksheet name")
    ap.add_argument("--card-id", default=CARD_ID, help="last four digits of the card")
    ap.add_argument("--header-row", type=int, default=HEADER_ROW, metavar="N",
                    help="row number of the column headings (default 1)")
    ap.add_argument("--columns", type=parse_columns, default=dict(COLUMNS), metavar="k=A,...",
                    help="column letters, e.g. date=A,amount=E")
    ap.add_argument("file", metavar="statement.xlsx")
    args = ap.parse_args(argv)

    path, skipped = args.file, []
    try:
        out = parse(path, args.sheet, args.card_id, args.columns, args.header_row, skipped)
    except (OSError, zipfile.BadZipFile, LookupError, ValueError, ET.ParseError) as e:
        print(f"error parsing {path}: {e}\nNothing was written.", file=sys.stderr)
        return 1
    for note in skipped:
        print(f"skipped {note}", file=sys.stderr)
    if not out:
        print(f"warning: {path} produced 0 transactions", file=sys.stderr)
        return 1
    account = f"card-{args.card_id}"
    dest = output_path(path, args.out)
    try:
        write_statement(dest, account, path, out)
    except ValueError as e:
        print(f"error: {e}\nNothing was written.", file=sys.stderr)
        return 1
    print(f"{account}: {len(out)} txns {out[0]['date']} → {out[-1]['date']} "
          f"net={sum(x['amount'] for x in out):,.0f}  -> {dest}")
    foreign = [x["foreign_currency"] for x in out if x["foreign_currency"]]
    print("foreign-currency rows:", len(foreign), {code: foreign.count(code) for code in sorted(set(foreign))})
    if "unknown" in foreign:
        print("warning: some rows have a foreign amount but no readable currency; they are marked \"unknown\"",
              file=sys.stderr)
    print("purchases sum", f"{sum(x['amount'] for x in out if x['amount'] < 0):,.0f}",
          " credits sum", f"{sum(x['amount'] for x in out if x['amount'] > 0):,.0f}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
