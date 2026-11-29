"""Servicio de aplicación para registro y validación contractual de operaciones FX Forward.

Orquesta las reglas BR-01..BR-07, cuantización monetaria en Decimal (ADR-0003) y
control de unicidad vía TradeRepository sin acoplarse a Streamlit ni a JsonRepository.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import date, datetime
from decimal import Decimal

from fxqa.domain.models import (
    DuplicateTradeError,
    ExecutionStatus,
    ForwardSide,
    FXForwardTrade,
    InvalidDecimalInputError,
    InvalidTradeError,
)
from fxqa.domain.ports import TradeRepository
from fxqa.domain.rules import (
    MAX_TRADE_ID_LENGTH,
    SUPPORTED_CURRENCIES,
    parse_decimal_input,
    quantize_monetary,
    validate_trade,
)


@dataclass(frozen=True)
class TradeRegistrationResult:
    """Resultado estructurado e inmutable de un intento de registro FX Forward."""

    is_valid: bool
    status: ExecutionStatus
    rule_code: str
    explanation: str
    trade: FXForwardTrade | None = None


def _invalid_result(rule_code: str, explanation: str) -> TradeRegistrationResult:
    return TradeRegistrationResult(
        is_valid=False,
        status=ExecutionStatus.INVALID,
        rule_code=rule_code,
        explanation=explanation,
        trade=None,
    )


def _parse_plain_date(value: date | str, field_name: str) -> date:
    """Parsea un date (no datetime) o texto ISO estricto YYYY-MM-DD."""
    if isinstance(value, datetime):
        raise TypeError(
            f"El campo '{field_name}' debe ser datetime.date (YYYY-MM-DD), no datetime."
        )
    if isinstance(value, date):
        return value
    if not isinstance(value, str):
        raise TypeError(
            f"El campo '{field_name}' debe ser una fecha ISO YYYY-MM-DD o datetime.date."
        )

    cleaned = value.strip()
    if len(cleaned) != 10 or cleaned[4] != "-" or cleaned[7] != "-":
        raise ValueError(
            f"El campo '{field_name}' debe usar el formato ISO estricto YYYY-MM-DD "
            f"(recibido: {value!r})."
        )
    try:
        return date.fromisoformat(cleaned)
    except ValueError as exc:
        raise ValueError(
            f"El campo '{field_name}' no es una fecha calendario válida: {value!r}."
        ) from exc


def _parse_side(value: ForwardSide | str) -> ForwardSide:
    """Parsea la dirección contractual BUY_BASE o SELL_BASE."""
    if isinstance(value, ForwardSide):
        return value
    if isinstance(value, str):
        try:
            return ForwardSide(value)
        except ValueError as exc:
            raise ValueError(
                f"side inválido ({value!r}); valores permitidos: BUY_BASE, SELL_BASE."
            ) from exc
    raise TypeError(
        f"side inválido ({value!r}); valores permitidos: BUY_BASE, SELL_BASE."
    )


def _validate_raw_id_and_currencies(
    trade_id: str,
    base_currency: str,
    quote_currency: str,
) -> TradeRegistrationResult | None:
    """Valida BR-01 (formato/longitud), BR-02 y BR-03 en orden determinista."""
    if not isinstance(trade_id, str):
        return _invalid_result(
            "BR-01", "trade_id es obligatorio y debe ser una cadena de texto."
        )
    stripped_id = trade_id.strip()
    if not stripped_id:
        return _invalid_result(
            "BR-01", "trade_id no puede estar vacío ni contener solo espacios."
        )
    if trade_id != stripped_id:
        return _invalid_result(
            "BR-01", "trade_id no puede contener espacios iniciales ni finales."
        )
    if len(trade_id) > MAX_TRADE_ID_LENGTH:
        return _invalid_result(
            "BR-01",
            f"trade_id supera el máximo de {MAX_TRADE_ID_LENGTH} caracteres "
            f"(longitud: {len(trade_id)}).",
        )

    if not isinstance(base_currency, str) or not isinstance(quote_currency, str):
        return _invalid_result(
            "BR-03",
            "base_currency y quote_currency deben ser códigos de divisa válidos.",
        )
    if base_currency == quote_currency:
        return _invalid_result(
            "BR-02",
            f"base_currency y quote_currency no pueden ser iguales ({base_currency}).",
        )
    invalid_ccys = [
        ccy
        for ccy in (base_currency, quote_currency)
        if ccy not in SUPPORTED_CURRENCIES
    ]
    if invalid_ccys:
        supported_list = ", ".join(sorted(SUPPORTED_CURRENCIES))
        return _invalid_result(
            "BR-03",
            f"Moneda(s) fuera del catálogo MVP: {', '.join(invalid_ccys)}. "
            f"Soportadas: {supported_list}.",
        )
    return None


def _parse_raw_amounts(
    base_notional: str | Decimal,
    forward_rate: str | Decimal,
) -> tuple[Decimal, Decimal] | TradeRegistrationResult:
    """Valida BR-04 (cuantizado > 0), BR-05 (exacto > 0) y cuantizabilidad de cashflow."""
    try:
        parsed_notional = parse_decimal_input(base_notional, "base_notional")
        if parsed_notional <= Decimal(0):
            return _invalid_result(
                "BR-04",
                f"base_notional debe ser estrictamente mayor que cero "
                f"(recibido: {parsed_notional}).",
            )
        notional_q = quantize_monetary(parsed_notional, "base_notional")
    except InvalidDecimalInputError as exc:
        return _invalid_result("BR-04", exc.explanation)
    if notional_q <= Decimal(0):
        return _invalid_result(
            "BR-04",
            f"base_notional cuantizado a 2 decimales debe ser mayor que cero "
            f"(recibido: {parsed_notional}, cuantizado: {notional_q}).",
        )

    try:
        parsed_rate = parse_decimal_input(forward_rate, "forward_rate")
    except InvalidDecimalInputError as exc:
        return _invalid_result("BR-05", exc.explanation)
    if parsed_rate <= Decimal(0):
        return _invalid_result(
            "BR-05",
            f"forward_rate debe ser estrictamente mayor que cero "
            f"(recibido: {parsed_rate}).",
        )

    try:
        quantize_monetary(notional_q * parsed_rate, "expected_quote_amount")
    except InvalidDecimalInputError as exc:
        return _invalid_result("BR-05", exc.explanation)

    return (notional_q, parsed_rate)


def _parse_raw_dates_and_side(
    trade_date: date | str,
    settlement_date: date | str,
    side: ForwardSide | str,
) -> tuple[date, date, ForwardSide] | TradeRegistrationResult:
    """Valida BR-06 (fechas ISO con settlement > trade) y BR-07 (side válido)."""
    try:
        parsed_trade_date = _parse_plain_date(trade_date, "trade_date")
        parsed_settlement_date = _parse_plain_date(settlement_date, "settlement_date")
    except (TypeError, ValueError) as exc:
        return _invalid_result("BR-06", str(exc))
    if parsed_settlement_date <= parsed_trade_date:
        return _invalid_result(
            "BR-06",
            f"settlement_date ({parsed_settlement_date.isoformat()}) debe ser "
            f"estrictamente posterior a trade_date ({parsed_trade_date.isoformat()}).",
        )

    try:
        parsed_side = _parse_side(side)
    except (TypeError, ValueError) as exc:
        return _invalid_result("BR-07", str(exc))

    return (parsed_trade_date, parsed_settlement_date, parsed_side)


class ValidationService:
    """Caso de uso de registro contractual y consulta de operaciones FX Forward."""

    def __init__(self, trade_repo: TradeRepository) -> None:
        self._trade_repo = trade_repo

    def register_trade(self, trade: FXForwardTrade) -> TradeRegistrationResult:
        """Valida BR-01..BR-07 en precedencia determinista, cuantiza y persiste."""
        validation = validate_trade(trade)
        if not validation.is_valid and validation.rule_code in {
            "BR-01",
            "BR-02",
            "BR-03",
            "BR-04",
        }:
            return _invalid_result(validation.rule_code, validation.explanation)

        try:
            notional_q = quantize_monetary(trade.base_notional, "base_notional")
        except InvalidDecimalInputError as exc:
            return _invalid_result("BR-04", exc.explanation)

        if notional_q <= Decimal(0):
            return _invalid_result(
                "BR-04",
                f"base_notional cuantizado a 2 decimales debe ser mayor que cero "
                f"(recibido: {trade.base_notional}, cuantizado: {notional_q}).",
            )

        if not validation.is_valid:
            return _invalid_result(validation.rule_code, validation.explanation)

        try:
            quantize_monetary(notional_q * trade.forward_rate, "expected_quote_amount")
        except InvalidDecimalInputError as exc:
            return _invalid_result("BR-05", exc.explanation)

        normalized_trade = replace(trade, base_notional=notional_q)

        if self._trade_repo.exists_trade_id(normalized_trade.trade_id):
            return _invalid_result(
                "BR-01",
                f"Ya existe una operación registrada con trade_id="
                f"{normalized_trade.trade_id!r} (BR-01).",
            )

        try:
            stored = self._trade_repo.save_trade(normalized_trade)
        except DuplicateTradeError as exc:
            return _invalid_result("BR-01", str(exc))
        except InvalidTradeError as exc:
            return _invalid_result(exc.rule_code or "BR-01", exc.explanation)

        return TradeRegistrationResult(
            is_valid=True,
            status=ExecutionStatus.PASS,
            rule_code="OK",
            explanation=(
                f"Operación {stored.trade_id} ({stored.base_currency}/{stored.quote_currency}) "
                f"registrada correctamente."
            ),
            trade=stored,
        )

    def register_trade_from_raw(
        self,
        *,
        trade_id: str,
        base_currency: str,
        quote_currency: str,
        base_notional: str | Decimal,
        forward_rate: str | Decimal,
        trade_date: date | str,
        settlement_date: date | str,
        side: ForwardSide | str,
    ) -> TradeRegistrationResult:
        """Parsea y valida entradas crudas en orden estricto BR-01..BR-07 → unicidad."""
        header_err = _validate_raw_id_and_currencies(
            trade_id, base_currency, quote_currency
        )
        if header_err is not None:
            return header_err

        amounts_res = _parse_raw_amounts(base_notional, forward_rate)
        if isinstance(amounts_res, TradeRegistrationResult):
            return amounts_res
        notional_q, parsed_rate = amounts_res

        meta_res = _parse_raw_dates_and_side(trade_date, settlement_date, side)
        if isinstance(meta_res, TradeRegistrationResult):
            return meta_res
        parsed_trade_date, parsed_settlement_date, parsed_side = meta_res

        trade = FXForwardTrade(
            trade_id=trade_id,
            base_currency=base_currency,
            quote_currency=quote_currency,
            base_notional=notional_q,
            forward_rate=parsed_rate,
            trade_date=parsed_trade_date,
            settlement_date=parsed_settlement_date,
            side=parsed_side,
        )
        return self.register_trade(trade)

    def list_trades(self) -> list[FXForwardTrade]:
        """Retorna todas las operaciones FX Forward registradas."""
        return self._trade_repo.list_trades()

    def get_trade(self, trade_id: str) -> FXForwardTrade | None:
        """Busca una operación FX Forward por trade_id; retorna None si no existe."""
        return self._trade_repo.get_trade(trade_id)
