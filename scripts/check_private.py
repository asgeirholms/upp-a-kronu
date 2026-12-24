#!/usr/bin/env python3
"""Stop private bookkeeping data from being published with the code.

    python3 scripts/check_private.py                 tracked, staged and new files
    python3 scripts/check_private.py --staged        only what the next commit contains
    python3 scripts/check_private.py --history       also every old version, commit and tag message
    python3 scripts/check_private.py --install-hook  run --staged before each commit

Looks for kennitala (valid date and check digit), Icelandic bank accounts, IBAN, card
numbers, tokens and secrets, and e-mail addresses. If .env or company.md exist here, their
secrets, long numbers and company names are searched for as well.

A finding is printed as file:line and a kind. The matched text is never printed.
Exit code: 0 nothing found, 1 something found, 2 the check could not run.

Not covered: people's names, addresses, commit author names and e-mails, bank accounts
written without separators, and the contents of images and PDF files (these are listed).
"""
import argparse
import datetime
import glob
import io
import math
import os
import re
import subprocess
import sys
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common

# Published examples that belong to nobody. Kennitala 000000-0000 needs no entry because
# it is not a valid date.
EXAMPLE_IBANS = {"IS140159260076545510730339"}
EXAMPLE_CARDS = {"4111111111111111", "4242424242424242", "5555555555554444", "378282246310005"}
EXAMPLE_ACCOUNT_BRANCHES = {"0000", "9999"}
EXAMPLE_ACCOUNT_NUMBERS = {"123456", "654321"}
EXAMPLE_DOMAIN = re.compile(r"(^|\.)(example(\.[a-z]+)?|invalid|test|localhost)$|"
                            r"^users\.noreply\.github\.com$")
EXAMPLE_LOCAL_PARTS = {"noreply", "no-reply", "git"}
EXAMPLE_SECRET = re.compile(r"your|example|placeholder|dummy|fake|test|invented|sample|demo|"
                            r"xxxx|secrets\.|environ", re.I)
# Firms that the documentation has to be able to name
PUBLIC_NAMES = {"payday", "landsbankinn", "íslandsbanki", "arion banki", "arion", "kvika banki",
                "indó", "skatturinn", "anthropic", "github"}

SEP = common.SEP
# Not inside a longer number or a hash. A comma or full stop may stand next to it, as in CSV.
START = r"(?<![0-9A-Za-z])"
END = r"(?![0-9A-Za-z])"
NOT_FRACTION = r"(?<!\d\.)"  # 0.4123456789012345 is no card number
GUID = re.compile(r"\b[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}\b", re.I)
IBAN = re.compile(r"(?<![0-9A-Za-z])[A-Z]{2}\d{2}(?:[ \u00a0]?[A-Z0-9]{4}){2,7}"
                  r"(?:[ \u00a0]?[A-Z0-9]{1,3})?(?![0-9A-Za-z])", re.I)
CARD = re.compile(f"{START}{NOT_FRACTION}(?:\\d{{4}}{SEP}?\\d{{4}}{SEP}?\\d{{4}}{SEP}?\\d{{4}}|"
                  f"3[47]\\d{{2}}{SEP}?\\d{{6}}{SEP}?\\d{{5}}){END}")
ACCOUNT = re.compile(f"{START}(\\d{{4}}){SEP}\\d{{2}}{SEP}(\\d{{6}}){END}")
KENNITALA = re.compile(f"{START}\\d{{6}}{SEP}?\\d{{4}}{END}")
EMAIL = re.compile(r"[\w.+%-]*\w@((?:[\w-]+\.)*[\w-]+\.[^\W\d_]{2,})(?![\w-])")
TOKEN = re.compile(r"eyJ[\w-]{10,}\.[\w-]{10,}(?:\.[\w-]+)?|"
                   r"-----BEGIN [A-Z ]*PRIVATE KEY-----|"
                   r"\b(?:gh[pousr]_|github_pat_|sk-ant-|xox[abps]-)[\w-]{20,}|\bAKIA[0-9A-Z]{16}\b")
