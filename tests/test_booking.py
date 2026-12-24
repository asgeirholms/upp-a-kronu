"""Tests for scripts/book_expenses.py. All data is invented; no network."""
import datetime
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import book_expenses as be
import payday_client

COMPANY = {"id": "company-a", "name": "Prufufélag A"}
CARD, BANK = "pt-card", "pt-bank"


@pytest.fixture(autouse=True)
def quiet(monkeypatch):
    monkeypatch.setattr(be.time, "sleep", lambda s: None)
    monkeypatch.setattr(be, "today", lambda: datetime.date(2026, 4, 1))


def expense(id, date="2026-01-10", amount=1000, creditor="c1", name="Dæmi Net", pt=CARD, account="a1",
            vat=24, deductible=True, status="PAID", **more):
    e = {"id": id, "date": date + "T00:00:00", "paidDate": date + "T00:00:00", "status": status,
         "amountIncludingVat": amount, "voucher": "V-" + id, "creditor": {"id": creditor, "name": name},
         "paymentType": {"id": pt}, "deductible": deductible,
         "lines": [{"accountId": account, "vatPercentage": vat}]}
    e.update(more)
    return e


def row(id="r1", date="2026-03-10", amount=-1000, description="DAEMI NET", **more):
    return {"id": id, "date": date, "amount": amount, "description": description, "currency": "ISK", **more}


class Client:
    """Stands in for PaydayClient and stores what is posted."""

    def __init__(self, existing=(), company=COMPANY, on_post=None, change=None):
        self.expenses, self.company = list(existing), company
        self.on_post, self.change = on_post, change
        self.posted, self.window = [], None

    def get(self, path, params=None):
        if path == "companies/me":
            return self.company
        got = next(e for e in self.expenses if path == "expenses/" + e["id"])
        if isinstance(self.change, BaseException):
            raise self.change
        return {**got, **(self.change or {})}

    def get_all(self, path, params=None):
        assert path == "expenses"
        self.window = (params["from"], params["to"])
        return [e for e in self.expenses if params["from"] <= e["date"][:10] <= params["to"]], {}

    def post_expense(self, payload):
        self.posted.append(payload)
        if self.on_post:
            raise self.on_post
        n = f"new{len(self.posted)}"
        self.expenses.append({**json.loads(json.dumps(payload)), "id": n, "voucher": "V-" + n,
                              "amountIncludingVat": payload["lines"][0]["unitPriceIncludingVat"]})
        return {"id": n}


class Space:
    def __init__(self, tmp):
        self.tmp, self.pull = tmp, tmp / "pull"
        self.pull.mkdir()
        self.config = {"sources": [{"file": str(tmp / "recon.json"), "key": "rows",
                                    "payment_type_id": CARD, "label": "card"}],
                       "vendor_map": [["daemi net", "dæmi net"]],
                       "pull_dir": str(self.pull)}
        self.write("pull/_meta.json", {"company": COMPANY, "files": {}})
        self.write("pull/expense-accounts.json", [{"id": "a1", "code": "9999", "name": "Prufulykill"}])
        self.write("pull/paymenttypes-expenses.json", [{"id": CARD, "name": "Prufukort"},
                                                       {"id": BANK, "name": "Prufubanki"}])
        self.write("pull/expenses.json", [expense("t1")])
        self.plan_path = str(tmp / "plan.json")

    def write(self, name, obj):
        (self.tmp / name).write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")

    def plan(self, *rows, templates=None, creditors=None):
        self.write("recon.json", {"rows": list(rows)})
        if templates is not None:
            self.write("pull/expenses.json", templates)
        if creditors is not None:
            self.write("pull/creditors.json", creditors)
        self.write("config.json", self.config)
        self.doc = be.cmd_plan(str(self.tmp / "config.json"), self.plan_path)
        self.code = be.plan_hash(self.doc)
        return self.doc

    def run(self, client, **kw):
        kw.setdefault("log_path", str(self.tmp / "log.jsonl"))
        return be.cmd_execute(self.plan_path, kw.pop("approve", self.code), client=client, **kw)

    def log(self, name="log.jsonl"):
        lines = (self.tmp / name).read_text(encoding="utf-8").splitlines()
        return [json.loads(x) for x in lines]

    def results(self, name="log.jsonl"):
        return [x["result"] for x in self.log(name)]


