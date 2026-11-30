"""Punto de entrada Streamlit (Presentation Layer + Composition Root).

Este archivo es el único módulo de presentación autorizado para importar
``fxqa.repositories.JsonRepository`` (ADR-0002). Toda lógica financiera,
cálculo de cashflows y reglas ``BR-01``..``BR-10`` se delegan en
``src/fxqa/services/``.
"""

from __future__ import annotations

import os
import sys
from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING

import streamlit as st

if TYPE_CHECKING:
    from fxqa.ui.runtime import AppContainer, RuntimeConfig

PROJECT_ROOT = Path(__file__).resolve().parent


def bootstrap_src_path(project_root: Path | None = None) -> Path:
    """Asegura que ``src/`` esté en ``sys.path`` para ``streamlit run`` y Cloud."""
    root = PROJECT_ROOT if project_root is None else Path(project_root).resolve()
    src_dir = (root / "src").resolve()
    src_str = str(src_dir)
    if src_str not in sys.path:
        sys.path.insert(0, src_str)
    return src_dir


def get_or_create_container(
    config: RuntimeConfig,
    project_root: Path | None = None,
) -> AppContainer:
    """Construye o reutiliza el ``AppContainer`` único por sesión Streamlit."""
    bootstrap_src_path(project_root)

    from fxqa.repositories import JsonRepository
    from fxqa.services import DefectService, ExecutionService, ValidationService
    from fxqa.ui.runtime import AppContainer, create_session_temp_dir

    existing = st.session_state.get("fxqa_container")
    if isinstance(existing, AppContainer):
        return existing

    root = PROJECT_ROOT if project_root is None else Path(project_root).resolve()
    if config.storage_mode == "session_temp":
        active_dir = create_session_temp_dir()
    else:
        active_dir = (
            config.data_dir
            if config.data_dir is not None
            else (root / "data").resolve()
        )

    repo = JsonRepository(active_dir)
    validation_service = ValidationService(repo)
    defect_service = DefectService(repo, repo)
    execution_service = ExecutionService(repo, repo, defect_service)

    resettable_repo = repo if config.storage_mode == "session_temp" else None
    container = AppContainer(
        config=config,
        active_data_dir=active_dir,
        validation_service=validation_service,
        defect_service=defect_service,
        execution_service=execution_service,
        resettable_repo=resettable_repo,
    )

    if config.storage_mode == "session_temp":
        execution_service.seed_reference_scenario(validation_service, reset=False)

    st.session_state["fxqa_container"] = container
    return container


_WIDGET_STATE_PREFIXES: tuple[str, ...] = (
    "defect_",
    "def_",
    "lab_",
    "reg_",
    "rep_",
)


def _clear_ui_widget_state() -> None:
    """Limpia el estado de widgets y última corrida tras un reinicio de demo."""
    st.session_state.pop("fxqa_last_run_result", None)
    for key in list(st.session_state.keys()):
        if isinstance(key, str) and key.startswith(_WIDGET_STATE_PREFIXES):
            st.session_state.pop(key, None)


def _render_flash_message() -> None:
    flash = st.session_state.pop("fxqa_flash_message", None)
    if not isinstance(flash, tuple) or len(flash) != 2:
        return
    level, message = flash
    if not isinstance(level, str) or not isinstance(message, str):
        return
    if level == "success":
        st.success(message)
    elif level == "info":
        st.info(message)
    elif level == "warning":
        st.warning(message)
    else:
        st.error(message)


