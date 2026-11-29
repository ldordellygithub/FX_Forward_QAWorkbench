"""Pruebas unitarias y Property 1 para ValidationService (Fase 2, 0 I/O de disco)."""

from __future__ import annotations

import random
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any

import pytest

from fxqa.domain import (
    DuplicateTradeError,
    ExecutionStatus,
    ForwardSide,
    FXForwardTrade,
    InvalidTradeError,
    StorageLimitExceededError,
)
from fxqa.services import TradeRegistrationResult, ValidationService
from tests.unit._in_memory_repo import InMemoryFXQARepository


def _valid_trade(
    trade_id: str = "FX-EURUSD-0001",
    *,
    base_currency: str = "EUR",
    quote_currency: str = "USD",
    base_notional: Decimal = Decimal("100000.00"),
    forward_rate: Decimal = Decimal("1.102575"),
    trade_date: date = date(2026, 11, 28),
    settlement_date: date = date(2027, 2, 28),
    side: ForwardSide = ForwardSide.BUY_BASE,
) -> FXForwardTrade:
    return FXForwardTrade(
        trade_id=trade_id,
        base_currency=base_currency,
        quote_currency=quote_currency,
        base_notional=base_notional,
        forward_rate=forward_rate,
        trade_date=trade_date,
        settlement_date=settlement_date,
        side=side,
    )


@pytest.mark.parametrize("side", [ForwardSide.BUY_BASE, ForwardSide.SELL_BASE])
@pytest.mark.req(
    "fase-2-servicios-de-aplicacion:1.1",
    "fase-2-servicios-de-aplicacion:1.5",
    "fase-2-servicios-de-aplicacion:NFR-1",
)
def test_validation_service_register_trade_valid_buy_and_sell_persists_and_queries(
    side: ForwardSide,
) -> None:
    """Registra trades válidos BUY_BASE y SELL_BASE, cuantiza notional y preserva forward_rate."""
    repo = InMemoryFXQARepository()
    service = ValidationService(repo)
    trade = _valid_trade(
        trade_id=f"FX-{side.value}-01",
        base_notional=Decimal("100000.005"),
        forward_rate=Decimal("1.102575"),
        side=side,
    )

    result = service.register_trade(trade)

    assert isinstance(result, TradeRegistrationResult)
    assert result.is_valid is True
    assert result.status is ExecutionStatus.PASS
    assert result.rule_code == "OK"
    assert result.trade is not None
    assert result.trade.base_notional == Decimal("100000.01")
    assert result.trade.forward_rate == Decimal("1.102575")
    assert service.get_trade(trade.trade_id) == result.trade
    assert service.get_trade("FX-INEXISTENTE") is None
    assert service.list_trades() == [result.trade]


@pytest.mark.req(
    "fase-2-servicios-de-aplicacion:1.1",
    "fase-2-servicios-de-aplicacion:1.5",
    "fase-2-servicios-de-aplicacion:NFR-1",
    "fase-2-servicios-de-aplicacion:NFR-4",
)
def test_validation_service_register_trade_from_raw_parses_strings_and_decimals() -> (
    None
):
    """Parsea entradas crudas en texto/fechas sin float y persiste con exactitud Decimal."""
    repo = InMemoryFXQARepository()
    service = ValidationService(repo)

    res1 = service.register_trade_from_raw(
        trade_id="FX-RAW-001",
        base_currency="EUR",
        quote_currency="USD",
        base_notional=" 100000.005 ",
        forward_rate="1.10255",
        trade_date="2026-11-28",
        settlement_date="2027-02-28",
        side="BUY_BASE",
    )
    res2 = service.register_trade_from_raw(
        trade_id="FX-RAW-002",
        base_currency="GBP",
        quote_currency="CAD",
        base_notional=Decimal(50000),
        forward_rate=Decimal("1.752345"),
        trade_date=date(2026, 11, 28),
        settlement_date=date(2027, 1, 15),
        side=ForwardSide.SELL_BASE,
    )

    assert res1.is_valid is True and res1.trade is not None
    assert res1.trade.base_notional == Decimal("100000.01")
    assert res1.trade.forward_rate == Decimal("1.10255")
    assert res2.is_valid is True and res2.trade is not None
    assert res2.trade.base_notional == Decimal("50000.00")
    assert res2.trade.forward_rate == Decimal("1.752345")
    assert [t.trade_id for t in service.list_trades()] == ["FX-RAW-001", "FX-RAW-002"]