@pytest.fixture
def ws(tmp_path):
    return Space(tmp_path)


def only_manual(doc):
    assert doc["plan"] == []
    assert len(doc["manual"]) == 1
    return doc["manual"][0]["reason"]


# ---- planning ---------------------------------------------------------------

def test_plan_clones_the_earlier_booking(ws, capsys):
    doc = ws.plan(row(amount=-1234.5))
    p = doc["plan"][0]
    assert p["payload"]["lines"][0] == {"description": "DAEMI NET", "quantity": 1, "accountId": "a1",
                                        "unitPriceIncludingVat": 1234.5, "vatPercentage": 24}
    assert p["payload"]["deductible"] is True
    assert doc["company"] == COMPANY
    out = capsys.readouterr().out
    assert "-1,234.50" in out and "COUNT    1" in out and f"--approve {ws.code}" in out


@pytest.mark.parametrize("amount, word", [(1000, "money in"), (0, "zero"), (float("nan"), "not a number"),
                                          ("-1000", "not a number"), (None, "no amount")])
def test_only_money_out_is_planned(ws, amount, word):
    assert word in only_manual(ws.plan(row(amount=amount)))


@pytest.mark.parametrize("fields, planned", [
    ({"currency": "USD"}, False),
    ({"currency": "USD", "extra": {"foreign_amount": 20}}, True),   # old card rows
    ({"currency": "USD", "foreign_amount": 20}, True),
    ({"currency": "USD", "amount_currency": "ISK"}, True),
    ({"currency": "ISK", "amount_currency": "EUR"}, False),
    ({"currency": "ISK", "amount_currency": "USD", "foreign_amount": 20}, False),
])
def test_currency_of_amount_decides(ws, fields, planned):
    assert bool(ws.plan(row(**fields))["plan"]) is planned


def test_ambiguous_creditor_goes_to_manual(ws):
    two = [expense("t1"), expense("t2", date="2026-02-01", creditor="c2", name="Dæmi Net Plús", account="a2")]
    ws.config["vendor_map"] = [["daemi net", "dæmi"]]
    assert "fits 2 creditors" in only_manual(ws.plan(row(), templates=two))
    for exact, cred in (("Dæmi Net", "c1"), ("c2", "c2")):
        ws.config["vendor_map"] = [["daemi net", exact]]
        assert ws.plan(row(), templates=two)["plan"][0]["payload"]["creditor"]["id"] == cred


def test_creditor_without_bookings_still_counts_as_ambiguous(ws):
    ws.config["vendor_map"] = [["daemi net", "dæmi"]]
    creditors = [{"id": "c1", "name": "Dæmi Net"}, {"id": "c2", "name": "Dæmi Tryggingar"}]
    assert "fits 2" in only_manual(ws.plan(row(), creditors=creditors))
    creditors[1]["archived"] = True
    assert len(ws.plan(row(), creditors=creditors)["plan"]) == 1


def test_vendor_found_in_counterparty(ws):
    assert len(ws.plan(row(description="Millifærsla", counterparty="Daemi Net"))["plan"]) == 1


def test_same_payment_type_preferred_and_fallback_warned(ws):
    both = [expense("t1", account="a1"), expense("t2", date="2026-02-01", pt=BANK, account="a2")]
    p = ws.plan(row(), templates=both)["plan"][0]
    assert p["template_expense"] == "t1"
    p = ws.plan(row(), templates=both[1:])["plan"][0]
    assert "payment type" in p["warnings"][0]


def test_foreign_earlier_booking_is_warned_about(ws):
    p = ws.plan(row(), templates=[expense("t1", currencyCode="USD")])["plan"][0]
    assert "USD" in p["warnings"][0]
    p = ws.plan(row(), templates=[expense("t1", currencyCode="ISK")])["plan"][0]
    assert p["warnings"] == []


@pytest.mark.parametrize("odd", [{"account": "a2"}, {"vat": 11}, {"deductible": False}])
def test_disagreeing_bookings_go_to_manual(ws, odd):
    templates = [expense("t1"), expense("t2", date="2026-02-01", **odd)]
    assert "differ" in only_manual(ws.plan(row(), templates=templates))


