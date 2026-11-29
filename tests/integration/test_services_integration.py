"""Pruebas de integración E2E de los 12 escenarios clave de QA contra JsonRepository real.

Opera exclusivamente sobre directorios efímeros tmp_path de Pytest (0 mocks, 0 escritura en data/).
"""

from __future__ import annotations

import os
import statistics
import time
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from fxqa.domain import (
    DefectPriority,
    DefectSeverity,
    DefectStatus,
    ExecutionStatus,
    ForwardSide,
)
from fxqa.repositories import JsonRepository
from fxqa.services import (
    REFERENCE_SIMULATED_AMOUNT,
    REFERENCE_TOLERANCE,
    REFERENCE_TRADE_ID,
    DefectService,
    ExecutionService,
    ValidationService,
)

REPO_ROOT = Path(__file__).resolve().parents[2]


def _snapshot_data_dir() -> dict[str, bytes] | None:
    data_dir = REPO_ROOT / "data"
    if not data_dir.exists():
        return None
    return {
        str(p.relative_to(data_dir)): p.read_bytes()
        for p in sorted(data_dir.rglob("*"))
        if p.is_file()
    }


def _build_real_stack(
    tmp_path: Path,
) -> tuple[JsonRepository, ValidationService, DefectService, ExecutionService]:
    tick = {"n": 0}

    def clock() -> datetime:
        ts = datetime(2026, 11, 29, 15, 0, 0, tzinfo=UTC) + timedelta(minutes=tick["n"])
        tick["n"] += 1
        return ts

    repo = JsonRepository(tmp_path)
    val_svc = ValidationService(repo)
    def_svc = DefectService(repo, repo, clock=clock)
    exe_svc = ExecutionService(repo, repo, def_svc, clock=clock)
    return repo, val_svc, def_svc, exe_svc


