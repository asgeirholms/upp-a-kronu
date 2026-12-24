"""Invented bookkeeping data for the demo reports.

No real company, person or account is described here. Names are made up, identity numbers start
with 000000 (never valid) and the result is the same on every run, so that the committed demo
only changes when the code does.

A few problems are planted on purpose: very late invoices, a cancelled sale with its credit
note in a later VSK period, foreign services booked without VSK, a missing rent payment, and a
card account that does not reconcile.
"""
import calendar
import datetime
import random

AS_OF = "2026-11-30"
GENERATED = "2026-11-30T09:30:00"

CUSTOMERS = ["Gervifjall ehf.", "Prufuhöfn sf.", "Sýnivík ehf.", "Dæmadalur hf.",
             "Tilbúinn Foss ehf.", "Skáldsaga Gisting ehf."]

ACCOUNTS = [
    ("d-2110", "2110", "Aðkeypt efni", "Kostnaðarverð seldra vara"),
    ("d-4100", "4100", "Húsaleiga", "Annar rekstrarkostnaður"),
    ("d-4210", "4210", "Hugbúnaður og áskriftir", "Annar rekstrarkostnaður"),
    ("d-4220", "4220", "Sími og net", "Annar rekstrarkostnaður"),
    ("d-4310", "4310", "Auglýsingar", "Annar rekstrarkostnaður"),
    ("d-4400", "4400", "Bókhald og ráðgjöf", "Annar rekstrarkostnaður"),
    ("d-4510", "4510", "Fundir og veitingar", "Annar rekstrarkostnaður"),
    ("d-4600", "4600", "Bankakostnaður", "Annar rekstrarkostnaður"),
]

# name, country, account, description, net amount, spread, VSK %, deductible
VENDORS = {
    "rent": ("Ímynduð Húsaleiga ehf.", "IS", "4100", "Leiga á vinnustofu", 285000, 0, 24, True),
    "phone": ("Skáldað Símafélag hf.", "IS", "4220", "Sími og net", 18900, 1500, 24, True),
    "books": ("Tilbúið Bókhald sf.", "IS", "4400", "Bókhaldsþjónusta", 64000, 9000, 24, True),
    "cloud": ("Exampletech Cloud Inc.", "US", "4210", "Cloud hosting", 41800, 7000, 0, False),
    "design": ("Madeup Design Tools Ltd.", "IE", "4210", "Design licences", 12400, 0, 0, False),
    "ads": ("Fictional Ads Platform", "IE", "4310", "Ad campaigns", 73000, 38000, 0, False),
    "paper": ("Dæmigerð Ritföng ehf.", "IS", "2110", "Pappír og prentefni", 96000, 42000, 24, True),
    "coffee": ("Kaffihúsið Hvergi", "IS", "4510", "Fundarkaffi", 9400, 5200, 11, False),
    "bank": ("Þykjustubanki hf.", "IS", "4600", "Þjónustugjöld", 3900, 700, 0, False),
}


def _day(month, day):
    return datetime.date(2026, month, day).isoformat() + "T00:00:00Z"


def _add(iso, days):
    return (datetime.date.fromisoformat(iso[:10]) + datetime.timedelta(days=days)).isoformat() + "T00:00:00Z"


def _invoice(number, date, customer, net, rate, status, term=14):
    vat = round(net * rate / 100)
    return {
        "id": f"demo-inv-{number}", "number": number, "status": status,
        "customer": {"id": f"demo-cust-{customer}", "name": CUSTOMERS[customer],
                     "ssn": f"000000-00{customer:02d}"},
        "invoiceDate": date, "dueDate": _add(date, term), "finalDueDate": _add(date, term + 7),
        "cancelledDate": None, "currencyCode": "ISK", "currencyRate": 1,
        "amountExcludingVat": net, "amountVat": vat, "amountIncludingVat": net + vat,
        "foreignAmountExcludingVat": None, "foreignAmountIncludingVat": None,
        "lines": [{"description": "Hönnunarvinna" if rate == 24 else "Prentuð bók", "quantity": 1,
                   "unitPriceExcludingVat": net, "vatPercentage": rate, "discountPercentage": 0}],
    }


