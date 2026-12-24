import json
import os
import stat
import subprocess
import time

import pytest
import requests
from requests.adapters import BaseAdapter

import doctor
import payday_client
from payday_client import ConfigError, OutcomeUnknown, PaydayClient, PaydayError

ENV = "PAYDAY_CLIENT_ID=id-a\nPAYDAY_CLIENT_SECRET=s3cret-a\n"


class FakePayday(BaseAdapter):
    """Sits under a real requests.Session, so redirects and headers behave as in real use.

    replies: list used in order (the last one repeats), or a function(request) -> reply.
    A reply is (status, body[, headers]) or an exception to raise.
    """

    def __init__(self, replies):
        super().__init__()
        self.replies, self.calls, self.logins = replies, [], 0

    def send(self, request, **kwargs):
        if request.url.endswith("/auth/token"):
            self.logins += 1
            reply = (200, {"accessToken": f"token-{self.logins}", "expiresIn": 86400})
        else:
            self.calls.append(request)
            if callable(self.replies):
                reply = self.replies(request)
            else:
                reply = self.replies[min(len(self.calls), len(self.replies)) - 1]
        if isinstance(reply, Exception):
            raise reply
        status, body, *headers = reply
        r = requests.Response()
        r.status_code, r.url, r.request = status, request.url, request
        r._content = body if isinstance(body, bytes) else json.dumps(body).encode()
        r.headers.update(headers[0] if headers else {})
        return r

    def close(self):
        pass


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    monkeypatch.setattr(payday_client, "ENV_PATH", str(tmp_path / ".env"))
    monkeypatch.setattr(payday_client, "TOKEN_CACHE", str(tmp_path / "data" / ".token-cache.json"))
    (tmp_path / ".env").write_text(ENV, encoding="utf-8")
    return tmp_path


@pytest.fixture
def sleeps(monkeypatch):
    waits = []
    monkeypatch.setattr(time, "sleep", waits.append)
    return waits


@pytest.fixture
def connect(workspace, sleeps):
    def make(replies):
        client, server = PaydayClient(), FakePayday(replies)
        client.session.mount("https://", server)
        return client, server
    return make


# -- token cache ------------------------------------------------------------

def test_token_is_not_shared_between_companies(connect, workspace):
    a, server_a = connect([(200, {})])
    a.get("x")
    again, server_again = connect([(200, {})])
    again.get("x")
    assert (server_a.logins, server_again.logins) == (1, 0)

    (workspace / ".env").write_text(ENV.replace("id-a", "id-b"), encoding="utf-8")
    b, server_b = connect([(200, {})])
    b.get("x")
    assert server_b.logins == 1


def test_token_file_is_private_and_holds_no_credentials(connect, monkeypatch):
    if os.name == "posix":  # a chmod after writing would be too late
        monkeypatch.setattr(os, "chmod", lambda *a: pytest.fail("file was not created private"))
    client, _ = connect([(200, {})])
    client.get("x")
    text = open(payday_client.TOKEN_CACHE, encoding="utf-8").read()
    assert "s3cret-a" not in text and "id-a" not in text
    if os.name == "posix":
        assert stat.S_IMODE(os.stat(payday_client.TOKEN_CACHE).st_mode) == 0o600


# -- login, retries, errors ---------------------------------------------------

@pytest.mark.parametrize("call", [
    lambda c: c.get("x"),
    lambda c: c.post_expense({}),
    lambda c: c.post_journal_draft("2026-01-31", "Test", [
        {"amount": 1, "ledgerAccountId": "a"}, {"amount": -1, "ledgerAccountId": "b"}]),
])
def test_persistent_401_logs_in_again_once_only(connect, call):
    client, server = connect([(401, b"")])
    with pytest.raises(PaydayError) as e:
        call(client)
    assert e.value.status == 401 and not isinstance(e.value, OutcomeUnknown)
    assert len(server.calls) == 2 and server.logins == 2


def test_401_after_a_retry_still_logs_in_again(connect):
    client, server = connect([(503, b""), (401, b""), (200, {"ok": 1})])
    assert client.get("x") == {"ok": 1}
    assert server.calls[-1].headers["Authorization"] == "Bearer token-2"


