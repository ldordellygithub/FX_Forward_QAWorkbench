# Requirements Document

## Introduction

Esta especificación cubre la **Fase 2 (P0)** de **FX Forward QA Workbench**: la capa de servicios de aplicación (`src/fxqa/services/`) compuesta por `ValidationService`, `ExecutionService` y `DefectService` (junto con el cálculo de métricas ejecutivas del QA Dashboard y la carga/reinicio del escenario sintético de referencia `EUR/USD`). Su propósito es orquestar de extremo a extremo el registro validado de operaciones FX Forward, la ejecución y retest inmutable de validaciones de cashflow en `Decimal` (cero `float`), la apertura deduplicada y ciclo de vida trazable de defectos (`OPEN → IN_PROGRESS → RESOLVED`) y la verificación automatizada de los **12 escenarios clave de QA**, manteniendo la capa de aplicación completamente desacoplada de Streamlit y de la implementación concreta `JsonRepository` mediante los puertos de `src/fxqa/domain/ports.py`.

## Requirements

### Requirement 1
**User Story:** As a QA Engineer, I want `ValidationService` to validate contractual rules `BR-01` through `BR-07` and check `trade_id` uniqueness before saving, so that invalid or duplicate FX Forward trades are never persisted.

#### Acceptance Criteria
1. WHEN se solicita registrar una operación FX Forward cuyos parámetros cumplen `BR-01` a `BR-07` y cuyo `trade_id` no existe en el repositorio THEN the system SHALL construir un `FXForwardTrade` inmutable con importes `Decimal` válidos, persistirlo mediante el puerto `TradeRepository` y devolver un resultado exitoso con la operación registrada.
2. IF se intenta registrar una operación cuyo `trade_id` ya existe en el repositorio (`BR-01`) THEN the system SHALL rechazar el registro devolviendo estado `INVALID` con `rule_code = "BR-01"` y una explicación clara sin sobrescribir ni alterar el trade existente.
3. IF los datos de entrada (ya sean objetos tipados o cadenas de texto/fechas crudas provenientes de UI) incumplen cualquiera de las reglas `BR-01` a `BR-07` o contienen textos numéricos no parseables a `Decimal` finito THEN the system SHALL devolver un resultado estructurado `INVALID` con el `rule_code` correspondiente y su explicación, manteniendo **0 `FXForwardTrade` inválidos persistidos** en el repositorio.
4. IF se suministra un valor `float` o `bool` como `base_notional` o `forward_rate` THEN the system SHALL rechazar la entrada sin convertirla implícitamente desde punto flotante.
5. WHEN se consultan las operaciones registradas a través de `ValidationService` THEN the system SHALL devolver la colección de `FXForwardTrade` existentes o el `FXForwardTrade` individual por `trade_id` delegando exclusivamente en el puerto `TradeRepository`.

### Requirement 2
**User Story:** As a Financial Test Analyst, I want `ExecutionService` to orchestrate cashflow calculations, tolerance comparisons (`BR-08` to `BR-10`), and immutable execution logging, so that every `PASS` and `FAIL` validation produces complete auditable evidence.

