"""Pruebas unitarias y Properties 2 y 5 para ExecutionService (Fase 2, 0 I/O de disco)."""

from __future__ import annotations

import random
import time
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any

import pytest

from fxqa.domain import (
    DEFAULT_TOLERANCE,
    MAX_RAW_INPUT_LENGTH,
    DefectPriority,
    DefectSeverity,
    DefectStatus,
    ExecutionStatus,
    ForwardSide,
    FXForwardTrade,
    InvalidExecutionError,
    TradeNotFoundError,
)
from fxqa.services import (
    REFERENCE_SIMULATED_AMOUNT,
    REFERENCE_TOLERANCE,
    REFERENCE_TRADE_DATE,
    REFERENCE_TRADE_ID,
    DefectService,
    ExecutionService,
    ValidationService,
)
from tests.unit._in_memory_repo import InMemoryFXQARepository


def _make_stack(
    *, clock_start_minute: int = 0
) -> tuple[InMemoryFXQARepository, ValidationService, DefectService, ExecutionService]:
    tick = {"n": clock_start_minute}

    def clock() -> datetime:
        ts = datetime(2026, 11, 29, 14, 0, 0, tzinfo=UTC) + timedelta(minutes=tick["n"])
        tick["n"] += 1
        return ts

    repo = InMemoryFXQARepository()
    val_svc = ValidationService(repo)
    def_svc = DefectService(repo, repo, clock=clock)
    exe_svc = ExecutionService(repo, repo, def_svc, clock=clock)
    return repo, val_svc, def_svc, exe_svc


def _register_eurusd(
    val_svc: ValidationService, trade_id: str = "FX-EURUSD-0001"
) -> None:
    res = val_svc.register_trade(
        FXForwardTrade(
            trade_id=trade_id,
            base_currency="EUR",
            quote_currency="USD",
            base_notional=Decimal("100000.00"),
            forward_rate=Decimal("1.1000"),
            trade_date=date(2026, 11, 28),
            settlement_date=date(2027, 2, 28),
            side=ForwardSide.BUY_BASE,
        )
    )
    assert res.is_valid is True


@pytest.mark.req(
    "fase-2-servicios-de-aplicacion:2.1",
    "fase-2-servicios-de-aplicacion:2.2",
    "fase-2-servicios-de-aplicacion:2.4",
    "fase-2-servicios-de-aplicacion:NFR-1",
)
def test_execution_service_pass_within_default_and_boundary_tolerance() -> None:
    """Registra PASS con rule_code=BR-10, snapshot de 5 campos, cuantización 0.01 y 0 defectos."""
    _, val_svc, def_svc, exe_svc = _make_stack()
    _register_eurusd(val_svc)

    # Sin tolerance -> aplica DEFAULT_TOLERANCE (0.01); borde exacto 110000.01 -> diff=0.01 <= 0.01
    res = exe_svc.run_validation("FX-EURUSD-0001", "110000.01")

    assert res.execution.execution_id == "EXE-0001"
    assert res.execution.status is ExecutionStatus.PASS
    assert res.execution.rule_code == "BR-10"
    assert res.execution.expected_quote_amount == Decimal("110000.00")
    assert res.execution.system_generated_quote_amount == Decimal("110000.01")
    assert res.execution.tolerance == DEFAULT_TOLERANCE
    assert res.execution.difference == Decimal("0.01")
    assert res.execution.trade_snapshot.base_currency == "EUR"
    assert res.execution.trade_snapshot.quote_currency == "USD"
    assert res.execution.trade_snapshot.side is ForwardSide.BUY_BASE
    assert res.execution.trade_snapshot.base_notional == Decimal("100000.00")
    assert res.execution.trade_snapshot.forward_rate == Decimal("1.1000")
    assert res.cashflow.receive_currency == "EUR"
    assert res.cashflow.pay_currency == "USD"
    assert res.defect is None
    assert res.linked_defects == ()
    assert def_svc.list_defects() == []
    assert exe_svc.get_execution("EXE-0001") == res.execution
    assert exe_svc.get_execution("EXE-9999") is None


