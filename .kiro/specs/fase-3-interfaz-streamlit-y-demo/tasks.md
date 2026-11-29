# Implementation Plan

- [x] 1. Registrar `ADR-0007`, alinear steering (`structure.md`, `tech.md`), configurar `.streamlit/config.toml` y actualizar CI/pre-commit
  - Formalizar `D1` (`session_temp` como modo *fail-safe* por defecto enmendando `ADR-0006`), reflejar `src/fxqa/ui/` y `R-3` en el steering, endurecer la configuración de errores de Streamlit y extender `python-quality` y `pre-commit` a `app.py` sin añadir dependencias a `requirements.txt`.
  - _Requirements: 1.1, 1.2, 1.4, 2.3, 9.4, 10.5, 11.4, NFR-3, NFR-4, NFR-6_
  - [x] 1.1 Registrar `ADR-0007` mediante `kspec adr new "Modo session_temp por defecto fail-safe"`, completarlo con la matriz de decisión de `D1` y marcarlo `Aceptado`; añadir nota de enmienda parcial en `docs/adr/0006-despliegue-demo-streamlit-cloud-y-aislamiento-por-sesion.md`; actualizar `.kiro/steering/structure.md` (índice de ADRs, árbol `src/fxqa/ui/` y fila `Regla de dependencias` separando `app.py` de `src/fxqa/ui/`) y `.kiro/steering/tech.md` (modo por defecto `session_temp`, comando local `FXQA_STORAGE_MODE=local`, cobertura `≥ 80 %` en `src/fxqa/ui/` y ampliación de `R-3` sobre no purga activa de `/tmp/fxqa-session-*`, junto con las copias sincronizadas `.claude/rules/kiro-steering-*.md`), dejando `kspec steering check` en verde
    - _Requirements: 1.1, 1.2, 1.4, 2.3, 11.4, NFR-4, NFR-6_
  - [x] 1.2 Crear `.streamlit/config.toml` (`[client] showErrorDetails = "none"` y `[browser] gatherUsageStats = false`), actualizar `.github/workflows/kiro-specs.yml` (instalar exclusivamente desde `requirements.txt` cuando existe y ejecutar `ruff check src tests app.py`, `ruff format --check src tests app.py` y `MYPYPATH=src mypy src/fxqa app.py`) y extender el hook `mypy` de `.pre-commit-config.yaml` para cubrir `app.py`
    - _Requirements: 9.4, 10.5, NFR-3, NFR-4, NFR-6_