@pytest.mark.req(
    "fase-2-servicios-de-aplicacion:7.2",
    "fase-2-servicios-de-aplicacion:7.3",
    "fase-2-servicios-de-aplicacion:NFR-1",
    "fase-2-servicios-de-aplicacion:NFR-4",
)
def test_integration_12_key_financial_qa_scenarios_end_to_end_on_json_repository(
    tmp_path: Path,
) -> None:
    """Automatiza de punta a punta los 12 escenarios clave de QA contra JsonRepository real."""
    before_data = _snapshot_data_dir()
    repo, val_svc, def_svc, exe_svc = _build_real_stack(tmp_path)

    # Escenario 1: Registro de trades válidos BUY_BASE y SELL_BASE
    s1_buy = val_svc.register_trade_from_raw(
        trade_id="FX-EURUSD-0001",
        base_currency="EUR",
        quote_currency="USD",
        base_notional="100000.00",
        forward_rate="1.1000",
        trade_date="2026-11-28",
        settlement_date="2027-02-28",
        side="BUY_BASE",
    )
    s1_sell = val_svc.register_trade_from_raw(
        trade_id="FX-GBPUSD-0002",
        base_currency="GBP",
        quote_currency="USD",
        base_notional="50000.00",
        forward_rate="1.2550",
        trade_date="2026-11-28",
        settlement_date="2027-01-28",
        side="SELL_BASE",
    )
    assert s1_buy.is_valid is True and s1_buy.trade is not None
    assert s1_sell.is_valid is True and s1_sell.trade is not None
    assert s1_buy.trade.side is ForwardSide.BUY_BASE
    assert s1_sell.trade.side is ForwardSide.SELL_BASE

    # Escenario 2: Rechazo BR-01 duplicado y vacío (0 inválidos en trades.json)
    s2_dup = val_svc.register_trade_from_raw(
        trade_id="FX-EURUSD-0001",
        base_currency="EUR",
        quote_currency="USD",
        base_notional="100000.00",
        forward_rate="1.1000",
        trade_date="2026-11-28",
        settlement_date="2027-02-28",
        side="BUY_BASE",
    )
    s2_empty = val_svc.register_trade_from_raw(
        trade_id="   ",
        base_currency="EUR",
        quote_currency="USD",
        base_notional="100000.00",
        forward_rate="1.1000",
        trade_date="2026-11-28",
        settlement_date="2027-02-28",
        side="BUY_BASE",
    )
    assert s2_dup.status is ExecutionStatus.INVALID and s2_dup.rule_code == "BR-01"
    assert s2_empty.status is ExecutionStatus.INVALID and s2_empty.rule_code == "BR-01"

    # Escenario 3: Rechazo BR-02 / BR-03 (divisas iguales o fuera de catálogo)
    s3_same = val_svc.register_trade_from_raw(
        trade_id="FX-ERR-02",
        base_currency="USD",
        quote_currency="USD",
        base_notional="10000.00",
        forward_rate="1.0000",
        trade_date="2026-11-28",
        settlement_date="2027-01-28",
        side="BUY_BASE",
    )
    s3_unsup = val_svc.register_trade_from_raw(
        trade_id="FX-ERR-03",
        base_currency="JPY",
        quote_currency="USD",
        base_notional="10000.00",
        forward_rate="150.0000",
        trade_date="2026-11-28",
        settlement_date="2027-01-28",
        side="BUY_BASE",
    )
    assert s3_same.rule_code == "BR-02"
    assert s3_unsup.rule_code == "BR-03"

    # Escenario 4: Rechazo BR-04 / BR-05 (nominal o tasa <= 0)
    s4_notional = val_svc.register_trade_from_raw(
        trade_id="FX-ERR-04",
        base_currency="EUR",
        quote_currency="USD",
        base_notional="0",
        forward_rate="1.1000",
        trade_date="2026-11-28",
        settlement_date="2027-01-28",
        side="BUY_BASE",
    )
    s4_rate = val_svc.register_trade_from_raw(
        trade_id="FX-ERR-05",
        base_currency="EUR",
        quote_currency="USD",
        base_notional="10000.00",
        forward_rate="-1.1000",
        trade_date="2026-11-28",
        settlement_date="2027-01-28",
        side="BUY_BASE",
    )
    assert s4_notional.rule_code == "BR-04"
    assert s4_rate.rule_code == "BR-05"

    # Escenario 5: Rechazo BR-06 (settlement_date <= trade_date)
    s5_date = val_svc.register_trade_from_raw(
        trade_id="FX-ERR-06",
        base_currency="EUR",
        quote_currency="USD",
        base_notional="10000.00",
        forward_rate="1.1000",
        trade_date="2026-11-28",
        settlement_date="2026-11-28",
        side="BUY_BASE",
    )
    assert s5_date.rule_code == "BR-06"

    # Escenario 6: Rechazo BR-07 (side inválido)
    s6_side = val_svc.register_trade_from_raw(
        trade_id="FX-ERR-07",
        base_currency="EUR",
        quote_currency="USD",
        base_notional="10000.00",
        forward_rate="1.1000",
        trade_date="2026-11-28",
        settlement_date="2027-01-28",
        side="HOLD",
    )
    assert s6_side.rule_code == "BR-07"
    assert len(repo.list_trades()) == 2  # 0 trades inválidos persistidos

    # Escenario 7: Validación PASS dentro de tolerancia (<= 0.01) en FX-GBPUSD-0002 (50000 * 1.255 = 62750.00)
    s7_pass = exe_svc.run_validation("FX-GBPUSD-0002", "62750.01", "0.01")
    assert s7_pass.execution.status is ExecutionStatus.PASS
    assert s7_pass.execution.rule_code == "BR-10"
    assert s7_pass.execution.difference == Decimal("0.01")
    assert s7_pass.defect is None

    # Escenario 8: Validación FAIL / AMOUNT_MISMATCH en escenario EUR/USD y apertura automática DEF-0001
    s8_fail = exe_svc.run_validation("FX-EURUSD-0001", "111000.00", "0.01")
    assert s8_fail.execution.status is ExecutionStatus.FAIL
    assert s8_fail.execution.rule_code == "AMOUNT_MISMATCH"
    assert s8_fail.execution.difference == Decimal("1000.00")
    assert s8_fail.defect is not None
    assert s8_fail.defect.defect_id == "DEF-0001"
    assert s8_fail.defect.severity is DefectSeverity.CRITICAL
    assert s8_fail.defect.priority is DefectPriority.HIGH
    assert s8_fail.defect.status is DefectStatus.OPEN

    # Escenario 9: Deduplicación de defecto activo ante segundo FAIL del mismo (trade_id, rule_code)
    s9_fail2 = exe_svc.run_validation("FX-EURUSD-0001", "111500.00", "0.01")
    assert s9_fail2.defect is not None
    assert s9_fail2.defect.defect_id == "DEF-0001"
    assert s9_fail2.defect.execution_ids == (
        s8_fail.execution.execution_id,
        s9_fail2.execution.execution_id,
    )
    assert len(def_svc.list_defects()) == 1

    # Escenario 10: Evidencia INVALID en Testing Lab (BR-08 / BR-09) sin crear defecto
    s10_inv_amt = exe_svc.run_validation("FX-EURUSD-0001", "texto-invalido", "0.01")
    s10_inv_tol = exe_svc.run_validation("FX-EURUSD-0001", "110000.00", "-0.05")
    assert s10_inv_amt.execution.status is ExecutionStatus.INVALID
    assert s10_inv_amt.execution.rule_code == "BR-08"
    assert s10_inv_tol.execution.status is ExecutionStatus.INVALID
    assert s10_inv_tol.execution.rule_code == "BR-09"
    assert s10_inv_amt.defect is None and s10_inv_tol.defect is None
    assert len(def_svc.list_defects()) == 1

    # Escenario 11: Retest PASS con historial append-only intacto y cierre OPEN -> IN_PROGRESS -> RESOLVED
    def_svc.transition_status("DEF-0001", DefectStatus.IN_PROGRESS)
    s11_retest = exe_svc.run_validation("FX-EURUSD-0001", "110000.00", "0.01")
    assert s11_retest.execution.status is ExecutionStatus.PASS
    assert len(s11_retest.linked_defects) == 1
    d1_closed = def_svc.transition_status("DEF-0001", DefectStatus.RESOLVED)
    assert d1_closed.status is DefectStatus.RESOLVED
    assert s11_retest.execution.execution_id in d1_closed.execution_ids

    # Escenario 12: Nuevo FAIL posterior a defecto RESOLVED abre DEF-0002 OPEN sin reabrir DEF-0001
    s12_regression = exe_svc.run_validation("FX-EURUSD-0001", "112000.00", "0.01")
    assert s12_regression.defect is not None
    assert s12_regression.defect.defect_id == "DEF-0002"
    assert s12_regression.defect.status is DefectStatus.OPEN
    assert def_svc.get_defect("DEF-0001") == d1_closed

    # Recarga desde una instancia nueva de JsonRepository para verificar persistencia real en disco
    fresh_repo = JsonRepository(tmp_path)
    fresh_def = DefectService(fresh_repo, fresh_repo)
    fresh_exe = ExecutionService(fresh_repo, fresh_repo, fresh_def)
    metrics = fresh_exe.get_dashboard_metrics()
    assert metrics.total_trades == 2
    assert metrics.total_executions == 7
    assert metrics.pass_count == 2
    assert metrics.fail_count == 3
    assert metrics.invalid_count == 2
    assert metrics.pass_rate == Decimal("40.00")
    assert metrics.open_defects == 1
    assert metrics.resolved_defects == 1
    assert metrics.severity_distribution[DefectSeverity.CRITICAL] == 2
    assert _snapshot_data_dir() == before_data


