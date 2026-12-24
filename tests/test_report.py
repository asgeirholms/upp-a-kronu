import copy
import datetime
import json
import os
import re
import stat
import sys
from html.parser import HTMLParser

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import common
import demo_data
import report

TODAY = datetime.date(2026, 7, 10)
HOSTILE = ["</script><script>alert(1)</script>", "<!--<script>", "<img src=x onerror=alert(1)>",
           "a\u2028b\u2029c", '=HYPERLINK("http://x.invalid")', "Þóra & Æsa <b>"]


def invoice(date, net, vat, status="PAID", customer="c1", rate=24, **extra):
    row = {"id": f"i-{date}-{net}", "number": 1, "status": status, "invoiceDate": date + "T00:00:00Z",
           "finalDueDate": date + "T00:00:00Z", "customer": {"id": customer, "name": "Prufa ehf.", "ssn": "000000-0000"},
           "amountExcludingVat": net, "amountVat": vat, "amountIncludingVat": net + vat,
           "lines": [{"quantity": 1, "unitPriceExcludingVat": net, "vatPercentage": rate}]}
    row.update(extra)
    return row


def expense(date, net, vat, deductible=True, status="PAID", creditor="v1", **extra):
    row = {"id": f"e-{date}-{net}", "status": status, "date": date + "T00:00:00Z", "deductible": deductible,
           "creditor": {"id": creditor, "name": f"Birgi {creditor}"},
           "amountExcludingVat": net, "amountVat": vat, "amountIncludingVat": net + vat,
           "lines": [{"description": "Vara", "quantity": 1, "unitPriceExcludingVat": net, "accountId": "a1"}]}
    row.update(extra)
    return row


def pull(invoices=(), expenses=(), **files):
    data = {"company.json": {"id": "x", "name": "Prófun ehf.", "ssn": "000000-0000"},
            "accounts.json": [{"id": "a1", "code": "4100", "name": "Leiga"}, {"id": "a2", "code": "4200", "name": "Sími"}],
            "creditors.json": [{"id": "v1", "name": "Birgi v1", "ssn": "000000-0000", "countryCode": "IS"},
                               {"id": "v2", "name": "Birgi v2", "ssn": None, "countryCode": "IE"}],
            "invoices.json": list(invoices), "expenses.json": list(expenses)}
    data.update(files)
    return data


def build(data, start="2026-05-01", end="2026-08-31", **kw):
    return report.build_overview(data, start, end, today=TODAY, now="2026-07-10T12:00", **kw)


class Page(HTMLParser):
    """Collects what a browser's parser would see."""
    def __init__(self, text):
        super().__init__(convert_charrefs=True)
        self.tags, self.blocks, self._open = [], [], None
        self.feed(text)

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))
        if tag in ("script", "style"):
            self._open = [tag, dict(attrs), ""]

    def handle_data(self, data):
        if self._open:
            self._open[2] += data

    def handle_endtag(self, tag):
        if self._open and tag == self._open[0]:
            self.blocks.append(tuple(self._open))
            self._open = None


def page_of(data):
    return report.render(data, "Titill", [("a", "1")])


# --- HTML safety ---

def test_hostile_strings_cannot_leave_the_json_block():
    rows = [expense("2026-05-05", 100 + i, 0, creditor=f"h{i}",
                    lines=[{"description": text, "quantity": 1, "unitPriceExcludingVat": 100 + i, "accountId": "a1"}])
            for i, text in enumerate(HOSTILE)]
    for row, text in zip(rows, HOSTILE):
        row["creditor"]["name"] = text
    data = build(pull(expenses=rows, **{"company.json": {"name": HOSTILE[0]}}))
    html = report.render(data, "Yfirlit - " + HOSTILE[0], report.overview_totals(data))
    page = Page(html)
    assert [t for t, _ in page.tags].count("script") == 2
    assert not any(t == "img" for t, _ in page.tags)
    assert "\u2028" not in html and "\u2029" not in html
    block = next(text for tag, attrs, text in page.blocks if attrs.get("id") == "report-data")
    assert "<" not in block and ">" not in block and "&" not in block
    loaded = json.loads(block)
    assert {v["name"] for v in loaded["vendors"]} == set(HOSTILE)
    assert {r[3] for r in loaded["rows"]} == set(HOSTILE)


