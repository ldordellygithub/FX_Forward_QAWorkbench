# Implementation Plan

- [x] 1. Extensiones retrocompatibles del dominio, puertos y `JsonRepository`
  - Incorporar excepciones de aplicación/dominio, metadatos opcionales en `QADefect`, constantes de longitud, puerto segregado `ResettableRepository` y soporte retrocompatible en `JsonRepository` sin romper ninguna prueba de Fase 1.
  - _Requirements: 3.1, 4.1, 4.2, 5.3, 5.4, 5.5, 6.4, 7.3, NFR-3, NFR-4_
  - [x] 1.1 Extender `src/fxqa/domain/` (`models.py`, `rules.py`, `ports.py`, `__init__.py`) con `TradeNotFoundError`, `DefectNotFoundError`, `InvalidDefectTransitionError`, `DefectValidationError`, campos opcionales de `QADefect` (`description = ""`, `created_at = None`, `updated_at = None`, `__post_init__` y `@property difference` cuantizado a `0.01`), constantes `MAX_RAW_INPUT_LENGTH = 500` / `MAX_DESCRIPTION_LENGTH = 500` y protocolo `ResettableRepository`
    - _Requirements: 3.1, 4.1, 5.3, 5.4, 5.5, 6.4, NFR-3, NFR-4_
  - [x] 1.2 Actualizar `src/fxqa/repositories/json_repository.py` con serialización/deserialización retrocompatible de los nuevos campos de `QADefect` (traduciendo `DefectValidationError` a `RepositoryCorruptionError`) e implementar `clear_all()` atómico por archivo individual (`R-1`), con pruebas de integración en `tmp_path` (`@pytest.mark.req`)
    - _Requirements: 4.1, 4.2, 5.4, 5.5, 6.4, 7.3, NFR-3, NFR-4_

- [x] 2. Implementar `ValidationService` y su suite de pruebas unitarias
  - Orquestar validación contractual `BR-01`..`BR-07`, cuantización `base_notional` (`0.01`, `> 0`), preservación exacta de `forward_rate`, parseo crudo libre de `float` y control de unicidad `BR-01` con 0 trades inválidos persistidos.
  - _Requirements: 1.1, 1.2, 1.3, 1.4, 1.5, 7.1, NFR-1, NFR-3, NFR-4_
  - [x] 2.1 Crear `src/fxqa/services/__init__.py` (base) y `src/fxqa/services/validation_service.py` implementando `TradeRegistrationResult` y `ValidationService` (`register_trade`, `register_trade_from_raw` en orden determinista `BR-01`..`BR-07` → unicidad, `list_trades`, `get_trade`)
    - _Requirements: 1.1, 1.2, 1.3, 1.4, 1.5, 7.1, NFR-3, NFR-4_
  - [x] 2.2 Crear `tests/unit/test_validation_service.py` con repositorio en memoria puro y etiquetas `@pytest.mark.req` cubriendo `BUY_BASE`/`SELL_BASE`, parseo crudo, cuantización `0.001 -> 0.00` (`BR-04`), rechazo `float`/`bool`, precedencia `BR-01`..`BR-07`, duplicado `BR-01` y consultas
    - _Requirements: 1.1, 1.2, 1.3, 1.4, 1.5, NFR-1, NFR-4_
  - [x] 2.3 Añadir prueba basada en propiedades determinista en `tests/unit/test_validation_service.py` validando que ninguna entrada inválida o duplicada modifica `list_trades()` (`@pytest.mark.req`)
    - _Property: 1_
    - _Requirements: 1.2, 1.3, 1.4, NFR-1_

- [x] 3. Implementar `DefectService` y su suite de pruebas unitarias
  - Orquestar apertura automática con clasificación `ADR-0005`, deduplicación de defectos activos, vínculo no destructivo de retest `PASS`, ciclo de vida `OPEN → IN_PROGRESS → RESOLVED` (*fail-closed*) y edición validada de metadatos.
  - _Requirements: 4.1, 4.2, 4.3, 4.4, 5.1, 5.2, 5.3, 5.4, 5.5, 7.1, NFR-1, NFR-3, NFR-4_
  - [x] 3.1 Crear `src/fxqa/services/defect_service.py` implementando `DefectService` (reloj UTC inyectable, `record_failed_execution`, `link_pass_retest`, `transition_status`, `update_defect_details` con tope `description <= 500`, `list_defects`, `get_defect`)
    - _Requirements: 4.1, 4.2, 4.3, 4.4, 5.1, 5.2, 5.3, 5.4, 5.5, 7.1, NFR-3, NFR-4_
  - [x] 3.2 Crear `tests/unit/test_defect_service.py` con etiquetas `@pytest.mark.req` cubriendo apertura automática, deduplicación en `OPEN`/`IN_PROGRESS` (preservando `severity`/`priority`/`description`/`created_at`), `link_pass_retest` sin mutar estado/montos, nuevo defecto `OPEN` tras `RESOLVED`, matriz de transiciones (incluyendo `FAIL → PASS → FAIL` y *fail-closed*), guardas `InvalidExecutionError` y edición con límite 500
    - _Requirements: 4.1, 4.2, 4.3, 4.4, 5.1, 5.2, 5.3, 5.4, 5.5, NFR-1, NFR-4_
  - [x] 3.3 Añadir pruebas basadas en propiedades deterministas en `tests/unit/test_defect_service.py` validando unicidad de defecto activo + aislamiento post-`RESOLVED` y máquina de estados estricta (`@pytest.mark.req`)
    - _Property: 3, 4_
    - _Requirements: 4.1, 4.2, 4.4, 5.1, 5.2, 5.3, NFR-1_