def _invoices(rng):
    rows, number = [], 1001
    late = {(3, 1): "SENT", (8, 2): "SENT", (9, 0): "SENT", (10, 1): "SENT", (10, 3): "SENT"}
    for month in range(1, 12):
        season = [1.0, .92, 1.08, .86, 1.15, 1.2, .55, .8, 1.25, 1.32, 1.1][month - 1]
        for n in range(4):
            net = round(rng.randint(210, 520) * season) * 1000
            rate = 11 if n == 3 and month % 2 == 0 else 24
            status = "SENT" if month == 11 else late.get((month, n), "PAID")
            rows.append(_invoice(number, _day(month, 3 + n * 6), rng.randrange(len(CUSTOMERS)),
                                 net, rate, status))
            number += 1
    # Sale to a foreign customer in euro: amounts* are in ISK, foreignAmount* in EUR.
    euro = _invoice(number, _day(5, 27), 3, 612000, 0, "PAID", 30)
    euro.update(currencyCode="EUR", currencyRate=144, foreignAmountExcludingVat=4250,
                foreignAmountIncludingVat=4250)
    rows.append(euro)
    # Sold in June, cancelled in July: the credit note belongs to the next VSK period.
    sale = _invoice(number + 1, _day(6, 26), 4, 340000, 24, "CANCELLED")
    sale["cancelledDate"] = _day(7, 8)
    credit = _invoice(number + 2, _day(7, 8), 4, -340000, 24, "CREDIT")
    draft = _invoice(number + 3, _day(11, 27), 2, 410000, 24, "DRAFT")
    return rows + [sale, credit, draft]


def _expenses(rng):
    rows = []
    account_id = {code: aid for aid, code, _, _ in ACCOUNTS}

    def book(key, month, day, status="PAID"):
        name, _, code, text, net, spread, rate, deductible = VENDORS[key]
        net = round((net + rng.randint(-spread, spread)) / 10) * 10
        vat = round(net * rate / 100)
        n = len(rows) + 1
        rows.append({
            "id": f"demo-exp-{n}", "status": status, "date": _day(month, day), "reference": f"R-{n:04d}",
            "voucher": f"F{n:04d}", "deductible": deductible,
            "creditor": {"id": f"demo-cred-{key}", "name": name, "ssn": None},
            "amountExcludingVat": net, "amountVat": vat, "amountIncludingVat": net + vat,
            "lines": [{"description": text, "quantity": 1, "unitPriceExcludingVat": net,
                       "unitPriceIncludingVat": net + vat, "vatPercentage": rate,
                       "discountPercentage": None, "accountId": account_id[code]}],
        })

    for month in range(1, 12):
        if month != 9:  # planted: September rent was never booked
            book("rent", month, 1)
        book("phone", month, 5)
        book("cloud", month, 3)
        book("design", month, 12)
        book("bank", month, calendar.monthrange(2026, month)[1])
        if month % 2 == 1:
            book("books", month, 20)
        if month not in (1, 7):
            book("ads", month, 28)
        for _ in range(rng.randint(1, 3)):
            book("paper", month, rng.randint(6, 26))
        for _ in range(rng.randint(1, 4)):
            book("coffee", month, rng.randint(2, 27))
    book("paper", 11, 24, "UNPAID")
    book("paper", 11, 27, "DRAFT")
    return rows


def build_pull():
    """The files that pull_data.py would have written, as {file name: content}."""
    rng = random.Random(2026)
    invoices, expenses = _invoices(rng), _expenses(rng)
    creditors = [{"id": f"demo-cred-{key}", "name": v[0], "countryCode": v[1],
                  "ssn": f"000000-01{i:02d}" if v[1] == "IS" else None}
                 for i, (key, v) in enumerate(VENDORS.items())]
    accounts = [{"id": a, "code": c, "name": n, "type": "Gjöld", "subType": s}
                for a, c, n, s in ACCOUNTS]
    company = {"id": "demo-company", "name": "Vinnustofan Hvergiland ehf.", "ssn": "000000-0000"}
    params = {"from": "2026-01-01", "to": AS_OF}
    counts = {"company.json": 1, "accounts.json": len(accounts), "creditors.json": len(creditors),
              "expenses.json": len(expenses), "invoices.json": len(invoices)}
    meta = {"company": company, "base_url": "demo",
            "files": {name: {"params": params if name == "expenses.json" else {},
                             "pulled_at": AS_OF + "T09:12:00", "count": n,
                             "total": n if name in ("expenses.json", "invoices.json") else None}
                      for name, n in counts.items()}}
    return {"company.json": company, "accounts.json": accounts, "expense-accounts.json": accounts,
            "creditors.json": creditors, "expenses.json": expenses, "invoices.json": invoices,
            "_meta.json": meta}