@pytest.mark.req(
    "fase-2-servicios-de-aplicacion:2.1",
    "fase-2-servicios-de-aplicacion:2.3",
    "fase-2-servicios-de-aplicacion:2.5",
    "fase-2-servicios-de-aplicacion:3.4",
    "fase-2-servicios-de-aplicacion:NFR-1",
)
def test_execution_service_eurusd_fail_opens_defect_and_retest_preserves_history() -> (
    None
):
    """Escenario EUR/USD (110000 vs 111000): FAIL abre DEF-0001 y retest PASS conserva EXE-0001."""
    _, val_svc, def_svc, exe_svc = _make_stack()
    _register_eurusd(val_svc)

    fail_run = exe_svc.run_validation("FX-EURUSD-0001", "111000.00", "0.01")
    assert fail_run.execution.execution_id == "EXE-0001"
    assert fail_run.execution.status is ExecutionStatus.FAIL
    assert fail_run.execution.rule_code == "AMOUNT_MISMATCH"
    assert fail_run.execution.difference == Decimal("1000.00")
    assert fail_run.defect is not None
    assert fail_run.defect.defect_id == "DEF-0001"
    assert fail_run.defect.severity is DefectSeverity.CRITICAL
    assert fail_run.defect.priority is DefectPriority.HIGH
    assert fail_run.defect.status is DefectStatus.OPEN

    # Retest corregido -> PASS vincula EXE-0002 sin mutar status ni montos del defecto
    pass_run = exe_svc.run_validation("FX-EURUSD-0001", "110000.00", "0.01")
    assert pass_run.execution.execution_id == "EXE-0002"
    assert pass_run.execution.status is ExecutionStatus.PASS
    assert pass_run.defect is None
    assert len(pass_run.linked_defects) == 1
    linked = pass_run.linked_defects[0]
    assert linked.status is DefectStatus.OPEN
    assert linked.execution_ids == ("EXE-0001", "EXE-0002")
    assert linked.actual_amount == Decimal("111000.00")

    history = exe_svc.list_executions("FX-EURUSD-0001")
    assert [e.execution_id for e in history] == ["EXE-0001", "EXE-0002"]
    assert history[0] == fail_run.execution
    assert history[1] == pass_run.execution
    assert len(def_svc.list_defects()) == 1


@pytest.mark.req(
    "fase-2-servicios-de-aplicacion:3.1",
    "fase-2-servicios-de-aplicacion:NFR-1",
)
def test_execution_service_raises_trade_not_found_without_persisting() -> None:
    """Trade inexistente lanza TradeNotFoundError sin escribir en executions ni defects."""
    repo, _, _, exe_svc = _make_stack()

    with pytest.raises(TradeNotFoundError, match="FX-MISSING"):
        exe_svc.run_validation("FX-MISSING", "110000.00")

    assert repo.list_executions() == []
    assert repo.list_defects() == []


