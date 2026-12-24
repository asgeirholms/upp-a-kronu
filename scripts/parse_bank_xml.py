"""Parse bank account-statement XML exports into the normalized bank JSON schema.

The element names, date format and decimal separator below belong to one export layout.
A different bank will differ: see company.md §4 and banks/README.md.

Output schema per transaction: id, date (YYYY-MM-DD), value_date, amount (signed, money
in=+), amount_currency, balance (null when the file has none), description, text,
counterparty, kennitala (registration/kennitala id), reference, invoice_no, trans_key,
text_key, currency, foreign_currency, foreign_amount, extra (bank-specific extras).

Usage: python3 scripts/parse_bank_xml.py [--out DIR] statement1.xml [statement2.xml ...]
  Writes DIR/account-<acct>.json per account (default DIR: the file's own directory).
  Several files for one account are merged. If any file has an error, nothing is written.
"""
import argparse
import os
import re
import sys
import xml.etree.ElementTree as ET
from xml.parsers import expat

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import parse_amount, parse_date, read_json, setup_stdout, write_json

ENCODING = "iso-8859-1"                    # only used when the file is not valid in its declared encoding
DATE_FORMAT = "DD.MM.YYYY"                 # your bank may differ
DECIMAL = ","                              # your bank may differ
ACCOUNT_PATH = ".//HeaderInfo/Reikningur"  # element holding the account number
RECORD_TAG = "Faerslur"                    # repeating transaction element
FIELD_TAGS = dict(                         # normalized key -> XML element name
    id="Radnumer", date="Dagsetning", value_date="Vaxtadagsetning", amount="Upphaed",
    balance="Stada", description="Skyring", text="Texti", counterparty="NafnVidtakandaEdaGreidanda",
    kennitala="KennitalaMottakandaEdaGreidanda", reference="Tilvisun", invoice_no="Sedilnumer",
    trans_key="Faerslulykill", text_key="Textalykill", currency="StadaMynt")
EXTRA_TAGS = ("InnUt", "Banki", "Hofudbok", "Reikningsnumer", "UpphaedEngirAukastafir",
              "Greidslubanki", "Bunkanumer", "Numer", "AsIdentity")


def _reject_doctype(*_):
    raise ValueError("the XML has a DOCTYPE declaration; bank statements do not need one, so it was refused")


def parse_xml(raw):
    """Parse untrusted XML bytes. Refuses DOCTYPE, and with it every entity declaration."""
    declared = re.match(rb"""(?:\xef\xbb\xbf)?\s*<\?xml[^>]*?encoding=["']([\w.-]+)""", raw)
    source = raw
    if not raw.startswith((b"\xff\xfe", b"\xfe\xff")) and (
            not declared or declared.group(1).lower() in (b"utf-8", b"utf8")):
        try:
            raw.decode("utf-8")
        except UnicodeDecodeError:
            source = raw.decode(ENCODING)
    checker = expat.ParserCreate()
    checker.StartDoctypeDeclHandler = _reject_doctype
    try:
        checker.Parse(source, True)
    except expat.ExpatError as e:
        raise ValueError(f"not valid XML: {e}") from e
    return ET.fromstring(source)


def txt(element, tag):
    found = element.find(tag)
    if found is None:
        return None
    return (found.text or "").strip() or None


def required(value, name):
    if value is None:
        raise ValueError(f"{name} is missing")
    return value


def balance_breaks(rows):
    """Return [(row, expected_balance)] where the previous balance plus amounts does not fit."""
    breaks, running = [], None
    for row in rows:
        if running is not None:
            running += row["amount"]
        if row["balance"] is not None:
            if running is not None and abs(running - row["balance"]) > 0.005:
                breaks.append((row, running))
            running = row["balance"]
    return breaks


def order_rows(rows, by_id=False):
    """Sort by date. Files list a day's rows oldest or newest first, so the order within a
    day is the one that fits the running balance best."""
    if not rows:
        return rows
    in_file_order = sorted(rows, key=lambda r: r["date"])
    reversed_order = sorted(reversed(rows), key=lambda r: r["date"])
    candidates = [in_file_order, reversed_order]
    if rows[0]["date"] > rows[-1]["date"]:
        candidates.reverse()
    if by_id:
        def id_key(r):
            return (0, int(r["id"]), "") if re.fullmatch(r"[0-9]+", r["id"]) else (1, 0, r["id"])
        candidates.insert(0, sorted(rows, key=lambda r: (r["date"], id_key(r))))
    return min(candidates, key=lambda c: len(balance_breaks(c)))


def print_balance_check(label, rows):
    known = sum(r["balance"] is not None for r in rows)
    if known < 2:
        print(f"{label}: running balance not checked, the file has "
              + ("only one balance" if known else "no balances"))
        return
    breaks = balance_breaks(rows)
    if not breaks:
        print(f"{label}: running balance OK")
        return
    print(f"warning: {label}: running balance does not add up in {len(breaks)} place(s). "
          "Rows or a file may be missing.", file=sys.stderr)
    for row, expected in breaks[:10]:
        print(f"  {row['date']} id {row['id']}: expected {expected:,.2f}, file says {row['balance']:,.2f}",
              file=sys.stderr)
    if len(breaks) > 10:
        print(f"  ... and {len(breaks) - 10} more", file=sys.stderr)


