"""Reglas contractuales (BR-01..BR-07) y validación estricta Decimal para FX Forward.

Este módulo depende exclusivamente de la biblioteca estándar de Python y fxqa.domain.models.
Prohíbe el uso de float en toda entrada o cálculo monetario (ADR-0003).
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from fxqa.domain.models import (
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

    try:
        parsed = Decimal(cleaned)
    except InvalidOperation as exc:
        raise InvalidDecimalInputError(
            f"El campo '{field_name}' no es un número decimal válido: {raw!r}."
        ) from exc

    return require_finite_decimal(parsed, field_name)


def quantize_monetary(amount: Decimal, field_name: str = "amount") -> Decimal:
    """Cuantiza un importe monetario Decimal a 2 decimales (0.01) con ROUND_HALF_UP."""
    valid = require_finite_decimal(amount, field_name)
    return valid.quantize(MONETARY_QUANT, rounding=ROUND_HALF_UP)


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
