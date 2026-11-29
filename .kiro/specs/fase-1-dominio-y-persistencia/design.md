# Design Document

## Overview

Este diseño especifica la arquitectura detallada de la **Fase 1 (P0)** de **FX Forward QA Workbench**: el dominio financiero puro (`src/fxqa/domain/`), el repositorio JSON atómico (`src/fxqa/repositories/json_repository.py`) y la base de dependencias y pruebas (`requirements.txt`, `pytest.ini`). Todo el dominio usa exclusivamente la biblioteca estándar de Python (`dataclasses`, `enum`, `decimal`, `datetime`, `typing`) sin dependencias de Streamlit ni disco; la inversión de dependencias se expresa mediante `typing.Protocol` en `domain/ports.py` (`RepositoryProtocol` / `FXQARepository`), de modo que el mismo `JsonRepository` atómico sirva tanto para `local` (`data/`) como para sesiones efímeras `session_temp` y pruebas en `tmp_path`.

## Architecture

```mermaid
flowchart TB
    subgraph tests["Testing Layer (tests/unit · tests/integration)"]
        tu["tests/unit/\n(dominio puro, sin I/O)"]
        ti["tests/integration/\n(JsonRepository sobre tmp_path)"]
    end

    subgraph domain["Domain Layer — src/fxqa/domain/ (100 % stdlib)"]
        models["models.py\nFXForwardTrade · CashflowResult\nValidationExecution · QADefect\nEnums y Excepciones de dominio"]
        rules["rules.py\nBR-01..BR-10 · parse_decimal_input\nPASS / FAIL / INVALID\nclassify_defect_severity"]
        cashflow["cashflow.py\nCashflowCalculator\nDecimal ROUND_HALF_UP 0.01\nforward_rate exacto"]
        ports["ports.py\nTradeRepository · ExecutionRepository\nDefectRepository · FXQARepository\nRepositoryProtocol (alias)"]
    end

    subgraph infra["Infrastructure Layer — src/fxqa/repositories/"]
        repo["json_repository.py\nJsonRepository\ntempfile + fsync + os.replace\nDecimal <-> str · Path.resolve()"]
    end

    fs[("JSON en base_dir\ntrades.json · executions.json · defects.json")]

    rules --> models
    cashflow --> models
    cashflow --> rules
    ports --> models

    repo --> models
    repo --> rules
    repo -.->|"Implementa Protocol (DIP)"| ports
    repo -->|"escritura atómica"| fs

    tu -.-> domain
    ti -.-> domain
    ti -.-> infra
```

**Límites entre componentes:**
- `src/fxqa/domain/` no importa `streamlit`, `json`, `os`, `tempfile`, `pathlib`, `fxqa.services` ni `fxqa.repositories`.
- `src/fxqa/repositories/` importa únicamente `fxqa.domain` (`models`, `rules.validate_trade`, `ports`) y biblioteca estándar (`json`, `os`, `pathlib`, `re`, `tempfile`, `datetime`, `decimal`, `typing`).
- `JsonRepository.save_trade()` ejecuta una guarda defensiva llamando a `validate_trade(trade)` además del chequeo de unicidad `BR-01`, garantizando el invariante **0 `Trade` inválidos en `trades.json`** incluso antes de que exista `ValidationService` en Fase 2.

```mermaid
sequenceDiagram
    participant Caller as Caller / Integration Test
    participant Repo as JsonRepository
    participant Rules as domain.rules
    participant FS as Filesystem (base_dir)

    Caller->>Repo: save_trade(trade)
    Repo->>Rules: validate_trade(trade)
    alt Alguna regla BR-01..BR-07 falla
        Rules-->>Repo: ValidationResult(INVALID, code, explanation)
        Repo-->>Caller: raises InvalidTradeError (sin tocar trades.json)
    else Contrato válido
        Repo->>FS: lee trades.json (si falta -> [])
        alt trade_id duplicado o len >= 500
            Repo-->>Caller: raises DuplicateTradeError / StorageLimitExceededError
        else Permitido
            Repo->>FS: crea .trades.json.<rand>.tmp en base_dir
            Repo->>FS: json.dump(Decimal->str) + flush + os.fsync
            alt Error de E/S durante escritura/fsync o en os.replace
                Repo->>FS: unlink(.tmp) [trades.json intacto]
                Repo-->>Caller: propaga OSError
            else Escritura exitosa
                Repo->>FS: os.replace(.tmp, trades.json)
                Repo-->>Caller: retorna trade persistido
            end
        end
    end
```

### Architecture Views

Se identifican tres sincronizaciones menores de documentación arquitectónica a ejecutar en una tarea dedicada de la Fase 1 para mantener 100 % de alineación entre código, steering y diagramas (verificadas con `kspec diagrams check`):

1. **`docs/architecture/diagrams.py` (Vistas 4 y 5) + regeneración de SVG/drawio:** explicitar la arista `JsonRepository -> domain.rules` (guarda defensiva `validate_trade()` en `save_trade()`) y reflejar el alias `RepositoryProtocol` junto a `FXQARepository` en `domain/ports.py`.
2. **`.kiro/steering/structure.md` (tabla de dependencias):** ampliar explícitamente la entrada de `fxqa.repositories` para reflejar que importa `fxqa.domain` (`models`, `rules`, `ports.py`), consistente con la defensa en profundidad de `trades.json`.
3. **`.kiro/steering/tech.md` (sección de pruebas):** precisar que la regla «nunca mockear `json.dump`/`os.replace`» rige en todos los tests de camino feliz de `JsonRepository`, admitiendo únicamente dos tests negativos de inyección de fallo controlado (`OSError` en escritura/`os.fsync` y en `os.replace`) para verificar `Req 5.4`.

## Components and Interfaces

