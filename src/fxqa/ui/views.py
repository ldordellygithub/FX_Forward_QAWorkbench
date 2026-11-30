"""Vistas de presentación en Streamlit para FX Forward QA Workbench.

Todas las cantidades monetarias, tasas y tolerancias se capturan exclusivamente
mediante ``st.text_input`` (prohibido ``st.number_input`` y ``st.slider``) y se
delegan a ``src/fxqa/services/``. Este módulo no importa ``fxqa.domain.cashflow``,
``json`` ni ``fxqa.repositories``.
"""

from __future__ import annotations

from datetime import date, datetime

import streamlit as st

from fxqa.domain.models import (
    DefectNotFoundError,
    DefectPriority,
    DefectSeverity,
    DefectStatus,
    DefectValidationError,
    ExecutionStatus,
    InvalidDefectTransitionError,
)
from fxqa.domain.rules import (
    MAX_DECIMAL_INPUT_LENGTH,
    MAX_RAW_INPUT_LENGTH,
    MAX_TRADE_ID_LENGTH,
)
from fxqa.services.execution_service import ExecutionRunResult
from fxqa.ui.guide import (
    WIDGET_TOOLTIPS,
    evaluate_qa_journey,
    get_view_guide,
)
from fxqa.ui.presenters import (
    DASHBOARD_RECENT_LIMIT,
    SIDE_OPTIONS,
    SUPPORTED_CURRENCY_OPTIONS,
    build_execution_evidence,
    classify_defect_outcome,
    defects_to_rows,
    escape_markdown,
    executions_to_rows,
    filter_executions,
    format_decimal,
    format_pass_rate,
    map_domain_error,
    severity_distribution_rows,
    trades_to_rows,
)
from fxqa.ui.runtime import AppContainer

_DEFAULT_TRADE_DATE = date(2026, 11, 28)
_DEFAULT_SETTLEMENT_DATE = date(2027, 2, 28)


def _narrow_str(value: str | None, fallback: str) -> str:
    return fallback if value is None else value


def _narrow_date(value: object, fallback: date) -> date:
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    return fallback


def _render_view_header(view_name: str, title: str | None = None) -> None:
    """Renderiza el título de la vista junto al popover contextual de ayuda."""
    guide = get_view_guide(view_name)
    header_col, help_col = st.columns([4, 1])
    header_col.header(view_name if title is None else title)
    with help_col.popover("❓ Guía de este módulo"):
        st.markdown(f"**{guide.view_name}** — {guide.summary}")
        tab_how, tab_fields, tab_try = st.tabs(
            ["Cómo funciona", "Campos y reglas", "Qué probar aquí"]
        )
        with tab_how:
            for idx, item in enumerate(guide.how_it_works, start=1):
                st.markdown(f"{idx}. {item}")
        with tab_fields:
            lines = [
                "| Campo | Qué hace | Regla | Ejemplo |",
                "| --- | --- | --- | --- |",
            ]
            for field in guide.fields:
                lines.append(
                    f"| **{field.field_name}** | {field.description} | "
                    f"`{field.rule_code}` | `{field.example}` |"
                )
            st.markdown("\n".join(lines))
        with tab_try:
            for tip in guide.try_this:
                st.markdown(f"- {tip}")


def render_qa_journey_panel(container: AppContainer) -> None:
    """Muestra el recorrido interactivo de 5 pasos sincronizado con el estado real."""
    metrics = container.execution_service.get_dashboard_metrics()
    trades = container.validation_service.list_trades()
    progress = evaluate_qa_journey(metrics, trades)

    with st.container(border=True):
        st.subheader(
            f"🧭 Recorrido QA interactivo · {progress.completed_count}/{progress.total_count} "
            f"pasos completados ({progress.progress_percent} %)"
        )
        st.progress(progress.progress_percent)
        cols = st.columns(progress.total_count)
        for col, step in zip(cols, progress.steps, strict=True):
            icon = "✅" if step.completed else "⬜"
            col.markdown(
                f"{icon} **Paso {step.step_number}**\n\n"
                f"{step.title}\n\n"
                f"*Vista: `{step.target_view}`*"
            )
        if progress.next_step is not None:
            st.caption(
                f"Siguiente paso sugerido → Paso {progress.next_step.step_number} "
                f"({progress.next_step.target_view}): {progress.next_step.instruction}"
            )
        else:
            st.success(
                "¡Recorrido QA completo (5/5)! Has verificado de punta a punta "
                "el ciclo FX Forward."
            )


