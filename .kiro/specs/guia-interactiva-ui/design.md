# Design Document

## Overview

Esta spec añade una **Guía Contextual Dinámica + Checklist QA vivo** a **FX Forward QA Workbench** sin introducir nuevas dependencias ni alterar el dominio, los servicios ni la persistencia. Todo el catálogo de ayuda (`ViewGuide`, `FieldHelp`, `WIDGET_TOOLTIPS`) y la evaluación pura del progreso del recorrido QA (`evaluate_qa_journey`, `QAJourneyProgress`) se aíslan en `src/fxqa/ui/guide.py` (sin `streamlit`, sin `float`, sin I/O). Las vistas en `src/fxqa/ui/views.py` renderizan un encabezado con `st.popover("❓ Guía de este módulo")` (3 pestañas) más tooltips nativos `help=...`, y `app.py` expone en la barra lateral el `st.toggle("Modo guía interactiva", value=False, key="fxqa_guide_mode")` que despliega la barra de progreso viva de 5 pasos.

## Architecture

```mermaid
flowchart LR
    APP["app.py<br/>Sidebar: st.toggle(fxqa_guide_mode)<br/>Render opcional del Checklist QA vivo"] --> GD["src/fxqa/ui/guide.py<br/>(puro: sin streamlit, sin float, sin I/O)<br/>VIEW_GUIDES · WIDGET_TOOLTIPS<br/>evaluate_qa_journey() -> QAJourneyProgress"]
    APP --> VW["src/fxqa/ui/views.py<br/>_render_view_header() -> st.popover (3 tabs)<br/>help=WIDGET_TOOLTIPS[...] en KPIs y campos"]
    VW --> GD
    APP --> SVC["ExecutionService + ValidationService<br/>(lectura de estado real de sesión)"]
```

### Architecture Views

- **Vista 4 (`04-componentes.svg` · `docs/architecture/diagrams.py`):** actualizar la etiqueta de la banda `l-ui` para mencionar `guide` junto a `runtime · presenters · views` (actualizando también el árbol en `.kiro/steering/structure.md`).

## Components and Interfaces

### 1. Catálogo de ayuda y evaluador de recorrido (`src/fxqa/ui/guide.py`)
- **Responsabilidad:** Definir los textos estructurados de ayuda por vista, el diccionario de tooltips nativos por campo/KPI y evaluar el progreso vivo del recorrido QA en 5 pasos sin depender de Streamlit ni usar `float`.
- **Interfaz:**
  - `FieldHelp` (`@dataclass(frozen=True)`): `field_name: str`, `description: str`, `rule_code: str`, `example: str`.
  - `ViewGuide` (`@dataclass(frozen=True)`): `view_name: str`, `summary: str`, `how_it_works: tuple[str, ...]`, `fields: tuple[FieldHelp, ...]`, `try_this: tuple[str, ...]`.
  - `JourneyStep` (`@dataclass(frozen=True)`): `step_number: int`, `title: str`, `target_view: str`, `instruction: str`, `completed: bool`.
  - `QAJourneyProgress` (`@dataclass(frozen=True)`): `steps: tuple[JourneyStep, ...]`, `completed_count: int`, `total_count: int`, `progress_percent: int`, `next_step: JourneyStep | None`.
  - `VIEW_GUIDES: Mapping[str, ViewGuide]` (inmutable `MappingProxyType`, exactamente las 5 claves de `NAV_VIEWS`).
  - `WIDGET_TOOLTIPS: Mapping[str, str]` (inmutable `MappingProxyType`, textos para `help=...` en KPIs y formularios).
  - `get_view_guide(view_name: str) -> ViewGuide`
  - `evaluate_qa_journey(metrics: DashboardMetrics, trades: Sequence[FXForwardTrade]) -> QAJourneyProgress`:
    - Paso 1 (`Dashboard`): `metrics.total_trades >= 1 and metrics.fail_count >= 1`
    - Paso 2 (`Trade Registration`): `any(trade.trade_id != REFERENCE_TRADE_ID for trade in trades)`
    - Paso 3 (`Testing Lab`): `metrics.pass_count >= 1`
    - Paso 4 (`Defect Management`): `metrics.resolved_defects >= 1`
    - Paso 5 (`Reports`): `metrics.invalid_count >= 1`
    - `progress_percent = (completed_count * 100) // total_count` (aritmética entera pura, 0 `float`).
