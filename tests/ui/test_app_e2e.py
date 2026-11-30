"""Pruebas E2E de interfaz Streamlit usando streamlit.testing.v1.AppTest."""

from __future__ import annotations

import json
import logging
from collections.abc import Iterator
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from fxqa.domain.models import ForwardSide, FXForwardTrade
from fxqa.repositories import JsonRepository
from fxqa.ui.presenters import NAV_VIEWS
from fxqa.ui.runtime import SESSION_TEMP_PREFIX, AppContainer

REPO_ROOT = Path(__file__).resolve().parents[2]
APP_FILE = REPO_ROOT / "app.py"


@pytest.fixture(autouse=True)
def _clean_env_and_protect_repo_data(
    monkeypatch: pytest.MonkeyPatch,
) -> Iterator[None]:
    """Aísla variables FXQA_* y protege el directorio data/ del repositorio."""
    data_dir = REPO_ROOT / "data"
    existed_before = data_dir.exists()
    monkeypatch.delenv("FXQA_STORAGE_MODE", raising=False)
    monkeypatch.delenv("FXQA_DATA_DIR", raising=False)
    monkeypatch.delenv("FXQA_DEFAULT_TOLERANCE", raising=False)
    yield
    if not existed_before:
        assert not data_dir.exists(), (
            "Las pruebas UI jamás deben crear data/ en el repo."
        )


def _run_app() -> AppTest:
    at = AppTest.from_file(str(APP_FILE), default_timeout=20)
    at.run()
    assert not at.exception, f"Excepción no controlada en AppTest: {at.exception}"
    return at


def _metric_map(at: AppTest) -> dict[str, str]:
    return {metric.label: str(metric.value) for metric in at.metric}


def _select_view(at: AppTest, view_name: str) -> None:
    at.sidebar.radio(key="fxqa_nav_view").set_value(view_name).run()
    assert not at.exception, f"Excepción al abrir '{view_name}': {at.exception}"


def _defect_widget_id(field: str, defect_id: str = "DEF-0001") -> str:
    return f"defect_{field}_{defect_id}"


# ---------------------------------------------------------------------------
# (a) y (b): Arranque seguro por defecto (session_temp), precarga EUR/USD,
# reutilización de sesión y navegación por las 5 vistas con disclaimer
# ---------------------------------------------------------------------------


@pytest.mark.req(
    "fase-3-interfaz-streamlit-y-demo:1.1",
    "fase-3-interfaz-streamlit-y-demo:1.6",
    "fase-3-interfaz-streamlit-y-demo:2.1",
    "fase-3-interfaz-streamlit-y-demo:3.1",
    "fase-3-interfaz-streamlit-y-demo:3.2",
    "fase-3-interfaz-streamlit-y-demo:3.3",
    "fase-3-interfaz-streamlit-y-demo:3.4",
    "fase-3-interfaz-streamlit-y-demo:4.1",
    "fase-3-interfaz-streamlit-y-demo:4.3",
    "fase-3-interfaz-streamlit-y-demo:4.4",
    "fase-3-interfaz-streamlit-y-demo:10.3",
    "fase-3-interfaz-streamlit-y-demo:10.4",
    "fase-3-interfaz-streamlit-y-demo:NFR-2",
    "fase-3-interfaz-streamlit-y-demo:NFR-5",
)
def test_default_session_temp_preload_dashboard_and_five_views() -> None:
    at = _run_app()

    # Contenedor creado en directorio fxqa-session-* y reutilizado entre reruns
    container = at.session_state["fxqa_container"]
    assert isinstance(container, AppContainer)
    assert container.config.storage_mode == "session_temp"
    assert container.active_data_dir.name.startswith(SESSION_TEMP_PREFIX)
    assert container.resettable_repo is not None
    initial_dir = container.active_data_dir

    # KPIs iniciales del escenario EUR/USD precargado
    metrics = _metric_map(at)
    assert metrics["Total Trades"] == "1"
    assert metrics["Total Executions"] == "1"
    assert metrics["PASS"] == "0"
    assert metrics["FAIL"] == "1"
    assert metrics["INVALID"] == "0"
    assert metrics["Pass Rate"] == "0.00 %"
    assert metrics["Open Defects"] == "1"
    assert metrics["In Progress Defects"] == "0"
    assert metrics["Resolved Defects"] == "0"

    # Tabla de distribución de severidad (Req 4.1)
    sev_map = {
        row["Severity"]: row["Count"]
        for row in at.dataframe[0].value.to_dict(orient="records")
    }
    assert sev_map == {"CRITICAL": 1, "HIGH": 0, "MEDIUM": 0, "LOW": 0}

    # Tabla de ejecuciones recientes muestra diferencia exacta "1000.00"
    recent_records = at.dataframe[1].value.to_dict(orient="records")
    assert recent_records[0]["Execution ID"] == "EXE-0001"
    assert recent_records[0]["Trade ID"] == "FX-EURUSD-0001"
    assert recent_records[0]["Status"] == "FAIL"
    assert recent_records[0]["Rule Code"] == "AMOUNT_MISMATCH"
    assert recent_records[0]["Difference"] == "1000.00"

    # Navegar por las 5 vistas: disclaimer permanente, enlace GitHub, modo activo y sin nuevo tmpdir
    assert tuple(at.sidebar.radio(key="fxqa_nav_view").options) == NAV_VIEWS
    assert any(
        "https://github.com/ldordellygithub/FX_Forward_QAWorkbench" in md.value
        for md in at.sidebar.markdown
    )
    assert any("session_temp" in cap.value for cap in at.sidebar.caption)
    for view_name in NAV_VIEWS:
        _select_view(at, view_name)
        info_texts = [box.value.lower() for box in at.info]
        assert any(
            "sintéticos" in txt
            and "no está conectada a murex mx.3" in txt
            and "efímera" in txt
            for txt in info_texts
        ), f"Falta aviso permanente en vista {view_name}"
        assert at.session_state["fxqa_container"].active_data_dir == initial_dir


