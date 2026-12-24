#!/usr/bin/env python3
"""List the year's tax due dates for a small Icelandic business, and optionally write them
to a calendar file. Reads rules/is-<year>.json. No network and no Payday access.

    python3 scripts/deadlines.py --payroll --ics skilafrestir-2027.ics

VAT, payroll and dividend dates are computed from the rule (5th, 15th and 20th, moved to the
next working day). The other dates are announced each year and come from the rules file.
"""
import argparse
import datetime
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common

RULES_DIR = os.path.join(common.WORKSPACE, "rules")
MONTHS = ["jan", "feb", "mar", "apr", "maí", "jún", "júl", "ágú", "sep", "okt", "nóv", "des"]
MONTHS_EN = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
WEEKDAYS = ["mán", "þri", "mið", "fim", "fös", "lau", "sun"]
DAY = datetime.timedelta(days=1)


def easter(year):
    """Easter Sunday, Gregorian calendar (anonymous/Meeus algorithm)."""
    a, b, c = year % 19, year // 100, year % 100
    d, e = divmod(b, 4)
    g = (8 * b + 13) // 25
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    m = (32 + 2 * e + 2 * i - h - k) % 7
    n = (a + 11 * h + 22 * m) // 451
    month, day = divmod(h + m - 7 * n + 114, 31)
    return datetime.date(year, month, day + 1)


def holidays(year):
    """Full public holidays. 24 and 31 December are half days and are not included."""
    sunday = easter(year)
    first_summer_day = datetime.date(year, 4, 19)
    while first_summer_day.weekday() != 3:  # Thursday, 19-25 April
        first_summer_day += DAY
    august_monday = datetime.date(year, 8, 1)
    while august_monday.weekday() != 0:
        august_monday += DAY
    # Maundy Thursday, Good Friday, Easter, Easter Monday, Ascension, Whit Sunday and Monday
    days = {sunday + offset * DAY for offset in (-3, -2, 0, 1, 39, 49, 50)}
    days |= {first_summer_day, august_monday}
    days |= {datetime.date(year, m, d) for m, d in ((1, 1), (5, 1), (6, 17), (12, 25), (12, 26))}
    return days


def next_working_day(day):
    while day.weekday() >= 5 or day in holidays(day.year):
        day += DAY
    return day


def load_fixed_dates(year):
    path = os.path.join(RULES_DIR, f"is-{year}.json")
    if not os.path.exists(path):
        raise SystemExit(f"Engin reglnaskrá fyrir {year} / no rules file for {year}: {path}\n"
                         "The tax authority announces some dates each year, so they cannot be computed.")
    return {e["id"]: datetime.date.fromisoformat(e["value"])
            for e in common.read_json(path)["entries"] if e["topic"] == "deadlines"}


def vat_deadlines(year, mode):
    if mode == "annual":
        return [(f"vsk-{year - 1}", next_working_day(datetime.date(year, 2, 5)),
                 f"Ársskil VSK {year - 1}", f"Annual VAT return and payment for {year - 1}")]
    if mode == "none":
        return []
    rows = []
    for due_month in (2, 4, 6, 8, 10, 12):
        last = (due_month - 3) % 12  # index of the period's second month
        period_year = year - 1 if due_month == 2 else year
        name, name_en = (f"{m[last - 1]}–{m[last]} {period_year}" for m in (MONTHS, MONTHS_EN))
        rows.append((f"vsk-{period_year}-{last:02d}-{last + 1:02d}",
                     next_working_day(datetime.date(year, due_month, 5)),
                     f"VSK {name}", f"VAT return and payment, {name_en}"))
    return rows


def payroll_deadlines(year):
    rows = []
    for month in range(1, 13):
        wage_year, wage_month = (year - 1, 12) if month == 1 else (year, month - 1)
        name, name_en = (f"{m[wage_month - 1]} {wage_year}" for m in (MONTHS, MONTHS_EN))
        rows.append((f"stadgreidsla-{wage_year}-{wage_month:02d}",
                     next_working_day(datetime.date(year, month, 15)),
                     f"Staðgreiðsla og tryggingagjald, {name}",
                     f"Withholding and payroll tax, {name_en}"))
    return rows


def dividend_deadlines(year):
    """Tax withheld on dividends, quarterly: due on the 20th (act 94/1996, art. 7), last day to
    pay on the 4th of the next month, as in Skatturinn's 2026 calendar."""
    rows = []
    for month in (1, 4, 7, 10):
        quarter_year, last = (year - 1, 12) if month == 1 else (year, month - 1)
        name, name_en = (f"{m[last - 3]}–{m[last - 1]} {quarter_year}" for m in (MONTHS, MONTHS_EN))
        for key, day, what, what_en in (
                ("gjalddagi", datetime.date(year, month, 20), "gjalddagi", "due"),
                ("eindagi", datetime.date(year, month + 1, 4), "eindagi", "last day to pay")):
            rows.append((f"ardur-{key}-{quarter_year}-{last:02d}", next_working_day(day),
                         f"Staðgreiðsla af arði, {name}, {what}",
                         f"Tax withheld on dividends, {name_en}, {what_en}"))
    return rows