- **Depende de:** biblioteca estándar (`dataclasses`, `types`, `collections.abc`), `fxqa.domain.models` (`FXForwardTrade`), `fxqa.services.execution_service` (`DashboardMetrics`, `REFERENCE_TRADE_ID`), `fxqa.ui.presenters` (`NAV_VIEWS`). **No importa `streamlit`, `json`, `fxqa.repositories` ni `fxqa.domain.cashflow`.**

### 2. Encabezados con `st.popover`, tooltips y panel de recorrido (`src/fxqa/ui/views.py`)
- **Responsabilidad:** Renderizar `_render_view_header(view_name)` con `st.header(view_name)` y `st.popover("❓ Guía de este módulo")` (pestañas `Cómo funciona`, `Campos y reglas`, `Qué probar aquí`), renderizar `render_qa_journey_panel(container)` cuando `fxqa_guide_mode` está activo, y adjuntar `help=WIDGET_TOOLTIPS[...]` en KPIs y campos.
- **Depende de:** `streamlit`, `fxqa.ui.guide`, `fxqa.ui.presenters`, `fxqa.ui.runtime`.

### 3. Interruptor lateral en `app.py`
- **Responsabilidad:** Renderizar `guide_enabled = st.sidebar.toggle("Modo guía interactiva", value=False, key="fxqa_guide_mode")`, conservar `fxqa_guide_mode` intacto al pulsar Reset (`_clear_ui_widget_state` solo borra prefijos de formularios `defect_`, `def_`, `lab_`, `reg_`, `rep_`) e invocar `render_qa_journey_panel(container)` dentro del error boundary global antes de la vista activa cuando `guide_enabled` sea `True`.

## Data Models

```text
FieldHelp (frozen dataclass · src/fxqa/ui/guide.py)
├── field_name: str
├── description: str
├── rule_code: str
└── example: str

ViewGuide (frozen dataclass · src/fxqa/ui/guide.py)
├── view_name: str
├── summary: str
├── how_it_works: tuple[str, ...]
├── fields: tuple[FieldHelp, ...]
└── try_this: tuple[str, ...]

QAJourneyProgress (frozen dataclass · src/fxqa/ui/guide.py)
├── steps: tuple[JourneyStep, ...]        # exactamente 5 pasos
├── completed_count: int                  # 0..5
├── total_count: int                      # 5
├── progress_percent: int                 # 0..100 (división entera, 0 float)
└── next_step: JourneyStep | None         # primer paso pendiente o None si 5/5

Clave adicional en st.session_state:
└── "fxqa_guide_mode": bool               # default False; preservada tras Reset
```

## Error Handling

| Situación | Detección | Respuesta | Reintento |
|---|---|---|---|
| `view_name` desconocido en `get_view_guide()` | Lookup en `VIEW_GUIDES` | Lanza `KeyError` explícito en unit tests; en runtime `NAV_VIEWS` acota las opciones válidas | Corregir nombre de vista |
| Error de repositorio (`RepositoryCorruptionError`) con `fxqa_guide_mode = True` | Frontera global de `app.py` | `render_qa_journey_panel(container)` corre dentro del mismo `try/except` de `app.py`, mostrando error seguro sin derrumbar Sidebar ni banner | Pulsar Reset (`session_temp`) o reparar JSON (`local`) |

## Testing Strategy