@pytest.mark.parametrize(
    ("amount", "tol", "expected_rule"),
    [
        ("not-a-number", "0.01", "BR-08"),
        ("-10.00", "0.01", "BR-08"),
        (110000.0, "0.01", "BR-08"),
        (True, "0.01", "BR-08"),
        (Decimal("NaN"), "0.01", "BR-08"),
        (Decimal("1e30"), "0.01", "BR-08"),
        ("110000.00", "-0.01", "BR-09"),
        ("110000.00", "bad-tol", "BR-09"),
        ("110000.00", 0.01, "BR-09"),
        ("110000.00", Decimal("Infinity"), "BR-09"),
    ],
)
@pytest.mark.req(
    "fase-2-servicios-de-aplicacion:3.2",
    "fase-2-servicios-de-aplicacion:3.3",
    "fase-2-servicios-de-aplicacion:NFR-1",
    "fase-2-servicios-de-aplicacion:NFR-4",
)
def test_execution_service_records_invalid_evidence_without_creating_defect(
    amount: Any,
    tol: Any,
    expected_rule: str,
) -> None:
    """Entradas inválidas en Testing Lab persisten evidencia INVALID con raw_input y 0 defectos."""
    _, val_svc, def_svc, exe_svc = _make_stack()
    _register_eurusd(val_svc)

    res = exe_svc.run_validation("FX-EURUSD-0001", amount, tol)

    assert res.execution.status is ExecutionStatus.INVALID
    assert res.execution.rule_code == expected_rule
    assert res.execution.expected_quote_amount == Decimal("110000.00")
    assert res.execution.difference is None
    assert res.execution.raw_input is not None
    assert len(res.execution.raw_input) <= MAX_RAW_INPUT_LENGTH
    assert res.defect is None
    assert def_svc.list_defects() == []


@pytest.mark.req(
    "fase-2-servicios-de-aplicacion:3.3",
    "fase-2-servicios-de-aplicacion:NFR-1",
    "fase-2-servicios-de-aplicacion:NFR-4",
)
def test_execution_service_bounds_raw_input_to_500_chars_and_validates_clock() -> None:
    """Acota raw_input a 500 caracteres en INVALID y PASS/FAIL; valida reloj UTC."""
    repo, val_svc, def_svc, exe_svc = _make_stack()
    _register_eurusd(val_svc)
    huge = "R" * 1200

    inv = exe_svc.run_validation("FX-EURUSD-0001", "abc", raw_input=huge)
    assert inv.execution.raw_input == "R" * 500
    assert len(inv.execution.raw_input) == 500

    ok = exe_svc.run_validation("FX-EURUSD-0001", "110000.00", raw_input=huge)
    assert ok.execution.status is ExecutionStatus.PASS
    assert ok.execution.raw_input == "R" * 500

    bad_clock_svc = ExecutionService(
        repo, repo, def_svc, clock=lambda: datetime(2026, 11, 29, 14, 0, 0)
    )
    with pytest.raises(InvalidExecutionError, match="UTC"):
        bad_clock_svc.run_validation("FX-EURUSD-0001", "110000.00")


@pytest.mark.req(
    "fase-2-servicios-de-aplicacion:6.1",
    "fase-2-servicios-de-aplicacion:6.2",
    "fase-2-servicios-de-aplicacion:6.3",
    "fase-2-servicios-de-aplicacion:NFR-1",
)
def test_execution_service_dashboard_metrics_pass_rate_and_severity_distribution() -> (
    None
):
    """Calcula métricas en Decimal, 0/0 -> 0.00, excluye INVALID y preserva severidades tras RESOLVED."""
    _, val_svc, def_svc, exe_svc = _make_stack()

    # Repositorio vacío -> pass_rate = 0.00 sin ZeroDivisionError
    empty = exe_svc.get_dashboard_metrics()
    assert empty.total_trades == 0
    assert empty.total_executions == 0
    assert empty.pass_rate == Decimal("0.00")
    assert dict(empty.severity_distribution) == {
        DefectSeverity.CRITICAL: 0,
        DefectSeverity.HIGH: 0,
        DefectSeverity.MEDIUM: 0,
        DefectSeverity.LOW: 0,
    }
    with pytest.raises(TypeError):
        empty.severity_distribution[DefectSeverity.CRITICAL] = 99  # type: ignore[index]

    _register_eurusd(val_svc)
    # Solo INVALID -> pass_rate sigue siendo 0.00
    exe_svc.run_validation("FX-EURUSD-0001", "bad-input")
    only_inv = exe_svc.get_dashboard_metrics()
    assert only_inv.invalid_count == 1
    assert only_inv.pass_rate == Decimal("0.00")

    # 1 FAIL (CRITICAL) + 2 PASS -> 2 / 3 * 100 = 66.67 % (ROUND_HALF_UP), excluyendo el INVALID
    fail_run = exe_svc.run_validation("FX-EURUSD-0001", "111000.00")
    exe_svc.run_validation("FX-EURUSD-0001", "110000.00")
    exe_svc.run_validation("FX-EURUSD-0001", "110000.01")

    assert fail_run.defect is not None
    def_svc.transition_status(fail_run.defect.defect_id, DefectStatus.IN_PROGRESS)
    def_svc.transition_status(fail_run.defect.defect_id, DefectStatus.RESOLVED)

    metrics = exe_svc.get_dashboard_metrics()
    assert metrics.total_trades == 1
    assert metrics.total_executions == 4
    assert metrics.pass_count == 2
    assert metrics.fail_count == 1
    assert metrics.invalid_count == 1
    assert metrics.pass_rate == Decimal("66.67")
    assert metrics.open_defects == 0
    assert metrics.in_progress_defects == 0
    assert metrics.resolved_defects == 1
    assert metrics.active_defects == 0
    # severity_distribution agrega todos los defectos persistidos (incluso tras RESOLVED)
    assert metrics.severity_distribution[DefectSeverity.CRITICAL] == 1


