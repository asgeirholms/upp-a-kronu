"""Build bookkeeping reports as one self-contained local HTML file. Reads local files only.

Usage:
  python3 scripts/report.py overview [--pull data/pull] [--from YYYY-MM-DD] [--to YYYY-MM-DD]
                                     [--out PATH] [--lang is|en] [--shareable]
  python3 scripts/report.py audit --findings findings.json [--out PATH] [--lang is|en]
  python3 scripts/report.py demo [--out-dir docs/demo] [--lang is|en]

The report opens in a browser, loads nothing from the internet and stores nothing. This script
prints only counts, totals, ledger codes and check results, never rows or names.
"""
import argparse
import base64
import datetime
import hashlib
import html
import json
import math
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common

ASSETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "report_assets")
PULL_DIR = os.path.join(common.WORKSPACE, "data", "pull")
OUT_DIR = os.path.join(common.WORKSPACE, "output")
DEMO_DIR = os.path.join(common.WORKSPACE, "docs", "demo")

AGE_BUCKETS = [("not_due", None, 0), ("d1_30", 1, 30), ("d31_60", 31, 60), ("d61_90", 61, 90),
               ("d90_plus", 91, None)]
COUNTED_EXPENSES = ("UNPAID", "PAID")
STALE_DAYS = 7
RATE_TOLERANCE = 0.05  # a credit note at another exchange rate can differ this much


# --- HTML -----------------------------------------------------------------------------------

def json_for_script(obj):
    """JSON that cannot end or upset the <script> element it is placed in."""
    text = json.dumps(obj, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    for ch in "<>&\u2028\u2029":
        text = text.replace(ch, "\\u%04x" % ord(ch))
    return text


def read_asset(name):
    # Text mode turns CRLF (Windows checkouts) into LF, as the browser does before hashing.
    with open(os.path.join(ASSETS, name), encoding="utf-8") as f:
        return f.read()


def csp_hash(text):
    return "sha256-" + base64.b64encode(hashlib.sha256(text.encode("utf-8")).digest()).decode()


def render(data, title, totals):
    """totals: [(label, text)] shown when the reader's browser has JavaScript turned off."""
    js, css = read_asset("report.js"), read_asset("report.css")
    csp = ("default-src 'none'; script-src '%s'; style-src '%s'; img-src data:; font-src data:; "
           "connect-src 'none'; object-src 'none'; frame-src 'none'; worker-src 'none'; "
           "media-src 'none'; manifest-src 'none'; base-uri 'none'; form-action 'none'"
           % (csp_hash(js), csp_hash(css)))
    is_ = data["lang"] == "is"
    esc = html.escape
    static = "".join(f"<dt>{esc(label)}</dt><dd>{esc(text)}</dd>" for label, text in totals)
    no_js = ("Kveikja þarf á JavaScript til að sjá alla skýrsluna. Helstu tölur:" if is_ else
             "Turn on JavaScript to see the full report. Key figures:")
    footer = ("Vinnuskjal, ekki ráðgjöf. Þú berð ábyrgð á þínu bókhaldi: farðu yfir tölurnar með bókaranum þínum. "
              "Kemur ekki í stað lögboðins bókhalds. Inniheldur trúnaðarupplýsingar." if is_ else
              "Working document, not advice. You are responsible for your books: review the figures with your "
              "accountant. Not the statutory bookkeeping record. Contains confidential data.")
    if data["demo"]:
        footer = ("Sýnigögn. Fyrirtækið og allar tölur eru tilbúningur." if is_ else
                  "Demo data. The company and all figures are invented.")
    return (
        f'<!DOCTYPE html>\n<html lang="{data["lang"]}">\n<head>\n<meta charset="utf-8">\n'
        f'<meta http-equiv="Content-Security-Policy" content="{csp}">\n'
        '<meta name="referrer" content="no-referrer">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        '<meta name="color-scheme" content="light dark">\n'
        f"<title>{esc(title)}</title>\n<style>{css}</style>\n</head>\n<body>\n"
        f'<noscript><main class="no-js"><h1>{esc(title)}</h1><p>{no_js}</p><dl>{static}</dl></main></noscript>\n'
        f'<div id="app"></div>\n<footer class="foot">{footer}</footer>\n'
        f'<script type="application/json" id="report-data">{json_for_script(data)}</script>\n'
        f"<script>{js}</script>\n</body>\n</html>\n")


def fmt(value):
    """1234567.5 -> '1.234.567,50' (decimals only when there are any)."""
    value = round(value, 2)
    text = f"{abs(value):,.0f}" if value == int(value) else f"{abs(value):,.2f}"
    return ("-" if value < 0 else "") + text.translate(str.maketrans(",.", ".,"))


# --- Overview -------------------------------------------------------------------------------

def load_pull(folder):
    """Read the pull files a report needs. Only the two ledgers are required."""
    pull = {}
    for name in ("company.json", "accounts.json", "expense-accounts.json", "creditors.json",
                 "expenses.json", "invoices.json", "_meta.json"):
        path = os.path.join(folder, name)
        if os.path.exists(path):
            pull[name] = common.read_json(path)
        elif name in ("expenses.json", "invoices.json"):
            raise SystemExit(f"{name} is missing in {folder}. Run scripts/pull_data.py first.")
    return pull


def iso_day(value):
    """'2026-05-27T00:00:00Z' -> '2026-05-27'; None if it is not a date."""
    try:
        return common.parse_date(value, "YYYY-MM-DD")
    except ValueError:
        return None


def number(value):
    ok = isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)
    return float(value) if ok else None


