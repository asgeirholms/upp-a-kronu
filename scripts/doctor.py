"""Check that the workspace is set up correctly. Changes nothing in Payday.

Usage:
  python3 scripts/doctor.py            check this computer only
  python3 scripts/doctor.py --online   also log in to Payday and show the company name

Exit code 0 when everything is OK, 1 when something needs fixing. Never prints secrets.
"""
import argparse
import importlib.util
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import payday_client
from common import WORKSPACE, setup_stdout


def check_python():
    version = "%d.%d" % sys.version_info[:2]
    if sys.version_info < (3, 10):
        return False, f"Python {version} is too old. Install Python 3.10 or newer from python.org."
    return True, f"Python {version}"


def check_requests():
    if importlib.util.find_spec("requests") is None:
        return False, ("The Python package 'requests' is not installed. "
                       "Run: python3 -m pip install -r requirements.txt")
    return True, "The Python package 'requests' is installed"


def check_env():
    try:
        env = payday_client.load_env()
    except payday_client.ConfigError as e:
        return False, str(e)
    server = "the test server" if env["base"] == payday_client.SANDBOX else "the live server"
    return True, f".env is filled in and points to {server}"


def check_private(name):
    """name must be ignored by git, so that it can never be committed."""
    try:
        code = subprocess.run(["git", "check-ignore", "-q", name], cwd=WORKSPACE,
                              capture_output=True).returncode
    except OSError:
        return True, f"{name}: git is not installed, so it cannot be committed from here"
    if code == 0:
        return True, f"{name} is ignored by git"
    if code == 1:
        return False, (f"{name} is NOT ignored by git and could be published. Add it to .gitignore; "
                       f"if it was already added, run: git rm --cached {name}")
    return True, f"{name}: this folder is not a git repository, so it cannot be committed"


def check_company_md():
    if not os.path.isfile(os.path.join(WORKSPACE, "company.md")):
        return False, "company.md is missing. Copy company.example.md to company.md and fill it in."
    with open(os.path.join(WORKSPACE, "company.md"), encoding="utf-8-sig") as f:
        if "Example Company ehf." in f.read():
            return False, "company.md still has the example values. Replace them with your own."
    return True, "company.md is filled in"


def check_online():
    try:
        client = payday_client.PaydayClient()
        client.login()  # a cached token would hide a wrong secret
        company = client.get("companies/me")
    except (payday_client.ConfigError, payday_client.PaydayError) as e:
        return False, f"Login to Payday failed. {e}"
    return True, f"Logged in to Payday as {company.get('name')}"


def main(argv=None):
    setup_stdout()
    ap = argparse.ArgumentParser(description="Check that the workspace is set up correctly.")
    ap.add_argument("--online", action="store_true", help="also log in to Payday")
    args = ap.parse_args(argv)

    results = [check_python(), check_requests(), check_env(), check_private(".env"),
               check_private("company.md"), check_company_md()]
    if args.online:
        if results[1][0] and results[2][0]:
            results.append(check_online())
        else:
            results.append((False, "Login was not tried. Fix the points above first."))
    for ok, text in results:
        print(("OK   " if ok else "FIX  ") + text)
    return 0 if all(ok for ok, _ in results) else 1


if __name__ == "__main__":
    sys.exit(main())