#### Acceptance Criteria
1. WHEN se ejecuta una validación de cashflow sobre un `trade_id` existente con `system_generated_quote_amount` y `tolerance` válidos (`BR-08`, `BR-09`) THEN the system SHALL calcular el cashflow esperado mediante `CashflowCalculator` en `Decimal`, evaluar la diferencia absoluta (`BR-10`) y persistir una nueva `ValidationExecution` con ID secuencial (`EXE-0001`, `EXE-0002`, …), timestamp UTC ISO 8601 y snapshot contractual de 5 campos (`base_currency`, `quote_currency`, `side`, `base_notional`, `forward_rate`).
2. WHEN la diferencia absoluta cumple `difference <= tolerance` (por ejemplo, `0.00 <= 0.01` o el borde exacto `0.01 <= 0.01`) THEN the system SHALL registrar la `ValidationExecution` con `status = PASS` y `rule_code = "BR-10"` sin crear defectos nuevos ni modificar `status`, montos, `severity`, `priority` ni `description` de defectos activos (limitándose al vínculo auditable de retest de `Req 4.3`).
3. WHEN la diferencia absoluta supera la tolerancia (`difference > tolerance`, incluido el escenario de referencia `EUR/USD`: `100000.00 @ 1.1000` → esperado `110000.00` vs simulado `111000.00`, diferencia `1000.00 > 0.01`) THEN the system SHALL registrar la `ValidationExecution` con `status = FAIL` y `rule_code = "AMOUNT_MISMATCH"`, y coordinar automáticamente con `DefectService` la creación o actualización del defecto asociado.
4. WHEN no se especifica `tolerance` al solicitar una validación de cashflow THEN the system SHALL aplicar por defecto `DEFAULT_TOLERANCE` (`Decimal("0.01")`).
5. WHEN se ejecuta un retest sobre un `trade_id` previamente evaluado THEN the system SHALL agregar un nuevo registro `ValidationExecution` en `ExecutionRepository` conservando intactas todas las ejecuciones históricas previas (invariante *append-only*).

### Requirement 3
**User Story:** As a QA Auditor, I want `ExecutionService` to handle non-existent trades and invalid Testing Lab inputs consistently, so that laboratory errors are recorded as `INVALID` evidence without corrupting trade records or creating false defects.

#### Acceptance Criteria
1. IF se solicita ejecutar una validación de cashflow para un `trade_id` que no existe en `TradeRepository` THEN the system SHALL lanzar `TradeNotFoundError` explícito sin persistir ningún registro en `ExecutionRepository` ni en `DefectRepository`.
2. IF el `Trade` existe pero `system_generated_quote_amount` es negativo, no finito o no parseable a `Decimal` (`BR-08`), o `tolerance` es negativa, no finita o no parseable (`BR-09`) THEN the system SHALL persistir una `ValidationExecution` con `status = INVALID`, el `rule_code` correspondiente (`"BR-08"` o `"BR-09"`), `expected_quote_amount` calculado para el trade, campos numéricos inválidos o dependientes en `None` y `raw_input` registrado, sin abrir ni vincular ningún defecto.
3. IF el texto `raw_input` capturado en una ejecución supera los **500 caracteres** THEN the system SHALL truncarlo determinísticamente a los primeros **500 caracteres** (junto con `explanation <= 500` caracteres en ejecuciones `INVALID`) para prevenir almacenamiento excesivo en sesiones públicas.
4. WHEN se consultan las ejecuciones históricas (globales o filtradas por `trade_id`) a través de `ExecutionService` THEN the system SHALL devolver todas las ejecuciones (`PASS`, `FAIL` e `INVALID`) en orden cronológico de registro.

### Requirement 4
**User Story:** As a QA Engineer, I want `DefectService` to automatically create and deduplicate defects from `FAIL` executions, so that repeated failures on the same trade and rule do not create duplicate open tickets while post-resolution regressions open a fresh defect.

#### Acceptance Criteria
1. WHEN se procesa una ejecución `FAIL` y no existe ningún `QADefect` en estado `OPEN` ni `IN_PROGRESS` para la combinación `(trade_id, rule_code)` THEN the system SHALL crear y persistir un nuevo `QADefect` con ID secuencial (`DEF-0001`, `DEF-0002`, …), `status = OPEN`, `initial_execution_id = execution_id`, `latest_execution_id = execution_id`, `execution_ids = (execution_id,)` y clasificación automática inicial de `severity` y `priority` según `ADR-0005`.
2. WHEN se procesa una nueva ejecución `FAIL` y ya existe un `QADefect` activo (`OPEN` o `IN_PROGRESS`) para la misma combinación `(trade_id, rule_code)` THEN the system SHALL reutilizar ese defecto sin crear uno duplicado, añadiendo el nuevo `execution_id` al final de `execution_ids`, actualizando `latest_execution_id`, `actual_amount`, `difference` y `updated_at` en UTC.
3. WHEN un `QADefect` activo existe para un `trade_id` y se registra un retest `PASS` sobre ese mismo `trade_id` THEN the system SHALL vincular el `execution_id` del retest `PASS` en `execution_ids` y actualizar `latest_execution_id` del defecto activo para dejar evidencia auditable de la corrección antes de su cierre.
4. WHEN el único `QADefect` previo para la combinación `(trade_id, rule_code)` ya se encuentra en estado `RESOLVED` y ocurre un nuevo `FAIL` posterior THEN the system SHALL crear un **nuevo** `QADefect` en estado `OPEN` con el siguiente `defect_id` secuencial sin reabrir ni modificar el defecto `RESOLVED` anterior.

