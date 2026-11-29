# Implementation Plan

- [x] 1. Configurar dependencias mínimas, Pytest estricto y estructura base de paquetes
  - Crear `requirements.txt`, `pytest.ini` y los archivos `__init__.py` base para `src/fxqa/` y `tests/`.
  - _Requirements: 7.1, 7.2, NFR-3_
  - [x] 1.1 Crear `requirements.txt` con las dependencias mínimas acotadas del MVP (`streamlit>=1.67.0,<2.0.0`, `pytest>=9.2.0,<10.0.0`, `pytest-cov>=7.1.0,<8.0.0`, `ruff>=0.17.1,<0.18.0`, `mypy>=1.13.0,<2.0.0`) y verificar que `.venv` dispone de todas las herramientas de calidad
    - _Requirements: 7.1, NFR-3_
  - [x] 1.2 Crear `pytest.ini` (`testpaths = tests`, `pythonpath = src`, `addopts = --strict-markers`, marcador `req(ids)`) y los paquetes base `src/fxqa/__init__.py`, `src/fxqa/domain/__init__.py`, `src/fxqa/repositories/__init__.py`, `tests/__init__.py`, `tests/unit/__init__.py` y `tests/integration/__init__.py`
    - _Requirements: 7.2, NFR-3_

- [x] 2. Implementar modelos inmutables de dominio, excepciones explícitas y puertos `Protocol`
  - Construir `src/fxqa/domain/models.py` y `src/fxqa/domain/ports.py` usando exclusivamente biblioteca estándar de Python (`100 % stdlib`), junto con sus pruebas unitarias y de frontera arquitectónica.
  - _Requirements: 1.1, 1.2, 1.3, 1.4, 1.5, NFR-1, NFR-3_
  - [x] 2.1 Implementar `src/fxqa/domain/models.py`: enums (`ForwardSide`, `ExecutionStatus`, `DefectSeverity`, `DefectPriority`, `DefectStatus`), dataclasses congelados (`FXForwardTrade`, `CashflowResult`, `ValidationResult`, `ComparisonResult`, `TradeSnapshot`, `ValidationExecution` con `__post_init__()` validando `executed_at` en UTC estricto y campos nulables solo cuando `status == INVALID`, `QADefect` con `execution_ids: tuple[str, ...]`) y la jerarquía `FXQAError` + 7 subclases (`InvalidTradeError`, `InvalidDecimalInputError`, `InvalidExecutionError`, `DuplicateTradeError`, `DuplicateExecutionError`, `RepositoryCorruptionError`, `StorageLimitExceededError`)
    - _Requirements: 1.1, 1.2, 1.3, 1.4, NFR-3_
  - [x] 2.2 Implementar `src/fxqa/domain/ports.py` con los protocolos segregados (`TradeRepository`, `ExecutionRepository`, `DefectRepository`, `FXQARepository`) más el alias público `RepositoryProtocol = FXQARepository`, y re-exportar la API pública en `src/fxqa/domain/__init__.py`
    - _Requirements: 1.5, NFR-3_
  - [x] 2.3 Escribir pruebas unitarias en `tests/unit/test_models_and_ports.py` etiquetadas con `@pytest.mark.req("fase-1-dominio-y-persistencia:...")` cubriendo `1.1`..`1.5`, `NFR-1` y `NFR-3` (inmutabilidad `FrozenInstanceError`, invariantes de `ValidationExecution.__post_init__()` con UTC y nulables en `INVALID` + `raw_input`, `QADefect`, contratos `Protocol`/`RepositoryProtocol` y verificación AST de que `src/fxqa/domain/` no importa `streamlit`, `json`, `os`, `pathlib`, `services` ni `repositories`)
    - _Requirements: 1.1, 1.2, 1.3, 1.4, 1.5, NFR-1, NFR-3_

