# Requirements Document

## Introduction

Esta especificación rápida (`guia-interactiva-ui`) añade una **Guía Contextual Dinámica + Checklist QA vivo** a las cinco vistas de **FX Forward QA Workbench** (`Dashboard`, `Trade Registration`, `Testing Lab`, `Defect Management`, `Reports`) utilizando exclusivamente componentes nativos de Streamlit `1.67.0` (`st.popover`, `st.tabs`, `st.toggle`, `st.progress` entero y tooltips `help=...`). Su objetivo es que cualquier entrevistador técnico, analista de negocio o nuevo operador comprenda en segundos qué hace cada módulo, qué significa cada campo y qué regla financiera (`BR-01`..`BR-10`) aplica, siguiendo un recorrido guiado que refleja en vivo su progreso real sobre el escenario sintético `EUR/USD`.

## Requirements

### Requirement 1
**User Story:** As a Technical Interviewer or QA Analyst, I want each of the five Streamlit views to provide an on-demand contextual guide popover and native field tooltips, so that I understand every field, financial rule (`BR-01`..`BR-10`) and expected workflow without leaving the screen.

#### Acceptance Criteria
1. THE SYSTEM SHALL proveer una guía contextual estructurada (`ViewGuide`) para cada una de las cinco vistas de `NAV_VIEWS` (`Dashboard`, `Trade Registration`, `Testing Lab`, `Defect Management`, `Reports`) con: resumen del módulo, pasos de funcionamiento (`Cómo funciona`), diccionario de campos con su regla asociada (`Campos y reglas`) y ejercicios sugeridos (`Qué probar aquí`).
2. WHEN el usuario abre cualquiera de las cinco vistas THEN the system SHALL renderizar junto al encabezado un botón flotante `st.popover("❓ Guía de este módulo")` con tres pestañas (`Cómo funciona`, `Campos y reglas`, `Qué probar aquí`), sin obstruir el contenido principal cuando permanece cerrado.
3. THE SYSTEM SHALL adjuntar tooltips nativos (`help=...`) con descripciones claras y accionables en los KPIs del `Dashboard` y en los campos principales de `Trade Registration`, `Testing Lab`, `Defect Management` y `Reports`.
4. THE SYSTEM SHALL mantener todos los textos de ayuda 100 % honestos (datos sintéticos de demostración, sin afirmar ni insinuar integración con Murex MX.3 ni sistemas bancarios) y sin HTML inseguro (`unsafe_allow_html`).

### Requirement 2
**User Story:** As a Technical Interviewer exploring the live demo, I want an interactive sidebar toggle that displays a live 5-step QA journey checklist synchronized with the real session state, so that I can verify the full FX Forward QA lifecycle step by step.

#### Acceptance Criteria
1. THE SYSTEM SHALL ofrecer en la barra lateral un interruptor `st.toggle("Modo guía interactiva", value=False, key="fxqa_guide_mode")` que, al estar desactivado por defecto, mantiene la interfaz limpia y conserva compatibilidad total con los flujos existentes.
2. WHEN el usuario activa «Modo guía interactiva» THEN the system SHALL mostrar un panel de progreso del recorrido QA compuesto por **5 pasos verificables** calculados en vivo desde los servicios: (1) escenario inicial `EUR/USD` con `FAIL`, (2) registro de una operación adicional distinta a `FX-EURUSD-0001`, (3) ejecución de un retest `PASS`, (4) cierre de un defecto en `RESOLVED`, y (5) registro de una evidencia `INVALID` (`BR-08`/`BR-09`), indicando barra de progreso entera (`0..100`), conteo `X/5` y el siguiente paso sugerido.
3. WHEN el usuario completa cualquiera de los 5 hitos en la aplicación (por ejemplo registra un nuevo trade, ejecuta un retest `PASS`, cierra `DEF-0001` o provoca un `INVALID`) THEN the system SHALL actualizar automáticamente a completado el paso correspondiente y avanzar el siguiente paso sugerido en el mismo ciclo de renderizado.
4. WHEN el usuario pulsa «Restablecer datos de demo» en modo `session_temp` con el «Modo guía interactiva» activado THEN the system SHALL conservar activada la preferencia `fxqa_guide_mode` y restablecer el checklist al estado inicial (`1/5` completado por el escenario precargado `EUR/USD`).
5. WHEN los 5 pasos del recorrido QA están completados THEN the system SHALL mostrar un mensaje de confirmación de recorrido completo (`5/5`) con `next_step = None`.

### Requirement 3
**User Story:** As a QA Architect, I want the interactive guide module to remain pure, fast, strictly `float`-free and fully tested with unit and `AppTest` checks, so that Clean Architecture, latency and test coverage hold without regressions.

#### Acceptance Criteria
1. THE SYSTEM SHALL aislar el catálogo de ayuda y la función `evaluate_qa_journey(...)` en `src/fxqa/ui/guide.py` importando únicamente la biblioteca estándar, `fxqa.domain.models` y `fxqa.services.execution_service` (sin importar `streamlit`, `json`, `fxqa.repositories` ni `fxqa.domain.cashflow`).
2. THE SYSTEM SHALL evitar cualquier uso de `float` en `src/fxqa/ui/guide.py` y en el cálculo del progreso (`progress_percent: int` en `0..100` mediante división entera), cumpliendo las pruebas AST de `test_ui_architecture.py`.
3. WHEN se ejecuta la suite automatizada (`pytest --cov=src/fxqa`) THEN the system SHALL pasar todas las pruebas nuevas (unitarias + `AppTest`) y las 299 pruebas existentes sin regresiones, manteniendo `≥ 80 %` de cobertura en `src/fxqa/ui/` y renderizado `< 1.0 s` por vista con 500 registros.

## Non-Functional Requirements

1. THE SYSTEM SHALL operar con **0 dependencias nuevas** en `requirements.txt` (usando exclusivamente widgets nativos de Streamlit `1.67.0`) y coste **US\$ 0/mes**.
2. THE SYSTEM SHALL mantener `< 1.0 s` de renderizado en cualquiera de las cinco vistas con 500 registros por entidad incluso con la guía contextual integrada.
3. THE SYSTEM SHALL mantener `ruff check`, `ruff format --check`, `MYPYPATH=src mypy src/fxqa app.py`, `kspec diagrams check` y `kspec trace check` (100 % de criterios verificados, 0 pruebas huérfanas) en verde.

## Out of Scope

- Tours externos con librerías JS/CSS de terceros (`streamlit-extras`, `intro.js`, HTML/JS inyectado con `unsafe_allow_html=True`).
- Persistencia en disco de la preferencia `fxqa_guide_mode` entre sesiones distintas (vive únicamente en `st.session_state`).
- Cambios en `src/fxqa/domain/`, `src/fxqa/services/` o `src/fxqa/repositories/`.