@pytest.mark.req(
    "fase-2-servicios-de-aplicacion:6.4",
    "fase-2-servicios-de-aplicacion:NFR-1",
    "fase-2-servicios-de-aplicacion:NFR-2",
)
def test_execution_service_seed_reference_scenario_idempotency_reset_and_latency() -> (
    None
):
    """Verifica seed idempotente (antes y tras RESOLVED), reset=True, guardas TypeError y < 100 ms."""
    repo, val_svc, def_svc, exe_svc = _make_stack()

    start = time.perf_counter()
    seeded1 = exe_svc.seed_reference_scenario(val_svc)
    elapsed_ms = (time.perf_counter() - start) * 1000
    assert elapsed_ms < 100.0

    assert seeded1.was_reset is False
    assert seeded1.trade.trade_id == REFERENCE_TRADE_ID
    assert seeded1.trade.trade_date == REFERENCE_TRADE_DATE
    assert seeded1.execution.status is ExecutionStatus.FAIL
    assert seeded1.execution.difference == Decimal("1000.00")
    assert seeded1.defect.defect_id == "DEF-0001"
    assert seeded1.defect.severity is DefectSeverity.CRITICAL

    # Idempotente antes de resolver
    seeded2 = exe_svc.seed_reference_scenario(val_svc)
    assert seeded2 == seeded1
    assert len(exe_svc.list_executions()) == 1
    assert len(def_svc.list_defects()) == 1

    # Idempotente incluso tras retest PASS y cierre RESOLVED
    exe_svc.run_validation(REFERENCE_TRADE_ID, "110000.00", REFERENCE_TOLERANCE)
    def_svc.transition_status("DEF-0001", DefectStatus.IN_PROGRESS)
    def_svc.transition_status("DEF-0001", DefectStatus.RESOLVED)
    seeded_after_resolve = exe_svc.seed_reference_scenario(val_svc)
    assert seeded_after_resolve.defect.status is DefectStatus.RESOLVED
    assert len(exe_svc.list_executions()) == 2

    # reset=True limpia y reconstruye desde cero (EXE-0001, DEF-0001 OPEN)
    reset_res = exe_svc.seed_reference_scenario(val_svc, reset=True)
    assert reset_res.was_reset is True
    assert reset_res.execution.execution_id == "EXE-0001"
    assert reset_res.defect.defect_id == "DEF-0001"
    assert reset_res.defect.status is DefectStatus.OPEN
    assert len(exe_svc.list_executions()) == 1

    # Trade existente sin ejecuciones previas -> completa la siembra sin duplicar trade
    repo.clear_all()
    _register_eurusd(val_svc, REFERENCE_TRADE_ID)
    partial_res = exe_svc.seed_reference_scenario(val_svc)
    assert (
        partial_res.execution.system_generated_quote_amount
        == REFERENCE_SIMULATED_AMOUNT
    )
    assert len(val_svc.list_trades()) == 1

    # Guardas de reset=True cuando puertos son instancias separadas o no ResettableRepository
    repo_a = InMemoryFXQARepository()
    repo_b = InMemoryFXQARepository()
    def_sep = DefectService(repo_b, repo_b)
    exe_sep = ExecutionService(repo_a, repo_b, def_sep)
    with pytest.raises(TypeError, match="instancias separadas"):
        exe_sep.seed_reference_scenario(ValidationService(repo_a), reset=True)
    with pytest.raises(TypeError, match="ResettableRepository"):
        exe_sep.seed_reference_scenario(
            ValidationService(repo_a),
            reset=True,
            resettable_repo="not-a-repo",  # type: ignore[arg-type]
        )

    class NonResettableRepo(InMemoryFXQARepository):
        clear_all = None  # type: ignore[assignment]

    nr = NonResettableRepo()
    nr_def = DefectService(nr, nr)
    nr_exe = ExecutionService(nr, nr, nr_def)
    with pytest.raises(TypeError, match="ResettableRepository"):
        nr_exe.seed_reference_scenario(ValidationService(nr), reset=True)