def fixed_deadlines(year, company_type):
    dates = load_fixed_dates(year)
    income_year = year - 1
    rows = [("upplysingar", dates["deadline-information-returns"],
             f"Launamiðar, verktakamiðar o.fl. vegna {income_year}",
             f"Information returns for {income_year} (wages, contractors, shares)")]
    if company_type == "sole":
        rows.append(("framtal", dates["deadline-return-individual"],
                     f"Skattframtal einstaklings með rekstur, tekjur {income_year}",
                     f"Personal tax return with business income, {income_year}"))
    else:
        rows.append(("framtal", dates["deadline-return-company"],
                     f"Skattframtal félags, tekjur {income_year}",
                     f"Company tax return, {income_year}"))
        rows.append(("arsreikningur", dates["deadline-annual-accounts"],
                     f"Ársreikningur {income_year}: viku eftir aðalfund, lokafrestur lítilla félaga",
                     f"Annual accounts {income_year}: a week after the AGM, last day for small companies "
                     "(micro-companies may have longer)"))
    return [(f"{key}-{income_year}", *rest) for key, *rest in rows]


def build(year, vat="bimonthly", payroll=False, company_type="ehf", dividends=False):
    """Return [(key, date, Icelandic title, English title)] sorted by date."""
    rows = fixed_deadlines(year, company_type) + vat_deadlines(year, vat)
    if payroll:
        rows += payroll_deadlines(year)
    if dividends:
        rows += dividend_deadlines(year)
    return sorted(rows, key=lambda row: (row[1], row[0]))


def _escape(text):
    return text.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def _fold(line):
    """RFC 5545: at most 75 octets per line, never splitting a UTF-8 character."""
    lines, current, size = [], "", 0
    for char in line:
        width = len(char.encode("utf-8"))
        if size + width > 75:
            lines.append(current)
            current, size = " ", 1
        current += char
        size += width
    return "\r\n".join(lines + [current])


def to_ics(rows, stamp=None):
    stamp = stamp or datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//payday-toolkit//deadlines//IS",
             "CALSCALE:GREGORIAN"]
    for key, day, title_is, title_en in rows:
        lines += ["BEGIN:VEVENT", f"UID:{key}@payday-toolkit.invalid", f"DTSTAMP:{stamp}",
                  f"DTSTART;VALUE=DATE:{day:%Y%m%d}", f"DTEND;VALUE=DATE:{day + DAY:%Y%m%d}",
                  f"SUMMARY:{_escape(title_is)}",
                  f"DESCRIPTION:{_escape(title_en + '. Ekki skattaráðgjöf / not tax advice.')}",
                  "TRANSP:TRANSPARENT",
                  "BEGIN:VALARM", "ACTION:DISPLAY", "TRIGGER:-P7D",
                  f"DESCRIPTION:{_escape(title_is)}", "END:VALARM", "END:VEVENT"]
    lines.append("END:VCALENDAR")
    return "\r\n".join(_fold(line) for line in lines) + "\r\n"


def main(argv=None):
    common.setup_stdout()
    parser = argparse.ArgumentParser(description="Tax due dates for a small Icelandic business.")
    parser.add_argument("--year", type=int, default=2027)
    parser.add_argument("--vat", choices=["bimonthly", "annual", "none"], default="bimonthly")
    parser.add_argument("--payroll", action="store_true",
                        help="add the monthly withholding and payroll tax dates")
    parser.add_argument("--dividends", action="store_true",
                        help="add the quarterly dates for tax withheld on dividends")
    parser.add_argument("--company-type", choices=["ehf", "sole"], default="ehf")
    parser.add_argument("--ics", metavar="PATH", help="also write an iCalendar file")
    args = parser.parse_args(argv)

    rows = build(args.year, args.vat, args.payroll, args.company_type, args.dividends)
    width = max(len(row[2]) for row in rows)
    print(f"{'Dagur':<14}  {'Skil':<{width}}  English")
    for _, day, title_is, title_en in rows:
        print(f"{WEEKDAYS[day.weekday()]} {day.isoformat()}  {title_is:<{width}}  {title_en}")
    print("\nEkki skattaráðgjöf. Berðu dagana saman við skattadagatal Skattsins.")
    print("Not tax advice. Compare the dates with the tax authority's own calendar.")
    if args.ics:
        common.write_text(args.ics, to_ics(rows), private=False)
        print(f"\nDagatal vistað / calendar written: {args.ics}")


if __name__ == "__main__":
    main()