### Requirement 5
**User Story:** As a QA Lead, I want `DefectService` to enforce the `OPEN → IN_PROGRESS → RESOLVED` lifecycle requiring a verified `PASS` retest before resolution and allowing controlled metadata updates, so that defects cannot be closed without evidence.

#### Acceptance Criteria
1. WHEN se solicita cambiar el estado de un defecto de `OPEN` a `IN_PROGRESS` THEN the system SHALL actualizar `status = IN_PROGRESS` y `updated_at` en UTC y persistir el cambio en `DefectRepository`.
2. WHEN se solicita cambiar el estado de un defecto de `IN_PROGRESS` a `RESOLVED` y existe al menos una `ValidationExecution` con `status = PASS` para ese `trade_id` registrada después del último fallo (`FAIL`) vinculado al defecto THEN the system SHALL actualizar `status = RESOLVED` (vinculando el retest `PASS` en `execution_ids` si aún no figuraba) y persistir el defecto cerrado.
3. IF se intenta pasar un defecto a `RESOLVED` directamente desde `OPEN` (sin pasar por `IN_PROGRESS`), reabrir un defecto ya `RESOLVED`, o pasar de `IN_PROGRESS` a `RESOLVED` sin que exista un retest `PASS` posterior al fallo THEN the system SHALL rechazar la transición lanzando `InvalidDefectTransitionError` sin modificar el defecto en el repositorio.
4. WHEN el analista actualiza `severity` (`CRITICAL`, `HIGH`, `MEDIUM`, `LOW`), `priority` (`HIGH`, `MEDIUM`, `LOW`) o `description` de un defecto existente THEN the system SHALL validar los tipos y persistir la actualización conservando intactos `defect_id`, `trade_id`, `rule_code` y `execution_ids`.
5. IF se intenta actualizar `description` de un defecto con un texto que supere los **500 caracteres** o actualizar un `defect_id` inexistente THEN the system SHALL rechazar la operación lanzando una excepción de dominio (`DefectValidationError` / `DefectNotFoundError`) sin persistir cambios.

### Requirement 6
**User Story:** As a Business Analyst or Technical Interviewer, I want the application service layer to compute executive QA Dashboard metrics and provide deterministic seeding/reset for the `EUR/USD` reference scenario, so that local and public demo sessions display accurate quality indicators and can be reset cleanly.