@pytest.mark.req(
    "fase-2-servicios-de-aplicacion:2.1",
    "fase-2-servicios-de-aplicacion:2.5",
    "fase-2-servicios-de-aplicacion:3.2",
    "fase-2-servicios-de-aplicacion:3.4",
    "fase-2-servicios-de-aplicacion:NFR-1",
)
def test_property_2_append_only_immutable_execution_history() -> None:
    """Property 2: k validaciones mixtas (PASS/FAIL/INVALID) crecen +1 y nunca mutan el historial."""
    rng = random.Random(20261202)
    _, val_svc, _, exe_svc = _make_stack()
    _register_eurusd(val_svc, "FX-P2-01")
    _register_eurusd(val_svc, "FX-P2-02")

    recorded: list[Any] = []
    for step in range(40):
        tid = rng.choice(["FX-P2-01", "FX-P2-02"])
        mode = rng.choice(["pass", "fail", "invalid_amount", "invalid_tol"])
        if mode == "pass":
            res = exe_svc.run_validation(tid, "110000.00", "0.01")
        elif mode == "fail":
            res = exe_svc.run_validation(tid, f"{110050 + step}.00", "0.01")
        elif mode == "invalid_amount":
            res = exe_svc.run_validation(tid, "corrupt", "0.01")
        else:
            res = exe_svc.run_validation(tid, "110000.00", "-1")

        recorded.append(res.execution)
        all_execs = exe_svc.list_executions()
        assert len(all_execs) == len(recorded)
        assert all_execs == recorded
        assert len({e.execution_id for e in all_execs}) == len(recorded)


@pytest.mark.req(
    "fase-2-servicios-de-aplicacion:6.1",
    "fase-2-servicios-de-aplicacion:6.2",
    "fase-2-servicios-de-aplicacion:6.3",
    "fase-2-servicios-de-aplicacion:NFR-1",
)
def test_property_5_dashboard_pass_rate_invariants() -> None:
    """Property 5: pass_rate cuantizado 0.01 en [0.00, 100.00], 0.00 si P+F=0 e invariante ante INVALID."""
    rng = random.Random(20261203)
    for trial in range(25):
        _, val_svc, _, exe_svc = _make_stack(clock_start_minute=trial * 100)
        _register_eurusd(val_svc, f"FX-P5-{trial:02d}")
        tid = f"FX-P5-{trial:02d}"

        p_count = rng.randint(0, 6)
        f_count = rng.randint(0, 6)
        for _ in range(p_count):
            exe_svc.run_validation(tid, "110000.00", "0.01")
        for _ in range(f_count):
            exe_svc.run_validation(tid, "111000.00", "0.01")

        before = exe_svc.get_dashboard_metrics()
        assert Decimal("0.00") <= before.pass_rate <= Decimal("100.00")
        assert before.pass_rate.as_tuple().exponent == -2
        if p_count + f_count == 0:
            assert before.pass_rate == Decimal("0.00")

        # Agregar ejecuciones INVALID aleatorias nunca cambia pass_rate
        extra_invalid = rng.randint(1, 5)
        for _ in range(extra_invalid):
            exe_svc.run_validation(tid, "not-numeric", "0.01")

        after = exe_svc.get_dashboard_metrics()
        assert after.pass_rate == before.pass_rate
        assert after.invalid_count == before.invalid_count + extra_invalid


