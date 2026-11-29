"""Pruebas unitarias y Properties 3 y 4 para DefectService (Fase 2, 0 I/O de disco)."""

from __future__ import annotations

import random
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from fxqa.domain import (
    DefectNotFoundError,
    DefectPriority,
    DefectSeverity,
    DefectStatus,
    DefectValidationError,
    ExecutionStatus,
    ForwardSide,
    InvalidDefectTransitionError,
    InvalidExecutionError,
    TradeSnapshot,
    ValidationExecution,
)
from fxqa.services.defect_service import DefectService
from tests.unit._in_memory_repo import InMemoryFXQARepository


def _snapshot() -> TradeSnapshot:
    return TradeSnapshot(
        base_currency="EUR",
        quote_currency="USD",
        side=ForwardSide.BUY_BASE,
        base_notional=Decimal("100000.00"),
        forward_rate=Decimal("1.1000"),
    )


def _make_execution(
    execution_id: str = "EXE-0001",
    *,
    trade_id: str = "FX-EURUSD-0001",
    status: ExecutionStatus = ExecutionStatus.FAIL,
    rule_code: str = "AMOUNT_MISMATCH",
    expected: Decimal = Decimal("110000.00"),
    generated: Decimal | None = Decimal("111000.00"),
    tolerance: Decimal | None = Decimal("0.01"),
    difference: Decimal | None = Decimal("1000.00"),
    explanation: str = "Desviación detectada.",
    minute_offset: int = 0,
) -> ValidationExecution:
    return ValidationExecution(
        execution_id=execution_id,
        trade_id=trade_id,
        trade_snapshot=_snapshot(),
        expected_quote_amount=expected,
        system_generated_quote_amount=generated,
        tolerance=tolerance,
        difference=difference,
        status=status,
        rule_code=rule_code,
        explanation=explanation,
        executed_at=datetime(2026, 11, 29, 12, 0, 0, tzinfo=UTC)
        + timedelta(minutes=minute_offset),
    )


def _fixed_clock(minute_offset: int = 0) -> datetime:
    return datetime(2026, 11, 29, 13, 0, 0, tzinfo=UTC) + timedelta(
        minutes=minute_offset
    )


@pytest.mark.req(
    "fase-2-servicios-de-aplicacion:4.1",
    "fase-2-servicios-de-aplicacion:NFR-1",
)
def test_defect_service_record_failed_execution_opens_new_defect_with_adr0005_severity() -> (
    None
):
    """Abre un nuevo defecto DEF-0001 OPEN con severidad/prioridad automática y UTC."""
    repo = InMemoryFXQARepository()
    service = DefectService(repo, repo, clock=lambda: _fixed_clock(0))
    exe = repo.append_execution(_make_execution(execution_id=""))

    defect = service.record_failed_execution(exe)

    assert defect.defect_id == "DEF-0001"
    assert defect.trade_id == "FX-EURUSD-0001"
    assert defect.rule_code == "AMOUNT_MISMATCH"
    assert defect.status is DefectStatus.OPEN
    assert defect.severity is DefectSeverity.CRITICAL
    assert defect.priority is DefectPriority.HIGH
    assert defect.initial_execution_id == "EXE-0001"
    assert defect.latest_execution_id == "EXE-0001"
    assert defect.execution_ids == ("EXE-0001",)
    assert defect.difference == Decimal("1000.00")
    assert defect.created_at == _fixed_clock(0)
    assert defect.updated_at == _fixed_clock(0)
    assert service.get_defect("DEF-0001") == defect
    assert service.get_defect("DEF-9999") is None