- **Unitarias (`tests/unit/test_ui_guide.py`):** verifica cobertura 1:1 de `VIEW_GUIDES` con `NAV_VIEWS`, integridad no vacía de `fields`/`how_it_works`/`try_this`/`WIDGET_TOOLTIPS`, ausencia de afirmaciones Murex, y pruebas basadas en propiedades (`Property 1`) sobre las `2^5 = 32` combinaciones binarias de hitos QA en `evaluate_qa_journey()`.
- **Arquitectura AST (`tests/unit/test_ui_architecture.py`):** al escanear `src/fxqa/ui/*.py`, verifica automáticamente que `guide.py` no importa `json`, `fxqa.repositories`, `fxqa.domain.cashflow` ni invoca `float(...)`.
- **E2E (`tests/ui/test_app_guide_e2e.py`):** usa `AppTest` para comprobar que: (a) el toggle arranca en `False`, (b) al activarlo en `session_temp` muestra `1/5` y sugiere el Paso 2, (c) completar un trade nuevo, un retest `PASS`, un `INVALID` y cerrar `DEF-0001` lleva el recorrido a `5/5`, (d) pulsar Reset con `fxqa_guide_mode = True` conserva el toggle activado y devuelve el progreso a `1/5`, y (e) las 5 vistas renderizan con popover y tooltips sin regresiones ni tocar `data/`.

## Decisions

### D1. Aislar la guía en un módulo puro `src/fxqa/ui/guide.py` sin `streamlit` ni `float`
- **Contexto:** Mezclar los textos de 5 guías contextuales y el cálculo del checklist dentro de `views.py` o `presenters.py` reduciría la legibilidad y dificultaría pruebas unitarias aisladas.
- **Decisión:** Crear `src/fxqa/ui/guide.py` como módulo puro de datos y lógica de progreso entera (`0..100`), re-exportado en `src/fxqa/ui/__init__.py`.
- **Alternativas descartadas:** (a) Incrustar textos en `views.py`: engorda el archivo y mezcla contenido con layout; (b) guardar textos en un JSON externo: obligaría a I/O de disco y rompería la regla AST que prohíbe `json` en `src/fxqa/ui/`.
- **Consecuencias:** Cobertura `~100 %` instantánea en `guide.py`, latencia $O(1)$ en memoria y 0 dependencias extra.

### D2. `st.popover` + `help=` siempre disponibles y `st.toggle("Modo guía interactiva")` apagado por defecto
- **Contexto:** Un entrevistador primerizo necesita guía paso a paso, mientras un analista recurrente prefiere la pantalla despejada; además, mantener `value=False` por defecto evita alterar las 299 pruebas existentes.
- **Decisión:** Dejar siempre accesibles los tooltips `?` y el botón flotante `st.popover` en cada vista, y ofrecer el recorrido vivo de 5 pasos bajo `st.toggle(..., value=False)` en el Sidebar (preservado en `st.session_state` tras Reset).
- **Alternativas descartadas:** Modal `@st.dialog` automático al cargar (interrumpe el primer vistazo al Dashboard y tiene soporte limitado en `AppTest`).
- **Consecuencias:** UX moderna y no intrusiva con 100 % de compatibilidad hacia atrás.

## Principles Check