def render_dashboard(container: AppContainer) -> None:
    """Renderiza el QA Dashboard ejecutivo a partir de ``ExecutionService``."""
    _render_view_header("Dashboard", title="QA Dashboard")

    metrics = container.execution_service.get_dashboard_metrics()
    executions = container.execution_service.list_executions()

    row1 = st.columns(5)
    row1[0].metric(
        "Total Trades",
        str(metrics.total_trades),
        help=WIDGET_TOOLTIPS["kpi_total_trades"],
    )
    row1[1].metric(
        "Total Executions",
        str(metrics.total_executions),
        help=WIDGET_TOOLTIPS["kpi_total_executions"],
    )
    row1[2].metric("PASS", str(metrics.pass_count), help=WIDGET_TOOLTIPS["kpi_pass"])
    row1[3].metric("FAIL", str(metrics.fail_count), help=WIDGET_TOOLTIPS["kpi_fail"])
    row1[4].metric(
        "INVALID",
        str(metrics.invalid_count),
        help=WIDGET_TOOLTIPS["kpi_invalid"],
    )

    row2 = st.columns(4)
    row2[0].metric(
        "Pass Rate",
        format_pass_rate(metrics),
        help=WIDGET_TOOLTIPS["kpi_pass_rate"],
    )
    row2[1].metric(
        "Open Defects",
        str(metrics.open_defects),
        help=WIDGET_TOOLTIPS["kpi_open_defects"],
    )
    row2[2].metric(
        "In Progress Defects",
        str(metrics.in_progress_defects),
        help=WIDGET_TOOLTIPS["kpi_in_progress_defects"],
    )
    row2[3].metric(
        "Resolved Defects",
        str(metrics.resolved_defects),
        help=WIDGET_TOOLTIPS["kpi_resolved_defects"],
    )

    st.subheader("Distribución de severidad de defectos")
    st.dataframe(
        severity_distribution_rows(metrics),
        hide_index=True,
        width="stretch",
    )

    st.subheader("Ejecuciones recientes")
    if not executions:
        st.info(
            "Aún no existen ejecuciones registradas. Registra una operación en "
            "Trade Registration y ejecútala en Testing Lab."
        )
        return

    recent_rows = executions_to_rows(
        executions,
        newest_first=True,
        limit=DASHBOARD_RECENT_LIMIT,
    )
    st.dataframe(recent_rows, hide_index=True, width="stretch")