SECRET = re.compile(r"(?:client[_-]?(?:id|secret)|secret|api[_-]?key|token|password|bearer)"
                    r"[\"']?(?:\s*[:=]\s*|\s+)(?:bearer\s+)?[\"']?([\w+/=.~-]{16,})", re.I)
NUMBER = re.compile(r"\d(?:[\d.,\u2010-\u2013-]*\d)?")
DATE = re.compile(r"(?:19|20)\d\d-?\d\d-?\d\d|\d{1,2}[.-]\d{1,2}[.-](?:19|20)\d\d")
LEGAL_FORM = re.compile(r"\b(?:ehf|hf|ohf|bhf|slf|sf|ses|inc|ltd|llc|gmbh|aps|a/s|oy|ab)\b\.?\s*$",
                        re.I)
NOT_MAIL = (".png", ".jpg", ".jpeg", ".svg", ".gif", ".webp")

MAX_UNPACKED = 20_000_000
HOOK_MARKER = "# payday check_private hook"
HOOK_CHAINED = "pre-commit.before-check-private"
HOOK = f"""#!/bin/sh
{HOOK_MARKER}
previous="$(dirname "$0")/{HOOK_CHAINED}"
if [ -x "$previous" ]; then
  "$previous" "$@" || exit $?
fi
if [ ! -f scripts/check_private.py ]; then
  echo "check_private: scripts/check_private.py is not in this branch, nothing checked" >&2
  exit 0
fi
for python in python3 python py; do
  if "$python" -c "" >/dev/null 2>&1; then
    exec "$python" scripts/check_private.py --staged
  fi
done
echo "check_private: Python was not found, so the commit was stopped" >&2
exit 1
"""


class CheckError(Exception):
    """The check could not run."""


# --- what counts as private -------------------------------------------------------------

def digits_of(text):
    return re.sub(r"\D", "", text)


def is_kennitala(digits):
    day, month, year = int(digits[:2]), int(digits[2:4]), int(digits[4:6])
    century = {"8": 1800, "9": 1900, "0": 2000}.get(digits[9])
    if century is None:
        return False
    try:  # companies have 40 added to the day
        date = datetime.date(century + year, month, day - 40 if day > 40 else day)
    except ValueError:
        return False
    total = sum(int(d) * w for d, w in zip(digits, (3, 2, 7, 6, 5, 4, 3, 2)))
    return date <= datetime.date.today() and (total + int(digits[8])) % 11 == 0


def is_iban(text):
    text = re.sub(r"\s", "", text).upper()
    if text in EXAMPLE_IBANS or (text.startswith("IS") and len(text) != 26):
        return False
    return int("".join(str(int(c, 36)) for c in text[4:] + text[:4])) % 97 == 1


def is_card(digits):
    known_issuer = re.match(r"4|5[1-5]|2[2-7]|3[47]|6011|65", digits)
    total = 0
    for i, d in enumerate(reversed(digits)):
        n = int(d) * (1 + i % 2)
        total += n - 9 if n > 9 else n
    return bool(known_issuer) and total % 10 == 0 and digits not in EXAMPLE_CARDS


def is_account(match):
    branch, number = match.groups()
    return not (branch in EXAMPLE_ACCOUNT_BRANCHES or number in EXAMPLE_ACCOUNT_NUMBERS
                or len(set(number)) == 1)


def is_secret(value):
    if EXAMPLE_SECRET.search(value) or not (re.search(r"\d", value) and re.search(r"[A-Za-z]", value)):
        return False
    counts = [value.count(c) / len(value) for c in set(value)]
    return -sum(p * math.log2(p) for p in counts) > 3


def is_private_email(match):
    local = match.group().split("@")[0].lower()
    domain = match.group(1).lower()
    return not (local in EXAMPLE_LOCAL_PARTS or EXAMPLE_DOMAIN.search(domain)
                or domain.endswith(NOT_MAIL))


