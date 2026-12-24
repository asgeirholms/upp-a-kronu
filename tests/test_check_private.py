"""Every private-looking value here is built while the test runs, so that this file itself
passes the check. None of them belongs to anyone."""
import io
import json
import os
import re
import subprocess
import sys
import zipfile

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import check_private as cp

SCRIPT = os.path.join(ROOT, "scripts", "check_private.py")
NOTHING = cp.Private()


def kennitala(day="01", month="02", year="90", century="9"):
    for serial in range(20, 99):
        base = f"{day}{month}{year}{serial}"
        check = -sum(int(d) * w for d, w in zip(base, (3, 2, 7, 6, 5, 4, 3, 2))) % 11
        if check < 10:
            return f"{base}{check}{century}"


def iban(country="IS", body="0199" + "26" + "471135" + "0102902099"):
    number = int("".join(str(int(c, 36)) for c in body + country + "00"))
    return f"{country}{98 - number % 97:02d}{body}"


def card(prefix="412345678901234"):
    return next(prefix + d for d in "0123456789" if cp.is_card(prefix + d))


KT = kennitala()
ACCOUNT = "-".join(["0199", "26", "471135"])
SECRET = "".join(["q7Zk", "2Lw9", "Xc4V", "b8Nm", "3Rt6"])
JWT = ".".join(["eyJ" + "hbGciOiJIUzI1", "eyJ" + "zdWIiOiIxMjM0", "c2lnbmF0dXJl"])
MAIL = "jon" + "@" + "fyrirtaeki.is"


def kinds(line, private=NOTHING):
    return cp.scan_line(line, private)


@pytest.mark.parametrize("line, kind", [
    (f"kt. {KT}", "kennitala"),
    (f"kt. {KT[:6]}-{KT[6:]},", "kennitala"),
    (f"{KT[:6]} {KT[6:]}", "kennitala"),
    (f"{KT[:6]}\u2013{KT[6:]}", "kennitala"),
    (kennitala(day="41", year="05", century="0"), "kennitala"),
    (f"yfirlit_{KT}.pdf", "kennitala"),
    (ACCOUNT, "bank account number"),
    (ACCOUNT.replace("-", " "), "bank account number"),
    (iban(), "IBAN"),
    (re.sub(r"(.{4})", r"\1 ", iban()), "IBAN"),
    (iban("DE", "370400440532013001"), "IBAN"),
    (card(), "card number"),
    (re.sub(r"(.{4})", r"\1-", card()).strip("-"), "card number"),
    (card("37123456789012"), "card number"),
    (f"Authorization: Bearer {JWT}", "token or secret"),
    (f"PAYDAY_CLIENT_SECRET={SECRET}", "token or secret"),
    (json.dumps({"clientSecret": SECRET}), "token or secret"),
    ("-----BEGIN " + "PRIVATE KEY-----", "token or secret"),
    (f"spurt {MAIL} um", "e-mail address"),
    (f"2026-05-01,{KT},Jon", "kennitala"),
    (f"01.05.2026,{KT},5000,1", "kennitala"),
    (f"[17,{KT},5000]", "kennitala"),
    (f"{KT}.55", "kennitala"),
    (f"2026-05-01,{ACCOUNT},5000", "bank account number"),
    (f"2026-05-01,{card()},5000", "card number"),
])
def test_finds_each_kind_once(line, kind):
    assert kinds(line) == [kind]


@pytest.mark.parametrize("line", [
    "kennitala 000000-0000, account 0000-00-000000",
    "2026-12-23T10:30:00 23.12.2026 20261223",
    "lög nr. 145/1994, reglugerð nr. 505/2013",
    "id 1b4e28ba-2fa1-11d2-883f-0016d3cca427",
    f"uses: actions/checkout@{'3d3c42e5' * 5} # v7.0.1",
    f"a{KT}f sha256-{KT}{KT}",
    f"1234{KT}",
    f"0.{card()} 17.{card()}",
    "-1.234.567,89 and 1,234,567.89",
    "4242 4242 4242 4242",
    "IS14 0159 2600 7654 5510 7303 39",
    "PAYDAY_CLIENT_SECRET=your-client-secret-here-1",
    'token = os.environ["PAYDAY_TOKEN_2027"]',
    "noreply@anthropic.com me@example.com a@b.example git@github.com",
    "12345+someone@users.noreply.github.com logo@2x.png",
])
def test_leaves_ordinary_text_alone(line):
    assert kinds(line) == []