- [x] 2. Implementar soporte puro de presentación (`src/fxqa/ui/runtime.py`, `presenters.py`, `__init__.py`) y su suite unitaria y basada en propiedades
  - Construir la resolución *fail-safe* de configuración `FXQA_*`, el contenedor `AppContainer` libre de `JsonRepository`, el formateo textual `Decimal` exacto (cero `float`), los filtros de `Reports`, el aviso permanente sintético/no-Murex y el mapeo seguro de errores.
  - _Requirements: 1.1, 1.2, 1.3, 1.4, 1.5, 1.6, 2.3, 2.5, 3.1, 3.2, 3.4, 4.1, 4.2, 4.3, 4.4, 5.1, 5.5, 6.2, 6.6, 7.1, 7.3, 7.5, 8.1, 8.2, 8.3, 9.1, 9.2, 9.3, 9.4, NFR-2, NFR-3, NFR-5_
  - [x] 2.1 Crear `src/fxqa/ui/runtime.py` con `StorageMode`, `SESSION_TEMP_PREFIX = "fxqa-session-"`, `RuntimeConfig`, `AppContainer` (`resettable_repo: ResettableRepository | None = None`), `resolve_runtime_config()`, `create_session_temp_dir()` y `configure_logging()` sin importar `streamlit` ni `fxqa.repositories`
    - _Requirements: 1.1, 1.2, 1.3, 1.4, 1.5, 1.6, 2.3, 2.5, 9.4, NFR-3_
  - [x] 2.2 Crear `src/fxqa/ui/presenters.py` (`NAV_VIEWS`, `SUPPORTED_CURRENCY_OPTIONS` derivado de `SUPPORTED_CURRENCIES`, `SIDE_OPTIONS`, `DASHBOARD_RECENT_LIMIT = 20`, `build_disclaimer_text`, `format_decimal`, `format_pass_rate`, `format_timestamp_utc` con sufijo `Z`, `trades_to_rows`, `executions_to_rows`, `defects_to_rows`, `severity_distribution_rows`, `filter_executions`, `build_execution_evidence`, `classify_defect_outcome`, `map_domain_error`) y `src/fxqa/ui/__init__.py` sin importar `streamlit`, `json` ni `fxqa.repositories`
    - _Requirements: 3.1, 3.2, 3.4, 4.1, 4.2, 4.3, 4.4, 5.5, 6.2, 6.6, 7.1, 7.3, 7.5, 8.1, 8.2, 8.3, 9.1, 9.2, 9.3, 9.4, NFR-3, NFR-5_
  - [x] 2.3 Crear `tests/unit/test_ui_runtime_and_presenters.py` con etiquetas `@pytest.mark.req` verificando `resolve_runtime_config`, `create_session_temp_dir`, `configure_logging`, formateo exacto `Decimal`, `pass_rate` (`N/A` y `XX.XX %`), `SUPPORTED_CURRENCY_OPTIONS`, filtros de `Reports`, evidencia `INVALID` con `—`, disclaimer sin afirmaciones Murex y `map_domain_error` (asegurando cero fuga de rutas o trazas ante `Exception`/`OSError`)
    - _Requirements: 1.1, 1.2, 1.4, 1.5, 3.1, 3.2, 3.4, 4.2, 4.3, 4.4, 5.5, 6.2, 8.1, 8.2, 9.1, 9.2, 9.3, 9.4, NFR-2, NFR-5_
  - [x] 2.4 Añadir prueba basada en propiedades determinista en `tests/unit/test_ui_runtime_and_presenters.py` verificando que ante cualquier `FXQA_STORAGE_MODE` ausente, vacío o desconocido `resolve_runtime_config()` siempre devuelve `session_temp` sin apuntar a `data/` (`@pytest.mark.req`)
    - _Property: 1_
    - _Requirements: 1.1, 1.4_
  - [x] 2.5 Añadir prueba basada en propiedades determinista en `tests/unit/test_ui_runtime_and_presenters.py` verificando que ante cualquier `FXQA_DEFAULT_TOLERANCE` inválida cae a `Decimal("0.01")` con aviso y que cualquier `Decimal` válido se formatea exactamente igual a `str(value)` sin pasar por `float` (`@pytest.mark.req`)
    - _Property: 2_
    - _Requirements: 1.5, 4.2, 4.3, 4.4, 5.1, 5.5, 8.2, NFR-5_