class Private:
    """Values from this computer's .env and company.md. Only used for comparing."""

    def __init__(self, root=None):
        self.secrets, self.numbers, self.names = set(), set(), set()
        if root:
            self._load_env(root)
            self._load_company(root)
        self.names_re = re.compile(
            r"(?<!\w)(?:" + "|".join(re.escape(n) for n in sorted(self.names)) + r")(?!\w)",
            re.I) if self.names else None

    def __len__(self):
        return len(self.secrets) + len(self.numbers) + len(self.names)

    def _load_env(self, root):
        example = set(env_values(os.path.join(root, ".env.example")))
        for path in glob.glob(os.path.join(glob.escape(root), ".env*")):
            if os.path.isfile(path) and not path.endswith(".example"):
                self.secrets.update(v for v in env_values(path)
                                    if len(v) >= 8 and v not in example
                                    and not v.startswith(("http://", "https://")))

    def _load_company(self, root):
        text = read_text(os.path.join(root, "company.md"))
        # The publisher named in LICENSE is public, also when it is the user's own company.
        example = (read_text(os.path.join(root, "company.example.md")) +
                   read_text(os.path.join(root, "LICENSE")))
        self.numbers = private_numbers(text) - private_numbers(example)
        self.secrets.update(set(GUID.findall(text)) - set(GUID.findall(example)))
        self.secrets.update(m.group() for m in EMAIL.finditer(text) if is_private_email(m))
        for line in text.splitlines():
            own = re.match(r"\W*(?:short name|name|nafn|stutt nafn|heiti)\b[^:]*:\W*(.+)", line, re.I)
            if own:
                name = own.group(1).strip(" *`_")
                self._add_name(name, example)
                self._add_name(LEGAL_FORM.sub("", name).strip(" ,"), example)
            for cell in re.split(r"[|`]|\*\*|^\s*[-*]\s", line):
                cell = re.sub(r"\(.*", "", cell).strip()
                if LEGAL_FORM.search(cell) and len(cell) <= 60:
                    self._add_name(cell, example)

    def _add_name(self, name, example):
        base = LEGAL_FORM.sub("", name).strip(" ,").lower()
        if len(name) >= 4 and base not in PUBLIC_NAMES and name.lower() not in example.lower():
            self.names.add(name)


def read_text(path):
    if not os.path.isfile(path):
        return ""
    with open(path, encoding="utf-8", errors="replace") as f:
        return f.read()


def env_values(path):
    for line in read_text(path).splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            yield line.split("=", 1)[1].strip().strip("\"'")


def private_numbers(text):
    """Numbers of 6 digits or more. Dates and round figures are too common to compare."""
    found = set()
    for m in NUMBER.finditer(GUID.sub(" ", text)):
        digits = digits_of(m.group())
        if len(digits) >= 6 and len(set(digits)) >= 4 and not DATE.fullmatch(m.group()):
            found.add(digits)
    return found


def scan_line(line, private):
    """Return the kinds of private data in one line."""
    kinds = []
    for value in private.secrets:
        if value.lower() in line.lower():
            kinds.append("value from .env or company.md")
            break
    if private.names_re and private.names_re.search(line):
        kinds.append("name from company.md")
    if private.numbers and any(private.numbers & private_numbers(t) for t in [line, *line.split(",")]):
        kinds.append("number from company.md")
    if TOKEN.search(line) or any(is_secret(m.group(1)) for m in SECRET.finditer(line)):
        kinds.append("token or secret")

    # Each match is blanked so that a part of it is not read as another kind of number
    rest = GUID.sub(" ", line)

    def look_for(kind, pattern, test):
        nonlocal rest

        def blank(m):
            if not test(m):
                return m.group()
            kinds.append(kind)
            return "#"
        rest = pattern.sub(blank, rest)

    rest = IBAN.sub(lambda m: "#" if re.sub(r"\s", "", m.group()).upper() in EXAMPLE_IBANS
                    else m.group(), rest)
    look_for("IBAN", IBAN, lambda m: is_iban(m.group()))
    look_for("card number", CARD, lambda m: is_card(digits_of(m.group())))
    look_for("bank account number", ACCOUNT, is_account)
    look_for("kennitala", KENNITALA, lambda m: is_kennitala(digits_of(m.group())))
    look_for("e-mail address", EMAIL, is_private_email)
    return list(dict.fromkeys(kinds))


# --- reading files ----------------------------------------------------------------------

