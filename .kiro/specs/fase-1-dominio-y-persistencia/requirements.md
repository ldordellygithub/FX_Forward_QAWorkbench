# Requirements Document

## Introduction

Esta especificación cubre la **Fase 1 (P0)** de **FX Forward QA Workbench**: el núcleo del dominio financiero puro (`src/fxqa/domain/`), el repositorio atómico en JSON (`src/fxqa/repositories/json_repository.py`) y la configuración mínima de dependencias y pruebas (`requirements.txt`, `pytest.ini`). Su propósito es proveer modelos inmutables, reglas contractuales `BR-01`..`BR-10`, cálculo determinista de cashflows en `Decimal` (sin `float`) y persistencia atómica reutilizable tanto en entorno local (`data/`) como en sesiones aisladas de la demo pública (`session_temp`), con datos 100 % sintéticos y sin integración real con Murex MX.3.

## Requirements

### Requirement 1
**User Story:** As a QA Engineer, I want immutable FX Forward domain models and repository protocols defined purely with Python stdlib, so that financial logic stays decoupled from Streamlit and disk I/O.

#### Acceptance Criteria
1. WHEN se crea un `FXForwardTrade` válido THEN the system SHALL representarlo como dataclass inmutable con `trade_id`, `base_currency`, `quote_currency`, `base_notional` (`Decimal`), `forward_rate` (`Decimal`), `trade_date` (`date`), `settlement_date` (`date`) y `side` (`ForwardSide`).
2. WHEN se construye una `ValidationExecution` THEN the system SHALL registrar `execution_id` (`EXE-NNNN`), `trade_id`, snapshot contractual de 5 campos (`base_currency`, `quote_currency`, `side`, `base_notional`, `forward_rate`), importes, `status`, `rule_code`, `explanation` y `executed_at` en UTC ISO 8601.
3. IF una `ValidationExecution` corresponde a un resultado `INVALID` en Testing Lab por error de parseo o `BR-09` THEN the system SHALL admitir `None` (`Decimal | None`) en `system_generated_quote_amount`, `tolerance` y `difference`, y preservar un campo opcional `raw_input` (`str | None`).
4. WHEN se modela un `QADefect` THEN the system SHALL incluir `defect_id` (`DEF-NNNN`), `trade_id`, `rule_code`, `initial_execution_id`, `latest_execution_id`, lista append-only `execution_ids`, `expected_amount`, `actual_amount`, `severity`, `priority` y `status` (`OPEN`, `IN_PROGRESS`, `RESOLVED`).
5. THE SYSTEM SHALL definir los contratos de persistencia en `src/fxqa/domain/ports.py` mediante `typing.Protocol` sin importar `streamlit`, `json`, `os`, `pathlib` de I/O ni módulos de `services` o `repositories`.

### Requirement 2
**User Story:** As a QA Engineer, I want contractual validation rules `BR-01` through `BR-07` enforced deterministically, so that invalid or incomplete FX Forward trades are rejected before persistence.

#### Acceptance Criteria
1. IF `trade_id` está vacío, solo contiene espacios o supera 64 caracteres (`BR-01`), o `side` no pertenece a `{BUY_BASE, SELL_BASE}` (`BR-07`) THEN the system SHALL devolver un resultado `INVALID` indicando el código de regla (`BR-01` o `BR-07`) y una explicación legible.
2. IF `base_currency` y `quote_currency` son iguales (`BR-02`) o alguna moneda no pertenece al catálogo MVP `{"EUR", "USD", "GBP", "CHF", "CAD"}` (`BR-03`) THEN the system SHALL devolver un resultado `INVALID` indicando `BR-02` o `BR-03` y el motivo.
3. IF `base_notional` es `<= 0` o no finito (`NaN`/`Infinity`) (`BR-04`), o `forward_rate` es `<= 0` o no finito (`BR-05`) THEN the system SHALL devolver un resultado `INVALID` indicando `BR-04` o `BR-05`.
4. IF `settlement_date` es igual o anterior a `trade_date` (`BR-06`) THEN the system SHALL devolver un resultado `INVALID` indicando `BR-06`.
5. WHEN todas las reglas `BR-01` a `BR-07` se cumplen sobre una operación con valores `Decimal` válidos THEN the system SHALL aprobar la validación contractual sin mutar la operación ni convertir ningún monto o tasa a `float`.

