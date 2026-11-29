"""Pruebas unitarias para CashflowCalculator y calculate_cashflow (Fase 1)."""

from __future__ import annotations

import time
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
    validate_trade,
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
    "fase-1-dominio-y-persistencia:2.5",
    "fase-1-dominio-y-persistencia:3.1",
    "fase-1-dominio-y-persistencia:NFR-1",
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
        # 1.00 * 0.005 = 0.005 -> 0.01 (ROUND_HALF_UP; ROUND_HALF_EVEN daría 0.00)
        (Decimal("1.00"), Decimal("0.005"), Decimal("0.01")),
        # 1.00 * 0.025 = 0.025 -> 0.03 (ROUND_HALF_UP; ROUND_HALF_EVEN daría 0.02)
        (Decimal("1.00"), Decimal("0.025"), Decimal("0.03")),
        # 1.00 * 0.015 = 0.015 -> 0.02
        (Decimal("1.00"), Decimal("0.015"), Decimal("0.02")),
        # 1.00 * 0.024 = 0.024 -> 0.02
        (Decimal("1.00"), Decimal("0.024"), Decimal("0.02")),
    ],
)
@pytest.mark.req(
    "fase-1-dominio-y-persistencia:3.1", "fase-1-dominio-y-persistencia:NFR-1"
)
def test_calculate_cashflow_applies_round_half_up_on_half_cent_ties(
    notional: Decimal,
    rate: Decimal,
    expected: Decimal,
) -> None:
    """Verifica explícitamente ROUND_HALF_UP (y no ROUND_HALF_EVEN) en empates .005."""
    result = calculate_cashflow(
        _sample_trade(base_notional=notional, forward_rate=rate)
    )

    assert result.expected_quote_amount == expected
    assert str(result.expected_quote_amount) == str(expected)


@pytest.mark.parametrize(
    ("notional", "rate", "expected"),
    [
        (Decimal("100000.00"), Decimal("1.1025"), Decimal("110250.00")),
        (Decimal("100000.00"), Decimal("1.102555"), Decimal("110255.50")),
        (Decimal("100.00"), Decimal("1.00005"), Decimal("100.01")),
        (Decimal("500000.00"), Decimal("0.912345"), Decimal("456172.50")),
    ],
)
@pytest.mark.req(
    "fase-1-dominio-y-persistencia:3.2", "fase-1-dominio-y-persistencia:NFR-1"
)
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


@pytest.mark.parametrize(
    ("base_ccy", "quote_ccy", "notional", "rate", "expected"),
    [
        ("EUR", "USD", Decimal("100000.00"), Decimal("1.1000"), Decimal("110000.00")),
        ("GBP", "USD", Decimal("50000.00"), Decimal("1.2650"), Decimal("63250.00")),
        ("USD", "CHF", Decimal("75000.00"), Decimal("0.8842"), Decimal("66315.00")),
        ("CHF", "CAD", Decimal("20000.00"), Decimal("1.5432"), Decimal("30864.00")),
    ],
)
@pytest.mark.req(
    "fase-1-dominio-y-persistencia:3.3", "fase-1-dominio-y-persistencia:NFR-1"
)
def test_calculate_cashflow_buy_base_receives_base_and_pays_quote(
    base_ccy: str,
    quote_ccy: str,
    notional: Decimal,
    rate: Decimal,
    expected: Decimal,
) -> None:
    """Verifica patas BUY_BASE para EUR/USD y múltiples pares del catálogo MVP."""
    trade = _sample_trade(
        base_currency=base_ccy,
        quote_currency=quote_ccy,
        base_notional=notional,
        forward_rate=rate,
        side=ForwardSide.BUY_BASE,
    )

    result = calculate_cashflow(trade)

    assert result.expected_quote_amount == expected
    assert result.receive_currency == base_ccy
    assert result.receive_amount == notional
    assert result.pay_currency == quote_ccy
    assert result.pay_amount == expected


