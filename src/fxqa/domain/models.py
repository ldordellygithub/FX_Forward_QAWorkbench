"""Modelos inmutables de dominio, enumeraciones y excepciones para FX Forward QA Workbench.

Este módulo depende exclusivamente de la biblioteca estándar de Python (sin I/O ni UI).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from enum import Enum

MAX_DESCRIPTION_LENGTH: int = 500
_MONETARY_QUANT: Decimal = Decimal("0.01")


class ForwardSide(str, Enum):
    """Dirección contractual de una operación FX Forward."""

    BUY_BASE = "BUY_BASE"
    SELL_BASE = "SELL_BASE"


class ExecutionStatus(str, Enum):
    """Resultado de una validación contractual o de cashflow."""

    PASS = "PASS"
    FAIL = "FAIL"
    INVALID = "INVALID"


class DefectSeverity(str, Enum):
    """Severidad de un defecto QA basada en el impacto de la desviación."""

    CRITICAL = "CRITICAL"
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"


class DefectPriority(str, Enum):
    """Prioridad operativa asignada a un defecto QA."""

    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"


class DefectStatus(str, Enum):
    """Estado del ciclo de vida de un defecto QA."""

    OPEN = "OPEN"
    IN_PROGRESS = "IN_PROGRESS"
    RESOLVED = "RESOLVED"


class FXQAError(Exception):
    """Excepción base para errores controlados de dominio y persistencia."""


class InvalidTradeError(FXQAError):
    """Error lanzado cuando una operación FX Forward incumple reglas contractuales."""

    def __init__(self, rule_code: str, explanation: str | None = None) -> None:
        if explanation is None:
            self.rule_code = ""
            self.explanation = rule_code
            message = rule_code
        else:
            self.rule_code = rule_code
            self.explanation = explanation
            message = f"[{rule_code}] {explanation}" if rule_code else explanation
        super().__init__(message)


class InvalidDecimalInputError(InvalidTradeError):
    """Error lanzado al recibir un valor float, bool, texto no numérico o Decimal no finito."""


class InvalidExecutionError(FXQAError):
    """Error lanzado al construir una ValidationExecution con invariantes rotos."""


class DuplicateTradeError(FXQAError):
    """Error lanzado al intentar persistir un trade_id ya registrado (BR-01)."""


class DuplicateExecutionError(FXQAError):
    """Error lanzado al intentar registrar un execution_id ya existente en el historial."""


class RepositoryCorruptionError(FXQAError):
    """Error lanzado al detectar un archivo JSON corrupto o con esquema inválido."""


class StorageLimitExceededError(FXQAError):
    """Error lanzado al superar el límite máximo de registros permitido por archivo JSON."""


class TradeNotFoundError(FXQAError):
    """Error lanzado al solicitar una operación con un trade_id inexistente."""


class DefectNotFoundError(FXQAError):
    """Error lanzado al consultar o actualizar un defect_id inexistente."""


class InvalidDefectTransitionError(FXQAError):
    """Error lanzado al intentar una transición ilegal en el ciclo de vida de un defecto."""


class DefectValidationError(FXQAError):
    """Error lanzado cuando un QADefect incumple validaciones de descripción, tipo o timestamp."""


@dataclass(frozen=True)
class FXForwardTrade:
    """Contrato inmutable de una operación FX Forward sintética."""

    trade_id: str
    base_currency: str
    quote_currency: str
    base_notional: Decimal
    forward_rate: Decimal
    trade_date: date
    settlement_date: date
    side: ForwardSide


@dataclass(frozen=True)
class CashflowResult:
    """Resultado inmutable del cálculo determinista de cashflow FX Forward."""

    expected_quote_amount: Decimal
    receive_currency: str
    receive_amount: Decimal
    pay_currency: str
    pay_amount: Decimal


@dataclass(frozen=True)
class ValidationResult:
    """Resultado de la evaluación contractual BR-01..BR-07 sobre un trade."""

    is_valid: bool
    status: ExecutionStatus
    rule_code: str
    explanation: str


@dataclass(frozen=True)
class ComparisonResult:
    """Resultado de la comparación de importes BR-08..BR-10 con tolerancia."""

    status: ExecutionStatus
    rule_code: str
    difference: Decimal | None
    explanation: str


@dataclass(frozen=True)
class TradeSnapshot:
    """Instantánea contractual inmutable de 5 campos embebida en cada ejecución."""

    base_currency: str
    quote_currency: str
    side: ForwardSide
    base_notional: Decimal
    forward_rate: Decimal

    @classmethod
    def from_trade(cls, trade: FXForwardTrade) -> TradeSnapshot:
        """Crea un TradeSnapshot inmutable a partir de un FXForwardTrade."""
        return cls(
            base_currency=trade.base_currency,
            quote_currency=trade.quote_currency,
            side=trade.side,
            base_notional=trade.base_notional,
            forward_rate=trade.forward_rate,
        )


@dataclass(frozen=True)
class ValidationExecution:
    """Evidencia histórica inmutable de una corrida de validación en Testing Lab."""

    execution_id: str
    trade_id: str
    trade_snapshot: TradeSnapshot
    expected_quote_amount: Decimal
    system_generated_quote_amount: Decimal | None
    tolerance: Decimal | None
    difference: Decimal | None
    status: ExecutionStatus
    rule_code: str
    explanation: str
    executed_at: datetime
    raw_input: str | None = None

    def __post_init__(self) -> None:
        if (
            not isinstance(self.executed_at, datetime)
            or self.executed_at.tzinfo is None
            or self.executed_at.utcoffset() != timedelta(0)
        ):
            raise InvalidExecutionError(
                "executed_at debe ser un datetime timezone-aware en UTC (offset 00:00)."
            )

        if self.status != ExecutionStatus.INVALID:
            missing_fields = [
                name
                for name, value in (
                    (
                        "system_generated_quote_amount",
                        self.system_generated_quote_amount,
                    ),
                    ("tolerance", self.tolerance),
                    ("difference", self.difference),
                )
                if value is None
            ]
            if missing_fields:
                fields_csv = ", ".join(missing_fields)
                raise InvalidExecutionError(
                    f"Los campos {fields_csv} no pueden ser None cuando status es {self.status.value}."
                )


@dataclass(frozen=True)
class QADefect:
    """Incidencia QA inmutable vinculada a un trade y a todas sus ejecuciones asociadas."""

    defect_id: str
    trade_id: str
    rule_code: str
    initial_execution_id: str
    latest_execution_id: str
    execution_ids: tuple[str, ...]
    expected_amount: Decimal
    actual_amount: Decimal
    severity: DefectSeverity
    priority: DefectPriority
    status: DefectStatus
    description: str = ""
    created_at: datetime | None = None
    updated_at: datetime | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.description, str):
            raise DefectValidationError(
                f"description debe ser str (se recibió {type(self.description).__name__})."
            )
        if len(self.description) > MAX_DESCRIPTION_LENGTH:
            raise DefectValidationError(
                f"description supera el máximo de {MAX_DESCRIPTION_LENGTH} caracteres "
                f"(longitud: {len(self.description)})."
            )

        for field_name, timestamp in (
            ("created_at", self.created_at),
            ("updated_at", self.updated_at),
        ):
            if timestamp is not None and (
                not isinstance(timestamp, datetime)
                or timestamp.tzinfo is None
                or timestamp.utcoffset() != timedelta(0)
            ):
                raise DefectValidationError(
                    f"{field_name} debe ser un datetime timezone-aware en UTC (offset 00:00)."
                )

    @property
    def difference(self) -> Decimal:
        """Desviación monetaria absoluta cuantizada a 0.01 con ROUND_HALF_UP (ADR-0003)."""
        for field_name, amount in (
            ("expected_amount", self.expected_amount),
            ("actual_amount", self.actual_amount),
        ):
            if (
                isinstance(amount, (bool, float))
                or not isinstance(amount, Decimal)
                or not amount.is_finite()
            ):
                raise InvalidDecimalInputError(
                    f"El campo '{field_name}' debe ser un Decimal finito."
                )
        try:
            return abs(self.expected_amount - self.actual_amount).quantize(
                _MONETARY_QUANT, rounding=ROUND_HALF_UP
            )
        except InvalidOperation as exc:
            raise InvalidDecimalInputError(
                "La diferencia del defecto excede la precisión decimal soportada."
            ) from exc
