"""Calculadora determinista de cashflow FX Forward en Decimal puro (ADR-0003).

Calcula Expected Quote Amount = quantize(quantize(base_notional) * forward_rate)
preservando la precisión exacta de forward_rate y determinando las patas BUY_BASE / SELL_BASE.
"""

from __future__ import annotations

from fxqa.domain.models import (
    CashflowResult,
    ForwardSide,
    FXForwardTrade,
    InvalidTradeError,
)
from fxqa.domain.rules import (
    quantize_monetary,
    require_finite_decimal,
    validate_trade,
)


class CashflowCalculator:
    """Motor determinista de cálculo de cashflows simplificados para FX Forward."""

    def calculate(self, trade: FXForwardTrade) -> CashflowResult:
        """Calcula el importe contractual esperado y las dos patas sin mutar trade."""
        # Rechaza float, bool, NaN e Infinity explícitamente antes de cualquier cálculo.
        notional = require_finite_decimal(trade.base_notional, "base_notional")
        rate = require_finite_decimal(trade.forward_rate, "forward_rate")

        validation = validate_trade(trade)
        if not validation.is_valid:
            raise InvalidTradeError(validation.rule_code, validation.explanation)

        notional_q = quantize_monetary(notional, "base_notional")
        expected_quote_amount = quantize_monetary(
            notional_q * rate, "expected_quote_amount"
        )

        if trade.side is ForwardSide.BUY_BASE:
            return CashflowResult(
                expected_quote_amount=expected_quote_amount,
                receive_currency=trade.base_currency,
                receive_amount=notional_q,
                pay_currency=trade.quote_currency,
                pay_amount=expected_quote_amount,
            )

        return CashflowResult(
            expected_quote_amount=expected_quote_amount,
            receive_currency=trade.quote_currency,
            receive_amount=expected_quote_amount,
            pay_currency=trade.base_currency,
            pay_amount=notional_q,
        )


_DEFAULT_CALCULATOR = CashflowCalculator()


def calculate_cashflow(trade: FXForwardTrade) -> CashflowResult:
    """Función de conveniencia que delega en CashflowCalculator."""
    return _DEFAULT_CALCULATOR.calculate(trade)