def line_nets(row):
    """Net amount per line, or None where the line has no usable price."""
    nets = []
    for line in row.get("lines") or []:
        quantity, price = number(line.get("quantity")), number(line.get("unitPriceExcludingVat"))
        discount = number(line.get("discountPercentage")) or 0
        nets.append(None if quantity is None or price is None
                    else quantity * price * (1 - discount / 100))
    return nets


def split_by_lines(row, total):
    """Share total between the lines by their net amount, so the parts always add up to total.

    Returns [(line or None, amount)]. None means the lines cannot explain the amount."""
    lines, nets = row.get("lines") or [], line_nets(row)
    if len(lines) == 1:
        return [(lines[0], total)]
    if not lines or None in nets or abs(sum(nets)) < 0.005:
        return [(None, total)]
    return [(line, total * net / sum(nets)) for line, net in zip(lines, nets)]


def vat_shares(parts):
    """Share VAT by net amount times rate, or by net amount when a line has no rate."""
    weights = [None if line is None or number(line.get("vatPercentage")) is None
               else share * number(line.get("vatPercentage")) for line, share in parts]
    if None in weights or abs(sum(weights)) < 1e-9:
        return [share for _, share in parts]
    return [w / sum(weights) for w in weights]


def lines_disagree(row, net):
    nets = line_nets(row)
    return bool(nets) and (None in nets or abs(abs(sum(nets)) - abs(net)) > len(nets))


def sales_effects(invoices, count):
    """Turn invoices into dated, signed effects on turnover and output VAT.

    A credit note is always negative on its own date. A cancelled invoice still counts on its
    invoice date; its credit note takes it back. If there is no credit note, the cancellation
    itself is counted on the cancellation date, so neither side is ever dropped alone. If there
    is one but the amount differs, it is not counted twice: credit_not_matched asks for a look.
    """
    effects, credits, cancelled = [], [], []
    for inv in invoices:
        status = inv.get("status")
        if status == "DRAFT":
            count("draft_invoices")
        if status in ("DRAFT", "DELETED"):
            continue
        date = iso_day(inv.get("invoiceDate"))
        # Base-currency fields only. foreignAmount* is never added up.
        net, vat = number(inv.get("amountExcludingVat")), number(inv.get("amountVat"))
        if status not in ("SENT", "PAID", "CANCELLED", "CREDIT") or not date or net is None or vat is None:
            count("skipped_invoices")
            continue
        if lines_disagree(inv, net):
            count("invoice_lines_differ")
        if status == "CREDIT":
            if net > 0:
                count("credit_positive")
            net, vat = -abs(net), -abs(vat)
            credits.append((date, net, (inv.get("customer") or {}).get("id")))
        elif status == "CANCELLED":
            cancelled.append((date, net, vat, inv))
        effects.append((date, net, vat, inv))
    for date, net, vat, inv in unmatched_cancellations(cancelled, credits):
        on = iso_day(inv.get("creditDate")) or iso_day(inv.get("cancelledDate"))
        customer = (inv.get("customer") or {}).get("id")
        # A credit note with another amount, e.g. at another exchange rate, already takes it back.
        loose = next((c for c in credits if c[2] == customer
                      and ((c[0] == on and iso_day(inv.get("creditDate")))
                           or (abs(c[1] + net) <= abs(net) * RATE_TOLERANCE
                               and (c[0] == on or iso_day(inv.get("creditDate")))))), None)
        if loose:
            credits.remove(loose)
            count("credit_not_matched")
        else:
            count("cancelled_without_credit")
            effects.append((on or date, -net, -vat, inv))
    return effects


