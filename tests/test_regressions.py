"""Testy regresji na syntetycznych danych."""

import sys

import pytest

from mt940_py import main as cli
from mt940_py.converter import MT940Converter
from mt940_py.exporter import MT940ToCSVExporter
from mt940_py.validator import MT940Validator

HEADER = "#Data księgowania;#Opis operacji;#Tytuł;#Nadawca/Odbiorca;#Numer konta;#Kwota;"
TX = ":61:2601010101C50,00SD95X\r\n:86:T\r\n"


def make_csv(balance, *rows):
    return "\n".join(["#Numer rachunku;12345678901234567890123456;", f"#Saldo początkowe;{balance};", HEADER, *rows])


def statement(opening, closing, transactions=TX, kind="F"):
    return (
        f":20:MT940\r\n:25:/PL1\r\n:28C:1\r\n:60{kind}:C260101PLN{opening}\r\n"
        f"{transactions}:62{kind}:C260101PLN{closing}\r\n"
    )


def save(tmp_path, content, encoding="utf-8"):
    path = tmp_path / "wyciag.sta"
    path.write_bytes(content.encode(encoding))
    return str(path)


def validate(tmp_path, content):
    return MT940Validator().validate_file(save(tmp_path, content))


def test_zero_closing_balance_is_not_negative():
    result = MT940Converter().convert(
        make_csv("0,30 PLN", "2026-01-10;O;T;N;;-0,10 PLN;", "2026-01-10;O;T;N;;-0,20 PLN;")
    )
    assert ":62F:C260110PLN0,00" in result


@pytest.mark.parametrize("balance", ["100,00 EUR", "100,00"])
def test_currency_taken_from_amounts(balance):
    result = MT940Converter().convert(make_csv(balance, "2026-01-10;O;T;N;;-1,00 EUR;"))
    assert ":60F:C260110EUR100,00" in result
    assert ":62F:C260110EUR99,00" in result


def test_balance_dates_for_newest_first_csv():
    result = MT940Converter().convert(make_csv("100,00", "2026-01-20;O;T;N;;-1,00;", "2026-01-10;O;T;N;;-1,00;"))
    assert ":60F:C260110PLN" in result
    assert ":62F:C260120PLN" in result


@pytest.mark.parametrize("title_length", range(40, 70))
def test_field_86_wrapping_keeps_tags_and_values(tmp_path, title_length):
    title = ("Zapłata za fakturę " * 5)[:title_length].strip()
    result = MT940Converter().convert(make_csv("100,00", f"2026-01-10;O;{title};KONTRAHENT SP;;-1,00;"))
    assert all(len(line) <= 65 for line in result.split("\r\n") if line.startswith("~"))

    row = MT940ToCSVExporter().export(save(tmp_path, result, "utf-8-sig")).splitlines()[1].split(";")
    assert row[4] == "KONTRAHENT SP"
    # Tytuł dzielony jest na podpola po 27 znaków, łączone w eksporcie spacją.
    assert row[6].replace(" ", "") == title.replace(" ", "")


@pytest.mark.parametrize("tag", [":20:", ":61:", ":62:"])
@pytest.mark.parametrize("padding", range(30, 60))
def test_field_86_wrapping_does_not_create_fake_tags(tmp_path, tag, padding):
    result = MT940Converter().convert(
        make_csv("100,00", f"2026-01-10;O;{'x' * padding} godz 12{tag}33 zakup;SKLEP;;-1,00;")
    )
    path = save(tmp_path, result, "utf-8-sig")
    assert MT940Validator().validate_file(path)["is_valid"]
    assert MT940ToCSVExporter().export(path).splitlines()[1].split(";")[4] == "SKLEP"


@pytest.mark.parametrize("balance", ["1 000,50 PLN;", "1 000,50 PLN"])
def test_opening_balance_in_the_line_below_its_label(balance):
    content = make_csv("X", "2026-01-10;O;T;N;;-1,00;").replace("#Saldo początkowe;X;", f"#Saldo początkowe;\n{balance}")
    assert ":60F:C260110PLN1000,50" in MT940Converter().convert(content)