def render_trade_registration(container: AppContainer) -> None:
    """Renderiza el formulario de alta contractual FX Forward y el listado."""
    _render_view_header("Trade Registration")

    with st.form("trade_registration_form", clear_on_submit=False):
        col1, col2 = st.columns(2)
        with col1:
            trade_id = st.text_input(
                "Trade ID",
                max_chars=MAX_TRADE_ID_LENGTH,
                key="reg_trade_id",
                placeholder="Ej. FX-EURUSD-0002",
                help=WIDGET_TOOLTIPS["reg_trade_id"],
            )
            base_currency = _narrow_str(
                st.selectbox(
                    "Base Currency",
                    SUPPORTED_CURRENCY_OPTIONS,
                    index=0,
                    key="reg_base_currency",
                    help=WIDGET_TOOLTIPS["reg_base_currency"],
                ),
                SUPPORTED_CURRENCY_OPTIONS[0],
            )
            base_notional = st.text_input(
                "Base Notional (Decimal)",
                max_chars=MAX_DECIMAL_INPUT_LENGTH,
                key="reg_base_notional",
                placeholder="Ej. 100000.00",
                help=WIDGET_TOOLTIPS["reg_base_notional"],
            )
            trade_date = _narrow_date(
                st.date_input(
                    "Trade Date",
                    value=_DEFAULT_TRADE_DATE,
                    key="reg_trade_date",
                    help=WIDGET_TOOLTIPS["reg_trade_date"],
                ),
                _DEFAULT_TRADE_DATE,
            )

        with col2:
            side = _narrow_str(
                st.selectbox(
                    "Side",
                    SIDE_OPTIONS,
                    index=0,
                    key="reg_side",
                    help=WIDGET_TOOLTIPS["reg_side"],
                ),
                SIDE_OPTIONS[0],
            )
            quote_currency = _narrow_str(
                st.selectbox(
                    "Quote Currency",
                    SUPPORTED_CURRENCY_OPTIONS,
                    index=1,
                    key="reg_quote_currency",
                    help=WIDGET_TOOLTIPS["reg_quote_currency"],
                ),
                SUPPORTED_CURRENCY_OPTIONS[1],
            )
            forward_rate = st.text_input(
                "Forward Rate (Decimal exacto)",
                max_chars=MAX_DECIMAL_INPUT_LENGTH,
                key="reg_forward_rate",
                placeholder="Ej. 1.1045",
                help=WIDGET_TOOLTIPS["reg_forward_rate"],
            )
            settlement_date = _narrow_date(
                st.date_input(
                    "Settlement Date",
                    value=_DEFAULT_SETTLEMENT_DATE,
                    key="reg_settlement_date",
                    help=WIDGET_TOOLTIPS["reg_settlement_date"],
                ),
                _DEFAULT_SETTLEMENT_DATE,
            )

        submitted = st.form_submit_button("Registrar operación FX Forward")

    if submitted:
        result = container.validation_service.register_trade_from_raw(
            trade_id=trade_id,
            base_currency=base_currency,
            quote_currency=quote_currency,
            base_notional=base_notional,
            forward_rate=forward_rate,
            trade_date=trade_date,
            settlement_date=settlement_date,
            side=side,
        )
        if result.is_valid and result.trade is not None:
            safe_tid = escape_markdown(result.trade.trade_id)
            st.success(
                f"Operación registrada exitosamente: {safe_tid} "
                f"({result.trade.base_currency}/{result.trade.quote_currency}, "
                f"Notional {format_decimal(result.trade.base_notional)} @ "
                f"{format_decimal(result.trade.forward_rate)})."
            )
        else:
            st.error(f"[{result.rule_code}] {escape_markdown(result.explanation)}")

    st.subheader("Operaciones FX Forward registradas")
    trades = container.validation_service.list_trades()
    if not trades:
        st.info("No hay operaciones registradas todavía.")
        return

    st.dataframe(trades_to_rows(trades), hide_index=True, width="stretch")


def _render_execution_run_result(result: ExecutionRunResult) -> None:
    """Muestra el detalle auditable de la última corrida en Testing Lab."""
    exe = result.execution
    cf = result.cashflow
    safe_expl = escape_markdown(exe.explanation)

    if exe.status is ExecutionStatus.PASS:
        st.success(f"[{exe.execution_id}] PASS · {exe.rule_code}: {safe_expl}")
        if result.linked_defects:
            linked_ids = ", ".join(d.defect_id for d in result.linked_defects)
            st.info(
                f"Retest PASS vinculado a defecto(s) activo(s): {linked_ids}. "
                "El estado del defecto no cambia automáticamente; actualiza su "
                "ciclo de vida en Defect Management."
            )
    elif exe.status is ExecutionStatus.FAIL:
        st.error(f"[{exe.execution_id}] FAIL · {exe.rule_code}: {safe_expl}")
        defect_msg = classify_defect_outcome(result)
        if defect_msg is not None:
            st.warning(defect_msg)
    else:
        st.warning(
            f"[{exe.execution_id}] INVALID · {exe.rule_code}: {safe_expl} "
            "(evidencia registrada sin crear ni vincular defectos)."
        )

    cols = st.columns(4)
    cols[0].metric("Expected Quote Amount", format_decimal(exe.expected_quote_amount))
    cols[1].metric(
        "Generated Quote Amount",
        format_decimal(exe.system_generated_quote_amount),
    )
    cols[2].metric("Difference", format_decimal(exe.difference))
    cols[3].metric("Tolerance", format_decimal(exe.tolerance))

    st.markdown(
        f"**Patas del cashflow ({exe.trade_snapshot.side.value}):** "
        f"Recibe `{cf.receive_currency} {format_decimal(cf.receive_amount)}` · "
        f"Paga `{cf.pay_currency} {format_decimal(cf.pay_amount)}`"
    )


