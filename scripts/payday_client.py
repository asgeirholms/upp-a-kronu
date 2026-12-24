"""Payday API client: the only code in this workspace that talks to Payday.

Auth: POST /auth/token with clientId/clientSecret gives a bearer token (24 h). It is
cached in data/.token-cache.json, tied to the server and the client id.

Guardrails, deliberate:
  - get / get_bytes / get_all   reads, always allowed
  - post_expense                creates ONE expense; used only to clone a creditor's
                                prior booking pattern from a fix list the user approved
  - post_journal_draft          creates a journal entry forced to status DRAFT; the user
                                reviews and posts it in the Payday UI

No update, cancel or delete helper exists, on purpose. Such corrections belong in the
Payday UI where a human can see them.
"""
import datetime
import email.utils
import hashlib
import json
import math
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import WORKSPACE, read_json, write_json

try:
    import requests
except ImportError:  # doctor.py must be able to import this file and explain the problem
    requests = None

ENV_PATH = os.path.join(WORKSPACE, ".env")
TOKEN_CACHE = os.path.join(WORKSPACE, "data", ".token-cache.json")

PRODUCTION = "https://api.payday.is"
SANDBOX = "https://api.test.payday.is"
MAX_TRIES = 5
MAX_WAIT = 60  # seconds; caps Retry-After
VAT_PERCENT_TYPES = ("NoVAT", "ReducedVAT", "StandardVAT")

_PLACEHOLDER = re.compile(r"<.*>|x{3,}|\.{3,}|your[-_ ].*|change[-_ ]?me|paste[-_ ].*", re.I)


class ConfigError(SystemExit):
    """A setup problem the user can fix. Uncaught, it prints the message without a traceback."""


class PaydayError(Exception):
    """Payday answered with an error, or could not be reached (status is None)."""

    def __init__(self, status, body):
        self.status = status
        self.body = body
        super().__init__(f"Payday answered {status}: {body}" if status else str(body))


class OutcomeUnknown(PaydayError):
    """A write was sent, but we cannot tell whether Payday saved it."""

    def __init__(self, status, body):
        super().__init__(status, body)
        self.args = (f"OUTCOME UNKNOWN: Payday may or may not have saved this ({self.args[0]}). "
                     "Check in Payday before trying again.",)


def load_env(path=None):
    """Read .env and return {"base", "client_id", "client_secret"}. Raises ConfigError."""
    path = path or ENV_PATH
    env = {}
    try:
        with open(path, encoding="utf-8-sig") as f:  # -sig: Notepad may add a BOM
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    key, value = (part.strip() for part in line.split("=", 1))
                    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
                        value = value[1:-1].strip()
                    env[key] = value
    except FileNotFoundError:
        raise ConfigError("The .env file is missing. Copy .env.example to .env and fill in "
                          "your Payday client id and secret.") from None
    except UnicodeDecodeError:
        raise ConfigError("The .env file is not saved as UTF-8. Save it again with "
                          "encoding UTF-8.") from None
    except OSError as e:
        raise ConfigError(f"The .env file could not be read ({e.strerror}).") from None

    for key in ("PAYDAY_CLIENT_ID", "PAYDAY_CLIENT_SECRET"):
        if not env.get(key):
            raise ConfigError(f"{key} is missing or empty in .env.")
        if _PLACEHOLDER.fullmatch(env[key]):
            raise ConfigError(f"{key} in .env is still the example text. Replace it with "
                              "the value from Payday.")
    base = (env.get("PAYDAY_BASE_URL") or PRODUCTION).rstrip("/")
    if base not in (PRODUCTION, SANDBOX):  # the secret is sent to this address
        raise ConfigError(f"PAYDAY_BASE_URL in .env must be {PRODUCTION} or {SANDBOX}.")
    return {"base": base, "client_id": env["PAYDAY_CLIENT_ID"],
            "client_secret": env["PAYDAY_CLIENT_SECRET"]}


def _error_text(response):
    """Payday sends {errorCode, errorMessage}, a plain string, or nothing."""
    try:
        body = response.json()
    except ValueError:
        body = response.text
    if isinstance(body, dict) and body.get("errorMessage"):
        code = body.get("errorCode")
        body = body["errorMessage"] + (f" (code {code})" if code else "")
    elif isinstance(body, (dict, list)):
        body = json.dumps(body, ensure_ascii=False)
    text = str(body or "").strip()[:500] or "(no explanation)"
    if response.status_code == 500:
        text += " [Payday can also answer 500 when the login is the problem]"
    return text


def _wait_seconds(response, attempt):
    """Seconds to wait before the next try: Retry-After if usable, else 1, 2, 4, 8."""
    header = response.headers.get("Retry-After") if response is not None else None
    wait = 2 ** attempt
    if header:
        try:
            wait = int(header)
        except ValueError:
            try:
                wait = email.utils.parsedate_to_datetime(header).timestamp() - time.time()
            except (TypeError, ValueError):
                pass
    return min(max(wait, 0), MAX_WAIT)