def test_old_single_line_booking_is_not_copied_over_newer_ones(ws):
    old, split = expense("t1", "2024-01-05"), expense("t2", "2026-01-05")
    split["lines"] = split["lines"] + [{"accountId": "a2", "vatPercentage": 0}]
    assert "single line" in only_manual(ws.plan(row(), templates=[old, split]))
    unpaid = expense("t3", "2026-02-05", status="UNPAID", pt=None, account="a2", vat=11)
    assert "differ" in only_manual(ws.plan(row(), templates=[old, unpaid]))
    draft = expense("t4", "2026-02-05", status="DRAFT", account="a2")
    assert ws.plan(row(), templates=[expense("t1"), draft])["plan"][0]["template_expense"] == "t1"


def test_plan_says_what_was_copied_and_warns_when_it_is_old(ws, capsys):
    p = ws.plan(row(), templates=[expense("t1", "2024-01-05")])["plan"][0]
    assert "12 months" in p["warnings"][0]
    assert "copied from V-t1 dated 2024-01-05" in capsys.readouterr().out


def test_newer_booking_with_another_payment_type_is_warned_about(ws):
    both = [expense("t1"), expense("t2", date="2026-02-01", pt=BANK, account="a2")]
    assert "V-t2" in ws.plan(row(), templates=both)["plan"][0]["warnings"][0]


def test_filtered_rows_are_counted_and_accents_do_not_matter(ws, capsys):
    ws.config["sources"][0].update(include_keywords=["siminn"], exclude_keywords=["innborgun"])
    doc = ws.plan(row("r1"), row("r2", description="SÍMINN DAEMI NET"), row("r3", description="Siminn INNBORGUN"))
    assert [p["recon_id"] for p in doc["plan"]] == ["r2"]
    assert doc["filtered_out"] == [{"source": "card", "count": 2, "amount": -2000}]
    assert "card: 2 rows, sum -2,000" in capsys.readouterr().out


def test_payment_type_is_shown_and_must_exist(ws, capsys):
    ws.plan(row())
    assert "card: Prufukort (1 rows)" in capsys.readouterr().out
    ws.config["sources"][0]["payment_type_id"] = "WRONG"
    with pytest.raises(SystemExit, match="WRONG.*Prufubanki, Prufukort"):
        ws.plan(row())


def test_future_row_is_manual_and_old_row_is_warned_about(ws):
    assert "future" in only_manual(ws.plan(row(date="2062-03-10")))
    assert "future" in only_manual(ws.plan(row(date="2026-04-02")))
    assert "12 months" in ws.plan(row(date="2025-03-10"))["plan"][0]["warnings"][0]


def test_deductible_is_never_assumed(ws):
    t = expense("t1")
    del t["deductible"]
    assert "deductible" in only_manual(ws.plan(row(), templates=[t]))


def test_twins_need_their_own_ids(ws, capsys):
    doc = ws.plan(row("r1"), row("r2"))
    assert len(doc["plan"]) == 2
    assert "IDENTICAL TWIN" in capsys.readouterr().out
    doc = ws.plan(row("r1"), row("r1"))
    assert len(doc["plan"]) == 1 and "without its own row id" in doc["manual"][0]["reason"]
    assert len(ws.plan(row(None), row("r2"))["plan"]) == 1


def test_guard_window_comes_from_the_plan(ws):
    rows = [row("r1", "2026-02-03"), row("r2", "2026-02-20")]
    derived = {"from": "2025-08-07", "to": "2026-04-21"}
    assert ws.plan(*rows)["duplicate_guard"] == derived
    ws.config["duplicate_guard"] = {"from": "2026-03-01", "to": "2026-05-31"}
    assert ws.plan(*rows)["duplicate_guard"] == {"from": "2025-08-07", "to": "2026-05-31"}
    client = Client([expense("e1", "2026-02-03")])
    assert ws.run(client)["SKIPPED_DUPLICATE"] == 1
    assert client.window == ("2025-08-07", "2026-05-31")


def test_plan_needs_to_know_the_company(ws):
    (ws.pull / "_meta.json").unlink()
    with pytest.raises(SystemExit, match="which company"):
        ws.plan(row())


def test_forged_lines_and_kennitala_are_not_printed(ws, capsys):
    ws.plan(row(description="DAEMI NET\nTOTAL 1 000000-0000"))
    out = capsys.readouterr().out
    assert "000000-0000" not in out and "\nTOTAL 1" not in out


