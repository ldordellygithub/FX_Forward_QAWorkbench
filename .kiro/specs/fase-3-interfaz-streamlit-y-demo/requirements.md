# Requirements Document

## Introduction

Esta especificación cubre la **Fase 3 (P0)**, la última fase obligatoria del MVP de **FX Forward QA Workbench**. Incluye la capa de presentación Streamlit (`app.py` como Presentation Layer y composition root, más helpers opcionales en `src/fxqa/ui/`), con cinco vistas en la navegación lateral: `Dashboard`, `Trade Registration`, `Testing Lab`, `Defect Management` y `Reports`. La aplicación tiene un modo de persistencia dual: `local` sobre `data/` y `session_temp` con un directorio efímero aislado por sesión. En `session_temp` el escenario sintético `EUR/USD` se precarga automáticamente y hay un botón «Restablecer datos de demo». Se muestra un aviso permanente de demo sintética sin conexión con Murex MX.3. La fase también incluye la suite E2E con `streamlit.testing.v1.AppTest`, el `README.md` de entrega y la publicación gratuita en Streamlit Community Cloud conectada a GitHub `main` (`ADR-0006`). Está pensada para QA Engineers y Financial Test Analysts en local, para entrevistadores técnicos y usuarios de la demo pública y para Business Analysts que revisan métricas y evidencias. Toda la lógica financiera sigue delegada en `src/fxqa/services/`, sin ningún `float`.

## Requirements

### Requirement 1
**User Story:** As a QA Engineer or Technical Interviewer, I want the application to choose a safe storage mode and wire the services at startup, so that a public deployment never writes to a shared `data/` directory and every visitor works in an isolated session.

#### Acceptance Criteria
1. WHEN `app.py` arranca sin la variable de entorno `FXQA_STORAGE_MODE` definida THEN the system SHALL operar en modo `session_temp` (seguro por defecto). En ese modo crea por sesión de Streamlit un directorio temporal único con el prefijo `fxqa-session-`, guarda su ruta en `st.session_state` y construye sobre él un `JsonRepository` que se inyecta en `ValidationService`, `DefectService` y `ExecutionService`.
2. WHEN `app.py` arranca con `FXQA_STORAGE_MODE=local` THEN the system SHALL construir el `JsonRepository` sobre el directorio indicado en `FXQA_DATA_DIR` o, si no existe, sobre `data/` relativo a la raíz del proyecto, e inyectarlo en los tres servicios.
3. WHEN dos sesiones de Streamlit independientes (dos visitantes o dos instancias de `AppTest`) operan en modo `session_temp` THEN the system SHALL asignar a cada una un directorio de datos distinto, de modo que trades, ejecuciones y defectos creados en una sesión no aparezcan nunca en la otra.
4. IF `FXQA_STORAGE_MODE` contiene un valor distinto de `local` o `session_temp` THEN the system SHALL operar en modo `session_temp` y mostrar un aviso visible que indique el valor ignorado, sin escribir en `data/`.
5. IF `FXQA_DEFAULT_TOLERANCE` está definida pero no es un `Decimal` finito `>= 0` (por ejemplo `abc`, `-1`, `NaN`) THEN the system SHALL usar la tolerancia por defecto `0.01` (`DEFAULT_TOLERANCE`) y mostrar un aviso visible, sin interrumpir el arranque.
6. WHILE la sesión de Streamlit sigue activa, the system SHALL reutilizar el mismo repositorio y los mismos servicios en cada rerun de la página, sin crear un directorio temporal nuevo por interacción.

### Requirement 2
**User Story:** As a Technical Interviewer, I want the demo to open with the `EUR/USD` reference scenario already loaded and a one-click reset, so that I can explore the full QA cycle immediately and start over cleanly without affecting other visitors.