| Principio | Cumple | Evidencia o justificación |
|---|---|---|
| **Excelencia operativa** · IaC con etiquetas `Environment`, `Project` y `Owner`; despliegue y rollback limpios | N/A | Sin infraestructura IaaS nueva (`ADR-0001`, `ADR-0006`); despliega automáticamente en Streamlit Cloud al fusionar en `main`. |
| **Excelencia operativa** · cada modo de fallo tiene observabilidad y runbook | ✅ | Error boundary de `app.py` envuelve `render_qa_journey_panel`; CI valida `ruff`, `mypy`, `AppTest` y `kspec trace check`. |
| **Seguridad** · entrada validada, secretos fuera del código y sin HTML inseguro | ✅ | Textos estáticos en `guide.py`, 0 `unsafe_allow_html`, 0 datos reales, 0 afirmaciones de integración con Murex MX.3. |
| **Fiabilidad** · estado consistente ante Reset y errores de repositorio | ✅ | `fxqa_guide_mode` preservada tras Reset y checklist recalculado en vivo desde los servicios; errores capturados por `app.py`. |
| **Eficiencia del rendimiento** · cumple `< 1.0 s` con 500 registros | ✅ | `VIEW_GUIDES` y `WIDGET_TOOLTIPS` son constantes en memoria $O(1)$; `evaluate_qa_journey` solo lee `metrics` y `trades` cuando el toggle está activo; verificado por `test_app_performance.py`. |
| **Optimización de costos** · US\$ 0/mes y 0 dependencias nuevas | ✅ | Solo widgets nativos de Streamlit `1.67.0`; `requirements.txt` intacto (5 paquetes). |
| **Sostenibilidad** · sin recursos ociosos | ✅ | Cálculo en memoria bajo demanda solo al activar el toggle. |
| **Calidad** · cobertura ≥ 80 % y separación limpia de capas | ✅ | `guide.py` 100 % puro, sin `float` ni `streamlit`, verificado por pruebas unitarias, AST y `AppTest`. |

## Requirements Traceability

| Requisito | Componentes que lo cubren | Decisiones |
|---|---|---|
| 1.1 | `src/fxqa/ui/guide.py` (`VIEW_GUIDES`, `get_view_guide`) | D1 |
| 1.2 | `src/fxqa/ui/views.py` (`_render_view_header` con `st.popover` y `st.tabs`) | D2 |
| 1.3 | `src/fxqa/ui/guide.py` (`WIDGET_TOOLTIPS`), `src/fxqa/ui/views.py` (`help=...`) | D1, D2 |
| 1.4 | `src/fxqa/ui/guide.py`, `src/fxqa/ui/views.py` | D1 |
| 2.1 | `app.py` (`st.sidebar.toggle("Modo guía interactiva")`) | D2 |
| 2.2 | `src/fxqa/ui/guide.py` (`evaluate_qa_journey`), `src/fxqa/ui/views.py` (`render_qa_journey_panel`), `app.py` | D1, D2 |
| 2.3 | `src/fxqa/ui/guide.py` (`evaluate_qa_journey`), `src/fxqa/ui/views.py`, `app.py` | D1, D2 |
| 2.4 | `app.py` (`_clear_ui_widget_state` preserva `fxqa_guide_mode`) | D2 |
| 2.5 | `src/fxqa/ui/guide.py`, `src/fxqa/ui/views.py` (`render_qa_journey_panel`) | D1 |
| 3.1 | `src/fxqa/ui/guide.py`, `tests/unit/test_ui_architecture.py` | D1, ADR 0002 |
| 3.2 | `src/fxqa/ui/guide.py`, `tests/unit/test_ui_architecture.py` | D1, ADR 0003 |
| 3.3 | `tests/unit/test_ui_guide.py`, `tests/ui/test_app_guide_e2e.py`, `tests/ui/test_app_performance.py` | D1, D2 |
| NFR-1 | `requirements.txt`, `src/fxqa/ui/views.py` | D2, ADR 0001 |
| NFR-2 | `src/fxqa/ui/guide.py`, `tests/ui/test_app_performance.py` | D1 |
| NFR-3 | `src/fxqa/ui/guide.py`, `docs/architecture/diagrams.py`, `docs/traceability.md` | D1 |

## Correctness Properties

### Property 1: Invariante de progreso entero del recorrido QA (`0..5` → `0..100`)
*For any* combinación de `DashboardMetrics` y lista de `FXForwardTrade`, `evaluate_qa_journey()` devuelve exactamente 5 pasos, `0 <= completed_count <= 5`, `progress_percent == (completed_count * 100) // 5` como `int` (nunca `float`), y `next_step is None` si y solo si `completed_count == 5`.
_Validates: Requirements 2.2, 2.3, 2.5, 3.2_