@pytest.mark.req(
    "fase-2-servicios-de-aplicacion:1.2",
    "fase-2-servicios-de-aplicacion:NFR-1",
)
def test_validation_service_rejects_duplicate_trade_id_without_overwriting() -> None:
    """Rechaza trade_id duplicado (BR-01) tanto por exists_trade_id como por carrera save_trade."""
    repo = InMemoryFXQARepository()
    service = ValidationService(repo)
    first = _valid_trade("FX-DUP-001", base_notional=Decimal("100000.00"))
    assert service.register_trade(first).is_valid is True

    duplicate = _valid_trade("FX-DUP-001", base_notional=Decimal("250000.00"))
    res = service.register_trade(duplicate)

    assert res.is_valid is False
    assert res.status is ExecutionStatus.INVALID
    assert res.rule_code == "BR-01"
    assert res.trade is None
    assert len(service.list_trades()) == 1
    stored = service.get_trade("FX-DUP-001")
    assert stored is not None and stored.base_notional == Decimal("100000.00")

    class RaceConditionRepo(InMemoryFXQARepository):
        def exists_trade_id(self, trade_id: str) -> bool:
            return False

        def save_trade(self, trade: FXForwardTrade) -> FXForwardTrade:
            raise DuplicateTradeError("Duplicado concurrente BR-01.")

    race_service = ValidationService(RaceConditionRepo())
    race_res = race_service.register_trade(first)
    assert race_res.is_valid is False
    assert race_res.rule_code == "BR-01"


@pytest.mark.parametrize(
    ("overrides", "expected_rule"),
    [
        ({"trade_id": ""}, "BR-01"),
        ({"trade_id": "   "}, "BR-01"),
        ({"trade_id": " FX-01"}, "BR-01"),
        ({"trade_id": "FX-01 "}, "BR-01"),
        ({"trade_id": "X" * 65}, "BR-01"),
        ({"trade_id": 123}, "BR-01"),
        ({"base_currency": "EUR", "quote_currency": "EUR"}, "BR-02"),
        ({"base_currency": "JPY"}, "BR-03"),
        ({"quote_currency": "COP"}, "BR-03"),
        ({"base_currency": 999}, "BR-03"),
        ({"base_notional": "abc"}, "BR-04"),
        ({"base_notional": "0"}, "BR-04"),
        ({"base_notional": "-100.00"}, "BR-04"),
        ({"base_notional": "0.001"}, "BR-04"),
        ({"base_notional": Decimal("0.004")}, "BR-04"),
        ({"base_notional": Decimal("NaN")}, "BR-04"),
        ({"base_notional": Decimal("Infinity")}, "BR-04"),
        ({"base_notional": Decimal("1e30")}, "BR-04"),
        ({"forward_rate": "xyz"}, "BR-05"),
        ({"forward_rate": "0"}, "BR-05"),
        ({"forward_rate": "-1.10"}, "BR-05"),
        ({"forward_rate": Decimal("NaN")}, "BR-05"),
        ({"trade_date": "20261128"}, "BR-06"),
        ({"trade_date": "2026-02-30"}, "BR-06"),
        ({"trade_date": datetime(2026, 11, 28, tzinfo=UTC)}, "BR-06"),
        ({"settlement_date": 20270228}, "BR-06"),
        ({"trade_date": "2026-11-28", "settlement_date": "2026-11-28"}, "BR-06"),
        ({"trade_date": "2026-11-28", "settlement_date": "2026-11-27"}, "BR-06"),
        ({"side": "BUY"}, "BR-07"),
        ({"side": 1}, "BR-07"),
    ],
)
@pytest.mark.req(
    "fase-2-servicios-de-aplicacion:1.3",
    "fase-2-servicios-de-aplicacion:NFR-1",
    "fase-2-servicios-de-aplicacion:NFR-4",
)
def test_validation_service_from_raw_rejects_br01_to_br07_with_zero_persisted_trades(
    overrides: dict[str, Any],
    expected_rule: str,
) -> None:
    """Verifica rechazo de cada regla BR-01..BR-07 en register_trade_from_raw sin persistir."""
    repo = InMemoryFXQARepository()
    service = ValidationService(repo)
    payload: dict[str, Any] = {
        "trade_id": "FX-CASE-01",
        "base_currency": "EUR",
        "quote_currency": "USD",
        "base_notional": "100000.00",
        "forward_rate": "1.1000",
        "trade_date": "2026-11-28",
        "settlement_date": "2027-02-28",
        "side": "BUY_BASE",
    }
    payload.update(overrides)

    res = service.register_trade_from_raw(**payload)

    assert res.is_valid is False
    assert res.status is ExecutionStatus.INVALID
    assert res.rule_code == expected_rule
    assert res.trade is None
    assert repo.list_trades() == []


