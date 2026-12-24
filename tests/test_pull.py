import datetime
import json

import pytest

import pull_data
from payday_client import PaydayError

COMPANY_A = {"id": "a", "name": "Prufa A ehf.", "ssn": "000000-0000", "email": "a@example.invalid"}
COMPANY_B = {"id": "b", "name": "Prufa B ehf.", "ssn": "000000-0001"}


class FakeClient:
    def __init__(self):
        self.base = "https://api.payday.is"
        self.company = COMPANY_A
        self.calls = []
        self.fail_on = None

    def get(self, path, params=None):
        self.calls.append((path, params))
        return self.company if path == "companies/me" else [1, 2]

    def get_all(self, path, params=None, **kwargs):
        if path == self.fail_on:
            raise PaydayError(503, "down")
        self.calls.append((path, params))
        assert kwargs == ({"item_keys": ()} if path.endswith("accountStatement") else {})
        return [{"path": path, **(params or {})}], {"total": 1}

    def paths(self):
        paths = [p for p, _ in self.calls]
        self.calls.clear()
        return paths


@pytest.fixture
def client(monkeypatch):
    c = FakeClient()
    monkeypatch.setattr(pull_data, "PaydayClient", lambda: c)
    return c


@pytest.fixture
def run(client, tmp_path):
    out = tmp_path / "pull"

    def go(*args):
        return pull_data.main(["--out", str(out), *args])
    go.out = out
    go.read = lambda name: json.loads((out / name).read_text(encoding="utf-8"))
    return go


YEAR_1 = ("--from", "2025-01-01", "--to", "2025-12-31", "--accounts", "0001")
YEAR_2 = ("--from", "2026-01-01", "--to", "2026-12-31", "--accounts", "0001")


def test_manifest(run):
    assert run(*YEAR_1) == 0
    meta = run.read("_meta.json")
    assert meta["company"] == {"id": "a", "name": "Prufa A ehf.", "ssn": "000000-0000"}
    assert meta["base_url"] == "https://api.payday.is"
    assert set(meta["files"]) == {
        "company.json", "accounts.json", "vat.json", "creditors.json", "paymenttypes-sales.json",
        "paymenttypes-expenses.json", "expense-accounts.json", "expenses.json", "invoices.json",
        "statements/0001.json"}
    entry = meta["files"]["expenses.json"]
    assert entry["params"] == {"from": "2025-01-01", "to": "2025-12-31", "include": "lines"}
    assert (entry["count"], entry["total"]) == (1, 1)
    assert datetime.datetime.fromisoformat(entry["pulled_at"]).tzinfo


def test_other_dates_are_fetched_again(run, client):
    run(*YEAR_1)
    client.paths()
    run(*YEAR_2)
    assert client.paths() == ["companies/me", "expenses", "accounting/accountStatement"]
    assert run.read("expenses.json")[0]["from"] == "2026-01-01"
    assert run.read("statements/0001.json")[0]["dateFrom"] == "2026-01-01"


def test_same_request_is_reused_and_its_age_is_shown(run, client, capsys):
    run(*YEAR_1)
    meta = run.read("_meta.json")
    old = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=3, hours=1)
    meta["files"]["invoices.json"]["pulled_at"] = old.isoformat()
    (run.out / "_meta.json").write_text(json.dumps(meta), encoding="utf-8")
    client.paths()
    run(*YEAR_1)
    assert client.paths() == ["companies/me"]
    out = capsys.readouterr().out
    assert "invoices.json: 1 rows, reused (fetched 3 days ago)" in out
    assert "--refresh" in out

    run("--refresh", *YEAR_1)
    assert len(client.paths()) == 10


def test_other_server_is_fetched_again(run, client):
    run(*YEAR_1)
    client.paths()
    client.base = "https://api.test.payday.is"
    run(*YEAR_1)
    assert len(client.paths()) == 10


@pytest.mark.parametrize("with_manifest", [True, False])
@pytest.mark.parametrize("extra", [(), ("--refresh",)])
def test_companies_are_never_mixed(run, client, with_manifest, extra):
    run(*YEAR_1)
    if not with_manifest:  # a folder made by an older version
        (run.out / "_meta.json").unlink()
    before = {p: p.read_bytes() for p in run.out.rglob("*.json")}
    client.company = COMPANY_B
    with pytest.raises(SystemExit, match="Prufa A ehf.*Prufa B ehf"):
        run(*YEAR_1, *extra)
    assert {p: p.read_bytes() for p in run.out.rglob("*.json")} == before


def test_files_without_a_manifest_are_not_trusted(run, client):
    run(*YEAR_1)
    (run.out / "_meta.json").unlink()
    client.paths()
    run(*YEAR_1)
    assert len(client.paths()) == 10


def test_failure_keeps_what_was_fetched(run, client, capsys):
    client.fail_on = "invoices/"
    assert run(*YEAR_1) == 1
    assert "Stopped: Payday answered 503: down" in capsys.readouterr().err
    files = run.read("_meta.json")["files"]
    assert "expenses.json" in files and "invoices.json" not in files


def test_interrupted_write_is_not_trusted(run, client, monkeypatch):
    run(*YEAR_1)
    real = pull_data.write_json

    def crash_after_expenses(path, obj):
        real(path, obj)
        if path.endswith("expenses.json"):
            raise KeyboardInterrupt
    monkeypatch.setattr(pull_data, "write_json", crash_after_expenses)
    with pytest.raises(KeyboardInterrupt):
        run(*YEAR_2)
    monkeypatch.setattr(pull_data, "write_json", real)
    run(*YEAR_1)
    assert run.read("expenses.json")[0]["from"] == "2025-01-01"


def test_old_statements_are_mentioned(run, capsys):
    run(*YEAR_1)
    capsys.readouterr()
    run("--accounts", "0002")
    assert "not updated now: 0001.json" in capsys.readouterr().out


def test_default_start_is_last_year(monkeypatch):
    class January(datetime.date):
        @classmethod
        def today(cls):
            return cls(2027, 1, 4)
    monkeypatch.setattr(pull_data.datetime, "date", January)
    args = pull_data.parse_args([])
    assert (args.date_from, args.date_to) == ("2026-01-01", "2027-01-04")


@pytest.mark.parametrize("args", [
    ["--from", "01.01.2026"], ["--from", "2026-02-01", "--to", "2026-01-01"], ["--accounts", "../x"]])
def test_bad_arguments(args):
    with pytest.raises(SystemExit) as e:
        pull_data.parse_args(args)
    assert e.value.code == 2