def test_get_retries_connection_errors(connect):
    client, _ = connect([requests.ConnectionError("x"), requests.ReadTimeout("x"), (200, [1])])
    assert client.get("x") == [1]


def test_get_gives_up_without_a_last_sleep(connect, sleeps):
    client, server = connect([(503, b"")])
    with pytest.raises(PaydayError) as e:
        client.get("x")
    assert e.value.status == 503
    assert len(server.calls) == 5 and sleeps == [1, 2, 4, 8]


def test_retry_after_is_honoured_with_a_cap(connect, sleeps):
    client, _ = connect([(429, b"", {"Retry-After": "7"}), (429, b"", {"Retry-After": "9999"}),
                         (429, b"", {"Retry-After": "Wed, 01 Jan 2020 00:00:00 GMT"}),
                         (429, b"", {"Retry-After": "soon"}), (200, {})])
    client.get("x")
    assert sleeps == [7, 60, 0, 8]


@pytest.mark.parametrize("reply", [requests.ReadTimeout("x"), requests.ConnectionError("x"),
                                   (500, b""), (503, b""), (200, b"<html>")])
def test_post_with_unclear_result_is_not_repeated(connect, reply):
    client, server = connect([reply])
    with pytest.raises(OutcomeUnknown, match="may or may not have saved"):
        client.post_expense({"a": 1})
    assert len(server.calls) == 1


def test_rejected_post_shows_the_reason(connect):
    client, server = connect([(400, "Ledger account does not allow direct posting.")])
    with pytest.raises(PaydayError, match="does not allow direct posting") as e:
        client.post_expense({})
    assert e.value.status == 400 and not isinstance(e.value, OutcomeUnknown)
    assert len(server.calls) == 1

    client, _ = connect([(400, {"errorCode": 13000, "errorMessage": "Invalid input"})])
    with pytest.raises(PaydayError, match=r"Invalid input \(code 13000\)"):
        client.post_expense({})


def test_refused_login_does_not_repeat_the_answer(connect, monkeypatch):
    client, server = connect([(200, {})])
    monkeypatch.setattr(server, "send", lambda request, **kw: _response(request, 400, b"bad s3cret-a"))
    with pytest.raises(PaydayError, match="login was refused") as e:
        client.get("x")
    assert "s3cret-a" not in str(e.value)


def _response(request, status, body):
    r = requests.Response()
    r.status_code, r._content, r.url, r.request = status, body, request.url, request
    return r


def test_redirects_are_not_followed(connect):
    client, server = connect([(302, b"", {"Location": "https://example.invalid/"})])
    with pytest.raises(PaydayError):
        client.get("x")
    assert [c.url for c in server.calls] == ["https://api.payday.is/x"]


def test_get_bytes(connect):
    client, _ = connect([(200, b"%PDF-1.7")])
    assert client.get_bytes("invoices/1/pdf") == b"%PDF-1.7"


def test_no_update_or_delete_helpers():
    names = [n for n in dir(PaydayClient) if not n.startswith("_")]
    assert names == ["get", "get_all", "get_bytes", "login", "post_expense", "post_journal_draft"]


# -- paging -------------------------------------------------------------------

def paged(rows, cap, key="expenses", **extra):
    def reply(request):
        q = dict(p.split("=") for p in request.url.split("?")[1].split("&"))
        size, page = min(cap, int(q["perpage"])), int(q["page"])
        body = {key: rows[(page - 1) * size:page * size], "page": page, **extra}
        return 200, body if key else body[key]
    return reply


ROWS = [{"id": n} for n in range(120)]


@pytest.mark.parametrize("extra", [{"total": 120, "pages": 3}, {"total": 120}, {"pages": 3}, {}])
def test_server_with_smaller_pages_is_read_to_the_end(connect, extra):
    client, _ = connect(paged(ROWS, 50, **extra))
    items, envelope = client.get_all("expenses")
    assert items == ROWS
    assert envelope == {"page": 1, **extra}