#### Acceptance Criteria
1. WHEN se inicia una sesión nueva en modo `session_temp` THEN the system SHALL invocar `ExecutionService.seed_reference_scenario(..., reset=False)` una sola vez por sesión. Así el Dashboard muestra desde la primera carga el trade `FX-EURUSD-0001` (`EUR/USD`, `100000.00` @ `1.1000`, `BUY_BASE`), una ejecución `FAIL / AMOUNT_MISMATCH` con diferencia `1000.00` y el defecto `DEF-0001` en estado `OPEN`.
2. WHEN el usuario pulsa «Restablecer datos de demo» en modo `session_temp` THEN the system SHALL invocar `seed_reference_scenario(..., reset=True)` sobre el repositorio de su sesión. Después confirma visualmente el reinicio y deja la sesión exactamente en el estado del criterio 2.1, eliminando los trades, ejecuciones y defectos creados por el usuario en esa sesión.
3. WHILE la aplicación opera en modo `local`, the system SHALL ocultar el botón «Restablecer datos de demo» y no invocar nunca `seed_reference_scenario(..., reset=True)` ni `clear_all()` sobre `data/`.
4. WHEN el usuario pulsa «Cargar escenario de referencia» en modo `local` THEN the system SHALL invocar `seed_reference_scenario(..., reset=False)` de forma idempotente, sin duplicar el trade de referencia, sus ejecuciones ni su defecto si ya existían.
5. WHEN se pulsa el botón de reinicio en una sesión `session_temp` THEN the system SHALL dejar intactos los datos de cualquier otra sesión concurrente.

### Requirement 3
**User Story:** As a Technical Interviewer or Business Analyst, I want a permanent, visible disclaimer and a clean sidebar navigation across five views, so that I always know the data is synthetic and can reach every capability in one click.

#### Acceptance Criteria
1. THE SYSTEM SHALL mostrar en todas las vistas un aviso permanente que indique que los datos son **sintéticos de demostración** y que la aplicación **no está conectada a Murex MX.3 ni a sistemas bancarios**. En modo `session_temp` el aviso añade que la sesión es **efímera**.
2. THE SYSTEM SHALL ofrecer en la barra lateral la navegación entre exactamente cinco vistas, `Dashboard`, `Trade Registration`, `Testing Lab`, `Defect Management` y `Reports`, además de mostrar el modo de persistencia activo (`local` o `session_temp`).
3. WHEN el usuario selecciona cualquiera de las cinco vistas, con datos o con el repositorio vacío THEN the system SHALL renderizar la vista sin excepciones no controladas, con un mensaje informativo cuando no haya registros que mostrar.
4. THE SYSTEM SHALL no afirmar ni insinuar en ningún texto de la interfaz que existe una integración productiva con Murex MX.3 o con sistemas bancarios.

### Requirement 4
**User Story:** As a Business Analyst, I want an executive QA Dashboard, so that I can assess quality status at a glance.

#### Acceptance Criteria
1. WHEN el usuario abre la vista `Dashboard` THEN the system SHALL mostrar las métricas obtenidas exclusivamente de `ExecutionService.get_dashboard_metrics()`: `total_trades`, `total_executions`, `pass_count`, `fail_count`, `invalid_count`, `pass_rate`, `open_defects`, `in_progress_defects`, `resolved_defects` y la distribución de severidad `CRITICAL`/`HIGH`/`MEDIUM`/`LOW`.
2. IF `pass_count + fail_count == 0` THEN the system SHALL mostrar `pass_rate` como `N/A` en lugar de un porcentaje.
3. WHEN existe al menos una ejecución evaluable THEN the system SHALL mostrar `pass_rate` con dos decimales exactos tal como lo devuelve el servicio (por ejemplo `50.00 %`), sin recalcularlo en la interfaz.
4. WHEN el Dashboard muestra las ejecuciones más recientes THEN the system SHALL listar al menos `execution_id`, `trade_id`, `status`, `rule_code` y `difference`, con los importes `Decimal` mostrados como texto exacto (por ejemplo `1000.00`), sin conversión a `float`.

### Requirement 5
**User Story:** As a QA Engineer, I want to register FX Forward trades from text inputs, so that every contractual rule is enforced without precision loss and invalid trades are never stored.

