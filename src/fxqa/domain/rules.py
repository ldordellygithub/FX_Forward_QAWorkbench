"""Reglas contractuales (BR-01..BR-10), comparación y severidad para FX Forward.

Este módulo depende exclusivamente de la biblioteca estándar de Python y fxqa.domain.models.
Prohíbe el uso de float en toda entrada o cálculo monetario (ADR-0003).
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from fxqa.domain.models import (
    ComparisonResult,
    DefectPriority,
    DefectSeverity,
    ExecutionStatus,
    ForwardSide,
    FXForwardTrade,
    InvalidDecimalInputError,
    ValidationResult,
)

SUPPORTED_CURRENCIES: frozenset[str] = frozenset({"EUR", "USD", "GBP", "CHF", "CAD"})
MONETARY_QUANT: Decimal = Decimal("0.01")
DEFAULT_TOLERANCE: Decimal = Decimal("0.01")
MAX_TRADE_ID_LENGTH: int = 64
MAX_DECIMAL_INPUT_LENGTH: int = 64
MAX_RAW_INPUT_LENGTH: int = 500
MAX_DESCRIPTION_LENGTH: int = 500
_MAX_ERROR_PREVIEW_LENGTH: int = 80

_CRITICAL_ABS_THRESHOLD: Decimal = Decimal("1000.00")
_HIGH_ABS_THRESHOLD: Decimal = Decimal("500.00")
_CRITICAL_PCT_THRESHOLD: Decimal = Decimal(5)
_HIGH_PCT_THRESHOLD: Decimal = Decimal(1)
_MEDIUM_PCT_THRESHOLD: Decimal = Decimal("0.1")


def require_finite_decimal(value: object, field_name: str) -> Decimal:
    """Valida que el valor sea un Decimal finito, rechazando float, bool, NaN e Infinity."""
    if isinstance(value, (bool, float)) or not isinstance(value, Decimal):
        raise InvalidDecimalInputError(
            f"El campo '{field_name}' debe ser Decimal finito "
            f"(se recibió {type(value).__name__})."
        )
    if not value.is_finite():
        raise InvalidDecimalInputError(
            f"El campo '{field_name}' debe ser un Decimal finito (no NaN ni Infinity)."
        )
    return value


def parse_decimal_input(raw: str | Decimal, field_name: str) -> Decimal:
    """Convierte texto o Decimal a un Decimal finito sin pasar jamás por float."""
    if isinstance(raw, Decimal):
        return require_finite_decimal(raw, field_name)
    if isinstance(raw, (bool, float)) or not isinstance(raw, str):
        raise InvalidDecimalInputError(
            f"El campo '{field_name}' requiere una cadena numérica o Decimal finito "
            f"(se recibió {type(raw).__name__})."
        )

    cleaned = raw.strip()
    if not cleaned:
        raise InvalidDecimalInputError(f"El campo '{field_name}' no puede estar vacío.")
    if len(cleaned) > MAX_DECIMAL_INPUT_LENGTH:
        raise InvalidDecimalInputError(
            f"El campo '{field_name}' supera el máximo de "
            f"{MAX_DECIMAL_INPUT_LENGTH} caracteres numéricos "
            f"(longitud: {len(cleaned)})."
        )

    try:
        parsed = Decimal(cleaned)
    except InvalidOperation as exc:
        preview = (
            raw[:_MAX_ERROR_PREVIEW_LENGTH] + "..."
            if len(raw) > _MAX_ERROR_PREVIEW_LENGTH
            else raw
        )
        raise InvalidDecimalInputError(
            f"El campo '{field_name}' no es un número decimal válido: {preview!r}."
        ) from exc

    return require_finite_decimal(parsed, field_name)


def quantize_monetary(amount: Decimal, field_name: str = "amount") -> Decimal:
    """Cuantiza un importe monetario Decimal a 2 decimales (0.01) con ROUND_HALF_UP."""
    valid = require_finite_decimal(amount, field_name)
    try:
        return valid.quantize(MONETARY_QUANT, rounding=ROUND_HALF_UP)
    except InvalidOperation as exc:
        text = str(valid)
        preview = (
            text[:_MAX_ERROR_PREVIEW_LENGTH] + "..."
            if len(text) > _MAX_ERROR_PREVIEW_LENGTH
            else text
        )
        raise InvalidDecimalInputError(
            f"El campo '{field_name}' excede la precisión decimal soportada "
            f"para cuantización monetaria: {preview}."
        ) from exc


def _is_plain_date(value: object) -> bool:
    """Comprueba que el valor sea datetime.date y no una subclase datetime."""
    return isinstance(value, date) and not isinstance(value, datetime)


def _invalid_trade_result(rule_code: str, explanation: str) -> ValidationResult:
    return ValidationResult(
        is_valid=False,
        status=ExecutionStatus.INVALID,
        rule_code=rule_code,
        explanation=explanation,
    )


def validate_trade(trade: FXForwardTrade) -> ValidationResult:
    """Evalúa las reglas contractuales BR-01..BR-07 en orden determinista sin mutar trade."""
    # BR-01: trade_id obligatorio, 1..64 caracteres y sin espacios iniciales ni finales
    if not isinstance(trade.trade_id, str):
        return _invalid_trade_result(
            "BR-01",
            "trade_id es obligatorio y debe ser una cadena de texto.",
        )
    stripped_id = trade.trade_id.strip()
    if not stripped_id:
        return _invalid_trade_result(
            "BR-01",
            "trade_id no puede estar vacío ni contener solo espacios.",
        )
    if trade.trade_id != stripped_id:
        return _invalid_trade_result(
            "BR-01",
            "trade_id no puede contener espacios iniciales ni finales.",
        )
    if len(trade.trade_id) > MAX_TRADE_ID_LENGTH:
        return _invalid_trade_result(
            "BR-01",
            f"trade_id supera el máximo de {MAX_TRADE_ID_LENGTH} caracteres "
            f"(longitud: {len(trade.trade_id)}).",
        )

    # BR-02: base_currency y quote_currency deben ser diferentes
    if not isinstance(trade.base_currency, str) or not isinstance(
        trade.quote_currency, str
    ):
        return _invalid_trade_result(
            "BR-03",
            "base_currency y quote_currency deben ser códigos de divisa válidos.",
        )
    if trade.base_currency == trade.quote_currency:
        return _invalid_trade_result(
            "BR-02",
            f"base_currency y quote_currency no pueden ser iguales ({trade.base_currency}).",
        )

    # BR-03: ambas monedas deben pertenecer al catálogo MVP
    invalid_currencies = [
        ccy
        for ccy in (trade.base_currency, trade.quote_currency)
        if ccy not in SUPPORTED_CURRENCIES
    ]
    if invalid_currencies:
        supported_list = ", ".join(sorted(SUPPORTED_CURRENCIES))
        return _invalid_trade_result(
            "BR-03",
            f"Moneda(s) fuera del catálogo MVP: {', '.join(invalid_currencies)}. "
            f"Soportadas: {supported_list}.",
        )

    # BR-04: base_notional Decimal finito y estrictamente > 0
    try:
        notional = require_finite_decimal(trade.base_notional, "base_notional")
    except InvalidDecimalInputError as exc:
        return _invalid_trade_result("BR-04", exc.explanation)
    if notional <= Decimal(0):
        return _invalid_trade_result(
            "BR-04",
            f"base_notional debe ser estrictamente mayor que cero (recibido: {notional}).",
        )

    # BR-05: forward_rate Decimal finito y estrictamente > 0
    try:
        rate = require_finite_decimal(trade.forward_rate, "forward_rate")
    except InvalidDecimalInputError as exc:
        return _invalid_trade_result("BR-05", exc.explanation)
    if rate <= Decimal(0):
        return _invalid_trade_result(
            "BR-05",
            f"forward_rate debe ser estrictamente mayor que cero (recibido: {rate}).",
        )

    # BR-06: settlement_date estrictamente posterior a trade_date
    if not _is_plain_date(trade.trade_date) or not _is_plain_date(
        trade.settlement_date
    ):
        return _invalid_trade_result(
            "BR-06",
            "trade_date y settlement_date deben ser fechas válidas (datetime.date).",
        )
    if trade.settlement_date <= trade.trade_date:
        return _invalid_trade_result(
            "BR-06",
            f"settlement_date ({trade.settlement_date.isoformat()}) debe ser "
            f"estrictamente posterior a trade_date ({trade.trade_date.isoformat()}).",
        )

    # BR-07: side debe pertenecer a {BUY_BASE, SELL_BASE}
    if not isinstance(trade.side, ForwardSide):
        return _invalid_trade_result(
            "BR-07",
            f"side inválido ({trade.side!r}); valores permitidos: BUY_BASE, SELL_BASE.",
        )

    return ValidationResult(
        is_valid=True,
        status=ExecutionStatus.PASS,
        rule_code="OK",
        explanation="Operación FX Forward válida según reglas contractuales BR-01..BR-07.",
    )


def _invalid_comparison_result(rule_code: str, explanation: str) -> ComparisonResult:
    return ComparisonResult(
        status=ExecutionStatus.INVALID,
        rule_code=rule_code,
        difference=None,
        explanation=explanation,
    )


def evaluate_cashflow_comparison(
    expected_quote_amount: Decimal,
    system_generated_quote_amount: Decimal,
    tolerance: Decimal = DEFAULT_TOLERANCE,
) -> ComparisonResult:
    """Evalúa BR-08..BR-10 comparando importe esperado vs generado con tolerancia Decimal."""
    try:
        expected = require_finite_decimal(
            expected_quote_amount, "expected_quote_amount"
        )
        if expected < Decimal(0):
            return _invalid_comparison_result(
                "BR-08",
                f"expected_quote_amount no puede ser negativo (recibido: {expected}).",
            )
        expected_q = quantize_monetary(expected, "expected_quote_amount")
    except InvalidDecimalInputError as exc:
        return _invalid_comparison_result("BR-08", exc.explanation)

    try:
        generated = require_finite_decimal(
            system_generated_quote_amount, "system_generated_quote_amount"
        )
        if generated < Decimal(0):
            return _invalid_comparison_result(
                "BR-08",
                f"system_generated_quote_amount no puede ser negativo (recibido: {generated}).",
            )
        generated_q = quantize_monetary(generated, "system_generated_quote_amount")
    except InvalidDecimalInputError as exc:
        return _invalid_comparison_result("BR-08", exc.explanation)

    try:
        tol = require_finite_decimal(tolerance, "tolerance")
        if tol < Decimal(0):
            return _invalid_comparison_result(
                "BR-09",
                f"tolerance debe ser mayor o igual a cero (recibido: {tol}).",
            )
        tolerance_q = quantize_monetary(tol, "tolerance")
    except InvalidDecimalInputError as exc:
        return _invalid_comparison_result("BR-09", exc.explanation)

    difference = quantize_monetary(abs(expected_q - generated_q), "difference")

    if difference <= tolerance_q:
        return ComparisonResult(
            status=ExecutionStatus.PASS,
            rule_code="OK",
            difference=difference,
            explanation=(
                f"Diferencia {difference} dentro de la tolerancia configurada ({tolerance_q})."
            ),
        )

    return ComparisonResult(
        status=ExecutionStatus.FAIL,
        rule_code="AMOUNT_MISMATCH",
        difference=difference,
        explanation=(
            f"Desviación detectada (AMOUNT_MISMATCH): esperado {expected_q}, "
            f"generado {generated_q}, diferencia {difference} supera tolerancia {tolerance_q}."
        ),
    )


def classify_defect_severity(
    expected_quote_amount: Decimal,
    difference: Decimal,
) -> tuple[DefectSeverity, DefectPriority]:
    """Clasifica determinísticamente severidad y prioridad según umbrales de ADR-0005."""
    expected = require_finite_decimal(expected_quote_amount, "expected_quote_amount")
    if expected < Decimal(0):
        raise InvalidDecimalInputError(
            f"expected_quote_amount no puede ser negativo (recibido: {expected})."
        )
    diff = require_finite_decimal(difference, "difference")

    expected_q = quantize_monetary(expected, "expected_quote_amount")
    diff_q = quantize_monetary(abs(diff), "difference")

    if expected_q == Decimal(0):
        if diff_q >= _CRITICAL_ABS_THRESHOLD:
            return (DefectSeverity.CRITICAL, DefectPriority.HIGH)
        if diff_q >= _HIGH_ABS_THRESHOLD:
            return (DefectSeverity.HIGH, DefectPriority.HIGH)
        if diff_q > Decimal(0):
            return (DefectSeverity.MEDIUM, DefectPriority.MEDIUM)
        return (DefectSeverity.LOW, DefectPriority.LOW)

    pct = (diff_q / expected_q) * Decimal(100)
    if pct >= _CRITICAL_PCT_THRESHOLD or diff_q >= _CRITICAL_ABS_THRESHOLD:
        return (DefectSeverity.CRITICAL, DefectPriority.HIGH)
    if pct >= _HIGH_PCT_THRESHOLD or diff_q >= _HIGH_ABS_THRESHOLD:
        return (DefectSeverity.HIGH, DefectPriority.HIGH)
    if pct >= _MEDIUM_PCT_THRESHOLD:
        return (DefectSeverity.MEDIUM, DefectPriority.MEDIUM)
    return (DefectSeverity.LOW, DefectPriority.LOW)
