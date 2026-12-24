"""Parse a CSV or .xlsx statement into the normalized bank JSON schema, using a bank profile.

A profile is a small JSON file in banks/ that names the columns, date format and decimal
separator. banks/README.md explains every key and how to add a bank.

Usage: python3 scripts/parse_table.py --profile NAME_OR_PATH --account LABEL
           [--check] [--out PATH] statement.csv
  Prints the first 5 parsed rows. --check stops there and writes nothing.
  Writes PATH (file or directory); default: <statement>.json next to the input.
  Stops if the column names in the file do not match the profile.
"""
import argparse
import csv
import io
import os
import re
import sys
import xml.etree.ElementTree as ET
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import WORKSPACE, mask_text, parse_amount, parse_date, read_json, setup_stdout
from parse_bank_xml import order_rows, print_balance_check, required
from parse_card_xlsx import (cell_date, cell_text, check_above_header, foreign_side, is_total_row,
                             load_rows, output_path, write_statement)

BANKS_DIR = os.path.join(WORKSPACE, "banks")
DEFAULTS = dict(name=None, status="example", evidence=None, format=None, encoding="utf-8-sig", delimiter=";",
                sheet=None, header_row=1, columns=None, date_format="DD.MM.YYYY", decimal=",",
                currency="ISK", negate_amount=False, debit_is_negative=False)
TEXT_COLUMNS = ("description", "text", "counterparty", "kennitala", "reference", "invoice_no")
AMOUNT_COLUMNS = ("amount", "debit", "credit", "balance", "foreign_amount")
COLUMN_KEYS = ("id", "date", "value_date", "currency", "foreign_currency") + TEXT_COLUMNS + AMOUNT_COLUMNS


def load_profile(name):
    path = name if name.endswith(".json") else os.path.join(BANKS_DIR, name + ".json")
    if not os.path.isfile(path):
        known = sorted(f[:-5] for f in os.listdir(BANKS_DIR) if f.endswith(".json")) if os.path.isdir(BANKS_DIR) else []
        raise ValueError(f"no profile at {path}. Profiles in banks/: {', '.join(known) or 'none'}")
    given = read_json(path)
    if not isinstance(given, dict):
        raise ValueError("a profile must be a JSON object")
    unknown = sorted(set(given) - set(DEFAULTS))
    if unknown:
        raise ValueError(f"unknown key(s) in the profile: {', '.join(unknown)}")
    profile = {**DEFAULTS, **given}
    columns = profile["columns"]
    if profile["format"] not in ("csv", "xlsx"):
        raise ValueError("'format' must be csv or xlsx")
    if profile["status"] not in ("example", "tested"):
        raise ValueError("'status' must be example or tested")
    if not isinstance(columns, dict) or not all(isinstance(v, str) and v.strip() for v in columns.values()):
        raise ValueError("'columns' must map our names to the column headings in the file")
    unknown = sorted(set(columns) - set(COLUMN_KEYS))
    if unknown:
        raise ValueError(f"unknown column(s) {', '.join(unknown)}; use {', '.join(COLUMN_KEYS)}")
    if "date" not in columns:
        raise ValueError("'columns' needs date")
    if ("amount" in columns) == ("debit" in columns and "credit" in columns) \
            or ("debit" in columns) != ("credit" in columns):
        raise ValueError("'columns' needs either amount, or both debit and credit")
    if type(profile["header_row"]) is not int or profile["header_row"] < 1:
        raise ValueError("'header_row' must be a whole number, 1 or higher")
    if profile["decimal"] not in (",", "."):
        raise ValueError("'decimal' must be \",\" or \".\"")
    for key in ("negate_amount", "debit_is_negative"):
        if not isinstance(profile[key], bool):
            raise ValueError(f"'{key}' must be true or false")
    if not re.fullmatch(r"[A-Z]{3}", str(profile["currency"])):
        raise ValueError("'currency' must be a three-letter code such as ISK")
    if not isinstance(profile["delimiter"], str) or len(profile["delimiter"]) != 1:
        raise ValueError("'delimiter' must be one character")
    return profile