#### Acceptance Criteria
1. THE SYSTEM SHALL capturar `base_notional` y `forward_rate` exclusivamente mediante campos de texto (`st.text_input`), nunca mediante `st.number_input` ni widgets que produzcan `float`, y enviar el texto crudo a `ValidationService.register_trade_from_raw(...)` (`ADR-0003`).
2. WHEN el usuario envía el formulario con datos que cumplen `BR-01` a `BR-07` y un `trade_id` nuevo THEN the system SHALL mostrar un mensaje de éxito con el `trade_id` registrado, y el trade SHALL aparecer en las vistas `Testing Lab` y `Dashboard` (`total_trades` aumenta en 1).
3. IF el servicio devuelve un resultado `INVALID` (por ejemplo `BR-01` duplicado o vacío, `BR-02` monedas iguales, `BR-04` nominal `<= 0`, `BR-05` tasa `<= 0` o no parseable, `BR-06` liquidación `<=` fecha de operación, o `BR-07` dirección inválida) THEN the system SHALL mostrar un mensaje de error accionable con el `rule_code` y la explicación del servicio, conservando los valores introducidos en el formulario para que el usuario pueda corregirlos y sin persistir ningún trade.
4. THE SYSTEM SHALL limitar en la interfaz `trade_id` a 64 caracteres y los campos numéricos a 64 caracteres, en coherencia con las validaciones del servicio.
5. WHEN se muestra un trade registrado THEN the system SHALL presentar `base_notional` y `forward_rate` con su texto `Decimal` exacto (por ejemplo `100000.00` y `1.1000`, sin truncar la tasa a 2 decimales).

### Requirement 6
**User Story:** As a Financial Test Analyst, I want to run cashflow validations and retests against a simulated system amount in the Testing Lab, so that I get `PASS`, `FAIL` or `INVALID` with full evidence and automatic defect handling.

#### Acceptance Criteria
1. WHEN el usuario selecciona un trade registrado, introduce como texto el `system_generated_quote_amount` y la tolerancia (precargada con la tolerancia por defecto vigente) y ejecuta la validación THEN the system SHALL invocar `ExecutionService.run_validation(trade_id, amount_text, tolerance_text, raw_input=...)` y mostrar `execution_id`, `status`, `rule_code`, `expected_quote_amount`, el importe generado, `difference`, `tolerance`, la explicación y las patas recibida y entregada según `BUY_BASE`/`SELL_BASE`.
2. WHEN el resultado es `FAIL / AMOUNT_MISMATCH` THEN the system SHALL indicar si se creó un defecto nuevo o se vinculó la ejecución a un defecto activo existente, mostrando su `defect_id`, `severity` y `priority`.
3. WHEN el resultado es `PASS` y había defectos activos para ese trade THEN the system SHALL indicar los `defect_id` a los que se vinculó el retest, sin cambiar su estado automáticamente.
4. IF el importe o la tolerancia no son parseables, son negativos o no son finitos (`BR-08`/`BR-09`) THEN the system SHALL mostrar el resultado `INVALID` con su `rule_code` y explicación como evidencia registrada, sin crear ni vincular defectos.
5. IF no existe ningún trade registrado en la sesión o en `data/` THEN the system SHALL mostrar en `Testing Lab` un mensaje que dirija al usuario a `Trade Registration` (o al escenario de referencia), sin permitir ejecutar la validación.
6. WHEN el usuario ejecuta un retest sobre el mismo trade THEN the system SHALL añadir una nueva ejecución visible en el historial sin modificar ni ocultar las ejecuciones anteriores.

### Requirement 7
**User Story:** As a QA Lead, I want to manage defect lifecycle and details from the UI, so that defects can only be closed with evidence and my analysis is recorded.

#### Acceptance Criteria
1. WHEN el usuario abre `Defect Management` THEN the system SHALL listar los defectos mediante `DefectService.list_defects(...)`, con filtro opcional por estado (`OPEN`, `IN_PROGRESS`, `RESOLVED`), y mostrar al menos `defect_id`, `trade_id`, `rule_code`, `status`, `severity`, `priority`, `difference` y los `execution_ids` vinculados.
2. WHEN el usuario solicita una transición permitida (`OPEN → IN_PROGRESS`, o `IN_PROGRESS → RESOLVED` con un retest `PASS` posterior al último `FAIL`) THEN the system SHALL invocar `DefectService.transition_status(...)` y mostrar el nuevo estado confirmado.
3. IF el servicio rechaza la transición (`InvalidDefectTransitionError`, por ejemplo al intentar resolver sin retest `PASS` o desde `OPEN`) THEN the system SHALL mostrar un mensaje de error accionable con el motivo del servicio y dejar el defecto sin cambios.
4. WHEN el usuario guarda cambios de `severity`, `priority` o `description` THEN the system SHALL invocar `DefectService.update_defect_details(...)` y mostrar los valores actualizados.
5. IF la `description` supera 500 caracteres o el servicio lanza `DefectValidationError` o `DefectNotFoundError` THEN the system SHALL mostrar un error accionable sin persistir cambios.