def test_csp_hashes_match_the_bytes_and_come_first():
    html = page_of(build(pull([invoice("2026-05-05", 100, 24)])))
    page = Page(html)
    csp = next(a["content"] for t, a in page.tags if a.get("http-equiv") == "Content-Security-Policy")
    script = next(text for tag, attrs, text in page.blocks if tag == "script" and not attrs)
    style = next(text for tag, _, text in page.blocks if tag == "style")
    assert f"script-src '{report.csp_hash(script)}';" in csp
    assert f"style-src '{report.csp_hash(style)}';" in csp
    assert "default-src 'none'" in csp and "connect-src 'none'" in csp and "unsafe" not in csp
    assert html.index('<meta charset="utf-8">') < html.index("Content-Security-Policy") < html.index("<title>")
    assert not any(k.startswith("on") or k == "style" for _, attrs in page.tags for k in attrs)


def test_assets_with_windows_line_endings_give_the_same_page(tmp_path, monkeypatch):
    data = build(pull([invoice("2026-05-05", 100, 24)]))
    before = page_of(data)
    for name in ("report.js", "report.css"):
        text = report.read_asset(name)
        (tmp_path / name).write_bytes(text.replace("\n", "\r\n").encode("utf-8"))
    monkeypatch.setattr(report, "ASSETS", str(tmp_path))
    assert page_of(data) == before


def test_script_has_no_dangerous_calls_and_no_network():
    js, css = report.read_asset("report.js"), report.read_asset("report.css")
    for word in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval(", "new Function",
                 "localStorage", "sessionStorage", "indexedDB", "document.cookie", "fetch(", "XMLHttpRequest",
                 "sendBeacon", "WebSocket", "import(", "toLocale", "Intl.", "</script", "setAttribute(\"style\""):
        assert word not in js, word
    assert re.findall(r"https?://[^\"']+", js) == ["http://www.w3.org/2000/svg"]
    assert "url(" not in css and "@import" not in css and "</style" not in css


def test_csv_cells_that_look_like_formulas_are_defused():
    # Runs the real function in node when it is installed.
    import shutil
    import subprocess
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    js = report.read_asset("report.js")
    source = js[js.index("  function csvCell"):js.index("  const csv =")]
    values = ["=1+1", "+1", "-1", "@x", "\t=1", " =1", "\u2212 5", "Venjulegt; \"x\"", -5.5]
    out = subprocess.run([node, "-e", source + f";console.log(JSON.stringify({json.dumps(values)}.map(csvCell)))"],
                         capture_output=True, text=True, encoding="utf-8", check=True)
    cells = json.loads(out.stdout)
    assert all(c.startswith("\"'") for c in cells[:7])
    assert cells[7:] == ['"Venjulegt; ""x"""', "-5,5"]


# --- privacy ---

SECRETS = ["000000-0000", "0000001111", "9999-26-123456", "nafn@example.invalid", "4000 1234 5678 9999"]


def secret_pull():
    row = expense("2026-05-05", 100, 0, creditor="v2")
    row["lines"][0]["description"] = "Greitt af " + " / ".join(SECRETS)
    row["creditor"]["ssn"] = "000000-0000"
    late = invoice("2026-05-05", 100, 24, status="SENT")
    late["customer"]["name"] = "Prufa 000000-0000"
    return pull([late], [row], **{"_meta.json": {"company": {"ssn": "000000-0000"}, "files": {
        "invoices.json": {"pulled_at": "2026-07-10T08:00", "count": 1, "total": 1, "params": {}},
        "statements/4100.json": {"pulled_at": "2026-07-10T08:00", "count": 1, "total": None, "params": {}}}}})


def test_identifiers_are_masked():
    html = page_of(build(secret_pull()))
    for secret in SECRETS:
        assert secret not in html
    assert "9999" in html  # last four digits stay


def test_shareable_drops_names_and_rows():
    source = secret_pull()
    source["accounts.json"][0].update(name="Lán Jóns Jónssonar", subType="Annar rekstrarkostnaður")
    data = build(source, shareable=True)
    html = page_of(data)
    for word in ("Prófun", "Prufa", "Birgi v", "Greitt af", "Jóns", "statements/", *SECRETS):
        assert word not in html, word
    assert "rows" not in data and "unpaid" not in data and data["company"] is None
    assert data["kpi"]["overdue_count"] == 1 and data["vendors"][0]["name"] == "Lánardrottinn 1"