def unmatched_cancellations(cancelled, credits):
    """Pair cancelled invoices with credit notes of the same customer and amount, and return the
    rest. Matched credit notes are taken out of credits.

    Equal invoices to one customer are common, so the surest pairs go first: the credit date,
    then the cancellation date, then the nearest date."""
    def days(a, b):
        return abs((datetime.date.fromisoformat(a) - datetime.date.fromisoformat(b)).days)

    left = list(cancelled)
    for rule in ("creditDate", "cancelledDate", "nearest"):
        # An invoice that has a credit date has a better claim to what is left.
        for item in sorted(left, key=lambda c: not iso_day(c[3].get("creditDate"))):
            date, net, _, inv = item
            credited, ended = iso_day(inv.get("creditDate")), iso_day(inv.get("cancelledDate"))
            fits = [c for c in credits if abs(c[1] + net) < 1
                    and c[2] == (inv.get("customer") or {}).get("id")
                    and (c[0] == iso_day(inv.get(rule)) if rule != "nearest" else credited or c[0] >= date)]
            if fits:
                credits.remove(min(fits, key=lambda c: days(c[0], credited or ended or date)))
                left.remove(item)
    return left


def expense_rows(expenses, count):
    """One row per expense line. cost includes VAT when the VAT is not deductible."""
    rows = []
    for exp in expenses:
        if exp.get("status") == "DRAFT":
            count("draft_expenses")
            continue
        date = iso_day(exp.get("date"))
        net, vat = number(exp.get("amountExcludingVat")), number(exp.get("amountVat"))
        if exp.get("status") not in COUNTED_EXPENSES or not date or net is None or vat is None:
            count("skipped_expenses")
            continue
        deductible = exp.get("deductible")
        if vat and not isinstance(deductible, bool):
            count("deductible_unknown")
        input_vat = vat if deductible is True else 0.0
        creditor = exp.get("creditor") or {}
        parts = split_by_lines(exp, 1.0)
        for (line, share), vat_share in zip(parts, vat_shares(parts)):
            rows.append({
                "date": date, "vendor": creditor.get("id") or creditor.get("name") or "",
                "vendor_name": creditor.get("name") or "",
                "account": (line or {}).get("accountId") or "",
                "text": (line or {}).get("description") or exp.get("comments") or "",
                "cost": net * share + (vat - input_vat) * vat_share, "vat": vat * vat_share,
                "input_vat": input_vat * vat_share, "paid": exp["status"] == "PAID",
                "expense": id(exp), "no_vat": vat == 0,
            })
    return rows