def load_table(path, profile):
    """Return rows in the shape of load_rows: (row number, {column: value}, {column: currency})."""
    if profile["format"] == "xlsx":
        return load_rows(path, profile["sheet"])
    with open(path, "rb") as f:
        text = f.read().decode(profile["encoding"])
    reader = csv.reader(io.StringIO(text, newline=""), delimiter=profile["delimiter"], strict=True)
    try:
        return [(n, dict(enumerate(cells)), {}) for n, cells in enumerate(reader, start=1)]
    except csv.Error as e:
        raise ValueError(f"line {reader.line_num}: {e}") from e


def find_columns(rows, profile):
    """Return ({our name: column}, [headings the profile does not use])."""
    number = profile["header_row"]
    header = next((v for r, v, _ in rows if r == number), {})
    names = {col: cell_text(v) for col, v in header.items() if cell_text(v)}
    found, problems = {}, []
    for key, heading in profile["columns"].items():
        matches = [col for col, name in names.items() if name == heading.strip()]
        if len(matches) == 1:
            found[key] = matches[0]
        else:
            problems.append(f"{heading!r} " + ("appears more than once" if matches else "is missing"))
    if problems:
        raise ValueError(f"the headings in row {number} do not match the profile: {'; '.join(problems)}. "
                         f"Row {number} has: {', '.join(names.values()) or 'nothing'}")
    return found, [name for col, name in names.items() if col not in found.values()]


def signed_amount(cells, profile):
    if "amount" in cells:
        amount = required(cells["amount"], "amount")
        return -amount if profile["negate_amount"] and amount else amount
    debit, credit = cells["debit"], cells["credit"]
    if debit is None and credit is None:
        raise ValueError("both debit and credit are empty")
    if debit and credit:
        raise ValueError("both debit and credit have an amount")
    if debit and (debit < 0) != profile["debit_is_negative"]:
        raise ValueError(f"debit is {debit}; see debit_is_negative in banks/README.md")
    if credit and credit < 0:
        raise ValueError(f"credit is negative: {credit}")
    return -abs(debit) if debit else (credit or 0.0)


def currency_code(value):
    code = cell_text(value).upper()
    if code and not re.fullmatch(r"[A-Z]{3}", code):
        raise ValueError(f"{value!r} is not a three-letter currency code")
    return code or None


def parse_cells(values, found, profile):
    """Convert the mapped cells; an error names the column heading."""
    cells = {}
    for key, col in found.items():
        value = values.get(col)
        try:
            if key in ("date", "value_date"):
                convert = cell_date if profile["format"] == "xlsx" else parse_date
                value = convert(value, profile["date_format"])
            elif key in AMOUNT_COLUMNS:
                value = parse_amount(value, profile["decimal"])
            elif key in ("currency", "foreign_currency"):
                value = currency_code(value)
            else:
                value = cell_text(value) or None
            if key in ("date", "id"):
                required(value, "value")
        except ValueError as e:
            raise ValueError(f"{profile['columns'][key]}: {e}") from e
        cells[key] = value
    return cells


def parse_row(r, values, currencies, found, profile, account):
    cells = parse_cells(values, found, profile)
    amount = signed_amount(cells, profile)
    amount_currency = cells.get("currency") or profile["currency"]
    foreign_currency, foreign_amount = foreign_side(
        amount, amount_currency, cells.get("foreign_amount"),
        cells.get("foreign_currency") or currencies.get(found.get("foreign_amount")))
    return dict(
        id=cells.get("id") or f"{account}-{r}",
        date=cells["date"], value_date=cells.get("value_date") or cells["date"],
        amount=amount, amount_currency=amount_currency, balance=cells.get("balance"),
        **{key: cells.get(key) for key in TEXT_COLUMNS},
        trans_key=None, text_key=None,
        currency=foreign_currency or amount_currency,
        foreign_currency=foreign_currency, foreign_amount=foreign_amount,
        extra=dict(row=r),
    )


