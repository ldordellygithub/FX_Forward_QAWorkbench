"""Pruebas unitarias para CashflowCalculator y calculate_cashflow (Fase 1)."""

from __future__ import annotations

from dataclasses import replace
from datetime import date
from decimal import Decimal
from typing import Any

import pytest

from fxqa.domain import (
    CashflowCalculator,
    ForwardSide,
    FXForwardTrade,
    InvalidDecimalInputError,
    InvalidTradeError,
    calculate_cashflow,
)


def _sample_trade(**overrides: Any) -> FXForwardTrade:
    base = FXForwardTrade(
        trade_id="FX-2026-0001",
        base_currency="EUR",
        quote_currency="USD",
        base_notional=Decimal("100000.00"),
        forward_rate=Decimal("1.1000"),
        trade_date=date(2026, 11, 28),
        settlement_date=date(2026, 12, 28),
        side=ForwardSide.BUY_BASE,
    )
    return replace(base, **overrides)


@pytest.mark.req(
    "fase-1-dominio-y-persistencia:2.5", "fase-1-dominio-y-persistencia:3.1"
)
def test_calculate_cashflow_uses_decimal_round_half_up_without_mutating_trade() -> None:
    """Verifica fórmula Decimal ROUND_HALF_UP y coherencia con nominal sub-centavo."""
    trade = _sample_trade(
        base_notional=Decimal("100000.005"),
        forward_rate=Decimal("2.0000"),
    )
    before = (trade.base_notional, trade.forward_rate)

    result = CashflowCalculator().calculate(trade)

    # 100000.005 -> 100000.01; 100000.01 * 2.0000 = 200000.02
    assert result.receive_amount == Decimal("100000.01")
    assert result.expected_quote_amount == Decimal("200000.02")
    assert str(result.expected_quote_amount) == "200000.02"
    assert (trade.base_notional, trade.forward_rate) == before
    assert str(trade.base_notional) == "100000.005"


@pytest.mark.parametrize(
    ("notional", "rate", "expected"),
    [
        (Decimal("100000.00"), Decimal("1.1025"), Decimal("110250.00")),
        (Decimal("100000.00"), Decimal("1.102555"), Decimal("110255.50")),
        (Decimal("100.00"), Decimal("1.00005"), Decimal("100.01")),
    ],
)
@pytest.mark.req("fase-1-dominio-y-persistencia:3.2")
def test_calculate_cashflow_preserves_exact_forward_rate_precision(
    notional: Decimal,
    rate: Decimal,
    expected: Decimal,
) -> None:
    """Verifica que forward_rate de 4 a 6 decimales nunca se trunca a 2 decimales."""
    trade = _sample_trade(base_notional=notional, forward_rate=rate)

    result = calculate_cashflow(trade)

    assert result.expected_quote_amount == expected
    assert str(result.expected_quote_amount) == str(expected)


@pytest.mark.req("fase-1-dominio-y-persistencia:3.3")
def test_calculate_cashflow_buy_base_receives_base_and_pays_quote() -> None:
    """Verifica patas BUY_BASE en el escenario de referencia EUR/USD."""
    trade = _sample_trade(side=ForwardSide.BUY_BASE)

    result = calculate_cashflow(trade)

    assert result.expected_quote_amount == Decimal("110000.00")
    assert result.receive_currency == "EUR"
    assert result.receive_amount == Decimal("100000.00")
    assert result.pay_currency == "USD"
    assert result.pay_amount == Decimal("110000.00")


@pytest.mark.req("fase-1-dominio-y-persistencia:3.4")
def test_calculate_cashflow_sell_base_pays_base_and_receives_quote() -> None:
    """Verifica patas SELL_BASE en el escenario EUR/USD."""
    trade = _sample_trade(side=ForwardSide.SELL_BASE)

    result = calculate_cashflow(trade)

    assert result.expected_quote_amount == Decimal("110000.00")
    assert result.pay_currency == "EUR"
    assert result.pay_amount == Decimal("100000.00")
    assert result.receive_currency == "USD"
    assert result.receive_amount == Decimal("110000.00")


@pytest.mark.parametrize(
    "overrides",
    [
        {"base_notional": 100000.0},
        {"forward_rate": 1.1},
        {"base_notional": True},
        {"forward_rate": False},
        {"base_notional": Decimal("NaN")},
        {"forward_rate": Decimal("Infinity")},
        {"base_notional": Decimal("-Infinity")},
    ],
)
@pytest.mark.req("fase-1-dominio-y-persistencia:3.5")
def test_calculate_cashflow_rejects_float_bool_and_non_finite_decimals(
    overrides: dict[str, Any],
) -> None:
    """Verifica rechazo explícito con InvalidDecimalInputError ante float/bool/NaN/Inf."""
    trade = _sample_trade(**overrides)

    with pytest.raises(InvalidDecimalInputError):
        calculate_cashflow(trade)


@pytest.mark.req("fase-1-dominio-y-persistencia:3.5")
def test_calculate_cashflow_rejects_contractually_invalid_trade() -> None:
    """Verifica que un trade que incumple BR-01..BR-07 lance InvalidTradeError."""
    bad_trade = _sample_trade(base_currency="EUR", quote_currency="EUR")

    with pytest.raises(InvalidTradeError) as exc_info:
        calculate_cashflow(bad_trade)

    assert exc_info.value.rule_code == "BR-02"
