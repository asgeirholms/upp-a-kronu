"""Shared helpers: paths, UTF-8 file access, strict Icelandic number/date parsing, masking.

Standard library only. Parsing here never guesses: anything ambiguous or malformed raises
ValueError so that the caller can report the row instead of booking a wrong figure.
"""
import datetime
import json
import math
import os
import re
import sys
import tempfile

WORKSPACE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def setup_stdout():
    """Make Icelandic letters printable on Windows consoles that default to cp1252."""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")


def read_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def write_json(path, obj, private=True):
    """Write JSON atomically. private=True creates the file readable by its owner only."""
    write_text(path, json.dumps(obj, ensure_ascii=False, indent=1) + "\n", private=private)


def write_text(path, text, private=True):
    folder = os.path.dirname(os.path.abspath(path))
    os.makedirs(folder, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=folder, prefix=".tmp-")  # created with mode 0600
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        if not private:
            os.chmod(tmp, 0o644)
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


# The integer part may be missing: Icelandic bank exports write zero as ",00".
_IS_NUMBER = re.compile(r"[+-]?(?=[\d,])(\d{1,3}(\.\d{3})+|\d*)(,\d+)?")
_DOT_NUMBER = re.compile(r"[+-]?(?=[\d.])(\d{1,3}(,\d{3})+|\d*)(\.\d+)?")


def parse_amount(value, decimal=","):
    """'-1.234,50' -> -1234.5 (decimal=','), '-1,234.50' -> -1234.5 (decimal='.').

    Returns None for an empty cell. Raises ValueError if the text does not fit the locale:
    '1000.50' with decimal=',' is an error, not 100050.
    """
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        if not math.isfinite(value):
            raise ValueError(f"not a finite number: {value!r}")
        return float(value)
    text = str(value).strip().replace("\u2212", "-").replace("\u00a0", "").replace(" ", "")
    if text in ("", "-"):
        return None
    if decimal not in (",", "."):
        raise ValueError(f"decimal must be ',' or '.', got {decimal!r}")
    pattern, thousands = (_IS_NUMBER, ".") if decimal == "," else (_DOT_NUMBER, ",")
    if not pattern.fullmatch(text):
        raise ValueError(f"{value!r} is not a number with decimal separator {decimal!r}")
    return float(text.replace(thousands, "").replace(decimal, "."))


def parse_date(value, fmt="DD.MM.YYYY"):
    """Return YYYY-MM-DD, or None for an empty cell. fmt is DD.MM.YYYY, DD-MM-YYYY,
    DD/MM/YYYY or YYYY-MM-DD. A trailing time part is ignored."""
    text = "" if value is None else str(value).strip()
    if not text:
        return None
    text = re.split(r"[T ]", text, maxsplit=1)[0]
    if fmt == "YYYY-MM-DD":
        m = re.fullmatch(r"(\d{4})-(\d{1,2})-(\d{1,2})", text)
        parts = m.groups() if m else None
    elif fmt in ("DD.MM.YYYY", "DD-MM-YYYY", "DD/MM/YYYY"):
        m = re.fullmatch(r"(\d{1,2})%s(\d{1,2})%s(\d{4})" % ((re.escape(fmt[2]),) * 2), text)
        parts = m.groups()[::-1] if m else None
    else:
        raise ValueError(f"unsupported date format {fmt!r}")
    if not parts:
        raise ValueError(f"{value!r} is not a {fmt} date")
    return datetime.date(*map(int, parts)).isoformat()


# What people and programs put between the groups: space, no-break space, hyphens and dashes.
# check_private.py uses the same class.
SEP = "[ \u00a0\u2010-\u2013-]"
_KENNITALA = re.compile(rf"(?<!\d)\d{{6}}{SEP}?\d{{4}}(?!\d)")
_ACCOUNT = re.compile(rf"(?<!\d)\d{{4}}(?:{SEP}\d{{2}}{SEP}|\d{{2}})\d{{6}}(?!\d)")
_IBAN = re.compile(rf"\bIS\d{{2}}(?:{SEP}?\d{{4}}){{5}}{SEP}?\d{{2}}\b", re.I)
_FOREIGN_IBAN = re.compile(rf"\b[A-Z]{{2}}\d{{2}}(?:{SEP}?[A-Z0-9]{{4}}){{2,7}}(?:{SEP}?[A-Z0-9]{{1,3}})?\b", re.I)
_CARD = re.compile(rf"(?<!\d)(?:(?:\d{{4}}{SEP}?){{3}}\d{{4}}|3[47]\d{{2}}{SEP}?\d{{6}}{SEP}?\d{{5}})(?!\d)")
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")


def _mask_foreign_iban(match):
    """Mask an IBAN with a valid check number; words that follow it may be part of the match."""
    text = match.group()
    ends = [len(text)] + [m.start() for m in reversed(list(re.finditer(SEP, text)))]
    for end in ends:
        plain = re.sub(SEP, "", text[:end]).upper()
        if len(plain) >= 15 and int("".join(str(int(c, 36)) for c in plain[4:] + plain[:4])) % 97 == 1:
            return f"{plain[:2]}** **** {plain[-4:]}" + text[end:]
    return text


def mask_text(text):
    """Mask kennitala, bank account, IBAN, card number and e-mail inside free text."""
    if text is None:
        return None
    text = _EMAIL.sub("[netfang]", str(text))
    text = _IBAN.sub(lambda m: "IS** **** " + re.sub(SEP, "", m.group())[-4:], text)
    text = _FOREIGN_IBAN.sub(_mask_foreign_iban, text)
    text = _CARD.sub(lambda m: "**** " + m.group()[-4:], text)
    text = _ACCOUNT.sub(lambda m: "****-**-**" + m.group()[-4:], text)
    return _KENNITALA.sub("******-****", text)
