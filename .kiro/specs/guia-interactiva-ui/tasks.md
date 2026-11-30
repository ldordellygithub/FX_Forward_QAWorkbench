# Implementation Plan

- [x] 1. Implementar `src/fxqa/ui/guide.py` (catálogo de guías por vista, tooltips nativos y evaluador de recorrido QA) y exportarlo en `src/fxqa/ui/__init__.py`
  - Crear `FieldHelp`, `ViewGuide`, `JourneyStep`, `QAJourneyProgress`, `VIEW_GUIDES` (5 vistas), `WIDGET_TOOLTIPS`, `get_view_guide()` y `evaluate_qa_journey()` sin importar `streamlit`, `json`, `fxqa.repositories` ni usar `float`.
  - _Requirements: 1.1, 1.3, 1.4, 2.2, 2.3, 2.5, 3.1, 3.2, NFR-1, NFR-2, NFR-3_

- [x] 2. Crear pruebas unitarias y basadas en propiedades en `tests/unit/test_ui_guide.py`
  - Verificar cobertura 1:1 con `NAV_VIEWS`, integridad de campos/reglas/tooltips, honestidad sin menciones falsas a Murex MX.3 y la propiedad entera `0..5` → `0..100` sobre todas las combinaciones binarias (`2^5 = 32` estados) de hitos QA (`@pytest.mark.req`).
  - _Property: 1_
  - _Requirements: 1.1, 1.3, 1.4, 2.2, 2.3, 2.5, 3.1, 3.2, 3.3, NFR-3_

- [x] 3. Integrar `st.popover` contextual, tooltips `help=...`, `render_qa_journey_panel()` y `st.sidebar.toggle("Modo guía interactiva")` en `src/fxqa/ui/views.py` y `app.py`
  - Añadir `_render_view_header()` con 3 pestañas (`Cómo funciona`, `Campos y reglas`, `Qué probar aquí`) en las 5 vistas, adjuntar `help=WIDGET_TOOLTIPS[...]` en KPIs y campos, renderizar el panel vivo de 5 pasos cuando `fxqa_guide_mode` está activo dentro del error boundary de `app.py`, y preservar `fxqa_guide_mode` al pulsar Reset.
  - _Requirements: 1.2, 1.3, 1.4, 2.1, 2.2, 2.3, 2.4, 2.5, NFR-1, NFR-2, NFR-3_

- [x] 4. Crear pruebas E2E en `tests/ui/test_app_guide_e2e.py` con `AppTest` y verificar integridad AST/rendimiento
  - Verificar con `@pytest.mark.req` el toggle apagado por defecto, activación mostrando `1/5` y siguiente paso sugerido, avance en vivo hasta `5/5` (trade nuevo + retest `PASS` + `DEF-0001` `RESOLVED` + evidencia `INVALID`), preservación del toggle tras Reset volviendo a `1/5`, renderizado de las 5 vistas con guía y rendimiento `< 1.0 s` sin tocar `data/`.
  - _Requirements: 1.2, 1.3, 1.4, 2.1, 2.2, 2.3, 2.4, 2.5, 3.1, 3.2, 3.3, NFR-1, NFR-2_

- [x] 5. Actualizar `structure.md` y Vista 4 de `docs/architecture/diagrams.py` (añadiendo `guide.py` a `src/fxqa/ui/`) y regenerar diagramas y `docs/traceability.md`
  - Reflejar `src/fxqa/ui/guide.py` en `.kiro/steering/structure.md` (+ `.claude/rules/kiro-steering-structure.md`) y Vista 4 de `docs/architecture/diagrams.py`, exportar SVGs, validar `kspec diagrams check`, `kspec steering check`, `kspec trace` y `kspec trace check`.
  - _Requirements: 3.1, NFR-3_

- [x] 6. Checkpoint final: ejecutar `ruff check/format`, `MYPYPATH=src mypy src/fxqa app.py`, `pytest --cov=src/fxqa --cov-report=term-missing`, `kspec lint guia-interactiva-ui`, `kspec diagrams check`, `kspec steering check` y `kspec trace check` y confirmar todo en verde

## Execution Order
Olas de tareas. Las tareas de una misma ola no dependen entre sí y pueden ejecutarse en paralelo.

| Ola | Tareas | Depende de |
|---|---|---|
| 1 | 1 | nada |
| 2 | 2, 3 | ola 1 |
| 3 | 4, 5 | ola 2 |
| 4 | 6 | ola 3 |