# ---------------------------------------------------------------------------
# (c): Trade Registration — alta válida y rechazo INVALID conservando valores
# ---------------------------------------------------------------------------


@pytest.mark.req(
    "fase-3-interfaz-streamlit-y-demo:5.1",
    "fase-3-interfaz-streamlit-y-demo:5.2",
    "fase-3-interfaz-streamlit-y-demo:5.3",
    "fase-3-interfaz-streamlit-y-demo:5.4",
    "fase-3-interfaz-streamlit-y-demo:5.5",
    "fase-3-interfaz-streamlit-y-demo:10.3",
    "fase-3-interfaz-streamlit-y-demo:10.4",
    "fase-3-interfaz-streamlit-y-demo:NFR-5",
)
def test_trade_registration_valid_and_invalid_preserves_inputs() -> None:
    at = _run_app()
    _select_view(at, "Trade Registration")

    # Verificar límites de longitud en la interfaz (64 chars)
    assert at.text_input(key="reg_trade_id").max_chars == 64
    assert at.text_input(key="reg_base_notional").max_chars == 64
    assert at.text_input(key="reg_forward_rate").max_chars == 64

    # 1. Intento inválido: Trade ID duplicado (BR-01) -> conserva campos, 0 persistidos
    at.text_input(key="reg_trade_id").set_value("FX-EURUSD-0001")
    at.text_input(key="reg_base_notional").set_value("50000.00")
    at.text_input(key="reg_forward_rate").set_value("1.234567")
    at.button[0].click().run()
    assert not at.exception
    assert any("BR-01" in err.value for err in at.error)
    assert at.text_input(key="reg_trade_id").value == "FX-EURUSD-0001"
    assert at.text_input(key="reg_forward_rate").value == "1.234567"

    # 2. Intento inválido: monedas iguales (BR-02)
    at.text_input(key="reg_trade_id").set_value("FX-BAD-0002")
    at.selectbox(key="reg_base_currency").set_value("EUR")
    at.selectbox(key="reg_quote_currency").set_value("EUR")
    at.button[0].click().run()
    assert any("BR-02" in err.value for err in at.error)

    # 3. Intento válido con tasa exacta de 6 decimales y SELL_BASE
    at.text_input(key="reg_trade_id").set_value("FX-GBPUSD-0002")
    at.selectbox(key="reg_base_currency").set_value("GBP")
    at.selectbox(key="reg_quote_currency").set_value("USD")
    at.text_input(key="reg_base_notional").set_value("25000.00")
    at.text_input(key="reg_forward_rate").set_value("1.254567")
    at.date_input(key="reg_trade_date").set_value(date(2026, 11, 28))
    at.date_input(key="reg_settlement_date").set_value(date(2027, 3, 15))
    at.selectbox(key="reg_side").set_value("SELL_BASE")
    at.button[0].click().run()
    assert not at.exception
    assert any("FX-GBPUSD-0002" in ok.value for ok in at.success)

    # Tabla conserva precisión exacta de forward_rate (sin truncar a 2 decimales)
    rows = at.dataframe[0].value.to_dict(orient="records")
    new_row = next(r for r in rows if r["Trade ID"] == "FX-GBPUSD-0002")
    assert new_row["Base Notional"] == "25000.00"
    assert new_row["Forward Rate"] == "1.254567"

    # Dashboard incrementa total_trades a 2 y Testing Lab lista el nuevo trade
    _select_view(at, "Dashboard")
    assert _metric_map(at)["Total Trades"] == "2"

    _select_view(at, "Testing Lab")
    assert "FX-GBPUSD-0002" in at.selectbox(key="lab_trade_id").options