### Requirement 3
**User Story:** As a Financial Test Analyst, I want deterministic FX Forward cashflow calculation using `Decimal`, so that expected quote amounts and currency legs are exact and reproducible.

#### Acceptance Criteria
1. WHEN se calcula el cashflow de un `FXForwardTrade` válido THEN the system SHALL calcular `expected_quote_amount = base_notional × forward_rate` usando exclusivamente `decimal.Decimal` y cuantizar el importe resultante a `Decimal("0.01")` con redondeo explícito `ROUND_HALF_UP`.
2. THE SYSTEM SHALL preservar la precisión decimal exacta de `forward_rate` (sin truncar ni cuantizar a 2 decimales) durante el cálculo de `expected_quote_amount` (por ejemplo, `100000.00 × 1.1025 = 110250.00`).
3. WHEN el trade tiene `side = BUY_BASE` THEN the system SHALL retornar `receive_currency = base_currency`, `receive_amount = base_notional`, `pay_currency = quote_currency` y `pay_amount = expected_quote_amount`.
4. WHEN el trade tiene `side = SELL_BASE` THEN the system SHALL retornar `pay_currency = base_currency`, `pay_amount = base_notional`, `receive_currency = quote_currency` y `receive_amount = expected_quote_amount`.
5. IF se intenta invocar el cálculo con un valor `float` o un `Decimal` no finito (`NaN`/`Infinity`) THEN the system SHALL rechazar la operación lanzando una excepción explícita de dominio sin realizar aritmética en punto flotante.

### Requirement 4
**User Story:** As a QA Engineer, I want expected quote amounts compared against simulated system outputs with configurable tolerance, so that amount mismatches and severity classifications are consistent and auditable.

#### Acceptance Criteria
1. IF `tolerance` es negativa (`< 0`) o no finita (`BR-09`), o `system_generated_quote_amount` es negativo (`< 0`) o no finito THEN the system SHALL emitir estado `INVALID` indicando la regla incumplida y una explicación comprensible.
2. WHEN se evalúan `expected_quote_amount` y `system_generated_quote_amount` válidos (`BR-08`) THEN the system SHALL calcular `difference = abs(expected_quote_amount - system_generated_quote_amount)` (`BR-10`) cuantizado a `Decimal("0.01")` con `ROUND_HALF_UP`.
3. WHEN `difference <= tolerance` (incluido el borde exacto `difference == tolerance`, p. ej. `0.01 <= 0.01`) THEN the system SHALL emitir estado `PASS` explicando que la desviación está dentro de la tolerancia configurada.
4. WHEN `difference > tolerance` (incluido el escenario de referencia `EUR/USD`: esperado `110000.00` vs generado `111000.00`, diferencia `1000.00`, tolerancia `0.01`) THEN the system SHALL emitir estado `FAIL` con `rule_code = AMOUNT_MISMATCH` y explicación detallada de la desviación.
5. WHEN una evaluación produce estado `FAIL` THEN the system SHALL clasificar determinísticamente `severity` y `priority` iniciales según `ADR-0005` (`CRITICAL` si desviación `>= 5 %` o `>= 1000.00` → `HIGH`; `HIGH` si `>= 1 %` o `>= 500.00` → `HIGH`; `MEDIUM` si `>= 0.1 %` → `MEDIUM`; `LOW` en el resto → `LOW`).

### Requirement 5
**User Story:** As a QA Engineer, I want trades, executions, and defects persisted atomically in JSON files with exact `Decimal` serialization, so that files are never corrupted partially or lose precision.