def render_testing_lab(container: AppContainer) -> None:
    """Renderiza el laboratorio de validación de cashflows y retests."""
    _render_view_header("Testing Lab")

    trades = container.validation_service.list_trades()
    if not trades:
        extra = (
            " o pulsa «Cargar escenario de referencia» en la barra lateral"
            if container.config.storage_mode == "local"
            else ""
        )
        st.info(
            "No hay operaciones registradas para validar. "
            f"Registra primero un FX Forward en Trade Registration{extra}."
        )
        return

    trade_map = {trade.trade_id: trade for trade in trades}
    trade_ids = list(trade_map.keys())
    selected_trade_id = _narrow_str(
        st.selectbox(
            "Operación a validar (Trade ID)",
            trade_ids,
            key="lab_trade_id",
            help=WIDGET_TOOLTIPS["lab_trade_id"],
        ),
        trade_ids[0],
    )
    selected_trade = trade_map[selected_trade_id]

    st.caption(
        f"Par: {selected_trade.base_currency}/{selected_trade.quote_currency} | "
        f"Side: {selected_trade.side.value} | "
        f"Base Notional: {format_decimal(selected_trade.base_notional)} | "
        f"Forward Rate: {format_decimal(selected_trade.forward_rate)} | "
        f"Fechas: {selected_trade.trade_date.isoformat()} → "
        f"{selected_trade.settlement_date.isoformat()}"
    )

    with st.form("testing_lab_form", clear_on_submit=False):
        col1, col2 = st.columns(2)
        with col1:
            amount_text = st.text_input(
                "System Generated Quote Amount (Decimal)",
                max_chars=MAX_DECIMAL_INPUT_LENGTH,
                key="lab_generated_amount",
                placeholder="Ej. 111000.00 o 110000.00",
                help=WIDGET_TOOLTIPS["lab_generated_amount"],
            )
        with col2:
            tolerance_text = st.text_input(
                "Tolerance (Decimal)",
                value=str(container.config.default_tolerance),
                max_chars=MAX_DECIMAL_INPUT_LENGTH,
                key="lab_tolerance",
                help=WIDGET_TOOLTIPS["lab_tolerance"],
            )
        raw_note = st.text_input(
            "Nota / Raw Input de auditoría (opcional)",
            max_chars=MAX_RAW_INPUT_LENGTH,
            key="lab_raw_input",
            help=WIDGET_TOOLTIPS["lab_raw_input"],
        )
        submitted = st.form_submit_button("Ejecutar validación de cashflow")

    if submitted:
        run_result = container.execution_service.run_validation(
            selected_trade_id,
            amount_text,
            tolerance_text,
            raw_input=raw_note.strip() or None,
        )
        st.session_state["fxqa_last_run_result"] = run_result

    last_result = st.session_state.get("fxqa_last_run_result")
    if (
        isinstance(last_result, ExecutionRunResult)
        and last_result.execution.trade_id == selected_trade_id
    ):
        st.subheader(
            f"Resultado de la última ejecución ({escape_markdown(selected_trade_id)})"
        )
        _render_execution_run_result(last_result)

    st.subheader(f"Historial de ejecuciones de {escape_markdown(selected_trade_id)}")
    trade_execs = container.execution_service.list_executions(
        trade_id=selected_trade_id
    )
    if not trade_execs:
        st.info("Esta operación aún no tiene ejecuciones registradas.")
        return

    st.dataframe(executions_to_rows(trade_execs), hide_index=True, width="stretch")