# ---------------------------------------------------------------------------
# (d) y (e): Testing Lab (FAIL deduplicado, INVALID, retest PASS),
# Defect Management (transiciones válidas/ilegales, edición y límite 500)
# y Reports (filtros y evidencia detallada con "—")
# ---------------------------------------------------------------------------


@pytest.mark.req(
    "fase-3-interfaz-streamlit-y-demo:6.1",
    "fase-3-interfaz-streamlit-y-demo:6.2",
    "fase-3-interfaz-streamlit-y-demo:6.3",
    "fase-3-interfaz-streamlit-y-demo:6.4",
    "fase-3-interfaz-streamlit-y-demo:6.6",
    "fase-3-interfaz-streamlit-y-demo:7.1",
    "fase-3-interfaz-streamlit-y-demo:7.2",
    "fase-3-interfaz-streamlit-y-demo:7.3",
    "fase-3-interfaz-streamlit-y-demo:7.4",
    "fase-3-interfaz-streamlit-y-demo:7.5",
    "fase-3-interfaz-streamlit-y-demo:8.1",
    "fase-3-interfaz-streamlit-y-demo:8.2",
    "fase-3-interfaz-streamlit-y-demo:8.3",
    "fase-3-interfaz-streamlit-y-demo:8.4",
    "fase-3-interfaz-streamlit-y-demo:10.3",
    "fase-3-interfaz-streamlit-y-demo:10.4",
)
def test_full_qa_cycle_fail_invalid_retest_defect_lifecycle_and_reports() -> None:
    at = _run_app()

    # 1. Testing Lab: segundo FAIL -> vincula al defecto activo DEF-0001
    _select_view(at, "Testing Lab")
    assert at.text_input(key="lab_tolerance").value == "0.01"
    at.text_input(key="lab_generated_amount").set_value("112000.00")
    at.text_input(key="lab_raw_input").set_value("   ")  # solo espacios -> auto raw
    at.button[0].click().run()
    assert not at.exception
    assert any("EXE-0002" in err.value and "FAIL" in err.value for err in at.error)
    assert any(
        "vinculó al defecto activo existente DEF-0001" in warn.value
        for warn in at.warning
    )
    assert any("Recibe `EUR 100000.00`" in md.value for md in at.markdown)

    # 2. Testing Lab: tolerancia negativa -> evidencia INVALID (BR-09) sin defecto
    at.text_input(key="lab_generated_amount").set_value("110000.00")
    at.text_input(key="lab_tolerance").set_value("-1")
    at.button[0].click().run()
    assert not at.exception
    assert any(
        "EXE-0003" in warn.value and "INVALID" in warn.value and "BR-09" in warn.value
        for warn in at.warning
    )

    # 3. Defect Management: intento ilegal OPEN -> RESOLVED rechazado
    _select_view(at, "Defect Management")
    at.selectbox(key=_defect_widget_id("target_status")).set_value("RESOLVED")
    at.button(key=_defect_widget_id("transition_btn")).click().run()
    assert not at.exception
    assert at.error, "Debe rechazar OPEN -> RESOLVED directamente."
    assert at.dataframe[0].value.to_dict(orient="records")[0]["Status"] == "OPEN"

    # 4. Transición válida OPEN -> IN_PROGRESS (refresca tabla vía flash + rerun)
    at.selectbox(key=_defect_widget_id("target_status")).set_value("IN_PROGRESS")
    at.button(key=_defect_widget_id("transition_btn")).click().run()
    assert not at.exception
    assert any("IN_PROGRESS" in ok.value for ok in at.success)
    assert at.dataframe[0].value.to_dict(orient="records")[0]["Status"] == "IN_PROGRESS"

    # 5. Intento ilegal IN_PROGRESS -> RESOLVED sin retest PASS posterior
    at.selectbox(key=_defect_widget_id("target_status")).set_value("RESOLVED")
    at.button(key=_defect_widget_id("transition_btn")).click().run()
    assert at.error, "Debe rechazar cierre sin retest PASS."

    # 6. Editar detalles: rechazo > 500 chars y luego actualización válida
    at.text_area(key=_defect_widget_id("description")).set_value("x" * 501)
    at.button[1].click().run()
    assert any("500" in err.value for err in at.error)

    at.selectbox(key=_defect_widget_id("severity")).set_value("HIGH")
    at.selectbox(key=_defect_widget_id("priority")).set_value("MEDIUM")
    at.text_area(key=_defect_widget_id("description")).set_value(
        "Desviación validada por QA financiero."
    )
    at.button[1].click().run()
    assert not at.exception
    assert any("Detalles de DEF-0001 guardados" in ok.value for ok in at.success)
    updated_row = at.dataframe[0].value.to_dict(orient="records")[0]
    assert updated_row["Severity"] == "HIGH"
    assert updated_row["Priority"] == "MEDIUM"
    assert updated_row["Description"] == "Desviación validada por QA financiero."

    # 7. Testing Lab: retest PASS (110000.00 con tol 0.01) -> conserva historial append-only
    _select_view(at, "Testing Lab")
    at.text_input(key="lab_generated_amount").set_value("110000.00")
    at.text_input(key="lab_tolerance").set_value("0.01")
    at.button[0].click().run()
    assert not at.exception
    assert any("EXE-0004" in ok.value and "PASS" in ok.value for ok in at.success)
    assert any("DEF-0001" in info.value for info in at.info)
    # Todas las 4 ejecuciones visibles en el historial append-only
    history = at.dataframe[0].value.to_dict(orient="records")
    assert [row["Execution ID"] for row in history] == [
        "EXE-0001",
        "EXE-0002",
        "EXE-0003",
        "EXE-0004",
    ]

    # 8. Defect Management: ahora IN_PROGRESS -> RESOLVED sí prospera
    _select_view(at, "Defect Management")
    at.selectbox(key=_defect_widget_id("target_status")).set_value("RESOLVED")
    at.button(key=_defect_widget_id("transition_btn")).click().run()
    assert not at.exception
    assert any("RESOLVED" in ok.value for ok in at.success)
    assert at.dataframe[0].value.to_dict(orient="records")[0]["Status"] == "RESOLVED"

    # Filtro de estado en Defect Management (Req 7.1)
    at.selectbox(key="def_status_filter").set_value("OPEN").run()
    assert not at.exception
    assert any("No hay defectos" in info.value for info in at.info)
    at.selectbox(key="def_status_filter").set_value("RESOLVED").run()
    assert len(at.dataframe[0].value.to_dict(orient="records")) == 1

    # 9. Reports: filtros por trade_id y status y detalle de evidencia INVALID con "—"
    _select_view(at, "Reports")
    at.selectbox(key="rep_trade_filter").set_value("FX-EURUSD-0001").run()
    assert not at.exception
    assert len(at.dataframe[0].value.to_dict(orient="records")) == 4
    at.selectbox(key="rep_exec_status_filter").set_value("INVALID").run()
    assert not at.exception
    filtered_rows = at.dataframe[0].value.to_dict(orient="records")
    assert len(filtered_rows) == 1
    assert filtered_rows[0]["Execution ID"] == "EXE-0003"
    evidence_map = {
        row["Campo"]: row["Valor"]
        for row in at.dataframe[1].value.to_dict(orient="records")
    }
    assert evidence_map["Tolerance"] == "—"
    assert evidence_map["Difference"] == "—"
    assert "Raw Input" in evidence_map
    assert evidence_map["Executed At (UTC)"].endswith("Z")

    # Filtro sin resultados en defectos (OPEN -> vacío porque DEF-0001 está RESOLVED)
    at.selectbox(key="rep_defect_status_filter").set_value("OPEN").run()
    assert any("No hay defectos" in info.value for info in at.info)