# ---- approval ---------------------------------------------------------------

def refuse(ws, match, client=None, **kw):
    client = client or Client()
    with pytest.raises(SystemExit, match=match):
        ws.run(client, **kw)
    assert client.posted == []


def test_wrong_code_or_edited_plan_is_refused(ws):
    ws.plan(row())
    refuse(ws, "approval code", approve="000000000000")
    refuse(ws, "approval code", approve=None)
    ws.doc["plan"][0]["payload"]["lines"][0]["unitPriceIncludingVat"] = 1001
    ws.write("plan.json", ws.doc)
    refuse(ws, "approval code")


def test_old_plan_is_refused(ws, monkeypatch):
    ws.plan(row())
    later = be.now_utc() + datetime.timedelta(hours=24, minutes=1)
    monkeypatch.setattr(be, "now_utc", lambda: later)
    refuse(ws, "24 hours")


def test_max_total(ws):
    ws.plan(row())
    refuse(ws, "max-total", max_total=999)
    assert ws.run(Client(), max_total=1000)["CREATED"] == 1


def test_other_company_is_refused(ws):
    ws.plan(row())
    refuse(ws, "Prufufélag B", Client(company={"id": "company-b", "name": "Prufufélag B"}))


def test_cli_requires_approve(ws, capsys):
    ws.plan(row())
    with pytest.raises(SystemExit) as ex:
        be.main(["--execute", "--plan", ws.plan_path])
    assert ex.value.code == 2 and "--approve" in capsys.readouterr().err


def test_cli_reports_a_failed_read_plainly(ws, monkeypatch):
    ws.plan(row())

    class Down(Client):
        def get_all(self, path, params=None):
            raise payday_client.PaydayError(503, "down")

    monkeypatch.setattr(be, "PaydayClient", Down)
    with pytest.raises(SystemExit, match="Nothing was created"):
        be.main(["--execute", "--plan", ws.plan_path, "--approve", ws.code])


# ---- duplicate guard --------------------------------------------------------

def test_one_existing_expense_uses_up_one_twin(ws):
    ws.plan(row("r1"), row("r2"))
    counts = ws.run(Client([expense("e1", "2026-03-10")]))
    assert counts["SKIPPED_DUPLICATE"] == 1 and counts["CREATED"] == 1


def test_rounded_amount_is_a_duplicate_but_two_kronur_is_not(ws):
    ws.plan(row(amount=-1000.4))
    assert ws.run(Client([expense("e1", "2026-03-10", 1000)]))["SKIPPED_DUPLICATE"] == 1
    ws.plan(row(amount=-1002))
    assert ws.run(Client([expense("e1", "2026-03-10", 1000)]))["CREATED"] == 1


def test_exact_amount_is_matched_before_a_rounded_one(ws):
    ws.plan(row("r1", amount=-1001), row("r2", amount=-1000))
    client = Client([expense("e1", "2026-03-10", 1000)])
    ws.run(client)
    assert [p["lines"][0]["unitPriceIncludingVat"] for p in client.posted] == [1001]


@pytest.mark.parametrize("date, result", [("2026-03-05", "NEEDS_DECISION"), ("2026-03-15", "NEEDS_DECISION"),
                                          ("2026-03-04", "CREATED"), ("2026-03-16", "CREATED")])
def test_same_amount_within_five_days_needs_a_decision(ws, date, result):
    ws.plan(row())
    client = Client([expense("e1", date)])
    assert ws.run(client)[result] == 1
    assert len(client.posted) == (result == "CREATED")


def test_paid_date_close_by_needs_a_decision(ws):
    ws.plan(row())
    client = Client([expense("e1", "2026-02-10", paidDate="2026-03-10T00:00:00")])
    assert ws.run(client)["NEEDS_DECISION"] == 1 and client.posted == []


def test_expense_that_belongs_to_one_day_does_not_block_the_next(ws):
    ws.plan(row("r1", "2026-03-10"), row("r2", "2026-03-11"))
    counts = ws.run(Client([expense("e1", "2026-03-10")]))
    assert counts["SKIPPED_DUPLICATE"] == 1 and counts["CREATED"] == 1


