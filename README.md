# mt940-py

Biblioteka i narzędzie do walidacji oraz konwersji wyciągów bankowych do formatu MT940 (wariant polski ZBP).

## Główne funkcjonalności
- **Walidacja**: Sprawdzanie spójności logicznej plików MT940 (sumy kontrolne sald i transakcji).
- **Konwersja**: Tworzenie plików MT940 z wyciągów CSV (obecnie wspiera mBank).
- **Eksport**: Konwersja MT940 do czytelnego formatu CSV.
- **Interfejsy**: Biblioteka Python, CLI oraz nowoczesne GUI (CustomTkinter).

## Instalacja
```bash
pip install mt940-py          # biblioteka i CLI
pip install "mt940-py[gui]"   # dodatkowo interfejs graficzny (CustomTkinter)
```

## Użycie CLI
```bash
mt940-val gui        # Uruchomienie interfejsu graficznego
mt940-val validate   # Walidacja pliku
mt940-val convert    # Konwersja CSV -> MT940
mt940-val export     # Eksport MT940 -> CSV
```

## Kodowanie i format
- CSV: UTF-8 lub cp1250. MT940: UTF-8 (z BOM lub bez), cp1250 lub cp852 (rozpoznawane automatycznie).
- Wygenerowany MT940: UTF-8 z BOM, końce linii CRLF.
- Waluta pochodzi z kwot w CSV (np. `100,00 EUR`); bez oznaczenia przyjmowane jest PLN.
- Walidator wymaga zgodności sald co do grosza.

## Rozwój
Projekt używa `black`, `ruff` i `pytest` do zapewnienia wysokiej jakości kodu.
```bash
pip install -e ".[dev]"
ruff check .
pytest
```