def ageing(invoices, as_of):
    """Every SENT invoice, whatever the report period. There is no OVERDUE status in Payday."""
    unpaid = []
    for inv in invoices:
        amount = number(inv.get("amountIncludingVat"))
        if inv.get("status") != "SENT" or amount is None:
            continue
        due = iso_day(inv.get("finalDueDate")) or iso_day(inv.get("dueDate"))
        days = (as_of - datetime.date.fromisoformat(due)).days if due else None
        unpaid.append({"number": inv.get("number"),
                       "customer": common.mask_text((inv.get("customer") or {}).get("name") or ""),
                       "date": iso_day(inv.get("invoiceDate")), "due": due,
                       "days": days, "amount": round(amount, 2)})
    buckets = []
    for key, low, high in AGE_BUCKETS:
        hits = [u["amount"] for u in unpaid if u["days"] is not None
                and (low is None or u["days"] >= low) and (high is None or u["days"] <= high)]
        buckets.append({"key": key, "count": len(hits), "amount": round(sum(hits), 2)})
    no_date = [u["amount"] for u in unpaid if u["days"] is None]
    if no_date:
        buckets.append({"key": "no_date", "count": len(no_date), "amount": round(sum(no_date), 2)})
    return unpaid, buckets


def month_range(start, end):
    y, m = int(start[:4]), int(start[5:7])
    while f"{y}-{m:02d}" <= end[:7]:
        yield f"{y}-{m:02d}"
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)


def vat_period(month):
    """'2026-05' or '2026-06' -> ('2026-05-01', '2026-06-30')"""
    y, m = int(month[:4]), int(month[5:7])
    first = m if m % 2 else m - 1
    after = datetime.date(y + 1, 1, 1) if first == 11 else datetime.date(y, first + 2, 1)
    return f"{y}-{first:02d}-01", (after - datetime.timedelta(days=1)).isoformat()


def vat_estimate(effects, rows, start, end):
    """Per two-month period. Output VAT from sales, input VAT from deductible expenses only."""
    periods = {}
    for month in month_range(start, end):
        p_from, p_to = vat_period(month)
        periods.setdefault(p_from, {"from": p_from, "to": p_to, "base24": 0.0, "base11": 0.0,
                                    "base0": 0.0, "base_other": 0.0, "output": 0.0, "input": 0.0,
                                    "partial": p_from < start or p_to > end})
    for date, net, vat, inv in effects:
        period = periods[vat_period(date)[0]]
        period["output"] += vat
        for line, amount in split_by_lines(inv, net):
            rate = number((line or {}).get("vatPercentage"))
            key = {24.0: "base24", 11.0: "base11", 0.0: "base0"}.get(rate, "base_other")
            period[key] += amount
    for row in rows:
        periods[vat_period(row["date"])[0]]["input"] += row["input_vat"]
    for p in periods.values():
        p["net"] = p["output"] - p["input"]
        for key in ("base24", "base11", "base0", "base_other", "output", "input", "net"):
            p[key] = round(p[key], 2)
    return list(periods.values())


def foreign_reason(creditor_id, creditors):
    """Why a creditor looks foreign: 'country', 'no_kennitala', or None."""
    creditor = creditors.get(creditor_id)
    if creditor is None:
        return None
    country = (creditor.get("countryCode") or "").strip().upper()
    if country and country not in ("IS", "ISL"):
        return "country"
    digits = re.sub(r"\D", "", str(creditor.get("ssn") or ""))
    return None if len(digits) == 10 else "no_kennitala"


def grouped(rows, key):
    """[(key, total cost, number of rows)], largest first."""
    totals = {}
    for row in rows:
        total = totals.setdefault(row[key], [0.0, 0])
        total[0] += row["cost"]
        total[1] += 1
    return sorted(((k, round(v[0], 2), v[1]) for k, v in totals.items()), key=lambda x: (-x[1], x[0]))


def next_deadlines(today, lang):
    """The next dates from scripts/deadlines.py, or [] when that script or its rules are missing."""
    try:
        import deadlines
    except ImportError:
        return []
    found = {}
    for year in (today.year, today.year + 1):
        # The VSK dates are computed. The other dates need a rules file for that year.
        for source in (lambda: deadlines.vat_deadlines(year, "bimonthly"), lambda: deadlines.build(year)):
            try:
                found.update({row[0]: row for row in source()})
            except (SystemExit, OSError, KeyError, ValueError):
                continue
    upcoming = sorted((day, title_is, title_en) for _, day, title_is, title_en in found.values() if day >= today)
    return [{"date": day.isoformat(), "title": title_is if lang == "is" else title_en}
            for day, title_is, title_en in upcoming[:5]]


