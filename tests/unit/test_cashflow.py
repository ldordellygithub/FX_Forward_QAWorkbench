"""Pruebas unitarias para CashflowCalculator y calculate_cashflow (Fase 1)."""

from __future__ import annotations

import random
import time
from dataclasses import replace
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

import pytest

from fxqa.domain import (
    SUPPORTED_CURRENCIES,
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


_MVP_ORDERED_CURRENCY_PAIRS: tuple[tuple[str, str], ...] = tuple(
    (base, quote)
    for base in sorted(SUPPORTED_CURRENCIES)
    for quote in sorted(SUPPORTED_CURRENCIES)
    if base != quote
)
_HIGH_PRECISION_RATES: tuple[Decimal, ...] = (
    Decimal("1.102555"),
    Decimal("0.9123456"),
    Decimal("123.456789"),
)


@pytest.mark.parametrize(("base_ccy", "quote_ccy"), _MVP_ORDERED_CURRENCY_PAIRS)
@pytest.mark.req(
    "fase-1-dominio-y-persistencia:3.2",
    "fase-1-dominio-y-persistencia:NFR-2",
)
def test_calculate_cashflow_exhaustive_mvp_pairs_with_high_precision_rates(
    base_ccy: str,
    quote_ccy: str,
) -> None:
    """Verifica las 20 combinaciones ordenadas del catálogo MVP con tasas de 6+ decimales."""
    notional = Decimal("100000.00")
    calculator = CashflowCalculator()

    start = time.perf_counter()
    for rate in _HIGH_PRECISION_RATES:
        trade = _sample_trade(
            base_currency=base_ccy,
            quote_currency=quote_ccy,
            base_notional=notional,
            forward_rate=rate,
        )
        result = calculator.calculate(trade)

        expected = (notional * rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        truncated_rate = rate.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        truncated_expected = (notional * truncated_rate).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )

        assert rate.as_tuple().exponent <= -6
        assert trade.forward_rate == rate
        assert result.expected_quote_amount == expected
        assert result.expected_quote_amount != truncated_expected
        assert type(result.expected_quote_amount) is Decimal
        assert result.expected_quote_amount.as_tuple().exponent == -2
        assert result.receive_currency == base_ccy
        assert result.pay_currency == quote_ccy
        assert result.receive_amount == notional
        assert result.pay_amount == expected
        assert trade.forward_rate == rate
    elapsed_ms = (time.perf_counter() - start) * 1000.0
    assert elapsed_ms < 100.0, (
        f"Latencia excedió 100 ms para {base_ccy}/{quote_ccy}: {elapsed_ms:.3f} ms"
    )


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


def _random_positive_decimal(
    rng: random.Random,
    min_whole: int,
    max_whole: int,
    scales: tuple[int, ...],
) -> Decimal:
    """Genera un Decimal estrictamente positivo determinista con la escala solicitada."""
    scale = rng.choice(scales)
    whole = rng.randint(min_whole, max_whole)
    if scale == 0:
        return Decimal(max(whole, 1))
    frac = rng.randint(1 if whole == 0 else 0, (10**scale) - 1)
    return Decimal(f"{whole}.{frac:0{scale}d}")


def _random_valid_trade(rng: random.Random, idx: int) -> FXForwardTrade:
    """Genera un FXForwardTrade válido determinista con forward_rate de 1 a 6 decimales."""
    base_ccy, quote_ccy = rng.sample(sorted(SUPPORTED_CURRENCIES), 2)
    trade_dt = date(2026, 1, 1) + timedelta(days=rng.randint(0, 300))
    settlement_dt = trade_dt + timedelta(days=rng.randint(1, 180))
    return FXForwardTrade(
        trade_id=f"FX-PROP-{idx:04d}",
        base_currency=base_ccy,
        quote_currency=quote_ccy,
        base_notional=_random_positive_decimal(rng, 1, 5_000_000, (0, 1, 2, 3)),
        forward_rate=_random_positive_decimal(rng, 0, 2, (1, 2, 3, 4, 5, 6)),
        trade_date=trade_dt,
        settlement_date=settlement_dt,
        side=rng.choice((ForwardSide.BUY_BASE, ForwardSide.SELL_BASE)),
    )


@pytest.mark.req(
    "fase-1-dominio-y-persistencia:2.5",
    "fase-1-dominio-y-persistencia:3.1",
    "fase-1-dominio-y-persistencia:3.2",
)
def test_property_1_cashflow_determinism_and_decimal_accuracy() -> None:
    """Property 1: determinismo, no mutación y exactitud Decimal sin truncar forward_rate."""
    rng = random.Random(2026112901)
    calculator = CashflowCalculator()

    for idx in range(200):
        trade = _random_valid_trade(rng, idx)
        before = (
            trade.base_notional,
            str(trade.base_notional),
            trade.forward_rate,
            str(trade.forward_rate),
            trade.side,
        )

        first = calculator.calculate(trade)
        second = calculator.calculate(trade)

        # Determinismo exacto y no mutación del contrato original
        assert first == second
        assert (
            trade.base_notional,
            str(trade.base_notional),
            trade.forward_rate,
            str(trade.forward_rate),
            trade.side,
        ) == before

        # Tipos estrictamente Decimal (jamás float) y escala exacta de 2 decimales
        assert type(first.expected_quote_amount) is Decimal
        assert type(first.receive_amount) is Decimal
        assert type(first.pay_amount) is Decimal
        assert first.expected_quote_amount.as_tuple().exponent == -2

        # Fórmula exacta ADR-0003 + D2: quantize(quantize(notional) * rate exacto)
        notional_q = trade.base_notional.quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        expected_q = (notional_q * trade.forward_rate).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        assert first.expected_quote_amount == expected_q


@pytest.mark.req(
    "fase-1-dominio-y-persistencia:3.3", "fase-1-dominio-y-persistencia:3.4"
)
def test_property_2_buy_base_vs_sell_base_leg_duality() -> None:
    """Property 2: cambiar side entre BUY_BASE y SELL_BASE intercambia exactamente las patas."""
    rng = random.Random(2026112902)
    calculator = CashflowCalculator()

    for idx in range(200):
        base_trade = _random_valid_trade(rng, idx)
        buy_res = calculator.calculate(replace(base_trade, side=ForwardSide.BUY_BASE))
        sell_res = calculator.calculate(replace(base_trade, side=ForwardSide.SELL_BASE))

        # Mismo expected_quote_amount e intercambio exacto de (receive <-> pay)
        assert buy_res.expected_quote_amount == sell_res.expected_quote_amount
        assert (buy_res.receive_currency, buy_res.receive_amount) == (
            sell_res.pay_currency,
            sell_res.pay_amount,
        )
        assert (buy_res.pay_currency, buy_res.pay_amount) == (
            sell_res.receive_currency,
            sell_res.receive_amount,
        )
        assert buy_res.receive_currency == base_trade.base_currency
        assert buy_res.pay_currency == base_trade.quote_currency
        assert sell_res.pay_currency == base_trade.base_currency
        assert sell_res.receive_currency == base_trade.quote_currency
