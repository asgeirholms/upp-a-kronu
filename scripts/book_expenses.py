"""Book missing expenses into Payday from a reconciliation's unmatched bank/card rows.

This script creates expenses and nothing else. It never updates, cancels or deletes.

How it stays safe:
  - An expense is only created by CLONING the creditor's own earlier booking: account,
    VAT percentage and deductible flag come from the latest PAID single-line expense.
    Anything unclear goes on the MANUAL list and is never created: money in, zero, another
    currency, a future date, no creditor or more than one, no earlier booking, or recent
    bookings that disagree with each other or have more than one line.
  - Two steps. `--plan` writes a plan file and prints it with a short approval code.
    `--execute` needs that code, and refuses a plan that was changed, is older than
    24 hours, or belongs to another company than the one in .env.
  - Before writing, it pulls existing expenses again. Same creditor, amount (within 1 kr.)
    and date is skipped as a duplicate. These are not created either, a person has to
    decide: the same but up to 5 days from the expense's date or paid date; an unpaid bill or
    draft with the same creditor and amount, whatever its date (settle that bill in Payday);
    the same amount and date on another creditor; and the same purchase booked in foreign
    currency. The plan shows what the last data pull already reveals.
  - Every created expense is read back and checked. Any error stops the batch.
  - Each step is written to a new log file at once, before and after each create, so an
    interrupted run can be traced.

Usage:
  python3 scripts/book_expenses.py --plan --config data/booking-config.json
                                   --out data/booking-plan.json
  python3 scripts/book_expenses.py --execute --plan data/booking-plan.json
                                   --approve <code printed by --plan>
                                   [--max-total 500000] [--log data/booking-log.jsonl]

Config file (--config). All company-specific facts live here, not in this script:

  {
    "sources": [
      {"file": "data/recon/<name>.json",   # reconciliation output to read
       "key": "unmatched_bank",            # the list inside that file
       "payment_type_id": "<guid>",        # company.md section 5
       "label": "card-1234",               # shown in the plan (optional)
       "include_keywords": ["siminn", "argjald"],
       "exclude_keywords": ["innborgun"]}
    ],
    "vendor_map": [["statement text substring", "creditor name or id"]],
    "duplicate_guard": {"from": "YYYY-MM-DD", "to": "YYYY-MM-DD"},   # optional
    "pull_dir": "data/pull",               # optional, default "data/pull"
    "currency": "ISK"                      # optional, default "ISK"
  }

Semantics:
  - An item is dropped when its lowercased description + " " + counterparty contains any
    `exclude_keywords` entry. If `include_keywords` is non-empty, only items containing one
    of them are kept. Accents do not matter here: "siminn" also finds "SÍMINN". The plan
    says how many rows were left out this way, and their total.
  - `vendor_map` is matched lowercased in list order and the first match wins, so put the
    more specific substrings first. The description is searched first, then the counterparty.
    The second value is a creditor id, a full name, or part of a name. It must point to
    exactly one creditor.
  - `payment_type_id` must be in the pulled list of payment types. The plan shows its name.
  - The duplicate check covers 180 days before the first to 60 days after the last planned
    date, because Payday filters on the date of the bill and not on when it was paid.
    `duplicate_guard` can make that window wider, never narrower.
  - Relative paths inside the config resolve against the workspace root.
  - `pull_dir` must come from scripts/pull_data.py: its _meta.json says which company the
    data belongs to.

Log: one JSON object per line. "result" is INTENT (about to send), POSTED (Payday returned
an id), then CREATED. Others: SKIPPED_DUPLICATE, SKIPPED_ALREADY_CREATED, NEEDS_DECISION,
ERROR (Payday refused, nothing created), CREATED_UNVERIFIED (created, but the read-back
failed or differs) and UNKNOWN (it may or may not have been created: look in Payday).
"""
import argparse
import collections
import datetime
import glob
import hashlib
import json
import math
import os
import sys
import time
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from payday_client import OutcomeUnknown, PaydayClient, PaydayError
from common import WORKSPACE, mask_text, read_json, setup_stdout, write_json

DEFAULT_PULL_DIR = "data/pull"
DEFAULT_CURRENCY = "ISK"
GUARD_DAYS_BACK = 180   # how far the duplicate check reaches outside the plan's own dates:
GUARD_DAYS_AHEAD = 60   # a bill is often dated long before it is paid
NEAR_DAYS = 5         # same creditor and amount this close is a possible duplicate
TOLERANCE = 1.0       # kr.; Payday may round
PLAN_MAX_AGE = datetime.timedelta(hours=24)
RATE_TOLERANCE = 0.05  # card rate against booked rate, when only one side has the foreign amount
RECENT_BOOKINGS = 3   # this many latest bookings must agree before one is cloned
OLD_DAYS = 365        # warn when the row or the booking it copies is older than this
OPEN_STATUSES = ("UNPAID", "DRAFT")

EXISTS = ("CREATED", "CREATED_UNVERIFIED", "POSTED")
UNRESOLVED = ("INTENT", "UNKNOWN")


def die(msg):
    raise SystemExit(f"config error: {msg}")


def resolve(path):
    """Config-internal paths are workspace-relative unless absolute."""
    return path if os.path.isabs(path) else os.path.join(WORKSPACE, path)


def now_utc():
    return datetime.datetime.now(datetime.timezone.utc)


def today():
    return datetime.date.today()