def test_stdout_has_totals_but_no_names(tmp_path, capsys):
    folder = tmp_path / "pull"
    for name, content in secret_pull().items():
        common.write_json(str(folder / name), content)
    out = tmp_path / "r.html"
    report.main(["overview", "--pull", str(folder), "--from", "2026-05-01", "--to", "2026-06-30", "--out", str(out)])
    text = capsys.readouterr().out
    assert "Revenue excl. VAT: 100" in text
    for word in ("Prufa", "Prófun", "Birgi", "Greitt", "000000"):
        assert word not in text
    if os.name == "posix":
        assert stat.S_IMODE(out.stat().st_mode) == 0o600


# --- figures ---

def test_credit_note_in_a_later_period_is_counted_there_once():
    credit_positive = invoice("2026-07-08", 1000, 240, status="CREDIT")
    credit_negative = invoice("2026-07-08", -1000, -240, status="CREDIT")
    for credit in (credit_positive, credit_negative):
        sale = invoice("2026-06-20", 1000, 240, status="CANCELLED", cancelledDate="2026-07-08T00:00:00Z")
        data = build(pull([sale, credit, invoice("2026-06-02", 500, 55, rate=11)]))
        may, july = data["vat"]
        assert (may["base24"], may["base11"], may["output"]) == (1000, 500, 295)
        assert (july["base24"], july["output"], july["net"]) == (-1000, -240, -240)
        assert data["kpi"]["revenue"] == 500
        assert "cancelled_without_credit" not in data["checks"]


def test_cancelled_invoice_without_credit_note_is_reversed_on_cancellation_date():
    sale = invoice("2026-06-20", 1000, 240, status="CANCELLED", cancelledDate="2026-07-08T00:00:00Z")
    data = build(pull([sale]))
    assert [p["output"] for p in data["vat"]] == [240, -240]
    assert data["checks"]["cancelled_without_credit"] == 1


@pytest.mark.parametrize("flip", [False, True])
def test_credit_note_goes_to_the_invoice_with_its_credit_date(flip):
    day = "T00:00:00Z"
    dropped = invoice("2026-05-10", 1000, 240, status="CANCELLED", cancelledDate="2026-05-20" + day)
    credited = invoice("2026-06-10", 1000, 240, status="CANCELLED", cancelledDate="2026-07-05" + day,
                       creditDate="2026-07-05" + day)
    rows = [dropped, credited, invoice("2026-07-05", -1000, -240, status="CREDIT")]
    data = build(pull(rows[::-1] if flip else rows))
    assert [(p["base24"], p["output"]) for p in data["vat"]] == [(1000, 240), (-1000, -240)]
    assert data["checks"]["cancelled_without_credit"] == 1


@pytest.mark.parametrize("net, vat, date", [(-1015, -243.6, "2026-07-05"), (-1015, -243.6, "2026-07-06")])
def test_credit_note_with_another_amount_is_not_counted_twice(net, vat, date):
    sale = invoice("2026-06-10", 1000, 240, status="CANCELLED", creditDate="2026-07-05T00:00:00Z")
    data = build(pull([sale, invoice(date, net, vat, status="CREDIT")]))
    assert data["kpi"]["revenue"] == -15 and data["vat"][1]["output"] == -243.6
    assert data["checks"]["credit_not_matched"] == 1 and "cancelled_without_credit" not in data["checks"]


def test_credit_note_dated_before_the_invoice_is_matched():
    sale = invoice("2026-05-31", 1000, 240, status="CANCELLED", creditDate="2026-05-20T00:00:00Z")
    data = build(pull([sale, invoice("2026-05-20", -1000, -240, status="CREDIT")]))
    assert data["kpi"]["revenue"] == 0 and data["vat"][0]["output"] == 0
    assert data["checks"] == {"no_meta": 1}


def test_credit_date_without_any_credit_note_is_still_reversed():
    sale = invoice("2026-06-10", 1000, 240, status="CANCELLED", creditDate="2026-07-05T00:00:00Z")
    data = build(pull([sale, invoice("2026-07-05", -1000, -240, status="CREDIT", customer="c2")]))
    assert data["checks"]["cancelled_without_credit"] == 1 and data["vat"][1]["output"] == -480


def test_one_credit_note_does_not_cancel_two_invoices():
    sales = [invoice("2026-06-20", 1000, 240, status="CANCELLED") for _ in range(2)]
    data = build(pull(sales + [invoice("2026-06-25", -1000, -240, status="CREDIT")]))
    assert data["vat"][0]["output"] == 0
    assert data["checks"]["cancelled_without_credit"] == 1