@pytest.mark.req(
    "fase-2-servicios-de-aplicacion:4.2",
    "fase-2-servicios-de-aplicacion:NFR-1",
)
def test_defect_service_deduplicates_active_defects_and_preserves_analyst_metadata() -> (
    None
):
    """Deduplica fallos repetidos en OPEN e IN_PROGRESS preservando severity/priority/description/created_at."""
    tick = {"n": 0}

    def clock() -> datetime:
        ts = _fixed_clock(tick["n"])
        tick["n"] += 1
        return ts

    repo = InMemoryFXQARepository()
    service = DefectService(repo, repo, clock=clock)

    exe1 = repo.append_execution(_make_execution(execution_id="", minute_offset=0))
    d1 = service.record_failed_execution(exe1)

    # Analista personaliza severidad, prioridad y nota, y pasa a IN_PROGRESS
    d1_edited = service.update_defect_details(
        d1.defect_id,
        severity=DefectSeverity.MEDIUM,
        priority=DefectPriority.LOW,
        description="Nota personalizada del analista.",
    )
    d1_in_progress = service.transition_status(
        d1_edited.defect_id, DefectStatus.IN_PROGRESS
    )

    # Segundo FAIL del mismo (trade_id, rule_code) -> deduplica sin crear DEF-0002
    exe2 = repo.append_execution(
        _make_execution(
            execution_id="",
            generated=Decimal("112500.00"),
            difference=Decimal("2500.00"),
            minute_offset=5,
        )
    )
    d2 = service.record_failed_execution(exe2)

    assert d2.defect_id == d1.defect_id == "DEF-0001"
    assert len(service.list_defects()) == 1
    assert d2.status is DefectStatus.IN_PROGRESS
    assert d2.execution_ids == ("EXE-0001", "EXE-0002")
    assert d2.latest_execution_id == "EXE-0002"
    assert d2.actual_amount == Decimal("112500.00")
    assert d2.difference == Decimal("2500.00")
    assert d2.severity is DefectSeverity.MEDIUM
    assert d2.priority is DefectPriority.LOW
    assert d2.description == "Nota personalizada del analista."
    assert d2.created_at == d1.created_at
    assert d2.updated_at is not None and d1_in_progress.updated_at is not None
    assert d2.updated_at > d1_in_progress.updated_at

    # Idempotencia: re-registrar el mismo execution_id no duplica la tupla execution_ids
    d2_idem = service.record_failed_execution(exe2)
    assert d2_idem.execution_ids == ("EXE-0001", "EXE-0002")


@pytest.mark.req(
    "fase-2-servicios-de-aplicacion:4.3",
    "fase-2-servicios-de-aplicacion:NFR-1",
)
def test_defect_service_link_pass_retest_appends_id_without_mutating_status_or_amounts() -> (
    None
):
    """link_pass_retest solo adjunta execution_id/latest/updated_at; preserva status, montos y metadata (D7)."""
    tick = {"n": 0}

    def clock() -> datetime:
        ts = _fixed_clock(tick["n"])
        tick["n"] += 1
        return ts

    repo = InMemoryFXQARepository()
    service = DefectService(repo, repo, clock=clock)

    fail_exe = repo.append_execution(_make_execution(execution_id="", minute_offset=0))
    defect = service.record_failed_execution(fail_exe)

    pass_exe = repo.append_execution(
        _make_execution(
            execution_id="",
            status=ExecutionStatus.PASS,
            rule_code="BR-10",
            generated=Decimal("110000.00"),
            difference=Decimal("0.00"),
            explanation="Dentro de tolerancia.",
            minute_offset=5,
        )
    )
    linked = service.link_pass_retest(pass_exe)

    assert len(linked) == 1
    updated = linked[0]
    assert updated.defect_id == defect.defect_id
    assert updated.status is DefectStatus.OPEN
    assert updated.execution_ids == ("EXE-0001", "EXE-0002")
    assert updated.latest_execution_id == "EXE-0002"
    assert updated.expected_amount == Decimal("110000.00")
    assert updated.actual_amount == Decimal("111000.00")
    assert updated.difference == Decimal("1000.00")
    assert updated.severity is defect.severity
    assert updated.priority is defect.priority
    assert updated.description == defect.description
    assert updated.created_at == defect.created_at
    assert updated.updated_at is not None and defect.updated_at is not None
    assert updated.updated_at > defect.updated_at

    # Idempotente si se vuelve a invocar con el mismo retest PASS
    linked_again = service.link_pass_retest(pass_exe)
    assert linked_again[0].execution_ids == ("EXE-0001", "EXE-0002")