def fold(text):
    """Lower case without accents, so that "SÍMINN" and "siminn" are the same."""
    text = "".join(c for c in unicodedata.normalize("NFKD", text.lower()) if not unicodedata.combining(c))
    return text.replace("ð", "d").replace("þ", "th").replace("æ", "ae")


def show(text, width=None):
    """Statement text for the console: one line, personal ids masked."""
    text = " ".join(mask_text(text or "").split())
    return text[:width] if width else text


def money(x):
    return f"{x:,.2f}" if round(x % 1, 2) else f"{x:,.0f}"


# ---- config -----------------------------------------------------------------

def load_config(path):
    if not os.path.exists(path):
        raise SystemExit(f"config file not found: {path}")
    try:
        cfg = read_json(path)
    except ValueError as ex:
        raise SystemExit(f"config error: {path} is not valid JSON: {ex}")
    if not isinstance(cfg, dict):
        die("top level must be a JSON object")

    sources = cfg.get("sources")
    if not isinstance(sources, list) or not sources:
        die("'sources' must be a non-empty list of source objects")
    for i, s in enumerate(sources):
        where = f"sources[{i}]"
        if not isinstance(s, dict):
            die(f"{where} must be an object")
        for field in ("file", "key", "payment_type_id"):
            if not isinstance(s.get(field), str) or not s[field].strip():
                die(f"{where}.{field} is required and must be a non-empty string")
        if "label" in s and not isinstance(s["label"], str):
            die(f"{where}.label must be a string")
        for field in ("include_keywords", "exclude_keywords"):
            kws = s.get(field) or []
            if not isinstance(kws, list) or any(not isinstance(k, str) for k in kws):
                die(f"{where}.{field} must be a list of strings")

    vmap = cfg.get("vendor_map")
    if not isinstance(vmap, list) or not vmap:
        die("'vendor_map' must be a non-empty list of [statement text, creditor name] pairs")
    for i, pair in enumerate(vmap):
        if (not isinstance(pair, (list, tuple)) or len(pair) != 2
                or any(not isinstance(x, str) or not x.strip() for x in pair)):
            die(f"vendor_map[{i}] must be a pair of two non-empty strings, got {pair!r}")

    guard = cfg.get("duplicate_guard")
    if guard is not None:
        if not isinstance(guard, dict):
            die("'duplicate_guard' must be an object with 'from' and 'to' dates (YYYY-MM-DD)")
        for field in ("from", "to"):
            if iso_date(guard.get(field)) != guard.get(field) or not guard.get(field):
                die(f"duplicate_guard.{field} must be a YYYY-MM-DD date, got {guard.get(field)!r}")
        if guard["from"] > guard["to"]:
            die(f"duplicate_guard.from ({guard['from']}) is after .to ({guard['to']})")

    if not isinstance(cfg.get("pull_dir", DEFAULT_PULL_DIR), str):
        die("'pull_dir' must be a string")
    if not isinstance(cfg.get("currency", DEFAULT_CURRENCY), str):
        die("'currency' must be a string")
    return cfg


def iso_date(value):
    """The YYYY-MM-DD part of a date or datetime string, or None if it is not a date."""
    try:
        return datetime.date.fromisoformat(str(value or "")[:10]).isoformat()
    except ValueError:
        return None


# ---- plan -------------------------------------------------------------------

def collect_items(sources):
    """Read each source file and select the rows to consider, per its keyword filters.

    Returns (items, [{"source", "count", "amount"} for rows the filters left out])."""
    items, filtered = [], []
    for s in sources:
        path = resolve(s["file"])
        if not os.path.exists(path):
            raise SystemExit(f"source file not found: {path} (sources[].file)")
        data = read_json(path)
        if not isinstance(data, dict) or s["key"] not in data:
            raise SystemExit(f"key '{s['key']}' not found in {path}")
        rows = data[s["key"]]
        if not isinstance(rows, list) or any(not isinstance(t, dict) for t in rows):
            raise SystemExit(f"key '{s['key']}' in {path} is not a list of rows")
        include = [fold(k) for k in s.get("include_keywords") or []]
        exclude = [fold(k) for k in s.get("exclude_keywords") or []]
        label = s.get("label") or os.path.splitext(os.path.basename(s["file"]))[0]
        left_out = []
        for t in rows:
            hay = fold((t.get("description") or "") + " " + (t.get("counterparty") or ""))
            if any(k in hay for k in exclude) or (include and not any(k in hay for k in include)):
                left_out.append(t.get("amount"))
                continue
            items.append({"src": label, "pt": s["payment_type_id"], "txn": t})
        if left_out:
            filtered.append({"source": label, "count": len(left_out),
                             "amount": round(sum(a for a in left_out if is_number(a)), 2)})
    return items, filtered


def is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def foreign_side(txn, base):
    """(amount, currency) of the purchase abroad behind a card row; None where not known."""
    extra = txn.get("extra") or {}
    amount = next((a for a in (txn.get("foreign_amount"), extra.get("foreign_amount")) if is_number(a) and a), None)
    if amount is None:
        return None, None
    currency = (txn.get("foreign_currency") or txn.get("currency") or "").strip().upper()
    known = len(currency) == 3 and currency != base
    return round(abs(amount), 2), currency if known else None