# ---------------------------------------------------------------------------
# (f) y (g): Property 1 (aislamiento entre dos sesiones) y Property 3 (Reset)
# ---------------------------------------------------------------------------


@pytest.mark.req(
    "fase-3-interfaz-streamlit-y-demo:1.3",
    "fase-3-interfaz-streamlit-y-demo:2.2",
    "fase-3-interfaz-streamlit-y-demo:2.5",
    "fase-3-interfaz-streamlit-y-demo:10.3",
    "fase-3-interfaz-streamlit-y-demo:10.4",
)
def test_property_3_demo_reset_and_session_isolation() -> None:
    session_a = _run_app()
    session_b = _run_app()

    dir_a = session_a.session_state["fxqa_container"].active_data_dir
    dir_b = session_b.session_state["fxqa_container"].active_data_dir
    assert dir_a != dir_b

    # Crear un trade y una ejecución extra en sesión A
    _select_view(session_a, "Trade Registration")
    session_a.text_input(key="reg_trade_id").set_value("FX-CADUSD-0099")
    session_a.selectbox(key="reg_base_currency").set_value("CAD")
    session_a.selectbox(key="reg_quote_currency").set_value("USD")
    session_a.text_input(key="reg_base_notional").set_value("10000.00")
    session_a.text_input(key="reg_forward_rate").set_value("0.7500")
    session_a.button[0].click().run()
    assert any("FX-CADUSD-0099" in ok.value for ok in session_a.success)

    # Crear un trade distinto en sesión B
    _select_view(session_b, "Trade Registration")
    session_b.text_input(key="reg_trade_id").set_value("FX-CHFUSD-0088")
    session_b.selectbox(key="reg_base_currency").set_value("CHF")
    session_b.selectbox(key="reg_quote_currency").set_value("USD")
    session_b.text_input(key="reg_base_notional").set_value("20000.00")
    session_b.text_input(key="reg_forward_rate").set_value("1.1200")
    session_b.button[0].click().run()
    assert any("FX-CHFUSD-0088" in ok.value for ok in session_b.success)

    # Verificar aislamiento: sesión B nunca ve FX-CADUSD-0099
    ids_b = {
        r["Trade ID"] for r in session_b.dataframe[0].value.to_dict(orient="records")
    }
    assert "FX-CHFUSD-0088" in ids_b
    assert "FX-CADUSD-0099" not in ids_b

    # Ejecutar una corrida en Testing Lab de A para poblar fxqa_last_run_result
    _select_view(session_a, "Testing Lab")
    session_a.text_input(key="lab_generated_amount").set_value("110000.00")
    session_a.main.button[0].click().run()
    assert "fxqa_last_run_result" in session_a.session_state
    assert any("EXE-0002" in ok.value for ok in session_a.success)

    # Cambiar al trade FX-CADUSD-0099 no debe mostrar el resultado de FX-EURUSD-0001
    session_a.selectbox(key="lab_trade_id").set_value("FX-CADUSD-0099").run()
    assert not session_a.exception
    assert not any("EXE-0002" in ok.value for ok in session_a.success)

    # Modificar DEF-0001 en Defect Management y pulsar Reset ahí mismo -> widgets sincronizados
    _select_view(session_a, "Defect Management")
    session_a.selectbox(key=_defect_widget_id("severity")).set_value("LOW")
    session_a.main.button[1].click().run()
    assert (
        session_a.dataframe[0].value.to_dict(orient="records")[0]["Severity"] == "LOW"
    )

    # Pulsar Reset en sesión A -> vuelve exactamente al estado EUR/USD y limpia widgets
    session_a.sidebar.button(key="btn_reset_demo").click().run()
    assert not session_a.exception
    assert "fxqa_last_run_result" not in session_a.session_state
    assert any("restablecidos" in ok.value.lower() for ok in session_a.success)
    assert (
        session_a.dataframe[0].value.to_dict(orient="records")[0]["Severity"]
        == "CRITICAL"
    )
    assert session_a.selectbox(key=_defect_widget_id("severity")).value == "CRITICAL"

    _select_view(session_a, "Dashboard")
    metrics_a = _metric_map(session_a)
    assert metrics_a["Total Trades"] == "1"
    assert metrics_a["Total Executions"] == "1"
    assert metrics_a["Open Defects"] == "1"

    # Sesión B permanece intacta con sus 2 trades
    _select_view(session_b, "Dashboard")
    assert _metric_map(session_b)["Total Trades"] == "2"