def build_findings():
    """An audit result in the shared findings format."""
    def finding(n, date, text, party, amount, now, suggested, kind, confidence, note):
        return {"id": f"F-{n:03d}", "date": date, "description": text, "counterparty": party,
                "amount": amount, "current_account": now, "suggested_account": suggested,
                "issue_type": kind, "confidence": confidence, "note": note, "status": "open"}

    rent, phone, books, cloud, design, ads, paper, coffee, bank = (v[0] for v in VENDORS.values())
    return {
        "title": "Afstemming janúar til nóvember 2026",
        "company": "Vinnustofan Hvergiland ehf.",
        "currency": "ISK",
        "period": {"from": "2026-01-01", "to": AS_OF},
        "generated": GENERATED,
        "accounts": [
            {"code": "9901", "name": "Veltureikningur", "bank_balance": 3184250, "gl_balance": 3482614,
             "items": [
                 {"label": "Leiga í september, greidd en óbókuð", "amount": 353400},
                 {"label": "Innborgun frá Prufuhöfn sf., óbókuð", "amount": -248000},
                 {"label": "Þjónustugjöld banka í október, óbókuð", "amount": 3964},
                 {"label": "Greiðsla til Dæmigerð Ritföng ehf., tvíbókuð", "amount": -119040},
                 {"label": "Innborgun bókuð 30. nóvember, ókomin í banka", "amount": 308040}]},
            {"code": "9902", "name": "Greiðslukort **** 0000", "bank_balance": -214870,
             "gl_balance": -181330,
             "items": [
                 {"label": "Kortafærslur í nóvember, óbókaðar", "amount": 46030},
                 {"label": "Endurgreiðsla frá Fictional Ads Platform, óbókuð", "amount": -17480}]},
            {"code": "9903", "name": "Sparireikningur", "bank_balance": 1500000,
             "gl_balance": 1500000, "items": []},
        ],
        "findings": [
            finding(1, "2026-09-01", "Leiga á vinnustofu", rent, -353400, None, "4100 Húsaleiga",
                    "missing_expense", "high", "Sama upphæð og aðra mánuði. Kvittun vantar."),
            finding(2, "2026-10-14", "Pappír og prentefni", paper, -119040, "2110 Aðkeypt efni", None,
                    "possible_duplicate", "high", "Tvær bókanir, ein færsla í banka."),
            finding(3, "2026-10-19", "Innborgun", "Prufuhöfn sf.", 248000, None,
                    "Reikningur frá október", "unmatched_deposit", "high",
                    "Upphæðin passar við einn opinn reikning."),
            finding(4, "2026-10-31", "Þjónustugjöld", bank, -3964, None, "4600 Bankakostnaður",
                    "missing_expense", "high", ""),
            finding(5, "2026-11-03", "Cloud hosting", cloud, -46030, None, "4210 Hugbúnaður og áskriftir",
                    "missing_expense", "medium", "Erlend þjónusta án VSK."),
            finding(6, "2026-11-09", "Refund, ad campaigns", ads, 17480, None, "4310 Auglýsingar",
                    "refund", "medium", "Endurgreiðsla. Á ekki að bókast sem gjöld."),
            finding(7, "2026-05-12", "Design licences", design, -12400, "4310 Auglýsingar",
                    "4210 Hugbúnaður og áskriftir", "wrong_account", "medium",
                    "Aðrir mánuðir eru á 4210."),
            finding(8, "2026-06-18", "Fundarkaffi", coffee, -14208, "4510 Fundir og veitingar", None,
                    "vat_question", "low", "Var innskattur dreginn frá? Bókari ákveður."),
            finding(9, "2026-03-20", "Bókhaldsþjónusta", books, -79360, "4210 Hugbúnaður og áskriftir",
                    "4400 Bókhald og ráðgjöf", "wrong_account", "high", ""),
            finding(10, "2026-08-05", "Sími og net", phone, -23560, "4220 Sími og net", None,
                    "missing_receipt", "low", "Fylgiskjal vantar."),
            finding(11, "2026-11-12", "Óþekkt kortafærsla", "Óþekkt", -4990, None, None,
                    "unexplained", "low", "Skýrir líklega muninn á kortinu. Finnið kvittun."),
        ],
    }