### Requirement 8
**User Story:** As a Business Analyst or auditor, I want a Reports view with the full execution and defect history and per-execution evidence, so that I can audit every decision without opening JSON files.

#### Acceptance Criteria
1. WHEN el usuario abre `Reports` THEN the system SHALL mostrar el historial completo de ejecuciones (`PASS`, `FAIL`, `INVALID`) en orden cronológico, con filtros opcionales por `trade_id` y por `status`.
2. WHEN el usuario selecciona una ejecución THEN the system SHALL mostrar su evidencia completa: snapshot del trade, importes esperado y generado, `difference`, `tolerance`, `rule_code`, explicación, `raw_input` (si existe) y timestamp UTC ISO 8601. Los campos numéricos nulos de las ejecuciones `INVALID` se muestran como `—`.
3. WHEN el usuario abre `Reports` THEN the system SHALL mostrar el historial de defectos con filtro opcional por `status`.
4. IF la combinación de filtros no devuelve registros THEN the system SHALL mostrar un mensaje informativo en lugar de una tabla vacía sin contexto.

### Requirement 9
**User Story:** As a QA Engineer, I want storage and unexpected errors surfaced as actionable messages, so that the app never crashes, never exposes internals and never destroys data.

#### Acceptance Criteria
1. IF un archivo JSON del repositorio está corrupto (`RepositoryCorruptionError`) THEN the system SHALL mostrar un mensaje de error accionable que identifique el problema de datos, sin sobrescribir ni borrar el archivo dañado, y la barra lateral y el aviso SHALL seguir visibles.
2. IF se alcanza el tope de 500 registros por entidad (`StorageLimitExceededError`) THEN the system SHALL mostrar un error accionable que indique el límite. En modo `session_temp` el mensaje sugiere usar «Restablecer datos de demo».
3. IF una operación solicita un `trade_id` inexistente (`TradeNotFoundError`) THEN the system SHALL mostrar un error accionable sin persistir ninguna ejecución.
4. IF ocurre una excepción no prevista durante el renderizado de una vista THEN the system SHALL mostrar un mensaje genérico sin traza de pila, rutas internas del sistema de archivos ni datos de configuración, y SHALL registrar el detalle mediante `logging` en el formato `timestamp | level | module | message`.

### Requirement 10
**User Story:** As a QA Architect, I want the presentation layer to stay thin and fully covered by automated UI tests, so that Clean Architecture holds and every user flow is verified on every PR.

#### Acceptance Criteria
1. THE SYSTEM SHALL mantener `app.py` y `src/fxqa/ui/` (si existe) sin cálculo directo de cashflows ni reglas `BR-*` duplicadas y sin lectura ni escritura directa de archivos JSON. Una prueba de análisis AST SHALL verificar que no importan `fxqa.domain.cashflow` ni `json`, que no invocan widgets que producen `float` (`st.number_input`, `st.slider`) y que `fxqa.repositories` solo se importa en el composition root.
2. THE SYSTEM SHALL mantener `src/fxqa/domain/`, `src/fxqa/services/` y `src/fxqa/repositories/` sin importar `streamlit`, `fxqa.ui` ni `app.py`.
3. WHEN se ejecuta la suite `tests/ui/` con `streamlit.testing.v1.AppTest` THEN the system SHALL verificar en verde, como mínimo, los flujos E2E siguientes: (a) navegación por las cinco vistas con el aviso visible en todas; (b) precarga `EUR/USD` en `session_temp`; (c) registro válido y rechazo `INVALID` sin persistencia; (d) validación `FAIL` con defecto, retest `PASS` y ciclo `OPEN → IN_PROGRESS → RESOLVED`; (e) evidencia `INVALID` por tolerancia inválida; (f) reinicio de demo; (g) aislamiento entre dos sesiones; y (h) modo `local` sin botón de reinicio.
4. WHEN se ejecutan las pruebas de UI THEN the system SHALL operar exclusivamente sobre directorios temporales (`tmp_path`, `FXQA_DATA_DIR`, `FXQA_STORAGE_MODE`) sin crear ni modificar `data/` del repositorio.
5. WHEN se ejecuta el job `python-quality` de CI en un PR THEN the system SHALL instalar las dependencias de `requirements.txt` (incluido `streamlit`) para que `tests/ui/` se ejecute en CI, y SHALL aplicar `ruff` y `mypy` también a `app.py`.
6. WHEN se ejecuta `kspec trace check` al cierre de la spec THEN the system SHALL comprobar que las pruebas nuevas llevan `@pytest.mark.req("fase-3-interfaz-streamlit-y-demo:<id>")`, que los criterios no automatizables figuran en `manual-checks.md`, y que `docs/traceability.md` está sincronizada con 0 pruebas huérfanas y 100 % de criterios cubiertos.