- [x] 3. Implementar las cinco vistas Streamlit (`src/fxqa/ui/views.py`) y el Composition Root (`app.py`)
  - Construir la interfaz institucional con captura estrictamente textual para importes/tasas/tolerancias, *type narrowing* limpio para `mypy`, sincronización vía flash + `st.rerun()` y frontera global de errores protegiendo arranque, Sidebar y vistas.
  - _Requirements: 1.1, 1.2, 1.3, 1.4, 1.5, 1.6, 2.1, 2.2, 2.3, 2.4, 2.5, 3.1, 3.2, 3.3, 3.4, 4.1, 4.2, 4.3, 4.4, 5.1, 5.2, 5.3, 5.4, 5.5, 6.1, 6.2, 6.3, 6.4, 6.5, 6.6, 7.1, 7.2, 7.3, 7.4, 7.5, 8.1, 8.2, 8.3, 8.4, 9.1, 9.2, 9.3, 9.4, 10.1, NFR-1, NFR-3, NFR-5, NFR-6_
  - [x] 3.1 Crear `src/fxqa/ui/views.py` implementando `render_dashboard` (KPIs, severidad y últimas 20 ejecuciones en `st.dataframe(..., hide_index=True, width="stretch")`), `render_trade_registration` (`clear_on_submit=False`, `st.text_input` con `max_chars=64`, *type narrowing* en `date_input`/`selectbox`), `render_testing_lab` (estado vacío guiado, `note.strip() or None`, patas recibida/entregada, aviso de defecto creado/vinculado o retest `PASS`, historial append-only), `render_defect_management` (claves parametrizadas por `defect_id`, patrón `fxqa_flash_message` + `st.rerun()`, sin truncado silencioso de `description`) y `render_reports` (filtros + evidencia completa con `—`)
    - _Requirements: 3.3, 4.1, 4.2, 4.3, 4.4, 5.1, 5.2, 5.3, 5.4, 5.5, 6.1, 6.2, 6.3, 6.4, 6.5, 6.6, 7.1, 7.2, 7.3, 7.4, 7.5, 8.1, 8.2, 8.3, 8.4, 9.2, 9.3, 10.1, NFR-1, NFR-3, NFR-5_
  - [x] 3.2 Crear `app.py` con `if TYPE_CHECKING:` + `bootstrap_src_path()` al inicio de `get_or_create_container()` y `main()` (0 `E402`, 0 `RUF100`), `get_or_create_container()` (único importador de `JsonRepository`, `resettable_repo = None` en `local`, precarga `seed_reference_scenario(..., reset=False)` una sola vez en `session_temp`), `main()` pintando siempre primero banner + estructura base del Sidebar, frontera global de error cubriendo arranque + botones Sidebar + vistas, Reset en `session_temp` limpiando `fxqa_last_run_result`/`fxqa_startup_error` + flash + `st.rerun()`, «Cargar escenario de referencia» idempotente en `local`, y guardia `if __name__ == "__main__": main()`
    - _Requirements: 1.1, 1.2, 1.3, 1.4, 1.5, 1.6, 2.1, 2.2, 2.3, 2.4, 2.5, 3.1, 3.2, 3.3, 3.4, 9.1, 9.2, 9.3, 9.4, 10.1, NFR-3, NFR-6_

- [x] 4. Checkpoint intermedio: ejecutar `tests/unit/`, `ruff check src tests app.py`, `ruff format --check src tests app.py` y `MYPYPATH=src mypy src/fxqa app.py` y confirmar todo en verde

- [x] 5. Implementar pruebas AST de arquitectura UI, suite E2E con `streamlit.testing.v1.AppTest` y benchmark de rendimiento (`NFR-1`)
  - Verificar estáticamente la separación de capas y cero `float`, automatizar todos los flujos E2E de extremo a extremo sobre directorios aislados sin tocar `data/` y medir el renderizado `< 1.0 s` con 500 registros por entidad.
  - _Requirements: 1.1, 1.2, 1.3, 1.4, 1.5, 1.6, 2.1, 2.2, 2.3, 2.4, 2.5, 3.1, 3.2, 3.3, 3.4, 4.1, 4.2, 4.3, 4.4, 5.1, 5.2, 5.3, 5.4, 5.5, 6.1, 6.2, 6.3, 6.4, 6.5, 6.6, 7.1, 7.2, 7.3, 7.4, 7.5, 8.1, 8.2, 8.3, 8.4, 9.1, 9.2, 9.3, 9.4, 10.1, 10.2, 10.3, 10.4, NFR-1, NFR-2, NFR-3, NFR-5_
  - [x] 5.1 Crear `tests/unit/test_ui_architecture.py` con etiquetas `@pytest.mark.req` inspeccionando vía AST `app.py`, `src/fxqa/ui/*.py` y `src/fxqa/{domain,services,repositories}/*.py` (prohibición de `fxqa.domain.cashflow`, `json`, `number_input`, `slider`; `fxqa.repositories` solo en `app.py`; núcleo sin `streamlit`/`fxqa.ui`/`app`) y verificando textos de UI sin afirmaciones falsas de integración con Murex
    - _Property: 4_
    - _Requirements: 3.4, 5.1, 10.1, 10.2, NFR-3, NFR-5_
  - [x] 5.2 Crear `tests/ui/test_app_e2e.py` usando `streamlit.testing.v1.AppTest` exclusivamente sobre entornos aislados (`tmp_path` + snapshot protector de `data/`) con etiquetas `@pytest.mark.req`, cubriendo los flujos `(a)` a `(h)` de `Req 10.3`, todos los criterios de `Req 1` a `Req 9` (arranque default `session_temp` + precarga `EUR/USD`, 5 vistas + banner, `Trade Registration` válido/`INVALID` conservando formulario, `Testing Lab` `FAIL`/retest `PASS`/`INVALID`/vacío, `Defect Management` transiciones válidas e ilegales + edición y rechazo `> 500`, `Reports` filtros y evidencia `—`, Reset en `session_temp` y aislamiento entre dos sesiones `AppTest`, modo `local` sin botón Reset + carga idempotente, JSON corrupto, límite 500, `TradeNotFoundError` y excepción inesperada con `logging` sin fuga de trazas)
    - _Property: 3_
    - _Requirements: 1.1, 1.2, 1.3, 1.4, 1.5, 1.6, 2.1, 2.2, 2.3, 2.4, 2.5, 3.1, 3.2, 3.3, 3.4, 4.1, 4.2, 4.3, 4.4, 5.1, 5.2, 5.3, 5.4, 5.5, 6.1, 6.2, 6.3, 6.4, 6.5, 6.6, 7.1, 7.2, 7.3, 7.4, 7.5, 8.1, 8.2, 8.3, 8.4, 9.1, 9.2, 9.3, 9.4, 10.3, 10.4, NFR-2, NFR-5_
  - [x] 5.3 Crear `tests/ui/test_app_performance.py` con etiqueta `@pytest.mark.req` preparando 500 trades, 500 ejecuciones y 500 defectos sintéticos en `tmp_path` (`FXQA_STORAGE_MODE=local`) y verificando que cada una de las 5 vistas renderiza en `< 1.0 s` en `AppTest` sin tocar `data/`
    - _Requirements: 10.4, NFR-1_