def amount_currency(txn, base):
    """Currency of txn["amount"], or None if the row does not say."""
    if txn.get("amount_currency"):
        return txn["amount_currency"].strip().upper()
    # Older card rows put the purchase currency in "currency" while "amount" is what the
    # card was charged, in base currency. A foreign amount next to it gives that away.
    foreign = (txn.get("extra") or {}).get("foreign_amount")
    if foreign in (None, ""):
        foreign = txn.get("foreign_amount")
    if foreign not in (None, ""):
        return base
    return (txn.get("currency") or "").strip().upper() or None


def amount_problem(txn, base):
    """Why this row cannot become an expense, or None."""
    amount = txn.get("amount")
    if amount is None or not txn.get("date"):
        return "source row has no date or no amount"
    if iso_date(txn["date"]) is None:
        return f"date {txn['date']!r} is not YYYY-MM-DD"
    if iso_date(txn["date"]) > today().isoformat():
        return "the date is in the future"
    if not is_number(amount):
        return "amount is not a number"
    if amount > 0:
        return "money in: refund or deposit, not an expense"
    if round(amount, 2) == 0:
        return "amount is zero"
    cur = amount_currency(txn, base)
    if cur and cur != base:
        return f"amount is in {cur}, not {base}"
    return None


def active_creditors(expenses, creditors):
    """{id: name} of every creditor seen, without archived ones."""
    found = {}
    for e in expenses:
        cred = e.get("creditor") or {}
        if cred.get("id"):
            found[cred["id"]] = cred.get("name") or ""
    for cred in creditors:
        if cred.get("archived"):
            found.pop(cred.get("id"), None)
        elif cred.get("id"):
            found[cred["id"]] = cred.get("name") or ""
    return found


def find_creditor(txn, vendor_map, creditors):
    """(creditor id, None), or (None, reason) unless exactly one creditor fits."""
    wanted = None
    for field in ("description", "counterparty"):
        text = (txn.get(field) or "").lower()
        wanted = next((c.strip().lower() for k, c in vendor_map if k.lower() in text), None)
        if wanted:
            break
    if not wanted:
        return None, "no vendor_map entry matches the text"
    # A full name beats a partial one, else "Nafn" could never be told from "Nafn Plus".
    for test in (lambda i, n: wanted in (i.lower(), n.strip().lower()),
                 lambda i, n: wanted in n.lower()):
        hits = [i for i, n in creditors.items() if test(i, n)]
        if len(hits) == 1:
            return hits[0], None
        if hits:
            names = ", ".join(sorted(creditors[i] for i in hits)[:4])
            return None, (f"'{wanted}' fits {len(hits)} creditors ({names}); "
                          "put the full name or the creditor id in vendor_map")
    return None, f"no active creditor matches '{wanted}'"


def booking_pattern(expense):
    """(account, VAT percentage, deductible), or None if the expense is not a single line."""
    lines = expense.get("lines") or []
    if len(lines) != 1:
        return None
    return lines[0].get("accountId"), lines[0].get("vatPercentage"), expense.get("deductible")


def booked_as(expense):
    return f"{expense.get('voucher') or expense.get('id')} dated {iso_date(expense.get('date'))}"


def find_template(expenses, creditor_id, payment_type_id, row_date):
    """(expense to clone, warnings, None), or (None, [], reason)."""
    booked = sorted((e for e in expenses
                     if e.get("status") != "DRAFT"
                     and (e.get("creditor") or {}).get("id") == creditor_id
                     and iso_date(e.get("date"))), key=lambda e: e["date"], reverse=True)
    paid = [e for e in booked if e.get("status") == "PAID" and booking_pattern(e)]
    if not paid:
        return None, [], "no earlier PAID single-line expense for this creditor"
    warnings = []
    same_type = [e for e in paid if (e.get("paymentType") or {}).get("id") == payment_type_id]
    if same_type:
        # Unpaid bills have no payment type yet, but show how the creditor is booked now.
        pool = [e for e in booked if e.get("status") != "PAID"
                or (e.get("paymentType") or {}).get("id") in (payment_type_id, None)]
    else:
        pool = booked
        warnings.append("no earlier booking with this payment type; copied from another one")
    recent = pool[:RECENT_BOOKINGS]
    if any(booking_pattern(e) is None for e in recent):
        return None, [], f"one of the last {len(recent)} bookings for this creditor is not a single line"
    template = (same_type or paid)[0]
    pattern = booking_pattern(template)
    if any(booking_pattern(e) != pattern for e in recent):
        return None, [], (f"the last {len(recent)} bookings for this creditor differ in account, "
                          "VAT or deductible")
    account, vat, deductible = pattern
    if not account or vat is None:
        return None, [], "the earlier booking has no account or VAT percentage to copy"
    if not isinstance(deductible, bool):
        return None, [], "the earlier booking does not say whether VAT is deductible"
    if booked[0]["date"] > template["date"] and booking_pattern(booked[0]) != pattern:
        warnings.append(f"a newer booking with another payment type, {booked_as(booked[0])}, "
                        "has another account, VAT or deductible")
    age = datetime.date.fromisoformat(row_date) - datetime.date.fromisoformat(iso_date(template["date"]))
    if age.days > OLD_DAYS:
        warnings.append("copied from a booking more than 12 months older than this row")
    return template, warnings, None