### Requirement 11
**User Story:** As a Technical Interviewer or reviewer, I want a clear README and a live public demo URL, so that I can understand, run and try the tool without guidance.

#### Acceptance Criteria
1. THE SYSTEM SHALL incluir un `README.md` con: propósito, aviso explícito de datos sintéticos y de no integración con Murex MX.3, instalación local con `.venv` y `requirements.txt`, ejecución local (`FXQA_STORAGE_MODE=local .venv/bin/streamlit run app.py --server.address 127.0.0.1`), ejecución de pruebas y calidad (`pytest`, `ruff`, `mypy`), las reglas `BR-01` a `BR-10`, la arquitectura por capas con enlace a `docs/architecture/`, las variables de entorno `FXQA_*` con sus valores por defecto y el comportamiento de la demo (precarga, reinicio, sesión efímera aislada).
2. WHEN la aplicación se despliega en Streamlit Community Cloud desde la rama `main` con `app.py` como punto de entrada y sin variables de entorno ni secretos THEN the system SHALL quedar accesible en una URL pública `*.streamlit.app` en modo `session_temp`, con el aviso visible, el escenario `EUR/USD` precargado, el botón de reinicio operativo y aislamiento entre dos navegadores distintos.
3. WHEN la demo pública está operativa THEN the system SHALL enlazar su URL desde `README.md` (`https://fx-forward-qa-workbench.streamlit.app`, o `https://fx-forward-qa-demo.streamlit.app` como plan B si el subdominio principal ya estuviera ocupado en Streamlit Community Cloud).
4. THE SYSTEM SHALL mantener actualizados `docs/architecture/` (con `kspec diagrams check` en verde) y los comandos de `.kiro/steering/tech.md` para reflejar el modo por defecto `session_temp` y el arranque local con `FXQA_STORAGE_MODE=local`.

## Non-Functional Requirements

1. THE SYSTEM SHALL renderizar cualquiera de las cinco vistas en menos de **1 s** con hasta **500 registros sintéticos** por entidad en el repositorio, medido en una prueba cronometrada con `AppTest`.
2. THE SYSTEM SHALL mantener la cobertura de pruebas automatizadas **≥ 80 %** en `src/fxqa/domain/` y `src/fxqa/services/`, y **≥ 80 %** en `src/fxqa/ui/` si se crea, medida con `pytest-cov`, con la suite completa (incluida `tests/ui/`) en verde localmente y en CI.
3. THE SYSTEM SHALL mantener `ruff check`, `ruff format --check` y `mypy` sin errores sobre `src/fxqa`, `tests` y `app.py`.
4. THE SYSTEM SHALL no añadir dependencias nuevas a `requirements.txt` (solo los 5 paquetes acotados vigentes) y operar con coste de infraestructura **US\$ 0/mes**.
5. THE SYSTEM SHALL no introducir ningún `float` en el flujo de importes, tasas, diferencias o tolerancias entre la interfaz y los servicios. Los valores monetarios se transportan como texto o `Decimal` y se muestran como texto `Decimal` exacto.
6. THE SYSTEM SHALL usar exclusivamente datos sintéticos, sin secretos, credenciales, PII ni Streamlit Secrets, y en modo `local` documentar el enlace exclusivo a loopback (`--server.address 127.0.0.1`).

## Out of Scope

