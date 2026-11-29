"""Pruebas unitarias para reglas financieras BR-01..BR-07 y parseo estricto Decimal."""

from __future__ import annotations

from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal
from typing import Any

import pytest

from fxqa.domain import (
    DEFAULT_TOLERANCE,
    MAX_TRADE_ID_LENGTH,
    MONETARY_QUANT,
    SUPPORTED_CURRENCIES,
    DefectPriority,
    DefectSeverity,
    ExecutionStatus,
    ForwardSide,
    FXForwardTrade,
    InvalidDecimalInputError,
    classify_defect_severity,
    evaluate_cashflow_comparison,
    parse_decimal_input,
    quantize_monetary,
    require_finite_decimal,
    validate_trade,
)


def _valid_trade(**overrides: Any) -> FXForwardTrade:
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


@pytest.mark.req("fase-1-dominio-y-persistencia:2.5")
def test_domain_constants_and_decimal_helpers_work_strictly() -> None:
    """Verifica constantes del dominio, parseo Decimal estricto y redondeo ROUND_HALF_UP."""
    assert SUPPORTED_CURRENCIES == frozenset({"EUR", "USD", "GBP", "CHF", "CAD"})
    assert MONETARY_QUANT == Decimal("0.01")
    assert DEFAULT_TOLERANCE == Decimal("0.01")
    assert MAX_TRADE_ID_LENGTH == 64

    assert require_finite_decimal(Decimal("1.1025"), "rate") == Decimal("1.1025")
    assert parse_decimal_input("  100000.50  ", "notional") == Decimal("100000.50")
    assert parse_decimal_input(Decimal("1.102555"), "rate") == Decimal("1.102555")
    assert quantize_monetary(Decimal("10.005")) == Decimal("10.01")
    assert quantize_monetary(Decimal("10.004")) == Decimal("10.00")


@pytest.mark.req("fase-1-dominio-y-persistencia:2.3")
@pytest.mark.parametrize(
    "bad_value",
    [
        100.5,
        True,
        False,
        100,
        None,
        Decimal("NaN"),
        Decimal("Infinity"),
        Decimal("-Infinity"),
    ],
)
def test_require_finite_decimal_rejects_non_decimal_and_non_finite(
    bad_value: Any,
) -> None:
    """Verifica que require_finite_decimal rechace float, bool, int, None, NaN e Infinity."""
    with pytest.raises(InvalidDecimalInputError):
        require_finite_decimal(bad_value, "amount")


@pytest.mark.req("fase-1-dominio-y-persistencia:2.3")
@pytest.mark.parametrize(
    "bad_raw",
    [
        "",
        "   ",
        "abc",
        "NaN",
        "Infinity",
        "-Infinity",
        10.5,
        True,
        100,
        None,
    ],
)
def test_parse_decimal_input_rejects_invalid_inputs(bad_raw: Any) -> None:
    """Verifica que parse_decimal_input rechace texto inválido, float, bool o no finitos."""
    with pytest.raises(InvalidDecimalInputError):
        parse_decimal_input(bad_raw, "input")


@pytest.mark.req("fase-1-dominio-y-persistencia:2.1")
@pytest.mark.parametrize(
    "bad_trade_id",
    [
        "",
        "   ",
        " FX-1",
        "FX-1 ",
        "\tFX-1",
        "A" * 65,
        12345,
    ],
)
def test_validate_trade_rejects_invalid_trade_id_br01(bad_trade_id: Any) -> None:
    """Verifica BR-01: trade_id vacío, con espacios extremos, > 64 chars o no-str."""
    result = validate_trade(_valid_trade(trade_id=bad_trade_id))

    assert result.is_valid is False
    assert result.status is ExecutionStatus.INVALID
    assert result.rule_code == "BR-01"
    assert result.explanation


@pytest.mark.req("fase-1-dominio-y-persistencia:2.1")
@pytest.mark.parametrize("bad_side", ["BUY_BASE", "LONG", "", None, 1])
def test_validate_trade_rejects_invalid_side_br07(bad_side: Any) -> None:
    """Verifica BR-07: solo se admiten miembros de ForwardSide (BUY_BASE / SELL_BASE)."""
    result = validate_trade(_valid_trade(side=bad_side))

    assert result.is_valid is False
    assert result.status is ExecutionStatus.INVALID
    assert result.rule_code == "BR-07"
    assert result.explanation