def test_drafts_deleted_and_unreadable_rows_are_left_out_and_counted():
    bad_date = dict(expense("2026-05-05", 5, 0), date="5.5.2026")
    data = build(pull([invoice("2026-05-05", 1, 0, status="DRAFT"), invoice("2026-05-05", 1, 0, status="DELETED"),
                       invoice("2026-05-05", 7, 0, amountVat=None)],
                      [expense("2026-05-05", 5, 0, status="DRAFT"), bad_date]))
    assert data["kpi"]["revenue"] == 0 and data["kpi"]["expenses"] == 0
    assert data["checks"] == {"draft_invoices": 1, "skipped_invoices": 1, "draft_expenses": 1,
                              "skipped_expenses": 1, "no_meta": 1}


def test_input_vat_only_from_deductible_expenses():
    data = build(pull(expenses=[expense("2026-05-05", 1000, 240), expense("2026-05-06", 1000, 240, deductible=False),
                                expense("2026-05-07", 1000, 240, deductible=None)]))
    assert data["vat"][0]["input"] == 240
    # VAT that cannot be deducted is part of the cost
    assert data["kpi"]["expenses"] == 1000 + 1240 + 1240
    assert data["checks"]["deductible_unknown"] == 1


def test_foreign_currency_invoice_uses_base_currency_only():
    data = build(pull([invoice("2026-05-05", 144000, 0, rate=0, currencyCode="EUR", currencyRate=144,
                               foreignAmountExcludingVat=1000, foreignAmountIncludingVat=1000)]))
    assert data["kpi"]["revenue"] == 144000 and data["vat"][0]["base0"] == 144000


def test_expense_lines_are_split_and_always_add_up():
    lines = [{"quantity": 2, "unitPriceExcludingVat": 100, "discountPercentage": 50, "accountId": "a1"},
             {"quantity": 1, "unitPriceExcludingVat": 200, "accountId": "a2"}]
    data = build(pull(expenses=[expense("2026-05-05", 300, 72, lines=lines)]))
    assert {a["code"]: a["amount"] for a in data["accounts"]} == {"4200": 200, "4100": 100}
    assert sum(r[4] for r in data["rows"]) == 300


def test_vat_that_cannot_be_deducted_follows_the_rate_of_each_line():
    lines = [{"quantity": 1, "unitPriceExcludingVat": 1000, "vatPercentage": 24, "accountId": "a1"},
             {"quantity": 1, "unitPriceExcludingVat": 1000, "vatPercentage": 0, "accountId": "a2"}]
    data = build(pull(expenses=[expense("2026-05-05", 2000, 240, deductible=False, lines=lines)]))
    assert {a["code"]: a["amount"] for a in data["accounts"]} == {"4100": 1240, "4200": 1000}
    assert sorted(r[5] for r in data["rows"]) == [0, 240]


def test_ageing_boundaries_use_the_day_the_data_was_fetched():
    meta = {"files": {"invoices.json": {"pulled_at": "2026-07-01T10:00", "count": 5, "total": 6}}}
    dates = {"2026-07-01": "not_due", "2026-06-30": "d1_30", "2026-06-01": "d1_30", "2026-05-31": "d31_60",
             "2026-04-02": "d61_90", "2026-04-01": "d90_plus"}
    # An invoice from before the report period is still unpaid.
    data = build(pull([invoice(d, 100, 24, status="SENT") for d in dates], **{"_meta.json": meta}))
    expected = {}
    for key in dates.values():
        expected[key] = expected.get(key, 0) + 1
    assert {b["key"]: b["count"] for b in data["ageing"] if b["count"]} == expected
    assert data["kpi"]["overdue_count"] == 5 and data["kpi"]["overdue"] == 5 * 124
    assert data["checks"]["incomplete_files"] == 1 and data["checks"]["stale_days"] == 9


def test_foreign_question_only_for_foreign_creditors_without_vat():
    data = build(pull(expenses=[expense("2026-05-05", 100, 0), expense("2026-05-05", 200, 0, creditor="v2"),
                                expense("2026-05-05", 300, 72, creditor="v2")]))
    assert data["foreign"]["count"] == 1 and data["foreign"]["amount"] == 200
    assert data["foreign"]["vendors"][0]["reason"] == "country"


def test_default_period_is_what_was_pulled_and_wider_requests_are_flagged():
    meta = {"files": {"expenses.json": {"params": {"from": "2026-03-01", "to": "2026-06-30"}, "count": 0}}}
    source = pull(**{"_meta.json": meta})
    assert report.build_overview(source, today=TODAY)["period"] == {"from": "2026-03-01", "to": "2026-06-30"}
    assert "period_outside_pull" in build(source, "2026-01-01")["checks"]