def test_kennitala_needs_valid_check_digit_and_date():
    wrong_digit = KT[:8] + str((int(KT[8]) + 1) % 10) + KT[9]
    assert kinds(wrong_digit) == []
    assert not cp.is_kennitala(kennitala(day="32"))
    assert not cp.is_kennitala(kennitala(month="13"))
    assert not cp.is_kennitala(kennitala(year="89", century="0"))  # born in 2089


@pytest.fixture
def repo(tmp_path):
    folder = tmp_path / "repo"
    folder.mkdir()
    run_git(folder, "init", "-q")
    return folder


def clean_env():
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1",
               GIT_AUTHOR_NAME="Test", GIT_AUTHOR_EMAIL="test@example.com",
               GIT_COMMITTER_NAME="Test", GIT_COMMITTER_EMAIL="test@example.com")
    return env


def run_git(folder, *args, check=True):
    return subprocess.run(["git", *args], cwd=folder, env=clean_env(), check=check,
                          capture_output=True, text=True, encoding="utf-8")


def check(folder, *args):
    result = subprocess.run([sys.executable, SCRIPT, "--repo", str(folder), *args],
                            env=clean_env(), capture_output=True, text=True, encoding="utf-8")
    return result.returncode, result.stdout + result.stderr


def write(folder, name, content):
    path = folder / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content if isinstance(content, bytes) else content.encode("utf-8"))


def commit(folder, message="change"):
    run_git(folder, "add", "-A")
    run_git(folder, "commit", "-q", "-m", message)


def test_reports_file_and_line_but_never_the_value(repo):
    write(repo, "notes.md", f"first\nsecond {KT}\n")
    code, out = check(repo)
    assert code == 1
    assert "notes.md:2: kennitala" in out
    assert KT not in out


def test_value_in_a_file_name_is_hidden(repo):
    write(repo, f"scan/{KT}/a.md", f"{MAIL}\n")
    code, out = check(repo)
    assert code == 1
    assert "scan/***/a.md: file name: kennitala" in out
    assert "scan/***/a.md:1: e-mail address" in out
    assert KT not in out


def test_ignored_files_are_not_scanned(repo):
    write(repo, ".gitignore", "secret.md\n")
    write(repo, "secret.md", KT)
    assert check(repo)[0] == 0


def test_staged_version_counts_even_if_the_file_was_cleaned_afterwards(repo):
    write(repo, "a.md", KT)
    run_git(repo, "add", "a.md")
    write(repo, "a.md", "clean")
    write(repo, "untracked.md", ACCOUNT)
    code, out = check(repo, "--staged")
    assert code == 1
    assert "a.md:1: kennitala" in out
    assert "untracked.md" not in out


def test_history_finds_removed_files_messages_and_old_names(repo):
    write(repo, "a.md", f"x\n{ACCOUNT}\n")
    commit(repo)
    write(repo, "a.md", "clean\n")
    write(repo, f"{KT}.md", "clean\n")
    commit(repo)
    (repo / f"{KT}.md").unlink()
    commit(repo, f"remove {MAIL}")
    assert check(repo)[0] == 0
    code, out = check(repo, "--history")
    assert code == 1
    assert re.search(r"a\.md \(old version, git blob \w{10}\):2: bank account number", out)
    assert re.search(r"message of commit \w{10}:1: e-mail address", out)
    assert "*** (in history): file name: kennitala" in out
    assert not any(value in out for value in (KT, ACCOUNT, MAIL))


def test_history_reads_tag_messages(repo):
    write(repo, "a.md", "clean\n")
    commit(repo)
    run_git(repo, "tag", "light")
    run_git(repo, "tag", "-a", "v1", "-m", "first line", "-m", f"kt {KT}")
    assert check(repo)[0] == 0
    code, out = check(repo, "--history")
    assert code == 1 and "message of tag v1:3: kennitala" in out and KT not in out


def test_history_refuses_a_shallow_clone(repo, tmp_path):
    for text in ("one", "two"):
        write(repo, "a.md", text)
        commit(repo)
    shallow = tmp_path / "shallow"
    run_git(tmp_path, "clone", "-q", "--depth", "1", repo.as_uri(), str(shallow))
    code, out = check(shallow, "--history")
    assert code == 2 and "shallow" in out