def texts_in(data):
    """Return the readable texts in a file, or None if it is a binary file."""
    if data[:4] == b"PK\x03\x04":  # xlsx, docx and zip
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                infos = [i for i in z.infolist() if not i.is_dir()]
                if sum(i.file_size for i in infos) > MAX_UNPACKED:
                    return None
                parts = [z.read(i) for i in infos]
        except (zipfile.BadZipFile, RuntimeError, NotImplementedError, OSError):
            return None
        if any(b"\0" in p for p in parts):
            return None
        return [p.decode("utf-8", "replace") for p in parts]
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return [data.decode("utf-16", "replace")]
    if b"\0" in data or data[:5] == b"%PDF-":
        return None
    try:
        return [data.decode("utf-8")]
    except UnicodeDecodeError:
        return [data.decode("cp1252", "replace")]


class Report:
    def __init__(self, private):
        self.private = private
        self.findings = {}  # {(where, line): kinds}
        self.unread = set()

    def safe_path(self, path):
        """A file name can itself hold a kennitala or an account number."""
        parts = ["***" if scan_line(p, self.private) else p for p in path.split("/")]
        return "".join(c if c.isprintable() else "?" for c in "/".join(parts))

    def add_text(self, text, where):
        for number, line in enumerate(text.split("\n"), 1):
            kinds = scan_line(line, self.private)
            if kinds:
                self.findings.setdefault((where, number), kinds)

    def add_name(self, path, where):
        for part in path.split("/"):
            kinds = scan_line(part, self.private)
            if kinds:
                self.findings.setdefault((where, 0), kinds)

    def add_file(self, path, data, suffix=""):
        where = self.safe_path(path) + suffix
        self.add_name(path, where)
        texts = texts_in(data)
        if texts is None:
            self.unread.add(where)
            return
        for text in texts:
            self.add_text(text, where)


def git(root, *args, stdin=None):
    try:
        result = subprocess.run(["git", *args], cwd=root, input=stdin, capture_output=True)
    except OSError as e:
        raise CheckError(f"could not run git: {e.strerror}") from None
    if result.returncode:
        raise CheckError(f"git {args[0]} failed (exit code {result.returncode})")
    return result.stdout


def names(output):
    return [os.fsdecode(n) for n in output.split(b"\0") if n]


def read_blobs(root, ids):
    """Yield (id, content) for git blobs; other object types are skipped."""
    ids = list(ids)
    if not ids:
        return
    out = git(root, "cat-file", "--batch", stdin="".join(i + "\n" for i in ids).encode())
    pos = 0
    for wanted in ids:
        end = out.index(b"\n", pos)
        header = out[pos:end].split()
        if len(header) != 3:
            raise CheckError("git could not read every object")
        size = int(header[2])
        if header[1] == b"blob":
            yield wanted, out[end + 1:end + 1 + size]
        pos = end + 1 + size + 1


def scan_index(root, report, only=None):
    """Scan the versions git would commit. Returns the blob ids that were read."""
    paths = {}
    for entry in names(git(root, "ls-files", "--stage", "-z")):
        info, path = entry.split("\t", 1)
        mode, blob, _ = info.split()
        if mode != "160000" and (only is None or path in only):
            paths.setdefault(blob, []).append(path)
    for blob, data in read_blobs(root, paths):
        for path in paths[blob]:
            report.add_file(path, data)
    return paths


def scan_folder(root, report):
    listed = names(git(root, "ls-files", "-z", "--cached", "--others", "--exclude-standard"))
    for path in dict.fromkeys(listed):
        full = os.path.join(root, path)
        if os.path.islink(full):
            report.add_file(path, os.fsencode(os.readlink(full)))
        elif os.path.isfile(full):
            with open(full, "rb") as f:
                report.add_file(path, f.read())


