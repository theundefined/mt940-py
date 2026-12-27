import re
from decimal import Decimal
from typing import Dict, Any
import mt940  # type: ignore

from mt940_py.files import read_mt940, split_statements

class MT940Validator:
    """Walidator plików MT940 z uwzględnieniem polskich rozszerzeń ZBP."""

    def __init__(self) -> None:
        pass

    def parse_field_86(self, raw_details: str) -> Dict[str, str]:
        if not raw_details:
            return {}
        # Łamanie linii w :86: jest tylko techniczne i może wypaść w środku wartości.
        parts = re.split(r"~(\d{2})", raw_details.replace("\r", "").replace("\n", ""))
        parsed: Dict[str, str] = {}
        if len(parts) > 1:
            for i in range(1, len(parts), 2):
                tag = parts[i]
                value = parts[i + 1].strip() if i + 1 < len(parts) else ""
                if tag in parsed:
                    parsed[tag] += " " + value
                else:
                    parsed[tag] = value
        return parsed

    def get_amount_value(self, obj: Any) -> float:
        if obj is None:
            return 0.0
        if hasattr(obj, "amount") and hasattr(obj.amount, "amount"):
            return float(obj.amount.amount)
        if hasattr(obj, "amount"):
            return float(obj.amount)
        try:
            return float(obj)
        except Exception:
            return 0.0

    def signed_amount(self, transaction_data: Dict[str, Any]) -> Decimal:
        """Kwota transakcji ze znakiem; storno uznania (RC) pomniejsza saldo."""
        amount = self._decimal(transaction_data.get("amount"))
        if transaction_data.get("status") == "RC" and amount > 0:
            return -amount
        return amount

    def _decimal(self, obj: Any) -> Decimal:
        while obj is not None and hasattr(obj, "amount"):
            obj = obj.amount
        return Decimal("0") if obj is None else Decimal(str(obj))

    def _balance(self, data: Dict[str, Any], kind: str) -> Any:
        # :60F:/:62F:, :60M:/:62M: (wyciąg wieloczęściowy) oraz :60:/:62:
        for prefix in ("final_", "intermediate_", ""):
            balance = data.get(f"{prefix}{kind}_balance")
            if balance is not None:
                return balance
        return None

    def validate_file(self, file_path: str) -> Dict[str, Any]:
        results: Dict[str, Any] = {
            "is_valid": True,
            "errors": [],
            "statements_count": 0,
            "transactions_count": 0,
        }

        try:
            statements = [mt940.parse(chunk) for chunk in split_statements(read_mt940(file_path))]

            results["statements_count"] = len(statements)
            if not statements:
                results["is_valid"] = False
                results["errors"].append("Nie znaleziono wyciągu MT940 (brak sald i transakcji).")

            for statement in statements:
                opening = self._balance(statement.data, "opening")
                closing = self._balance(statement.data, "closing")

                initial_val = self._decimal(opening)
                expected_final = self._decimal(closing)

                actual_sum = initial_val

                for transaction in statement:
                    results["transactions_count"] += 1
                    actual_sum += self.signed_amount(transaction.data)

                    raw_86 = transaction.data.get("transaction_details", "")
                    self.parse_field_86(raw_86)

                if opening is None or closing is None:
                    results["is_valid"] = False
                    results["errors"].append("Brak salda początkowego (:60:) lub końcowego (:62:).")
                elif actual_sum != expected_final:
                    results["is_valid"] = False
                    results["errors"].append(
                        f"Błąd sumy kontrolnej: Saldo pocz. ({initial_val:.2f}) + transakcje = {actual_sum:.2f}, "
                        f"a saldo końcowe w pliku to {expected_final:.2f}"
                    )

        except Exception as e:
            results["is_valid"] = False
            results["errors"].append(f"Błąd krytyczny parsowania: {str(e)}")

        return results