def _count(value):
    return value if isinstance(value, int) and not isinstance(value, bool) else None


class PaydayClient:
    def __init__(self):
        if requests is None:
            raise ConfigError("The Python package 'requests' is not installed. "
                              "Run: python3 -m pip install -r requirements.txt")
        env = load_env()
        self.base = env["base"]
        self._client_id = env["client_id"]
        self._client_secret = env["client_secret"]
        self._client_hash = hashlib.sha256(self._client_id.encode("utf-8")).hexdigest()
        self._token = None
        self._token_expiry = 0
        self.session = requests.Session()

    # -- auth ---------------------------------------------------------------
    def _load_cached_token(self):
        try:
            c = read_json(TOKEN_CACHE)
            if (c["base"] == self.base and c["client"] == self._client_hash
                    and c["expiry"] > time.time() + 300):
                self._token, self._token_expiry = c["token"], c["expiry"]
                return True
        except (OSError, ValueError, KeyError, TypeError):
            pass
        return False

    def login(self):
        """Get a new token and cache it."""
        r = self._send("POST", "auth/token", retry=True,
                       json={"clientId": self._client_id, "clientSecret": self._client_secret})
        if r.status_code != 200:
            # The response body is left out: it could repeat the credentials.
            raise PaydayError(r.status_code, "login was refused. Check PAYDAY_CLIENT_ID, "
                              "PAYDAY_CLIENT_SECRET and PAYDAY_BASE_URL in .env.")
        try:
            d = r.json()
            self._token = d["accessToken"]
            self._token_expiry = time.time() + int(d.get("expiresIn") or 86400)
        except (ValueError, KeyError, TypeError):
            raise PaydayError(200, "the login answer had no usable token.") from None
        write_json(TOKEN_CACHE, {"base": self.base, "client": self._client_hash,
                                 "token": self._token, "expiry": self._token_expiry})

    # -- transport ----------------------------------------------------------
    def _send(self, method, path, retry, token=None, **kwargs):
        """Send, and return the response whatever its status. With retry=True, try again
        after connection errors, 429 and 5xx."""
        headers = {"Content-Type": "application/json", "Api-Version": "alpha",
                   "User-Agent": "upp-a-kronu"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        for attempt in range(MAX_TRIES if retry else 1):
            if attempt:
                time.sleep(_wait_seconds(response, attempt - 1))
            response = error = None
            try:
                response = self.session.request(
                    method, f"{self.base}/{path.lstrip('/')}", headers=headers,
                    timeout=60, allow_redirects=False, **kwargs)
            except requests.RequestException as e:
                error = type(e).__name__
                continue
            if response.status_code != 429 and response.status_code < 500:
                break
        if response is None:
            raise PaydayError(None, f"No answer from Payday ({error}). Check the internet connection.")
        return response

    def _request(self, method, path, params=None, payload=None):
        """One API call with at most one re-login. Only GET is retried."""
        if not (self._token and self._token_expiry > time.time() + 300):
            if not self._load_cached_token():
                self.login()
        is_read = method == "GET"
        for may_login in (True, False):
            try:
                r = self._send(method, path, retry=is_read, token=self._token,
                               params=params, json=payload)
            except PaydayError as e:
                if is_read:
                    raise
                raise OutcomeUnknown(e.status, e.body) from None
            if r.status_code != 401 or not may_login:
                break
            self.login()
        if r.status_code >= 500 and not is_read:
            raise OutcomeUnknown(r.status_code, _error_text(r))
        if not 200 <= r.status_code < 300:
            raise PaydayError(r.status_code, _error_text(r))
        return r

    def _post(self, path, payload):
        r = self._request("POST", path, payload=payload)
        try:
            return r.json()
        except ValueError:
            raise OutcomeUnknown(r.status_code, "the answer could not be read") from None

    # -- reads --------------------------------------------------------------
    def get(self, path, params=None):
        """Single GET. Returns parsed JSON."""
        r = self._request("GET", path, params=params)
        try:
            return r.json()
        except ValueError:
            raise PaydayError(r.status_code, "the answer was not JSON") from None

    def get_bytes(self, path, params=None):
        """Single GET for a file (invoice PDF, attachment zip). Returns bytes."""
        return self._request("GET", path, params=params).content

    def get_all(self, path, params=None, perpage=100, item_keys=("lines",)):
        """Fetch every page. Returns (items, envelope_of_first_page).

        Handles bare lists and {<listkey>: [...], total, page, pages, perPage} envelopes.
        item_keys names lists that are NOT the rows; pass item_keys=() for
        accounting/accountStatement, where the rows are under "lines".
        Raises PaydayError if the row count does not match the total Payday reports. If records
        were added or removed while the pages were being read, it starts again once.
        """
        for _ in range(2):
            items, envelope, changed = self._read_pages(path, params, perpage, item_keys)
            if not changed:
                return items, envelope
        raise PaydayError(200, f"{path}: the list changed while it was being read, twice. "
                          "Nothing was returned, because rows could be missing. Try again shortly.")

    def _read_pages(self, path, params, perpage, item_keys):
        """Returns (items, envelope, whether the list changed between pages)."""
        params = dict(params or {})
        params.setdefault("perpage", perpage)
        items, envelope, prev, page = [], None, None, 1
        total = pages = None
        totals, seen, repeated = set(), set(), False
        while True:
            d = self.get(path, {**params, "page": page})
            batch = d if isinstance(d, list) else []
            if isinstance(d, dict):
                if envelope is None:
                    envelope = {k: v for k, v in d.items() if not isinstance(v, list)}
                lists = {k: v for k, v in d.items() if isinstance(v, list)}
                name = next((k for k in lists if k not in item_keys), None)
                batch = lists.get(name)
                if batch is None:
                    if any(lists.values()):
                        raise ValueError(f"{path}: the rows are under {list(lists)}; pass item_keys=()")
                    batch = []
                total, pages = _count(d.get("total")), _count(d.get("pages"))
            # Some endpoints ignore page/perpage and send the full list every time.
            fingerprint = sorted(json.dumps(x, sort_keys=True) for x in batch)
            if not batch or fingerprint == prev:
                break
            prev = fingerprint
            items.extend(batch)
            totals.add(total)
            # Account statement rows are left out: what identifies a row there is not known.
            if not (isinstance(d, dict) and name == "lines"):
                ids = [x["id"] for x in batch if isinstance(x, dict) and x.get("id") is not None]
                repeated = repeated or bool(seen & set(ids)) or len(set(ids)) != len(ids)
                seen.update(ids)
            # A short page is not proof of the last page: the server may cap perpage.
            if total is not None:
                if len(items) >= total:
                    break
            elif pages is not None and page >= pages:
                break
            page += 1
            time.sleep(0.2)
        if repeated or len(totals) > 1:
            return items, envelope or {}, True
        if total is not None and len(items) != total:
            raise PaydayError(200, f"{path}: got {len(items)} rows but Payday reports {total}. "
                              "Nothing was returned, because the data would be incomplete.")
        if total is None and pages is not None and not batch and page <= pages:
            raise PaydayError(200, f"{path}: page {page} of {pages} was empty.")
        return items, envelope or {}, False

    # -- writes -------------------------------------------------------------
    def post_expense(self, payload):
        """Create one expense. Never retried: on OutcomeUnknown, look in Payday first."""
        return self._post("expenses", payload)

    def post_journal_draft(self, date, description, lines):
        """Create a journal entry as DRAFT only (the user authorizes each entry).

        lines: [{"amount": signed, "ledgerAccountId": guid}, ...]. Each line names exactly
        one of ledgerAccountId, customerId, creditorId. A line with
        balancingLedgerAccountId balances itself; the others must sum to zero.
        Raises ValueError, before anything is sent, if the entry is not valid.
        """
        _check_journal(date, description, lines)
        return self._post("accounting/journal", {
            "date": date, "description": description, "status": "DRAFT", "lines": lines})


def _check_journal(date, description, lines):
    try:
        valid_date = datetime.date.fromisoformat(date).isoformat() == date
    except (TypeError, ValueError):
        valid_date = False
    if not valid_date:
        raise ValueError(f"date must be YYYY-MM-DD, got {date!r}")
    if not isinstance(description, str) or not description.strip():
        raise ValueError("description is missing")
    if len(description) > 100:
        raise ValueError(f"description is {len(description)} characters; Payday allows 100")
    if not lines:
        raise ValueError("the journal entry has no lines")
    unbalanced = 0
    for n, line in enumerate(lines, 1):
        amount = line.get("amount")
        if (isinstance(amount, bool) or not isinstance(amount, (int, float))
                or not math.isfinite(amount)):
            raise ValueError(f"line {n}: amount must be a number, got {amount!r}")
        targets = [k for k in ("ledgerAccountId", "customerId", "creditorId") if line.get(k)]
        if len(targets) != 1:
            raise ValueError(f"line {n}: give exactly one of ledgerAccountId, customerId, creditorId")
        vat_type = line.get("vatPercentType")
        if vat_type is not None and vat_type not in VAT_PERCENT_TYPES:
            raise ValueError(f"line {n}: vatPercentType must be one of {', '.join(VAT_PERCENT_TYPES)}")
        if not line.get("balancingLedgerAccountId"):
            unbalanced += amount
    if abs(unbalanced) >= 0.005:
        raise ValueError(f"journal lines must balance; they sum to {unbalanced:.2f}")