@pytest.mark.parametrize("encoding", ["utf-8", "utf-8-sig", "cp1250", "cp852"])
def test_export_reads_polish_characters(tmp_path, encoding):
    details = ":86:~20Są zażółć gęś~32Łukasz Śliwa\r\n"
    content = statement("100,00", "150,00", ":61:2601010101C50,00SD95X\r\n" + details)
    output = MT940ToCSVExporter().export(save(tmp_path, content, encoding))
    assert "Są zażółć gęś" in output
    assert "Łukasz Śliwa" in output


def test_one_grosz_difference_is_an_error(tmp_path):
    assert validate(tmp_path, statement("100,00", "150,01"))["is_valid"] is False


@pytest.mark.parametrize("content", ["hello world\n", ":20:X\r\n:25:/PL1\r\n" + TX, ""])
def test_file_without_balances_is_invalid(tmp_path, content):
    assert validate(tmp_path, content)["is_valid"] is False


def test_missing_file_is_invalid(tmp_path):
    assert MT940Validator().validate_file(str(tmp_path / "nie-ma.sta"))["is_valid"] is False


def test_each_statement_is_checked_separately(tmp_path):
    good = validate(tmp_path, statement("100,00", "150,00") + statement("150,00", "200,00"))
    assert good["is_valid"] is True, good["errors"]
    assert good["statements_count"] == 2
    bad = validate(tmp_path, statement("100,00", "999,00") + statement("999,00", "1049,00"))
    assert bad["is_valid"] is False


def test_intermediate_balances(tmp_path):
    result = validate(tmp_path, statement("100,00", "150,00", kind="M"))
    assert result["is_valid"] is True, result["errors"]


@pytest.mark.parametrize("mark, closing", [("RC", "50,00"), ("RD", "150,00")])
def test_reversal_marks(tmp_path, mark, closing):
    result = validate(tmp_path, statement("100,00", closing, TX.replace("C50", f"{mark}50")))
    assert result["is_valid"] is True, result["errors"]


@pytest.mark.parametrize("command", ["convert", "export"])
def test_cli_writes_without_newline_translation(tmp_path, monkeypatch, command):
    source = tmp_path / "in"
    if command == "convert":
        source.write_bytes(make_csv("100,00", "2026-01-10;O;T;N;;-1,00;").encode("cp1250"))
    else:
        source.write_bytes(statement("100,00", "150,00").encode())
    newlines = []
    real_open = open

    def spy(file, mode="r", *args, **kwargs):
        if "w" in mode:
            newlines.append(kwargs.get("newline"))
        return real_open(file, mode, *args, **kwargs)

    monkeypatch.setattr("builtins.open", spy)
    monkeypatch.setattr(sys, "argv", ["mt940-val", command, str(source), str(tmp_path / "out")])
    cli.main()
    assert newlines == [""]


def test_cli_converts_utf8_csv(tmp_path, monkeypatch):
    source = tmp_path / "in.csv"
    source.write_bytes(make_csv("100,00", "2026-01-10;O;Zażółć;N;;-1,00;").encode("utf-8"))
    target = tmp_path / "out.sta"
    monkeypatch.setattr(sys, "argv", ["mt940-val", "convert", str(source), str(target)])
    cli.main()
    assert "~20Zażółć" in target.read_text(encoding="utf-8-sig")


def test_gui_without_customtkinter_prints_hint(monkeypatch, capsys):
    monkeypatch.setitem(sys.modules, "customtkinter", None)
    monkeypatch.delitem(sys.modules, "mt940_py.gui", raising=False)
    monkeypatch.setattr(sys, "argv", ["mt940-val", "gui"])
    with pytest.raises(SystemExit):
        cli.main()
    assert 'pip install "mt940-py[gui]"' in capsys.readouterr().out
