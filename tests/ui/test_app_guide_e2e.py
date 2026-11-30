"""Pruebas E2E AppTest para la guía contextual dinámica y el recorrido QA vivo."""

from __future__ import annotations

import time
from collections.abc import Iterator
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from fxqa.ui.guide import get_view_guide
from fxqa.ui.presenters import NAV_VIEWS

REPO_ROOT = Path(__file__).resolve().parents[2]
APP_FILE = REPO_ROOT / "app.py"


@pytest.fixture(autouse=True)
def _clean_env_and_protect_repo_data(
    monkeypatch: pytest.MonkeyPatch,
) -> Iterator[None]:
    data_dir = REPO_ROOT / "data"
    existed_before = data_dir.exists()
    monkeypatch.delenv("FXQA_STORAGE_MODE", raising=False)
    monkeypatch.delenv("FXQA_DATA_DIR", raising=False)
    monkeypatch.delenv("FXQA_DEFAULT_TOLERANCE", raising=False)
    yield
    if not existed_before:
        assert not data_dir.exists()


def _select_view(at: AppTest, view_name: str) -> None:
    at.sidebar.radio(key="fxqa_nav_view").set_value(view_name).run()
    assert not at.exception, f"Excepción al abrir '{view_name}': {at.exception}"


def _defect_widget_id(field: str, defect_id: str = "DEF-0001") -> str:
    return f"defect_{field}_{defect_id}"


@pytest.mark.req(
    "guia-interactiva-ui:1.2",
    "guia-interactiva-ui:1.3",
    "guia-interactiva-ui:1.4",
    "guia-interactiva-ui:2.1",
    "guia-interactiva-ui:2.2",
    "guia-interactiva-ui:2.3",
    "guia-interactiva-ui:2.4",
    "guia-interactiva-ui:2.5",
    "guia-interactiva-ui:3.1",
    "guia-interactiva-ui:3.2",
    "guia-interactiva-ui:3.3",
    "guia-interactiva-ui:NFR-1",
    "guia-interactiva-ui:NFR-2",
)
def test_interactive_guide_toggle_live_journey_5_of_5_and_reset() -> None:
    at = AppTest.from_file(str(APP_FILE), default_timeout=20)
    at.run()
    assert not at.exception

    # 1. El toggle arranca apagado por defecto y los KPIs tienen tooltip help=...
    guide_toggle = at.sidebar.toggle(key="fxqa_guide_mode")
    assert guide_toggle.value is False
    assert all(metric.help for metric in at.metric)

    # 2. Al activar el toggle en session_temp muestra 1/5 (20 %) y sugiere Paso 2
    guide_toggle.set_value(True).run()
    assert not at.exception
    assert any("1/5 pasos completados (20 %)" in sub.value for sub in at.subheader)
    assert any("Paso 2 (Trade Registration)" in cap.value for cap in at.caption)

    # 3. Las 5 vistas renderizan con popover (3 pestañas + resumen) en < 1.0 s cada una
    expected_tabs = {"Cómo funciona", "Campos y reglas", "Qué probar aquí"}
    for view_name in NAV_VIEWS:
        t0 = time.perf_counter()
        _select_view(at, view_name)
        elapsed = time.perf_counter() - t0
        assert elapsed < 1.0
        assert any("1/5 pasos completados (20 %)" in sub.value for sub in at.subheader)
        rendered_tab_labels = {tab.label for tab in at.tabs}
        assert expected_tabs.issubset(rendered_tab_labels), (
            f"Faltan pestañas de guía en {view_name}: {rendered_tab_labels}"
        )
        guide_summary = get_view_guide(view_name).summary
        assert any(guide_summary in md.value for md in at.markdown), (
            f"Falta el resumen de la guía en el popover de {view_name}"
        )

    # Verificar tooltips también en Defect Management y Reports (Req 1.3)
    _select_view(at, "Defect Management")
    assert at.selectbox(key="def_status_filter").help
    _select_view(at, "Reports")
    assert at.selectbox(key="rep_trade_filter").help

    # 4. Completar Paso 2: registrar trade nuevo -> avanza a 2/5 (40 %)
    _select_view(at, "Trade Registration")
    assert at.text_input(key="reg_trade_id").help
    at.text_input(key="reg_trade_id").set_value("FX-GBPUSD-0002")
    at.selectbox(key="reg_base_currency").set_value("GBP")
    at.selectbox(key="reg_quote_currency").set_value("USD")
    at.text_input(key="reg_base_notional").set_value("25000.00")
    at.text_input(key="reg_forward_rate").set_value("1.254567")
    at.selectbox(key="reg_side").set_value("SELL_BASE")
    at.main.button[0].click().run()
    assert not at.exception
    assert any("2/5 pasos completados (40 %)" in sub.value for sub in at.subheader)

    # 5. Completar Paso 3: retest PASS en Testing Lab -> avanza a 3/5 (60 %)
    _select_view(at, "Testing Lab")
    assert at.text_input(key="lab_tolerance").help
    at.text_input(key="lab_generated_amount").set_value("110000.00")
    at.text_input(key="lab_tolerance").set_value("0.01")
    at.main.button[0].click().run()
    assert not at.exception
    assert any("3/5 pasos completados (60 %)" in sub.value for sub in at.subheader)

    # 6. Completar Paso 4: cerrar DEF-0001 en RESOLVED -> avanza a 4/5 (80 %)
    _select_view(at, "Defect Management")
    at.selectbox(key=_defect_widget_id("target_status")).set_value("IN_PROGRESS")
    at.button(key=_defect_widget_id("transition_btn")).click().run()
    assert not at.exception
    at.selectbox(key=_defect_widget_id("target_status")).set_value("RESOLVED")
    at.button(key=_defect_widget_id("transition_btn")).click().run()
    assert not at.exception
    assert any("4/5 pasos completados (80 %)" in sub.value for sub in at.subheader)

    # 7. Completar Paso 5: caso borde INVALID en Testing Lab -> llega a 5/5 (100 %)
    _select_view(at, "Testing Lab")
    at.text_input(key="lab_generated_amount").set_value("110000.00")
    at.text_input(key="lab_tolerance").set_value("-1")
    at.main.button[0].click().run()
    assert not at.exception
    assert any("5/5 pasos completados (100 %)" in sub.value for sub in at.subheader)
    assert any("Recorrido QA completo (5/5)" in ok.value for ok in at.success)

    # 8. Pulsar Reset preserva fxqa_guide_mode=True y reinicia el progreso a 1/5
    at.sidebar.button(key="btn_reset_demo").click().run()
    assert not at.exception
    assert at.sidebar.toggle(key="fxqa_guide_mode").value is True
    assert any("1/5 pasos completados (20 %)" in sub.value for sub in at.subheader)