def payment_type_names(pull_dir, sources):
    """{id: name}. Refuses a config with a payment type that Payday does not have."""
    path = os.path.join(pull_dir, "paymenttypes-expenses.json")
    if not os.path.exists(path):
        raise SystemExit(f"{path} is missing. Run scripts/pull_data.py --refresh and plan again.")
    data = read_json(path)
    if isinstance(data, dict):
        data = next((v for v in data.values() if isinstance(v, list)), [])
    names = {t["id"]: t.get("name") or t.get("title") or t.get("description") or "no name"
             for t in data if isinstance(t, dict) and t.get("id")}
    for i, s in enumerate(sources):
        if s["payment_type_id"] not in names:
            die(f"sources[{i}].payment_type_id {s['payment_type_id']!r} is not one of the payment types "
                f"for expenses in Payday: {', '.join(sorted(map(str, names.values()))) or 'none'}")
    return names


def build_plan(cfg):
    """Return (plan rows, manual rows, filtered counts, earliest open bill that a row may be paying)."""
    pull_dir = resolve(cfg.get("pull_dir") or DEFAULT_PULL_DIR)
    base = (cfg.get("currency") or DEFAULT_CURRENCY).strip().upper()
    expenses = read_json(os.path.join(pull_dir, "expenses.json"))
    cred_path = os.path.join(pull_dir, "creditors.json")
    creditors = active_creditors(expenses, read_json(cred_path) if os.path.exists(cred_path) else [])
    acct_display = {
        a.get("id"): f"{a.get('code', a.get('number', ''))} {a.get('name', '')}".strip()
        for a in read_json(os.path.join(pull_dir, "expense-accounts.json"))}
    payment_types = payment_type_names(pull_dir, cfg["sources"])

    plan, manual = [], []
    twins = collections.defaultdict(list)
    items, filtered = collect_items(cfg["sources"])
    for it in items:
        t = it["txn"]
        desc = t.get("description") or t.get("counterparty") or ""
        tpl, warnings, cred_id = None, [], None
        why = amount_problem(t, base)
        if not why:
            cred_id, why = find_creditor(t, cfg["vendor_map"], creditors)
        if not why:
            tpl, warnings, why = find_template(expenses, cred_id, it["pt"], iso_date(t["date"]))
        if not why:
            date, amount, recon_id = iso_date(t["date"]), round(-t["amount"], 2), t.get("id")
            same = twins[(cred_id, date, amount)]
            if same and (recon_id is None or any(p["recon_id"] in (None, recon_id) for p in same)):
                why = "same creditor, date and amount as another row, without its own row id"
        if why:
            manual.append({"recon_id": t.get("id"), "source": it["src"], "date": t.get("date"),
                           "description": desc, "amount": t.get("amount"), "reason": why})
            continue

        if (today() - datetime.date.fromisoformat(date)).days > OLD_DAYS:
            warnings.append("the row is more than 12 months old; check the year")
        if amount_currency(t, base) is None:
            warnings.append(f"the row has no currency; assumed {base}")
        if (tpl.get("currencyCode") or base).upper() != base:
            warnings.append(f"the earlier booking is in {tpl['currencyCode']}, this one will be in {base}")
        if recon_id is None:
            warnings.append("the row has no id, so earlier runs cannot be checked for it")
        line_tpl = tpl["lines"][0]
        foreign_amount, foreign_currency = foreign_side(t, base)
        row = {
            "recon_id": recon_id,
            "source": it["src"],
            "statement_amount": t["amount"],
            "foreign_amount": foreign_amount,
            "foreign_currency": foreign_currency,
            "template_expense": tpl["id"],
            "template_voucher": tpl.get("voucher"),
            "template_date": iso_date(tpl["date"]),
            "payment_type_name": payment_types[it["pt"]],
            "creditor_name": creditors[cred_id],
            "account_display": acct_display.get(line_tpl["accountId"], line_tpl["accountId"]),
            "warnings": warnings,
            "payload": {
                "creditor": {"id": cred_id},
                "date": date,
                "status": "PAID",
                "paidDate": date,
                "dueDate": date,
                "finalDueDate": date,
                "paymentType": {"id": it["pt"]},
                "reference": "",
                "deductible": tpl["deductible"],
                "lines": [{
                    "description": desc,
                    "quantity": 1,
                    "unitPriceIncludingVat": amount,
                    "vatPercentage": line_tpl["vatPercentage"],
                    "accountId": line_tpl["accountId"],
                }],
            },
        }
        same.append(row)
        plan.append(row)
    for group in twins.values():
        if len(group) > 1:
            for row in group:
                row["warnings"].append(f"IDENTICAL TWIN: {len(group)} rows with the same creditor, "
                                       "date and amount; check that all are real")
    plan.sort(key=lambda p: p["payload"]["date"])
    # What the pulled data already shows. The same check runs on fresh data before booking.
    for row, verdict in zip(plan, check_rows(plan, expenses, {}, base)):
        if verdict:
            row["warnings"].append(f"WILL NOT BE CREATED: {verdict[1]}")
    open_bills = [iso_date(e.get("date")) for e in expenses for p in plan
                  if (e.get("creditor") or {}).get("id") == p["payload"]["creditor"]["id"]
                  and e.get("status") in OPEN_STATUSES and same_purchase(p, e, base)]
    return plan, manual, filtered, min((d for d in open_bills if d), default=None)


def guard_window(plan, configured=None):
    """Expense dates to check for duplicates. A configured window can only widen the derived one."""
    dates = [datetime.date.fromisoformat(p["payload"]["date"]) for p in plan]
    if not dates:
        return configured
    start = (min(dates) - datetime.timedelta(days=GUARD_DAYS_BACK)).isoformat()
    end = (max(dates) + datetime.timedelta(days=GUARD_DAYS_AHEAD)).isoformat()
    if configured:
        start, end = min(start, configured["from"]), max(end, configured["to"])
    return {"from": start, "to": end}