def pick_period(pull, date_from, date_to):
    """Requested period, else the period the expenses were pulled for, else the expense dates."""
    params = ((pull.get("_meta.json") or {}).get("files") or {}).get("expenses.json", {}).get("params") or {}
    pulled = iso_day(params.get("from")), iso_day(params.get("to"))
    dates = [d for d in (iso_day(e.get("date")) for e in pull["expenses.json"]) if d]
    start = date_from or pulled[0] or (min(dates) if dates else None)
    end = date_to or pulled[1] or (max(dates) if dates else None)
    if not start or not end:
        raise SystemExit("The data has no dates to choose a period from. Give --from and --to.")
    if start > end:
        raise SystemExit("--from must not be later than --to.")
    outside = bool((pulled[0] and start < pulled[0]) or (pulled[1] and end > pulled[1]))
    return start, end, outside


def build_overview(pull, date_from=None, date_to=None, lang="is", shareable=False, demo=False,
                   now=None, today=None):
    meta = pull.get("_meta.json") or {}
    files = meta.get("files") or {}
    start, end, outside = pick_period(pull, date_from, date_to)
    today = today or datetime.date.today()
    # Overdue is judged on the day the data was fetched: a later payment would not be in it.
    pulled = iso_day((files.get("invoices.json") or {}).get("pulled_at"))
    as_of = datetime.date.fromisoformat(pulled) if pulled else today

    counts = {}

    def count(code, n=1):
        counts[code] = counts.get(code, 0) + n

    effects = [e for e in sales_effects(pull["invoices.json"], count) if start <= e[0] <= end]
    rows = [r for r in expense_rows(pull["expenses.json"], count) if start <= r["date"] <= end]
    unpaid, buckets = ageing(pull["invoices.json"], as_of)
    if any(b["key"] == "no_date" for b in buckets):
        count("no_due_date", buckets[-1]["count"])
    if outside:
        count("period_outside_pull")
    if not meta:
        count("no_meta")
    age = (today - as_of).days
    if pulled and age > STALE_DAYS:
        count("stale_days", age)
    for info in files.values():
        if info.get("total") is not None and info.get("total") != info.get("count"):
            count("incomplete_files")

    months = {m: {"month": m, "revenue": 0.0, "expenses": 0.0} for m in month_range(start, end)}
    for date, net, _, _ in effects:
        months[date[:7]]["revenue"] += net
    for row in rows:
        months[row["date"][:7]]["expenses"] += row["cost"]
    for m in months.values():
        m["revenue"], m["expenses"] = round(m["revenue"], 2), round(m["expenses"], 2)

    accounts = {a["id"]: a for name in ("expense-accounts.json", "accounts.json")
                for a in pull.get(name) or [] if a.get("id")}
    # The creditor list has the country. The copy inside each expense is the fallback.
    creditors = {c["id"]: c for source in ([e.get("creditor") or {} for e in pull["expenses.json"]],
                                           pull.get("creditors.json") or [])
                 for c in source if c.get("id")}
    vendor_names = {r["vendor"]: r["vendor_name"] for r in rows}
    vendors, by_account = grouped(rows, "vendor"), grouped(rows, "account")
    foreign = [r for r in rows if r["no_vat"] and foreign_reason(r["vendor"], creditors)]

    def vendor_label(i, key):
        if shareable:  # numbered by size: nothing in the label is derived from the name
            return ("Lánardrottinn " if lang == "is" else "Vendor ") + str(i + 1)
        return common.mask_text(vendor_names[key])

    def account_label(key):
        account = accounts.get(key) or {}
        # An account name is typed in by the company and may hold a person's name.
        name = account.get("subType") if shareable else account.get("name")
        return {"code": str(account.get("code") or ""), "name": common.mask_text(name or "")}

    revenue = round(sum(e[1] for e in effects), 2)
    expenses = round(sum(r["cost"] for r in rows), 2)
    overdue = [u for u in unpaid if u["days"] is not None and u["days"] > 0]
    data = {
        "kind": "overview", "lang": lang, "demo": demo, "shareable": shareable,
        "company": None if shareable else common.mask_text((pull.get("company.json") or {}).get("name") or ""),
        "currency": "ISK", "period": {"from": start, "to": end}, "as_of": as_of.isoformat(),
        "generated": now or datetime.datetime.now().isoformat(timespec="minutes"),
        "kpi": {"revenue": revenue, "expenses": expenses, "result": round(revenue - expenses, 2),
                "unpaid": round(sum(u["amount"] for u in unpaid), 2), "unpaid_count": len(unpaid),
                "overdue": round(sum(u["amount"] for u in overdue), 2), "overdue_count": len(overdue)},
        "months": list(months.values()),
        "ageing": buckets,
        "vendors": [{"name": vendor_label(i, k), "amount": a, "count": n}
                    for i, (k, a, n) in enumerate(vendors)],
        "accounts": [dict(account_label(k), amount=a, count=n) for k, a, n in by_account],
        "vat": vat_estimate(effects, rows, start, end),
        "foreign": {"count": len({r["expense"] for r in foreign}),
                    "amount": round(sum(r["cost"] for r in foreign), 2)},
        "deadlines": next_deadlines(today, lang),
        "files": [{"name": name, "pulled_at": info.get("pulled_at"), "count": info.get("count"),
                   "total": info.get("total")} for name, info in sorted(files.items())
                  if not (shareable and name.startswith("statements/"))],
        "checks": counts,
    }
    if not shareable:
        v_index = {k: i for i, (k, _, _) in enumerate(vendors)}
        a_index = {k: i for i, (k, _, _) in enumerate(by_account)}
        data["unpaid"] = unpaid
        data["foreign"]["vendors"] = [
            {"vendor": v_index[k], "amount": a, "count": n, "reason": foreign_reason(k, creditors)}
            for k, a, n in grouped(foreign, "vendor")]
        data["rows"] = [[r["date"], v_index[r["vendor"]], a_index[r["account"]],
                         common.mask_text(r["text"]), round(r["cost"], 2), round(r["vat"], 2),
                         round(r["input_vat"], 2), int(r["paid"])]
                        for r in sorted(rows, key=lambda r: r["date"], reverse=True)]
    return data