- Exportación CSV con neutralización de CSV injection, landing estática en GitHub Pages, filtros avanzados y métricas adicionales del Dashboard (Fase 4 · P1, solo si P0 queda cerrado con margen antes del 2026-11-30 13:00 COT).
- Edición o borrado de trades registrados (los trades son inmutables en el MVP; las correcciones contractuales se hacen registrando un trade nuevo).
- Cambios en las reglas `BR-01`..`BR-10`, en la fórmula `Expected Quote Amount = Base Notional × Forward Rate`, en la clasificación de severidad (`ADR-0005`) o en los contratos públicos de `src/fxqa/services/`, salvo correcciones mínimas imprescindibles justificadas en `design.md`.
- Autenticación, autorización, persistencia compartida multiusuario, API REST, FastAPI, React, bases de datos, contenedores propios o infraestructura cloud productiva (P2).
- Limpieza activa de los directorios temporales `fxqa-session-*` al terminar la sesión (se aceptan el purgado del sistema operativo y el reinicio del contenedor de Streamlit Community Cloud; ver `R-1`/`R-3`).
- Integración con Murex MX.3, feeds de mercado o cualquier sistema bancario.
- Creación del tag `v1.0.0` y la fusión del PR (procesos Git del propietario fuera de los criterios de la spec).

## Clarifications

- 2026-11-29: ¿Quién usa esta funcionalidad y en qué momento? → Confirmado: (a) un QA Engineer o Financial Test Analyst en local, al registrar trades, ejecutar validaciones y gestionar defectos; (b) un entrevistador técnico o usuario final en la demo pública `*.streamlit.app`, durante la evaluación del 2026-11-30; (c) un Business Analyst que revisa el Dashboard y los Reports.
- 2026-11-29: ¿Qué problema le resuelve y qué hace hoy sin ella? → Confirmado: hoy las capacidades de las fases 1 y 2 solo se pueden usar mediante código Python o Pytest. Nadie puede ver ni probar el flujo `EUR/USD` (`FAIL` → defecto → retest `PASS` → `RESOLVED`) sin clonar el repositorio.
- 2026-11-29: ¿Cuál es el beneficio más importante para esa persona? → Confirmado: probar el ciclo QA financiero completo en el navegador en minutos, sin instalar nada, en una sesión aislada con el escenario `EUR/USD` precargado.
- 2026-11-29: ¿Cómo sabremos que funciona? → Confirmado: flujos E2E en verde con `AppTest` (cinco vistas, `EUR/USD` con diferencia `USD 1000.00` → `FAIL`, retest `PASS` → `RESOLVED`, `INVALID`, reinicio); suite de regresión completa en verde con `kspec trace check` al 100 %; renderizado de menos de 1 s con 500 registros; y URL pública operativa con sesiones aisladas (verificación manual).
- 2026-11-29: ¿Qué debe pasar cuando falla o cuando los datos son incorrectos? → Confirmado: la UI muestra mensajes accionables con el código de regla (`BR-0x`) y nunca se cae; no se persiste ningún `Trade` inválido; si el JSON está corrupto, sale `RepositoryCorruptionError` y la UI lo muestra sin sobrescribir el archivo; si se supera el tope de 500 registros, aparece un error claro; nunca entra un `float` en la lógica financiera (`st.text_input` siempre).
- 2026-11-29: D-1 · ¿Qué modo se usa si `FXQA_STORAGE_MODE` no está definida? → `session_temp` (seguro por defecto). Un despliegue público nunca escribe en un `data/` compartido ni necesita Streamlit Secrets; en local se arranca con `FXQA_STORAGE_MODE=local`.
- 2026-11-29: D-2 · ¿Se muestra «Restablecer datos de demo» en modo `local`? → No. Solo aparece en `session_temp`; en `local` solo se ofrece «Cargar escenario de referencia» (`reset=False`, idempotente), para no borrar nunca `data/`.
- 2026-11-29: D-3 · ¿Qué contiene la vista Reports en P0? → El historial completo de ejecuciones y defectos con filtros básicos por `trade_id` y estado, más el detalle de evidencia por ejecución. La descarga CSV queda en la Fase 4 (P1).
- 2026-11-29: D-4 · ¿El despliegue real en Streamlit Community Cloud forma parte del «hecho» de esta spec? → Sí, como verificación manual en `manual-checks.md`. La conexión en share.streamlit.io la hace el propietario paso a paso; el código y el `README.md` van con pruebas automatizadas.
- 2026-11-29: ¿Qué subdominio `*.streamlit.app` usarás al desplegar (Req 11.3)? → Principal: `https://fx-forward-qa-workbench.streamlit.app`; plan B: `https://fx-forward-qa-demo.streamlit.app`.
- 2026-11-29: ¿Confirmas ampliar el riesgo aceptado `R-3` en `.kiro/steering/tech.md` para declarar explícitamente la no purga activa de directorios `/tmp/fxqa-session-*`? → Confirmado.
