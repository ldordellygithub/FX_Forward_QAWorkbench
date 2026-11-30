# Design Document

## Overview

Este diseño especifica la **Fase 3 (P0)** de **FX Forward QA Workbench**: la capa de presentación en Streamlit (`app.py` + `src/fxqa/ui/`), la suite E2E con `streamlit.testing.v1.AppTest` (`tests/ui/`), la actualización de CI (`python-quality`), la documentación final (`README.md`, `tech.md`, `structure.md`, `docs/adr/0007-*`, `docs/architecture/`) y la preparación para la demo pública gratuita en Streamlit Community Cloud (`ADR-0006`, enmendado parcialmente por `ADR-0007`).

La capa de presentación se divide en un *composition root* mínimo (`app.py`) y tres módulos cohesivos bajo `src/fxqa/ui/` (`runtime.py`, `presenters.py`, `views.py`) que **nunca** calculan cashflows, **nunca** duplican reglas `BR-01`..`BR-10`, **nunca** utilizan widgets numéricos que emitan `float` (`st.number_input`, `st.slider`) y **nunca** acceden directamente a archivos JSON en disco. El modo seguro por defecto es `session_temp` (directorio temporal `fxqa-session-*` en `st.session_state`, precarga idempotente del escenario `EUR/USD` y botón «Restablecer datos de demo»), mientras que `FXQA_STORAGE_MODE=local` persiste sobre `data/` (o `FXQA_DATA_DIR`) sin botón destructivo de reinicio y con `resettable_repo = None`.

## Architecture

```mermaid
flowchart TB
    subgraph Entry["Presentation Entrypoint · Composition Root (app.py)"]
        APP["app.py<br/>Bootstrap sys.path (src/) · logging<br/>st.set_page_config · Banner + Sidebar siempre primero<br/>st.session_state AppContainer (único importador de JsonRepository)<br/>Error Boundary global (arranque + Sidebar + vistas)"]
    end

    subgraph UILayer["Presentation Support · src/fxqa/ui/ (sin fxqa.repositories ni json)"]
        RT["runtime.py<br/>resolve_runtime_config(env)<br/>StorageMode (session_temp default | local)<br/>create_session_temp_dir()<br/>AppContainer (resettable_repo: ResettableRepository | None)"]
        PR["presenters.py<br/>Formateo Decimal exacto (cero float)<br/>pass_rate (N/A o XX.XX %) · UTC con sufijo Z<br/>Tablas · Filtros · Evidencia<br/>map_domain_error() seguro"]
        VW["views.py<br/>render_dashboard · render_trade_registration<br/>render_testing_lab · render_defect_management<br/>render_reports (solo st.text_input para montos/tasas)"]
    end

    subgraph Services["Application Layer · src/fxqa/services/ (existente, sin cambios)"]
        VS["ValidationService"]
        ES["ExecutionService"]
        DS["DefectService"]
    end

    subgraph Infra["Infrastructure Layer · src/fxqa/repositories/ (existente)"]
        JR["JsonRepository<br/>session_temp: /tmp/fxqa-session-*/<br/>local: data/ o FXQA_DATA_DIR"]
    end

    APP --> RT
    APP --> PR
    APP --> VW
    APP -.->|instancia e inyecta| JR
    APP --> VS
    APP --> ES
    APP --> DS
    VW --> PR
    VW --> VS
    VW --> ES
    VW --> DS
```

### Flujo de secuencia: Arranque en `session_temp`, validación `FAIL`, retest `PASS`, cierre `RESOLVED` y Reset

```mermaid
sequenceDiagram
    actor User as Entrevistador / QA Analyst
    participant APP as app.py (Composition Root)
    participant RT as ui/runtime.py
    participant JR as JsonRepository (tmp session)
    participant ES as ExecutionService
    participant DS as DefectService

    User->>APP: Abre app (sin FXQA_STORAGE_MODE)
    APP->>RT: resolve_runtime_config(os.environ)
    RT-->>APP: RuntimeConfig(mode="session_temp", tol=Decimal("0.01"))
    Note over APP: Renderiza siempre Banner + estructura Sidebar primero
    APP->>RT: create_session_temp_dir()
    RT-->>APP: /tmp/fxqa-session-<id>/
    APP->>JR: JsonRepository(session_dir)
    APP->>ES: seed_reference_scenario(val_svc, reset=False)
    ES-->>APP: DemoSeedResult(FX-EURUSD-0001, EXE-0001 FAIL, DEF-0001 OPEN)
    APP-->>User: Dashboard precargado (métricas + últimas 20 ejecuciones)

    User->>APP: Testing Lab -> amount="110000.00", tol="0.01" (st.text_input)
    APP->>ES: run_validation("FX-EURUSD-0001", "110000.00", "0.01")
    ES-->>APP: ExecutionRunResult(EXE-0002 PASS, linked_defects=(DEF-0001,))
    APP-->>User: Resultado PASS + vínculo auditable a DEF-0001 (sin cerrar aún)

    User->>APP: Defect Management -> DEF-0001: OPEN -> IN_PROGRESS -> RESOLVED
    APP->>DS: transition_status("DEF-0001", IN_PROGRESS / RESOLVED)
    DS-->>APP: QADefect(DEF-0001, RESOLVED)
    Note over APP: Guarda flash message en st.session_state + st.rerun()
    APP-->>User: Tabla y controles actualizados + confirmación RESOLVED

    User->>APP: Sidebar -> "Restablecer datos de demo"
    APP->>ES: seed_reference_scenario(val_svc, reset=True, resettable_repo=repo)
    ES-->>APP: DemoSeedResult(was_reset=True)
    Note over APP: Limpia fxqa_last_run_result y fxqa_startup_error + flash + rerun
    APP-->>User: Sesión restaurada exactamente al estado inicial EUR/USD
```

### Architecture Views

Este diseño afecta a las siguientes vistas de `docs/architecture/` (se actualizarán junto con el código en la tarea de documentación arquitectónica, validando `kspec diagrams check`):

- **Vista 2 (`02-contenedores.svg` · `docs/architecture/diagrams.py`):** alinear el prefijo de directorio temporal por sesión a `/tmp/fxqa-session-*/` y reflejar `session_temp` como valor por defecto (`ADR-0007`).
- **Vista 3 (`03-red-y-despliegue.svg` · `docs/architecture/diagrams.py`):** actualizar la tabla `envtbl` y anotaciones de despliegue para reflejar `D1` (`ADR-0007`): `session_temp` es el modo **por defecto** (prefijo `/tmp/fxqa-session-*/`) y `local` se activa explícitamente mediante `FXQA_STORAGE_MODE=local`.
- **Vista 4 (`04-componentes.svg` · `docs/architecture/diagrams.py`):** reflejar la modularización de la capa de presentación aprobada en `structure.md` (`app.py` como composition root único importador de `JsonRepository`, apoyado en `src/fxqa/ui/{runtime,presenters,views}.py` libres de `fxqa.repositories` y lógica financiera) y mover el control del escenario de referencia al Sidebar.
- **Vista 7 (`07-flujo-de-datos.svg` · `docs/architecture/diagrams.py`):** actualizar la referencia del directorio efímero a `/tmp/fxqa-session-*/`.
- **Vista 8 (`08-ci-cd.svg` · `docs/architecture/diagrams.py`):** reflejar que `python-quality` instala exclusivamente desde `requirements.txt`, valida también `app.py` con `ruff` y `MYPYPATH=src mypy` y ejecuta la suite completa de Pytest incluyendo `tests/ui/` (`AppTest`).

## Components and Interfaces