- [x] 4. Implementar `ExecutionService`, `DashboardMetrics`, `seed_reference_scenario` y pruebas unitarias
  - Orquestar ejecuciones y retests inmutables (`PASS` con `BR-10`, `FAIL / AMOUNT_MISMATCH`, `INVALID` con `raw_input <= 500`), métricas agregadas en `Decimal` y *seed/reset* determinista del escenario `EUR/USD`.
  - _Requirements: 2.1, 2.2, 2.3, 2.4, 2.5, 3.1, 3.2, 3.3, 3.4, 6.1, 6.2, 6.3, 6.4, 7.1, NFR-1, NFR-2, NFR-3, NFR-4_
  - [x] 4.1 Crear `src/fxqa/services/execution_service.py` y completar `src/fxqa/services/__init__.py` (`ExecutionRunResult`, `DashboardMetrics` con `MappingProxyType`, `DemoSeedResult`, constantes `REFERENCE_*`, `ExecutionService` con `run_validation`, `list_executions`, `get_execution`, `get_dashboard_metrics` y `seed_reference_scenario`)
    - _Requirements: 2.1, 2.2, 2.3, 2.4, 2.5, 3.1, 3.2, 3.3, 3.4, 6.1, 6.2, 6.3, 6.4, 7.1, NFR-3, NFR-4_
  - [x] 4.2 Crear `tests/unit/test_execution_service.py` con etiquetas `@pytest.mark.req` cubriendo `PASS` (`0.01 <= 0.01`, `DEFAULT_TOLERANCE`, `BR-10`), `FAIL / AMOUNT_MISMATCH` (`EUR/USD`), `TradeNotFoundError`, `INVALID` (`BR-08`/`BR-09`, `raw_input` auto y truncado `<= 500`), retests *append-only*, `DashboardMetrics` (`0/0 -> 0.00`, exclusión de `INVALID`, `severity_distribution` tras `RESOLVED`), `seed_reference_scenario` idempotente/`reset=True`/`TypeError` y latencia `< 100 ms` en memoria
    - _Requirements: 2.1, 2.2, 2.3, 2.4, 2.5, 3.1, 3.2, 3.3, 3.4, 6.1, 6.2, 6.3, 6.4, NFR-1, NFR-2, NFR-4_
  - [x] 4.3 Añadir pruebas basadas en propiedades deterministas en `tests/unit/test_execution_service.py` validando historial *append-only* e invariante de `pass_rate` (`@pytest.mark.req`)
    - _Property: 2, 5_
    - _Requirements: 2.1, 2.5, 3.2, 3.4, 6.1, 6.2, 6.3, NFR-1_

- [x] 5. Checkpoint: ejecutar pruebas unitarias de dominio y servicios, `ruff` y `mypy` y confirmar que todas pasan sin regresiones de Fase 1

- [x] 6. Integración E2E de los 12 escenarios clave QA, benchmark `NFR-2` y verificación AST de separación de capas
  - Verificar la arquitectura de `src/fxqa/services/` mediante AST y ejecutar los 12 escenarios clave de QA de punta a punta contra `JsonRepository` real sobre `tmp_path` sin tocar `data/`.
  - _Requirements: 7.1, 7.2, 7.3, NFR-1, NFR-2, NFR-3, NFR-4_
  - [x] 6.1 Crear `tests/unit/test_services_architecture.py` verificando vía AST que ningún módulo de `src/fxqa/services/` importa `streamlit`, `fxqa.repositories`, `json`, `os`, `pathlib`, `tempfile` ni `app`, y validando la API pública `__all__` (`@pytest.mark.req`)
    - _Requirements: 7.1, NFR-1, NFR-3_
  - [x] 6.2 Crear `tests/integration/test_services_integration.py` contra `JsonRepository` real sobre `tmp_path` (0 mocks, snapshot protector de `data/`) automatizando los **12 escenarios clave de QA**, `seed_reference_scenario(reset=True)` y benchmark de latencia `NFR-2` (mediana de 5 corridas `< 100 ms` local, `< 500 ms` en CI) (`@pytest.mark.req`)
    - _Requirements: 7.2, 7.3, NFR-1, NFR-2, NFR-4_