@pytest.mark.req(
    "fase-2-servicios-de-aplicacion:4.4",
    "fase-2-servicios-de-aplicacion:5.1",
    "fase-2-servicios-de-aplicacion:5.2",
    "fase-2-servicios-de-aplicacion:NFR-1",
)
def test_defect_service_resolved_defect_is_not_reopened_and_new_fail_opens_def0002() -> (
    None
):
    """Tras OPEN -> IN_PROGRESS -> RESOLVED con retest PASS, un nuevo FAIL crea DEF-0002 OPEN."""
    repo = InMemoryFXQARepository()
    service = DefectService(repo, repo, clock=lambda: _fixed_clock(1))

    exe1 = repo.append_execution(_make_execution(execution_id="", minute_offset=0))
    d1 = service.record_failed_execution(exe1)

    d1_ip = service.transition_status(d1.defect_id, DefectStatus.IN_PROGRESS)
    assert d1_ip.status is DefectStatus.IN_PROGRESS

    # Retest PASS (sin llamar link_pass_retest antes: transition_status debe adjuntarlo automáticamente)
    exe2 = repo.append_execution(
        _make_execution(
            execution_id="",
            status=ExecutionStatus.PASS,
            rule_code="BR-10",
            generated=Decimal("110000.00"),
            difference=Decimal("0.00"),
            minute_offset=2,
        )
    )
    d1_resolved = service.transition_status(d1.defect_id, DefectStatus.RESOLVED)
    assert d1_resolved.status is DefectStatus.RESOLVED
    assert d1_resolved.execution_ids == ("EXE-0001", exe2.execution_id)
    assert d1_resolved.latest_execution_id == exe2.execution_id

    # Nuevo FAIL posterior al cierre -> crea DEF-0002 OPEN y deja DEF-0001 intacto
    exe3 = repo.append_execution(_make_execution(execution_id="", minute_offset=5))
    d2 = service.record_failed_execution(exe3)

    assert d2.defect_id == "DEF-0002"
    assert d2.status is DefectStatus.OPEN
    assert d2.execution_ids == ("EXE-0003",)
    assert service.get_defect("DEF-0001") == d1_resolved
    assert len(service.list_defects(status=DefectStatus.RESOLVED)) == 1
    assert len(service.list_defects(status=DefectStatus.OPEN)) == 1


@pytest.mark.req(
    "fase-2-servicios-de-aplicacion:5.3",
    "fase-2-servicios-de-aplicacion:NFR-1",
)
def test_defect_service_blocks_illegal_transitions_regression_after_pass_and_fail_closed() -> (
    None
):
    """Bloquea saltos de estado, cierre sin PASS posterior al último FAIL y fallo ausente (fail-closed)."""
    repo = InMemoryFXQARepository()
    service = DefectService(repo, repo, clock=lambda: _fixed_clock(0))

    exe1 = repo.append_execution(_make_execution(execution_id="", minute_offset=0))
    defect = service.record_failed_execution(exe1)

    # OPEN -> RESOLVED directo prohibido
    with pytest.raises(InvalidDefectTransitionError):
        service.transition_status(defect.defect_id, DefectStatus.RESOLVED)
    # OPEN -> OPEN prohibido y tipo inválido prohibido
    with pytest.raises(InvalidDefectTransitionError):
        service.transition_status(defect.defect_id, DefectStatus.OPEN)
    with pytest.raises(InvalidDefectTransitionError):
        service.transition_status(defect.defect_id, "RESOLVED")  # type: ignore[arg-type]

    # Pasar a IN_PROGRESS e intentar RESOLVED sin ningún retest PASS
    service.transition_status(defect.defect_id, DefectStatus.IN_PROGRESS)
    with pytest.raises(InvalidDefectTransitionError):
        service.transition_status(defect.defect_id, DefectStatus.RESOLVED)
    # IN_PROGRESS -> OPEN prohibido
    with pytest.raises(InvalidDefectTransitionError):
        service.transition_status(defect.defect_id, DefectStatus.OPEN)

    # Ciclo FAIL (#1) -> PASS (#2) -> FAIL (#3): NO puede cerrar usando el viejo PASS (#2)
    exe2_pass = repo.append_execution(
        _make_execution(
            execution_id="",
            status=ExecutionStatus.PASS,
            rule_code="BR-10",
            generated=Decimal("110000.00"),
            difference=Decimal("0.00"),
            minute_offset=2,
        )
    )
    service.link_pass_retest(exe2_pass)
    exe3_fail = repo.append_execution(_make_execution(execution_id="", minute_offset=4))
    service.record_failed_execution(exe3_fail)

    with pytest.raises(InvalidDefectTransitionError, match="retest PASS"):
        service.transition_status(defect.defect_id, DefectStatus.RESOLVED)

    # Nuevo PASS (#4) después de FAIL (#3) sí permite cerrar y luego bloquear reapertura
    repo.append_execution(
        _make_execution(
            execution_id="",
            status=ExecutionStatus.PASS,
            rule_code="BR-10",
            generated=Decimal("110000.00"),
            difference=Decimal("0.00"),
            minute_offset=6,
        )
    )
    closed = service.transition_status(defect.defect_id, DefectStatus.RESOLVED)
    assert closed.status is DefectStatus.RESOLVED

    for target in (DefectStatus.OPEN, DefectStatus.IN_PROGRESS, DefectStatus.RESOLVED):
        with pytest.raises(InvalidDefectTransitionError):
            service.transition_status(defect.defect_id, target)

    # Caso fail-closed (D3): defecto cuyo FAIL no existe en ExecutionRepository
    orphan_repo = InMemoryFXQARepository()
    orphan_svc = DefectService(orphan_repo, orphan_repo, clock=lambda: _fixed_clock(0))
    orphan_exe = _make_execution(execution_id="EXE-GHOST")
    orphan_defect = orphan_svc.record_failed_execution(orphan_exe)
    orphan_svc.transition_status(orphan_defect.defect_id, DefectStatus.IN_PROGRESS)
    orphan_repo.append_execution(
        _make_execution(
            execution_id="EXE-PASS-ONLY",
            status=ExecutionStatus.PASS,
            rule_code="BR-10",
            generated=Decimal("110000.00"),
            difference=Decimal("0.00"),
        )
    )
    with pytest.raises(InvalidDefectTransitionError, match="fail-closed"):
        orphan_svc.transition_status(orphan_defect.defect_id, DefectStatus.RESOLVED)


