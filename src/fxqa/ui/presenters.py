"""Presentadores puros, filtros y mapeo seguro de errores para la interfaz UI.

Todas las cantidades monetarias, tasas y diferencias se transforman a cadenas
exactas (``str(Decimal)``) sin pasar jamás por ``float`` (ADR-0003). Este módulo
no importa ``streamlit``, ``json`` ni ``fxqa.repositories``.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, datetime
from decimal import Decimal

from fxqa.domain.models import (
    DefectNotFoundError,
    DefectSeverity,
    DefectValidationError,
    ExecutionStatus,
    ForwardSide,
    FXForwardTrade,
    FXQAError,
    InvalidDefectTransitionError,
    QADefect,
    RepositoryCorruptionError,
    StorageLimitExceededError,
    TradeNotFoundError,
    ValidationExecution,
)
from fxqa.domain.rules import SUPPORTED_CURRENCIES
from fxqa.services.execution_service import DashboardMetrics, ExecutionRunResult
from fxqa.ui.runtime import StorageMode

NAV_VIEWS: tuple[str, ...] = (
    "Dashboard",
    "Trade Registration",
    "Testing Lab",
    "Defect Management",
    "Reports",
)

_PRIORITY_CURRENCIES: tuple[str, ...] = ("EUR", "USD")
SUPPORTED_CURRENCY_OPTIONS: tuple[str, ...] = tuple(
    [currency for currency in _PRIORITY_CURRENCIES if currency in SUPPORTED_CURRENCIES]
    + sorted(SUPPORTED_CURRENCIES - set(_PRIORITY_CURRENCIES))
)

SIDE_OPTIONS: tuple[str, ...] = tuple(side.value for side in ForwardSide)

DASHBOARD_RECENT_LIMIT: int = 20

GITHUB_REPO_URL: str = "https://github.com/ldordellygithub/FX_Forward_QAWorkbench"
GITHUB_BADGE_MARKDOWN: str = (
    "[![Ver código fuente en GitHub]"
    "(https://img.shields.io/badge/GitHub-Ver_c%C3%B3digo_fuente-181717"
    "?style=for-the-badge&logo=github&logoColor=white)]"
    f"({GITHUB_REPO_URL})"
)

_SEVERITY_ORDER: tuple[DefectSeverity, ...] = (
    DefectSeverity.CRITICAL,
    DefectSeverity.HIGH,
    DefectSeverity.MEDIUM,
    DefectSeverity.LOW,
)

_MARKDOWN_ESCAPE_CHARS: str = r"\`*_[]()!$#~>"


def escape_markdown(text: str) -> str:
    """Escapa metacaracteres Markdown en textos controlados por el usuario."""
    escaped = text
    for char in _MARKDOWN_ESCAPE_CHARS:
        escaped = escaped.replace(char, f"\\{char}")
    return escaped


def build_disclaimer_text(storage_mode: StorageMode) -> str:
    """Construye el aviso permanente de datos sintéticos y alcance independiente."""
    base = (
        "Demo técnica independiente con datos 100 % sintéticos de demostración. "
        "No está conectada a Murex MX.3 ni a sistemas bancarios reales."
    )
    if storage_mode == "session_temp":
        return (
            f"{base} Modo activo: sesión efímera aislada (session_temp); "
            "tus cambios no se comparten con otros visitantes y pueden restablecerse."
        )
    return (
        f"{base} Modo activo: persistencia local (local) sobre el directorio "
        "de datos configurado."
    )


def format_decimal(value: Decimal | None) -> str:
    """Formatea un ``Decimal`` a su cadena exacta sin conversión a ``float``."""
    if value is None:
        return "—"
    return str(value)


def format_pass_rate(metrics: DashboardMetrics) -> str:
    """Devuelve ``N/A`` sin ejecuciones evaluables o el porcentaje exacto del servicio."""
    if metrics.pass_count + metrics.fail_count == 0:
        return "N/A"
    return f"{metrics.pass_rate} %"


def format_timestamp_utc(value: datetime | None) -> str:
    """Formatea un timestamp UTC en ISO 8601 con sufijo ``Z`` (coherente con JSON)."""
    if value is None:
        return "—"
    return value.astimezone(UTC).isoformat().replace("+00:00", "Z")


def trades_to_rows(trades: Sequence[FXForwardTrade]) -> list[dict[str, str]]:
    """Convierte trades registrados a filas textuales exactas para tablas UI."""
    return [
        {
            "Trade ID": trade.trade_id,
            "Par": f"{trade.base_currency}/{trade.quote_currency}",
            "Side": trade.side.value,
            "Base Notional": format_decimal(trade.base_notional),
            "Forward Rate": format_decimal(trade.forward_rate),
            "Trade Date": trade.trade_date.isoformat(),
            "Settlement Date": trade.settlement_date.isoformat(),
        }
        for trade in trades
    ]


def executions_to_rows(
    executions: Sequence[ValidationExecution],
    *,
    newest_first: bool = False,
    limit: int | None = None,
) -> list[dict[str, str]]:
    """Convierte ejecuciones a filas textuales exactas (opcionalmente acotadas)."""
    ordered = list(reversed(executions)) if newest_first else list(executions)
    if limit is not None:
        ordered = ordered[:limit]
    return [
        {
            "Execution ID": execution.execution_id,
            "Trade ID": execution.trade_id,
            "Status": execution.status.value,
            "Rule Code": execution.rule_code,
            "Expected Amount": format_decimal(execution.expected_quote_amount),
            "Generated Amount": format_decimal(execution.system_generated_quote_amount),
            "Difference": format_decimal(execution.difference),
            "Tolerance": format_decimal(execution.tolerance),
            "Executed At (UTC)": format_timestamp_utc(execution.executed_at),
        }
        for execution in ordered
    ]


def defects_to_rows(defects: Sequence[QADefect]) -> list[dict[str, str]]:
    """Convierte defectos QA a filas textuales exactas para tablas UI."""
    return [
        {
            "Defect ID": defect.defect_id,
            "Trade ID": defect.trade_id,
            "Rule Code": defect.rule_code,
            "Status": defect.status.value,
            "Severity": defect.severity.value,
            "Priority": defect.priority.value,
            "Expected Amount": format_decimal(defect.expected_amount),
            "Actual Amount": format_decimal(defect.actual_amount),
            "Difference": format_decimal(defect.difference),
            "Executions": ", ".join(defect.execution_ids),
            "Description": defect.description or "—",
        }
        for defect in defects
    ]


def severity_distribution_rows(
    metrics: DashboardMetrics,
) -> list[dict[str, str | int]]:
    """Convierte la distribución inmutable de severidad en filas ordenadas."""
    return [
        {
            "Severity": severity.value,
            "Count": metrics.severity_distribution.get(severity, 0),
        }
        for severity in _SEVERITY_ORDER
    ]


def filter_executions(
    executions: Sequence[ValidationExecution],
    *,
    trade_id: str | None = None,
    status: ExecutionStatus | None = None,
) -> list[ValidationExecution]:
    """Filtra ejecuciones en orden cronológico por ``trade_id`` y/o ``status``."""
    filtered: list[ValidationExecution] = []
    for execution in executions:
        if trade_id is not None and execution.trade_id != trade_id:
            continue
        if status is not None and execution.status is not status:
            continue
        filtered.append(execution)
    return filtered


def build_execution_evidence(execution: ValidationExecution) -> dict[str, str]:
    """Construye la ficha completa de evidencia auditable de una ejecución."""
    snap = execution.trade_snapshot
    evidence: dict[str, str] = {
        "Execution ID": execution.execution_id,
        "Trade ID": execution.trade_id,
        "Par": f"{snap.base_currency}/{snap.quote_currency}",
        "Side": snap.side.value,
        "Base Notional": format_decimal(snap.base_notional),
        "Forward Rate": format_decimal(snap.forward_rate),
        "Expected Quote Amount": format_decimal(execution.expected_quote_amount),
        "System Generated Quote Amount": format_decimal(
            execution.system_generated_quote_amount
        ),
        "Difference": format_decimal(execution.difference),
        "Tolerance": format_decimal(execution.tolerance),
        "Status": execution.status.value,
        "Rule Code": execution.rule_code,
        "Explanation": execution.explanation,
        "Executed At (UTC)": format_timestamp_utc(execution.executed_at),
    }
    if execution.raw_input is not None:
        evidence["Raw Input"] = execution.raw_input
    return evidence


def classify_defect_outcome(result: ExecutionRunResult) -> str | None:
    """Describe si una ejecución ``FAIL`` creó un defecto nuevo o se vinculó a uno activo."""
    defect = result.defect
    if defect is None:
        return None
    is_new = (
        len(defect.execution_ids) == 1
        and defect.initial_execution_id == result.execution.execution_id
    )
    action = (
        "Se creó el defecto nuevo"
        if is_new
        else "Se vinculó al defecto activo existente"
    )
    return (
        f"{action} {defect.defect_id} "
        f"(Severity: {defect.severity.value} | Priority: {defect.priority.value} | "
        f"Status: {defect.status.value})."
    )


def map_domain_error(exc: Exception, storage_mode: StorageMode) -> str:
    """Traduce excepciones de dominio/almacenamiento a mensajes accionables seguros.

    Para excepciones no previstas nunca expone ``str(exc)``, trazas ni rutas de disco.
    """
    if isinstance(exc, RepositoryCorruptionError):
        recovery = (
            "Puedes usar el botón 'Restablecer datos de demo' en la barra lateral para iniciar una sesión limpia."
            if storage_mode == "session_temp"
            else "El archivo dañado se conservó sin sobrescribir; revisa o repara manualmente el JSON en tu directorio de datos."
        )
        return (
            "Error de integridad de datos (JSON corrupto o ilegible). "
            f"El detalle técnico fue registrado en los logs locales. {recovery}"
        )

    if isinstance(exc, StorageLimitExceededError):
        hint = (
            " Usa 'Restablecer datos de demo' en la barra lateral para reiniciar la sesión."
            if storage_mode == "session_temp"
            else " Archiva o limpia registros en tu directorio de datos local para continuar."
        )
        return f"Se alcanzó el límite máximo de registros permitido por entidad (500).{hint}"

    if isinstance(exc, TradeNotFoundError):
        return f"Operación no encontrada: {exc} No se registró ninguna ejecución."

    if isinstance(
        exc,
        (InvalidDefectTransitionError, DefectValidationError, DefectNotFoundError),
    ):
        return str(exc)

    if isinstance(exc, FXQAError):
        return str(exc)

    return (
        "Ocurrió un error inesperado al procesar la operación. "
        "Los detalles técnicos fueron registrados en los logs locales; intenta nuevamente."
    )