def test_vat_period_is_marked_partial():
    data = build(pull(), "2026-05-01", "2026-07-15")
    assert [(p["from"], p["to"], p["partial"]) for p in data["vat"]] == [
        ("2026-05-01", "2026-06-30", False), ("2026-07-01", "2026-08-31", True)]
    assert report.vat_period("2027-12") == ("2027-11-01", "2027-12-31")
    assert report.vat_period("2028-02") == ("2028-01-01", "2028-02-29")


def test_deadlines_are_optional(monkeypatch):
    monkeypatch.setitem(sys.modules, "deadlines", None)  # makes the import fail
    assert build(pull())["deadlines"] == []


# --- audit ---

def findings(**account):
    acc = {"code": "9901", "name": "Reikningur", "gl_balance": 150.3, "bank_balance": 100.1,
           "items": [{"label": "a", "amount": 50.1}, {"label": "b", "amount": 0.1}]}
    acc.update(account)
    return {"title": "Próf", "company": "Prófun ehf.", "currency": "ISK", "accounts": [acc],
            "period": {"from": "2026-01-01", "to": "2026-06-30"},
            "findings": [{"id": "F-1", "date": "2026-01-02", "description": "Greitt 000000-0000", "amount": -10}]}


def test_residual_is_exact_and_missing_balance_is_not_zero():
    assert report.build_audit(findings())["accounts"][0]["residual"] == 0
    assert report.build_audit(findings(gl_balance=149.3))["accounts"][0]["residual"] == -1
    assert report.build_audit(findings(bank_balance=None))["accounts"][0]["residual"] is None


def test_failed_sum_test_is_printed(tmp_path, capsys):
    path = tmp_path / "findings.json"
    common.write_json(str(path), findings(gl_balance=160.3))
    report.main(["audit", "--findings", str(path)])
    text = capsys.readouterr().out
    assert "FAILED, unexplained difference 10" in text and "Reikningur" not in text
    html = (tmp_path / "audit.report.html").read_text(encoding="utf-8")
    assert "000000-0000" not in html


@pytest.mark.parametrize("change", [
    lambda f: f["findings"].append(dict(f["findings"][0])),
    lambda f: f["findings"][0].pop("id"),
    lambda f: f["findings"][0].update(id="000000-0000"),
    lambda f: f["findings"][0].update(amount="10"),
    lambda f: f["accounts"][0].pop("bank_balance"),
    lambda f: f["accounts"][0]["items"][0].update(amount=None),
    lambda f: f.update(accounts=[]),
    lambda f: f.pop("accounts"),
    lambda f: f.update(account=f["accounts"]),
    lambda f: f["accounts"][0].update(code="9999-26-123456"),
    lambda f: f.update(currency="000000-0000"),
    lambda f: f.update(generated="000000-0000"),
])
def test_bad_findings_are_refused(change):
    data = findings()
    change(data)
    with pytest.raises(ValueError):
        report.build_audit(data)


def test_number_of_tested_accounts_is_printed(tmp_path, capsys):
    data = findings()
    data["accounts"].append(dict(data["accounts"][0], code="9902", bank_balance=None))
    data["generated"] = "2026-07-10T12:00:00Z"
    common.write_json(str(tmp_path / "f.json"), data)
    report.main(["audit", "--findings", str(tmp_path / "f.json")])
    text = capsys.readouterr().out
    assert "account 1 (9901): OK" in text and "Accounts tested: 1 of 2" in text


def test_report_id_follows_the_content():
    one = report.build_audit(findings())
    changed = findings()
    changed["findings"][0]["amount"] = -11
    assert one["report_id"] == report.build_audit(findings())["report_id"] != report.build_audit(changed)["report_id"]


# --- demo ---

def test_demo_is_deterministic_and_marked(tmp_path, capsys):
    report.main(["demo", "--out-dir", str(tmp_path / "a")])
    report.main(["demo", "--out-dir", str(tmp_path / "b")])
    for name in ("overview.html", "audit.html"):
        first = (tmp_path / "a" / name).read_bytes()
        assert first == (tmp_path / "b" / name).read_bytes()
        assert "Sýnigögn" in first.decode("utf-8")


def test_demo_has_problems_to_find():
    data = report.build_overview(demo_data.build_pull(), demo=True, today=datetime.date(2026, 11, 30))
    assert data["kpi"]["overdue_count"] and data["foreign"]["count"] and data["checks"]
    assert [a["residual"] for a in report.build_audit(copy.deepcopy(demo_data.build_findings()))["accounts"]] == [0, 4990, 0]