#### Acceptance Criteria
1. WHEN `JsonRepository` lee un archivo ausente (`trades.json`, `executions.json` o `defects.json`) THEN the system SHALL devolver una lista vacía `[]` sin fallar y crear el directorio base configurado cuando no exista.
2. IF un archivo JSON existente está corrupto o no cumple la estructura esperada THEN the system SHALL lanzar `RepositoryCorruptionError` explícito sin sobrescribir ni destruir el archivo dañado.
3. WHEN `JsonRepository` guarda una colección THEN the system SHALL serializar todos los `Decimal` como `str` exacto (`"110000.00"`, `"1.1000"`), escribir en un archivo temporal en el mismo directorio, ejecutar `flush()` y `os.fsync()`, y reemplazar el destino con `os.replace()`.
4. IF ocurre un error de E/S durante la escritura antes de `os.replace()` THEN the system SHALL eliminar el archivo temporal residual y mantener intacto el contenido previo del archivo JSON en disco.
5. IF se intenta persistir un `FXForwardTrade` con un `trade_id` ya registrado (`BR-01`) o superar el tope de 500 registros en un archivo JSON THEN the system SHALL rechazar el guardado lanzando `DuplicateTradeError` o `StorageLimitExceededError` sin modificar el archivo.

### Requirement 6
**User Story:** As a QA Auditor, I want executions stored append-only and defects persisted with full execution links, so that retests preserve all historical evidence and sessions remain isolated.

#### Acceptance Criteria
1. WHEN se agrega una nueva `ValidationExecution` en `executions.json` THEN the system SHALL generar el siguiente `execution_id` secuencial (`EXE-0001`, `EXE-0002`, …) si no se suministra y conservar intactas todas las ejecuciones previamente almacenadas.
2. WHEN se consultan ejecuciones filtradas por `trade_id` THEN the system SHALL retornar todas las ejecuciones asociadas (`PASS`, `FAIL` e `INVALID`) en el orden cronológico en que fueron registradas.
3. WHEN se guarda y vuelve a leer un `QADefect` en `defects.json` THEN the system SHALL preservar exactamente `defect_id` (`DEF-0001`, …), la lista completa `execution_ids`, el estado y todos los importes `Decimal` (round-trip sin pérdida de escala).
4. WHEN se crean dos instancias de `JsonRepository` apuntando a directorios distintos (`data/` local vs directorio temporal `session_temp` / `tmp_path`) THEN the system SHALL aislar completamente lectura y escritura entre ambas instancias.

### Requirement 7
**User Story:** As a Developer, I want minimal project dependencies and strict Pytest marker configuration, so that unit and integration tests run reproducibly with full requirements traceability locally and in CI.

#### Acceptance Criteria
1. THE SYSTEM SHALL definir en `requirements.txt` únicamente las dependencias mínimas aprobadas para el MVP (Streamlit, Pytest, `pytest-cov`, `ruff`, `mypy`), sin incluir FastAPI, React, PostgreSQL, Redis, Celery ni librerías de nube.
2. THE SYSTEM SHALL configurar `pytest.ini` con `addopts = --strict-markers` y registrar el marcador `req(ids): criterios EARS que verifica la prueba`.
3. WHEN se ejecutan las pruebas de integración de persistencia THEN the system SHALL utilizar exclusivamente directorios efímeros `tmp_path` de Pytest sin crear ni alterar archivos dentro de `data/`.
4. WHEN se ejecuta `kspec trace check` al concluir la implementación de la spec THEN the system SHALL verificar que todas las pruebas están etiquetadas con `@pytest.mark.req("fase-1-dominio-y-persistencia:<id>")` y que `docs/traceability.md` está al día sin pruebas huérfanas.

## Non-Functional Requirements