@pytest.mark.req("fase-1-dominio-y-persistencia:2.2")
def test_validate_trade_rejects_identical_currencies_br02() -> None:
    """Verifica BR-02: base_currency y quote_currency deben ser diferentes."""
    result = validate_trade(_valid_trade(base_currency="EUR", quote_currency="EUR"))

    assert result.is_valid is False
    assert result.status is ExecutionStatus.INVALID
    assert result.rule_code == "BR-02"
    assert "EUR" in result.explanation


@pytest.mark.req("fase-1-dominio-y-persistencia:2.2")
@pytest.mark.parametrize(
    ("base_ccy", "quote_ccy"),
    [
        ("JPY", "USD"),
        ("EUR", "COP"),
        ("eur", "USD"),
        ("EUR", "usd"),
        (123, "USD"),
    ],
)
def test_validate_trade_rejects_unsupported_currency_br03(
    base_ccy: Any,
    quote_ccy: Any,
) -> None:
    """Verifica BR-03: ambas monedas deben estar en {EUR, USD, GBP, CHF, CAD}."""
    result = validate_trade(
        _valid_trade(base_currency=base_ccy, quote_currency=quote_ccy)
    )

    assert result.is_valid is False
    assert result.status is ExecutionStatus.INVALID
    assert result.rule_code == "BR-03"
    assert result.explanation


@pytest.mark.req("fase-1-dominio-y-persistencia:2.3")
@pytest.mark.parametrize(
    "bad_notional",
    [
        Decimal(0),
        Decimal("0.00"),
        Decimal("-100.00"),
        Decimal("NaN"),
        Decimal("Infinity"),
        Decimal("-Infinity"),
        100000.0,
        True,
    ],
)
def test_validate_trade_rejects_invalid_base_notional_br04(bad_notional: Any) -> None:
    """Verifica BR-04: base_notional debe ser Decimal finito > 0 (sin float)."""
    result = validate_trade(_valid_trade(base_notional=bad_notional))

    assert result.is_valid is False
    assert result.status is ExecutionStatus.INVALID
    assert result.rule_code == "BR-04"
    assert result.explanation


@pytest.mark.req("fase-1-dominio-y-persistencia:2.3")
@pytest.mark.parametrize(
    "bad_rate",
    [
        Decimal(0),
        Decimal("-1.1000"),
        Decimal("NaN"),
        Decimal("Infinity"),
        1.1,
        False,
    ],
)
def test_validate_trade_rejects_invalid_forward_rate_br05(bad_rate: Any) -> None:
    """Verifica BR-05: forward_rate debe ser Decimal finito > 0 (sin float)."""
    result = validate_trade(_valid_trade(forward_rate=bad_rate))

    assert result.is_valid is False
    assert result.status is ExecutionStatus.INVALID
    assert result.rule_code == "BR-05"
    assert result.explanation


@pytest.mark.req("fase-1-dominio-y-persistencia:2.4")
@pytest.mark.parametrize(
    ("trade_dt", "settlement_dt"),
    [
        (date(2026, 11, 28), date(2026, 11, 28)),
        (date(2026, 11, 28), date(2026, 11, 27)),
        (datetime(2026, 11, 28, 10, 0), date(2026, 12, 28)),
    ],
)
def test_validate_trade_rejects_invalid_settlement_date_br06(
    trade_dt: Any,
    settlement_dt: Any,
) -> None:
    """Verifica BR-06: settlement_date debe ser estrictamente posterior a trade_date."""
    result = validate_trade(
        _valid_trade(trade_date=trade_dt, settlement_date=settlement_dt)
    )

    assert result.is_valid is False
    assert result.status is ExecutionStatus.INVALID
    assert result.rule_code == "BR-06"
    assert result.explanation