@pytest.mark.parametrize(
    ("overrides", "expected_rule"),
    [
        ({"trade_id": "", "base_notional": "bad", "side": "BAD"}, "BR-01"),
        (
            {"base_currency": "EUR", "quote_currency": "EUR", "forward_rate": "-5"},
            "BR-02",
        ),
        ({"base_currency": "JPY", "settlement_date": "2020-01-01"}, "BR-03"),
        ({"base_notional": "bad", "forward_rate": "bad"}, "BR-04"),
        ({"forward_rate": "0", "settlement_date": "2026-11-28"}, "BR-05"),
        ({"settlement_date": "2026-11-28", "side": "INVALID"}, "BR-06"),
    ],
)
@pytest.mark.req(
    "fase-2-servicios-de-aplicacion:1.3",
    "fase-2-servicios-de-aplicacion:NFR-1",
)
def test_validation_service_from_raw_enforces_deterministic_rule_precedence(
    overrides: dict[str, Any],
    expected_rule: str,
) -> None:
    """Verifica precedencia estricta BR-01 → BR-02 → BR-03 → BR-04 → BR-05 → BR-06 → BR-07."""
    repo = InMemoryFXQARepository()
    service = ValidationService(repo)
    payload: dict[str, Any] = {
        "trade_id": "FX-PREC-01",
        "base_currency": "EUR",
        "quote_currency": "USD",
        "base_notional": "100000.00",
        "forward_rate": "1.1000",
        "trade_date": "2026-11-28",
        "settlement_date": "2027-02-28",
        "side": "BUY_BASE",
    }
    payload.update(overrides)

    res = service.register_trade_from_raw(**payload)

    assert res.is_valid is False
    assert res.rule_code == expected_rule
    assert repo.list_trades() == []


