"""Pruebas unitarias para reglas financieras BR-01..BR-10, parseo Decimal y severidad."""

from __future__ import annotations

import random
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


@pytest.mark.req(
    "fase-1-dominio-y-persistencia:2.5", "fase-1-dominio-y-persistencia:NFR-1"
)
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
@pytest.mark.req(
    "fase-1-dominio-y-persistencia:2.3", "fase-1-dominio-y-persistencia:NFR-1"
)
def test_require_finite_decimal_rejects_non_decimal_and_non_finite(
    bad_value: Any,
) -> None:
    """Verifica que require_finite_decimal rechace float, bool, int, None, NaN e Infinity."""
    with pytest.raises(InvalidDecimalInputError):
        require_finite_decimal(bad_value, "amount")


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
@pytest.mark.req(
    "fase-1-dominio-y-persistencia:2.3", "fase-1-dominio-y-persistencia:NFR-1"
)
def test_parse_decimal_input_rejects_invalid_inputs(bad_raw: Any) -> None:
    """Verifica que parse_decimal_input rechace texto inválido, float, bool o no finitos."""
    with pytest.raises(InvalidDecimalInputError):
        parse_decimal_input(bad_raw, "input")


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
@pytest.mark.req(
    "fase-1-dominio-y-persistencia:2.1", "fase-1-dominio-y-persistencia:NFR-1"
)
def test_validate_trade_rejects_invalid_trade_id_br01(bad_trade_id: Any) -> None:
    """Verifica BR-01: trade_id vacío, con espacios extremos, > 64 chars o no-str."""
    result = validate_trade(_valid_trade(trade_id=bad_trade_id))

    assert result.is_valid is False
    assert result.status is ExecutionStatus.INVALID
    assert result.rule_code == "BR-01"
    assert result.explanation


@pytest.mark.parametrize(
    ("trade_id", "expected_valid", "expected_code"),
    [
        ("A", True, "OK"),
        ("A" * 64, True, "OK"),
        ("A" * 65, False, "BR-01"),
    ],
)
@pytest.mark.req(
    "fase-1-dominio-y-persistencia:2.1",
    "fase-1-dominio-y-persistencia:2.5",
    "fase-1-dominio-y-persistencia:NFR-1",
)
def test_validate_trade_id_exact_length_boundaries(
    trade_id: str,
    expected_valid: bool,
    expected_code: str,
) -> None:
    """Verifica bordes exactos de longitud de trade_id (1, 64 permitido vs 65 rechazado)."""
    result = validate_trade(_valid_trade(trade_id=trade_id))

    assert result.is_valid is expected_valid
    assert result.rule_code == expected_code


@pytest.mark.parametrize("bad_side", ["BUY_BASE", "LONG", "", None, 1])
@pytest.mark.req(
    "fase-1-dominio-y-persistencia:2.1", "fase-1-dominio-y-persistencia:NFR-1"
)
def test_validate_trade_rejects_invalid_side_br07(bad_side: Any) -> None:
    """Verifica BR-07: solo se admiten miembros de ForwardSide (BUY_BASE / SELL_BASE)."""
    result = validate_trade(_valid_trade(side=bad_side))

    assert result.is_valid is False
    assert result.status is ExecutionStatus.INVALID
    assert result.rule_code == "BR-07"
    assert result.explanation