def render_defect_management(container: AppContainer) -> None:
    """Renderiza el tablero de gestión del ciclo de vida y detalles de defectos."""
    _render_view_header("Defect Management")

    status_filter_options = ("Todos", *(s.value for s in DefectStatus))
    status_label = _narrow_str(
        st.selectbox(
            "Filtrar defectos por estado",
            status_filter_options,
            key="def_status_filter",
            help=WIDGET_TOOLTIPS["def_status_filter"],
        ),
        "Todos",
    )
    status_filter = None if status_label == "Todos" else DefectStatus(status_label)
    defects = container.defect_service.list_defects(status=status_filter)

    if not defects:
        st.info("No hay defectos registrados que coincidan con el filtro seleccionado.")
        return

    st.dataframe(defects_to_rows(defects), hide_index=True, width="stretch")

    defect_map = {defect.defect_id: defect for defect in defects}
    defect_ids = list(defect_map.keys())
    selected_id = _narrow_str(
        st.selectbox(
            "Seleccionar defecto a gestionar",
            defect_ids,
            key="def_selected_id",
            help=WIDGET_TOOLTIPS["def_selected_id"],
        ),
        defect_ids[0],
    )
    selected = defect_map[selected_id]

    st.subheader(f"Ciclo de vida · {selected.defect_id}")
    st.markdown(
        f"**Estado actual:** `{selected.status.value}` · "
        f"**Trade:** `{escape_markdown(selected.trade_id)}` · "
        f"**Regla:** `{selected.rule_code}` · "
        f"**Diferencia:** `{format_decimal(selected.difference)}` · "
        f"**Ejecuciones vinculadas:** `{', '.join(selected.execution_ids)}`"
    )

    all_statuses = tuple(s.value for s in DefectStatus)
    target_label = _narrow_str(
        st.selectbox(
            "Estado destino",
            all_statuses,
            index=all_statuses.index(selected.status.value),
            key=f"defect_target_status_{selected.defect_id}",
            help=WIDGET_TOOLTIPS["def_target_status"],
        ),
        selected.status.value,
    )
    if st.button(
        "Actualizar estado",
        key=f"defect_transition_btn_{selected.defect_id}",
    ):
        try:
            updated = container.defect_service.transition_status(
                selected.defect_id,
                DefectStatus(target_label),
            )
        except (InvalidDefectTransitionError, DefectNotFoundError) as exc:
            st.error(map_domain_error(exc, container.config.storage_mode))
        else:
            st.session_state["fxqa_flash_message"] = (
                "success",
                f"Defecto {updated.defect_id} actualizado a estado {updated.status.value}.",
            )
            st.rerun()

    st.subheader(f"Editar detalles · {selected.defect_id}")
    severity_options = tuple(s.value for s in DefectSeverity)
    priority_options = tuple(p.value for p in DefectPriority)
    with st.form(f"defect_details_form_{selected.defect_id}"):
        col1, col2 = st.columns(2)
        with col1:
            new_severity = _narrow_str(
                st.selectbox(
                    "Severity",
                    severity_options,
                    index=severity_options.index(selected.severity.value),
                    key=f"defect_severity_{selected.defect_id}",
                    help=WIDGET_TOOLTIPS["def_severity"],
                ),
                selected.severity.value,
            )
        with col2:
            new_priority = _narrow_str(
                st.selectbox(
                    "Priority",
                    priority_options,
                    index=priority_options.index(selected.priority.value),
                    key=f"defect_priority_{selected.defect_id}",
                    help=WIDGET_TOOLTIPS["def_priority"],
                ),
                selected.priority.value,
            )
        new_description = st.text_area(
            "Description (máximo 500 caracteres)",
            value=selected.description,
            key=f"defect_description_{selected.defect_id}",
            help=WIDGET_TOOLTIPS["def_description"],
        )
        save_details = st.form_submit_button("Guardar detalles del defecto")

    if save_details:
        try:
            updated = container.defect_service.update_defect_details(
                selected.defect_id,
                severity=DefectSeverity(new_severity),
                priority=DefectPriority(new_priority),
                description=new_description,
            )
        except (DefectValidationError, DefectNotFoundError) as exc:
            st.error(map_domain_error(exc, container.config.storage_mode))
        else:
            st.session_state["fxqa_flash_message"] = (
                "success",
                (
                    f"Detalles de {updated.defect_id} guardados "
                    f"(Severity: {updated.severity.value}, Priority: {updated.priority.value})."
                ),
            )
            st.rerun()