@pytest.mark.parametrize(
    ("field_name", "bad_value", "expected_rule"),
    [
        ("base_notional", 100000.0, "BR-04"),
        ("base_notional", True, "BR-04"),
        ("forward_rate", 1.1, "BR-05"),
        ("forward_rate", False, "BR-05"),
    ],
)
@pytest.mark.req(
    "fase-2-servicios-de-aplicacion:1.4",
    "fase-2-servicios-de-aplicacion:NFR-1",
    "fase-2-servicios-de-aplicacion:NFR-4",
)
def test_validation_service_rejects_float_and_bool_in_typed_and_raw_methods(
    field_name: str,
    bad_value: Any,
    expected_rule: str,
) -> None:
    """Rechaza float y bool sin conversión implícita tanto en register_trade como from_raw."""
    repo = InMemoryFXQARepository()
    service = ValidationService(repo)

    raw_kwargs: dict[str, Any] = {
        "trade_id": "FX-FLT-RAW",
        "base_currency": "EUR",
        "quote_currency": "USD",
        "base_notional": "100000.00",
        "forward_rate": "1.1000",
        "trade_date": "2026-11-28",
        "settlement_date": "2027-02-28",
        "side": "BUY_BASE",
    }
    raw_kwargs[field_name] = bad_value
    raw_res = service.register_trade_from_raw(**raw_kwargs)
    assert raw_res.is_valid is False
    assert raw_res.rule_code == expected_rule

    typed_kwargs: dict[str, Any] = {
        "trade_id": "FX-FLT-TYPED",
        "base_currency": "EUR",
        "quote_currency": "USD",
        "base_notional": Decimal("100000.00"),
        "forward_rate": Decimal("1.1000"),
        "trade_date": date(2026, 11, 28),
        "settlement_date": date(2027, 2, 28),
        "side": ForwardSide.BUY_BASE,
    }
    typed_kwargs[field_name] = bad_value
    typed_res = service.register_trade(FXForwardTrade(**typed_kwargs))
    assert typed_res.is_valid is False
    assert typed_res.rule_code == expected_rule
    assert repo.list_trades() == []


@pytest.mark.req(
    "fase-2-servicios-de-aplicacion:1.3",
    "fase-2-servicios-de-aplicacion:NFR-1",
    "fase-2-servicios-de-aplicacion:NFR-4",
)
def test_validation_service_typed_edge_cases_and_storage_limit_propagation() -> None:
    """Cubre cuantización <= 0/extrema en register_trade, InvalidTradeError defensivo y límite 500."""
    repo = InMemoryFXQARepository(max_records=1)
    service = ValidationService(repo)

    tiny = service.register_trade(
        _valid_trade("FX-TINY", base_notional=Decimal("0.001"))
    )
    assert tiny.is_valid is False and tiny.rule_code == "BR-04"

    extreme = service.register_trade(
        _valid_trade("FX-EXTREME", base_notional=Decimal("1e30"))
    )
    assert extreme.is_valid is False and extreme.rule_code == "BR-04"

    assert service.register_trade(_valid_trade("FX-OK-1")).is_valid is True
    with pytest.raises(StorageLimitExceededError):
        service.register_trade(_valid_trade("FX-OK-2"))

    class RejectingRepo(InMemoryFXQARepository):
        def save_trade(self, trade: FXForwardTrade) -> FXForwardTrade:
            raise InvalidTradeError("BR-04", "Rechazo defensivo de repositorio.")

    defensive = ValidationService(RejectingRepo()).register_trade(
        _valid_trade("FX-DEF")
    )
    assert defensive.is_valid is False and defensive.rule_code == "BR-04"


