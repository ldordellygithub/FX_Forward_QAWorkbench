"""Servicio de aplicación para gestión trazable y ciclo de vida de defectos QA.

Implementa apertura automática (ADR-0005), deduplicación de defectos activos por
(trade_id, rule_code), vínculo no destructivo de retests PASS (D7), máquina de estados
estricta OPEN -> IN_PROGRESS -> RESOLVED (fail-closed, D3) y edición controlada.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, datetime, timedelta

from fxqa.domain.models import (
    DefectNotFoundError,
    DefectPriority,
    DefectSeverity,
    DefectStatus,
    DefectValidationError,
    ExecutionStatus,
    InvalidDefectTransitionError,
    InvalidExecutionError,
    QADefect,
    ValidationExecution,
)
from fxqa.domain.ports import DefectRepository, ExecutionRepository
from fxqa.domain.rules import MAX_DESCRIPTION_LENGTH, classify_defect_severity

_ACTIVE_STATUSES: frozenset[DefectStatus] = frozenset(
    {DefectStatus.OPEN, DefectStatus.IN_PROGRESS}
)


def _default_utc_now() -> datetime:
    return datetime.now(UTC)


class DefectService:
    """Caso de uso de apertura, deduplicación, vínculo de retests y cierre de defectos QA."""

    def __init__(
        self,
        defect_repo: DefectRepository,
        execution_repo: ExecutionRepository,
        *,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self._defect_repo = defect_repo
        self._execution_repo = execution_repo
        self._clock: Callable[[], datetime] = (
            _default_utc_now if clock is None else clock
        )

    def _now_utc(self) -> datetime:
        now = self._clock()
        if (
            not isinstance(now, datetime)
            or now.tzinfo is None
            or now.utcoffset() != timedelta(0)
        ):
            raise DefectValidationError(
                "El reloj de DefectService debe devolver un datetime timezone-aware en UTC."
            )
        return now.astimezone(UTC)

    def record_failed_execution(self, execution: ValidationExecution) -> QADefect:
        """Crea un defecto OPEN o deduplica uno activo (OPEN/IN_PROGRESS) para (trade_id, rule_code)."""
        if execution.status is not ExecutionStatus.FAIL:
            raise InvalidExecutionError(
                f"record_failed_execution requiere una ejecución FAIL "
                f"(recibido: {execution.status.value})."
            )
        if not execution.execution_id:
            raise InvalidExecutionError(
                "record_failed_execution requiere una ejecución persistida con execution_id no vacío."
            )
        if (
            execution.system_generated_quote_amount is None
            or execution.difference is None
        ):
            raise InvalidExecutionError(
                "La ejecución FAIL debe incluir system_generated_quote_amount y difference."
            )

        now_utc = self._now_utc()
        existing_for_trade = self._defect_repo.list_defects(trade_id=execution.trade_id)
        active = next(
            (
                defect
                for defect in existing_for_trade
                if defect.rule_code == execution.rule_code
                and defect.status in _ACTIVE_STATUSES
            ),
            None,
        )

        if active is not None:
            # Idempotencia estricta: si execution_id ya está vinculado, retornar sin re-escribir.
            if execution.execution_id in active.execution_ids:
                return active
            # Preserva intactos severity, priority, description, status y created_at.
            updated = replace(
                active,
                latest_execution_id=execution.execution_id,
                execution_ids=(*active.execution_ids, execution.execution_id),
                expected_amount=execution.expected_quote_amount,
                actual_amount=execution.system_generated_quote_amount,
                updated_at=now_utc,
            )
            return self._defect_repo.save_defect(updated)

        severity, priority = classify_defect_severity(
            execution.expected_quote_amount, execution.difference
        )
        new_defect = QADefect(
            defect_id="",
            trade_id=execution.trade_id,
            rule_code=execution.rule_code,
            initial_execution_id=execution.execution_id,
            latest_execution_id=execution.execution_id,
            execution_ids=(execution.execution_id,),
            expected_amount=execution.expected_quote_amount,
            actual_amount=execution.system_generated_quote_amount,
            severity=severity,
            priority=priority,
            status=DefectStatus.OPEN,
            description=execution.explanation[:MAX_DESCRIPTION_LENGTH],
            created_at=now_utc,
            updated_at=now_utc,
        )
        return self._defect_repo.save_defect(new_defect)

    def link_pass_retest(self, execution: ValidationExecution) -> list[QADefect]:
        """Vincula el execution_id de un retest PASS a defectos activos sin mutar estado ni montos (D7)."""
        if execution.status is not ExecutionStatus.PASS:
            raise InvalidExecutionError(
                f"link_pass_retest requiere una ejecución PASS "
                f"(recibido: {execution.status.value})."
            )
        if not execution.execution_id:
            raise InvalidExecutionError(
                "link_pass_retest requiere una ejecución persistida con execution_id no vacío."
            )

        now_utc = self._now_utc()
        active_defects = [
            defect
            for defect in self._defect_repo.list_defects(trade_id=execution.trade_id)
            if defect.status in _ACTIVE_STATUSES
        ]
        linked: list[QADefect] = []
        for defect in active_defects:
            # Idempotencia estricta: si execution_id ya está vinculado, no re-escribir ni mutar.
            if execution.execution_id in defect.execution_ids:
                linked.append(defect)
                continue
            # Conserva intactos status, expected_amount, actual_amount, severity, priority, description y created_at.
            updated = replace(
                defect,
                latest_execution_id=execution.execution_id,
                execution_ids=(*defect.execution_ids, execution.execution_id),
                updated_at=now_utc,
            )
            linked.append(self._defect_repo.save_defect(updated))
        return linked

    def transition_status(self, defect_id: str, new_status: DefectStatus) -> QADefect:
        """Aplica únicamente OPEN -> IN_PROGRESS e IN_PROGRESS -> RESOLVED (con retest PASS verificado)."""
        if not isinstance(new_status, DefectStatus):
            raise InvalidDefectTransitionError(
                f"Estado destino inválido para defecto: {new_status!r}."
            )

        defect = self._defect_repo.get_defect(defect_id)
        if defect is None:
            raise DefectNotFoundError(
                f"No existe ningún defecto con defect_id={defect_id!r}."
            )

        now_utc = self._now_utc()

        if (
            defect.status is DefectStatus.OPEN
            and new_status is DefectStatus.IN_PROGRESS
        ):
            updated = replace(
                defect,
                status=DefectStatus.IN_PROGRESS,
                updated_at=now_utc,
            )
            return self._defect_repo.save_defect(updated)

        if (
            defect.status is DefectStatus.IN_PROGRESS
            and new_status is DefectStatus.RESOLVED
        ):
            executions = self._execution_repo.list_executions(trade_id=defect.trade_id)
            linked_ids = set(defect.execution_ids) | {defect.initial_execution_id}

            latest_fail_idx: int | None = None
            for idx, exe in enumerate(executions):
                if (
                    exe.execution_id in linked_ids
                    and exe.status is ExecutionStatus.FAIL
                ):
                    latest_fail_idx = idx

            # Política fail-closed (D3): si el FAIL no existe en historial, bloquear cierre.
            if latest_fail_idx is None:
                raise InvalidDefectTransitionError(
                    f"No se encontró la ejecución FAIL vinculada al defecto {defect.defect_id} "
                    f"en el historial de {defect.trade_id}; cierre bloqueado (fail-closed)."
                )

            later_passes = [
                exe
                for idx, exe in enumerate(executions)
                if idx > latest_fail_idx and exe.status is ExecutionStatus.PASS
            ]
            if not later_passes:
                raise InvalidDefectTransitionError(
                    f"El defecto {defect.defect_id} requiere al menos un retest PASS "
                    f"posterior al último fallo registrado antes de pasar a RESOLVED."
                )

            latest_pass = later_passes[-1]
            new_exec_ids = (
                defect.execution_ids
                if latest_pass.execution_id in defect.execution_ids
                else (*defect.execution_ids, latest_pass.execution_id)
            )
            updated = replace(
                defect,
                status=DefectStatus.RESOLVED,
                latest_execution_id=latest_pass.execution_id,
                execution_ids=new_exec_ids,
                updated_at=now_utc,
            )
            return self._defect_repo.save_defect(updated)

        raise InvalidDefectTransitionError(
            f"Transición no permitida para {defect.defect_id}: "
            f"{defect.status.value} -> {new_status.value}. "
            f"Secuencia válida: OPEN -> IN_PROGRESS -> RESOLVED."
        )

    def update_defect_details(
        self,
        defect_id: str,
        *,
        severity: DefectSeverity | None = None,
        priority: DefectPriority | None = None,
        description: str | None = None,
    ) -> QADefect:
        """Permite al analista actualizar severity, priority o description (<= 500 chars)."""
        defect = self._defect_repo.get_defect(defect_id)
        if defect is None:
            raise DefectNotFoundError(
                f"No existe ningún defecto con defect_id={defect_id!r}."
            )

        if severity is not None and not isinstance(severity, DefectSeverity):
            raise DefectValidationError(
                f"severity debe ser DefectSeverity (se recibió {type(severity).__name__})."
            )
        if priority is not None and not isinstance(priority, DefectPriority):
            raise DefectValidationError(
                f"priority debe ser DefectPriority (se recibió {type(priority).__name__})."
            )
        if description is not None:
            if not isinstance(description, str):
                raise DefectValidationError(
                    f"description debe ser str (se recibió {type(description).__name__})."
                )
            if len(description) > MAX_DESCRIPTION_LENGTH:
                raise DefectValidationError(
                    f"description supera el máximo de {MAX_DESCRIPTION_LENGTH} caracteres "
                    f"(longitud: {len(description)})."
                )

        now_utc = self._now_utc()
        updated = replace(
            defect,
            severity=defect.severity if severity is None else severity,
            priority=defect.priority if priority is None else priority,
            description=defect.description if description is None else description,
            updated_at=now_utc,
        )
        return self._defect_repo.save_defect(updated)

    def list_defects(
        self,
        *,
        trade_id: str | None = None,
        status: DefectStatus | None = None,
    ) -> list[QADefect]:
        """Lista defectos filtrables opcionalmente por trade_id y status."""
        if status is not None and not isinstance(status, DefectStatus):
            raise DefectValidationError(
                f"status debe ser DefectStatus (se recibió {type(status).__name__})."
            )
        defects = self._defect_repo.list_defects(trade_id=trade_id)
        if status is None:
            return defects
        return [defect for defect in defects if defect.status is status]

    def get_defect(self, defect_id: str) -> QADefect | None:
        """Busca un defecto por defect_id; retorna None si no existe."""
        return self._defect_repo.get_defect(defect_id)

    def uses_repository(self, repository: object) -> bool:
        """Indica si DefectService comparte la instancia de repositorio indicada."""
        return self._defect_repo is repository and self._execution_repo is repository
