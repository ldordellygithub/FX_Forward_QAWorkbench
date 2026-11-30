"""Guía contextual por módulo, tooltips nativos y recorrido QA vivo.

Módulo 100 % puro (sin ``streamlit``, sin ``json``, sin ``fxqa.repositories``,
sin ``fxqa.domain.cashflow`` y sin ``float``) para mantener la separación de
capas (ADR-0002) y facilitar pruebas unitarias deterministas.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from types import MappingProxyType

from fxqa.domain.models import FXForwardTrade
from fxqa.services.execution_service import REFERENCE_TRADE_ID, DashboardMetrics
from fxqa.ui.presenters import NAV_VIEWS


@dataclass(frozen=True)
class FieldHelp:
    """Entrada del diccionario de campos y reglas para una vista."""

    field_name: str
    description: str
    rule_code: str
    example: str


@dataclass(frozen=True)
class ViewGuide:
    """Guía contextual estructurada para un módulo de la interfaz Streamlit."""

    view_name: str
    summary: str
    how_it_works: tuple[str, ...]
    fields: tuple[FieldHelp, ...]
    try_this: tuple[str, ...]


@dataclass(frozen=True)
class JourneyStep:
    """Paso individual verificable dentro del recorrido QA interactivo."""

    step_number: int
    title: str
    target_view: str
    instruction: str
    completed: bool


@dataclass(frozen=True)
class QAJourneyProgress:
    """Estado agregado del recorrido QA de 5 pasos en aritmética entera (0 float)."""

    steps: tuple[JourneyStep, ...]
    completed_count: int
    total_count: int
    progress_percent: int
    next_step: JourneyStep | None


_VIEW_GUIDES_DATA: dict[str, ViewGuide] = {
    "Dashboard": ViewGuide(
        view_name="Dashboard",
        summary=(
            "Panel ejecutivo de calidad en tiempo real sobre las operaciones FX Forward "
            "sintéticas, sus ejecuciones de validación y la salud de los defectos."
        ),
        how_it_works=(
            "Lee las métricas agregadas directamente desde ExecutionService sin recalcular nada en la UI.",
            "Separa ejecuciones evaluables (PASS y FAIL) de las evidencias INVALID para calcular un Pass Rate real.",
            "Muestra la distribución de severidad de todos los defectos y las últimas 20 ejecuciones en orden inverso.",
        ),
        fields=(
            FieldHelp(
                field_name="Total Trades / Total Executions",
                description="Cantidad de operaciones contractuales válidas registradas y corridas históricas inmutables.",
                rule_code="BR-01..BR-07",
                example="1 trade · 1 ejecución inicial en demo",
            ),
            FieldHelp(
                field_name="PASS / FAIL / INVALID",
                description="Conteo de validaciones aprobadas, discrepancias de importe y entradas inválidas en Testing Lab.",
                rule_code="BR-08..BR-10",
                example="0 PASS · 1 FAIL · 0 INVALID",
            ),
            FieldHelp(
                field_name="Pass Rate",
                description="Porcentaje exacto en Decimal: PASS / (PASS + FAIL) × 100 (excluye INVALID; muestra N/A si no hay evaluables).",
                rule_code="BR-10",
                example="50.00 % o N/A",
            ),
            FieldHelp(
                field_name="Open / In Progress / Resolved Defects",
                description="Distribución de incidencias trazables por estado del ciclo de vida y tabla de severidad.",
                rule_code="ADR-0005",
                example="1 OPEN (CRITICAL)",
            ),
        ),
        try_this=(
            "Revisa la fila EXE-0001 en Ejecuciones recientes: verás FX-EURUSD-0001 con FAIL / AMOUNT_MISMATCH y diferencia exacta 1000.00.",
            "Activa «Modo guía interactiva» en la barra lateral para seguir los 5 pasos del ciclo QA en vivo.",
        ),
    ),
    "Trade Registration": ViewGuide(
        view_name="Trade Registration",
        summary=(
            "Registro preventivo de contratos FX Forward sintéticos con validación estricta "
            "de reglas BR-01 a BR-07 antes de persistir."
        ),
        how_it_works=(
            "Todos los importes y tasas se capturan como texto puro (Decimal exacto, cero float).",
            "Si alguna regla contractual falla, se muestra el código BR-0x y tus valores permanecen en el formulario para corregirlos.",
            "Ninguna operación inválida o con Trade ID duplicado se persiste jamás en el repositorio.",
        ),
        fields=(
            FieldHelp(
                field_name="Trade ID",
                description="Identificador contractual único y obligatorio del FX Forward (máximo 64 caracteres).",
                rule_code="BR-01",
                example="FX-GBPUSD-0002",
            ),
            FieldHelp(
                field_name="Base / Quote Currency",
                description="Par de divisas del catálogo MVP (EUR, USD, GBP, CHF, CAD); ambas monedas deben ser distintas.",
                rule_code="BR-02 / BR-03",
                example="GBP / USD",
            ),
            FieldHelp(
                field_name="Base Notional (Decimal)",
                description="Nominal principal expresado en Base Currency; estrictamente mayor que cero y cuantizado a 0.01.",
                rule_code="BR-04",
                example="25000.00",
            ),
            FieldHelp(
                field_name="Forward Rate (Decimal exacto)",
                description="Tipo de cambio pactado (Quote por 1 Base); mayor que cero y conservado con precisión decimal exacta sin truncar.",
                rule_code="BR-05",
                example="1.254567",
            ),
            FieldHelp(
                field_name="Trade Date / Settlement Date",
                description="Fechas contractuales del contrato; Settlement Date debe ser estrictamente posterior a Trade Date.",
                rule_code="BR-06",
                example="2026-11-28 → 2027-03-15",
            ),
            FieldHelp(
                field_name="Side",
                description="Dirección del intercambio: BUY_BASE (recibe Base, paga Quote) o SELL_BASE (paga Base, recibe Quote).",
                rule_code="BR-07",
                example="SELL_BASE",
            ),
        ),
        try_this=(
            "Caso de error: intenta registrar FX-EURUSD-0001 (ya existe) y comprueba el rechazo [BR-01] sin perder lo escrito.",
            "Caso válido: registra FX-GBPUSD-0002 (GBP/USD, SELL_BASE, 25000.00 @ 1.254567) y verifica la tasa exacta en la tabla.",
        ),
    ),
    "Testing Lab": ViewGuide(
        view_name="Testing Lab",
        summary=(
            "Laboratorio de validación de cashflows y retests inmutables (append-only) "
            "comparando el importe esperado contra un sistema simulado."
        ),
        how_it_works=(
            "Calcula Expected Quote Amount = Base Notional × Forward Rate en Decimal con redondeo ROUND_HALF_UP a 0.01.",
            "Evalúa difference = abs(Expected - Generated) contra Tolerance: PASS si <= tol, FAIL / AMOUNT_MISMATCH si > tol.",
            "Cada ejecución añade un nuevo registro histórico sin sobrescribir corridas previas; los FAIL abren o vinculan un defecto único.",
        ),
        fields=(
            FieldHelp(
                field_name="Operación a validar (Trade ID)",
                description="Selecciona una operación registrada previamente para contrastar su cashflow contractual.",
                rule_code="BR-01",
                example="FX-EURUSD-0001",
            ),
            FieldHelp(
                field_name="System Generated Quote Amount",
                description="Importe en Quote Currency reportado por el sistema simulado (Decimal >= 0, escrito como texto).",
                rule_code="BR-08",
                example="110000.00 (PASS) o 112000.00 (FAIL)",
            ),
            FieldHelp(
                field_name="Tolerance (Decimal)",
                description="Margen decimal no negativo (>= 0) dentro del cual una diferencia se acepta como PASS.",
                rule_code="BR-09 / BR-10",
                example="0.01 (válida) o -1 (dispara INVALID)",
            ),
            FieldHelp(
                field_name="Nota / Raw Input (opcional)",
                description="Observación libre de auditoría (hasta 500 caracteres); si se deja vacía, se captura el input crudo automáticamente.",
                rule_code="Auditoría",
                example="Retest tras corrección de tasa",
            ),
        ),
        try_this=(
            "Caso borde INVALID: elige FX-EURUSD-0001, pon Amount = 110000.00 y Tolerance = -1 → verás INVALID / BR-09 sin crear defecto.",
            "Retest PASS: corrige Tolerance a 0.01 y ejecuta con 110000.00 → verás PASS vinculado a DEF-0001 y el historial intacto.",
        ),
    ),
    "Defect Management": ViewGuide(
        view_name="Defect Management",
        summary=(
            "Gestión controlada del ciclo de vida de incidencias QA (OPEN → IN_PROGRESS → RESOLVED) "
            "con evidencia obligatoria de retest PASS."
        ),
        how_it_works=(
            "Evita duplicados: varios FAIL de la misma operación y regla se agrupan en un único defecto activo.",
            "Aplica política fail-closed: exige pasar por IN_PROGRESS y contar con un retest PASS posterior al último FAIL antes de cerrar en RESOLVED.",
            "Permite ajustar Severity, Priority y Description (máximo 500 caracteres) preservando la trazabilidad de execution_ids.",
        ),
        fields=(
            FieldHelp(
                field_name="Filtrar defectos por estado",
                description="Acota la tabla a incidencias OPEN, IN_PROGRESS o RESOLVED sin modificar los datos.",
                rule_code="ADR-0005",
                example="OPEN",
            ),
            FieldHelp(
                field_name="Estado destino + Actualizar estado",
                description="Ejecuta transiciones válidas (OPEN → IN_PROGRESS → RESOLVED); bloquea saltos ilegales o cierres sin PASS.",
                rule_code="ADR-0005",
                example="OPEN → IN_PROGRESS → RESOLVED",
            ),
            FieldHelp(
                field_name="Severity / Priority",
                description="Clasificación inicial calculada por umbral de desviación (CRITICAL/HIGH/MEDIUM/LOW), editable por el analista.",
                rule_code="ADR-0005",
                example="CRITICAL / HIGH",
            ),
            FieldHelp(
                field_name="Description",
                description="Notas de investigación del analista QA (límite estricto de 500 caracteres validado en el servicio).",
                rule_code="Validación",
                example="Desviación reproducida en escenario sintético EUR/USD.",
            ),
        ),
        try_this=(
            "Prueba el bloqueo fail-closed: intenta pasar DEF-0001 directo de OPEN a RESOLVED y verifica el rechazo.",
            "Pasa DEF-0001 a IN_PROGRESS y, tras ejecutar un retest PASS en Testing Lab, ciérralo en RESOLVED.",
        ),
    ),
    "Reports": ViewGuide(
        view_name="Reports",
        summary=(
            "Bitácora de auditoría completa con el historial cronológico de ejecuciones, "
            "evidencia detallada por corrida e historial de defectos."
        ),
        how_it_works=(
            "Expone todas las ejecuciones (PASS, FAIL e INVALID) en orden cronológico con filtros combinables.",
            "Al seleccionar una ejecución muestra su snapshot contractual exacto, importes, regla disparada, raw_input y timestamp UTC (sufijo Z).",
            "En ejecuciones INVALID donde un importe no pudo evaluarse, los valores nulos se muestran explícitamente como «—».",
        ),
        fields=(
            FieldHelp(
                field_name="Filtrar ejecuciones por Trade ID / Estado",
                description="Permite aislar todas las corridas de un contrato concreto o revisar únicamente FAIL / INVALID.",
                rule_code="Auditoría",
                example="FX-EURUSD-0001 + INVALID",
            ),
            FieldHelp(
                field_name="Inspeccionar evidencia detallada",
                description="Despliega el snapshot del trade, montos Decimal exactos, diferencia, tolerancia, explicación y raw_input.",
                rule_code="ADR-0004 / ADR-0005",
                example="EXE-0001",
            ),
            FieldHelp(
                field_name="Filtrar historial de defectos por Estado",
                description="Lista la trazabilidad histórica completa de defectos abiertos, en curso o resueltos.",
                rule_code="ADR-0005",
                example="RESOLVED",
            ),
        ),
        try_this=(
            "Filtra ejecuciones por Estado = INVALID tras probar Tolerance = -1 en Testing Lab y comprueba «—» en Tolerance y Difference.",
            "Compara EXE-0001 (FAIL inicial) frente a tu retest PASS para auditar el historial inmutable sin sobrescritura.",
        ),
    ),
}

VIEW_GUIDES: Mapping[str, ViewGuide] = MappingProxyType(_VIEW_GUIDES_DATA)

_WIDGET_TOOLTIPS_DATA: dict[str, str] = {
    # Sidebar
    "guide_toggle": (
        "Muestra arriba de cada vista un recorrido interactivo de 5 pasos que marca "
        "automáticamente tu avance real en el ciclo QA."
    ),
    # Dashboard KPIs
    "kpi_total_trades": "Operaciones FX Forward válidas (BR-01..BR-07) registradas actualmente.",
    "kpi_total_executions": "Total de validaciones y retests inmutables registrados (PASS + FAIL + INVALID).",
    "kpi_pass": "Ejecuciones cuya diferencia absoluta fue menor o igual a la tolerancia (BR-10).",
    "kpi_fail": "Ejecuciones con discrepancia superior a la tolerancia (AMOUNT_MISMATCH).",
    "kpi_invalid": "Evidencias de parámetros inválidos en Testing Lab (BR-08/BR-09); excluidas del Pass Rate.",
    "kpi_pass_rate": "PASS / (PASS + FAIL) × 100 en Decimal (ROUND_HALF_UP a 0.01). Muestra N/A sin evaluables.",
    "kpi_open_defects": "Defectos abiertos pendientes de iniciar investigación.",
    "kpi_in_progress_defects": "Defectos en investigación listos para cerrarse tras un retest PASS posterior.",
    "kpi_resolved_defects": "Defectos cerrados con evidencia auditable de retest PASS.",
    # Trade Registration
    "reg_trade_id": "BR-01: Identificador único y obligatorio (máx. 64 caracteres). Ej: FX-GBPUSD-0002.",
    "reg_base_currency": "BR-02/BR-03: Primera moneda del par (catálogo MVP). Debe diferir de Quote Currency.",
    "reg_quote_currency": "BR-02/BR-03: Segunda moneda del par en la que se calcula el importe esperado.",
    "reg_base_notional": "BR-04: Monto principal en Base Currency (> 0, escrito en texto Decimal). Ej: 100000.00.",
    "reg_forward_rate": "BR-05: Tipo de cambio pactado (> 0, precisión Decimal exacta sin truncar). Ej: 1.1045.",
    "reg_trade_date": "BR-06: Fecha de contratación del FX Forward.",
    "reg_settlement_date": "BR-06: Fecha futura de liquidación; debe ser estrictamente posterior a Trade Date.",
    "reg_side": "BR-07: BUY_BASE (recibe Base, paga Quote) o SELL_BASE (paga Base, recibe Quote).",
    # Testing Lab
    "lab_trade_id": "Operación FX Forward registrada sobre la cual se calculará y validará el cashflow.",
    "lab_generated_amount": "BR-08: Importe en Quote Currency reportado por el sistema simulado (Decimal >= 0).",
    "lab_tolerance": "BR-09/BR-10: Margen decimal >= 0; PASS si abs(Expected - Generated) <= Tolerance.",
    "lab_raw_input": "Nota opcional de auditoría (máx. 500 chars); si se omite se registra el texto crudo automáticamente.",
    # Defect Management
    "def_status_filter": "Filtra la tabla de defectos por su estado en el ciclo OPEN → IN_PROGRESS → RESOLVED.",
    "def_selected_id": "Selecciona el defecto para gestionar sus transiciones de estado o editar sus detalles.",
    "def_target_status": "Solo se permite OPEN → IN_PROGRESS y IN_PROGRESS → RESOLVED (con retest PASS posterior al último FAIL).",
    "def_severity": "Severidad del hallazgo (CRITICAL/HIGH/MEDIUM/LOW), asignada inicialmente por umbral y editable.",
    "def_priority": "Prioridad operativa de atención (HIGH/MEDIUM/LOW).",
    "def_description": "Evidencia o análisis libre del QA Analyst (validado hasta 500 caracteres).",
    # Reports
    "rep_trade_filter": "Restringe el historial de ejecuciones a un Trade ID específico.",
    "rep_exec_status_filter": "Filtra ejecuciones por resultado (PASS, FAIL o INVALID).",
    "rep_selected_execution_id": "Elige una ejecución para inspeccionar su snapshot contractual y evidencia completa.",
    "rep_defect_status_filter": "Filtra el historial completo de defectos por estado.",
}

WIDGET_TOOLTIPS: Mapping[str, str] = MappingProxyType(_WIDGET_TOOLTIPS_DATA)


def get_view_guide(view_name: str) -> ViewGuide:
    """Devuelve la guía contextual de una vista válida de ``NAV_VIEWS``."""
    if view_name not in VIEW_GUIDES:
        raise KeyError(
            f"No existe guía configurada para la vista {view_name!r}. "
            f"Vistas válidas: {', '.join(NAV_VIEWS)}."
        )
    return VIEW_GUIDES[view_name]


def evaluate_qa_journey(
    metrics: DashboardMetrics,
    trades: Sequence[FXForwardTrade],
) -> QAJourneyProgress:
    """Calcula el progreso vivo de los 5 hitos QA usando aritmética entera (0 float)."""
    has_extra_trade = any(trade.trade_id != REFERENCE_TRADE_ID for trade in trades)

    steps = (
        JourneyStep(
            step_number=1,
            title="Explorar el fallo inicial EUR/USD",
            target_view="Dashboard",
            instruction=(
                "Verifica en Dashboard el escenario sintético FX-EURUSD-0001 "
                "(FAIL / AMOUNT_MISMATCH, diferencia 1000.00, DEF-0001 OPEN)."
            ),
            completed=metrics.total_trades >= 1 and metrics.fail_count >= 1,
        ),
        JourneyStep(
            step_number=2,
            title="Registrar una operación FX Forward nueva",
            target_view="Trade Registration",
            instruction=(
                "Crea un contrato distinto a FX-EURUSD-0001 (ej. FX-GBPUSD-0002, "
                "25000.00 @ 1.254567) para comprobar BR-01..BR-07 en Decimal exacto."
            ),
            completed=has_extra_trade,
        ),
        JourneyStep(
            step_number=3,
            title="Ejecutar un retest PASS sin sobrescribir historial",
            target_view="Testing Lab",
            instruction=(
                "Valida FX-EURUSD-0001 con Amount = 110000.00 y Tolerance = 0.01 "
                "para generar PASS y vincularlo al defecto activo."
            ),
            completed=metrics.pass_count >= 1,
        ),
        JourneyStep(
            step_number=4,
            title="Cerrar un defecto en RESOLVED con evidencia PASS",
            target_view="Defect Management",
            instruction=(
                "Transiciona DEF-0001 de OPEN → IN_PROGRESS → RESOLVED "
                "(el sistema verifica que exista el retest PASS posterior al fallo)."
            ),
            completed=metrics.resolved_defects >= 1,
        ),
        JourneyStep(
            step_number=5,
            title="Registrar un caso borde INVALID y auditar en Reports",
            target_view="Reports",
            instruction=(
                "Prueba Tolerance = -1 en Testing Lab (genera evidencia INVALID / BR-09) "
                "y revisa su ficha detallada con «—» en Reports."
            ),
            completed=metrics.invalid_count >= 1,
        ),
    )

    total_count = len(steps)
    completed_count = sum(1 for step in steps if step.completed)
    progress_percent = (completed_count * 100) // total_count
    next_step = next((step for step in steps if not step.completed), None)

    return QAJourneyProgress(
        steps=steps,
        completed_count=completed_count,
        total_count=total_count,
        progress_percent=progress_percent,
        next_step=next_step,
    )