@pytest.mark.req(
    "fase-2-servicios-de-aplicacion:1.2",
    "fase-2-servicios-de-aplicacion:1.3",
    "fase-2-servicios-de-aplicacion:1.4",
    "fase-2-servicios-de-aplicacion:NFR-1",
)
def test_property_1_zero_invalid_or_duplicate_trades_persisted() -> None:
    """Property 1: 100 entradas aleatorias inválidas o duplicadas nunca alteran list_trades()."""
    rng = random.Random(20261129)
    repo = InMemoryFXQARepository()
    service = ValidationService(repo)
    seed_trade = _valid_trade("FX-SEED-0001")
    assert service.register_trade(seed_trade).is_valid is True
    baseline = service.list_trades()

    currencies = ["EUR", "USD", "GBP", "CHF", "CAD"]
    invalid_generators = [
        lambda i: {"trade_id": ""},
        lambda i: {"trade_id": "FX-SEED-0001"},
        lambda i: {"trade_id": "T" * (65 + (i % 10))},
        lambda i: {
            "base_currency": currencies[i % 5],
            "quote_currency": currencies[i % 5],
        },
        lambda i: {"base_currency": rng.choice(["JPY", "MXN", "BRL", "AUD"])},
        lambda i: {
            "base_notional": rng.choice(["0", "-50", "0.001", "nan", 100.0, True])
        },
        lambda i: {"forward_rate": rng.choice(["0", "-1.2", "bad", 1.1, False])},
        lambda i: {"trade_date": "2026-12-10", "settlement_date": "2026-12-10"},
        lambda i: {"settlement_date": "2026-10-01"},
        lambda i: {"side": rng.choice(["BUY", "SELL", "", 42])},
    ]

    for idx in range(100):
        base_ccy, quote_ccy = rng.sample(currencies, 2)
        payload: dict[str, Any] = {
            "trade_id": f"FX-PROP-{idx:04d}",
            "base_currency": base_ccy,
            "quote_currency": quote_ccy,
            "base_notional": f"{rng.randint(100, 500000)}.00",
            "forward_rate": f"1.{rng.randint(1000, 9999)}",
            "trade_date": "2026-11-28",
            "settlement_date": "2027-03-01",
            "side": rng.choice(["BUY_BASE", "SELL_BASE"]),
        }
        payload.update(invalid_generators[idx % len(invalid_generators)](idx))

        res = service.register_trade_from_raw(**payload)
        assert res.is_valid is False
        assert res.status is ExecutionStatus.INVALID
        assert res.trade is None
        assert service.list_trades() == baseline


@pytest.mark.req(
    "fase-2-servicios-de-aplicacion:1.3",
    "fase-2-servicios-de-aplicacion:NFR-1",
    "fase-2-servicios-de-aplicacion:NFR-4",
)
def test_validation_service_blocks_poisoned_forward_rate_long_decimal_and_unifies_precedence() -> (
    None
):
    """Rechaza forward_rate no cuantizable (1e30), textos >64 chars y alinea precedencia BR-04/BR-05."""
    repo = InMemoryFXQARepository()
    service = ValidationService(repo)

    # 1. Trade envenenado: 100000.00 * 1e30 fallaría en CashflowCalculator -> bloqueado al registrar (BR-05)
    poison_raw = service.register_trade_from_raw(
        trade_id="FX-POISON-1",
        base_currency="EUR",
        quote_currency="USD",
        base_notional="100000.00",
        forward_rate="1e30",
        trade_date="2026-11-28",
        settlement_date="2027-02-28",
        side="BUY_BASE",
    )
    assert poison_raw.is_valid is False and poison_raw.rule_code == "BR-05"

    poison_typed = service.register_trade(
        _valid_trade("FX-POISON-2", forward_rate=Decimal("1e30"))
    )
    assert poison_typed.is_valid is False and poison_typed.rule_code == "BR-05"

    # 2. Cadena Decimal desmesurada (> 64 caracteres) rechazada antes de Decimal()
    huge_rate = "1." + ("0" * 100) + "1"
    huge_res = service.register_trade_from_raw(
        trade_id="FX-HUGE-RATE",
        base_currency="EUR",
        quote_currency="USD",
        base_notional="100000.00",
        forward_rate=huge_rate,
        trade_date="2026-11-28",
        settlement_date="2027-02-28",
        side="BUY_BASE",
    )
    assert huge_res.is_valid is False and huge_res.rule_code == "BR-05"

    # 3. Precedencia unificada: base_notional=0.001 (BR-04) + forward_rate=-1 (BR-05) -> BR-04 en ambos
    prec_raw = service.register_trade_from_raw(
        trade_id="FX-PREC-UNIF-1",
        base_currency="EUR",
        quote_currency="USD",
        base_notional="0.001",
        forward_rate="-1",
        trade_date="2026-11-28",
        settlement_date="2027-02-28",
        side="BUY_BASE",
    )
    prec_typed = service.register_trade(
        _valid_trade(
            "FX-PREC-UNIF-2",
            base_notional=Decimal("0.001"),
            forward_rate=Decimal(-1),
        )
    )
    assert prec_raw.rule_code == "BR-04"
    assert prec_typed.rule_code == "BR-04"
    assert repo.list_trades() == []
