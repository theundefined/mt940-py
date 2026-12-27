"""Odczyt i zapis plików wyciągów (kodowania i końce linii)."""

import re

_PL_LOWER = "ąćęłńóśźż"
_PL_UPPER = _PL_LOWER.upper()


def _garbage_score(text: str) -> int:
    """Liczy znaki wskazujące na źle dobrane kodowanie (im mniej, tym lepiej)."""
    foreign = sum(1 for c in text if not c.isascii() and c not in _PL_LOWER + _PL_UPPER)
    # Wielka litera tuż po małej (np. "sĄ") to typowy ślad pliku cp852 czytanego jako cp1250.
    misplaced = len(re.findall(f"(?<=[a-z{_PL_LOWER}])[{_PL_UPPER}]", text))
    return foreign + misplaced


def decode_mt940(data: bytes) -> str:
    """Dekoduje MT940: UTF-8 (z BOM lub bez), a w przeciwnym razie cp1250 lub cp852."""
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        candidates = [data.decode(encoding, errors="replace") for encoding in ("cp1250", "cp852")]
        return min(candidates, key=_garbage_score)


def read_mt940(path: str) -> str:
    with open(path, "rb") as f:
        return decode_mt940(f.read())


def read_csv(path: str) -> str:
    """Wczytuje CSV z banku: UTF-8 lub (domyślnie w mBank) cp1250."""
    with open(path, "rb") as f:
        data = f.read()
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1250", errors="replace")


def split_statements(content: str) -> list[str]:
    """Dzieli zawartość pliku na wyciągi (bloki zaczynające się od :20:)."""
    chunks = re.split(r"(?m)^(?=:20:)", content)
    return [chunk for chunk in chunks if re.search(r"(?m)^:6[012][FM]?:", chunk)]


def write_text(path: str, content: str, encoding: str) -> None:
    """Zapisuje tekst bez translacji końców linii (CRLF nie zmienia się w CRCRLF na Windows)."""
    with open(path, "w", encoding=encoding, newline="") as f:
        f.write(content)