### 1. `src/fxqa/domain/models.py`
- **Responsabilidad:** Definir los enums de dominio, dataclasses inmutables (`frozen=True`) con validación de invariantes estructurales y la jerarquía de excepciones explícitas de dominio y repositorio.
- **Interfaz:**
  - Enums (`str, Enum`): `ForwardSide` (`BUY_BASE`, `SELL_BASE`), `ExecutionStatus` (`PASS`, `FAIL`, `INVALID`), `DefectSeverity` (`CRITICAL`, `HIGH`, `MEDIUM`, `LOW`), `DefectPriority` (`HIGH`, `MEDIUM`, `LOW`), `DefectStatus` (`OPEN`, `IN_PROGRESS`, `RESOLVED`).
  - Dataclasses (`@dataclass(frozen=True)`): `FXForwardTrade`, `CashflowResult`, `ValidationResult`, `ComparisonResult`, `TradeSnapshot`, `ValidationExecution`, `QADefect`.
  - Invariantes en `ValidationExecution.__post_init__()`:
    - `executed_at` debe ser timezone-aware en UTC (`executed_at.tzinfo is not None` y `executed_at.utcoffset() == timedelta(0)`); en caso contrario lanza `InvalidExecutionError`.
    - Cuando `status != ExecutionStatus.INVALID`, los campos `system_generated_quote_amount`, `tolerance` y `difference` no pueden ser `None`; si alguno es `None`, lanza `InvalidExecutionError`.
  - Excepciones (`FXQAError` y 7 subclases explícitas): `FXQAError(Exception)`, `InvalidTradeError(FXQAError)`, `InvalidDecimalInputError(InvalidTradeError)`, `InvalidExecutionError(FXQAError)`, `DuplicateTradeError(FXQAError)`, `DuplicateExecutionError(FXQAError)`, `RepositoryCorruptionError(FXQAError)`, `StorageLimitExceededError(FXQAError)`.
- **Depende de:** Solo biblioteca estándar (`dataclasses`, `datetime`, `decimal`, `enum`, `typing`).

### 2. `src/fxqa/domain/rules.py`
- **Responsabilidad:** Aplicar las reglas contractuales `BR-01`..`BR-07`, parseo/validación estricta de `Decimal` (prohibiendo `float`, `bool`, `NaN`, `Infinity`), comparación `BR-08`..`BR-10` con tolerancia cuantizada y clasificación determinista de severidad y prioridad.
- **Interfaz:**
  - Constantes: `SUPPORTED_CURRENCIES: frozenset[str] = frozenset({"EUR", "USD", "GBP", "CHF", "CAD"})`, `MONETARY_QUANT = Decimal("0.01")`, `DEFAULT_TOLERANCE = Decimal("0.01")`, `MAX_TRADE_ID_LENGTH = 64`.
  - `require_finite_decimal(value: object, field_name: str) -> Decimal`
  - `parse_decimal_input(raw: str | Decimal, field_name: str) -> Decimal`
  - `quantize_monetary(amount: Decimal) -> Decimal` (cuantiza a `Decimal("0.01")` con `ROUND_HALF_UP`)
  - `validate_trade(trade: FXForwardTrade) -> ValidationResult`: evalúa `BR-01`..`BR-07` en orden determinista. En `BR-01`, exige `1 <= len(trade.trade_id) <= 64`, no vacío tras `strip()` y sin espacios iniciales ni finales (`trade.trade_id == trade.trade_id.strip()`).
  - `evaluate_cashflow_comparison(expected_quote_amount: Decimal, system_generated_quote_amount: Decimal, tolerance: Decimal = DEFAULT_TOLERANCE) -> ComparisonResult`:
    - Valida que los tres valores sean `Decimal` finitos (sin `float`/`bool`); si `system_generated_quote_amount < 0` o no es válido retorna `INVALID` con `rule_code="BR-08"`; si `tolerance < 0` o no es válida retorna `INVALID` con `rule_code="BR-09"`.
    - Cuantiza los importes monetarios de entrada (`expected_q = quantize_monetary(expected_quote_amount)`, `generated_q = quantize_monetary(system_generated_quote_amount)`, `tolerance_q = quantize_monetary(tolerance)`) y calcula `difference = quantize_monetary(abs(expected_q - generated_q))`.
    - Si `difference <= tolerance_q` retorna `PASS` (`rule_code="OK"`); si `difference > tolerance_q` retorna `FAIL` (`rule_code="AMOUNT_MISMATCH"`).
  - `classify_defect_severity(expected_quote_amount: Decimal, difference: Decimal) -> tuple[DefectSeverity, DefectPriority]`:
    - Usa `expected_q = quantize_monetary(expected_quote_amount)` y `diff_q = quantize_monetary(abs(difference))`.
    - Caso estándar (`expected_q > Decimal("0.00")`): calcula `pct = (diff_q / expected_q) * Decimal("100")`:
      - `pct >= 5` o `diff_q >= 1000.00` → `(CRITICAL, HIGH)`
      - `pct >= 1` o `diff_q >= 500.00` → `(HIGH, HIGH)`
      - `pct >= 0.1` → `(MEDIUM, MEDIUM)`
      - `< 0.1%` → `(LOW, LOW)`
    - Caso borde (`expected_q == Decimal("0.00")`, evitando división por cero):
      - `diff_q >= 1000.00` → `(CRITICAL, HIGH)`
      - `diff_q >= 500.00` → `(HIGH, HIGH)`
      - `diff_q > 0.00` → `(MEDIUM, MEDIUM)`
      - `diff_q == 0.00` → `(LOW, LOW)`
- **Catálogo cerrado de `rule_code` en Fase 1:**