def main() -> None:
    """Monta el layout global, el error boundary y despacha la vista activa."""
    bootstrap_src_path(PROJECT_ROOT)

    from fxqa.domain.models import (
        FXQAError,
        RepositoryCorruptionError,
        StorageLimitExceededError,
        TradeNotFoundError,
    )
    from fxqa.ui.guide import WIDGET_TOOLTIPS
    from fxqa.ui.presenters import (
        GITHUB_BADGE_MARKDOWN,
        GITHUB_REPO_URL,
        NAV_VIEWS,
        build_disclaimer_text,
        map_domain_error,
    )
    from fxqa.ui.runtime import configure_logging, resolve_runtime_config
    from fxqa.ui.views import (
        render_dashboard,
        render_defect_management,
        render_qa_journey_panel,
        render_reports,
        render_testing_lab,
        render_trade_registration,
    )

    view_dispatch: dict[str, Callable[[AppContainer], None]] = {
        "Dashboard": render_dashboard,
        "Trade Registration": render_trade_registration,
        "Testing Lab": render_testing_lab,
        "Defect Management": render_defect_management,
        "Reports": render_reports,
    }

    st.set_page_config(
        page_title="FX Forward QA Workbench",
        layout="wide",
    )
    logger = configure_logging()
    config = resolve_runtime_config(os.environ, PROJECT_ROOT)

    st.title("FX Forward QA Workbench")
    st.info(build_disclaimer_text(config.storage_mode))
    for warning in config.warnings:
        st.warning(warning)

    st.sidebar.title("FX Forward QA Workbench")
    st.sidebar.markdown(GITHUB_BADGE_MARKDOWN)
    st.sidebar.link_button(
        "Ver código fuente en GitHub",
        GITHUB_REPO_URL,
        icon=":material/code:",
        width="stretch",
        help="Abre el repositorio público en GitHub para revisar el código fuente, tests y arquitectura.",
    )
    st.sidebar.caption(f"Modo de persistencia: `{config.storage_mode}`")
    raw_view = st.sidebar.radio(
        "Navegación",
        NAV_VIEWS,
        key="fxqa_nav_view",
    )
    selected_view = NAV_VIEWS[0] if raw_view is None else raw_view
    guide_enabled = st.sidebar.toggle(
        "Modo guía interactiva",
        value=False,
        key="fxqa_guide_mode",
        help=WIDGET_TOOLTIPS["guide_toggle"],
    )

    try:
        container = get_or_create_container(config, PROJECT_ROOT)

        st.sidebar.divider()
        if (
            config.storage_mode == "session_temp"
            and container.resettable_repo is not None
        ):
            if st.sidebar.button(
                "Restablecer datos de demo",
                key="btn_reset_demo",
            ):
                container.execution_service.seed_reference_scenario(
                    container.validation_service,
                    reset=True,
                    resettable_repo=container.resettable_repo,
                )
                _clear_ui_widget_state()
                st.session_state["fxqa_flash_message"] = (
                    "success",
                    "Datos de demo restablecidos al escenario de referencia EUR/USD.",
                )
                st.rerun()
        else:
            if st.sidebar.button(
                "Cargar escenario de referencia",
                key="btn_seed_local",
            ):
                container.execution_service.seed_reference_scenario(
                    container.validation_service,
                    reset=False,
                )
                st.session_state["fxqa_flash_message"] = (
                    "info",
                    "Escenario de referencia EUR/USD cargado/verificado de forma idempotente.",
                )
                st.rerun()

        _render_flash_message()

        journey_slot = st.container() if guide_enabled else None

        view_fn = view_dispatch.get(selected_view, render_dashboard)
        view_fn(container)

        if journey_slot is not None:
            with journey_slot:
                render_qa_journey_panel(container)

    except (
        RepositoryCorruptionError,
        StorageLimitExceededError,
        TradeNotFoundError,
        FXQAError,
    ) as exc:
        logger.warning(
            "Error controlado en vista '%s' (%s): %s",
            selected_view,
            type(exc).__name__,
            exc,
        )
        st.error(map_domain_error(exc, config.storage_mode))
    except Exception as exc:
        logger.exception(
            "Error inesperado al renderizar vista '%s'",
            selected_view,
        )
        st.error(map_domain_error(exc, config.storage_mode))


if __name__ == "__main__":
    main()