@pytest.mark.req(
    "fase-1-dominio-y-persistencia:2.2", "fase-1-dominio-y-persistencia:NFR-1"
)
def test_validate_trade_rejects_identical_currencies_br02() -> None:
    """Verifica BR-02: base_currency y quote_currency deben ser diferentes."""
    result = validate_trade(_valid_trade(base_currency="EUR", quote_currency="EUR"))

    assert result.is_valid is False
    assert result.status is ExecutionStatus.INVALID
    assert result.rule_code == "BR-02"
    assert "EUR" in result.explanation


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
@pytest.mark.req(
    "fase-1-dominio-y-persistencia:2.2", "fase-1-dominio-y-persistencia:NFR-1"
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


@pytest.mark.parametrize(
    ("base_ccy", "quote_ccy"),
    [
        ("EUR", "USD"),
        ("GBP", "USD"),
        ("USD", "CHF"),
        ("CHF", "CAD"),
        ("CAD", "EUR"),
    ],
)
@pytest.mark.req(
    "fase-1-dominio-y-persistencia:2.2",
    "fase-1-dominio-y-persistencia:2.5",
    "fase-1-dominio-y-persistencia:NFR-1",
)
def test_validate_trade_accepts_all_mvp_supported_currencies(
    base_ccy: str,
    quote_ccy: str,
) -> None:
    """Verifica que las 5 divisas del catálogo MVP sean aceptadas en pares distintos."""
    result = validate_trade(
        _valid_trade(base_currency=base_ccy, quote_currency=quote_ccy)
    )

    assert result.is_valid is True
    assert result.status is ExecutionStatus.PASS
    assert result.rule_code == "OK"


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
@pytest.mark.req(
    "fase-1-dominio-y-persistencia:2.3", "fase-1-dominio-y-persistencia:NFR-1"
)
def test_validate_trade_rejects_invalid_base_notional_br04(bad_notional: Any) -> None:
    """Verifica BR-04: base_notional debe ser Decimal finito > 0 (sin float)."""
    result = validate_trade(_valid_trade(base_notional=bad_notional))

    assert result.is_valid is False
    assert result.status is ExecutionStatus.INVALID
    assert result.rule_code == "BR-04"
    assert result.explanation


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
@pytest.mark.req(
    "fase-1-dominio-y-persistencia:2.3", "fase-1-dominio-y-persistencia:NFR-1"
)
def test_validate_trade_rejects_invalid_forward_rate_br05(bad_rate: Any) -> None:
    """Verifica BR-05: forward_rate debe ser Decimal finito > 0 (sin float)."""
    result = validate_trade(_valid_trade(forward_rate=bad_rate))

    assert result.is_valid is False
    assert result.status is ExecutionStatus.INVALID
    assert result.rule_code == "BR-05"
    assert result.explanation


@pytest.mark.parametrize(
    ("trade_dt", "settlement_dt"),
    [
        (date(2026, 11, 28), date(2026, 11, 28)),
        (date(2026, 11, 28), date(2026, 11, 27)),
        (datetime(2026, 11, 28, 10, 0), date(2026, 12, 28)),
    ],
)
@pytest.mark.req(
    "fase-1-dominio-y-persistencia:2.4", "fase-1-dominio-y-persistencia:NFR-1"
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


@pytest.mark.req(
    "fase-1-dominio-y-persistencia:2.1",
    "fase-1-dominio-y-persistencia:2.2",
    "fase-1-dominio-y-persistencia:2.3",
    "fase-1-dominio-y-persistencia:2.4",
    "fase-1-dominio-y-persistencia:NFR-1",
)
def test_validate_trade_evaluates_rules_in_deterministic_order() -> None:
    """Verifica precedencia determinista BR-01 -> BR-07 cuando fallan múltiples reglas."""
    # Fallan BR-01 y BR-02 simultáneamente -> debe reportar BR-01
    r1 = validate_trade(
        _valid_trade(trade_id="", base_currency="EUR", quote_currency="EUR")
    )
    assert r1.rule_code == "BR-01"

    # Fallan BR-02 y BR-03 simultáneamente (JPY/JPY) -> debe reportar BR-02
    r2 = validate_trade(_valid_trade(base_currency="JPY", quote_currency="JPY"))
    assert r2.rule_code == "BR-02"

    # Fallan BR-04 y BR-05 simultáneamente -> debe reportar BR-04
    r3 = validate_trade(_valid_trade(base_notional=Decimal(0), forward_rate=Decimal(0)))
    assert r3.rule_code == "BR-04"

    # Fallan BR-06 y BR-07 simultáneamente -> debe reportar BR-06
    r4 = validate_trade(
        _valid_trade(
            trade_date=date(2026, 12, 28),
            settlement_date=date(2026, 12, 28),
            side="BAD_SIDE",
        )
    )
    assert r4.rule_code == "BR-06"


@pytest.mark.req(
    "fase-1-dominio-y-persistencia:2.5", "fase-1-dominio-y-persistencia:NFR-1"
)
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
@pytest.mark.req(
    "fase-1-dominio-y-persistencia:4.1", "fase-1-dominio-y-persistencia:NFR-1"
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


@pytest.mark.req(
    "fase-1-dominio-y-persistencia:4.2", "fase-1-dominio-y-persistencia:NFR-1"
)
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


@pytest.mark.parametrize(
    ("expected", "generated", "tolerance", "expected_diff"),
    [
        (Decimal("110000.00"), Decimal("110000.00"), Decimal(0), Decimal("0.00")),
        (Decimal("110000.00"), Decimal("110000.01"), Decimal("0.01"), Decimal("0.01")),
        (Decimal("110000.00"), Decimal("109999.99"), Decimal("0.01"), Decimal("0.01")),
    ],
)
@pytest.mark.req(
    "fase-1-dominio-y-persistencia:4.3", "fase-1-dominio-y-persistencia:NFR-1"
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


@pytest.mark.req(
    "fase-1-dominio-y-persistencia:4.3",
    "fase-1-dominio-y-persistencia:4.4",
    "fase-1-dominio-y-persistencia:NFR-1",
)
def test_evaluate_cashflow_comparison_uses_default_tolerance_0_01() -> None:
    """Verifica que el valor por defecto de tolerance sea DEFAULT_TOLERANCE (0.01)."""
    within = evaluate_cashflow_comparison(Decimal("110000.00"), Decimal("110000.01"))
    exceeded = evaluate_cashflow_comparison(Decimal("110000.00"), Decimal("110000.02"))

    assert within.status is ExecutionStatus.PASS
    assert within.rule_code == "OK"
    assert exceeded.status is ExecutionStatus.FAIL
    assert exceeded.rule_code == "AMOUNT_MISMATCH"
    assert exceeded.difference == Decimal("0.02")


@pytest.mark.req(
    "fase-1-dominio-y-persistencia:4.4", "fase-1-dominio-y-persistencia:NFR-1"
)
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
        # Frontera absoluta 999.99 vs 1000.00 (< 1 % relativo, >= 500 -> HIGH / HIGH)
        (
            Decimal("200000.00"),
            Decimal("999.99"),
            DefectSeverity.HIGH,
            DefectPriority.HIGH,
        ),
        # >= 5 % relativo exacto -> CRITICAL / HIGH
        (
            Decimal("1000.00"),
            Decimal("50.00"),
            DefectSeverity.CRITICAL,
            DefectPriority.HIGH,
        ),
        # Justo debajo de 5 % (4.99 %) -> HIGH / HIGH
        (
            Decimal("1000.00"),
            Decimal("49.99"),
            DefectSeverity.HIGH,
            DefectPriority.HIGH,
        ),
        # >= 500.00 absoluto -> HIGH / HIGH
        (
            Decimal("110000.00"),
            Decimal("500.00"),
            DefectSeverity.HIGH,
            DefectPriority.HIGH,
        ),
        # Frontera absoluta 499.99 sobre 110000.00 (0.45 % -> MEDIUM / MEDIUM)
        (
            Decimal("110000.00"),
            Decimal("499.99"),
            DefectSeverity.MEDIUM,
            DefectPriority.MEDIUM,
        ),
        # >= 1 % relativo exacto -> HIGH / HIGH
        (
            Decimal("10000.00"),
            Decimal("100.00"),
            DefectSeverity.HIGH,
            DefectPriority.HIGH,
        ),
        # >= 0.1 % relativo exacto -> MEDIUM / MEDIUM
        (
            Decimal("100000.00"),
            Decimal("100.00"),
            DefectSeverity.MEDIUM,
            DefectPriority.MEDIUM,
        ),
        # < 0.1 % relativo (0.09 %) -> LOW / LOW
        (
            Decimal("100000.00"),
            Decimal("90.00"),
            DefectSeverity.LOW,
            DefectPriority.LOW,
        ),
        # Diferencia negativa se toma en valor absoluto
        (
            Decimal("110000.00"),
            Decimal("-1000.00"),
            DefectSeverity.CRITICAL,
            DefectPriority.HIGH,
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
@pytest.mark.req(
    "fase-1-dominio-y-persistencia:4.5", "fase-1-dominio-y-persistencia:NFR-1"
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


@pytest.mark.parametrize(
    ("bad_expected", "bad_diff"),
    [
        (Decimal("-1.00"), Decimal("10.00")),
        (110000.0, Decimal("10.00")),
        (Decimal("110000.00"), 10.0),
        (Decimal("NaN"), Decimal("10.00")),
        (Decimal("110000.00"), Decimal("Infinity")),
    ],
)
@pytest.mark.req(
    "fase-1-dominio-y-persistencia:4.5", "fase-1-dominio-y-persistencia:NFR-1"
)
def test_classify_defect_severity_rejects_invalid_inputs(
    bad_expected: Any,
    bad_diff: Any,
) -> None:
    """Verifica que classify_defect_severity rechace negativos, float o no finitos."""
    with pytest.raises(InvalidDecimalInputError):
        classify_defect_severity(bad_expected, bad_diff)


def _random_non_negative_decimal(
    rng: random.Random, max_whole: int = 10_000_000
) -> Decimal:
    """Genera un Decimal no negativo determinista con 0 a 4 decimales exactos."""
    whole = rng.randint(0, max_whole)
    scale = rng.choice((0, 1, 2, 3, 4))
    if scale == 0:
        return Decimal(whole)
    frac = rng.randint(0, (10**scale) - 1)
    return Decimal(f"{whole}.{frac:0{scale}d}")


@pytest.mark.req(
    "fase-1-dominio-y-persistencia:4.2",
    "fase-1-dominio-y-persistencia:4.3",
    "fase-1-dominio-y-persistencia:4.4",
)
def test_property_3_comparison_symmetry_and_tolerance_frontier() -> None:
    """Property 3: simetría de difference y frontera exacta <= vs > tolerance (200 casos)."""
    rng = random.Random(20261129)

    for _ in range(200):
        expected = _random_non_negative_decimal(rng)
        generated = _random_non_negative_decimal(rng)
        tolerance = _random_non_negative_decimal(rng, max_whole=5_000)

        res_ab = evaluate_cashflow_comparison(expected, generated, tolerance)
        res_ba = evaluate_cashflow_comparison(generated, expected, tolerance)

        # Simetría exacta al intercambiar expected y generated
        assert res_ab.difference == res_ba.difference
        assert res_ab.status is res_ba.status
        assert res_ab.rule_code == res_ba.rule_code

        expected_q = quantize_monetary(expected)
        generated_q = quantize_monetary(generated)
        tolerance_q = quantize_monetary(tolerance)
        expected_diff = quantize_monetary(abs(expected_q - generated_q))

        assert res_ab.difference == expected_diff
        if expected_diff <= tolerance_q:
            assert res_ab.status is ExecutionStatus.PASS
            assert res_ab.rule_code == "OK"
        else:
            assert res_ab.status is ExecutionStatus.FAIL
            assert res_ab.rule_code == "AMOUNT_MISMATCH"

        # Frontera exacta: tolerancia == expected_diff -> PASS; expected_diff - 0.01 -> FAIL
        at_boundary = evaluate_cashflow_comparison(expected, generated, expected_diff)
        assert at_boundary.status is ExecutionStatus.PASS
        assert at_boundary.rule_code == "OK"

        if expected_diff > Decimal(0):
            below_boundary = evaluate_cashflow_comparison(
                expected, generated, expected_diff - Decimal("0.01")
            )
            assert below_boundary.status is ExecutionStatus.FAIL
            assert below_boundary.rule_code == "AMOUNT_MISMATCH"


@pytest.mark.parametrize(
    "extreme_val",
    [Decimal("1e26"), Decimal("9" * 30)],
)
@pytest.mark.req(
    "fase-1-dominio-y-persistencia:4.1",
    "fase-1-dominio-y-persistencia:4.2",
    "fase-1-dominio-y-persistencia:NFR-1",
)
def test_quantize_monetary_and_comparison_handle_extreme_decimals_safely(
    extreme_val: Decimal,
) -> None:
    """Verifica manejo seguro de Decimal finitos >= 1e26 sin InvalidOperation no controlada."""
    with pytest.raises(InvalidDecimalInputError, match="precisión decimal"):
        quantize_monetary(extreme_val, "amount")

    res_exp = evaluate_cashflow_comparison(
        extreme_val, Decimal("110000.00"), Decimal("0.01")
    )
    assert res_exp.status is ExecutionStatus.INVALID
    assert res_exp.rule_code == "BR-08"
    assert res_exp.difference is None

    res_gen = evaluate_cashflow_comparison(
        Decimal("110000.00"), extreme_val, Decimal("0.01")
    )
    assert res_gen.status is ExecutionStatus.INVALID
    assert res_gen.rule_code == "BR-08"
    assert res_gen.difference is None

    res_tol = evaluate_cashflow_comparison(
        Decimal("110000.00"), Decimal("110000.00"), extreme_val
    )
    assert res_tol.status is ExecutionStatus.INVALID
    assert res_tol.rule_code == "BR-09"
    assert res_tol.difference is None