def overview_totals(data):
    k, is_ = data["kpi"], data["lang"] == "is"
    names = (("Tekjur án VSK", "Bókuð gjöld", "Mismunur", "Ógreiddir reikningar", "Þar af komnir fram yfir eindaga")
             if is_ else ("Revenue excl. VAT", "Booked expenses", "Difference", "Unpaid invoices", "Of which overdue"))
    keys = ("revenue", "expenses", "result", "unpaid", "overdue")
    return [(n, fmt(k[key]) + " kr.") for n, key in zip(names, keys)]


# --- Audit ----------------------------------------------------------------------------------

ACCOUNT_KEYS = ("code", "name", "gl_balance", "bank_balance", "items")
FINDINGS_KEYS = ("title", "company", "currency", "period", "generated", "accounts", "findings")
DECISIONS = ("approve", "reject", "ask_accountant")


def build_audit(findings, lang="is", demo=False, now=None):
    """Validate the findings file and work out the sum test for each account."""
    problems, seen = [], set()
    if not isinstance(findings, dict):
        raise ValueError("the findings file must hold one JSON object")
    unknown = sorted(set(findings) - set(FINDINGS_KEYS))
    if unknown:
        problems.append(f"unknown key(s) {', '.join(map(common.mask_text, unknown))}; use {', '.join(FINDINGS_KEYS)}")
    if not isinstance(findings.get("accounts"), list) or not findings["accounts"]:
        problems.append("accounts is missing or empty, so there is nothing to test")
    if not re.fullmatch("[A-Z]{3}", str(findings.get("currency") or "ISK")):
        problems.append("currency must be a three-letter code such as ISK")
    try:
        datetime.datetime.fromisoformat(str(findings.get("generated") or "2026-01-01").replace("Z", "+00:00"))
    except ValueError:
        problems.append("generated must be a date and time such as 2026-01-31T09:30")
    accounts = []
    for i, acc in enumerate(findings.get("accounts") or [], 1):
        missing = [k for k in ACCOUNT_KEYS if k not in acc]
        if missing:
            problems.append(f"account {i}: missing {', '.join(missing)}")
            continue
        if common.mask_text(str(acc["code"])) != str(acc["code"]):
            problems.append(f"account {i}: code looks like a bank account number or a kennitala. "
                            "Use the ledger account code")
            continue
        items = [{"label": common.mask_text(it.get("label") or ""), "amount": number(it.get("amount"))}
                 for it in acc["items"] or []]
        if any(it["amount"] is None for it in items):
            problems.append(f"account {i}: an item has no numeric amount")
            continue
        gl, bank = number(acc["gl_balance"]), number(acc["bank_balance"])
        # A missing balance is "cannot be tested", never zero.
        residual = None if gl is None or bank is None else round(
            gl - bank - math.fsum(it["amount"] for it in items), 2) + 0.0
        accounts.append({"code": str(acc["code"]), "name": common.mask_text(acc["name"] or ""),
                         "gl": gl, "bank": bank, "items": items, "residual": residual})
    rows = []
    for i, f in enumerate(findings.get("findings") or [], 1):
        fid = str(f.get("id") or "")
        if not fid or fid in seen:
            problems.append(f"finding {i}: id is missing or used twice")
        elif common.mask_text(fid) != fid:
            problems.append(f"finding {i}: id looks like a kennitala or an account number. "
                            "Use a neutral id such as F-001")
        seen.add(fid)
        amount = f.get("amount")
        if amount is not None and number(amount) is None:
            problems.append(f"finding {i}: amount is not a number")
        row = {k: common.mask_text(f.get(k)) or "" for k in (
            "date", "description", "counterparty", "current_account", "suggested_account",
            "issue_type", "confidence", "note", "status")}
        row.update(id=fid, amount=number(amount))
        rows.append(row)
    if problems:
        raise ValueError("; ".join(problems[:10]))
    canonical = json.dumps(findings, sort_keys=True, ensure_ascii=False)
    period = findings.get("period") or {}
    return {
        "kind": "audit", "lang": lang, "demo": demo, "shareable": False,
        "report_id": hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:16],
        "title": common.mask_text(findings.get("title") or ""),
        "company": common.mask_text(findings.get("company") or ""),
        "currency": findings.get("currency") or "ISK",
        "period": {"from": iso_day(period.get("from")), "to": iso_day(period.get("to"))},
        "generated": findings.get("generated") or now or datetime.datetime.now().isoformat(timespec="minutes"),
        "accounts": accounts, "findings": rows,
    }