#### Acceptance Criteria
1. WHEN se solicitan las métricas del QA Dashboard THEN the system SHALL calcular a partir de los repositorios `total_trades`, `total_executions`, `pass_count`, `fail_count`, `invalid_count`, `open_defects`, `in_progress_defects`, `resolved_defects`, `active_defects` y `severity_distribution` (inmutable sobre todos los defectos persistidos con las 4 claves `CRITICAL`, `HIGH`, `MEDIUM`, `LOW`).
2. WHEN existe al menos una ejecución evaluable (`pass_count + fail_count > 0`) THEN the system SHALL calcular `pass_rate = (Decimal(pass_count) / Decimal(pass_count + fail_count)) * Decimal(100)` cuantizado a `Decimal("0.01")` con `ROUND_HALF_UP`, excluyendo `invalid_count` del denominador.
3. IF `pass_count + fail_count == 0` (repositorio vacío o únicamente ejecuciones `INVALID`) THEN the system SHALL devolver `pass_rate = Decimal("0.00")` sin producir `ZeroDivisionError`.
4. WHEN se invoca la carga o el reinicio del escenario de demostración de referencia (`seed` / `reset`) sobre un directorio de datos o sesión THEN the system SHALL dejar registrado de forma determinista e idempotente el escenario `EUR/USD` (`base_notional = 100000.00`, `forward_rate = 1.1000`, `BUY_BASE`, evaluación inicial contra `111000.00` → `FAIL / AMOUNT_MISMATCH` con diferencia `1000.00` y defecto `DEF-0001` abierto).

### Requirement 7
**User Story:** As a QA Architect, I want the 12 key financial QA scenarios automated across unit and integration tests while strictly preserving Clean Architecture dependency rules, so that Phase 2 guarantees ≥ 80 % service coverage and full requirements traceability.

#### Acceptance Criteria
1. THE SYSTEM SHALL implementar `src/fxqa/services/` (`validation_service.py`, `execution_service.py`, `defect_service.py` e `__init__.py`) importando únicamente `fxqa.domain` y la biblioteca estándar de Python, sin importar `streamlit`, `fxqa.repositories` ni `app.py`.
2. WHEN se ejecuta la suite de pruebas de la Fase 2 THEN the system SHALL verificar en verde los **12 escenarios clave de QA**: (1) registro de trade válido `BUY_BASE`/`SELL_BASE`, (2) rechazo `BR-01` duplicado/vacío, (3) rechazo `BR-02`/`BR-03` divisas iguales o no soportadas, (4) rechazo `BR-04`/`BR-05` nominal o tasa `<= 0`, (5) rechazo `BR-06` `settlement_date <= trade_date`, (6) rechazo `BR-07` dirección inválida, (7) validación `PASS` dentro de tolerancia `<= 0.01`, (8) validación `FAIL / AMOUNT_MISMATCH` en escenario `EUR/USD` con apertura automática de defecto, (9) deduplicación de defecto activo ante segundo `FAIL` del mismo `(trade_id, rule_code)`, (10) registro de evidencia `INVALID` en Testing Lab (`BR-08`/`BR-09`) sin crear defecto, (11) retest `PASS` con historial `append-only` intacto y cierre `OPEN → IN_PROGRESS → RESOLVED`, y (12) apertura de nuevo defecto `OPEN` ante nuevo `FAIL` posterior a un defecto `RESOLVED`.
3. WHEN se ejecutan las pruebas de integración de los servicios contra `JsonRepository` THEN the system SHALL operar exclusivamente sobre directorios temporales `tmp_path` de Pytest sin crear ni modificar `data/`.
4. WHEN se ejecuta `kspec trace check` al cierre de la spec THEN the system SHALL comprobar que todas las pruebas nuevas están etiquetadas con `@pytest.mark.req("fase-2-servicios-de-aplicacion:<id>")` y que `docs/traceability.md` está sincronizada con **0 pruebas huérfanas** y **100 %** de los criterios cubiertos.

## Non-Functional Requirements

1. THE SYSTEM SHALL alcanzar una cobertura de pruebas automatizadas **≥ 80 %** en `src/fxqa/services/` (y mantener ≥ 80 % global en `src/fxqa/domain/` y `src/fxqa/services/`) medida con `pytest-cov`.
2. THE SYSTEM SHALL completar el flujo completo de orquestación en memoria y sobre `JsonRepository` local (registro de trade, cálculo y registro de ejecución, gestión de defecto y cálculo de métricas de dashboard) en menos de **100 ms** en pruebas locales cronometradas.
3. THE SYSTEM SHALL mantener `src/fxqa/` con `mypy src/fxqa`, `ruff check src tests` y `ruff format --check src tests` sin errores, verificando mediante análisis AST en pruebas que ningún módulo de `src/fxqa/services/` importa `streamlit`, `fxqa.repositories` ni `app.py`.
4. THE SYSTEM SHALL validar defensivamente todas las entradas en el borde de `src/fxqa/services/` (rechazo de `float`/`bool`/`NaN`/`Infinity`, tope de **64 caracteres** en `trade_id`, tope de **500 caracteres** en `raw_input` y `description`, y tope de **500 registros** por entidad), utilizando exclusivamente datos sintéticos sin secretos ni PII.