@pytest.mark.req("fase-1-dominio-y-persistencia:2.5")
def test_validate_trade_approves_valid_contract_without_mutating_or_using_float() -> (
    None
):
    """Verifica aprobación BR-01..BR-07 (incluido trade_id de 64 chars) sin mutar trade."""
    trade_64 = _valid_trade(
        trade_id="T" * 64,
        base_currency="GBP",
        quote_currency="CHF",
        base_notional=Decimal("250000.005"),
        forward_rate=Decimal("1.102555"),
        side=ForwardSide.SELL_BASE,
    )
    snapshot_before = (
        trade_64.trade_id,
        trade_64.base_notional,
        trade_64.forward_rate,
        trade_64.side,
    )

    result = validate_trade(trade_64)

    assert result.is_valid is True
    assert result.status is ExecutionStatus.PASS
    assert result.rule_code == "OK"
    assert (
        trade_64.trade_id,
        trade_64.base_notional,
        trade_64.forward_rate,
        trade_64.side,
    ) == snapshot_before
    assert isinstance(trade_64.base_notional, Decimal)
    assert isinstance(trade_64.forward_rate, Decimal)
    assert str(trade_64.forward_rate) == "1.102555"


@pytest.mark.req("fase-1-dominio-y-persistencia:4.1")
@pytest.mark.parametrize(
    ("expected", "generated", "tolerance", "expected_code"),
    [
        (Decimal("110000.00"), Decimal("110000.00"), Decimal("-0.01"), "BR-09"),
        (Decimal("110000.00"), Decimal("110000.00"), Decimal("NaN"), "BR-09"),
        (Decimal("110000.00"), Decimal("110000.00"), Decimal("Infinity"), "BR-09"),
        (Decimal("110000.00"), Decimal("110000.00"), 0.01, "BR-09"),
        (Decimal("110000.00"), Decimal("-1.00"), Decimal("0.01"), "BR-08"),
        (Decimal("110000.00"), Decimal("NaN"), Decimal("0.01"), "BR-08"),
        (Decimal("110000.00"), Decimal("Infinity"), Decimal("0.01"), "BR-08"),
        (Decimal("110000.00"), 110000.0, Decimal("0.01"), "BR-08"),
        (Decimal("-1.00"), Decimal("110000.00"), Decimal("0.01"), "BR-08"),
        (Decimal("NaN"), Decimal("110000.00"), Decimal("0.01"), "BR-08"),
    ],
)
def test_evaluate_cashflow_comparison_invalid_inputs_return_invalid(
    expected: Any,
    generated: Any,
    tolerance: Any,
    expected_code: str,
) -> None:
    """Verifica BR-08/BR-09: entradas negativas, float o no finitas devuelven INVALID."""
    result = evaluate_cashflow_comparison(expected, generated, tolerance)

    assert result.status is ExecutionStatus.INVALID
    assert result.rule_code == expected_code
    assert result.difference is None
    assert result.explanation


@pytest.mark.req("fase-1-dominio-y-persistencia:4.2")
def test_evaluate_cashflow_comparison_quantizes_and_computes_abs_difference() -> None:
    """Verifica BR-10: cuantización 0.01 ROUND_HALF_UP y diferencia absoluta exacta."""
    result = evaluate_cashflow_comparison(
        expected_quote_amount=Decimal("100.005"),
        system_generated_quote_amount=Decimal("100.034"),
        tolerance=Decimal("0.01"),
    )

    # 100.005 -> 100.01; 100.034 -> 100.03; abs(100.01 - 100.03) = 0.02
    assert result.difference == Decimal("0.02")
    assert str(result.difference) == "0.02"
    assert result.status is ExecutionStatus.FAIL
    assert result.rule_code == "AMOUNT_MISMATCH"


@pytest.mark.req("fase-1-dominio-y-persistencia:4.3")
@pytest.mark.parametrize(
    ("expected", "generated", "tolerance", "expected_diff"),
    [
        (Decimal("110000.00"), Decimal("110000.00"), Decimal(0), Decimal("0.00")),
        (Decimal("110000.00"), Decimal("110000.01"), Decimal("0.01"), Decimal("0.01")),
        (Decimal("110000.00"), Decimal("109999.99"), Decimal("0.01"), Decimal("0.01")),
    ],
)
def test_evaluate_cashflow_comparison_within_or_equal_tolerance_returns_pass(
    expected: Decimal,
    generated: Decimal,
    tolerance: Decimal,
    expected_diff: Decimal,
) -> None:
    """Verifica que difference <= tolerance (incluido borde exacto) devuelve PASS / OK."""
    result = evaluate_cashflow_comparison(expected, generated, tolerance)

    assert result.status is ExecutionStatus.PASS
    assert result.rule_code == "OK"
    assert result.difference == expected_diff
    assert result.explanation