### 1. Entrypoint y Composition Root (`app.py`)
- **Responsabilidad:** Configurar el entorno de ejecución (`sys.path` hacia `src/` si falta, `logging`, `st.set_page_config`), pintar siempre primero el banner permanente y la estructura base de la barra lateral, construir y memorizar en `st.session_state` el `AppContainer` (siendo el **único** módulo de presentación que importa `JsonRepository`), ejecutar los controles de Sidebar y despachar la vista activa bajo una frontera unificada de captura de errores.
- **Interfaz:**
  - `bootstrap_src_path(project_root: Path | None = None) -> Path`: inserta `project_root / "src"` en `sys.path` solo si aún no está presente; se invoca al inicio de `get_or_create_container()` y `main()` antes de los imports locales de `fxqa.*` (con anotaciones bajo `if TYPE_CHECKING:`), logrando compatibilidad estricta con `ruff` (0 `E402` y 0 `RUF100`) y visibilidad completa en AST (`ast.walk`) y `mypy`.
  - `get_or_create_container(config: RuntimeConfig, project_root: Path | None = None) -> AppContainer`: reutiliza `st.session_state["fxqa_container"]` en reruns sucesivos; en la primera carga de sesión crea `JsonRepository` sobre `create_session_temp_dir()` (`session_temp`) o `config.data_dir` (`local`), ensambla `ValidationService`, `DefectService` y `ExecutionService`, inyecta `resettable_repo=repo` **solo** en `session_temp` (`None` en `local`), y si `storage_mode == "session_temp"` invoca `seed_reference_scenario(..., reset=False)`. Si ocurre `FXQAError`, `OSError` o `Exception`, la excepción se captura en la frontera global de `main()`.
  - `main() -> None`:
    1. Llama a `st.set_page_config(...)` y `configure_logging()`.
    2. Resuelve `config = resolve_runtime_config(os.environ, project_root)` (puro, sin I/O).
    3. Renderiza **siempre** el banner permanente (`st.info(build_disclaimer_text(config.storage_mode))`), los avisos de `config.warnings` (`st.warning(...)`) y la estructura base del Sidebar (título, indicador de modo activo `local` / `session_temp` y `st.radio` con `NAV_VIEWS`).
    4. Dentro de la frontera global de error (`try ... except (RepositoryCorruptionError, StorageLimitExceededError, TradeNotFoundError, FXQAError, OSError, Exception)`):
       - Obtiene `container = get_or_create_container(config, project_root)` (si falla el arranque, muestra error seguro vía `map_domain_error`, loguea con `logger.exception` y detiene el render de vistas manteniendo intactos el banner y el Sidebar).
       - Renderiza y atiende el botón contextual del Sidebar **dentro de la misma frontera de error**:
         - En `session_temp`: «Restablecer datos de demo» → invoca `execution_service.seed_reference_scenario(validation_service, reset=True, resettable_repo=container.resettable_repo)`, limpia `fxqa_last_run_result` y `fxqa_startup_error`, guarda flash message de confirmación en `st.session_state["fxqa_flash_message"]` y ejecuta `st.rerun()`.
         - En `local`: «Cargar escenario de referencia» → invoca `execution_service.seed_reference_scenario(validation_service, reset=False)` (idempotente, nunca `clear_all`), guarda flash message y ejecuta `st.rerun()`.
       - Muestra y consume `st.session_state.pop("fxqa_flash_message", None)` si existe.
       - Despacha la vista seleccionada en `NAV_VIEWS`.
  - Protección de ejecución: `if __name__ == "__main__": main()` (compatible con `streamlit run app.py`, Streamlit Community Cloud y `AppTest.from_file("app.py")`, evitando efectos secundarios si una prueba importa `app.py`).
- **Depende de:** `streamlit`, `fxqa.ui.runtime`, `fxqa.ui.presenters`, `fxqa.ui.views`, `fxqa.services`, `fxqa.domain.models` (excepciones), `fxqa.repositories.JsonRepository` (exclusivamente aquí).

### 2. Configuración y Contenedor de Sesión (`src/fxqa/ui/runtime.py`)
- **Responsabilidad:** Resolver de forma pura y determinista las variables de entorno `FXQA_*` aplicando valores *fail-safe*, crear directorios temporales únicos por sesión y definir el contenedor inmutable `AppContainer` sin acoplarse a `JsonRepository` ni a Streamlit.
- **Interfaz:**
  - `StorageMode = Literal["local", "session_temp"]`
  - `SESSION_TEMP_PREFIX: str = "fxqa-session-"`
  - `RuntimeConfig` (`@dataclass(frozen=True)`): `storage_mode: StorageMode`, `data_dir: Path | None`, `default_tolerance: Decimal`, `warnings: tuple[str, ...]`.
  - `AppContainer` (`@dataclass(frozen=True)`): `config: RuntimeConfig`, `active_data_dir: Path`, `validation_service: ValidationService`, `defect_service: DefectService`, `execution_service: ExecutionService`, `resettable_repo: ResettableRepository | None = None` (`None` en modo `local` por diseño defensivo, evitando cualquier invocación accidental de `clear_all()` sobre `data/`).
  - `resolve_runtime_config(env: Mapping[str, str] | None = None, project_root: Path | None = None) -> RuntimeConfig`:
    - `FXQA_STORAGE_MODE` ausente o vacío → `session_temp` sin aviso (`D1` / `ADR-0007`).
    - `FXQA_STORAGE_MODE` igual a `"local"` (insensible a mayúsculas/espacios) → `local`; `data_dir = Path(FXQA_DATA_DIR).resolve()` si se define no vacío, o `(project_root / "data").resolve()`.
    - `FXQA_STORAGE_MODE` igual a `"session_temp"` → `session_temp`; `data_dir = None` (se crea dinámicamente por sesión).
    - Cualquier otro valor → fallback a `session_temp` añadiendo un aviso visible en `warnings` que cita el valor ignorado (acotado a 64 caracteres).
    - `FXQA_DEFAULT_TOLERANCE`: si está definida y no vacía, valida mediante `parse_decimal_input` + `>= 0` + `quantize_monetary`; si falla, usa `DEFAULT_TOLERANCE` (`Decimal("0.01")`) y añade un aviso visible en `warnings`.
  - `create_session_temp_dir(base_tmp: Path | None = None) -> Path`: crea `tempfile.mkdtemp(prefix="fxqa-session-", dir=...)` y devuelve `Path(...).resolve()`.
  - `configure_logging() -> logging.Logger`: configura el logger `fxqa.ui` con formato `"%(asctime)s | %(levelname)s | %(name)s | %(message)s"` de forma idempotente (sin duplicar handlers en reruns).
- **Depende de:** biblioteca estándar (`logging`, `os`, `pathlib`, `tempfile`, `dataclasses`, `decimal`, `typing`), `fxqa.domain.models` (`InvalidDecimalInputError`), `fxqa.domain.ports` (`ResettableRepository`), `fxqa.domain.rules` (`DEFAULT_TOLERANCE`, `parse_decimal_input`, `quantize_monetary`), `fxqa.services`. **No importa `streamlit` ni `fxqa.repositories`.**

