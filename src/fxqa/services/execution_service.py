"""Servicio de aplicación para ejecución de validaciones de cashflow, métricas y demo seed.

Orquesta CashflowCalculator, BR-08..BR-10, historial append-only en ExecutionRepository,
coordinación automática con DefectService, métricas del QA Dashboard en Decimal y carga/reset
idempotente del escenario sintético de referencia EUR/USD (ADR-0002..0006).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from types import MappingProxyType

from fxqa.domain.cashflow import CashflowCalculator
from fxqa.domain.models import (
    CashflowResult,
    DefectSeverity,
    DefectStatus,
    ExecutionStatus,
    ForwardSide,
    FXForwardTrade,
    InvalidDecimalInputError,
    InvalidExecutionError,
    InvalidTradeError,
    QADefect,
    TradeNotFoundError,
    TradeSnapshot,
    ValidationExecution,
)
from fxqa.domain.ports import (
    ExecutionRepository,
    ResettableRepository,
    TradeRepository,
)
from fxqa.domain.rules import (
    DEFAULT_TOLERANCE,
    MAX_RAW_INPUT_LENGTH,
    evaluate_cashflow_comparison,
    parse_decimal_input,
    quantize_monetary,
)
from fxqa.services.defect_service import DefectService
from fxqa.services.validation_service import ValidationService

REFERENCE_TRADE_ID: str = "FX-EURUSD-0001"
REFERENCE_BASE_CURRENCY: str = "EUR"
REFERENCE_QUOTE_CURRENCY: str = "USD"
REFERENCE_SIDE: ForwardSide = ForwardSide.BUY_BASE
REFERENCE_BASE_NOTIONAL: Decimal = Decimal("100000.00")
REFERENCE_FORWARD_RATE: Decimal = Decimal("1.1000")
REFERENCE_TRADE_DATE: date = date(2026, 11, 28)
REFERENCE_SETTLEMENT_DATE: date = date(2027, 2, 28)
REFERENCE_SIMULATED_AMOUNT: Decimal = Decimal("111000.00")
REFERENCE_TOLERANCE: Decimal = DEFAULT_TOLERANCE


@dataclass(frozen=True)
class ExecutionRunResult:
    """Resultado inmutable de una corrida de validación de cashflow en Testing Lab."""

    execution: ValidationExecution
    cashflow: CashflowResult
    defect: QADefect | None = None
    linked_defects: tuple[QADefect, ...] = ()


@dataclass(frozen=True)
class DashboardMetrics:
    """Métricas ejecutivas inmutables del QA Dashboard calculadas en Decimal."""

    total_trades: int
    total_executions: int
    pass_count: int
    fail_count: int
    invalid_count: int
    pass_rate: Decimal
    open_defects: int
    in_progress_defects: int
    resolved_defects: int
    active_defects: int
    severity_distribution: Mapping[DefectSeverity, int]


@dataclass(frozen=True)
class DemoSeedResult:
    """Resultado determinista de inicializar o restablecer el escenario sintético EUR/USD."""

    trade: FXForwardTrade
    execution: ValidationExecution
    defect: QADefect
    was_reset: bool


def _default_utc_now() -> datetime:
    return datetime.now(UTC)


def _bound_raw_input(raw_input: str) -> str:
    """Acota raw_input al límite máximo de 500 caracteres (D4 / NFR-4)."""
    return raw_input[:MAX_RAW_INPUT_LENGTH]


def _parse_non_negative_monetary(
    raw_value: str | Decimal,
    field_name: str,
) -> tuple[Decimal | None, str | None]:
    """Parsea y cuantiza a 0.01 un importe >= 0; devuelve (valor, None) o (None, motivo)."""
    try:
        parsed = parse_decimal_input(raw_value, field_name)
    except InvalidDecimalInputError as exc:
        return (None, exc.explanation)
    if parsed < Decimal(0):
        return (
            None,
            f"{field_name} debe ser mayor o igual a cero (recibido: {parsed}).",
        )
    try:
        quantized = quantize_monetary(parsed, field_name)
    except InvalidDecimalInputError as exc:
        return (None, exc.explanation)
    return (quantized, None)


class ExecutionService:
    """Caso de uso de ejecución de validaciones, retests, métricas y escenario demo."""

    def __init__(
        self,
        trade_repo: TradeRepository,
        execution_repo: ExecutionRepository,
        defect_service: DefectService,
        *,
        calculator: CashflowCalculator | None = None,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self._trade_repo = trade_repo
        self._execution_repo = execution_repo
        self._defect_service = defect_service
        self._calculator = CashflowCalculator() if calculator is None else calculator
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
            raise InvalidExecutionError(
                "El reloj de ExecutionService debe devolver un datetime timezone-aware en UTC."
            )
        return now.astimezone(UTC)

    def run_validation(
        self,
        trade_id: str,
        system_generated_quote_amount: str | Decimal,
        tolerance: str | Decimal | None = None,
        *,
        raw_input: str | None = None,
    ) -> ExecutionRunResult:
        """Ejecuta validación de cashflow (PASS/FAIL/INVALID), persiste append-only y coordina defectos."""
        trade = self._trade_repo.get_trade(trade_id)
        if trade is None:
            raise TradeNotFoundError(
                f"No existe ninguna operación registrada con trade_id={trade_id!r}."
            )

        cashflow = self._calculator.calculate(trade)
        snapshot = TradeSnapshot.from_trade(trade)
        now_utc = self._now_utc()
        effective_tolerance: str | Decimal = (
            DEFAULT_TOLERANCE if tolerance is None else tolerance
        )

        generated_q, generated_err = _parse_non_negative_monetary(
            system_generated_quote_amount, "system_generated_quote_amount"
        )
        tolerance_q, tolerance_err = _parse_non_negative_monetary(
            effective_tolerance, "tolerance"
        )

        if generated_err is not None or tolerance_err is not None:
            invalid_rule = "BR-08" if generated_err is not None else "BR-09"
            invalid_explanation = (
                generated_err if generated_err is not None else str(tolerance_err)
            )
            auto_raw = (
                raw_input
                if raw_input is not None
                else f"amount={system_generated_quote_amount!r}, tolerance={effective_tolerance!r}"
            )
            invalid_execution = ValidationExecution(
                execution_id="",
                trade_id=trade.trade_id,
                trade_snapshot=snapshot,
                expected_quote_amount=cashflow.expected_quote_amount,
                system_generated_quote_amount=generated_q,
                tolerance=tolerance_q,
                difference=None,
                status=ExecutionStatus.INVALID,
                rule_code=invalid_rule,
                explanation=_bound_raw_input(invalid_explanation),
                executed_at=now_utc,
                raw_input=_bound_raw_input(auto_raw),
            )
            stored_invalid = self._execution_repo.append_execution(invalid_execution)
            return ExecutionRunResult(
                execution=stored_invalid,
                cashflow=cashflow,
                defect=None,
                linked_defects=(),
            )

        if generated_q is None or tolerance_q is None:
            raise InvalidExecutionError(
                "Estado inconsistente al evaluar importes cuantizados en ExecutionService."
            )
        comparison = evaluate_cashflow_comparison(
            cashflow.expected_quote_amount,
            generated_q,
            tolerance_q,
        )
        bounded_raw = None if raw_input is None else _bound_raw_input(raw_input)
        rule_code = (
            "BR-10"
            if comparison.status is ExecutionStatus.PASS
            else comparison.rule_code
        )

        execution = ValidationExecution(
            execution_id="",
            trade_id=trade.trade_id,
            trade_snapshot=snapshot,
            expected_quote_amount=cashflow.expected_quote_amount,
            system_generated_quote_amount=generated_q,
            tolerance=tolerance_q,
            difference=comparison.difference,
            status=comparison.status,
            rule_code=rule_code,
            explanation=comparison.explanation,
            executed_at=now_utc,
            raw_input=bounded_raw,
        )
        stored = self._execution_repo.append_execution(execution)

        if stored.status is ExecutionStatus.FAIL:
            defect = self._defect_service.record_failed_execution(stored)
            return ExecutionRunResult(
                execution=stored,
                cashflow=cashflow,
                defect=defect,
                linked_defects=(),
            )

        if stored.status is ExecutionStatus.PASS:
            linked = tuple(self._defect_service.link_pass_retest(stored))
            return ExecutionRunResult(
                execution=stored,
                cashflow=cashflow,
                defect=None,
                linked_defects=linked,
            )

        return ExecutionRunResult(
            execution=stored,
            cashflow=cashflow,
            defect=None,
            linked_defects=(),
        )

    def list_executions(self, trade_id: str | None = None) -> list[ValidationExecution]:
        """Lista todas las ejecuciones (PASS, FAIL e INVALID) en orden cronológico."""
        return self._execution_repo.list_executions(trade_id=trade_id)

    def get_execution(self, execution_id: str) -> ValidationExecution | None:
        """Busca una ejecución por su execution_id; retorna None si no existe."""
        return self._execution_repo.get_execution(execution_id)

    def get_dashboard_metrics(self) -> DashboardMetrics:
        """Calcula métricas ejecutivas del QA Dashboard en Decimal (excluyendo INVALID de pass_rate)."""
        trades = self._trade_repo.list_trades()
        executions = self._execution_repo.list_executions()
        defects = self._defect_service.list_defects()

        pass_count = sum(1 for e in executions if e.status is ExecutionStatus.PASS)
        fail_count = sum(1 for e in executions if e.status is ExecutionStatus.FAIL)
        invalid_count = sum(
            1 for e in executions if e.status is ExecutionStatus.INVALID
        )

        evaluable = pass_count + fail_count
        if evaluable == 0:
            pass_rate = Decimal("0.00")
        else:
            raw_rate = (Decimal(pass_count) / Decimal(evaluable)) * Decimal(100)
            pass_rate = quantize_monetary(raw_rate, "pass_rate")

        open_defects = sum(1 for d in defects if d.status is DefectStatus.OPEN)
        in_progress_defects = sum(
            1 for d in defects if d.status is DefectStatus.IN_PROGRESS
        )
        resolved_defects = sum(1 for d in defects if d.status is DefectStatus.RESOLVED)

        severity_counts: dict[DefectSeverity, int] = {
            severity: 0 for severity in DefectSeverity
        }
        for defect in defects:
            severity_counts[defect.severity] += 1

        return DashboardMetrics(
            total_trades=len(trades),
            total_executions=len(executions),
            pass_count=pass_count,
            fail_count=fail_count,
            invalid_count=invalid_count,
            pass_rate=pass_rate,
            open_defects=open_defects,
            in_progress_defects=in_progress_defects,
            resolved_defects=resolved_defects,
            active_defects=open_defects + in_progress_defects,
            severity_distribution=MappingProxyType(severity_counts),
        )

    def seed_reference_scenario(
        self,
        validation_service: ValidationService,
        *,
        reset: bool = False,
        resettable_repo: ResettableRepository | None = None,
    ) -> DemoSeedResult:
        """Carga de forma determinista e idempotente (o reinicia) el escenario sintético EUR/USD."""
        if reset:
            if resettable_repo is not None:
                if not isinstance(resettable_repo, ResettableRepository):
                    raise TypeError(
                        "resettable_repo debe implementar ResettableRepository (clear_all)."
                    )
                resettable_repo.clear_all()
            else:
                shared_instance = (
                    self._trade_repo is self._execution_repo
                    and self._defect_service.uses_repository(self._trade_repo)
                )
                if not shared_instance:
                    raise TypeError(
                        "Los puertos usan instancias separadas; proporciona resettable_repo "
                        "explícitamente para evitar limpieza parcial."
                    )
                if not isinstance(self._trade_repo, ResettableRepository):
                    raise TypeError(
                        "El repositorio configurado no implementa ResettableRepository (clear_all)."
                    )
                self._trade_repo.clear_all()

        existing_trade = self._trade_repo.get_trade(REFERENCE_TRADE_ID)
        if not reset and existing_trade is not None:
            existing_execs = self._execution_repo.list_executions(
                trade_id=REFERENCE_TRADE_ID
            )
            existing_defects = self._defect_service.list_defects(
                trade_id=REFERENCE_TRADE_ID
            )
            if existing_execs and existing_defects:
                return DemoSeedResult(
                    trade=existing_trade,
                    execution=existing_execs[0],
                    defect=existing_defects[0],
                    was_reset=False,
                )
            run = self.run_validation(
                REFERENCE_TRADE_ID,
                REFERENCE_SIMULATED_AMOUNT,
                REFERENCE_TOLERANCE,
            )
            if run.defect is None:
                raise InvalidExecutionError(
                    "El escenario de referencia EUR/USD no produjo el defecto esperado."
                )
            return DemoSeedResult(
                trade=existing_trade,
                execution=run.execution,
                defect=run.defect,
                was_reset=False,
            )

        reference_trade = FXForwardTrade(
            trade_id=REFERENCE_TRADE_ID,
            base_currency=REFERENCE_BASE_CURRENCY,
            quote_currency=REFERENCE_QUOTE_CURRENCY,
            base_notional=REFERENCE_BASE_NOTIONAL,
            forward_rate=REFERENCE_FORWARD_RATE,
            trade_date=REFERENCE_TRADE_DATE,
            settlement_date=REFERENCE_SETTLEMENT_DATE,
            side=REFERENCE_SIDE,
        )
        reg = validation_service.register_trade(reference_trade)
        if reg.trade is None:
            raise InvalidTradeError(reg.rule_code, reg.explanation)
        run = self.run_validation(
            REFERENCE_TRADE_ID,
            REFERENCE_SIMULATED_AMOUNT,
            REFERENCE_TOLERANCE,
        )
        if run.defect is None:
            raise InvalidExecutionError(
                "El escenario de referencia EUR/USD no produjo el defecto esperado."
            )
        return DemoSeedResult(
            trade=reg.trade,
            execution=run.execution,
            defect=run.defect,
            was_reset=reset,
        )