# ---------------------------------------------------------------------------
# (h): Modo local sin botón de reinicio, estado vacío (N/A) y carga idempotente
# ---------------------------------------------------------------------------


@pytest.mark.req(
    "fase-3-interfaz-streamlit-y-demo:1.2",
    "fase-3-interfaz-streamlit-y-demo:2.3",
    "fase-3-interfaz-streamlit-y-demo:2.4",
    "fase-3-interfaz-streamlit-y-demo:3.3",
    "fase-3-interfaz-streamlit-y-demo:4.2",
    "fase-3-interfaz-streamlit-y-demo:6.5",
    "fase-3-interfaz-streamlit-y-demo:10.3",
    "fase-3-interfaz-streamlit-y-demo:10.4",
)
def test_local_mode_no_reset_button_empty_views_and_idempotent_seed(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.setenv("FXQA_STORAGE_MODE", "local")
    monkeypatch.setenv("FXQA_DATA_DIR", str(tmp_path))

    at = _run_app()
    container = at.session_state["fxqa_container"]
    assert container.config.storage_mode == "local"
    assert container.active_data_dir == tmp_path.resolve()
    assert container.resettable_repo is None

    # Botón destructivo Reset ausente; solo existe "Cargar escenario de referencia"
    sidebar_keys = [btn.key for btn in at.sidebar.button]
    assert "btn_reset_demo" not in sidebar_keys
    assert "btn_seed_local" in sidebar_keys

    # Dashboard vacío muestra pass_rate = N/A
    metrics = _metric_map(at)
    assert metrics["Total Trades"] == "0"
    assert metrics["Pass Rate"] == "N/A"

    # Las 5 vistas renderizan sin excepciones con repositorio vacío + mensaje informativo (Req 3.3)
    for empty_view in NAV_VIEWS:
        _select_view(at, empty_view)
        assert len(at.info) >= 2, (
            f"La vista vacía '{empty_view}' debe mostrar aviso permanente y mensaje vacío."
        )

    # Testing Lab vacío guía a Trade Registration sin mostrar formulario
    _select_view(at, "Testing Lab")
    assert any("Trade Registration" in info.value for info in at.info)
    assert len(at.main.button) == 0

    # Cargar escenario de referencia dos veces -> idempotente (1 trade, 1 exec, 1 defect)
    at.sidebar.button(key="btn_seed_local").click().run()
    assert not at.exception
    at.sidebar.button(key="btn_seed_local").click().run()
    assert not at.exception

    _select_view(at, "Dashboard")
    metrics_after = _metric_map(at)
    assert metrics_after["Total Trades"] == "1"
    assert metrics_after["Total Executions"] == "1"
    assert metrics_after["Open Defects"] == "1"


# ---------------------------------------------------------------------------
# Manejo de errores: env inválidas, JSON corrupto, límite 500,
# TradeNotFoundError y excepción inesperada con logging sin trazas
# ---------------------------------------------------------------------------


@pytest.mark.req(
    "fase-3-interfaz-streamlit-y-demo:1.4",
    "fase-3-interfaz-streamlit-y-demo:1.5",
    "fase-3-interfaz-streamlit-y-demo:9.1",
    "fase-3-interfaz-streamlit-y-demo:10.4",
)
def test_invalid_env_warnings_and_corrupt_json_preserved(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    # 1. Variables FXQA_* inválidas muestran avisos y caen a session_temp + 0.01
    monkeypatch.setenv("FXQA_STORAGE_MODE", "invalid_cloud")
    monkeypatch.setenv("FXQA_DEFAULT_TOLERANCE", "not-a-number")
    at_warn = _run_app()
    assert len(at_warn.warning) >= 2
    assert at_warn.session_state["fxqa_container"].config.storage_mode == "session_temp"
    assert at_warn.session_state["fxqa_container"].config.default_tolerance == Decimal(
        "0.01"
    )

    # 2. JSON corrupto en modo local: muestra error accionable sin sobrescribir
    corrupt_payload = "{json-corrupto-no-valido"
    trades_file = tmp_path / "trades.json"
    trades_file.write_text(corrupt_payload, encoding="utf-8")
    monkeypatch.setenv("FXQA_STORAGE_MODE", "local")
    monkeypatch.setenv("FXQA_DATA_DIR", str(tmp_path))
    monkeypatch.delenv("FXQA_DEFAULT_TOLERANCE", raising=False)

    at_corrupt = _run_app()
    assert any("JSON corrupto" in err.value for err in at_corrupt.error)
    assert any("sintéticos" in info.value.lower() for info in at_corrupt.info)
    assert tuple(at_corrupt.sidebar.radio(key="fxqa_nav_view").options) == NAV_VIEWS
    assert trades_file.read_text(encoding="utf-8") == corrupt_payload

    # Pulsar "Cargar escenario de referencia" con JSON corrupto también queda protegido
    at_corrupt.sidebar.button(key="btn_seed_local").click().run()
    assert not at_corrupt.exception
    assert any("JSON corrupto" in err.value for err in at_corrupt.error)
    assert trades_file.read_text(encoding="utf-8") == corrupt_payload


@pytest.mark.req(
    "fase-3-interfaz-streamlit-y-demo:9.2",
    "fase-3-interfaz-streamlit-y-demo:9.3",
    "fase-3-interfaz-streamlit-y-demo:9.4",
    "fase-3-interfaz-streamlit-y-demo:10.4",
)
def test_storage_limit_trade_not_found_and_unexpected_error_boundary(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    # 1. StorageLimitExceededError al intentar registrar el trade #501
    repo = JsonRepository(tmp_path)
    trades_payload = [
        {
            "trade_id": f"FX-LIM-{i:04d}",
            "base_currency": "EUR",
            "quote_currency": "USD",
            "base_notional": "100000.00",
            "forward_rate": "1.1000",
            "trade_date": "2026-11-28",
            "settlement_date": "2027-02-28",
            "side": "BUY_BASE",
        }
        for i in range(1, 501)
    ]
    (tmp_path / "trades.json").write_text(
        json.dumps(trades_payload),
        encoding="utf-8",
    )
    monkeypatch.setenv("FXQA_STORAGE_MODE", "local")
    monkeypatch.setenv("FXQA_DATA_DIR", str(tmp_path))

    at_limit = _run_app()
    _select_view(at_limit, "Trade Registration")
    at_limit.text_input(key="reg_trade_id").set_value("FX-LIM-0501")
    at_limit.text_input(key="reg_base_notional").set_value("100000.00")
    at_limit.text_input(key="reg_forward_rate").set_value("1.1000")
    at_limit.button[0].click().run()
    assert not at_limit.exception
    assert any("500" in err.value for err in at_limit.error)
    assert len(repo.list_trades()) == 500

    # 2. TradeNotFoundError si el trade no existe al ejecutar en Testing Lab
    not_found_dir = tmp_path / "nf_case"
    nf_repo = JsonRepository(not_found_dir)
    nf_repo.save_trade(
        FXForwardTrade(
            trade_id="FX-GHOST-0001",
            base_currency="EUR",
            quote_currency="USD",
            base_notional=Decimal("100000.00"),
            forward_rate=Decimal("1.1000"),
            trade_date=date(2026, 11, 28),
            settlement_date=date(2027, 2, 28),
            side=ForwardSide.BUY_BASE,
        )
    )
    monkeypatch.setenv("FXQA_DATA_DIR", str(not_found_dir))
    at_nf = _run_app()
    _select_view(at_nf, "Testing Lab")
    # Simular que get_trade devuelve None en el instante de ejecutar run_validation
    monkeypatch.setattr(
        "fxqa.repositories.json_repository.JsonRepository.get_trade",
        lambda _self, _tid: None,
    )
    at_nf.text_input(key="lab_generated_amount").set_value("110000.00")
    at_nf.main.button[0].click().run()
    assert not at_nf.exception
    assert any("Operación no encontrada" in err.value for err in at_nf.error)
    assert nf_repo.list_executions() == []

    # 3. Excepción inesperada -> mensaje genérico sin rutas/trazas + registro logging
    def _boom(_self: object) -> object:
        raise RuntimeError("Fallo interno en /srv/secret/config.key")

    monkeypatch.setattr(
        "fxqa.services.execution_service.ExecutionService.get_dashboard_metrics",
        _boom,
    )
    with caplog.at_level(logging.ERROR, logger="fxqa.ui"):
        at_err = _run_app()

    assert at_err.error
    rendered_err = at_err.error[0].value
    assert "/srv/secret/config.key" not in rendered_err
    assert "Traceback" not in rendered_err
    assert "logs locales" in rendered_err
    assert any(
        "Error inesperado al renderizar vista" in rec.message for rec in caplog.records
    )