@pytest.mark.req(
    "fase-2-servicios-de-aplicacion:5.4",
    "fase-2-servicios-de-aplicacion:5.5",
    "fase-2-servicios-de-aplicacion:NFR-1",
    "fase-2-servicios-de-aplicacion:NFR-4",
)
def test_defect_service_update_details_and_defensive_guards() -> None:
    """Verifica edición válida de metadata y rechazo de >500 chars, tipos inválidos, IDs ausentes y guardas."""
    repo = InMemoryFXQARepository()
    service = DefectService(repo, repo, clock=lambda: _fixed_clock(0))

    # Guardas en record_failed_execution y link_pass_retest
    pass_exe = _make_execution(
        execution_id="EXE-P1",
        status=ExecutionStatus.PASS,
        rule_code="BR-10",
        generated=Decimal("110000.00"),
        difference=Decimal("0.00"),
    )
    with pytest.raises(InvalidExecutionError):
        service.record_failed_execution(pass_exe)
    with pytest.raises(InvalidExecutionError):
        service.record_failed_execution(_make_execution(execution_id=""))
    with pytest.raises(InvalidExecutionError):
        service.link_pass_retest(_make_execution(execution_id="EXE-F1"))
    with pytest.raises(InvalidExecutionError):
        service.link_pass_retest(
            _make_execution(
                execution_id="",
                status=ExecutionStatus.PASS,
                rule_code="BR-10",
                generated=Decimal("110000.00"),
                difference=Decimal("0.00"),
            )
        )

    # Reloj inválido (naive) debe fallar explícitamente
    bad_clock_svc = DefectService(
        repo, repo, clock=lambda: datetime(2026, 11, 29, 13, 0, 0)
    )
    with pytest.raises(DefectValidationError, match="UTC"):
        bad_clock_svc.record_failed_execution(_make_execution(execution_id="EXE-F2"))

    # IDs inexistentes en transition_status y update_defect_details
    with pytest.raises(DefectNotFoundError):
        service.transition_status("DEF-NOPE", DefectStatus.IN_PROGRESS)
    with pytest.raises(DefectNotFoundError):
        service.update_defect_details("DEF-NOPE", description="hola")

    # Edición válida y rechazos de validación sin mutar
    exe = repo.append_execution(_make_execution(execution_id=""))
    created = service.record_failed_execution(exe)
    updated = service.update_defect_details(
        created.defect_id,
        severity=DefectSeverity.LOW,
        priority=DefectPriority.MEDIUM,
        description="D" * 500,
    )
    assert updated.severity is DefectSeverity.LOW
    assert updated.priority is DefectPriority.MEDIUM
    assert updated.description == "D" * 500
    assert updated.execution_ids == created.execution_ids

    with pytest.raises(DefectValidationError, match="500"):
        service.update_defect_details(created.defect_id, description="E" * 501)
    with pytest.raises(DefectValidationError, match="description"):
        service.update_defect_details(created.defect_id, description=123)  # type: ignore[arg-type]
    with pytest.raises(DefectValidationError, match="severity"):
        service.update_defect_details(created.defect_id, severity="HIGH")  # type: ignore[arg-type]
    with pytest.raises(DefectValidationError, match="priority"):
        service.update_defect_details(created.defect_id, priority="LOW")  # type: ignore[arg-type]

    assert service.get_defect(created.defect_id) == updated