### 3. Presentadores, Filtros y Mapeo Seguro de Errores (`src/fxqa/ui/presenters.py`)
- **Responsabilidad:** Convertir DTOs de dominio y servicios en estructuras de visualización seguras y exactas (`str` para cada `Decimal`, sin ningún `float`), aplicar filtros puros de Reports/Defect Management, construir los textos permanentes del aviso y mapear excepciones a mensajes accionables sin filtrar rutas internas ni trazas.
- **Interfaz:**
  - `NAV_VIEWS: tuple[str, ...] = ("Dashboard", "Trade Registration", "Testing Lab", "Defect Management", "Reports")`
  - `SUPPORTED_CURRENCY_OPTIONS: tuple[str, ...]`: derivada dinámicamente de `fxqa.domain.rules.SUPPORTED_CURRENCIES` priorizando `("EUR", "USD")` al inicio y ordenando alfabéticamente el resto (`("EUR", "USD", "CAD", "CHF", "GBP")`), manteniendo una única fuente de verdad del catálogo de divisas.
  - `SIDE_OPTIONS: tuple[str, ...] = tuple(side.value for side in ForwardSide)` (`"BUY_BASE"`, `"SELL_BASE"`).
  - `DASHBOARD_RECENT_LIMIT: int = 20`: tope de filas recientes mostradas en el `Dashboard` para mantener renderizado `< 1.0 s` con 500 registros (el historial completo vive en `Reports`).
  - `build_disclaimer_text(storage_mode: StorageMode) -> str`: devuelve el texto del aviso permanente declarando datos 100 % sintéticos de demostración, ausencia de conexión con Murex MX.3 ni sistemas bancarios, y (en `session_temp`) naturaleza efímera y aislada de la sesión.
  - `format_decimal(value: Decimal | None) -> str`: `str(value)` exacto o `"—"` si `None`.
  - `format_pass_rate(metrics: DashboardMetrics) -> str`: `"N/A"` si `metrics.pass_count + metrics.fail_count == 0`, si no `f"{metrics.pass_rate} %"`.
  - `format_timestamp_utc(value: datetime | None) -> str`: `value.astimezone(UTC).isoformat().replace("+00:00", "Z")` (idéntico al formato de `JsonRepository`) o `"—"` si `None`.
  - `trades_to_rows(trades: Sequence[FXForwardTrade]) -> list[dict[str, str]]`
  - `executions_to_rows(executions: Sequence[ValidationExecution], *, newest_first: bool = False, limit: int | None = None) -> list[dict[str, str]]`
  - `defects_to_rows(defects: Sequence[QADefect]) -> list[dict[str, str]]`
  - `severity_distribution_rows(metrics: DashboardMetrics) -> list[dict[str, str | int]]`
  - `filter_executions(executions: Sequence[ValidationExecution], *, trade_id: str | None = None, status: ExecutionStatus | None = None) -> list[ValidationExecution]`
  - `build_execution_evidence(execution: ValidationExecution) -> dict[str, str]`
  - `classify_defect_outcome(result: ExecutionRunResult) -> str | None`: determina para un `FAIL` si el defecto fue recién creado (`len(defect.execution_ids) == 1 and defect.initial_execution_id == execution.execution_id`) o vinculado a uno activo existente, y devuelve el resumen con `defect_id`, `severity`, `priority`.
  - `map_domain_error(exc: Exception, storage_mode: StorageMode) -> str`: traduce `RepositoryCorruptionError`, `StorageLimitExceededError` (con sugerencia de «Restablecer datos de demo» en `session_temp`), `TradeNotFoundError`, `InvalidDefectTransitionError`, `DefectValidationError`, `DefectNotFoundError`, `FXQAError` y `Exception`/`OSError` genéricas (sin exponer `str(exc)` ni rutas del sistema de archivos en excepciones inesperadas).
- **Depende de:** biblioteca estándar (`datetime`, `decimal`, `typing`), `fxqa.domain.models`, `fxqa.domain.rules` (`SUPPORTED_CURRENCIES`), `fxqa.services.execution_service` (`DashboardMetrics`, `ExecutionRunResult`), `fxqa.ui.runtime` (`StorageMode`). **No importa `streamlit`, `json` ni `fxqa.repositories`.**

### 4. Vistas de Streamlit (`src/fxqa/ui/views.py`)
- **Responsabilidad:** Renderizar exclusivamente las cinco vistas de navegación lateral usando componentes estándar de Streamlit (`st.dataframe(..., hide_index=True, width="stretch")` para tablas con columnas textuales exactas), capturando todo importe/tasa/tolerancia como texto (`st.text_input`, nunca `st.number_input` ni `st.slider`), haciendo *type narrowing* estricto sobre `st.date_input` y `st.selectbox` para `mypy` limpio sin `type: ignore`, y delegando cada operación en los servicios de `AppContainer`.
- **Interfaz:**
  - `render_dashboard(container: AppContainer) -> None`
    - Llama a `container.execution_service.get_dashboard_metrics()` y `container.execution_service.list_executions()`.
    - Muestra tarjetas KPI (`total_trades`, `total_executions`, `pass_count`, `fail_count`, `invalid_count`, `pass_rate` vía `format_pass_rate`, `open_defects`, `in_progress_defects`, `resolved_defects`).
    - Muestra tabla de distribución de severidad (`CRITICAL`, `HIGH`, `MEDIUM`, `LOW`) y tabla de ejecuciones recientes acotada a las últimas 20 (`executions_to_rows(executions, newest_first=True, limit=DASHBOARD_RECENT_LIMIT)`). Si no hay ejecuciones, muestra mensaje informativo.
  - `render_trade_registration(container: AppContainer) -> None`
    - Formulario `st.form("trade_registration_form", clear_on_submit=False)`:
      - `trade_id`: `st.text_input(..., max_chars=MAX_TRADE_ID_LENGTH)` (64)
      - `base_currency` / `quote_currency`: `st.selectbox` sobre `SUPPORTED_CURRENCY_OPTIONS` (por defecto `EUR` / `USD`, con *type narrowing* `if val is None` → fallback a opción por defecto)
      - `base_notional`: `st.text_input(..., max_chars=MAX_DECIMAL_INPUT_LENGTH)` (64)
      - `forward_rate`: `st.text_input(..., max_chars=MAX_DECIMAL_INPUT_LENGTH)` (64)
      - `trade_date` / `settlement_date`: `st.date_input` con valores por defecto `date(2026, 11, 28)` y `date(2027, 2, 28)` y *type narrowing* (`isinstance(raw, date)`)
      - `side`: `st.selectbox` sobre `SIDE_OPTIONS` (`BUY_BASE`, `SELL_BASE`)
    - Al enviar, invoca `container.validation_service.register_trade_from_raw(...)`.
    - Si `result.is_valid` → `st.success(...)` mostrando `trade_id`; si no → `st.error(f"[{result.rule_code}] {result.explanation}")` manteniendo intactos los campos en pantalla (`clear_on_submit=False`, Req 5.3).
    - Debajo lista los trades registrados (`st.dataframe(trades_to_rows(...), hide_index=True, width="stretch")`) con `base_notional` y `forward_rate` exactos (sin truncar la tasa).
  - `render_testing_lab(container: AppContainer) -> None`
    - Obtiene `trades = container.validation_service.list_trades()`. Si está vacío, muestra `st.info(...)` guiando a `Trade Registration` (y mencionando «Cargar escenario de referencia» si `local`) y retorna sin mostrar el formulario de ejecución (Req 6.5).
    - Selector `st.selectbox` de `trade_id` mostrando el resumen contractual del trade seleccionado (par, nominal, tasa exacta, lado, fechas).
    - Formulario `st.form("testing_lab_form", clear_on_submit=False)`:
      - `system_generated_quote_amount`: `st.text_input(..., max_chars=MAX_DECIMAL_INPUT_LENGTH)`
      - `tolerance`: `st.text_input(..., value=str(container.config.default_tolerance), max_chars=MAX_DECIMAL_INPUT_LENGTH)`
      - `raw_input_note` (opcional): `st.text_input(..., max_chars=MAX_RAW_INPUT_LENGTH)` — se normaliza con `note.strip() or None` para que entradas con solo espacios no anulen la captura automática de `ExecutionService`.
    - Al ejecutar, llama a `container.execution_service.run_validation(selected_trade_id, amount_text, tolerance_text, raw_input=note.strip() or None)`, guarda el resultado en `st.session_state["fxqa_last_run_result"]` y renderiza el panel de resultado completo: `execution_id`, `status`, `rule_code`, `expected_quote_amount`, importe generado (`—` si `None`), `difference`, `tolerance`, explicación y patas recibida/entregada (`cashflow.receive_currency` / `receive_amount`, `cashflow.pay_currency` / `pay_amount`).
    - Según `status`:
      - `FAIL` → `st.error(...)` + aviso de defecto creado o vinculado (`classify_defect_outcome`).
      - `PASS` → `st.success(...)` + si `result.linked_defects`, `st.info(...)` listando los `defect_id` vinculados sin cambiar estado.
      - `INVALID` → `st.warning(...)` indicando que se registró la evidencia `INVALID` sin abrir ni vincular defectos.
    - Debajo muestra el historial completo de ejecuciones del trade seleccionado (`st.dataframe(..., hide_index=True, width="stretch")`, append-only, todas las corridas visibles).
  - `render_defect_management(container: AppContainer) -> None`
    - Filtro de estado (`Todos`, `OPEN`, `IN_PROGRESS`, `RESOLVED`) invocando `container.defect_service.list_defects(status=...)`.
    - Tabla de defectos (`st.dataframe(defects_to_rows(...), hide_index=True, width="stretch")`: `defect_id`, `trade_id`, `rule_code`, `status`, `severity`, `priority`, `difference`, `execution_ids`). Si está vacía, muestra `st.info(...)` y retorna.
    - Selector `st.selectbox` de `defect_id` y dos acciones parametrizadas por `selected.defect_id` (evitando retención de estado en `st.session_state` al cambiar de defecto):
      1. **Transición de estado:** muestra estado actual, `st.selectbox` de estado destino (`OPEN`, `IN_PROGRESS`, `RESOLVED`, clave `f"defect_target_status_{selected.defect_id}"`) y botón «Cambiar estado» (clave `f"defect_transition_btn_{selected.defect_id}"`) que invoca `container.defect_service.transition_status(selected.defect_id, target_status)`. En éxito guarda flash message en `st.session_state["fxqa_flash_message"]` y ejecuta `st.rerun()` para que la tabla superior y el selector reflejen de inmediato el nuevo estado en el mismo ciclo (`AppTest` y navegador). Captura `InvalidDefectTransitionError` y `DefectNotFoundError` mostrando `st.error(map_domain_error(...))` sin alterar el defecto.
      2. **Editar detalles:** formulario `st.form(f"defect_details_form_{selected.defect_id}")` con `st.selectbox` para `severity` y `priority` y `st.text_area` para `description` (sin truncado silencioso para que `DefectService.update_defect_details` rechace `> 500` caracteres con `DefectValidationError` y la UI muestre el error accionable de Req 7.5). En éxito guarda flash message y ejecuta `st.rerun()`; captura `DefectValidationError` y `DefectNotFoundError`.
  - `render_reports(container: AppContainer) -> None`
    - **Sección 1 · Historial de ejecuciones:** carga todas las ejecuciones en orden cronológico (`container.execution_service.list_executions()`), aplica filtros opcionales de `trade_id` (`Todos` + trades disponibles) y `status` (`Todos`, `PASS`, `FAIL`, `INVALID`) mediante `filter_executions`. Si el resultado está vacío, muestra `st.info(...)` (Req 8.4). Si hay resultados, muestra tabla completa (`st.dataframe(..., hide_index=True, width="stretch")`) y un `st.selectbox` de `execution_id` para inspeccionar el detalle completo de evidencia (`build_execution_evidence`: snapshot, montos o `"—"`, diferencia, tolerancia, regla, explicación, `raw_input` si existe y timestamp UTC ISO 8601 con sufijo `Z`).
    - **Sección 2 · Historial de defectos:** filtro opcional por `status` (`Todos`, `OPEN`, `IN_PROGRESS`, `RESOLVED`) delegando en `container.defect_service.list_defects(status=...)`; tabla `st.dataframe` o mensaje informativo si no hay coincidencias.