- [x] 3. Implementar reglas contractuales `BR-01`..`BR-10`, parseo `Decimal` y clasificación de severidad
  - Construir `src/fxqa/domain/rules.py` y su suite unitaria parametrizada y basada en propiedades.
  - _Requirements: 2.1, 2.2, 2.3, 2.4, 2.5, 4.1, 4.2, 4.3, 4.4, 4.5, NFR-1, NFR-3_
  - [x] 3.1 Implementar en `src/fxqa/domain/rules.py` las constantes (`SUPPORTED_CURRENCIES`, `MONETARY_QUANT`, `DEFAULT_TOLERANCE`, `MAX_TRADE_ID_LENGTH`), `require_finite_decimal()`, `parse_decimal_input()`, `quantize_monetary()` (`Decimal("0.01")`, `ROUND_HALF_UP`) y `validate_trade()` evaluando `BR-01`..`BR-07` en orden determinista (incluyendo rechazo de `trade_id` con espacios iniciales/finales y sin mutar `FXForwardTrade`)
    - _Requirements: 2.1, 2.2, 2.3, 2.4, 2.5, NFR-3_
  - [x] 3.2 Implementar `evaluate_cashflow_comparison()` (`BR-08`..`BR-10`, cuantización `0.01` `ROUND_HALF_UP`, catálogo cerrado de `rule_code`: `"OK"`, `"AMOUNT_MISMATCH"`, `"BR-08"`, `"BR-09"`) y `classify_defect_severity()` (tramos de `ADR-0005` y rama segura cuando `expected_quote_amount == Decimal("0.00")` sin división por cero)
    - _Requirements: 4.1, 4.2, 4.3, 4.4, 4.5, NFR-3_
  - [x] 3.3 Escribir pruebas unitarias parametrizadas en `tests/unit/test_rules.py` etiquetadas con `@pytest.mark.req("fase-1-dominio-y-persistencia:...")` cubriendo `2.1`..`2.5`, `4.1`..`4.5` y `NFR-1` (bordes `trade_id` 64 vs 65 y espacios extremos, catálogo MVP de divisas, `0`/`-1`/`NaN`/`Infinity`/`float`/`bool`, `settlement_date <= trade_date`, escenario de referencia `EUR/USD` `110000.00` vs `111000.00` → `FAIL / AMOUNT_MISMATCH` + `CRITICAL`/`HIGH`, borde `difference == tolerance` y todos los tramos de severidad incluido `expected == 0`)
    - _Requirements: 2.1, 2.2, 2.3, 2.4, 2.5, 4.1, 4.2, 4.3, 4.4, 4.5, NFR-1_
  - [x] 3.4 Añadir prueba basada en propiedades (generador determinista con semilla fija en Pytest, sin añadir dependencias fuera de `Req 7.1`) en `tests/unit/test_rules.py` etiquetada con `@pytest.mark.req(...)` verificando simetría de `difference` y frontera exacta `difference <= tolerance` vs `difference > tolerance` tras cuantización
    - _Property: 3_
    - _Requirements: 4.2, 4.3, 4.4_

- [x] 4. Implementar calculadora determinista de cashflow FX Forward (`src/fxqa/domain/cashflow.py`)
  - Calcular `expected_quote_amount` y patas `BUY_BASE`/`SELL_BASE` en `Decimal` puro sin mutar el contrato y verificar mediante pruebas unitarias y basadas en propiedades.
  - _Requirements: 2.5, 3.1, 3.2, 3.3, 3.4, 3.5, NFR-1, NFR-2, NFR-3_
  - [x] 4.1 Implementar `CashflowCalculator.calculate(trade)` y `calculate_cashflow(trade)` en `src/fxqa/domain/cashflow.py`: validar sin mutar `trade`, rechazar `float`/`bool`/`NaN`/`Infinity` con `InvalidDecimalInputError` y contratos inválidos con `InvalidTradeError`, normalizar `notional_q = quantize_monetary(trade.base_notional)`, preservar `forward_rate` exacto, calcular `expected_quote_amount = quantize_monetary(notional_q * trade.forward_rate)` y asignar patas según `ForwardSide`
    - _Requirements: 2.5, 3.1, 3.2, 3.3, 3.4, 3.5, NFR-3_
  - [x] 4.2 Escribir pruebas unitarias en `tests/unit/test_cashflow.py` etiquetadas con `@pytest.mark.req("fase-1-dominio-y-persistencia:...")` cubriendo `2.5`, `3.1`..`3.5`, `NFR-1` y `NFR-2` (`BUY_BASE`/`SELL_BASE`, redondeo `ROUND_HALF_UP` en `.005`, coherencia con nominal sub-centavo `100000.005`, preservación de tasas de 4–6 decimales `1.1025`/`1.102555`, rechazo estricto de `float`/`bool`/`NaN`/`Infinity` y benchmark `< 100 ms`)
    - _Requirements: 2.5, 3.1, 3.2, 3.3, 3.4, 3.5, NFR-1, NFR-2_
  - [x] 4.3 Añadir prueba basada en propiedades (generador determinista en Pytest sin dependencias externas) en `tests/unit/test_cashflow.py` etiquetada con `@pytest.mark.req(...)` verificando determinismo, no mutación de `trade` y exactitud `Decimal` del cálculo `expected_quote_amount`
    - _Property: 1_
    - _Requirements: 2.5, 3.1, 3.2_
  - [x] 4.4 Añadir prueba basada en propiedades (generador determinista en Pytest sin dependencias externas) en `tests/unit/test_cashflow.py` etiquetada con `@pytest.mark.req(...)` verificando la dualidad exacta de patas `(receive_currency, receive_amount)` ↔ `(pay_currency, pay_amount)` entre `BUY_BASE` y `SELL_BASE`
    - _Property: 2_
    - _Requirements: 3.3, 3.4_