def audit_totals(data):
    is_ = data["lang"] == "is"
    label = "Óútskýrður mismunur" if is_ else "Unexplained difference"
    unknown = "stöðu vantar, ekki hægt að prófa" if is_ else "balance missing, cannot be tested"
    return [(f'{label}, {a["code"]} {a["name"]}',
             unknown if a["residual"] is None else f'{fmt(a["residual"])} {data["currency"]}')
            for a in data["accounts"]] + [("Atriði á lista" if is_ else "Findings", str(len(data["findings"])))]


# --- Commands -------------------------------------------------------------------------------

def save(path, page, private=True):
    folders = os.path.abspath(path).lower()
    if private and re.search(r"onedrive|dropbox|google ?drive|icloud|mobile documents", folders):
        print("WARNING: this folder looks like it is synced to a cloud service. "
              "The report holds confidential data.", file=sys.stderr)
    common.write_text(path, page, private=private)
    print(f"Report: {path}")


def write_overview(data, path, private=True):
    is_ = data["lang"] == "is"
    title = "Yfirlit yfir bókhald" if is_ else "Bookkeeping overview"
    if data["company"]:
        title += " - " + data["company"]
    save(path, render(data, title, overview_totals(data)), private)
    k = data["kpi"]
    print(f'Period: {data["period"]["from"]} to {data["period"]["to"]} (data as of {data["as_of"]})')
    print(f'Revenue excl. VAT: {fmt(k["revenue"])}')
    print(f'Booked expenses: {fmt(k["expenses"])}')
    print(f'Unpaid invoices: {k["unpaid_count"]}, total {fmt(k["unpaid"])}')
    print(f'Past final due date: {k["overdue_count"]}, total {fmt(k["overdue"])}')
    print(f'Foreign-looking expenses without VAT: {data["foreign"]["count"]}, total {fmt(data["foreign"]["amount"])}')
    for p in data["vat"]:
        print(f'VAT estimate {p["from"]} to {p["to"]}{" (partial)" if p["partial"] else ""}: '
              f'output {fmt(p["output"])}, input {fmt(p["input"])}, net {fmt(p["net"])}')
    for code, n in sorted(data["checks"].items()):
        print(f"Check {code}: {n}")