@pytest.mark.req(
    "fase-2-servicios-de-aplicacion:6.4",
    "fase-2-servicios-de-aplicacion:7.3",
    "fase-2-servicios-de-aplicacion:NFR-1",
    "fase-2-servicios-de-aplicacion:NFR-2",
)
def test_integration_seed_reset_and_end_to_end_latency_benchmark(
    tmp_path: Path,
) -> None:
    """Verifica seed_reference_scenario(reset=True) y mediana de latencia E2E (<100ms local / <500ms CI)."""
    before_data = _snapshot_data_dir()
    durations_ms: list[float] = []

    for run_idx in range(5):
        run_dir = tmp_path / f"bench_{run_idx}"
        _, val_svc, def_svc, exe_svc = _build_real_stack(run_dir)

        start = time.perf_counter()
        seeded = exe_svc.seed_reference_scenario(val_svc)
        retest = exe_svc.run_validation(
            REFERENCE_TRADE_ID, "110000.00", REFERENCE_TOLERANCE
        )
        def_svc.transition_status(seeded.defect.defect_id, DefectStatus.IN_PROGRESS)
        def_svc.transition_status(seeded.defect.defect_id, DefectStatus.RESOLVED)
        metrics = exe_svc.get_dashboard_metrics()
        elapsed_ms = (time.perf_counter() - start) * 1000
        durations_ms.append(elapsed_ms)

        assert retest.execution.status is ExecutionStatus.PASS
        assert metrics.pass_rate == Decimal("50.00")

        # Verificar reset=True sobre disco real
        reset_res = exe_svc.seed_reference_scenario(val_svc, reset=True)
        assert reset_res.was_reset is True
        assert (
            reset_res.execution.system_generated_quote_amount
            == REFERENCE_SIMULATED_AMOUNT
        )
        assert reset_res.defect.defect_id == "DEF-0001"
        assert reset_res.defect.status is DefectStatus.OPEN
        assert len(exe_svc.list_executions()) == 1

    median_ms = statistics.median(durations_ms)
    limit_ms = 500.0 if os.getenv("CI") else 100.0
    assert median_ms < limit_ms, (
        f"Mediana E2E ({median_ms:.2f} ms) superó el límite {limit_ms:.0f} ms: {durations_ms}"
    )
    assert _snapshot_data_dir() == before_data