def parse(path, profile, account, skipped=None):
    """Return (transactions, unused headings). Rows left out are appended to `skipped` as text."""
    skipped = [] if skipped is None else skipped
    rows = load_table(path, profile)
    found, unused = find_columns(rows, profile)

    def looks_like_transaction(values):
        cells = parse_cells(values, found, profile)
        return any(cells.get(k) is not None for k in ("amount", "debit", "credit"))
    check_above_header(rows, profile["header_row"], looks_like_transaction)

    width = max((len(v) for r, v, _ in rows if r == profile["header_row"]), default=0)
    out, seen = [], set()
    for r, values, currencies in rows:
        if r <= profile["header_row"] or not any(cell_text(v) for v in values.values()):
            continue
        date_value = values.get(found["date"])
        if is_total_row(values.values(), date_value):
            skipped.append(f"row {r}: total row")
            continue
        if not cell_text(date_value):
            skipped.append(f"row {r}: no date")
            continue
        try:
            if profile["format"] == "csv" and (
                    len(values) < width or any(cell_text(v) for col, v in values.items() if col >= width)):
                raise ValueError(f"has {len(values)} cells, but the header row has {width}")
            row = parse_row(r, values, currencies, found, profile, account)
            if row["id"] in seen:
                raise ValueError(f"id {row['id']} appears twice; remove id from the profile if it is not unique")
        except ValueError as e:
            raise ValueError(f"row {r}: {e}") from e
        seen.add(row["id"])
        out.append(row)
    return order_rows(out), unused


def print_preview(rows):
    print("First rows as parsed (money in is +, money out is -). Compare them with the bank's own view:")
    for row in rows[:5]:
        balance = "-" if row["balance"] is None else f"{row['balance']:,.2f}"
        foreign = f"  ({row['foreign_amount']:,.2f} {row['foreign_currency']})" if row["foreign_currency"] else ""
        print(f"  {row['date']}  {row['amount']:>16,.2f} {row['amount_currency']}  balance {balance:>16}  "
              f"{mask_text(row['description'] or row['text'] or '')}{foreign}")


def main(argv):
    setup_stdout()
    ap = argparse.ArgumentParser(prog="parse_table.py", description="CSV or .xlsx statement to normalized JSON.")
    ap.add_argument("--profile", required=True, help="profile name in banks/, or a path to a .json file")
    ap.add_argument("--account", required=True, help="account label for the output, e.g. the account number")
    ap.add_argument("--check", action="store_true", help="show the first rows and write nothing")
    ap.add_argument("--out", metavar="PATH", help="output file or folder")
    ap.add_argument("file", metavar="statement")
    args = ap.parse_args(argv)

    try:
        profile = load_profile(args.profile)
    except (OSError, ValueError) as e:
        print(f"error in profile {args.profile}: {e}", file=sys.stderr)
        return 1
    skipped = []
    try:
        rows, unused = parse(args.file, profile, args.account, skipped)
    except (OSError, zipfile.BadZipFile, LookupError, ValueError, ET.ParseError) as e:
        print(f"error parsing {args.file}: {e}\nNothing was written.", file=sys.stderr)
        return 1
    if profile["status"] == "example":
        print("warning: this profile is an example. It has not been tested with a real file from a bank.",
              file=sys.stderr)
    for note in skipped:
        print(f"skipped {note}", file=sys.stderr)
    if not rows:
        print(f"warning: {args.file} produced 0 transactions", file=sys.stderr)
        return 1
    print_preview(rows)
    if unused:
        print(f"Columns not used: {', '.join(unused)}")
    print_balance_check(args.account, rows)
    if args.check:
        print(f"{len(rows)} transactions read. Nothing was written (--check).")
        return 0
    dest = output_path(args.file, args.out)
    try:
        write_statement(dest, args.account, args.file, rows)
    except ValueError as e:
        print(f"error: {e}\nNothing was written.", file=sys.stderr)
        return 1
    print(f"{args.account}: {len(rows)} txns  {rows[0]['date']} → {rows[-1]['date']}  "
          f"sum={sum(r['amount'] for r in rows):,.2f}  -> {dest}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
