"""Pull Payday bookkeeping data for reconciliation. Read-only; cache-first.

Usage:
  python3 scripts/pull_data.py [--refresh] [--from YYYY-MM-DD] [--to YYYY-MM-DD]
                               [--accounts 0000,0001] [--out FOLDER]

  --accounts  comma-separated GL codes to pull account statements for. There is no
              default: take the codes for your bank accounts and payment cards from
              company.md sections 2 and 3. Omit it and no statements are pulled.
  --from      defaults to 1 January of the previous year, so that earlier bookings are
              there to compare with in January.
  --to        defaults to today.
  --refresh   fetch everything again instead of reusing earlier files.
  --out       folder to write to (default data/pull).

The dates apply to expenses and account statements. Invoices are always pulled in full,
because a later credit note or cancellation can change an earlier period.

_meta.json in the same folder records the company, the server and how each file was
fetched. A file is reused only if all of that still matches.
"""
import argparse
import datetime
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import parse_date, read_json, setup_stdout, write_json
from payday_client import PaydayClient, PaydayError, WORKSPACE

OUT = os.path.join(WORKSPACE, "data", "pull")


def now():
    return datetime.datetime.now(datetime.timezone.utc)


def age_text(pulled_at):
    minutes = int((now() - datetime.datetime.fromisoformat(pulled_at)).total_seconds() // 60)
    for size, unit in ((1440, "day"), (60, "hour"), (1, "minute")):
        if minutes >= size:
            n = minutes // size
            return f"{n} {unit}{'' if n == 1 else 's'} ago"
    return "just now"


def read_or_none(path):
    try:
        return read_json(path)
    except (OSError, ValueError):
        return None


def company_key(company):
    return (company or {}).get("id") or (company or {}).get("ssn")


class Puller:
    """Writes files to one folder and keeps its _meta.json correct."""

    def __init__(self, client, out, refresh):
        self.client, self.out, self.refresh = client, out, refresh
        self.reused = False
        self.meta_path = os.path.join(out, "_meta.json")
        old_meta = read_or_none(self.meta_path) or {}

        company = client.get("companies/me")
        if not company_key(company):
            raise SystemExit("Payday did not say which company this login belongs to. Nothing was pulled.")
        old_company = old_meta.get("company") or read_or_none(os.path.join(out, "company.json"))
        if old_company and company_key(old_company) != company_key(company):
            raise SystemExit(
                f"{out} holds data for {old_company.get('name')}, but .env logs in to "
                f"{company.get('name')}. Nothing was pulled. Move that folder away, or use "
                "--out with another folder.")

        same_server = old_meta.get("base_url") == client.base
        self.meta = {"company": {k: company.get(k) for k in ("id", "name", "ssn")},
                     "base_url": client.base,
                     "files": old_meta.get("files", {}) if same_server else {}}
        self.store("company.json", {}, company, None)

    def store(self, name, params, data, total):
        # Forget the old entry first: if we are interrupted, the file is fetched again
        # instead of being taken for something it is not.
        if self.meta["files"].pop(name, None):
            write_json(self.meta_path, self.meta)
        write_json(os.path.join(self.out, name), data)
        count = len(data) if isinstance(data, list) else 1
        self.meta["files"][name] = {"params": params, "pulled_at": now().isoformat(timespec="seconds"),
                                    "count": count, "total": total}
        write_json(self.meta_path, self.meta)
        print(f"  {name}: {count} rows, fetched" if isinstance(data, list) else f"  {name}: fetched")

    def pull(self, name, path, params=None, paged=False, **kwargs):
        params = params or {}
        entry = self.meta["files"].get(name)
        if not self.refresh and entry and entry["params"] == params:
            if read_or_none(os.path.join(self.out, name)) is not None:
                print(f"  {name}: {entry['count']} rows, reused (fetched {age_text(entry['pulled_at'])})")
                self.reused = True
                return
        if paged:
            data, envelope = self.client.get_all(path, params, **kwargs)
            self.store(name, params, data, envelope.get("total"))
        else:
            self.store(name, params, self.client.get(path, params), None)

    def other_statements(self, wanted):
        folder = os.path.join(self.out, "statements")
        found = os.listdir(folder) if os.path.isdir(folder) else []
        return sorted(f for f in found if f.endswith(".json") and f not in wanted)


def parse_args(argv):
    today = datetime.date.today()
    ap = argparse.ArgumentParser(description="Pull Payday data into data/pull/ (read-only, cache-first).")
    ap.add_argument("--refresh", action="store_true", help="fetch again instead of reusing earlier files")
    ap.add_argument("--from", dest="date_from", default=f"{today.year - 1}-01-01",
                    help="start date YYYY-MM-DD (default: 1 January of the previous year)")
    ap.add_argument("--to", dest="date_to", default=today.isoformat(),
                    help="end date YYYY-MM-DD (default: today)")
    ap.add_argument("--accounts", default="",
                    help="comma-separated GL codes to pull account statements for, "
                         "e.g. 0000,0001 (see company.md sections 2 and 3)")
    ap.add_argument("--out", default=OUT, help="folder to write to (default: data/pull)")
    args = ap.parse_args(argv)
    try:
        args.date_from = parse_date(args.date_from, "YYYY-MM-DD")
        args.date_to = parse_date(args.date_to, "YYYY-MM-DD")
    except ValueError as e:
        ap.error(str(e))
    if not args.date_from or not args.date_to or args.date_from > args.date_to:
        ap.error("--from must be a date on or before --to")
    args.accounts = [x.strip() for x in args.accounts.split(",") if x.strip()]
    for code in args.accounts:
        if not re.fullmatch(r"[A-Za-z0-9_-]+", code):  # the code becomes a file name
            ap.error(f"{code!r} is not a GL code")
    return args


def main(argv=None):
    setup_stdout()
    args = parse_args(argv)
    dates = {"from": args.date_from, "to": args.date_to}
    try:
        p = Puller(PaydayClient(), args.out, args.refresh)
        print(f"{p.meta['company']['name']}, {args.date_from} to {args.date_to}")
        p.pull("accounts.json", "accounting/accounts", paged=True)
        p.pull("vat.json", "general/vat")
        p.pull("creditors.json", "accounting/creditors", {"balance": "true"}, paged=True)
        p.pull("paymenttypes-sales.json", "sales/paymenttypes")
        p.pull("paymenttypes-expenses.json", "expenses/paymenttypes")
        p.pull("expense-accounts.json", "expenses/accounts")
        p.pull("expenses.json", "expenses", {**dates, "include": "lines"}, paged=True)
        p.pull("invoices.json", "invoices/", {"include": "lines"}, paged=True)
        for code in args.accounts:
            p.pull(f"statements/{code}.json", "accounting/accountStatement",
                   {"dateFrom": args.date_from, "dateTo": args.date_to, "accountCode": code},
                   paged=True, item_keys=())
    except PaydayError as e:
        print(f"Stopped: {e}", file=sys.stderr)
        return 1

    if p.reused:
        print("Some files were reused. Add --refresh to fetch the newest data.")
    others = p.other_statements([f"{code}.json" for code in args.accounts])
    if others:
        print("Statements from an earlier run, not updated now: " + ", ".join(others))
    if not args.accounts:
        print("No --accounts given, so no account statements were pulled. Pass the GL codes "
              "for your bank accounts and payment cards, e.g. --accounts 0000,0001 "
              "(see company.md sections 2 and 3).", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