def write_audit(data, path, private=True):
    title = data["title"] or ("Afstemming" if data["lang"] == "is" else "Reconciliation")
    if data["company"]:
        title += " - " + data["company"]
    save(path, render(data, title, audit_totals(data)), private)
    print(f'Report id: {data["report_id"]}')
    for i, a in enumerate(data["accounts"], 1):
        state = ("CANNOT TEST, balance missing" if a["residual"] is None else
                 "OK" if a["residual"] == 0 else f'FAILED, unexplained difference {fmt(a["residual"])}')
        print(f"Sum test, account {i} ({a['code']}): {state}")
    print(f'Accounts tested: {sum(a["residual"] is not None for a in data["accounts"])} of {len(data["accounts"])}')
    print(f'Findings: {len(data["findings"])}')


def iso_arg(text):
    try:
        return common.parse_date(text, "YYYY-MM-DD")
    except ValueError:
        raise argparse.ArgumentTypeError("use YYYY-MM-DD")


def main(argv=None):
    common.setup_stdout()
    ap = argparse.ArgumentParser(description="Build local, self-contained bookkeeping reports.")
    sub = ap.add_subparsers(dest="command", required=True)
    p = sub.add_parser("overview", help="revenue, expenses, unpaid invoices and VAT estimate")
    p.add_argument("--pull", default=PULL_DIR, help="folder written by pull_data.py")
    p.add_argument("--from", dest="date_from", type=iso_arg, help="YYYY-MM-DD (default: as pulled)")
    p.add_argument("--to", dest="date_to", type=iso_arg, help="YYYY-MM-DD (default: as pulled)")
    p.add_argument("--out", help="default: output/overview.report.html")
    p.add_argument("--shareable", action="store_true", help="totals only: no names, rows or identifiers")
    a = sub.add_parser("audit", help="sum test per account and a fix list to decide on")
    a.add_argument("--findings", required=True)
    a.add_argument("--out", help="default: audit.report.html next to the findings file")
    d = sub.add_parser("demo", help="both reports with invented data, no credentials needed")
    d.add_argument("--out-dir", default=DEMO_DIR)
    for command in (p, a, d):
        command.add_argument("--lang", choices=("is", "en"), default="is")
    args = ap.parse_args(argv)

    if args.command == "overview":
        data = build_overview(load_pull(args.pull), args.date_from, args.date_to, args.lang, args.shareable)
        name = "overview-shareable.report.html" if args.shareable else "overview.report.html"
        write_overview(data, args.out or os.path.join(OUT_DIR, name))
    elif args.command == "audit":
        try:
            data = build_audit(common.read_json(args.findings), args.lang)
        except (OSError, ValueError) as e:
            raise SystemExit(f"Cannot use the findings file: {e}")
        folder = os.path.dirname(os.path.abspath(args.findings))
        write_audit(data, args.out or os.path.join(folder, "audit.report.html"))
    else:
        import demo_data
        overview = build_overview(demo_data.build_pull(), lang=args.lang, demo=True, now=demo_data.GENERATED,
                                  today=datetime.date.fromisoformat(demo_data.AS_OF))
        write_overview(overview, os.path.join(args.out_dir, "overview.html"), private=False)
        write_audit(build_audit(demo_data.build_findings(), args.lang, demo=True),
                    os.path.join(args.out_dir, "audit.html"), private=False)


if __name__ == "__main__":
    main()