@pytest.mark.req(
    "fase-2-servicios-de-aplicacion:3.2",
    "fase-2-servicios-de-aplicacion:3.3",
    "fase-2-servicios-de-aplicacion:4.3",
    "fase-2-servicios-de-aplicacion:6.4",
    "fase-2-servicios-de-aplicacion:NFR-1",
    "fase-2-servicios-de-aplicacion:NFR-4",
)
def test_execution_service_hardening_edge_cases_explanation_cap_both_invalid_and_explicit_reset() -> (
    None
):
    """Cubre cota <=500 de explanation, BR-08+BR-09 simultáneos, PASS tras RESOLVED y resettable_repo explícito."""
    repo, val_svc, def_svc, exe_svc = _make_stack()
    _register_eurusd(val_svc)

    # 1. Payload gigante en amount -> tanto raw_input como explanation acotados a <= 500 chars
    huge_invalid = "Z" * 2000
    res_huge = exe_svc.run_validation("FX-EURUSD-0001", huge_invalid, "0.01")
    assert res_huge.execution.status is ExecutionStatus.INVALID
    assert res_huge.execution.rule_code == "BR-08"
    assert res_huge.execution.raw_input is not None
    assert len(res_huge.execution.raw_input) <= MAX_RAW_INPUT_LENGTH
    assert len(res_huge.execution.explanation) <= MAX_RAW_INPUT_LENGTH

    # 2. Ambos amount y tolerance inválidos -> precedencia BR-08 y ambos campos numéricos en None
    both_bad = exe_svc.run_validation("FX-EURUSD-0001", "bad-amt", "-0.50")
    assert both_bad.execution.status is ExecutionStatus.INVALID
    assert both_bad.execution.rule_code == "BR-08"
    assert both_bad.execution.system_generated_quote_amount is None
    assert both_bad.execution.tolerance is None
    assert both_bad.execution.difference is None

    # 3. PASS sobre trade cuyo único defecto ya está RESOLVED -> linked_defects=() y defecto intacto
    fail_run = exe_svc.run_validation("FX-EURUSD-0001", "111000.00", "0.01")
    assert fail_run.defect is not None
    def_svc.transition_status(fail_run.defect.defect_id, DefectStatus.IN_PROGRESS)
    exe_svc.run_validation("FX-EURUSD-0001", "110000.00", "0.01")
    closed = def_svc.transition_status(fail_run.defect.defect_id, DefectStatus.RESOLVED)

    post_pass = exe_svc.run_validation("FX-EURUSD-0001", "110000.00", "0.01")
    assert post_pass.linked_defects == ()
    assert def_svc.get_defect(closed.defect_id) == closed

    # 4. seed_reference_scenario(..., reset=True, resettable_repo=repo) en camino feliz explícito
    reset_explicit = exe_svc.seed_reference_scenario(
        val_svc, reset=True, resettable_repo=repo
    )
    assert reset_explicit.was_reset is True
    assert reset_explicit.trade.trade_id == REFERENCE_TRADE_ID
    assert reset_explicit.defect.defect_id == "DEF-0001"
    assert len(exe_svc.list_executions()) == 1