def test_wrong_total_is_an_error(connect):
    client, _ = connect(paged(ROWS, 50, total=121, pages=3))
    with pytest.raises(PaydayError, match="got 120 rows but Payday reports 121"):
        client.get_all("expenses")


@pytest.mark.parametrize("body", [ROWS, {"creditors": ROWS}, {"creditors": ROWS, "total": 120, "pages": 2}])
def test_endpoint_that_ignores_paging(connect, body):
    client, _ = connect([(200, body)])
    assert client.get_all("accounting/creditors")[0] == ROWS


def changing_list(times):
    """Newest first. A record is added between page 1 and page 2, the first `times` reads."""
    rows, reads = list(ROWS), []

    def reply(request):
        page = int(request.url.split("page=")[-1])
        if page == 1:
            reads.append(1)
        elif len(reads) <= times and page == 2:
            rows.insert(0, {"id": 1000 + len(reads)})
        return 200, {"expenses": rows[(page - 1) * 100:page * 100], "total": len(rows)}
    return reply, rows


def test_list_that_changes_while_it_is_read_is_read_again(connect):
    reply, rows = changing_list(1)
    client, _ = connect(reply)
    assert client.get_all("expenses")[0] == rows
    client, _ = connect(changing_list(9)[0])
    with pytest.raises(PaydayError, match="changed while"):
        client.get_all("expenses")


def test_repeated_ids_are_noticed_without_a_total(connect):
    client, server = connect(lambda r: (200, [{"id": 1}, {"id": 2}] if r.url.endswith("&page=1") else [{"id": 2}, {"id": 3}]))
    with pytest.raises(PaydayError, match="changed while"):
        client.get_all("expenses")


def test_empty_list(connect):
    client, server = connect([(200, {"expenses": [], "total": 0, "pages": 0})])
    assert client.get_all("expenses")[0] == []
    assert len(server.calls) == 1


def test_account_statement_rows_under_lines(connect):
    client, _ = connect(paged(ROWS, 100, key="lines", total=120))
    assert client.get_all("accounting/accountStatement", item_keys=())[0] == ROWS
    with pytest.raises(ValueError, match="item_keys"):
        client.get_all("accounting/accountStatement")


# -- journal --------------------------------------------------------------------

PAIR = [{"amount": 100.1, "ledgerAccountId": "a"}, {"amount": -100.1, "customerId": "b"}]


def test_journal_is_always_a_draft(connect):
    client, server = connect([(200, {"id": "j"})])
    client.post_journal_draft("2026-01-31", "Test", PAIR)
    assert json.loads(server.calls[0].body)["status"] == "DRAFT"


def test_self_balancing_journal_line_is_allowed(connect):
    client, _ = connect([(200, {"id": "j"})])
    client.post_journal_draft("2026-01-31", "Test", [
        {"amount": 100, "ledgerAccountId": "a", "balancingLedgerAccountId": "b",
         "vatPercentType": "StandardVAT"}])


@pytest.mark.parametrize("date, description, lines, message", [
    ("31.01.2026", "Test", PAIR, "YYYY-MM-DD"),
    ("2026-02-30", "Test", PAIR, "YYYY-MM-DD"),
    ("2026-01-31", "", PAIR, "description"),
    ("2026-01-31", "x" * 101, PAIR, "allows 100"),
    ("2026-01-31", "Test", [], "no lines"),
    ("2026-01-31", "Test", PAIR[:1], "must balance"),
    ("2026-01-31", "Test", [{"amount": float("nan"), "ledgerAccountId": "a"}], "line 1: amount"),
    ("2026-01-31", "Test", [{"amount": "5", "ledgerAccountId": "a"}], "line 1: amount"),
    ("2026-01-31", "Test", [{"amount": 0}], "exactly one"),
    ("2026-01-31", "Test", [{"amount": 0, "customerId": "a", "creditorId": "b"}], "exactly one"),
    ("2026-01-31", "Test", [{"amount": 0, "customerId": "a", "vatPercentType": "24"}], "vatPercentType"),
])
def test_bad_journal_is_refused_before_sending(connect, date, description, lines, message):
    client, server = connect([(200, {})])
    with pytest.raises(ValueError, match=message):
        client.post_journal_draft(date, description, lines)
    assert server.calls == [] and server.logins == 0