@pytest.mark.req("fase-1-dominio-y-persistencia:4.4")
def test_evaluate_cashflow_comparison_eur_usd_reference_scenario_returns_fail() -> None:
    """Verifica escenario de referencia EUR/USD: esperado 110000 vs generado 111000."""
    result = evaluate_cashflow_comparison(
        expected_quote_amount=Decimal("110000.00"),
        system_generated_quote_amount=Decimal("111000.00"),
        tolerance=Decimal("0.01"),
    )

    assert result.status is ExecutionStatus.FAIL
    assert result.rule_code == "AMOUNT_MISMATCH"
    assert result.difference == Decimal("1000.00")
    assert "1000.00" in result.explanation


@pytest.mark.req("fase-1-dominio-y-persistencia:4.5")
@pytest.mark.parametrize(
    ("expected", "difference", "expected_severity", "expected_priority"),
    [
        # Escenario de referencia EUR/USD (>= 1000.00 absoluto -> CRITICAL / HIGH)
        (
            Decimal("110000.00"),
            Decimal("1000.00"),
            DefectSeverity.CRITICAL,
            DefectPriority.HIGH,
        ),
        # >= 5 % relativo -> CRITICAL / HIGH
        (
            Decimal("1000.00"),
            Decimal("50.00"),
            DefectSeverity.CRITICAL,
            DefectPriority.HIGH,
        ),
        # >= 500.00 absoluto -> HIGH / HIGH
        (
            Decimal("110000.00"),
            Decimal("500.00"),
            DefectSeverity.HIGH,
            DefectPriority.HIGH,
        ),
        # >= 1 % relativo -> HIGH / HIGH
        (
            Decimal("10000.00"),
            Decimal("100.00"),
            DefectSeverity.HIGH,
            DefectPriority.HIGH,
        ),
        # >= 0.1 % relativo -> MEDIUM / MEDIUM
        (
            Decimal("100000.00"),
            Decimal("100.00"),
            DefectSeverity.MEDIUM,
            DefectPriority.MEDIUM,
        ),
        # < 0.1 % relativo -> LOW / LOW
        (
            Decimal("100000.00"),
            Decimal("50.00"),
            DefectSeverity.LOW,
            DefectPriority.LOW,
        ),
        # Borde expected == 0 (sin división por cero)
        (
            Decimal("0.00"),
            Decimal("1000.00"),
            DefectSeverity.CRITICAL,
            DefectPriority.HIGH,
        ),
        (
            Decimal("0.00"),
            Decimal("500.00"),
            DefectSeverity.HIGH,
            DefectPriority.HIGH,
        ),
        (
            Decimal("0.00"),
            Decimal("10.00"),
            DefectSeverity.MEDIUM,
            DefectPriority.MEDIUM,
        ),
        (
            Decimal("0.00"),
            Decimal("0.00"),
            DefectSeverity.LOW,
            DefectPriority.LOW,
        ),
    ],
)
def test_classify_defect_severity_thresholds_and_zero_expected_edge(
    expected: Decimal,
    difference: Decimal,
    expected_severity: DefectSeverity,
    expected_priority: DefectPriority,
) -> None:
    """Verifica todos los tramos de severidad/prioridad de ADR-0005 y borde expected == 0."""
    severity, priority = classify_defect_severity(expected, difference)

    assert severity is expected_severity
    assert priority is expected_priority


@pytest.mark.req("fase-1-dominio-y-persistencia:4.5")
def test_classify_defect_severity_rejects_negative_expected() -> None:
    """Verifica que classify_defect_severity rechace expected_quote_amount negativo."""
    with pytest.raises(InvalidDecimalInputError):
        classify_defect_severity(Decimal("-1.00"), Decimal("10.00"))