- [x] 6. Redactar `README.md` de entrega y registrar verificaciones manuales de despliegue (`manual-checks.md`)
  - Documentar instalación, ejecución local en loopback, pruebas, reglas `BR-01`..`BR-10`, arquitectura, variables `FXQA_*` y guía de despliegue en Streamlit Community Cloud (Python 3.11) con la URL principal `https://fx-forward-qa-workbench.streamlit.app` (plan B `https://fx-forward-qa-demo.streamlit.app`) de `Req 11.3`.
  - _Requirements: 10.6, 11.1, 11.2, 11.3, NFR-4, NFR-6_
  - [x] 6.1 Crear `README.md` cubriendo todos los elementos de `Req 11.1` (incluyendo política de datos sintéticos, aviso explícito de no integración con Murex MX.3, selección de Python 3.11 en Streamlit Community Cloud y enlace a `https://fx-forward-qa-workbench.streamlit.app`, plan B `https://fx-forward-qa-demo.streamlit.app`, de `Req 11.3`) y añadir verificación automatizada de secciones obligatorias y ausencia de afirmaciones Murex en `tests/unit/test_ui_architecture.py` (`@pytest.mark.req`)
    - _Requirements: 11.1, NFR-4, NFR-6_
  - [x] 6.2 Crear `.kiro/specs/fase-3-interfaz-streamlit-y-demo/manual-checks.md` con el procedimiento verificable para `11.2` y `11.3` (despliegue en Streamlit Community Cloud desde `main` con Python 3.11 en *Advanced Settings* sin env vars ni secrets, comprobación de banner, precarga `EUR/USD`, botón Reset, aislamiento entre dos navegadores distintos y actualización de la URL en `README.md`)
    - _Requirements: 10.6, 11.2, 11.3_

- [x] 7. Actualizar diagramas de arquitectura (`Architecture Views`) y regenerar la matriz de trazabilidad
  - Sincronizar Vistas 2, 3, 4, 7 y 8 en `docs/architecture/` e indexar `ADR-0007`, y regenerar `docs/traceability.md`.
  - _Requirements: 10.5, 10.6, 11.4, NFR-3_
  - [x] 7.1 Actualizar `docs/architecture/diagrams.py` (Vistas 2, 3, 4, 7 y 8 según `Architecture Views`), regenerar `arquitectura-fx-forward-qa-workbench.drawio`, `docs/architecture/svg/*.svg` y `docs/architecture/README.md`, y confirmar `kspec diagrams check` en verde
    - _Requirements: 10.5, 11.4_
  - [x] 7.2 Ejecutar `kspec trace` para regenerar `docs/traceability.md` y confirmar `kspec trace check` en verde con 100 % de criterios verificados y 0 pruebas huérfanas
    - _Requirements: 10.6, NFR-3_