1. THE SYSTEM SHALL alcanzar una cobertura de pruebas automatizadas **≥ 80 %** en `src/fxqa/domain/` (y pruebas de integración reales para `src/fxqa/repositories/`) medida con `pytest-cov`.
2. THE SYSTEM SHALL completar la validación contractual y el cálculo de cashflow en menos de **100 ms** y la lectura/escritura atómica de hasta **500 registros** sintéticos en JSON en menos de **50 ms** en pruebas locales cronometradas.
3. THE SYSTEM SHALL mantener todo el código de `src/fxqa/` con tipado estático completo (`mypy src/fxqa` sin errores), formato y lint conformes (`ruff check` y `ruff format --check` sin errores) y con `src/fxqa/domain/` libre de imports de `streamlit`, `json`, `os`, `services` o `repositories`.
4. THE SYSTEM SHALL construir todas las rutas de almacenamiento mediante `pathlib.Path.resolve()` restringidas al directorio base configurado (prevención de path traversal), usando exclusivamente datos sintéticos sin secretos ni PII.

## Out of Scope

- Servicios de aplicación (`ValidationService`, `ExecutionService`, `DefectService`, deduplicación de defectos abiertos y validación de transiciones `OPEN → IN_PROGRESS → RESOLVED` con retest `PASS`): pertenecen a **Fase 2**.
- Interfaz web Streamlit (`app.py`, QA Dashboard, Trade Registration, Testing Lab, Defect Management, modo `session_temp` en `st.session_state`, pruebas `AppTest` y publicación en Streamlit Community Cloud): pertenecen a **Fase 3**.
- Exportación CSV con saneamiento anti-CSV injection, filtros avanzados de dashboard y landing estática en GitHub Pages: pertenecen a **Fase 4 (P1)**.
- Valoración de mercado (MTM), curvas de descuento, forward points, IRS, opciones, calendarios bancarios, day-count conventions, intereses, API REST, autenticación, base de datos externa o integración con Murex MX.3 (**P2**).

## Clarifications

- 2026-11-28: ¿Quién usa esta funcionalidad y en qué momento? → Confirmado: los servicios de aplicación (Fase 2), la suite de pruebas local/CI (Pytest) y, de forma indirecta, el QA Engineer y el Entrevistador técnico al registrar trades, calcular cashflows y persistir/consultar evidencias en local o demo.
- 2026-11-28: ¿Qué problema le resuelve y qué hace hoy sin ella? → Confirmado: establece el núcleo financiero puro (`models.py`, `rules.py`, `cashflow.py`, `ports.py`), el repositorio JSON atómico (`json_repository.py`) y la base de testing (`requirements.txt`, `pytest.ini`) eliminando el riesgo de `float`, trades inválidos en disco y corrupción parcial de JSON.
- 2026-11-28: ¿Cuál es el beneficio más importante para esa persona? → Confirmado: dominio 100 % determinista libre de Streamlit e I/O, precisión `Decimal` exacta (`ROUND_HALF_UP` `0.01` en importes, `forward_rate` exacto), reglas `BR-01`..`BR-10` aisladas y persistencia atómica reutilizable en `local` y `session_temp`.
- 2026-11-28: ¿Cómo sabremos que funciona: qué señal medible esperamos ver? → Confirmado: cobertura ≥ 80 % en dominio y pruebas reales en `tmp_path` para persistencia, escenario de referencia `EUR/USD` (`USD 1000.00` → `FAIL / AMOUNT_MISMATCH`), 0 `Trade` inválidos en `trades.json`, atomicidad verificada ante fallo previo a `os.replace()` y `ruff`/`mypy`/`pytest`/`kspec trace check` en verde.
- 2026-11-28: ¿Qué debe pasar cuando falla o cuando los datos son incorrectos? → Confirmado: `BR-01`..`BR-07` devuelve `INVALID` sin persistir `Trade`; `BR-09` o entrada inválida en Testing Lab devuelve `INVALID` con campos numéricos nulables (`Decimal | None`) y `raw_input` opcional; archivo ausente inicializa `[]`; archivo corrupto lanza `RepositoryCorruptionError` sin sobrescribir; error antes de `os.replace()` limpia temporal y preserva el JSON previo.