def parse_record(f):
    currency = txt(f, FIELD_TAGS["currency"]) or "ISK"
    row = {}
    for key, tag in FIELD_TAGS.items():
        value = txt(f, tag)
        try:
            if key in ("date", "value_date"):
                value = parse_date(value, DATE_FORMAT)
            elif key in ("amount", "balance"):
                value = parse_amount(value, DECIMAL)
            if key in ("id", "date", "amount"):
                required(value, "value")
        except ValueError as e:
            raise ValueError(f"{tag}: {e}") from e
        row[key] = value
    row.update(currency=currency, amount_currency=currency, foreign_currency=None, foreign_amount=None,
               extra={k: txt(f, k) for k in EXTRA_TAGS})
    return row


def parse(path):
    with open(path, "rb") as f:
        root = parse_xml(f.read())
    acct_element = root.find(ACCOUNT_PATH)
    acct = (acct_element.text or "").strip() if acct_element is not None else ""
    if not acct:
        raise ValueError(f"no account number at {ACCOUNT_PATH}; this is not the XML layout this script reads")
    if not re.fullmatch(r"\w[\w .-]*", acct):  # it becomes part of a file name
        raise ValueError(f"unexpected account number {acct!r}")
    rows = []
    for n, record in enumerate(root.findall(RECORD_TAG), start=1):
        try:
            rows.append(parse_record(record))
        except ValueError as e:
            raise ValueError(f"row {n} (id {txt(record, FIELD_TAGS['id'])}): {e}") from e
    return acct, order_rows(rows, by_id=True)


def merge(acct, parsed):
    """Merge [(path, rows)] for one account. Returns (rows, number of duplicates dropped)."""
    parsed = sorted(parsed, key=lambda p: (p[1][0]["date"], p[1][-1]["date"]))
    seen, merged, dropped = {}, [], 0
    for path, rows in parsed:
        ids = [r["id"] for r in rows]
        if len(set(ids)) != len(ids):
            raise ValueError(f"account {acct}: {path} uses the same row id twice, so it cannot be merged safely")
        for row in rows:
            if row["id"] not in seen:
                seen[row["id"]] = (path, row)
                merged.append(row)
            elif seen[row["id"]][1] == row:
                dropped += 1
            else:
                raise ValueError(
                    f"account {acct}: id {row['id']} is a different transaction in {seen[row['id']][0]} "
                    f"and {path}. Export the whole period as one file instead.")
    return order_rows(merged, by_id=True), dropped


def main(argv):
    setup_stdout()
    ap = argparse.ArgumentParser(prog="parse_bank_xml.py", description="Bank statement XML to normalized JSON.")
    ap.add_argument("--out", metavar="DIR", help="output folder (default: next to the input file)")
    ap.add_argument("files", nargs="+", metavar="statement.xml")
    args = ap.parse_args(argv)

    by_account = {}
    for path in dict.fromkeys(args.files):
        try:
            acct, rows = parse(path)
        except (OSError, LookupError, ValueError, ET.ParseError) as e:
            print(f"error parsing {path}: {e}\nNothing was written.", file=sys.stderr)
            return 1
        if rows:
            by_account.setdefault(acct, []).append((path, rows))
        else:
            print(f"warning: {path} produced 0 transactions", file=sys.stderr)

    results = []
    for acct, parsed in by_account.items():
        folders = {os.path.dirname(os.path.abspath(p)) for p, _ in parsed}
        try:
            if not args.out and len(folders) > 1:
                raise ValueError(f"account {acct}: the files are in different folders, so choose one with --out DIR")
            rows, dropped = merge(acct, parsed) if len(parsed) > 1 else (parsed[0][1], 0)
        except ValueError as e:
            print(f"error: {e}\nNothing was written.", file=sys.stderr)
            return 1
        dest = os.path.join(args.out or folders.pop(), f"account-{acct}.json")
        results.append((acct, [os.path.basename(p) for p, _ in parsed], rows, dropped, dest))

    for acct, names, rows, dropped, dest in results:
        source = ", ".join(names)
        if os.path.exists(dest):
            try:
                previous = read_json(dest).get("source_file")
            except (ValueError, AttributeError):
                previous = "an unreadable file"
            if previous != source:
                print(f"warning: replacing {dest}, which was made from {previous}. "
                      "To combine files, pass them all in one command.", file=sys.stderr)
        write_json(dest, dict(account=acct, source_file=source, count=len(rows), transactions=rows))
        end = rows[-1]["balance"]
        end = "no balance in file" if end is None else f"{end:,.0f}"
        print(f"{acct}: {len(rows)} txns  {rows[0]['date']} → {rows[-1]['date']}  "
              f"sum={sum(r['amount'] for r in rows):,.0f}  end_balance={end}  -> {dest}")
        if len(names) > 1:
            print(f"{acct}: merged {len(names)} files, dropped {dropped} duplicate row(s)")
        print_balance_check(acct, rows)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