- **Depende de:** `streamlit`, `fxqa.domain.models` (enums y excepciones de defectos), `fxqa.domain.rules` (constantes de longitud `MAX_TRADE_ID_LENGTH`, `MAX_DECIMAL_INPUT_LENGTH`, `MAX_RAW_INPUT_LENGTH`), `fxqa.ui.runtime` (`AppContainer`), `fxqa.ui.presenters`. **No importa `fxqa.domain.cashflow`, `json` ni `fxqa.repositories`.**

### 5. Configuración Streamlit, CI, ADR, Steering y Documentación
- **`.streamlit/config.toml`:** configura `[client] showErrorDetails = "none"` y `[browser] gatherUsageStats = false` (conforme a la documentación oficial de configuración de Streamlit: https://docs.streamlit.io/develop/api-reference/configuration/config.toml) como defensa en profundidad para no filtrar stack traces ni telemetría en despliegues públicos (`Req 9.4`, `NFR-6`).
- **`.github/workflows/kiro-specs.yml` (`python-quality`):**
  - Instala exclusivamente desde `requirements.txt` cuando existe (`if [ -f requirements.txt ]; then pip install -r requirements.txt; else pip install ruff mypy pytest pytest-cov; fi`) para respetar los límites de versión acotados sin divergencia.
  - Amplía el paso de lint y tipos a `ruff check src tests app.py && ruff format --check src tests app.py && MYPYPATH=src mypy src/fxqa app.py` (`Req 10.5`, `NFR-3`).
- **`.pre-commit-config.yaml`:** extiende el hook local `mypy` a `^(src/fxqa/.*\.py|app\.py)$` ejecutando `MYPYPATH=src .venv/bin/mypy src/fxqa app.py` cuando exista `app.py`.
- **`docs/adr/0007-modo-session-temp-por-defecto-fail-safe.md` + nota en `docs/adr/0006-*.md`:** registra formalmente `D1` preservando la inmutabilidad del registro de ADRs aceptados (`structure.md` L119).
- **`.kiro/steering/structure.md` y `.kiro/steering/tech.md`:**
  - `structure.md`: incorpora `src/fxqa/ui/{__init__,runtime,presenters,views}.py` al árbol oficial y añade fila explícita en `Regla de dependencias` separando `app.py` (único que importa `fxqa.repositories`) de `src/fxqa/ui/` (prohibido importar `fxqa.repositories`).
  - `tech.md`: actualiza comandos habituales (`FXQA_STORAGE_MODE=local ...`, `MYPYPATH=src .venv/bin/mypy src/fxqa app.py`), el modo por defecto `session_temp`, la meta de cobertura `≥ 80 %` incluyendo `src/fxqa/ui/`, y amplía `R-3` para documentar explícitamente que los directorios `/tmp/fxqa-session-*` no se purgan activamente al expirar una sesión (purgado al dormir/reiniciar el contenedor).
- **`README.md` y `manual-checks.md`:** documentación completa según `Req 11.1`, incluyendo la selección explícita de **Python 3.11** en *Advanced Settings* de Streamlit Community Cloud para igualar `.venv` y CI, y la referencia a la URL pública pendiente de `Req 11.3`.

## Data Models

La Fase 3 **no modifica ningún modelo persistido ni ningún contrato de `src/fxqa/domain/` o `src/fxqa/services/`**. Solo introduce dos DTOs en memoria en `src/fxqa/ui/runtime.py` y las llaves estructuradas de `st.session_state`:

```text
RuntimeConfig (frozen dataclass, en memoria · src/fxqa/ui/runtime.py)
├── storage_mode: Literal["local", "session_temp"]   # default: "session_temp"
├── data_dir: Path | None                            # resuelto en "local"; None en "session_temp"
├── default_tolerance: Decimal                       # cuantizado 0.01, default Decimal("0.01")
└── warnings: tuple[str, ...]                        # avisos no bloqueantes de variables FXQA_*

AppContainer (frozen dataclass, en memoria · src/fxqa/ui/runtime.py)
├── config: RuntimeConfig
├── active_data_dir: Path                            # data/, FXQA_DATA_DIR o /tmp/fxqa-session-*/
├── validation_service: ValidationService
├── defect_service: DefectService
├── execution_service: ExecutionService
└── resettable_repo: ResettableRepository | None     # solo en session_temp; None en local

Claves de st.session_state (aisladas por sesión Streamlit)
├── "fxqa_container": AppContainer                   # creado 1 sola vez por sesión
├── "fxqa_flash_message": tuple[str, str] | None     # (nivel, texto) consumido tras st.rerun()
├── "fxqa_startup_error": str | None                 # error capturado en arranque/seed si ocurriera
└── "fxqa_last_run_result": ExecutionRunResult | None # última corrida visible en Testing Lab (limpiada en Reset)
```

## Error Handling

| Situación | Detección | Respuesta en UI | Reintento / Recuperación |
|---|---|---|---|
| `FXQA_STORAGE_MODE` ausente o vacío | `resolve_runtime_config()` | Opera silenciosamente en `session_temp` sin escribir en `data/` | N/A (comportamiento por defecto seguro) |
| `FXQA_STORAGE_MODE` con valor desconocido | `resolve_runtime_config()` | Fallback a `session_temp` + `st.warning` indicando valor ignorado | Corregir variable de entorno al reiniciar |
| `FXQA_DEFAULT_TOLERANCE` inválida (`abc`, `-1`, `NaN`) | `resolve_runtime_config()` | Fallback a `Decimal("0.01")` + `st.warning` visible | Corregir variable de entorno al reiniciar |
| Trade inválido (`BR-01`..`BR-07`, duplicado, no parseable) | `TradeRegistrationResult.is_valid == False` | `st.error("[rule_code] explicación")`; formulario conserva valores (`clear_on_submit=False`); 0 trades persistidos | Usuario corrige campos y reenvía |
| Testing Lab sin trades registrados | `len(list_trades()) == 0` | `st.info` guiando a `Trade Registration` (o escenario de referencia); botón de ejecución oculto | Registrar trade o cargar escenario |
| Importe/tolerancia inválidos en Testing Lab (`BR-08`/`BR-09`) | `ExecutionRunResult.execution.status == INVALID` | `st.warning` con `rule_code` y explicación; evidencia `INVALID` guardada sin crear defectos | Corregir entrada y volver a ejecutar |
| `TradeNotFoundError` | Capturada en `views.py` / frontera global `app.py` | `st.error` accionable sin persistir ejecución | Seleccionar un trade existente |
| `InvalidDefectTransitionError` (p. ej. cierre sin `PASS` o `OPEN→RESOLVED`) | Capturada en `render_defect_management` | `st.error` con motivo exacto del servicio; defecto inalterado | Ejecutar retest `PASS` o pasar primero a `IN_PROGRESS` |
| `DefectValidationError` (`description > 500`) / `DefectNotFoundError` | Capturada en `render_defect_management` | `st.error` accionable sin persistir cambios | Acortar descripción o elegir defecto vigente |
| `RepositoryCorruptionError` (JSON dañado en arranque, Sidebar o vista) | Capturada en frontera global de `app.py` | `st.error` indicando corrupción de datos sin sobrescribir ni borrar el archivo; sidebar y banner siguen visibles | En `local`: revisar/reparar JSON manualmente; en `session_temp`: usar «Restablecer datos de demo» |
| `StorageLimitExceededError` (> 500 registros en Sidebar o vista) | Capturada en frontera global de `app.py` / vistas | `st.error` indicando el tope de 500 registros (en `session_temp`, sugiere «Restablecer datos de demo») | En `session_temp`: pulsar Reset |
| `OSError` / Excepción no prevista (`Exception`) en arranque, Sidebar o vista | Capturada en frontera global de `app.py` + `showErrorDetails = "none"` | `st.error` genérico sin stack trace, rutas ni config + `logger.exception(...)` con formato estándar; sidebar y banner siguen visibles | Reintentar interacción o cambiar de vista |

## Testing Strategy

- **Unitarias de soporte UI (`tests/unit/test_ui_runtime_and_presenters.py`, sin Streamlit ni disco `data/`):**
  - `resolve_runtime_config`: modo por defecto `session_temp`, modo `local` con y sin `FXQA_DATA_DIR`, valor inválido con fallback + warning, `FXQA_DEFAULT_TOLERANCE` válida e inválida (`abc`, `-1`, `NaN`, `Infinity`).
  - `presenters`: `format_decimal`, `format_pass_rate` (`N/A` vs `XX.XX %`), `format_timestamp_utc` (sufijo `Z`), `SUPPORTED_CURRENCY_OPTIONS` derivado de `SUPPORTED_CURRENCIES`, `trades_to_rows`, `executions_to_rows` (incluyendo `limit=20` y `newest_first=True`), `defects_to_rows`, `filter_executions`, `build_execution_evidence` (incluyendo `INVALID` con `—`), `build_disclaimer_text` (sin afirmaciones Murex), `map_domain_error` (verificando que `Exception` / `OSError` genéricas no exponen rutas internas ni mensajes crudos).
  - Pruebas basadas en propiedades (parametrizadas) sobre `Property 1` y `Property 2`.
- **Arquitectura AST (`tests/unit/test_ui_architecture.py`):**
  - Inspecciona AST de `app.py` y todos los `.py` bajo `src/fxqa/ui/`: verifica prohibición de `fxqa.domain.cashflow`, `json`, llamadas a `number_input`/`slider`, y que `fxqa.repositories` **solo** se importa en `app.py` (`Property 4`, `Req 10.1`).
  - Verifica que `src/fxqa/{domain,services,repositories}` no importan `streamlit`, `fxqa.ui` ni `app.py` (`Req 10.2`).
  - Escanea textos/constantes de UI y `README.md` para asegurar presencia del disclaimer y ausencia de afirmaciones falsas de integración con Murex (`Req 3.4`, `Req 11.1`).
- **Aceptación E2E con `streamlit.testing.v1.AppTest` (`tests/ui/test_app_e2e.py`, documentación oficial: https://docs.streamlit.io/develop/concepts/app-testing):**
  - Siempre sobre entornos aislados (`monkeypatch.setenv` + `tmp_path`), verificando al finalizar que `data/` del repositorio no fue creado ni modificado (`Req 10.4`).
  - Cubre explícitamente los flujos `(a)` a `(h)` de `Req 10.3` y los criterios de `Req 1` a `Req 9`:
    1. Arranque por defecto en `session_temp` → precarga `FX-EURUSD-0001`, `FAIL / AMOUNT_MISMATCH`, diferencia `1000.00`, `DEF-0001` `OPEN`, `pass_rate = 0.00 %` (`Req 1.1`, `1.6`, `2.1`, `4.1`, `4.3`, `4.4`).
    2. Navegación por las 5 vistas con banner permanente visible en todas y modo activo mostrado (`Req 3.1`–`3.3`).
    3. `Trade Registration`: alta válida (incrementa `total_trades`, aparece en Testing Lab con `forward_rate` exacto) y rechazo `INVALID` (`BR-01` duplicado, `BR-02`, `BR-04`, `BR-06`) conservando valores en el formulario y sin persistir (`Req 5.1`–`5.5`).
    4. `Testing Lab` + `Defect Management`: flujo completo `FAIL` → defecto `DEF-0001` → intento ilegal `OPEN → RESOLVED` rechazado → `OPEN → IN_PROGRESS` (tabla y estado refrescados inmediatamente vía flash + `st.rerun()`) → intento ilegal `IN_PROGRESS → RESOLVED` sin retest `PASS` rechazado → retest `PASS` (`110000.00`, vínculo visible sin cerrar) → `IN_PROGRESS → RESOLVED` confirmado + edición de `severity`/`priority`/`description` (tabla refrescada) y rechazo de `description > 500` (`Req 6.1`–`6.3`, `6.6`, `7.1`–`7.5`).
    5. Evidencia `INVALID` en `Testing Lab` (`tolerance = "-1"` o importe `"abc"`) sin abrir defecto + inspección en `Reports` con filtros y campos nulos mostrados como `—` (`Req 6.4`, `8.1`–`8.4`).
    6. Botón «Restablecer datos de demo» en `session_temp` limpia `fxqa_last_run_result`, restaura exactamente al estado inicial y **no** afecta a una segunda sesión `AppTest` independiente (`Req 1.3`, `2.2`, `2.5`).
    7. Modo `local` con `FXQA_DATA_DIR=tmp_path`: arranque vacío (`pass_rate = N/A`, `Testing Lab` guía a `Trade Registration`), botón «Restablecer datos de demo» ausente (`resettable_repo is None`), «Cargar escenario de referencia» idempotente sin borrar datos (`Req 1.2`, `2.3`, `2.4`, `4.2`, `6.5`).
    8. Manejo de errores en UI: `FXQA_STORAGE_MODE` y `FXQA_DEFAULT_TOLERANCE` inválidos muestran aviso (`Req 1.4`, `1.5`), archivo JSON corrupto muestra error accionable sin sobrescribir el archivo manteniendo sidebar y banner tanto en vistas como al pulsar «Cargar escenario de referencia» (`Req 9.1`), límite de 500 registros muestra error accionable (`Req 9.2`), `TradeNotFoundError` (`Req 9.3`) y excepción inesperada oculta trazas/rutas y registra en `logging` (`Req 9.4`).
- **Rendimiento cronometrado (`tests/ui/test_app_performance.py`):**
  - Prepara un directorio temporal `tmp_path` con **500 trades, 500 ejecuciones y 500 defectos sintéticos** en `FXQA_STORAGE_MODE=local`, arranca `AppTest` y mide el tiempo de renderizado de cada una de las 5 vistas asegurando `< 1.0 s` por vista (`NFR-1`).
- **Verificación manual (`manual-checks.md`):**
  - `11.2` y `11.3`: despliegue real en Streamlit Community Cloud conectado a `main` seleccionando **Python 3.11** en *Advanced Settings*, comprobación manual de la URL pública (`Req 11.3`), precarga `EUR/USD`, botón Reset y aislamiento entre dos navegadores distintos (incógnito vs normal).

## Decisions

### D1. `session_temp` como modo de persistencia por defecto (*fail-safe*) → ADR (`ADR-0007`, enmendando parcialmente `ADR-0006`)
- **Contexto:** `ADR-0006` estableció originalmente `local` como valor por defecto y `session_temp` como opción para Streamlit Community Cloud. Sin embargo, si la app se despliega en Streamlit Community Cloud sin variables de entorno ni Streamlit Secrets, un valor por defecto `local` haría que todos los visitantes compartieran el mismo `data/` en el contenedor.
- **Criterios de evaluación:** (1) Seguridad *fail-safe* sin secretos en nube pública, (2) cero configuración manual obligatoria en Streamlit Community Cloud, (3) claridad operativa en entorno local, (4) inmutabilidad del registro histórico de ADRs (`structure.md` L119).
- **Matriz de decisión:**

| Opción | Fail-safe público | Cero config en Streamlit Cloud | Claridad local | Decisión |
|---|---|---|---|---|
| **A. `session_temp` por defecto; `local` explícito (`FXQA_STORAGE_MODE=local`) registrado en `ADR-0007`** | Alta (nunca comparte `data/`) | Sí (0 env vars/secrets) | Alta (1 env var documentada en `README.md` y `tech.md`) | **Elegida** |
| B. `local` por defecto; `session_temp` vía env/secret | Baja (error de config expone estado compartido) | No (requiere configurar Secrets en Streamlit Cloud) | Alta | Descartada |
| C. Detección heurística del host (`HOSTNAME` / `/mount/src`) | Media (frágil ante cambios de plataforma) | Media | Media (comportamiento implícito difícil de predecir) | Descartada |

- **Decisión:** Adoptar `session_temp` cuando `FXQA_STORAGE_MODE` no esté definida o sea inválida, y activar `local` de forma explícita con `FXQA_STORAGE_MODE=local`. Registrar esta enmienda en **`docs/adr/0007-modo-session-temp-por-defecto-fail-safe.md`** (con referencia cruzada en `ADR-0006`: *Enmendado parcialmente por ADR-0007*), actualizar `tech.md` (incluyendo ampliación de `R-3` sobre no purga activa de `/tmp/fxqa-session-*`) y regenerar las Vistas 2, 3, 4 y 7 de `docs/architecture/diagrams.py`.
- **Consecuencias:** Quien ejecute localmente para persistir en `data/` debe usar `FXQA_STORAGE_MODE=local .venv/bin/streamlit run app.py --server.address 127.0.0.1` (documentado en `README.md` y `tech.md`).

### D2. Modularización equilibrada: `app.py` (Composition Root) + `src/fxqa/ui/{runtime,presenters,views}.py`
- **Contexto:** Concentrar composición, configuración, formateo `Decimal`, mapeo de errores y las 5 vistas en un único `app.py` superaría ~700 líneas y dificultaría las pruebas unitarias aisladas y la verificación de cobertura `≥ 80 %` sobre lógica de presentación.
- **Decisión:** Mantener `app.py` como entrypoint delgado y único importador de `JsonRepository`, y colocar la configuración pura (`runtime.py`), los transformadores/filtros sin `float` (`presenters.py`) y las 5 vistas (`views.py`) en `src/fxqa/ui/`, actualizando `.kiro/steering/structure.md` y `.kiro/steering/tech.md` para dejar constancia formal. Además, tipar `AppContainer.resettable_repo: ResettableRepository | None` (`None` en `local`) como defensa por construcción.
- **Alternativas descartadas:** (a) Monolito en `app.py`: baja legibilidad y menor testabilidad unitaria; (b) 1 archivo por vista + carpetas extra (`components/`, `state/`): fragmentación excesiva para un MVP de 5 vistas.
- **Consecuencias:** `pytest --cov=src/fxqa` mide automáticamente la cobertura de `src/fxqa/ui/`, manteniendo el objetivo `≥ 80 %` también en la capa de presentación (`NFR-2`).

### D3. Bootstrap explícito de `src/` en `app.py` con `if TYPE_CHECKING:` y guardia `__main__`
- **Contexto:** El repositorio usa layout `src/fxqa/` con `pythonpath = src` en `pytest.ini`, pero `streamlit run app.py` y Streamlit Community Cloud no leen `pytest.ini`, por lo que `import fxqa` fallaría con `ModuleNotFoundError`. Además, colocar imports a nivel de módulo tras código de bootstrap choca con `E402`/`RUF100` según el perfil de `ruff`.
- **Decisión:** Mantener los tipos de `fxqa` bajo `if TYPE_CHECKING:` a nivel de módulo, invocar `bootstrap_src_path()` al inicio de `get_or_create_container()` y `main()` seguido de imports locales de `fxqa.*` (0 `E402`, 0 `RUF100`, inspeccionables por `ast.walk`), proteger la ejecución con `if __name__ == "__main__": main()`, y ejecutar `MYPYPATH=src mypy src/fxqa app.py` en CI y pre-commit.
- **Alternativas descartadas:** (a) Crear `pyproject.toml` + `pip install -e .` en `requirements.txt`: complejidad innecesaria y riesgo de incompatibilidad en Streamlit Community Cloud; (b) mover `fxqa/` fuera de `src/`: rompería `structure.md`, `pytest.ini`, `diagrams.py` y Fases 1–2.
- **Consecuencias:** `streamlit run app.py` funciona directamente en local, CI (`AppTest`) y Streamlit Community Cloud con 0 cambios a `requirements.txt` y 0 errores de `ruff`/`mypy`.

### D4. Controles de demo diferenciados por modo, formularios con `clear_on_submit=False` y patrón flash + `st.rerun()`
- **Contexto:** Permitir un botón destructivo `reset=True` en modo `local` arriesgaría borrar el directorio `data/` del analista; limpiar formularios tras `INVALID` empeoraría la UX; y mutar defectos o ejecutar Reset sin refrescar inmediatamente la vista dejaría tablas y `fxqa_last_run_result` obsoletos en el mismo rerun (`AppTest` y navegador).
- **Decisión:** Mostrar «Restablecer datos de demo» (`reset=True`) exclusivamente en `session_temp` (limpiando `fxqa_last_run_result` y `fxqa_startup_error`) y «Cargar escenario de referencia» (`reset=False`, idempotente) en `local`; usar `clear_on_submit=False` en `Trade Registration` y `Testing Lab`; usar claves parametrizadas por `defect_id` en `Defect Management` y el patrón `st.session_state["fxqa_flash_message"]` + `st.rerun()` tras mutaciones exitosas de defectos o acciones de Sidebar.
- **Alternativas descartadas:** Botón Reset con confirmación modal en `local` (riesgo innecesario en P0); renderizar la tabla de defectos debajo de los formularios (empeora la legibilidad ejecutiva).
- **Consecuencias:** Protege `data/`, garantiza UI y `AppTest` 100 % sincronizados tras cada mutación y mantiene una lectura natural de arriba hacia abajo.

### D5. Endurecimiento de visualización de errores (`.streamlit/config.toml` + Error Boundary global en `app.py`)
- **Contexto:** Por defecto Streamlit usa `client.showErrorDetails = "full"` (según https://docs.streamlit.io/develop/api-reference/configuration/config.toml), lo que expondría trazas de pila o rutas locales ante una excepción inesperada (`Req 9.4`).
- **Decisión:** Configurar `.streamlit/config.toml` con `[client] showErrorDetails = "none"` y `[browser] gatherUsageStats = false`, pintar siempre primero el banner y la estructura base del Sidebar, y envolver el arranque del contenedor, los botones de Sidebar y el despacho de vistas en `app.py` dentro de una frontera global `try/except` que traduce errores vía `map_domain_error()` y registra trazas exclusivamente en `logging`.
- **Alternativas descartadas:** Depender solo de `config.toml` sin error boundary (dejaría caer la vista sin mensaje guiado para `RepositoryCorruptionError` o `StorageLimitExceededError`).
- **Consecuencias:** Ni errores de datos en arranque/Sidebar ni excepciones imprevistas rompen la navegación ni filtran información interna.

## Principles Check

Revisión del diseño contra los seis pilares de Well-Architected calibrados al perfil **sin nube IaaS productiva / demo gratuita US\$ 0/mes / criticidad baja** de `tech.md` y las reglas del proyecto:

| Principio | Cumple | Evidencia o justificación |
|---|---|---|
| **Excelencia operativa** · IaC con etiquetas `Environment`, `Project` y `Owner` (minúsculas en Google Cloud); se despliega y se revierte sin pasos manuales | N/A | Sin nube IaaS/PaaS provisionada (`tech.md`, `ADR-0001`); el despliegue demo en Streamlit Community Cloud es declarativo desde GitHub `main` (`app.py` + `requirements.txt`, Python 3.11 en *Advanced Settings*, rollback por `git revert`, `ADR-0006`/`ADR-0007`). |
| **Excelencia operativa** · cada modo de fallo nuevo tiene métrica, alerta y runbook | ✅ | Cada fallo de negocio, arranque, Sidebar y almacenamiento se presenta como mensaje accionable en UI (`map_domain_error`), los errores imprevistos se registran en `logging` (`timestamp \| level \| module \| message`), el `README.md` actúa como runbook local/demo, y el monitoreo externo 24/7 permanece en `R-4`. |
| **Seguridad** · entrada externa validada; secretos fuera del código, los logs y git | ✅ | Todos los inputs numéricos entran por `st.text_input` (`max_chars=64`) hacia `ValidationService`/`ExecutionService`; variables `FXQA_*` validadas defensivamente en `runtime.py`; `.streamlit/config.toml` fija `showErrorDetails = "none"` y `gatherUsageStats = false`; error boundary global oculta trazas y rutas internas; 0 secretos y 100 % datos sintéticos. |
| **Seguridad** · mínimo privilegio (sin `*`); datos cifrados en reposo y en tránsito | ✅ | En `demo`, HTTPS gestionado por Streamlit Community Cloud y sesiones aisladas en `/tmp/fxqa-session-*/`; en `local`, `resettable_repo = None` y enlace exclusivo documentado a `127.0.0.1`; ausencia de cifrado de aplicación y login documentada en riesgos aceptados `R-2` y `R-5`. |
| **Fiabilidad** · timeouts, reintentos e idempotencia ante fallos de dependencias; se mantienen el RTO y el RPO del perfil | ✅ | Precarga inicial idempotente (`reset=False`), reutilización del `AppContainer` en `st.session_state`, protección por construcción de `data/` en `local` (`resettable_repo = None`), preservación intacta de JSON corrupto ante `RepositoryCorruptionError` y respaldo en `R-1`/`R-3` (ampliado en `tech.md` para cubrir la no purga activa de `/tmp/fxqa-session-*` hasta el reinicio/*auto-sleep* del contenedor). |
| **Eficiencia del rendimiento** · recursos elegidos y dimensionados con datos; cumple los NFR de latencia | ✅ | Presentadores puros $O(n)$, `st.dataframe(..., hide_index=True, width="stretch")` sobre columnas `str` puras y tabla de recientes del `Dashboard` acotada a 20 filas (`DASHBOARD_RECENT_LIMIT`); se acepta la doble lectura de `executions.json` en `Dashboard` (`get_dashboard_metrics()` + `list_executions()`) para mantener intacto el contrato congelado de `ExecutionService` (Fase 2), verificando `< 1.0 s` por vista con 500 registros en `test_app_performance.py` (`NFR-1`). |
| **Optimización de costos** · la opción más económica que cumple; impacto en el presupuesto de `tech.md` | ✅ | 0 dependencias nuevas en `requirements.txt` (`NFR-4`), CI respetando los límites de `requirements.txt`, plan gratuito de Streamlit Community Cloud + GitHub Actions público: **US\$ 0/mes**. |
| **Sostenibilidad** · sin recursos ociosos (escala con la demanda o a cero); retención mínima de datos | ✅ | Ejecución bajo demanda en local, *auto-sleep* automático en Streamlit Community Cloud, almacenamiento efímero por sesión (tope 500 registros) y sin copias innecesarias de datasets. |
| **Calidad** · cobertura ≥ 80 % de la lógica de negocio; simplicidad, sin abstracciones "por si acaso" | ✅ | 3 módulos cohesivos en `src/fxqa/ui/` + `app.py` (`D2`), cobertura `≥ 80 %` en `domain/`, `services/` y `ui/`, `ruff` + `MYPYPATH=src mypy` sobre `src/fxqa`, `tests` y `app.py`, y suite E2E `AppTest` ejecutada también en CI (`NFR-2`, `NFR-3`). |
| **Precisión financiera (`ADR-0003`)** · 100 % `Decimal`, cero `float`, `forward_rate` exacto | ✅ | Solo `st.text_input` para montos, tasas y tolerancias; formateo textual exacto `str(Decimal)` en tablas y métricas; verificado mediante prueba AST y E2E (`Req 5.1`, `5.5`, `10.1`, `NFR-5`). |
| **Separación de capas (`ADR-0002` / `structure.md`)** · Presentation sin lógica financiera ni I/O directo | ✅ | Solo `app.py` importa `JsonRepository`; `src/fxqa/ui/` depende solo de `services/` y DTOs/constantes de `domain/`; cero lógica financiera o `json` en UI, verificado por prueba AST (`Req 10.1`, `10.2`). |
| **Honestidad de producto (`AGENTS.md`)** · datos sintéticos, sin afirmaciones de integración Murex MX.3 | ✅ | Banner permanente visible en las 5 vistas + sección explícita en `README.md`, verificados por pruebas automatizadas (`Req 3.1`, `3.4`, `11.1`). |

## Requirements Traceability

| Requisito | Componentes que lo cubren | Decisiones |
|---|---|---|
| 1.1 | `app.py`, `src/fxqa/ui/runtime.py` | D1, D2, D3, ADR 0006, ADR 0007 |
| 1.2 | `app.py`, `src/fxqa/ui/runtime.py` | D1, D3, ADR 0006, ADR 0007 |
| 1.3 | `app.py`, `src/fxqa/ui/runtime.py` | D1, ADR 0006, ADR 0007 |
| 1.4 | `app.py`, `src/fxqa/ui/runtime.py` | D1, ADR 0007 |
| 1.5 | `app.py`, `src/fxqa/ui/runtime.py` | D1, ADR 0003 |
| 1.6 | `app.py` (`st.session_state`), `src/fxqa/ui/runtime.py` | D2, ADR 0006 |
| 2.1 | `app.py`, `ExecutionService.seed_reference_scenario` | D1, ADR 0006, ADR 0007 |
| 2.2 | `app.py`, `ExecutionService.seed_reference_scenario` | D4, ADR 0006 |
| 2.3 | `app.py`, `src/fxqa/ui/runtime.py` (`resettable_repo = None`) | D2, D4 |
| 2.4 | `app.py`, `ExecutionService.seed_reference_scenario` | D4 |
| 2.5 | `app.py`, `src/fxqa/ui/runtime.py` | D1, D4, ADR 0006 |
| 3.1 | `app.py`, `src/fxqa/ui/presenters.py` | D2, D5, ADR 0006 |
| 3.2 | `app.py`, `src/fxqa/ui/presenters.py` | D2, D5 |
| 3.3 | `app.py`, `src/fxqa/ui/views.py` | D2, D5 |
| 3.4 | `app.py`, `src/fxqa/ui/presenters.py`, `src/fxqa/ui/views.py` | ADR 0006 |
| 4.1 | `src/fxqa/ui/views.py` (`render_dashboard`), `src/fxqa/ui/presenters.py` | D2 |
| 4.2 | `src/fxqa/ui/presenters.py` (`format_pass_rate`), `src/fxqa/ui/views.py` | D2 |
| 4.3 | `src/fxqa/ui/presenters.py` (`format_pass_rate`), `src/fxqa/ui/views.py` | D2, ADR 0003 |
| 4.4 | `src/fxqa/ui/presenters.py` (`executions_to_rows`), `src/fxqa/ui/views.py` | D2, ADR 0003 |
| 5.1 | `src/fxqa/ui/views.py` (`render_trade_registration`) | D2, ADR 0003 |
| 5.2 | `src/fxqa/ui/views.py` (`render_trade_registration`), `ValidationService` | D2 |
| 5.3 | `src/fxqa/ui/views.py` (`render_trade_registration`) | D4 |
| 5.4 | `src/fxqa/ui/views.py` (`render_trade_registration`) | D2 |
| 5.5 | `src/fxqa/ui/presenters.py` (`trades_to_rows`), `src/fxqa/ui/views.py` | D2, ADR 0003 |
| 6.1 | `src/fxqa/ui/views.py` (`render_testing_lab`), `ExecutionService` | D2, ADR 0003 |
| 6.2 | `src/fxqa/ui/views.py`, `src/fxqa/ui/presenters.py` (`classify_defect_outcome`) | D2, ADR 0005 |
| 6.3 | `src/fxqa/ui/views.py` (`render_testing_lab`) | D2, ADR 0005 |
| 6.4 | `src/fxqa/ui/views.py` (`render_testing_lab`) | D2 |
| 6.5 | `src/fxqa/ui/views.py` (`render_testing_lab`) | D2 |
| 6.6 | `src/fxqa/ui/views.py` (`render_testing_lab`), `src/fxqa/ui/presenters.py` | D2, ADR 0004 |
| 7.1 | `src/fxqa/ui/views.py` (`render_defect_management`), `src/fxqa/ui/presenters.py` | D2 |
| 7.2 | `src/fxqa/ui/views.py` (`render_defect_management`), `DefectService` | D2, D4, ADR 0005 |
| 7.3 | `src/fxqa/ui/views.py` (`render_defect_management`), `src/fxqa/ui/presenters.py` | D2, D5, ADR 0005 |
| 7.4 | `src/fxqa/ui/views.py` (`render_defect_management`), `DefectService` | D2, D4 |
| 7.5 | `src/fxqa/ui/views.py` (`render_defect_management`), `src/fxqa/ui/presenters.py` | D2, D5 |
| 8.1 | `src/fxqa/ui/views.py` (`render_reports`), `src/fxqa/ui/presenters.py` | D2 |
| 8.2 | `src/fxqa/ui/views.py` (`render_reports`), `src/fxqa/ui/presenters.py` (`build_execution_evidence`) | D2, ADR 0003 |
| 8.3 | `src/fxqa/ui/views.py` (`render_reports`), `src/fxqa/ui/presenters.py` | D2 |
| 8.4 | `src/fxqa/ui/views.py` (`render_reports`) | D2 |
| 9.1 | `app.py`, `src/fxqa/ui/presenters.py` (`map_domain_error`) | D5, ADR 0004 |
| 9.2 | `app.py`, `src/fxqa/ui/views.py`, `src/fxqa/ui/presenters.py` | D5, ADR 0004 |
| 9.3 | `app.py`, `src/fxqa/ui/views.py`, `src/fxqa/ui/presenters.py` | D5 |
| 9.4 | `app.py`, `src/fxqa/ui/runtime.py` (`configure_logging`), `.streamlit/config.toml` | D5 |
| 10.1 | `app.py`, `src/fxqa/ui/`, `tests/unit/test_ui_architecture.py` | D2, D3, ADR 0002, ADR 0003 |
| 10.2 | `src/fxqa/`, `tests/unit/test_ui_architecture.py` | D2, ADR 0002 |
| 10.3 | `tests/ui/test_app_e2e.py` | D2, D4 |
| 10.4 | `tests/ui/test_app_e2e.py`, `tests/ui/test_app_performance.py` | D1 |
| 10.5 | `.github/workflows/kiro-specs.yml`, `.pre-commit-config.yaml` | D3 |
| 10.6 | `tests/unit/`, `tests/ui/`, `manual-checks.md`, `docs/traceability.md` | — |
| 11.1 | `README.md` | D1, ADR 0006, ADR 0007 |
| 11.2 | `app.py`, `requirements.txt`, `.streamlit/config.toml`, `manual-checks.md` | D1, D3, D5, ADR 0006, ADR 0007 |
| 11.3 | `README.md` (`https://fx-forward-qa-workbench.streamlit.app`, plan B `https://fx-forward-qa-demo.streamlit.app`), `manual-checks.md` | ADR 0006 |
| 11.4 | `docs/architecture/diagrams.py`, `docs/adr/0007-*.md`, `docs/adr/0006-*.md`, `.kiro/steering/tech.md`, `.kiro/steering/structure.md` | D1, D2, ADR 0007 |
| NFR-1 | `src/fxqa/ui/presenters.py`, `src/fxqa/ui/views.py`, `tests/ui/test_app_performance.py` | D2 |
| NFR-2 | `tests/unit/`, `tests/integration/`, `tests/ui/` | D2 |
| NFR-3 | `.github/workflows/kiro-specs.yml`, `.pre-commit-config.yaml`, `app.py`, `src/fxqa/ui/` | D3 |
| NFR-4 | `requirements.txt`, `.github/workflows/kiro-specs.yml` | D3, ADR 0001, ADR 0006 |
| NFR-5 | `src/fxqa/ui/presenters.py`, `src/fxqa/ui/views.py`, `tests/unit/test_ui_architecture.py` | D2, ADR 0003 |
| NFR-6 | `app.py`, `.streamlit/config.toml`, `README.md` | D1, D5, ADR 0006, ADR 0007 |

## Correctness Properties

### Property 1: Modo seguro por defecto y aislamiento estricto de sesiones
*For any* diccionario de variables de entorno donde `FXQA_STORAGE_MODE` esté ausente, vacío o contenga un valor no reconocido, `resolve_runtime_config()` devuelve `storage_mode == "session_temp"` y nunca apunta a `data/`; y *for any* par de sesiones independientes en modo `session_temp`, los trades, ejecuciones y defectos creados o reiniciados en una sesión jamás aparecen ni se alteran en la otra.
_Validates: Requirements 1.1, 1.3, 1.4, 2.5_

### Property 2: Precisión textual `Decimal` exacta y tolerancia *fail-safe*
*For any* valor no válido de `FXQA_DEFAULT_TOLERANCE`, `resolve_runtime_config()` devuelve `Decimal("0.01")` con al menos un aviso; y *for any* `Decimal` válido pasado a `format_decimal()` o renderizado en filas de trades/ejecuciones/defectos/evidencias, el texto producido coincide exactamente con `str(value)` (sin pérdida de precisión ni conversión por `float`, y `"—"` si el valor es `None`).
_Validates: Requirements 1.5, 4.2, 4.3, 4.4, 5.1, 5.5, 8.2, NFR-5_

### Property 3: Idempotencia de carga de referencia y determinismo de reinicio
*For any* sesión en `session_temp`, invocar «Restablecer datos de demo» (`reset=True`) produce exactamente 1 trade (`FX-EURUSD-0001`), 1 ejecución (`FAIL / AMOUNT_MISMATCH`, diferencia `1000.00`) y 1 defecto `DEF-0001` (`OPEN`) y limpia cualquier resultado previo en `st.session_state`; y *for any* número $k \ge 1$ de invocaciones de «Cargar escenario de referencia» (`reset=False`) en modo `local`, el repositorio nunca borra datos preexistentes ni duplica `FX-EURUSD-0001`, sus ejecuciones ni su defecto.
_Validates: Requirements 2.1, 2.2, 2.3, 2.4_

### Property 4: Integridad arquitectónica de la frontera Presentation
*For any* módulo de presentación (`app.py` y `src/fxqa/ui/*.py`), su AST no importa `fxqa.domain.cashflow` ni `json`, no llama a `number_input` ni `slider`, y `fxqa.repositories` solo aparece importado en `app.py`; recíprocamente, ningún módulo de `src/fxqa/{domain,services,repositories}` importa `streamlit`, `fxqa.ui` ni `app.py`.
_Validates: Requirements 5.1, 10.1, 10.2, NFR-5_