| `rule_code` | Origen | Significado |
| --- | --- | --- |
| `"OK"` | `validate_trade`, `evaluate_cashflow_comparison` | Validación exitosa o comparación `PASS` (`difference <= tolerance`) |
| `"AMOUNT_MISMATCH"` | `evaluate_cashflow_comparison` (`BR-10`) | Comparación `FAIL` (`difference > tolerance`) |
| `"BR-01"`..`"BR-07"` | `validate_trade` | Incumplimiento de regla contractual de `FXForwardTrade` |
| `"BR-08"` | `evaluate_cashflow_comparison` | `system_generated_quote_amount` inválido, no finito o `< 0` |
| `"BR-09"` | `evaluate_cashflow_comparison` | `tolerance` inválida, no finita o `< 0` |

- **Depende de:** `fxqa.domain.models` y stdlib (`decimal`, `datetime`).

### 3. `src/fxqa/domain/cashflow.py`
- **Responsabilidad:** Calcular de forma determinista el importe contractual esperado (`Base Notional × Forward Rate`) en `Decimal` y determinar las dos patas del intercambio según `ForwardSide`.
- **Interfaz:**
  - `class CashflowCalculator`:
    - `calculate(self, trade: FXForwardTrade) -> CashflowResult`
  - Función de conveniencia `calculate_cashflow(trade: FXForwardTrade) -> CashflowResult`.
  - Rechaza explícitamente valores `float`, `bool` o `Decimal` no finitos con `InvalidDecimalInputError` y contratos inválidos con `InvalidTradeError` sin mutar `trade`.
  - Normaliza primero `notional_q = quantize_monetary(trade.base_notional)` (2 decimales `ROUND_HALF_UP`), conserva `trade.forward_rate` con su precisión exacta sin truncar y calcula `expected_quote_amount = quantize_monetary(notional_q * trade.forward_rate)`. Así, `receive_amount`/`pay_amount` y `expected_quote_amount` son 100 % coherentes incluso para nominales sub-centavo.
- **Depende de:** `fxqa.domain.models`, `fxqa.domain.rules` y stdlib (`decimal`).

### 4. `src/fxqa/domain/ports.py`
- **Responsabilidad:** Definir los contratos estructurales (`typing.Protocol`) de persistencia sin acoplamiento a JSON ni disco (Principio de Inversión de Dependencias).
- **Interfaz:**
  - `TradeRepository(Protocol)`: `list_trades() -> list[FXForwardTrade]`, `get_trade(trade_id: str) -> FXForwardTrade | None`, `exists_trade_id(trade_id: str) -> bool`, `save_trade(trade: FXForwardTrade) -> FXForwardTrade`.
  - `ExecutionRepository(Protocol)`: `list_executions(trade_id: str | None = None) -> list[ValidationExecution]`, `get_execution(execution_id: str) -> ValidationExecution | None`, `append_execution(execution: ValidationExecution) -> ValidationExecution`.
  - `DefectRepository(Protocol)`: `list_defects(trade_id: str | None = None) -> list[QADefect]`, `get_defect(defect_id: str) -> QADefect | None`, `save_defect(defect: QADefect) -> QADefect` (semántica upsert por `defect_id`).
  - `FXQARepository(TradeRepository, ExecutionRepository, DefectRepository, Protocol)`.
  - Alias público `RepositoryProtocol = FXQARepository` para compatibilidad directa con la nomenclatura de `ADR-0006` y las Fases 2–4.
- **Depende de:** `fxqa.domain.models` y `typing.Protocol`.