- [x] 5. Checkpoint: ejecutar todas las pruebas unitarias del dominio (`pytest tests/unit --cov=src/fxqa/domain --cov-report=term-missing`), `ruff check src/fxqa/domain tests/unit`, `ruff format --check src/fxqa/domain tests/unit` y `mypy src/fxqa/domain` confirmando cobertura ≥ 80 % y 0 errores

- [x] 6. Implementar repositorio JSON atómico (`src/fxqa/repositories/json_repository.py`) y pruebas de integración reales
  - Persistir `trades.json`, `executions.json` y `defects.json` con escritura atómica, serialización `Decimal <-> str`, guarda defensiva, append-only en ejecuciones, upsert en defectos y validación sobre `tmp_path`.
  - _Requirements: 5.1, 5.2, 5.3, 5.4, 5.5, 6.1, 6.2, 6.3, 6.4, 7.3, NFR-1, NFR-2, NFR-3, NFR-4_
  - [x] 6.1 Implementar la base de `JsonRepository(base_dir: Path, max_records_per_file: int = 500)` en `src/fxqa/repositories/json_repository.py`: `_resolve_store_path()` con `Path.resolve()` anti path traversal, `_read_records()` (`[]` ante archivo ausente y `RepositoryCorruptionError` sin sobrescribir ante JSON/esquema/UTC inválido), `_atomic_write_records()` (`NamedTemporaryFile` en `path.parent`, `json.dump`, `flush`, `os.fsync`, `os.replace`, limpieza del `.tmp` en `except`) y `_next_id()` (`EXE-NNNN`, `DEF-NNNN`)
    - _Requirements: 5.1, 5.2, 5.3, 5.4, NFR-3, NFR-4_
  - [x] 6.2 Implementar los métodos de `FXQARepository` (`RepositoryProtocol`) en `JsonRepository`: `save_trade()` con guarda `validate_trade()`, `DuplicateTradeError` y tope 500; `append_execution()` estrictamente append-only con `DuplicateExecutionError`, `trade_snapshot` anidado y `executed_at` escrito en UTC `"Z"` (leído en `"Z"` o `"+00:00"`); `save_defect()` con upsert determinista por `defect_id` (tope 500 solo en inserciones nuevas, nunca en actualizaciones in-place); consultas y filtros `list_*`/`get_*`/`exists_trade_id`
    - _Requirements: 5.3, 5.5, 6.1, 6.2, 6.3, 6.4, NFR-3_
  - [x] 6.3 Escribir pruebas de integración en `tests/integration/test_json_repository.py` sobre `tmp_path` (sin tocar `data/` y con 0 mocks en todos los tests de camino feliz) etiquetadas con `@pytest.mark.req("fase-1-dominio-y-persistencia:...")` cubriendo `5.1`..`5.3`, `5.5`, `6.1`..`6.4`, `7.3`, `NFR-1`, `NFR-2` y `NFR-4` (archivo ausente `[]`, round-trip exacto `Decimal <-> str` e `INVALID` con nulables/`raw_input`, rechazo de `Trade` inválido/`DuplicateTradeError`/`DuplicateExecutionError`/`StorageLimitExceededError` al registro 501, upsert de `QADefect` incluyendo actualización del defecto #500, `RepositoryCorruptionError` sin sobrescribir, aislamiento entre dos `tmp_path`, bloqueo de path traversal y benchmark de 500 registros: `< 50 ms` lectura en local/CI; escritura con `os.fsync()` `< 50 ms` local y `< 500 ms` si `CI=true`)
    - _Requirements: 5.1, 5.2, 5.3, 5.5, 6.1, 6.2, 6.3, 6.4, 7.3, NFR-1, NFR-2, NFR-4_
  - [x] 6.4 Añadir prueba basada en propiedades en `tests/integration/test_json_repository.py` etiquetada con `@pytest.mark.req(...)` verificando round-trip exacto de `Decimal` y upsert determinista de `QADefect` (incluida actualización in-place en el registro #500 sin duplicados)
    - _Property: 4_
    - _Requirements: 5.3, 6.3, 6.4, 7.3_
  - [x] 6.5 Añadir prueba basada en propiedades en `tests/integration/test_json_repository.py` etiquetada con `@pytest.mark.req(...)` verificando monotonicidad append-only de `executions.json`, unicidad de `execution_id` (`DuplicateExecutionError`) y preservación cronológica en UTC
    - _Property: 5_
    - _Requirements: 6.1, 6.2, 7.3_
  - [x] 6.6 Añadir pruebas negativas basadas en propiedades (únicos dos tests con inyección controlada de `OSError` en `JsonRepository`) en `tests/integration/test_json_repository.py` etiquetadas con `@pytest.mark.req(...)` verificando atomicidad ante fallo (a) durante escritura/`os.fsync()` con el `.tmp` abierto y (b) en `os.replace()`: archivo original byte a byte intacto y `0` archivos `.tmp` residuales en `base_dir`
    - _Property: 6_
    - _Requirements: 5.3, 5.4, 7.3_

- [x] 7. Sincronizar vistas de arquitectura y steering declarados en `Architecture Views`
  - Actualizar diagramas y steering para reflejar `JsonRepository -> domain.rules`, el alias `RepositoryProtocol` y la excepción documentada de inyección de fallo negativo para `Req 5.4`, dejando `kspec diagrams check` en verde.
  - _Requirements: 1.5, 5.4, 7.4, NFR-3_
  - [x] 7.1 Actualizar `docs/architecture/diagrams.py` (Vistas 4 y 5: añadir dependencia `JsonRepository -> domain.rules` y etiqueta `RepositoryProtocol`), regenerar `docs/architecture/arquitectura-fx-forward-qa-workbench.drawio` y los SVGs, y confirmar `kspec diagrams check` en verde
    - _Requirements: 1.5, NFR-3_
  - [x] 7.2 Actualizar `.kiro/steering/structure.md` (tabla de dependencias de `fxqa.repositories` → `fxqa.domain`: `models`, `rules`, `ports.py`) y `.kiro/steering/tech.md` (aclarar los 2 tests negativos de inyección de fallo de `Req 5.4` manteniendo 0 mocks en camino feliz), y generar la matriz inicial de trazabilidad con `kspec trace` verificando `kspec trace check`
    - _Requirements: 1.5, 5.4, 7.4, NFR-3_

- [ ]* 8. Añadir pruebas extra de estrés de precisión y bordes Unicode en dominio y persistencia
  - Probar combinaciones exhaustivas de pares del catálogo MVP con tasas de 6+ decimales y 500 registros con texto Unicode en `explanation` y `raw_input` en `tests/unit/test_cashflow.py` y `tests/integration/test_json_repository.py`.
  - _Requirements: 3.2, 5.3, NFR-2_

- [x] 9. Checkpoint: ejecutar todas las pruebas (`.venv/bin/pytest --cov=src/fxqa --cov-report=term-missing`), `ruff check`, `ruff format --check`, `mypy src/fxqa`, `kspec diagrams check`, `kspec lint fase-1-dominio-y-persistencia`, regenerar la matriz (`kspec trace`) y confirmar `kspec trace check` en verde sin tocar `data/`

- [x] 10. Proteger `quantize_monetary()` y `evaluate_cashflow_comparison()` frente a `Decimal` extremos (`>= 1e26`)
  - Capturar `decimal.InvalidOperation` en `quantize_monetary()` lanzando `InvalidDecimalInputError` y manejarlo dentro de `evaluate_cashflow_comparison()` devolviendo `INVALID` (`BR-08`/`BR-09`), con pruebas parametrizadas en `tests/unit/test_rules.py` etiquetadas con `@pytest.mark.req`.
  - _Requirements: 4.1, 4.2, NFR-1_

- [x] 11. Validar `Decimal` finitos en los serializadores de `JsonRepository` (`_serialize_execution` y `_serialize_defect`)
  - Introducir `_format_decimal_str(value, field_name)` respaldado por `require_finite_decimal()` en `src/fxqa/repositories/json_repository.py` para impedir persistir `float`/`NaN`/`Infinity` en `executions.json` o `defects.json`, y añadir prueba de integración en `tests/integration/test_json_repository.py` etiquetada con `@pytest.mark.req`.
  - _Requirements: 5.3, 6.1, 6.3, 7.3_

- [x] 12. Endurecer aserciones de aislamiento en pruebas (`data/`, dotfiles `.tmp` y AST completo de `domain/`)
  - Reemplazar `assert not (REPO_ROOT / "data").exists()` por comparación de snapshot antes/después de `data/`, verificar `[p.name for p in tmp_path.iterdir()] == [target.name]` en `Property 6` (`tests/integration/test_json_repository.py`) y ampliar el AST de `tests/unit/test_models_and_ports.py` a `alias.name.split(".")` y los 5 módulos de `src/fxqa/domain/`.
  - _Requirements: 5.4, 7.3, NFR-3_

## Execution Order
Olas de tareas. Las tareas de una misma ola no dependen entre sí y pueden hacerse en paralelo.

| Ola | Tareas | Depende de |
|---|---|---|
| 1 | 1 | nada |
| 2 | 2 | ola 1 |
| 3 | 3 | ola 2 |
| 4 | 4 | ola 3 |
| 5 | 5 | ola 4 |
| 6 | 6 | ola 5 |
| 7 | 7, 8 | ola 6 |
| 8 | 9 | ola 7 |
| 9 | 10, 11, 12 | ola 8 |