def test_reads_latin1_utf16_and_xlsx(repo):
    write(repo, "a.xml", f"<Skýring>þóknun {KT}</Skýring>".encode("iso-8859-1"))
    write(repo, "b.csv", f"kt;{KT}".encode("utf-16"))
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as z:
        z.writestr("xl/sharedStrings.xml", f"<t>{KT}</t>")
    write(repo, "c.xlsx", buffer.getvalue())
    code, out = check(repo)
    assert code == 1
    assert all(f"{name}:1: kennitala" in out for name in ("a.xml", "b.csv", "c.xlsx"))


def test_binary_files_are_listed_as_not_checked(repo):
    write(repo, "a.png", b"\x89PNG\r\n\x1a\n\0\0")
    write(repo, "b.pdf", b"%PDF-1.4 text")
    code, out = check(repo)
    assert code == 0
    assert "Not checked" in out and "a.png" in out and "b.pdf" in out


def test_values_from_env_and_company_md(repo):
    write(repo, ".gitignore", ".env\ncompany.md\n")
    write(repo, ".env.example", "PAYDAY_CLIENT_ID=your-client-id-here\n")
    write(repo, ".env", "PAYDAY_CLIENT_ID=plainwordsonly\nPAYDAY_BASE_URL=https://api.payday.is\n")
    write(repo, "company.example.md", "- **Name:** Example Company ehf.\n| 0000 | 2026-01-31 |\n")
    write(repo, "company.md", "- **Name:** Þokusýn Prufufélag ehf.\n"
                              "| `X` | Gerviblóm Heimsins hf. | 8.123.457 | 2026-01-31 | 1.000.000 |\n"
                              "| Payday ehf. |\n")
    clean = "https://api.payday.is 2026-01-31 1.000.000 Payday ehf. Example Company ehf.\n"
    write(repo, "clean.md", clean + "your-client-id-here\n")
    assert check(repo)[0] == 0
    write(repo, "leak.md", "id plainwordsonly\nÞOKUSÝN PRUFUFÉLAG\ngerviblóm heimsins hf.\n8123457\n")
    code, out = check(repo)
    assert code == 1
    assert "leak.md:1: value from .env" in out
    assert "leak.md:2: name from company.md" in out
    assert "leak.md:3: name from company.md" in out
    assert "leak.md:4: number from company.md" in out
    assert not re.search("plainwords|sýn|gerviblóm|8123457", out, re.I)
    write(repo, "leak.md", "2026-05-01,8123457,17\n[1,8.123.457,5000]\n")
    out = check(repo)[1]
    assert "leak.md:1: number from company.md" in out and "leak.md:2: number from company.md" in out


def test_only_the_publisher_named_in_license_is_public(repo):
    write(repo, ".gitignore", "company.md\n")
    write(repo, "company.md", "- **Name:** Þokusýn Prufufélag ehf.\n| `X` | Gerviblóm Heimsins hf. |\n")
    write(repo, "LICENSE", "Copyright (c) 2026 Þokusýn Prufufélag ehf.\n")
    write(repo, "about.md", "Þokusýn Prufufélag ehf.\n")
    assert check(repo)[0] == 0
    write(repo, "about.md", "Gerviblóm Heimsins hf.\n")
    assert check(repo)[0] == 1


def test_hook_blocks_a_commit_and_keeps_the_existing_hook(repo):
    for name in ("check_private.py", "common.py"):
        with open(os.path.join(ROOT, "scripts", name), "rb") as f:
            write(repo, f"scripts/{name}", f.read())
    write(repo, ".git/hooks/pre-commit", "#!/bin/sh\necho ran >> old-hook.log\n[ ! -f block ]\n")
    os.chmod(repo / ".git/hooks/pre-commit", 0o755)
    write(repo, ".gitignore", "old-hook.log\nblock\n")
    assert check(repo, "--install-hook")[0] == 0
    assert "already installed" in check(repo, "--install-hook")[1]

    run_git(repo, "add", "-A")
    good = run_git(repo, "commit", "-m", "ok", check=False)
    assert good.returncode == 0, good.stderr
    assert (repo / "old-hook.log").read_text() == "ran\n"

    write(repo, "a.md", KT)
    run_git(repo, "add", "-A")
    bad = run_git(repo, "commit", "-m", "leak", check=False)
    assert bad.returncode != 0
    assert "a.md:1: kennitala" in bad.stdout + bad.stderr

    write(repo, "a.md", "clean")
    write(repo, "block", "")
    run_git(repo, "add", "-A")
    assert run_git(repo, "commit", "-m", "old hook says no", check=False).returncode != 0