@pytest.mark.req(
    "fase-2-servicios-de-aplicacion:4.1",
    "fase-2-servicios-de-aplicacion:4.2",
    "fase-2-servicios-de-aplicacion:4.4",
    "fase-2-servicios-de-aplicacion:NFR-1",
)
def test_property_3_active_defect_uniqueness_and_post_resolution_isolation() -> None:
    """Property 3: máx 1 defecto activo por (trade_id, rule_code) y aislamiento tras RESOLVED."""
    rng = random.Random(20261130)
    repo = InMemoryFXQARepository()
    service = DefectService(repo, repo, clock=lambda: _fixed_clock(0))
    trade_ids = ["FX-P3-A", "FX-P3-B", "FX-P3-C"]
    resolved_snapshots: dict[str, object] = {}

    for step in range(45):
        trade_id = rng.choice(trade_ids)
        action = rng.choice(["fail", "fail", "pass_and_maybe_close"])

        if action == "fail":
            diff = Decimal(f"{rng.randint(1, 2000)}.00")
            exe = repo.append_execution(
                _make_execution(
                    execution_id="",
                    trade_id=trade_id,
                    generated=Decimal("110000.00") + diff,
                    difference=diff,
                    minute_offset=step,
                )
            )
            service.record_failed_execution(exe)
        else:
            pass_exe = repo.append_execution(
                _make_execution(
                    execution_id="",
                    trade_id=trade_id,
                    status=ExecutionStatus.PASS,
                    rule_code="BR-10",
                    generated=Decimal("110000.00"),
                    difference=Decimal("0.00"),
                    minute_offset=step,
                )
            )
            service.link_pass_retest(pass_exe)
            actives = [
                d
                for d in service.list_defects(trade_id=trade_id)
                if d.status in {DefectStatus.OPEN, DefectStatus.IN_PROGRESS}
            ]
            if actives:
                target = actives[0]
                if target.status is DefectStatus.OPEN:
                    service.transition_status(
                        target.defect_id, DefectStatus.IN_PROGRESS
                    )
                closed = service.transition_status(
                    target.defect_id, DefectStatus.RESOLVED
                )
                resolved_snapshots[closed.defect_id] = closed

        # Invariante Property 3 en cada paso
        for tid in trade_ids:
            actives = [
                d
                for d in service.list_defects(trade_id=tid)
                if d.status in {DefectStatus.OPEN, DefectStatus.IN_PROGRESS}
            ]
            assert len(actives) <= 1
            if actives:
                assert len(actives[0].execution_ids) == len(
                    set(actives[0].execution_ids)
                )
        for closed_id, snapshot in resolved_snapshots.items():
            assert service.get_defect(closed_id) == snapshot