def plan_hash(doc):
    """Short code over the whole plan file, so any edit after review is noticed."""
    text = json.dumps(doc, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]


def row_amount(p):
    return p["payload"]["lines"][0]["unitPriceIncludingVat"]


def plan_total(plan):
    return round(sum(row_amount(p) for p in plan), 2)


def pull_company(pull_dir):
    path = os.path.join(pull_dir, "_meta.json")
    company = (read_json(path).get("company") or {}) if os.path.exists(path) else {}
    if not company.get("id"):
        raise SystemExit(f"{path} does not say which company the data belongs to. "
                         "Run scripts/pull_data.py --refresh and plan again.")
    return {"id": company["id"], "name": company.get("name")}


def cmd_plan(config_path, out_path):
    cfg = load_config(config_path)
    company = pull_company(resolve(cfg.get("pull_dir") or DEFAULT_PULL_DIR))
    plan, manual, filtered, open_from = build_plan(cfg)
    cur = (cfg.get("currency") or DEFAULT_CURRENCY).strip().upper()
    window = guard_window(plan, cfg.get("duplicate_guard"))
    if open_from:  # an old unpaid bill must also be found when the plan is executed
        window["from"] = min(window["from"], open_from)
    doc = {
        "generated": now_utc().isoformat(timespec="seconds"),
        "config": config_path,
        "company": company,
        "currency": cur,
        "duplicate_guard": window,
        "plan": plan,
        "manual": manual,
        "filtered_out": filtered,
    }
    write_json(out_path, doc)
    code = plan_hash(doc)

    print(f"PLAN for {company['name'] or company['id']}: {len(plan)} expenses to create -> {out_path}")
    print("Amounts are as on the statement: minus is money out.")
    print(f"{'date':10s} {cur[:12]:>12s} {'vat%':>5s} {'VAT':8s} {'creditor':28s} {'account':34s} description")
    for p in plan:
        pl = p["payload"]
        ln = pl["lines"][0]
        print(f"{pl['date']:10s} {money(p['statement_amount']):>12s} {ln['vatPercentage']:>5g} "
              f"{'deduct' if pl['deductible'] else 'no deduct':9s}{show(p['creditor_name'], 28):28s} "
              f"{show(p['account_display'], 34):34s} {show(ln['description'], 45)}")
        print(f"{'':10s}   pay with {show(p['payment_type_name'], 40)}; copied from "
              f"{show(str(p['template_voucher'] or p['template_expense']))} dated {p['template_date']}")
        for w in p["warnings"]:
            print(f"{'':10s} ! {show(w)}")
    by_src = collections.Counter(p["source"] for p in plan)
    breakdown = ", ".join(f"{k}: {v}" for k, v in sorted(by_src.items())) or "none"
    if manual:
        print(f"\nMANUAL (NOT created, handle in Payday): {len(manual)}")
        for m in manual:
            amount = m["amount"]
            amt = money(amount) if is_number(amount) else str(amount)
            print(f"  {str(m['date'] or '')[:10]:10s} {amt:>12s}  {show(m['description'], 45):45s} | "
                  f"{show(m['reason'])}")
    if filtered:
        print("\nFILTERED OUT by include_keywords and exclude_keywords (NOT created, not listed above):")
        for f in filtered:
            print(f"  {show(f['source'])}: {f['count']} rows, sum {money(f['amount'])}")
    print("\nPAYMENT TYPES")
    for (src, name), rows in sorted(collections.Counter(
            (p["source"], p["payment_type_name"]) for p in plan).items()):
        print(f"  {show(src)}: {show(name)} ({rows} rows)")
    print(f"\nTOTAL    {money(plan_total(plan))} {cur}")
    print(f"COUNT    {len(plan)} ({breakdown})")
    print(f"WARNINGS {sum(len(p['warnings']) for p in plan)}")
    print(f"APPROVAL CODE {code}")
    if plan:
        print("\nReview every line above. Nothing is written to Payday until you approve this plan "
              f"and, within 24 hours, run:\n  python3 scripts/book_expenses.py --execute "
              f"--plan {out_path} --approve {code}")
    return doc


# ---- log --------------------------------------------------------------------