@pytest.mark.parametrize("status, date", [("UNPAID", "2026-02-10"), ("UNPAID", "2026-03-04"), ("DRAFT", "2026-01-15"),
                                          ("UNPAID", "2026-03-10"), ("UNPAID", "2026-04-20")])
def test_open_bill_is_never_booked_again(ws, status, date):
    ws.plan(row())
    client = Client([expense("e1", date, status=status, paidDate=None)])
    assert ws.run(client)["NEEDS_DECISION"] == 1 and client.posted == []
    assert "settle it in Payday" in ws.log()[0]["reason"]


def test_plan_shows_an_open_bill_and_execute_looks_as_far_back(ws, capsys):
    bill = expense("e1", "2025-06-10", status="UNPAID", paidDate=None)
    doc = ws.plan(row(), templates=[expense("t1"), bill])
    assert "WILL NOT BE CREATED" in capsys.readouterr().out
    assert doc["duplicate_guard"]["from"] == "2025-06-10"
    assert ws.run(Client([bill]))["NEEDS_DECISION"] == 1


def test_due_date_counts_only_without_a_paid_date(ws):
    ws.plan(row())
    due = {"dueDate": "2026-03-10T00:00:00"}
    assert ws.run(Client([expense("e1", "2026-02-10", paidDate=None, **due)]))["NEEDS_DECISION"] == 1
    assert ws.run(Client([expense("e1", "2026-02-10", **due)]), log_path=str(ws.tmp / "b.jsonl"))["CREATED"] == 1


@pytest.mark.parametrize("fields, booked, result", [
    ({"foreign_amount": -20, "foreign_currency": "USD"}, {}, "NEEDS_DECISION"),
    ({"currency": "USD", "extra": {"foreign_amount": 20}}, {}, "NEEDS_DECISION"),        # old card rows
    ({"foreign_amount": 21, "foreign_currency": "USD"}, {}, "CREATED"),                  # another purchase
    ({}, {}, "NEEDS_DECISION"),                                                          # 1.2% apart in ISK
    ({"foreign_amount": 20, "foreign_currency": "unknown"}, {}, "NEEDS_DECISION"),
    ({}, {"amountIncludingVat": 2000}, "CREATED"),
    ({}, {"currencyCode": "ISK", "foreignAmountIncludingVat": None}, "CREATED"),
])
def test_purchase_booked_in_foreign_currency(ws, fields, booked, result):
    ws.plan(row(amount=-2815, **{"amount_currency": "ISK", **fields}))
    client = Client([{**expense("e1", "2026-03-10", 2780, currencyCode="USD", foreignAmountIncludingVat=20), **booked}])
    assert ws.run(client)[result] == 1 and len(client.posted) == (result == "CREATED")


@pytest.mark.parametrize("date, amount, result", [("2026-03-10", 1000, "NEEDS_DECISION"), ("2026-03-09", 1000, "CREATED"),
                                                  ("2026-03-10", 1010, "CREATED")])
def test_same_amount_and_date_on_another_creditor(ws, date, amount, result):
    ws.plan(row())
    client = Client([expense("e1", date, amount, creditor="c9", name="Dæmi Net ehf")])
    assert ws.run(client)[result] == 1


# ---- creating and logging ---------------------------------------------------

def test_intent_is_on_disk_before_the_post(ws):
    ws.plan(row())
    seen = []

    class Peek(Client):
        def post_expense(self, payload):
            seen.extend(ws.results())
            return super().post_expense(payload)

    ws.run(Peek())
    assert seen == ["INTENT"]
    assert ws.results() == ["INTENT", "POSTED", "CREATED"]
    assert ws.log()[-1]["expense_id"] == "new1" and ws.log()[-1]["recon_id"] == "r1"


@pytest.mark.parametrize("make_error, result", [
    (lambda: payday_client.PaydayError(400, "invalid input"), "ERROR"),
    (lambda: payday_client.PaydayError(502, "bad gateway"), "UNKNOWN"),
    (lambda: payday_client.OutcomeUnknown(None, "no answer"), "UNKNOWN"),
    (lambda: TimeoutError("timed out"), "UNKNOWN"),
    (lambda: KeyboardInterrupt(), "UNKNOWN"),
])
def test_failed_post_stops_the_batch(ws, make_error, result):
    ws.plan(row("r1"), row("r2", "2026-03-20"))
    client = Client(on_post=make_error())
    with pytest.raises(SystemExit) as ex:
        ws.run(client)
    assert ex.value.code == 1 and len(client.posted) == 1
    assert ws.results() == ["INTENT", result]