def render_reports(container: AppContainer) -> None:
    """Renderiza el historial auditable completo de ejecuciones, evidencia y defectos."""
    _render_view_header("Reports")

    st.subheader("Historial de ejecuciones")
    all_executions = container.execution_service.list_executions()
    all_trades = container.validation_service.list_trades()
    trade_ids_available = sorted(
        {exe.trade_id for exe in all_executions} | {t.trade_id for t in all_trades}
    )

    col1, col2 = st.columns(2)
    with col1:
        trade_filter_label = _narrow_str(
            st.selectbox(
                "Filtrar ejecuciones por Trade ID",
                ("Todos", *trade_ids_available),
                key="rep_trade_filter",
                help=WIDGET_TOOLTIPS["rep_trade_filter"],
            ),
            "Todos",
        )
    with col2:
        exec_status_label = _narrow_str(
            st.selectbox(
                "Filtrar ejecuciones por Estado",
                ("Todos", *(s.value for s in ExecutionStatus)),
                key="rep_exec_status_filter",
                help=WIDGET_TOOLTIPS["rep_exec_status_filter"],
            ),
            "Todos",
        )

    filtered_executions = filter_executions(
        all_executions,
        trade_id=None if trade_filter_label == "Todos" else trade_filter_label,
        status=(
            None if exec_status_label == "Todos" else ExecutionStatus(exec_status_label)
        ),
    )

    if not filtered_executions:
        st.info("No hay ejecuciones que coincidan con los filtros seleccionados.")
    else:
        st.dataframe(
            executions_to_rows(filtered_executions),
            hide_index=True,
            width="stretch",
        )

        exec_map = {exe.execution_id: exe for exe in filtered_executions}
        exec_ids = list(exec_map.keys())
        selected_exec_id = _narrow_str(
            st.selectbox(
                "Inspeccionar evidencia detallada de ejecución",
                exec_ids,
                key="rep_selected_execution_id",
                help=WIDGET_TOOLTIPS["rep_selected_execution_id"],
            ),
            exec_ids[0],
        )
        evidence = build_execution_evidence(exec_map[selected_exec_id])
        st.markdown(f"**Evidencia completa · `{selected_exec_id}`**")
        st.dataframe(
            [{"Campo": field, "Valor": value} for field, value in evidence.items()],
            hide_index=True,
            width="stretch",
        )

    st.subheader("Historial de defectos")
    def_status_label = _narrow_str(
        st.selectbox(
            "Filtrar historial de defectos por Estado",
            ("Todos", *(s.value for s in DefectStatus)),
            key="rep_defect_status_filter",
            help=WIDGET_TOOLTIPS["rep_defect_status_filter"],
        ),
        "Todos",
    )
    filtered_defects = container.defect_service.list_defects(
        status=(None if def_status_label == "Todos" else DefectStatus(def_status_label))
    )

    if not filtered_defects:
        st.info("No hay defectos que coincidan con el filtro de estado seleccionado.")
        return

    st.dataframe(defects_to_rows(filtered_defects), hide_index=True, width="stretch")
