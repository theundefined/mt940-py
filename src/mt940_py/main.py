import sys
import io

# Fix for libraries that expect sys.stdout/stderr to be present (like mt-940)
# especially when compiled with --noconsole
if sys.stdout is None:
    sys.stdout = io.StringIO()
if sys.stderr is None:
    sys.stderr = io.StringIO()

import argparse
from mt940_py.validator import MT940Validator
from mt940_py.converter import MT940Converter
from mt940_py.exporter import MT940ToCSVExporter
from mt940_py.files import read_csv, write_text

def _run_gui():
    try:
        from mt940_py.gui import main as run_gui
    except ImportError as e:
        print(f'ERROR: GUI niedostępne ({e}). Zainstaluj: pip install "mt940-py[gui]"')
        sys.exit(1)
    run_gui()


def main():
    parser = argparse.ArgumentParser(description="Narzędzie MT940: CLI & GUI.")
    subparsers = parser.add_subparsers(dest="command", help="Komenda do wykonania")

    # CLI commands
    subparsers.add_parser("validate", help="Waliduje plik MT940").add_argument("file")
    
    conv_parser = subparsers.add_parser("convert", help="Konwertuje CSV to MT940")
    conv_parser.add_argument("input")
    conv_parser.add_argument("output")

    exp_parser = subparsers.add_parser("export", help="Eksportuje MT940 to CSV")
    exp_parser.add_argument("input")
    exp_parser.add_argument("output")

    # GUI command
    subparsers.add_parser("gui", help="Uruchamia interfejs graficzny")

    args = parser.parse_args()

    if args.command == "gui":
        _run_gui()
    elif args.command == "validate":
        validator = MT940Validator()
        results = validator.validate_file(args.file)
        if results["is_valid"]:
            print(f"SUCCESS: {results['statements_count']} wyciągów, {results['transactions_count']} transakcji.")
        else:
            print("FAILURE: Błędy:")
            for err in results["errors"]:
                print(f" - {err}")
            sys.exit(1)
    elif args.command == "convert":
        try:
            mt940_res = MT940Converter().convert(read_csv(args.input))
            # Zapisujemy jako UTF-8 z BOM (utf-8-sig)
            write_text(args.output, mt940_res, "utf-8-sig")
            print(f"SUCCESS: {args.output}")
        except Exception as e:
            print(f"ERROR: {e}")
            sys.exit(1)
    elif args.command == "export":
        try:
            csv_res = MT940ToCSVExporter().export(args.input)
            write_text(args.output, csv_res, "utf-8")
            print(f"SUCCESS: {args.output}")
        except Exception as e:
            print(f"ERROR: {e}")
            sys.exit(1)
    else:
        # Default to GUI if no command
        _run_gui()

if __name__ == "__main__":
    main()