### 5. `src/fxqa/repositories/json_repository.py`
- **Responsabilidad:** Implementar `FXQARepository` (`RepositoryProtocol`) sobre tres archivos JSON (`trades.json`, `executions.json`, `defects.json`) en un `base_dir: Path` inyectado, con escritura atómica, serialización exacta de `Decimal` como `str`, validación de path traversal, generación secuencial de IDs y detección de corrupción.
- **Interfaz:**
  - `class JsonRepository`:
    - `__init__(self, base_dir: Path, max_records_per_file: int = 500) -> None`
    - `save_trade(trade)`: ejecuta `validate_trade(trade)`, rechaza duplicado (`DuplicateTradeError`) y tope (`len >= max_records_per_file` → `StorageLimitExceededError`), escribe atómicamente.
    - `append_execution(execution)`: modo estrictamente append-only; si `execution_id == ""` genera `EXE-NNNN`; si `execution_id` ya existe en `executions.json` lanza `DuplicateExecutionError`; valida `len < max_records_per_file` (si no, `StorageLimitExceededError`) y añade al final sin modificar registros previos.
    - `save_defect(defect)`: semántica **upsert determinista por `defect_id`**:
      - Si `defect.defect_id == ""`: genera el siguiente `DEF-NNNN`, valida `len(records) < max_records_per_file` (si no, `StorageLimitExceededError`) e inserta el nuevo registro.
      - Si `defect.defect_id` ya existe en `defects.json`: actualiza ese registro in-place conservando su posición y **sin** aplicar el tope de inserción de 500 (permite actualizar el defecto #500 en un retest o cambio de estado sin error ni duplicados).
      - Si `defect.defect_id` no es vacío y no existe aún: valida `len(records) < max_records_per_file` (si no, `StorageLimitExceededError`) e inserta el nuevo registro.
  - Métodos internos clave:
    - `_resolve_store_path(filename: str) -> Path` (valida que el archivo resuelto quede estrictamente dentro de `self._base_dir.resolve()`)
    - `_read_records(path: Path) -> list[dict[str, Any]]` (archivo ausente → `[]`; JSON inválido o esquema roto → `RepositoryCorruptionError` sin sobrescribir)
    - `_atomic_write_records(path: Path, records: list[dict[str, Any]]) -> None` (`NamedTemporaryFile` en `path.parent`, `json.dump`, `flush`, `os.fsync`, `os.replace`, cierre + `unlink` del `.tmp` en `except`)
    - `_next_id(existing_ids: Sequence[str], prefix: str) -> str` (`EXE-0001`, `DEF-0001`, …)
- **Depende de:** `fxqa.domain.models`, `fxqa.domain.rules`, `fxqa.domain.ports` y stdlib (`json`, `os`, `pathlib`, `re`, `tempfile`, `datetime`, `decimal`).

### 6. Configuración del proyecto (`requirements.txt`, `pytest.ini`)
- **Responsabilidad:** Declarar dependencias mínimas del MVP con rangos acotados y alineados con CI/pre-commit, y configurar Pytest con `--strict-markers` y el marcador `req`.
- **Interfaz:**
  - `requirements.txt`: `streamlit>=1.67.0,<2.0.0`, `pytest>=9.2.0,<10.0.0`, `pytest-cov>=7.1.0,<8.0.0`, `ruff>=0.17.1,<0.18.0`, `mypy>=1.13.0,<2.0.0` (alineado con `.pre-commit-config.yaml` y `tech.md`).
  - `pytest.ini`: `testpaths = tests`, `pythonpath = src`, `addopts = --strict-markers`, `markers = req(ids): criterios EARS que verifica la prueba`.

## Data Models

```text
FXForwardTrade (frozen=True) -> data/trades.json
  trade_id: str                  # 1..64 chars, sin espacios iniciales/finales (BR-01)
  base_currency: str             # en {"EUR","USD","GBP","CHF","CAD"} (BR-03)
  quote_currency: str            # != base_currency (BR-02, BR-03)
  base_notional: Decimal         # > 0, finito (BR-04); serializado como str exacto
  forward_rate: Decimal          # > 0, finito, sin truncar a 2 dec (BR-05); str exacto
  trade_date: date               # ISO YYYY-MM-DD
  settlement_date: date          # > trade_date (BR-06); ISO YYYY-MM-DD
  side: ForwardSide              # "BUY_BASE" | "SELL_BASE" (BR-07)

CashflowResult (frozen=True) -> en memoria
  expected_quote_amount: Decimal # quantize(quantize(base_notional) * forward_rate, 0.01, ROUND_HALF_UP)
  receive_currency: str
  receive_amount: Decimal        # cuantizado a 0.01 (ROUND_HALF_UP)
  pay_currency: str
  pay_amount: Decimal            # cuantizado a 0.01 (ROUND_HALF_UP)

TradeSnapshot (frozen=True) -> objeto JSON anidado en ValidationExecution
  base_currency: str
  quote_currency: str
  side: ForwardSide
  base_notional: Decimal         # str exacto en JSON
  forward_rate: Decimal          # str exacto en JSON

ValidationExecution (frozen=True) -> data/executions.json (append-only)
  execution_id: str                           # "EXE-0001" (autogenerado si ""; único)
  trade_id: str
  trade_snapshot: TradeSnapshot               # objeto JSON anidado con 5 campos (ADR-0005)
  expected_quote_amount: Decimal              # str exacto en JSON
  system_generated_quote_amount: Decimal | None  # None permitido solo si status == INVALID
  tolerance: Decimal | None                   # None permitido solo si status == INVALID
  difference: Decimal | None                  # None permitido solo si status == INVALID
  status: ExecutionStatus                     # "PASS" | "FAIL" | "INVALID"
  rule_code: str                              # "OK" | "AMOUNT_MISMATCH" | "BR-01".."BR-09"
  explanation: str
  executed_at: datetime                       # UTC obligatorio; escrito ISO 8601 con "Z"
  raw_input: str | None = None                # texto bruto si falla parseo en Testing Lab

QADefect (frozen=True) -> data/defects.json (upsert por defect_id)
  defect_id: str                              # "DEF-0001" (autogenerado si "")
  trade_id: str
  rule_code: str
  initial_execution_id: str
  latest_execution_id: str
  execution_ids: tuple[str, ...]              # inmutable en memoria; list[str] en JSON
  expected_amount: Decimal                    # str exacto en JSON
  actual_amount: Decimal                      # str exacto en JSON
  severity: DefectSeverity                    # "CRITICAL" | "HIGH" | "MEDIUM" | "LOW"
  priority: DefectPriority                    # "HIGH" | "MEDIUM" | "LOW"
  status: DefectStatus                        # "OPEN" | "IN_PROGRESS" | "RESOLVED"
```

> **Invariantes de serialización JSON (`ADR-0003`, `ADR-0005`):**
> - Ningún valor monetario ni tasa se escribe como número JSON (`float`); todos se serializan con `str(value)` y se deserializan con `parse_decimal_input(raw, field)`.
> - `trade_snapshot` se serializa como objeto JSON anidado `{"base_currency", "quote_currency", "side", "base_notional", "forward_rate"}`.
> - `executed_at` se escribe en formato canónico UTC ISO 8601 terminado en `"Z"` (`YYYY-MM-DDTHH:MM:SS(.ffffff)Z`) y se acepta al leer tanto `"Z"` como `"+00:00"` (rechazando fechas naive o con offset distinto de UTC con `RepositoryCorruptionError`).
> - En `QADefect`, `execution_ids` se modela como `tuple[str, ...]` en memoria y se serializa como lista JSON (`list[str]`).

## Error Handling

| Situación | Detección | Respuesta | Reintento |
| --- | --- | --- | --- |
| Regla `BR-01`..`BR-07` incumplida (incluido `trade_id` con espacios extremos) | `validate_trade(trade)` evalúa en orden `BR-01`..`BR-07` | Devuelve `ValidationResult(is_valid=False, status=INVALID, rule_code="BR-XX", explanation=...)` | No; el llamador corrige el dato |
| `save_trade()` recibe un `FXForwardTrade` inválido | Guarda defensiva `validate_trade(trade)` dentro de `JsonRepository.save_trade()` | Lanza `InvalidTradeError(rule_code, explanation)`; no modifica `trades.json` | No |
| `ValidationExecution` construida con `executed_at` no UTC o con nulables cuando `status != INVALID` | `ValidationExecution.__post_init__()` | Lanza `InvalidExecutionError` inmediatamente al instanciar | No |
| `float`, `bool`, texto no numérico o `NaN`/`Infinity` en cálculo o parseo | `require_finite_decimal()` / `parse_decimal_input()` | Lanza `InvalidDecimalInputError` en cálculo directo; en comparación devuelve `INVALID` (`BR-08`/`BR-09`) | No |
| `tolerance < 0` (`BR-09`) o `system_generated_quote_amount < 0` (`BR-08`) | `evaluate_cashflow_comparison()` | Devuelve `ComparisonResult(status=INVALID, rule_code="BR-08"\|"BR-09", difference=None, explanation=...)` | No |
| `trade_id` duplicado en `trades.json` | `JsonRepository.save_trade()` comprueba `exists_trade_id()` | Lanza `DuplicateTradeError`; no modifica `trades.json` | No |
| `execution_id` duplicado en `executions.json` | `JsonRepository.append_execution()` comprueba existencia previa del `execution_id` | Lanza `DuplicateExecutionError`; no modifica `executions.json` | No |
| Tope de 500 registros alcanzado al insertar un nuevo registro | `JsonRepository` verifica `len(records) >= max_records_per_file` solo en inserciones (nunca en actualización in-place de `save_defect()`) | Lanza `StorageLimitExceededError`; archivo intacto | No (en demo se puede reiniciar sesión) |
| Archivo JSON ausente al leer | `not path.exists()` en `_read_records()` | Retorna `[]` sin error | N/A |
| Archivo JSON corrupto, `executed_at` no UTC o esquema inválido al leer | `json.JSONDecodeError`, tipo raíz != `list`, clave faltante o `Decimal`/`Enum`/`date`/`datetime` inválido | Lanza `RepositoryCorruptionError` explícito sin sobrescribir ni borrar el archivo dañado | No automático; intervención/inspección manual |
| Fallo de E/S durante escritura/`os.fsync()` o en `os.replace()` | Bloque `try/except` en `_atomic_write_records()` | Cierra y elimina el archivo `.tmp` residual, deja el JSON destino intacto y propaga `OSError` | Sí, seguro reintentar por atomicidad |
| Intento de path traversal en nombre de archivo | `_resolve_store_path()` verifica `target.parent == base_dir.resolve()` | Lanza `ValueError` antes de tocar el disco | No |

## Testing Strategy

- **Unitarias (`tests/unit/`):**
  - `test_models_and_ports.py`: inmutabilidad de dataclasses (`FrozenInstanceError`), invariantes de `ValidationExecution.__post_init__()` (`executed_at` naive/no-UTC y campos `None` con `PASS`/`FAIL` lanzan `InvalidExecutionError`; `None` permitido con `INVALID`), contrato `Protocol` de `ports.py` incluyendo el alias `RepositoryProtocol`, y prueba AST/import que verifica que `src/fxqa/domain/` no importa `streamlit`, `json`, `os`, `pathlib`, `services` ni `repositories`.
  - `test_rules.py`: pruebas parametrizadas (`@pytest.mark.parametrize`) cubriendo todas las reglas `BR-01`..`BR-10`, bordes de `trade_id` (`64` vs `65` y rechazo de espacios iniciales/finales `" FX-1"` / `"FX-1 "`), monedas soportadas/no soportadas, nominal `0`/`-1`/`NaN`/`Infinity`, tasa `0`/`-1`/`NaN`, `settlement_date == trade_date` y `< trade_date`, `side` inválido, tolerancia `0`, `0.01`, `-0.01` (`BR-09`), `generated < 0` (`BR-08`), `difference == tolerance` (`PASS`), cuantización de entradas con > 2 decimales, escenario de referencia `EUR/USD` (`FAIL / AMOUNT_MISMATCH`), y todos los tramos de `classify_defect_severity` (incluyendo el borde `expected == 0` sin división por cero).
  - `test_cashflow.py`: pruebas parametrizadas de `BUY_BASE` y `SELL_BASE`, redondeo `ROUND_HALF_UP` en valores `.005`, coherencia entre `receive_amount`/`pay_amount` y `expected_quote_amount` ante nominales sub-centavo (`100000.005`), no mutación del `FXForwardTrade` original, preservación exacta de `forward_rate` de 4–6 decimales (`1.1025`, `1.102555`), y rechazo estricto de `float` / `bool` / `NaN` / `Infinity`.
- **Integración (`tests/integration/`):**
  - `test_json_repository.py`: contra `JsonRepository` real sobre `tmp_path` (nunca tocando `data/` y **sin ningún mock en todos los tests de camino feliz**):
    - Inicialización `[]` ante archivo ausente.
    - Round-trip exacto de `FXForwardTrade`, `ValidationExecution` (válida e `INVALID` con nulables, `raw_input`, `trade_snapshot` anidado y `executed_at` en UTC `"Z"`/`"+00:00"`) y `QADefect` con `Decimal` serializados como `str`.
    - Rechazo de `Trade` inválido (`InvalidTradeError`), `DuplicateTradeError`, `DuplicateExecutionError` y `StorageLimitExceededError` al registro 501.
    - Semántica upsert de `save_defect()`: inserción con ID autogenerado `DEF-0001`, actualización in-place de un `DEF-NNNN` existente sin duplicar registros, y actualización exitosa del defecto #500 cuando `defects.json` ya tiene 500 registros.
    - `RepositoryCorruptionError` ante JSON truncado, esquema incompleto o `executed_at` sin UTC, verificando que el archivo corrupto permanece intacto en disco.
    - **Dos únicos tests negativos de inyección de fallo controlado para `Req 5.4`:** (a) inyección de `OSError` durante escritura/`os.fsync()` mientras el archivo `.tmp` está abierto, y (b) inyección de `OSError` en `os.replace()`; en ambos se verifica que el archivo JSON original permanece byte a byte idéntico y que hay `0` archivos `.tmp` residuales en `base_dir`.
    - Historial append-only `EXE-0001`/`EXE-0002`, aislamiento entre dos directorios `tmp_path` y prevención de path traversal.
    - **Benchmark cronometrado de rendimiento (`NFR-2`):** `< 100 ms` por cálculo y `< 50 ms` para leer 500 registros en local y en CI; para escritura atómica con `os.fsync()`, `< 50 ms` en local (`CI` no definido) y `< 500 ms` en runners compartidos de CI (`CI=true`), manteniendo `os.fsync()` siempre activo.
- **Aceptación y trazabilidad:**
  - Cada prueba lleva `@pytest.mark.req("fase-1-dominio-y-persistencia:<id>")` cubriendo el 100 % de los 37 criterios (`1.1`..`7.4`, `NFR-1`..`NFR-4`).
  - Verificación obligatoria con `.venv/bin/pytest --cov=src/fxqa --cov-report=term-missing` (≥ 80 % en `src/fxqa/domain/`), `ruff check`, `ruff format --check`, `mypy src/fxqa`, `kspec diagrams check` y `kspec trace` / `kspec trace check`.

## Decisions

### D1. Excepciones de dominio consolidadas en `src/fxqa/domain/models.py`
- **Contexto:** La especificación requiere excepciones explícitas (`InvalidTradeError`, `InvalidDecimalInputError`, `InvalidExecutionError`, `DuplicateTradeError`, `DuplicateExecutionError`, `RepositoryCorruptionError`, `StorageLimitExceededError`) manteniendo una estructura simple fiel a `.kiro/steering/structure.md` sin crear archivos innecesarios.
- **Decisión:** Definir la jerarquía de excepciones (`FXQAError` y 7 subclases) dentro de `src/fxqa/domain/models.py` y re-exportarlas desde `src/fxqa/domain/__init__.py`.
- **Alternativas descartadas:** Crear `src/fxqa/domain/exceptions.py` aparte (añade un archivo no contemplado en el árbol de referencia de `structure.md` para ~30 líneas); usar `ValueError`/`RuntimeError` genéricos (impide distinguir corrupción de JSON frente a duplicado, ejecución mal formada o regla financiera en la UI y tests).
- **Consecuencias:** Estructura mínima y limpia; si el número de excepciones creciera sustancialmente en futuras fases, podrán extraerse a `exceptions.py` sin romper imports públicos vía `domain/__init__.py`.

### D2. Cuantización monetaria coherente antes del producto y preservación exacta de `forward_rate`
- **Contexto:** `ADR-0003` fija `Decimal` con `ROUND_HALF_UP` a `Decimal("0.01")` para todos los importes monetarios (`base_notional`, `expected_quote_amount`, `system_generated_quote_amount`, `difference`, `tolerance`), mientras las tasas FX (`forward_rate`) requieren 4 a 6+ decimales exactos. Multiplicar un `base_notional` sub-centavo sin normalizar generaría discrepancias entre la pata recibida/pagada y `expected_quote_amount`.
- **Decisión:** `CashflowCalculator` normaliza primero `notional_q = quantize_monetary(trade.base_notional)` (sin mutar el `FXForwardTrade` inmutable), mantiene `trade.forward_rate` exacto y calcula `expected_quote_amount = quantize_monetary(notional_q * trade.forward_rate)`. Asimismo, `evaluate_cashflow_comparison()` cuantiza `expected_quote_amount`, `system_generated_quote_amount`, `tolerance` y `difference` a `Decimal("0.01")` con `ROUND_HALF_UP`. `parse_decimal_input()` rechaza `float`, `bool`, cadenas vacías y valores no finitos.
- **Alternativas descartadas:** Multiplicar `base_notional` sin cuantizar (rompe la identidad `expected_quote_amount == receive_amount * forward_rate` en bordes `.005`); cuantizar `forward_rate` a 2 decimales (rompería tasas FX como `1.1025`); usar `ROUND_HALF_EVEN` (descartado en `ADR-0003`).
- **Consecuencias:** Coherencia matemática absoluta entre todas las cifras monetarias de 2 decimales del catálogo MVP (`EUR`, `USD`, `GBP`, `CHF`, `CAD`) y exactitud total en tasas de 4–6+ decimales.

### D3. Protocolos segregados (`RepositoryProtocol`), guarda defensiva en `save_trade()` y upsert en `save_defect()`
- **Contexto:** `ADR-0002` y `ADR-0006` exigen que `services` dependa solo de `domain/ports.py` (`RepositoryProtocol`), `product.md` exige **0 `Trade` inválidos en `trades.json`**, y el ciclo de vida de defectos en Fase 2 necesita actualizar defectos existentes (`OPEN → IN_PROGRESS → RESOLVED` y anexar nuevos `execution_ids`) sin duplicarlos ni chocar con el tope de 500.
- **Decisión:** Definir tres protocolos cohesivos (`TradeRepository`, `ExecutionRepository`, `DefectRepository`), el compuesto `FXQARepository` y el alias `RepositoryProtocol = FXQARepository` en `src/fxqa/domain/ports.py`. `JsonRepository.save_trade()` ejecuta `validate_trade(trade)` antes de persistir, y `JsonRepository.save_defect()` implementa upsert determinista por `defect_id` (el límite de 500 aplica solo a nuevas inserciones, nunca a actualizaciones in-place).
- **Alternativas descartadas:** Protocolo monolítico sin segregación (acopla tests unitarios a métodos no usados); `save_defect()` append-only (duplicaría `DEF-NNNN` y fallaría al actualizar el defecto #500); omitir validación en `save_trade()` (debilitaría el invariante de `trades.json`).
- **Consecuencias:** Cumple ISP/DIP de SOLID, protege `trades.json` por defensa en profundidad y deja el contrato de defectos listo para Fase 2 sin cambios rupturistas.

### D4. Identificadores secuenciales deterministas (`EXE-NNNN`, `DEF-NNNN`), validación UTC e inmutabilidad real
- **Contexto:** `ADR-0005` exige IDs legibles `EXE-0001`/`DEF-0001`, timestamps UTC consistentes, modelos inmutables y preservación completa de ejecuciones vinculadas en un defecto.
- **Decisión:** Calcular el siguiente ID tomando el máximo sufijo numérico existente con prefijo `EXE-`/`DEF-` + 1 formateado a mínimo 4 dígitos (`f"{prefix}-{next_num:04d}"`), rechazar `execution_id` duplicados en `append_execution()` con `DuplicateExecutionError`, validar `executed_at` UTC e invariantes de campos nulables en `ValidationExecution.__post_init__()`, y modelar `QADefect.execution_ids` como `tuple[str, ...]` serializada como lista JSON.
- **Alternativas descartadas:** Usar `len(items) + 1` (colisionaría si existiera algún salto en fixtures manuales); delegar validación de UTC solo a la UI (permitiría timestamps inconsistentes en pruebas o servicios); usar `list[str]` en dataclass `frozen=True` (permitiría mutación in-place).
- **Consecuencias:** IDs deterministas sin colisión, auditoría temporal homogénea en UTC e inmutabilidad estricta en memoria.

### D5. Esquema JSON explícito con validación de lectura estricta (`RepositoryCorruptionError`)
- **Contexto:** `tech.md` y `ADR-0004` prohíben sobrescribir silenciosamente un archivo JSON dañado y exigen persistencia segura para hasta 500 registros por archivo.
- **Decisión:** Deserializar cada registro validando estructura y tipos obligatorios (`str`, `Decimal` finito desde `str`, objeto anidado `trade_snapshot`, `date.fromisoformat`, `datetime.fromisoformat` UTC aceptando `"Z"` o `"+00:00"` y escribiendo canónicamente `"Z"`, y miembros `Enum` válidos), envolviendo cualquier error en `RepositoryCorruptionError` sin tocar el archivo en disco.
- **Alternativas descartadas:** Usar `pydantic` para validar JSON (añade dependencia fuera del stack mínimo del MVP); ignorar registros corruptos saltándolos (oculta pérdida de evidencia QA).
- **Consecuencias:** Cero dependencias externas en persistencia y detección inmediata de corrupción sin pérdida del archivo original.

## Principles Check

Revisión calibrada al perfil de `tech.md`: **sin nube IaaS productiva / demo gratuita / criticidad baja / datos 100 % sintéticos / US\$ 0/mes**.

| Principio | Cumple | Evidencia o justificación |
| --- | --- | --- |
| **Excelencia operativa** · IaC y despliegue/rollback sin pasos manuales | N/A | Fase 1 cubre dominio y persistencia local; no introduce recursos cloud ni cambios de IaC (`ADR-0001`, `ADR-0006`). |
| **Excelencia operativa** · modos de fallo observables y accionables | ✅ | Toda falla en dominio o repositorio produce `ValidationResult`/`ComparisonResult` con `rule_code` cerrado + `explanation` o excepciones tipadas (`FXQAError`), ver tabla `Error Handling`. |
| **Seguridad** · entrada externa validada; secretos fuera de código, logs y git | ✅ | `parse_decimal_input()` rechaza `float`/`NaN`/`Infinity`, `BR-01`..`BR-09` valida bordes, longitudes y espacios extremos, `_resolve_store_path()` bloquea path traversal (`Path.resolve()`), 0 secretos y solo datos sintéticos. |
| **Seguridad** · mínimo privilegio y cifrado en reposo/tránsito | N/A | Sin IAM cloud ni datos reales/PII; cifrado en reposo aceptado como `R-2` en `tech.md`. |
| **Fiabilidad** · atomicidad, idempotencia y cumplimiento del RTO/RPO del perfil | ✅ | `_atomic_write_records()` usa `NamedTemporaryFile` + `flush` + `os.fsync` + `os.replace` con limpieza en `except` (RPO = 0 en guardado individual); `save_defect()` es upsert idempotente por `defect_id`; `RepositoryCorruptionError` no sobrescribe archivos dañados; fallo multi-archivo aceptado en `R-1`. |
| **Eficiencia del rendimiento** · dimensionado con datos y cumplimiento de NFR de latencia | ✅ | Colecciones acotadas a `max_records_per_file = 500` con prueba cronometrada: `< 100 ms` cálculo y `< 50 ms` lectura de 500 registros en local y CI; escritura con `os.fsync()` `< 50 ms` en local y `< 500 ms` en runners compartidos de CI (`CI=true`) sin desactivar `os.fsync()`. |
| **Optimización de costos** · opción más económica dentro del presupuesto | ✅ | 100 % stdlib en dominio/persistencia y librerías open-source acotadas en `requirements.txt` (`ruff>=0.17.1,<0.18.0`, `mypy>=1.13.0,<2.0.0`, US\$ 0/mes, `ADR-0001`). |
| **Sostenibilidad** · sin recursos ociosos y retención mínima | ✅ | Ejecución local bajo demanda, 0 procesos en segundo plano y tope estricto de 500 registros sintéticos por archivo. |
| **Calidad** · cobertura ≥ 80 % de lógica de negocio y simplicidad sin capas "por si acaso" | ✅ | Solo 5 módulos en `src/fxqa/{domain,repositories}/`, sin abstracciones superfluas, pruebas unitarias + integración reales en `tmp_path`, `ruff`, `mypy`, `kspec diagrams check` y `@pytest.mark.req`. |
| **Integridad financiera (proyecto)** · 100 % `Decimal` sin `float`, 0 `Trade` inválidos e historial inmutable | ✅ | `require_finite_decimal()` bloquea `float`, cuantización coherente `ROUND_HALF_UP 0.01`, `save_trade()` valida `BR-01`..`BR-07` + unicidad y `append_execution()` es estrictamente append-only con `DuplicateExecutionError` (`ADR-0003`–`0005`). |

## Requirements Traceability

| Requisito | Componentes que lo cubren | Decisiones |
| --- | --- | --- |
| 1 | `src/fxqa/domain/models.py`, `src/fxqa/domain/ports.py` | D1, D3, D4, ADR 0002, ADR 0005 |
| 2 | `src/fxqa/domain/rules.py`, `src/fxqa/domain/models.py` | D1, D2, ADR 0003 |
| 3 | `src/fxqa/domain/cashflow.py`, `src/fxqa/domain/rules.py`, `src/fxqa/domain/models.py` | D2, ADR 0003 |
| 4 | `src/fxqa/domain/rules.py`, `src/fxqa/domain/models.py` | D2, ADR 0003, ADR 0005 |
| 5 | `src/fxqa/repositories/json_repository.py`, `src/fxqa/domain/models.py`, `src/fxqa/domain/rules.py` | D1, D3, D5, ADR 0004 |
| 6 | `src/fxqa/repositories/json_repository.py`, `src/fxqa/domain/models.py`, `src/fxqa/domain/ports.py` | D3, D4, D5, ADR 0004, ADR 0005, ADR 0006 |
| 7 | `requirements.txt`, `pytest.ini`, `tests/unit/`, `tests/integration/` | ADR 0001, ADR 0002 |
| NFR-1 | `tests/unit/`, `tests/integration/`, `pytest.ini` | ADR 0002 |
| NFR-2 | `src/fxqa/domain/cashflow.py`, `src/fxqa/domain/rules.py`, `src/fxqa/repositories/json_repository.py` | D2, D5, ADR 0004 |
| NFR-3 | `src/fxqa/domain/`, `src/fxqa/repositories/`, `tests/unit/test_models_and_ports.py` | D1, D3, ADR 0002 |
| NFR-4 | `src/fxqa/repositories/json_repository.py` | D5, ADR 0004, ADR 0006 |

## Correctness Properties

### Property 1: Determinismo y exactitud Decimal del cashflow
*For any* `FXForwardTrade` válido con `base_notional > 0` y `forward_rate > 0` (con 1 a 6 decimales exactos), `CashflowCalculator.calculate(trade)` no muta `trade` y su `expected_quote_amount` siempre es igual a `quantize_monetary(quantize_monetary(trade.base_notional) * trade.forward_rate)` con `ROUND_HALF_UP` a `Decimal("0.01")`, sin pérdida de precisión en `forward_rate` ni conversión a `float`.
_Validates: Requirements 2.5, 3.1, 3.2_

### Property 2: Dualidad exacta de patas BUY_BASE vs SELL_BASE
*For any* `FXForwardTrade` válido, cambiar únicamente `side` de `BUY_BASE` a `SELL_BASE` conserva idéntico `expected_quote_amount` e intercambia exactamente `(receive_currency, receive_amount)` con `(pay_currency, pay_amount)`.
_Validates: Requirements 3.3, 3.4_

### Property 3: Simetría y frontera de tolerancia en comparación BR-08..BR-10
*For any* `expected >= 0`, `generated >= 0` y `tolerance >= 0` finitos, tras cuantizar los tres importes a `Decimal("0.01")` (`ROUND_HALF_UP`), `difference` es idéntica al intercambiar `expected` y `generated`, `difference <= tolerance` produce siempre `PASS` (`rule_code="OK"`, incluido `difference == tolerance`) y `difference > tolerance` produce siempre `FAIL` con `rule_code == "AMOUNT_MISMATCH"`.
_Validates: Requirements 4.2, 4.3, 4.4_

### Property 4: Round-trip exacto y upsert determinista en JsonRepository
*For any* `FXForwardTrade`, `ValidationExecution` (válida o `INVALID` con campos nulables) o `QADefect` válidos persistidos en `JsonRepository`, leerlos de nuevo desde disco devuelve instancias iguales con todos los `Decimal` preservando su valor y escala exacta; además, guardar repetidamente un `QADefect` con el mismo `defect_id` actualiza ese registro in-place sin duplicar entradas ni fallar en el registro #500.
_Validates: Requirements 5.3, 6.3, 6.4_

### Property 5: Monotonicidad append-only y unicidad del historial de ejecuciones
*For any* secuencia de `N` llamadas válidas a `JsonRepository.append_execution()`, `list_executions()` devuelve exactamente `N` elementos en orden de inserción con `execution_id` únicos (rechazando colisiones con `DuplicateExecutionError`), timestamps `executed_at` en UTC y ninguna ejecución `i < k` cambia su contenido al insertar la ejecución `k`.
_Validates: Requirements 6.1, 6.2_

### Property 6: Integridad atómica ante fallo durante escritura/fsync o en os.replace()
*For any* archivo JSON válido ya persistido en `base_dir`, si ocurre un `OSError` tanto durante la escritura/`os.fsync()` del archivo temporal abierto como en `os.replace()`, el contenido en disco del archivo original permanece byte a byte idéntico y no queda ningún archivo `.tmp` residual en `base_dir`.
_Validates: Requirements 5.3, 5.4_