## Out of Scope

- Interfaz gráfica en Streamlit (`app.py`, vistas `Dashboard`, `Trade Registration`, `Testing Lab`, `Defect Management`, `Reports`, gestión de `st.session_state`, pruebas con `streamlit.testing.v1.AppTest` y despliegue en Streamlit Community Cloud): pertenecen a **Fase 3 (P0)**.
- Exportación de resultados a archivos CSV con neutralización anti-CSV injection, filtros avanzados de UI y landing estática en GitHub Pages (`*.github.io`): pertenecen a **Fase 4 (P1)** si el tiempo lo permite tras cerrar P0.
- Edición *in-place* de operaciones `Trade` ya persistidas (los trades registrados son inmutables según `ADR-0005`).
- Valoración de mercado (MTM), curvas de descuento, forward points, IRS, opciones, calendarios bancarios, day-count conventions, intereses, API REST, base de datos relacional, autenticación o integración con Murex MX.3 (**P2**).

## Clarifications

- 2026-11-29: ¿Quién usa esta funcionalidad y en qué momento? → Confirmado: la suite automatizada Pytest y, en Fase 3, la interfaz Streamlit (`app.py`) al registrar trades, ejecutar validaciones/retests, gestionar defectos, calcular las métricas ejecutivas del QA Dashboard (`total_trades`, `pass_count`, `fail_count`, `invalid_count`, `pass_rate`, `open_defects`, `severity_distribution`) y cargar/reiniciar el escenario de referencia `EUR/USD`.
- 2026-11-29: ¿Qué problema le resuelve y qué hace hoy sin ella? → Confirmado: actúa como coordinador/orquestador de casos de uso entre el dominio puro (`fxqa.domain`) y los puertos de persistencia (`ports.py`), evitando mezclar lógica de negocio o coordinación de IDs/estados dentro de la interfaz Streamlit (`app.py`).
- 2026-11-29: ¿Cuál es el beneficio más importante para esa persona? → Confirmado: garantizar trazabilidad e integridad de extremo a extremo en una capa de aplicación libre de UI (0 `Trade` inválidos en `trades.json`, historial `append-only` en retests, 0 defectos abiertos duplicados por `(trade_id, rule_code)` y apertura de nuevo defecto `OPEN` si reaparece un fallo tras `RESOLVED`).
- 2026-11-29: ¿Cómo sabremos que funciona: qué señal medible esperamos ver? → Confirmado: cobertura ≥ 80 % en `src/fxqa/services/`, los 12 escenarios clave de QA automatizados y en verde, reproducción exacta del escenario `EUR/USD` (fallo `USD 1000.00` → defecto `DEF-0001` → retest `PASS` → cierre `RESOLVED`), aislamiento arquitectónico de imports en `services/` y `kspec trace check` al 100 %.
- 2026-11-29: ¿Qué debe pasar cuando falla o cuando los datos son incorrectos? → Confirmado: `ValidationService` devuelve resultado estructurado `INVALID` sin persistir ante `BR-01`..`BR-07` o duplicados; `ExecutionService` lanza error sin escribir si el `trade_id` no existe y registra evidencia `INVALID` en `executions.json` (sin abrir defecto) si fallan `BR-08`/`BR-09` o el parseo; `DefectService` bloquea transiciones ilegales o cierres sin retest `PASS`; y se impone el tope de 500 caracteres para `raw_input` y `description`.