# -- .env -------------------------------------------------------------------------

def test_env_with_bom_and_quotes(workspace):
    (workspace / ".env").write_bytes(
        b"\xef\xbb\xbfPAYDAY_CLIENT_ID=\"id-a\"\r\n# note\r\nPAYDAY_CLIENT_SECRET = 's=x'\r\n")
    assert payday_client.load_env() == {
        "base": "https://api.payday.is", "client_id": "id-a", "client_secret": "s=x"}


@pytest.mark.parametrize("text, message", [
    (None, "missing. Copy .env.example"),
    ("PAYDAY_CLIENT_ID=id-a\n", "PAYDAY_CLIENT_SECRET is missing"),
    ("PAYDAY_CLIENT_ID=\nPAYDAY_CLIENT_SECRET=x\n", "PAYDAY_CLIENT_ID is missing"),
    ("PAYDAY_CLIENT_ID=your-client-id-here\nPAYDAY_CLIENT_SECRET=x\n", "example text"),
    (ENV + "PAYDAY_BASE_URL=http://api.payday.is\n", "PAYDAY_BASE_URL"),
    (ENV + "PAYDAY_BASE_URL=https://api.payday.is.example.invalid\n", "PAYDAY_BASE_URL"),
])
def test_env_problems_are_explained(workspace, text, message):
    (workspace / ".env").unlink()
    if text is not None:
        (workspace / ".env").write_text(text, encoding="utf-8")
    with pytest.raises(ConfigError, match=message):
        PaydayClient()


def test_env_saved_as_utf16(workspace):
    (workspace / ".env").write_text(ENV, encoding="utf-16")
    with pytest.raises(ConfigError, match="UTF-8"):
        PaydayClient()


def test_sandbox_is_allowed(workspace):
    (workspace / ".env").write_text(ENV + "PAYDAY_BASE_URL=https://api.test.payday.is/\n", encoding="utf-8")
    assert PaydayClient().base == payday_client.SANDBOX


# -- doctor --------------------------------------------------------------------------

@pytest.fixture
def repo(workspace, monkeypatch):
    monkeypatch.setattr(doctor, "WORKSPACE", str(workspace))
    subprocess.run(["git", "init", "-q", str(workspace)], check=True)
    (workspace / ".gitignore").write_text(".env\n/company.md\n", encoding="utf-8")
    (workspace / "company.md").write_text("x", encoding="utf-8")
    return workspace


def test_doctor_all_ok(repo, capsys):
    assert doctor.main([]) == 0
    out = capsys.readouterr().out
    assert "FIX" not in out and "s3cret-a" not in out and "id-a" not in out


def test_doctor_lists_everything_to_fix(repo, capsys):
    for name in (".env", ".gitignore", "company.md"):
        (repo / name).unlink()
    assert doctor.main(["--online"]) == 1
    out = capsys.readouterr().out
    for text in ("FIX  The .env file is missing", "FIX  .env is NOT ignored",
                 "FIX  company.md is missing", "FIX  Login was not tried"):
        assert text in out


def test_doctor_without_requests(repo, monkeypatch, capsys):
    monkeypatch.setattr(doctor.importlib.util, "find_spec", lambda name: None)
    assert doctor.main([]) == 1
    assert "FIX  The Python package 'requests' is not installed" in capsys.readouterr().out


def test_doctor_online(repo, monkeypatch, capsys):
    replies = [(200, {"name": "Prufufyrirtæki ehf."})]
    real = requests.Session

    def session():
        s = real()
        s.mount("https://", FakePayday(replies))
        return s
    monkeypatch.setattr(requests, "Session", session)
    assert doctor.main(["--online"]) == 0
    assert "OK   Logged in to Payday as Prufufyrirtæki ehf." in capsys.readouterr().out

    replies[:] = [(403, "No access")]
    assert doctor.main(["--online"]) == 1
    assert "FIX  Login to Payday failed. Payday answered 403: No access" in capsys.readouterr().out