def scan_history(root, report, seen):
    if git(root, "rev-parse", "--is-shallow-repository").strip() == b"true":
        raise CheckError("this is a shallow clone without the full history. Run: git fetch --unshallow")
    paths = {}
    for line in os.fsdecode(git(root, "rev-list", "--objects", "--all")).splitlines():
        blob, _, path = line.partition(" ")
        if path and blob not in seen:
            paths[blob] = path
    for blob, data in read_blobs(root, paths):
        report.add_file(paths[blob], data, suffix=f" (old version, git blob {blob[:10]})")
    # rev-list gives one name per content, so renamed and copied files are looked up here
    for path in set(names(git(root, "log", "--all", "-m", "--name-only", "-z", "--format="))):
        path = path.lstrip("\n")
        report.add_name(path, report.safe_path(path) + " (in history)")
    for entry in git(root, "log", "--all", "-z", "--format=%H%n%B").split(b"\0"):
        commit, _, message = entry.decode("utf-8", "replace").partition("\n")
        report.add_text(message, f"message of commit {commit[:10]}")
    for entry in git(root, "for-each-ref", "refs/tags", "--format=%(refname:strip=2)%0a%(contents)%00").split(b"\0"):
        name, _, message = entry.decode("utf-8", "replace").lstrip("\n").partition("\n")
        if name:
            report.add_name(name, f"tag {report.safe_path(name)}")
            report.add_text(message, f"message of tag {report.safe_path(name)}")


def install_hook(root):
    if subprocess.run(["git", "config", "core.hooksPath"], cwd=root, capture_output=True).stdout.strip():
        raise CheckError("git's core.hooksPath is set, so another tool manages your hooks. "
                         "Add this to its pre-commit step: python3 scripts/check_private.py --staged")
    folder = os.path.join(root, os.fsdecode(git(root, "rev-parse", "--git-path", "hooks").strip()))
    hook, chained = os.path.join(folder, "pre-commit"), os.path.join(folder, HOOK_CHAINED)
    os.makedirs(folder, exist_ok=True)
    if os.path.lexists(hook):
        if HOOK_MARKER in read_text(hook):
            print("The hook is already installed.")
            return
        if os.path.lexists(chained):
            raise CheckError(f"both pre-commit and {HOOK_CHAINED} exist in the hooks folder; "
                             "nothing was changed")
        os.rename(hook, chained)
        print(f"Your existing hook was kept as {HOOK_CHAINED} and still runs first.")
    with open(hook, "w", encoding="utf-8", newline="\n") as f:
        f.write(HOOK)
    os.chmod(hook, 0o755)
    print("Installed: each commit is now checked for private data.")


def main(argv=None):
    common.setup_stdout()
    ap = argparse.ArgumentParser(description="Check for private data before publishing.")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--staged", action="store_true", help="only what the next commit contains")
    mode.add_argument("--history", action="store_true",
                      help="also every old version and commit message, on all branches")
    mode.add_argument("--install-hook", action="store_true",
                      help="run --staged before each commit; an existing hook is kept")
    ap.add_argument("--repo", default=common.WORKSPACE, metavar="FOLDER",
                    help="the repository to check (default: this one)")
    args = ap.parse_args(argv)
    try:
        root = os.path.abspath(os.fsdecode(git(args.repo, "rev-parse", "--show-toplevel").strip()))
        if args.install_hook:
            install_hook(root)
            return 0
        report = Report(Private(root))
        if args.staged:
            changed = names(git(root, "diff", "--cached", "--name-only", "-z", "--no-renames",
                                "--diff-filter=ACMT"))
            scan_index(root, report, only=set(changed))
        else:
            seen = scan_index(root, report)
            scan_folder(root, report)
            if args.history:
                scan_history(root, report, seen)
    except (CheckError, OSError) as e:
        print(f"check_private: {e if isinstance(e, CheckError) else e.strerror}", file=sys.stderr)
        return 2

    for (where, number), kinds in sorted(report.findings.items()):
        print(f"{where}:{number}: {', '.join(kinds)}" if number else f"{where}: file name: {', '.join(kinds)}")
    if report.unread:
        print("Not checked, because images and other binary files cannot be read. Look at them yourself:")
        for where in sorted(report.unread):
            print(f"  {where}")
    if report.findings:
        print(f"\n{len(report.findings)} place(s) with possible private data. "
              "Replace them with invented values, such as kennitala 000000-0000.")
        return 1
    print("No private data found." + (f" Also compared with {len(report.private)} values from "
                                      ".env and company.md." if len(report.private) else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