@pytest.mark.req(
    "fase-2-servicios-de-aplicacion:5.1",
    "fase-2-servicios-de-aplicacion:5.2",
    "fase-2-servicios-de-aplicacion:5.3",
    "fase-2-servicios-de-aplicacion:NFR-1",
)
def test_property_4_strict_defect_lifecycle_state_machine() -> None:
    """Property 4: solo OPEN->IN_PROGRESS e IN_PROGRESS->RESOLVED (con PASS posterior) tienen éxito."""
    rng = random.Random(20261201)
    all_statuses = [DefectStatus.OPEN, DefectStatus.IN_PROGRESS, DefectStatus.RESOLVED]

    for trial in range(25):
        repo = InMemoryFXQARepository()
        fixed_ts = _fixed_clock(trial)
        service = DefectService(repo, repo, clock=lambda ts=fixed_ts: ts)
        trade_id = f"FX-P4-{trial:02d}"

        fail_exe = repo.append_execution(
            _make_execution(execution_id="", trade_id=trade_id, minute_offset=0)
        )
        defect = service.record_failed_execution(fail_exe)
        has_later_pass = False

        for step in range(1, 10):
            if rng.random() < 0.35:
                pass_exe = repo.append_execution(
                    _make_execution(
                        execution_id="",
                        trade_id=trade_id,
                        status=ExecutionStatus.PASS,
                        rule_code="BR-10",
                        generated=Decimal("110000.00"),
                        difference=Decimal("0.00"),
                        minute_offset=step,
                    )
                )
                service.link_pass_retest(pass_exe)
                has_later_pass = True

            current = service.get_defect(defect.defect_id)
            assert current is not None
            target = rng.choice(all_statuses)
            expected_allowed = (
                current.status is DefectStatus.OPEN
                and target is DefectStatus.IN_PROGRESS
            ) or (
                current.status is DefectStatus.IN_PROGRESS
                and target is DefectStatus.RESOLVED
                and has_later_pass
            )

            if expected_allowed:
                updated = service.transition_status(defect.defect_id, target)
                assert updated.status is target
            else:
                with pytest.raises(InvalidDefectTransitionError):
                    service.transition_status(defect.defect_id, target)
                assert service.get_defect(defect.defect_id) == current


@pytest.mark.req(
    "fase-2-servicios-de-aplicacion:4.2",
    "fase-2-servicios-de-aplicacion:4.3",
    "fase-2-servicios-de-aplicacion:5.5",
    "fase-2-servicios-de-aplicacion:NFR-1",
)
def test_defect_service_strict_idempotency_and_list_defects_status_validation() -> None:
    """Re-enviar un execution_id ya vinculado no retrocede el defecto; list_defects valida status."""
    tick = {"n": 0}

    def clock() -> datetime:
        ts = _fixed_clock(tick["n"])
        tick["n"] += 1
        return ts

    repo = InMemoryFXQARepository()
    service = DefectService(repo, repo, clock=clock)

    exe1 = repo.append_execution(
        _make_execution(
            execution_id="",
            generated=Decimal("111000.00"),
            difference=Decimal("1000.00"),
            minute_offset=0,
        )
    )
    exe2 = repo.append_execution(
        _make_execution(
            execution_id="",
            generated=Decimal("112500.00"),
            difference=Decimal("2500.00"),
            minute_offset=2,
        )
    )
    service.record_failed_execution(exe1)
    after_exe2 = service.record_failed_execution(exe2)

    # Re-enviar exe1 antiguo NO debe retroceder latest_execution_id, actual_amount ni updated_at
    replayed_fail = service.record_failed_execution(exe1)
    assert replayed_fail == after_exe2
    assert replayed_fail.latest_execution_id == "EXE-0002"
    assert replayed_fail.actual_amount == Decimal("112500.00")
    assert replayed_fail.updated_at == after_exe2.updated_at

    # Idempotencia estricta también en link_pass_retest
    pass1 = repo.append_execution(
        _make_execution(
            execution_id="",
            status=ExecutionStatus.PASS,
            rule_code="BR-10",
            generated=Decimal("110000.00"),
            difference=Decimal("0.00"),
            minute_offset=4,
        )
    )
    pass2 = repo.append_execution(
        _make_execution(
            execution_id="",
            status=ExecutionStatus.PASS,
            rule_code="BR-10",
            generated=Decimal("110000.00"),
            difference=Decimal("0.00"),
            minute_offset=6,
        )
    )
    service.link_pass_retest(pass1)
    after_pass2 = service.link_pass_retest(pass2)[0]
    replayed_pass = service.link_pass_retest(pass1)[0]
    assert replayed_pass == after_pass2
    assert replayed_pass.latest_execution_id == "EXE-0004"

    # list_defects rechaza status no-DefectStatus en lugar de devolver [] silenciosamente
    with pytest.raises(DefectValidationError, match="status"):
        service.list_defects(status="OPEN")  # type: ignore[arg-type]
