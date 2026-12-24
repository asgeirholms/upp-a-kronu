import datetime
import re

import pytest

import deadlines

D = datetime.date


def dates(rows, prefix):
    return [row[1] for row in rows if row[0].startswith(prefix)]


def test_easter():
    assert [deadlines.easter(y) for y in (2022, 2024, 2026, 2027)] == [
        D(2022, 4, 17), D(2024, 3, 31), D(2026, 4, 5), D(2027, 3, 28)]


def test_holidays_2027():
    assert sorted(deadlines.holidays(2027)) == [
        D(2027, 1, 1), D(2027, 3, 25), D(2027, 3, 26), D(2027, 3, 28), D(2027, 3, 29),
        D(2027, 4, 22), D(2027, 5, 1), D(2027, 5, 6), D(2027, 5, 16), D(2027, 5, 17),
        D(2027, 6, 17), D(2027, 8, 2), D(2027, 12, 25), D(2027, 12, 26)]


def test_matches_the_tax_authoritys_published_2026_calendar():
    # Easter Sunday and Monday (5-7 April), and Saturday 5 December
    assert dates(deadlines.vat_deadlines(2026, "bimonthly"), "vsk") == [
        D(2026, 2, 5), D(2026, 4, 7), D(2026, 6, 5), D(2026, 8, 5), D(2026, 10, 5), D(2026, 12, 7)]
    assert dates(deadlines.payroll_deadlines(2026), "stad") == [
        D(2026, 1, 15), D(2026, 2, 16), D(2026, 3, 16), D(2026, 4, 15), D(2026, 5, 15),
        D(2026, 6, 15), D(2026, 7, 15), D(2026, 8, 17), D(2026, 9, 15), D(2026, 10, 15),
        D(2026, 11, 16), D(2026, 12, 15)]


def test_dividend_dates():
    # The published 2026 calendar, and 2027 worked out the same way
    assert [r[1] for r in deadlines.dividend_deadlines(2026)] == [
        D(2026, 1, 20), D(2026, 2, 4), D(2026, 4, 20), D(2026, 5, 4),
        D(2026, 7, 20), D(2026, 8, 4), D(2026, 10, 20), D(2026, 11, 4)]
    rows = [r for r in deadlines.build(2027, dividends=True) if r[0].startswith("ardur")]
    assert rows[0][1:] == (D(2027, 1, 20), "Staðgreiðsla af arði, okt–des 2026, gjalddagi",
                           "Tax withheld on dividends, Oct–Dec 2026, due")
    assert rows[1][1] == D(2027, 2, 4) and len({r[0] for r in rows}) == 8
    assert not dates(deadlines.build(2027), "ardur")


def test_annual_vat_title():
    assert deadlines.vat_deadlines(2027, "annual")[0][2] == "Ársskil VSK 2026"


def test_vat_2027_dates_and_period_names():
    rows = deadlines.vat_deadlines(2027, "bimonthly")
    assert [(r[0], r[1]) for r in rows] == [
        ("vsk-2026-11-12", D(2027, 2, 5)), ("vsk-2027-01-02", D(2027, 4, 5)),
        ("vsk-2027-03-04", D(2027, 6, 7)), ("vsk-2027-05-06", D(2027, 8, 5)),
        ("vsk-2027-07-08", D(2027, 10, 5)), ("vsk-2027-09-10", D(2027, 12, 6))]
    assert rows[0][2] == "VSK nóv–des 2026"
    assert rows[2][3] == "VAT return and payment, Mar–Apr 2027"


def test_saturday_before_whit_monday_moves_to_tuesday():
    assert deadlines.next_working_day(D(2027, 5, 15)) == D(2027, 5, 18)


def test_options():
    ehf = deadlines.build(2027)
    assert dates(ehf, "framtal") == [D(2027, 5, 31)]
    assert dates(ehf, "arsreikningur") == [D(2027, 8, 31)]
    assert dates(ehf, "upplysingar") == [D(2027, 1, 20)]
    assert not dates(ehf, "stad")
    sole = deadlines.build(2027, vat="annual", payroll=True, company_type="sole")
    assert dates(sole, "framtal") == [D(2027, 3, 15)]
    assert not dates(sole, "arsreikningur")
    assert dates(sole, "vsk") == [D(2027, 2, 5)]
    assert len(dates(sole, "stad")) == 12
    assert not dates(deadlines.build(2027, vat="none"), "vsk")
    assert [r[1] for r in sole] == sorted(r[1] for r in sole)


def test_refuses_a_year_without_a_rules_file(monkeypatch, tmp_path):
    monkeypatch.setattr(deadlines, "RULES_DIR", str(tmp_path))
    with pytest.raises(SystemExit) as error:
        deadlines.main(["--year", "2031"])
    assert "2031" in str(error.value)


def test_ics_file(tmp_path, capsys):
    path = tmp_path / "dagatal.ics"
    deadlines.main(["--payroll", "--ics", str(path)])
    assert "2027-05-18" in capsys.readouterr().out
    raw = path.read_bytes()
    assert raw.endswith(b"END:VCALENDAR\r\n")
    assert b"\n" not in raw.replace(b"\r\n", b"")
    physical = raw.split(b"\r\n")
    assert max(map(len, physical)) <= 75
    for line in physical:
        line.decode("utf-8")  # a fold must not split a character
    text = raw.decode("utf-8").replace("\r\n ", "")
    uids = re.findall(r"UID:(.+)\r\n", text)
    assert len(uids) == len(set(uids)) == 21
    assert text.count("TRIGGER:-P7D") == text.count("BEGIN:VALARM") == 21
    assert "DTSTART;VALUE=DATE:20270831\r\nDTEND;VALUE=DATE:20270901" in text
    assert "SUMMARY:Ársreikningur 2026: viku eftir aðalfund\\, lokafrestur lítilla félaga" in text


def test_uids_are_stable():
    uids = [re.findall(r"UID:.+", deadlines.to_ics(deadlines.build(2027), stamp=s))
            for s in ("20270101T000000Z", "20270202T000000Z")]
    assert uids[0] == uids[1]