class Log:
    """Append-only JSONL. Every line is on disk before the next step starts."""

    def __init__(self, path, company_id):
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        root, ext = os.path.splitext(path)
        stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
        tries = [path] + [f"{root}-{stamp}{n}{ext}" for n in [""] + [f"-{i}" for i in range(2, 100)]]
        for candidate in tries:
            try:
                fd = os.open(candidate, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
                break
            except FileExistsError:
                continue
        else:
            raise SystemExit(f"could not create a new log file next to {path}")
        self.path, self.company_id = candidate, company_id
        self._f = os.fdopen(fd, "w", encoding="utf-8", newline="\n")

    def write(self, row, result, **more):
        entry = {"at": now_utc().isoformat(timespec="seconds"), "company_id": self.company_id,
                 "result": result, **more, **row}
        self._f.write(json.dumps(entry, ensure_ascii=False) + "\n")
        self._f.flush()
        os.fsync(self._f.fileno())

    def close(self):
        self._f.close()


def default_log_path(plan_path):
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    return os.path.join(os.path.dirname(plan_path), f"booking-log-{stamp}.jsonl")


def read_earlier_logs(folders, company_id):
    """{recon_id: {(date, amount): last entry}} from every booking log in the folders.

    Reads .jsonl logs and the .json logs of older versions."""
    history = collections.defaultdict(dict)
    paths = {os.path.realpath(p) for folder in folders for ext in ("json", "jsonl")
             for p in glob.glob(os.path.join(glob.escape(folder or "."), f"*.{ext}"))}
    for path in sorted(paths, key=lambda p: (os.path.getmtime(p), p)):
        entries = []
        try:
            if path.endswith(".jsonl"):
                with open(path, encoding="utf-8") as f:
                    for line in f:
                        try:
                            entries.append(json.loads(line))
                        except ValueError:
                            pass  # a crash can cut the last line; the line before it still counts
            else:
                data = read_json(path)
                entries = data if isinstance(data, list) else []
        except (OSError, ValueError) as ex:
            raise SystemExit(f"could not read {path} while looking for earlier booking logs: {ex}\n"
                             "Nothing was created. Fix or move the file and try again.")
        for e in entries:
            if not isinstance(e, dict) or "result" not in e or e.get("recon_id") is None:
                continue
            if not isinstance(e.get("payload"), dict) or e.get("company_id", company_id) != company_id:
                continue
            if e["result"] == "ERROR" and "at" not in e:
                # Older versions also wrote ERROR when an expense was created but looked wrong.
                e["result"] = "UNKNOWN"
            seen = history[str(e["recon_id"])]
            key = (e["payload"]["date"], row_amount(e))
            # A later skip or refusal must not hide that the expense was created.
            if e["result"] in EXISTS or (e["result"] in UNRESOLVED + ("ERROR",)
                                         and seen.get(key, {}).get("result") not in EXISTS):
                seen[key] = e
    return history


# ---- duplicate guard --------------------------------------------------------

def same_amount(p, expense):
    return abs((expense.get("amountIncludingVat") or 0) - row_amount(p)) <= TOLERANCE + 1e-6


def same_purchase(p, expense, base=DEFAULT_CURRENCY):
    """Same amount, also when the expense was booked in foreign currency at another rate."""
    if same_amount(p, expense):
        return True
    currency, foreign = (expense.get("currencyCode") or base).upper(), expense.get("foreignAmountIncludingVat")
    if currency == base or not is_number(foreign) or not foreign:
        return False
    if p.get("foreign_amount") and p.get("foreign_currency") == currency:
        return abs(abs(foreign) - p["foreign_amount"]) < 0.015
    amount = row_amount(p)
    return abs((expense.get("amountIncludingVat") or 0) - amount) <= amount * RATE_TOLERANCE


def days_apart(p, expense):
    """Days between the plan row and the expense's date or paid date, whichever is closer.

    The paid date matters: a bill is often dated weeks before it is paid. Due dates are used
    only when there is no paid date, else a paid monthly bill would block the next month's."""
    day = datetime.date.fromisoformat(p["payload"]["date"])
    keys = ("date", "paidDate") if iso_date(expense.get("paidDate")) else ("date", "dueDate", "finalDueDate")
    dates = [iso_date(expense.get(k)) for k in keys]
    return min((abs((datetime.date.fromisoformat(d) - day).days) for d in dates if d), default=9999)


def check_rows(plan, fresh, history, base=DEFAULT_CURRENCY):
    """Decide per plan row: None to create it, else (result, reason).

    An existing expense is used up by the one plan row it matches exactly, so two real
    purchases on the same day are not both skipped because one of them is booked."""
    by_creditor = collections.defaultdict(list)
    for e in fresh:
        by_creditor[(e.get("creditor") or {}).get("id")].append(e)
    verdict = [None] * len(plan)

    def pool(p):
        return by_creditor[p["payload"]["creditor"]["id"]]

    unresolved = set()
    for i, p in enumerate(plan):
        seen = history.get(str(p["recon_id"]), {}) if p["recon_id"] is not None else {}
        entry = seen.get((p["payload"]["date"], row_amount(p)))
        if entry and entry["result"] in EXISTS:
            verdict[i] = ("SKIPPED_ALREADY_CREATED",
                          f"an earlier log says it was created as {entry.get('expense_id')}")
            mine = next((e for e in pool(p) if e.get("id") == entry.get("expense_id")), None)
            if mine:
                pool(p).remove(mine)
        elif entry and entry["result"] in UNRESOLVED:
            unresolved.add(i)
        elif any(e["result"] in EXISTS for e in seen.values()):
            verdict[i] = ("NEEDS_DECISION", "an earlier log used this row id for another date or "
                          "amount; if that was another period, move the old log to its archive")

    # Rows with an unknown earlier outcome match first: the expense found is most likely theirs.
    order = sorted((i for i in range(len(plan)) if verdict[i] is None),
                   key=lambda i: i not in unresolved)
    for limit in (0.005, TOLERANCE + 1e-6):
        for i in order:
            if verdict[i]:
                continue
            p = plan[i]
            hit = next((e for e in pool(p) if e.get("status") not in OPEN_STATUSES
                        and iso_date(e.get("date")) == p["payload"]["date"]
                        and abs((e.get("amountIncludingVat") or 0) - row_amount(p)) <= limit), None)
            if hit:
                pool(p).remove(hit)
                verdict[i] = ("SKIPPED_DUPLICATE", f"already in Payday as {hit.get('voucher') or hit.get('id')}")

    for i in order:
        if verdict[i]:
            continue
        p = plan[i]
        alike = [e for e in pool(p) if same_purchase(p, e, base)]
        bill = next((e for e in alike if e.get("status") in OPEN_STATUSES), None)
        near = min((e for e in alike if days_apart(p, e) <= NEAR_DAYS),
                   key=lambda e: days_apart(p, e), default=None)
        other = next((e for cred, es in by_creditor.items() if cred != p["payload"]["creditor"]["id"]
                      for e in es if same_amount(p, e) and days_apart(p, e) == 0), None)
        if bill:
            kind = "a draft" if bill["status"] == "DRAFT" else "an unpaid bill"
            verdict[i] = ("NEEDS_DECISION", f"already in Payday as {kind}, {booked_as(bill)}; "
                          "if this row pays it, settle it in Payday")
        elif near:
            verdict[i] = ("NEEDS_DECISION", f"possible duplicate of {booked_as(near)}")
        elif other:
            verdict[i] = ("NEEDS_DECISION", "the same amount and date is booked on another creditor, "
                          f"{(other.get('creditor') or {}).get('name') or 'no name'}, {booked_as(other)}")
        elif i in unresolved:
            verdict[i] = ("NEEDS_DECISION", "an earlier run stopped on this row and the outcome is "
                          "unknown; check in Payday and book it by hand if it is missing")
    return verdict


# ---- execute ----------------------------------------------------------------

def load_approved_plan(plan_path, approve, max_total=None):
    if not os.path.exists(plan_path):
        raise SystemExit(f"plan file not found: {plan_path} (run --plan first)")
    try:
        doc = read_json(plan_path)
    except ValueError as ex:
        raise SystemExit(f"{plan_path} is not valid JSON: {ex}")
    if not isinstance(doc, dict) or not isinstance(doc.get("plan"), list):
        raise SystemExit(f"{plan_path} is not a plan file produced by --plan")
    if not (doc.get("company") or {}).get("id"):
        raise SystemExit(f"{plan_path} does not say which company it is for. Make it again with --plan.")
    if not approve or approve.strip().lower() != plan_hash(doc):
        raise SystemExit("The approval code does not match this plan file, so the plan was changed or "
                         "replaced after review.\nNothing was created. Run --plan again and review it.")
    try:
        age = now_utc() - datetime.datetime.fromisoformat(doc["generated"])
    except (KeyError, TypeError, ValueError):
        raise SystemExit(f"{plan_path} has no valid creation time. Make it again with --plan.")
    if age > PLAN_MAX_AGE or age < -datetime.timedelta(minutes=5):
        raise SystemExit("This plan is more than 24 hours old, or dated in the future. "
                         "Nothing was created. Run --plan again and review it.")
    total = plan_total(doc["plan"])
    if max_total is not None and not total <= max_total:
        raise SystemExit(f"The plan total {money(total)} is above --max-total {money(max_total)}. "
                         "Nothing was created.")
    return doc


def readback_problems(sent, got):
    """Fields that differ between what was sent and what Payday stored."""
    if not isinstance(got, dict):
        return ["Payday returned no expense"]
    line, lines = sent["lines"][0], got.get("lines") or []
    stored = lines[0] if lines else {}
    checks = {
        "amount": abs((got.get("amountIncludingVat") or 0) - line["unitPriceIncludingVat"])
                  <= TOLERANCE + 1e-6,
        "status": got.get("status") == sent["status"],
        "creditor": (got.get("creditor") or {}).get("id") == sent["creditor"]["id"],
        "date": iso_date(got.get("date")) == sent["date"],
        "paid date": iso_date(got.get("paidDate")) in (None, sent["paidDate"]),
        "payment type": (got.get("paymentType") or {}).get("id") == sent["paymentType"]["id"],
        "deductible": got.get("deductible") is sent["deductible"],
        "number of lines": len(lines) == 1,
        "account": stored.get("accountId") == line["accountId"],
        "VAT percentage": stored.get("vatPercentage") == line["vatPercentage"],
    }
    return [name for name, ok in checks.items() if not ok]


def refused(ex):
    """True if Payday clearly rejected the request, so nothing was created."""
    if isinstance(ex, OutcomeUnknown) or not isinstance(ex, PaydayError):
        return False
    return ex.status is not None and 400 <= ex.status < 500 and ex.status != 408


def create_one(client, row, log):
    """Create and check one expense. Returns (result, expense id, voucher, message)."""
    payload = row["payload"]
    log.write(row, "INTENT")
    eid = None
    # BaseException: Ctrl-C during the call leaves the same doubt as a timeout.
    try:
        resp = client.post_expense(payload)
        eid = resp.get("id") if isinstance(resp, dict) else None
        if not eid:
            raise RuntimeError("Payday's answer had no expense id")
        log.write(row, "POSTED", expense_id=eid)
    except BaseException as ex:
        result = "CREATED_UNVERIFIED" if eid else "ERROR" if refused(ex) else "UNKNOWN"
        msg = f"{type(ex).__name__}: {ex}"[:500]
        try:
            log.write(row, result, expense_id=eid, error=msg)
        except OSError as log_ex:  # disk full: the id must still reach the screen
            msg += f" (and the log could not be written: {log_ex})"
        return result, eid, None, msg
    try:
        got = client.get(f"expenses/{eid}", {"include": "lines"})
        problems = readback_problems(payload, got)
        msg = "differs from the plan: " + ", ".join(problems) if problems else None
    except BaseException as ex:
        msg = f"could not read it back: {type(ex).__name__}: {ex}"[:500]
    if msg:
        log.write(row, "CREATED_UNVERIFIED", expense_id=eid, error=msg)
        return "CREATED_UNVERIFIED", eid, None, msg
    log.write(row, "CREATED", expense_id=eid, voucher=got.get("voucher"))
    return "CREATED", eid, got.get("voucher"), None


STOP_ADVICE = {
    "ERROR": "Payday refused this one. It was not created.",
    "CREATED_UNVERIFIED": "The expense WAS created. Open it in Payday and check it.",
    "UNKNOWN": "It may or may not have been created. Look for it in Payday before anything else.",
}


def cmd_execute(plan_path, approve, log_path=None, max_total=None, client=None):
    """Create the approved plan's expenses. Returns a Counter of results."""
    doc = load_approved_plan(plan_path, approve, max_total)
    plan, cur, company = doc["plan"], doc.get("currency") or DEFAULT_CURRENCY, doc["company"]
    counts = collections.Counter()
    if not plan:
        print("The plan is empty. Nothing to create.")
        return counts
    log_path = log_path or default_log_path(plan_path)

    client = client or PaydayClient()
    live = client.get("companies/me") or {}
    if str(live.get("id")) != str(company["id"]):
        raise SystemExit(f"The plan is for {company.get('name') or company['id']}, but .env logs in to "
                         f"{live.get('name') or live.get('id')}. Nothing was created.")

    history = read_earlier_logs({os.path.dirname(log_path), os.path.dirname(plan_path)}, company["id"])
    window = guard_window(plan, doc.get("duplicate_guard"))
    fresh, _ = client.get_all("expenses", {"from": window["from"], "to": window["to"], "include": "lines"})
    verdicts = check_rows(plan, fresh, history, cur)

    log = Log(log_path, company["id"])
    created_total = 0.0
    try:
        for n, (p, verdict) in enumerate(zip(plan, verdicts), 1):
            what = f"{p['payload']['date']} {show(p['creditor_name'], 28)} {money(row_amount(p))}"
            if verdict:
                result, reason = verdict
                log.write(p, result, reason=reason)
                counts[result] += 1
                print(f"[{n}/{len(plan)}] {result} {what}: {show(reason)}")
                continue
            result, eid, voucher, msg = create_one(client, p, log)
            counts[result] += 1
            if result != "CREATED":
                print(f"[{n}/{len(plan)}] {result} {what} -> {eid or 'no id'}")
                print(f"\nSTOPPED at {n} of {len(plan)}. {STOP_ADVICE[result]}\n{show(msg)}\n"
                      f"{counts['CREATED']} created before this. Log -> {log.path}")
                sys.exit(1)
            created_total += row_amount(p)
            print(f"[{n}/{len(plan)}] CREATED {what} -> {eid} {voucher or ''}".rstrip())
            time.sleep(0.3)
    finally:
        log.close()

    print(f"\nDONE: {counts['CREATED']} created ({money(created_total)} {cur}), "
          f"{counts['SKIPPED_DUPLICATE']} already in Payday, "
          f"{counts['SKIPPED_ALREADY_CREATED']} created by an earlier run, "
          f"{counts['NEEDS_DECISION']} need your decision. Log -> {log.path}")
    if counts["NEEDS_DECISION"]:
        print("Rows marked NEEDS_DECISION were NOT created. Check them in Payday and book by hand "
              "if they are missing.")
    return counts


def main(argv=None):
    setup_stdout()
    ap = argparse.ArgumentParser(
        description="Create missing Payday expenses by cloning each creditor's earlier booking.")
    ap.add_argument("--plan", nargs="?", const=True, metavar="PLAN_JSON",
                    help="with no value: build a plan from --config. "
                         "With --execute: the plan file to use.")
    ap.add_argument("--execute", action="store_true",
                    help="create the expenses in the approved --plan file")
    ap.add_argument("--config", default="data/booking-config.json",
                    help="config JSON for --plan (default: data/booking-config.json)")
    ap.add_argument("--out", default="data/booking-plan.json",
                    help="where --plan writes the plan (default: data/booking-plan.json)")
    ap.add_argument("--approve", metavar="CODE",
                    help="with --execute: the approval code that --plan printed (required)")
    ap.add_argument("--max-total", type=float, metavar="AMOUNT",
                    help="with --execute: refuse if the plan total is higher than this")
    ap.add_argument("--log", metavar="PATH",
                    help="with --execute: log file (default: booking-log-<time>.jsonl next to the plan). "
                         "An existing file is never overwritten; the time is added to the name.")
    args = ap.parse_args(argv)

    if args.execute:
        if not isinstance(args.plan, str):
            ap.error("--execute needs the approved plan file: --execute --plan data/booking-plan.json")
        if not args.approve:
            ap.error("--execute needs --approve <code>, printed by --plan")
        try:
            cmd_execute(args.plan, args.approve, args.log, args.max_total)
        except PaydayError as ex:  # only the reads before the first create can end up here
            raise SystemExit(f"{ex}\nNothing was created.")
    elif args.plan is True:
        cmd_plan(args.config, args.out)
    elif isinstance(args.plan, str):
        ap.error("--plan <file> only makes sense with --execute; to build a plan use "
                 "--plan --config <file> --out <file>")
    else:
        ap.error("choose a mode: --plan (build) or --execute --plan <file> --approve <code> (create)")


if __name__ == "__main__":
    main()