@pytest.mark.parametrize(
    ("base_ccy", "quote_ccy", "notional", "rate", "expected"),
    [
        ("EUR", "USD", Decimal("100000.00"), Decimal("1.1000"), Decimal("110000.00")),
        ("GBP", "USD", Decimal("50000.00"), Decimal("1.2650"), Decimal("63250.00")),
        ("CAD", "EUR", Decimal("40000.00"), Decimal("0.6815"), Decimal("27260.00")),
    ],
)
@pytest.mark.req(
    "fase-1-dominio-y-persistencia:3.4", "fase-1-dominio-y-persistencia:NFR-1"
)
def test_calculate_cashflow_sell_base_pays_base_and_receives_quote(
    base_ccy: str,
    quote_ccy: str,
    notional: Decimal,
    rate: Decimal,
    expected: Decimal,
) -> None:
    """Verifica patas SELL_BASE para EUR/USD y múltiples pares del catálogo MVP."""
    trade = _sample_trade(
        base_currency=base_ccy,
        quote_currency=quote_ccy,
        base_notional=notional,
        forward_rate=rate,
        side=ForwardSide.SELL_BASE,
    )

    result = calculate_cashflow(trade)

    assert result.expected_quote_amount == expected
    assert result.pay_currency == base_ccy
    assert result.pay_amount == notional
    assert result.receive_currency == quote_ccy
    assert result.receive_amount == expected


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
@pytest.mark.req(
    "fase-1-dominio-y-persistencia:3.5", "fase-1-dominio-y-persistencia:NFR-1"
)
def test_calculate_cashflow_rejects_float_bool_and_non_finite_decimals(
    overrides: dict[str, Any],
) -> None:
    """Verifica rechazo explícito con InvalidDecimalInputError ante float/bool/NaN/Inf."""
    trade = _sample_trade(**overrides)

    with pytest.raises(InvalidDecimalInputError):
        calculate_cashflow(trade)


@pytest.mark.parametrize(
    ("overrides", "expected_code"),
    [
        ({"trade_id": ""}, "BR-01"),
        ({"base_currency": "EUR", "quote_currency": "EUR"}, "BR-02"),
        ({"quote_currency": "JPY"}, "BR-03"),
        ({"base_notional": Decimal(0)}, "BR-04"),
        ({"forward_rate": Decimal("-1.1000")}, "BR-05"),
        ({"settlement_date": date(2026, 11, 28)}, "BR-06"),
        ({"side": "BUY_BASE"}, "BR-07"),
    ],
)
@pytest.mark.req(
    "fase-1-dominio-y-persistencia:3.5", "fase-1-dominio-y-persistencia:NFR-1"
)
def test_calculate_cashflow_rejects_contractually_invalid_trade(
    overrides: dict[str, Any],
    expected_code: str,
) -> None:
    """Verifica que incumplir cualquiera de BR-01..BR-07 lance InvalidTradeError."""
    bad_trade = _sample_trade(**overrides)

    with pytest.raises(InvalidTradeError) as exc_info:
        calculate_cashflow(bad_trade)

    assert exc_info.value.rule_code == expected_code


@pytest.mark.req(
    "fase-1-dominio-y-persistencia:NFR-2", "fase-1-dominio-y-persistencia:NFR-1"
)
def test_validation_and_cashflow_calculation_latency_under_100ms() -> None:
    """Verifica NFR-2: validación contractual + cálculo de cashflow < 100 ms."""
    trade = _sample_trade(forward_rate=Decimal("1.102555"))
    calculator = CashflowCalculator()

    start = time.perf_counter()
    validation = validate_trade(trade)
    result = calculator.calculate(trade)
    elapsed_ms = (time.perf_counter() - start) * 1000.0

    assert validation.is_valid is True
    assert result.expected_quote_amount == Decimal("110255.50")
    assert elapsed_ms < 100.0, f"Latencia excedió 100 ms: {elapsed_ms:.3f} ms"
