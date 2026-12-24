import pytest

from common import mask_text, parse_amount, parse_date


@pytest.mark.parametrize("text,decimal,expected", [
    ("-1.234,50", ",", -1234.5), ("1000", ",", 1000), (",00", ",", 0), ("-,50", ",", -0.5),
    ("-1,234.50", ".", -1234.5), (".75", ".", 0.75), ("", ",", None), ("-", ",", None),
])
def test_amounts(text, decimal, expected):
    assert parse_amount(text, decimal) == expected


@pytest.mark.parametrize("text", ["1000.50", "1.00", ",", "+", "1,2,3", "abc", "12.34,00"])
def test_ambiguous_amounts_are_refused(text):
    with pytest.raises(ValueError):
        parse_amount(text, ",")


def test_dates():
    assert parse_date("5.1.2026") == "2026-01-05"
    assert parse_date("2026-01-05T00:00:00", "YYYY-MM-DD") == "2026-01-05"
    for bad in ("2026-01-05", "31.02.2026"):
        with pytest.raises(ValueError):
            parse_date(bad)


def test_masking():
    masked = mask_text("kt 000000-0000, 9999-26-123456, nafn@example.invalid")
    assert masked == "kt ******-****, ****-**-**3456, [netfang]"


@pytest.mark.parametrize("sep", ["", " ", "-", "\u00a0", "\u2011", "\u2013"])
def test_masking_accepts_every_separator(sep):
    # Published examples and invented numbers only
    assert mask_text("kt " + sep.join(["000000", "0000"])) == "kt ******-****"
    assert mask_text("x " + sep.join(["9999", "26", "123456"]) + " y") == "x ****-**-**3456 y"
    assert mask_text(sep.join(["4242"] * 4)) == "**** 4242"
    assert mask_text(sep.join(["3782", "822463", "10005"])) == "**** 0005"
    assert mask_text(sep.join(["IS14", "0159", "2600", "7654", "5510", "7303", "39"])) == "IS** **** 0339"
    foreign = sep.join(["DE89", "3704", "0044", "0532", "0130", "00"])
    assert mask_text(f"greitt á {foreign} fyrir vinnu") == "greitt á DE** **** 3000 fyrir vinnu"


def test_masking_leaves_ordinary_text_alone():
    text = "2026-05-01 1.234.567,89 kr. AB12 CDEF GHIJ KLMN, F-0012, 20260501"
    assert mask_text(text) == text