- [ ]* 8. Pruebas E2E adicionales con `AppTest` para combinaciones exhaustivas de filtros vacíos/parciales en `Reports` y cambio de defecto seleccionado en `Defect Management`
  - _Requirements: 7.4, 8.1, 8.3, 8.4, 10.3_

- [x] 9. Checkpoint final: ejecutar suite completa (`pytest --cov=src/fxqa --cov-report=term-missing` verificando `≥ 80 %` en `domain/`, `services/` y `ui/`), `ruff check src tests app.py`, `ruff format --check src tests app.py`, `MYPYPATH=src mypy src/fxqa app.py`, verificación de `requirements.txt` sin nuevas dependencias (`NFR-4`), `kspec lint`, `kspec steering check`, `kspec diagrams check`, `kspec trace check` y smoke test local de arranque en `127.0.0.1`

- [x] 10. Corregir sincronización de estado en `app.py`/`views.py` y endurecer `map_domain_error` y escape Markdown
  - Purgar claves de widgets (`defect_`, `def_`, `lab_`, `reg_`, `rep_`) en `btn_reset_demo` antes de `st.rerun()`, añadir guarda `if container.resettable_repo is not None:` y retirar `fxqa_startup_error` huérfana (`app.py`); filtrar `fxqa_last_run_result` por `selected_trade_id` en `render_testing_lab` (`src/fxqa/ui/views.py`); evitar exponer rutas absolutas de `OSError` en `RepositoryCorruptionError` dentro de `map_domain_error` y añadir `escape_markdown()` para textos controlados por el usuario interpolados en widgets Markdown (`src/fxqa/ui/presenters.py`, `src/fxqa/ui/views.py`), con pruebas unitarias etiquetadas (`@pytest.mark.req`).
  - _Requirements: 2.2, 6.1, 6.6, 9.1, 9.4, NFR-6_

- [x] 11. Limpiar etiquetas `@pytest.mark.req` y completar cobertura de aserciones unitarias, AST y E2E
  - Retirar etiquetas decorativas en `tests/unit/test_ui_runtime_and_presenters.py` y `tests/unit/test_ui_architecture.py`; verificar `LOG_FORMAT` en `test_configure_logging_is_idempotent_and_formatted`; validar `.streamlit/config.toml`, `.pre-commit-config.yaml`, `ruff` en `kiro-specs.yml`, `docs/traceability.md` y prohibición AST de `float(...)` en `tests/unit/test_ui_architecture.py`; en `tests/ui/test_app_e2e.py`, recorrer las 5 vistas vacías en `local`, asertar la tabla de severidades en `Dashboard`, ejercitar filtros `def_status_filter` y `rep_trade_filter`, y verificar Reset en `Defect Management` y cambio de trade en `Testing Lab`; regenerar `docs/traceability.md` y confirmar `kspec trace check`, `ruff`, `mypy` y `pytest --cov` en verde.
  - _Requirements: 2.2, 3.3, 4.1, 6.1, 7.1, 8.1, 9.4, 10.5, 10.6, NFR-2, NFR-3, NFR-5, NFR-6_

## Execution Order
Olas de tareas. Las tareas de una misma ola no dependen entre sí y pueden ejecutarse en paralelo.

| Ola | Tareas | Depende de |
|---|---|---|
| 1 | 1 (1.1, 1.2) | nada |
| 2 | 2 (2.1, 2.2, 2.3, 2.4, 2.5) | ola 1 |
| 3 | 3 (3.1, 3.2) | ola 2 |
| 4 | 4 | ola 3 |
| 5 | 5 (5.1, 5.2, 5.3), 6 (6.1, 6.2) | ola 4 |
| 6 | 7 (7.1, 7.2), 8* (opcional) | ola 5 |
| 7 | 9 | ola 6 |
| 8 | 10, 11 | ola 7 |