def test_hook_is_not_installed_over_another_hook_manager(repo):
    run_git(repo, "config", "core.hooksPath", "elsewhere")
    code, out = check(repo, "--install-hook")
    assert code == 2 and "core.hooksPath" in out
    assert not (repo / "elsewhere").exists()


PRIVATE_PATHS = [
    ".env", ".env.local", ".env.production", ".ENV", "sub/.env",
    "company.md", "Company.md", "company.md.bak", "company-old.md", "foo/company.md",
    "data/pull/expenses.json", "output/report.md", "receipts/2026-01/a.md", "vsk/x.md",
    "2026/a.md", "2026-09/a.md", "2026-09-01/a.md", "2026-09 - afrit/a.md",
    "2026-07-22 - Audit 2025/output/fix-list.md", "Audit haust/a.md",
    "bank.xml", "Bank.XML", "yfirlit.txt", "yfirlit.zip", "faerslur.json", "report.html",
    "x.PDF", "x.XLSX", "x.csv", "x.Csv", "AccountTransactions_0000", "scan.JPG", "a.png",
    "may.report.html", "scripts/may.report.html", "decisions.json", "rules/decisions-2026.json",
    "frestir.ics", "sub/bank.xml", "docs/bank.xml", ".token-cache.json",
    "tests/fixtures/.env", ".claude/settings.local.json",
    "maí-jún 2026/output/recon-report.md", "september 2026/output/remaining-actions.md", "mai-juni 2026/a.md",
    "recon-report.md", "docs/remaining-actions-2.md", "vsk-report.md",
    "Copy of company.md", "Afrit af company.md", "company - Copy.md",
    *("yfirlit." + e for e in ("ofx", "QFX", "qif", "sta", "mt940", "940", "numbers", "pages", "rtf", "mht", "mhtml",
                               "gz", "tar", "tgz", "sqlite", "db", "log", "heif", "avif", "bmp", "svg", "docm", "p7m")),
]
PUBLIC_PATHS = [
    ".env.example", "company.example.md", "requirements.txt", "pyproject.toml", "PRIVACY.md",
    "docs/images/report.png", "docs/demo/demo.report.html", "docs/demo/findings.json",
    "banks/landsbankinn.json", "rules/is-2026.json", "rules/is-2027.json", "tests/fixtures/bank/a.xml",
    "tests/fixtures/card.xlsx", "tests/fixtures/a.json", "scripts/report_assets/report.html",
    "scripts/report_assets/report.js", ".claude/settings.json", ".claude/skills/vsk/SKILL.md",
    ".claude/skills/audit/SKILL.md", ".github/workflows/ci.yml", ".github/ISSUE_TEMPLATE/bug.yml",
    "docs/tax-2027.md", "scripts/report.py", "tests/test_report.py", "banks/README.md", "CLAUDE.md",
]


def ignored(paths):
    result = subprocess.run(["git", "check-ignore", "--no-index", "-z", "--stdin"], cwd=ROOT,
                            env=clean_env(), input="\0".join(paths).encode(), capture_output=True)
    assert result.returncode in (0, 1), result.stderr
    return {p for p in result.stdout.decode().split("\0") if p}


def test_gitignore_hides_private_files():
    assert set(PRIVATE_PATHS) - ignored(PRIVATE_PATHS) == set()


def test_gitignore_keeps_public_files():
    assert ignored(PUBLIC_PATHS) == set()


def test_gitignore_hides_no_file_that_is_already_public():
    listed = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, env=clean_env(), capture_output=True, check=True)
    assert ignored([p for p in listed.stdout.decode().split("\0") if p]) == set()


def test_claude_settings_guard_env_artifacts_and_booking():
    with open(os.path.join(ROOT, ".claude", "settings.json"), encoding="utf-8") as f:
        settings = json.load(f)
    assert set(settings) == {"$schema", "permissions"}
    assert {"Read(.env)", "Read(.token-cache*)", "Artifact"} <= set(settings["permissions"]["deny"])
    pattern = re.fullmatch(r"Bash\((.*)\)", settings["permissions"]["ask"][0]).group(1)
    as_regex = ".*".join(re.escape(part) for part in pattern.split("*"))
    assert re.fullmatch(as_regex, "python3 scripts/book_expenses.py --plan p.json --execute")
    assert re.fullmatch(as_regex, "python3 scripts/book_expenses.py --execute --plan p.json")
    assert not re.fullmatch(as_regex, "python3 scripts/book_expenses.py --plan --config c.json")