@pytest.mark.parametrize("change", [
    {"deductible": False}, {"paymentType": {"id": BANK}}, {"status": "UNPAID"}, {"amountIncludingVat": 1240},
    {"lines": [{"accountId": "a1", "vatPercentage": 11}]}, {"lines": [{"accountId": "a2", "vatPercentage": 24}]},
    {"lines": [{"accountId": "a1", "vatPercentage": 24}] * 2}, ConnectionError("lost"), KeyboardInterrupt(),
])
def test_failed_readback_keeps_the_id_and_stops(ws, change, capsys):
    ws.plan(row("r1"), row("r2", "2026-03-20"))
    client = Client(change=change)
    with pytest.raises(SystemExit):
        ws.run(client)
    assert len(client.posted) == 1
    last = ws.log()[-1]
    assert (last["result"], last["expense_id"]) == ("CREATED_UNVERIFIED", "new1")
    assert "WAS created" in capsys.readouterr().out


def test_logs_are_never_overwritten(ws):
    ws.plan(row())
    ws.run(Client())
    first = (ws.tmp / "log.jsonl").read_text(encoding="utf-8")
    ws.run(Client())
    ws.run(Client())
    assert (ws.tmp / "log.jsonl").read_text(encoding="utf-8") == first
    assert len(list(ws.tmp.glob("log*.jsonl"))) == 3


def test_default_log_is_next_to_the_plan(ws):
    ws.plan(row())
    ws.run(Client(), log_path=None)
    assert len(list(ws.tmp.glob("booking-log-*.jsonl"))) == 1


def test_row_created_earlier_is_not_created_again(ws):
    ws.plan(row())
    ws.run(Client())
    client = Client()   # the expense was since moved or deleted in Payday
    assert ws.run(client)["SKIPPED_ALREADY_CREATED"] == 1 and client.posted == []
    client = Client()   # the skip above must not hide the first log
    assert ws.run(client)["SKIPPED_ALREADY_CREATED"] == 1 and client.posted == []


def test_restart_after_a_crash_creates_the_other_twin(ws):
    ws.plan(row("r1"), row("r2"))
    client = Client(change=ConnectionError("lost"))
    with pytest.raises(SystemExit):
        ws.run(client)
    client.change = None
    counts = ws.run(client)
    assert counts["SKIPPED_ALREADY_CREATED"] == 1 and counts["CREATED"] == 1
    assert len(client.posted) == 2


def test_unknown_outcome_is_not_retried(ws):
    ws.plan(row())
    with pytest.raises(SystemExit):
        ws.run(Client(on_post=TimeoutError()))
    client = Client()
    assert ws.run(client)["NEEDS_DECISION"] == 1 and client.posted == []


def test_refused_row_can_be_tried_again(ws):
    ws.plan(row())
    with pytest.raises(SystemExit):
        ws.run(Client(on_post=payday_client.PaydayError(400, "no")))
    assert ws.run(Client())["CREATED"] == 1


def test_old_json_logs_are_understood(ws):
    ws.plan(row("r1"), row("r2", "2026-03-20"))
    old = [{**ws.doc["plan"][0], "result": "CREATED", "expense_id": "x1"},
           {**ws.doc["plan"][1], "result": "ERROR", "error": "verification mismatch for x2"}]
    ws.write("booking-log.json", old)
    client = Client()
    counts = ws.run(client)
    assert counts["SKIPPED_ALREADY_CREATED"] == 1 and counts["NEEDS_DECISION"] == 1 and client.posted == []


def test_reused_row_id_from_another_period_is_not_created_silently(ws):
    ws.plan(row("card-5", "2026-01-20"))
    ws.run(Client())
    ws.plan(row("card-5", "2026-03-20"))
    client = Client()
    assert ws.run(client)["NEEDS_DECISION"] == 1 and client.posted == []


def test_cut_off_last_log_line_is_survived(ws):
    ws.plan(row())
    ws.run(Client())
    with open(ws.tmp / "log.jsonl", "a", encoding="utf-8") as f:
        f.write('{"result": "INT')
    assert ws.run(Client())["SKIPPED_ALREADY_CREATED"] == 1