- [x] 7. Sincronizar diagramas de arquitectura (`Architecture Views`), steering y matriz de trazabilidad
  - Actualizar Vistas 4, 5 y 6 en `docs/architecture/`, alinear `.kiro/steering/tech.md` L77 y regenerar `docs/traceability.md`.
  - _Requirements: 3.1, 6.4, 7.1, 7.4, NFR-3_
  - [x] 7.1 Actualizar `docs/architecture/diagrams.py` (Vistas 4, 5 y 6), regenerar `.drawio` y exportar `svg/` dejando `kspec diagrams check` en verde, y sincronizar `.kiro/steering/tech.md` L77 y `.claude/rules/kiro-steering-tech.md` (`TradeNotFoundError`) dejando `kspec steering check` en verde
    - _Requirements: 3.1, 6.4, 7.1, NFR-3_
  - [x] 7.2 Regenerar `docs/traceability.md` con `kspec trace` y confirmar 100 % de cobertura y 0 pruebas huérfanas con `kspec trace check`
    - _Requirements: 7.4, NFR-3_

- [ ]* 8. Pruebas extra de carga con 500 ejecuciones/defectos sobre `DashboardMetrics` y múltiples ciclos de retest consecutivos
  - _Requirements: 6.1, NFR-2_

- [x] 9. Checkpoint final: ejecutar suite completa (`pytest --cov=src/fxqa`), `ruff check`, `ruff format --check`, `mypy src/fxqa`, `kspec lint`, `kspec diagrams check`, `kspec steering check` y `kspec trace check` y confirmar todo en verde

- [x] 10. Endurecer validación en borde de `parse_decimal_input`, `ValidationService` y `explanation` en `ExecutionService`
  - Acotar `len(cleaned) <= 64` y truncar `{raw!r}` en mensajes de `parse_decimal_input` (`src/fxqa/domain/rules.py`), acotar `explanation <= MAX_RAW_INPUT_LENGTH` (500) en ejecuciones `INVALID` (`src/fxqa/services/execution_service.py`), validar en `ValidationService` que `notional_q * forward_rate` sea cuantizable a `0.01` (`BR-05`) unificando precedencia `BR-01`..`BR-07` y descomponiendo `register_trade_from_raw` en helpers cohesivos, con pruebas unitarias etiquetadas (`@pytest.mark.req`).
  - _Requirements: 1.3, 3.2, 3.3, NFR-1, NFR-3, NFR-4_

- [x] 11. Reemplazar `assert` de producción por guardas explícitas y completar idempotencia estricta en `DefectService`
  - Sustituir los 4 `assert` de `src/fxqa/services/execution_service.py` por excepciones de dominio (`InvalidExecutionError`) y comprobar explícitamente `stored.status is ExecutionStatus.PASS`; hacer que `DefectService.record_failed_execution` y `link_pass_retest` retornen sin modificar ni re-escribir cuando `execution.execution_id` ya figura en `execution_ids`, y validar `isinstance(status, DefectStatus)` en `list_defects`, con pruebas unitarias etiquetadas (`@pytest.mark.req`).
  - _Requirements: 2.1, 4.2, 4.3, 5.5, 6.4, NFR-1, NFR-3_

- [x] 12. Cerrar huecos de pruebas AST (`ImportFrom.names`), bordes de servicios y revalidación al deserializar en `JsonRepository`
  - Inspeccionar `node.names` en `ast.ImportFrom` en `tests/unit/test_services_architecture.py` y `tests/unit/test_models_and_ports.py`; añadir pruebas unitarias para `seed_reference_scenario(..., reset=True, resettable_repo=repo)`, fallo simultáneo `BR-08`+`BR-09` y `PASS` sobre defecto ya `RESOLVED`; revalidar `validate_trade` en `JsonRepository._deserialize_trade` y `len(raw_input) <= MAX_RAW_INPUT_LENGTH` en `_deserialize_execution` traduciendo a `RepositoryCorruptionError` con pruebas en `tmp_path`, y regenerar `docs/traceability.md` (`kspec trace check` en verde).
  - _Requirements: 3.2, 3.3, 4.3, 6.4, 7.1, 7.3, 7.4, NFR-1, NFR-3, NFR-4_

## Execution Order
Olas de tareas. Las tareas de una misma ola no dependen entre sí y pueden ejecutarse en paralelo.

| Ola | Tareas | Depende de |
|---|---|---|
| 1 | 1 (1.1, 1.2) | nada |
| 2 | 2 (2.1, 2.2, 2.3), 3 (3.1, 3.2, 3.3) | ola 1 |
| 3 | 4 (4.1, 4.2, 4.3) | ola 2 |
| 4 | 5 | ola 3 |
| 5 | 6 (6.1, 6.2) | ola 4 |
| 6 | 7 (7.1, 7.2), 8* (opcional) | ola 5 |
| 7 | 9 | ola 6 |
| 8 | 10, 11, 12 | ola 7 |
