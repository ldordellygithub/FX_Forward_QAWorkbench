# Design Document

## Overview

Este diseño especifica la capa de servicios de aplicación (`src/fxqa/services/`) de la **Fase 2 (P0)** de **FX Forward QA Workbench**: `ValidationService`, `ExecutionService`, `DefectService`, el cálculo de métricas ejecutivas del QA Dashboard (`DashboardMetrics`) y la carga/reinicio determinista del escenario de referencia `EUR/USD` (`seed_reference_scenario`). La capa de aplicación coordina el dominio puro (`src/fxqa/domain/`) con la persistencia a través exclusivamente de los contratos `Protocol` definidos en `src/fxqa/domain/ports.py` (`ADR-0002`), sin importar `streamlit`, `fxqa.repositories` ni `app.py`. Además, introduce extensiones estrictamente retrocompatibles en `models.py`, `rules.py`, `ports.py` y `json_repository.py` para soportar notas de defectos (`description <= 500`), timestamps UTC en defectos, nuevas excepciones tipadas y limpieza individual atómica por archivo (`ResettableRepository`, sujeto a `R-1`) sin romper ninguna de las 188 pruebas existentes de Fase 1.

## Architecture

```mermaid
flowchart TB
    subgraph Caller["Consumidores (Fase 2: Pytest · Fase 3: app.py)"]
        UI["Streamlit UI / Tests"]
    end

    subgraph AppLayer["Application Layer · src/fxqa/services/ (solo importa fxqa.domain + stdlib)"]
        VS["ValidationService<br/>(validation_service.py)<br/>BR-01..BR-07 + unicidad + parseo crudo"]
        ES["ExecutionService<br/>(execution_service.py)<br/>Cashflow + BR-08..BR-10 + append-only<br/>+ DashboardMetrics + seed/reset"]
        DS["DefectService<br/>(defect_service.py)<br/>Deduplicación activos + link retest PASS<br/>+ OPEN→IN_PROGRESS→RESOLVED"]
    end

    subgraph DomainLayer["Domain Layer · src/fxqa/domain/ (100 % stdlib)"]
        M["models.py<br/>FXForwardTrade · ValidationExecution<br/>QADefect · Excepciones FXQAError"]
        R["rules.py<br/>BR-01..BR-10 · parse_decimal_input<br/>classify_defect_severity · límites 64/500"]
        C["cashflow.py<br/>CashflowCalculator (Decimal)"]
        P["ports.py (Protocol)<br/>TradeRepository · ExecutionRepository<br/>DefectRepository · ResettableRepository"]
    end

    subgraph InfraLayer["Infrastructure Layer · src/fxqa/repositories/ (inyectada en composition root)"]
        JR["JsonRepository<br/>data/*.json o tmp_path<br/>escritura atómica por archivo os.replace()"]
    end

    UI --> VS
    UI --> ES
    UI --> DS
    ES --> DS
    VS --> R
    VS --> M
    VS --> P
    ES --> C
    ES --> R
    ES --> M
    ES --> P
    DS --> R
    DS --> M
    DS --> P
    JR -.->|implementa| P
```

### Flujo de secuencia: Validación `FAIL` → Deduplicación → Retest `PASS` → Cierre `RESOLVED`

```mermaid
sequenceDiagram
    actor QA as QA Analyst / Test
    participant ES as ExecutionService
    participant CF as CashflowCalculator
    participant R as Rules (BR-08..BR-10)
    participant ER as ExecutionRepository
    participant DS as DefectService
    participant DR as DefectRepository

    QA->>ES: run_validation("FX-EURUSD-0001", "111000.00", "0.01")
    ES->>CF: calculate(trade)
    CF-->>ES: CashflowResult(expected=110000.00)
    ES->>R: evaluate_cashflow_comparison(110000.00, 111000.00, 0.01)
    R-->>ES: ComparisonResult(FAIL, AMOUNT_MISMATCH, diff=1000.00)
    ES->>ER: append_execution(ValidationExecution(id="", FAIL, quant=0.01))
    ER-->>ES: ValidationExecution(id="EXE-0001")
    ES->>DS: record_failed_execution(EXE-0001)
    DS->>DR: list_defects(trade_id)
    Note over DS: Sin defecto activo (OPEN/IN_PROGRESS)<br/>para (FX-EURUSD-0001, AMOUNT_MISMATCH)
    DS->>R: classify_defect_severity(110000.00, 1000.00)
    R-->>DS: (CRITICAL, HIGH)
    DS->>DR: save_defect(QADefect(id="", OPEN, execution_ids=("EXE-0001",)))
    DR-->>DS: QADefect(id="DEF-0001", OPEN)
    DS-->>ES: DEF-0001
    ES-->>QA: ExecutionRunResult(EXE-0001, DEF-0001)

    QA->>DS: transition_status("DEF-0001", IN_PROGRESS)
    DS->>DR: save_defect(DEF-0001, IN_PROGRESS)

    QA->>ES: run_validation("FX-EURUSD-0001", "110000.00", "0.01")
    ES->>ER: append_execution(ValidationExecution(id="", PASS, rule_code="BR-10"))
    ER-->>ES: ValidationExecution(id="EXE-0002", PASS)
    ES->>DS: link_pass_retest(EXE-0002)
    Note over DS: Solo adjunta EXE-0002 a execution_ids,<br/>actualiza latest_execution_id y updated_at UTC.<br/>Conserva status, montos, severity y priority intactos.
    DS->>DR: save_defect(DEF-0001, execution_ids=("EXE-0001","EXE-0002"), latest="EXE-0002")

    QA->>DS: transition_status("DEF-0001", RESOLVED)
    DS->>ER: list_executions("FX-EURUSD-0001")
    Note over DS: Verifica EXE-0002 (PASS) posterior al último<br/>FAIL vinculado (EXE-0001) — fail-closed si falta
    DS->>DR: save_defect(DEF-0001, RESOLVED, latest="EXE-0002", updated_at=UTC)
```

### Architecture Views

Vistas de `docs/architecture/` y steering impactadas por esta spec (a actualizar junto con el código en la tarea de sincronización arquitectónica de `/spec-tasks`):

1. **Vista 4 · Componentes y regla de dependencias (`docs/architecture/diagrams.py` → `svg/04-componentes.svg`)**: actualizar el detalle de `ExecutionService` (incluye `DashboardMetrics` y `seed_reference_scenario`), `DefectService` (incluye `link_pass_retest` y `update_defect_details`) y `domain/ports.py` (añade puerto segregado `ResettableRepository`).
2. **Vista 5 · Secuencia (`docs/architecture/diagrams.py` → `svg/05-secuencia-validacion-y-retest.svg`)**: reflejar el vínculo explícito del retest `PASS` (`link_pass_retest`, sin mutar estado/montos/severidad) antes del cierre `IN_PROGRESS → RESOLVED` y el truncamiento seguro de `raw_input <= 500` en ejecuciones `INVALID`.
3. **Vista 6 · Modelo conceptual (`docs/architecture/diagrams.py` → `svg/06-modelo-conceptual.svg`)**: reflejar los atributos opcionales retrocompatibles de `QADefect` (`description`, `created_at`, `updated_at`) y la propiedad derivada `difference`.
4. **Alineación de steering (`.kiro/steering/tech.md` L77 y `.claude/rules/kiro-steering-tech.md`)**: actualizar el flujo crítico `2.1` para documentar que ante un `trade_id` inexistente `ExecutionService` lanza `TradeNotFoundError` sin persistir (alineándolo con `Req 3.1` y `D7`).

## Components and Interfaces

### 1. Extensiones retrocompatibles del dominio y persistencia (`src/fxqa/domain/` y `src/fxqa/repositories/`)

Reutiliza `src/fxqa/domain/models.py`, `src/fxqa/domain/rules.py`, `src/fxqa/domain/ports.py`, `src/fxqa/domain/__init__.py` y `src/fxqa/repositories/json_repository.py` con adiciones 100 % compatibles hacia atrás con Fase 1:

- **Responsabilidad:** Proveer las excepciones de aplicación/dominio, constantes de longitud, metadatos opcionales en `QADefect` y el puerto segregado de limpieza para el escenario de demo.
- **Cambios puntuales:**
  - `models.py`:
    - Nuevas excepciones (subclases de `FXQAError`): `TradeNotFoundError`, `DefectNotFoundError`, `InvalidDefectTransitionError`, `DefectValidationError`.
    - En `QADefect`: añade al final 3 campos con default retrocompatible (`description: str = ""`, `created_at: datetime | None = None`, `updated_at: datetime | None = None`).
      - `__post_init__` valida que `description` sea `str` con `len(description) <= 500`, y que `created_at` y `updated_at` sean `None` o `datetime` timezone-aware en UTC (`utcoffset() == timedelta(0)`); en caso contrario lanza `DefectValidationError`.
      - `@property def difference(self) -> Decimal`: devuelve `abs(self.expected_amount - self.actual_amount).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)` (consistente con `quantize_monetary` y `ADR-0003`).
  - `rules.py`: añade constantes `MAX_RAW_INPUT_LENGTH: int = 500` y `MAX_DESCRIPTION_LENGTH: int = 500`.
  - `ports.py`: mantiene sin alterar `TradeRepository`, `ExecutionRepository`, `DefectRepository`, `FXQARepository` y `RepositoryProtocol`, y añade:
    ```python
    @runtime_checkable
    class ResettableRepository(Protocol):
        """Puerto segregado para vaciar cada colección en demos y pruebas."""

        def clear_all(self) -> None: ...
    ```
  - `repositories/json_repository.py`:
    - Serializa/deserializa `description`, `created_at` y `updated_at` en `_serialize_defect` / `_deserialize_defect` (con retrocompatibilidad: si un JSON de Fase 1 omite estas claves, usa `""` y `None`; si un JSON manipulado dispara `DefectValidationError` al instanciar `QADefect`, `_deserialize_defect` la captura y traduce a `RepositoryCorruptionError`).
    - Implementa `clear_all(self) -> None` escribiendo atómicamente `[]` en cada archivo JSON individual (`trades.json`, `executions.json`, `defects.json`) mediante `_atomic_write_records` (atomicidad por archivo individual según `ADR-0004` y riesgo aceptado `R-1`).
- **Depende de:** Solo biblioteca estándar en `fxqa.domain` (100 % puro).

### 2. `ValidationService` (`src/fxqa/services/validation_service.py`)

- **Responsabilidad:** Orquestar el registro contractual y consulta de operaciones FX Forward (`BR-01`..`BR-07`), garantizando unicidad de `trade_id`, cuantización monetaria estricta (`ADR-0003`) y **0 `Trade` inválidos en el repositorio**.
- **Interfaz:**
  ```python
  class ValidationService:
      def __init__(self, trade_repo: TradeRepository) -> None: ...

      def register_trade(self, trade: FXForwardTrade) -> TradeRegistrationResult: ...

      def register_trade_from_raw(
          self,
          *,
          trade_id: str,
          base_currency: str,
          quote_currency: str,
          base_notional: str | Decimal,
          forward_rate: str | Decimal,
          trade_date: date | str,
          settlement_date: date | str,
          side: ForwardSide | str,
      ) -> TradeRegistrationResult: ...

      def list_trades(self) -> list[FXForwardTrade]: ...
      def get_trade(self, trade_id: str) -> FXForwardTrade | None: ...
  ```
- **Reglas estrictas de precedencia y cuantización (`register_trade` y `register_trade_from_raw`):**
  - `register_trade_from_raw` evalúa/parsea estrictamente en orden **`BR-01` (formato/longitud `trade_id`) → `BR-02` (`base_currency != quote_currency`) → `BR-03` (monedas en `SUPPORTED_CURRENCIES`) → `BR-04` (parseo `Decimal` de `base_notional`, rechazo `float`/`bool`, cuantización `quantize_monetary` a `0.01` `ROUND_HALF_UP` y verificación `notional_q > 0`) → `BR-05` (parseo `Decimal` de `forward_rate`, rechazo `float`/`bool`, `rate > 0`, preservando precisión exacta sin truncar a 2 decimales) → `BR-06` (parseo ISO `YYYY-MM-DD` rechazando `datetime`, verificación `settlement_date > trade_date`) → `BR-07` (`ForwardSide` o `"BUY_BASE"`/`"SELL_BASE"`) → unicidad `BR-01` (`trade_repo.exists_trade_id`)**.
  - `register_trade` ejecuta `validate_trade(trade)`, cuantiza `base_notional` con `quantize_monetary` verificando que el valor cuantizado siga siendo `> 0` (rechaza p. ej. `Decimal("0.001")` que cuantizado daría `Decimal("0.00")` bajo `BR-04`), conserva `forward_rate` exacto sin truncar, comprueba `exists_trade_id` (y captura defensivamente `DuplicateTradeError`) y persiste el `FXForwardTrade` normalizado vía `trade_repo.save_trade`.
- **Depende de:** `fxqa.domain.models`, `fxqa.domain.rules`, `fxqa.domain.ports.TradeRepository`.

### 3. `DefectService` (`src/fxqa/services/defect_service.py`)

- **Responsabilidad:** Gestionar apertura automática, deduplicación de defectos activos (`OPEN`/`IN_PROGRESS`), vínculo de retests `PASS` (sin mutar estado ni montos), transiciones de estado (`OPEN → IN_PROGRESS → RESOLVED`) y edición controlada de severidad, prioridad y descripción.
- **Interfaz:**
  ```python
  class DefectService:
      def __init__(
          self,
          defect_repo: DefectRepository,
          execution_repo: ExecutionRepository,
          *,
          clock: Callable[[], datetime] | None = None,
      ) -> None: ...

      def record_failed_execution(self, execution: ValidationExecution) -> QADefect: ...
      def link_pass_retest(self, execution: ValidationExecution) -> list[QADefect]: ...
      def transition_status(
          self, defect_id: str, new_status: DefectStatus
      ) -> QADefect: ...
      def update_defect_details(
          self,
          defect_id: str,
          *,
          severity: DefectSeverity | None = None,
          priority: DefectPriority | None = None,
          description: str | None = None,
      ) -> QADefect: ...
      def list_defects(
          self,
          *,
          trade_id: str | None = None,
          status: DefectStatus | None = None,
      ) -> list[QADefect]: ...
      def get_defect(self, defect_id: str) -> QADefect | None: ...
  ```
- **Guardas e invariantes clave:**
  - `record_failed_execution`: exige `execution.status is ExecutionStatus.FAIL`, `execution.execution_id != ""`, `execution.system_generated_quote_amount is not None` y `execution.difference is not None` (lanza `InvalidExecutionError` si se incumple). Al deduplicar un defecto activo (`OPEN`/`IN_PROGRESS`) para `(trade_id, rule_code)`: agrega `execution.execution_id` a `execution_ids` de forma idempotente (sin duplicar si ya está), actualiza `latest_execution_id`, `expected_amount`, `actual_amount` y `updated_at` UTC, **preservando intactos `severity`, `priority`, `description` y `created_at`**.
  - `link_pass_retest`: exige `execution.status is ExecutionStatus.PASS` y `execution.execution_id != ""` (lanza `InvalidExecutionError` si se incumple). Para cada defecto activo (`OPEN`/`IN_PROGRESS`) del mismo `trade_id`, agrega `execution.execution_id` a `execution_ids` (sin duplicar si ya existe), actualiza `latest_execution_id` y `updated_at` UTC, **preservando intactos `status`, `expected_amount`, `actual_amount`, `severity`, `priority`, `description` y `created_at`**.
  - `transition_status`: valida `OPEN → IN_PROGRESS` y `IN_PROGRESS → RESOLVED` (exigiendo retest `PASS` estrictamente posterior al último `FAIL` vinculado al defecto; *fail-closed* con `InvalidDefectTransitionError` si el `FAIL` no aparece en `ExecutionRepository` o no existe `PASS` posterior). Al cerrar en `RESOLVED`, adjunta el último retest `PASS` a `execution_ids` si faltaba, actualiza `latest_execution_id` al último retest `PASS` y actualiza `updated_at` UTC.
- **Depende de:** `fxqa.domain.models`, `fxqa.domain.rules`, `fxqa.domain.ports.{DefectRepository, ExecutionRepository}`.

### 4. `ExecutionService` (`src/fxqa/services/execution_service.py`)

- **Responsabilidad:** Orquestar ejecuciones y retests de cashflow en Testing Lab (`PASS`, `FAIL / AMOUNT_MISMATCH`, `INVALID` con `raw_input <= 500`), coordinar automáticamente con `DefectService`, calcular métricas ejecutivas del QA Dashboard (`DashboardMetrics`) y poblar/reiniciar de forma determinista el escenario sintético de referencia `EUR/USD`.
- **Interfaz:**
  ```python
  class ExecutionService:
      def __init__(
          self,
          trade_repo: TradeRepository,
          execution_repo: ExecutionRepository,
          defect_service: DefectService,
          *,
          calculator: CashflowCalculator | None = None,
          clock: Callable[[], datetime] | None = None,
      ) -> None: ...

      def run_validation(
          self,
          trade_id: str,
          system_generated_quote_amount: str | Decimal,
          tolerance: str | Decimal | None = None,
          *,
          raw_input: str | None = None,
      ) -> ExecutionRunResult: ...

      def list_executions(
          self, trade_id: str | None = None
      ) -> list[ValidationExecution]: ...
      def get_execution(self, execution_id: str) -> ValidationExecution | None: ...
      def get_dashboard_metrics(self) -> DashboardMetrics: ...

      def seed_reference_scenario(
          self,
          validation_service: ValidationService,
          *,
          reset: bool = False,
          resettable_repo: ResettableRepository | None = None,
      ) -> DemoSeedResult: ...
  ```
- **Detalles operativos clave:**
  - **Cuantización monetaria (`ADR-0003`):** antes de persistir una ejecución `PASS` o `FAIL`, cuantiza `system_generated_quote_amount` y `tolerance` con `quantize_monetary` para garantizar coincidencia exacta entre `ValidationExecution` y `QADefect.difference`.
  - **Manejo de `raw_input` (`Req 3.2`, `Req 3.3`):** si `status == ExecutionStatus.INVALID` y el llamador no pasó `raw_input`, construye automáticamente `raw_input = f"amount={system_generated_quote_amount!r}, tolerance={tolerance!r}"`. En **toda** ejecución (`PASS`, `FAIL` o `INVALID`) donde `raw_input is not None`, trunca determinísticamente a `raw_input[:MAX_RAW_INPUT_LENGTH]` (500 caracteres).
  - **Escenario de referencia `EUR/USD` (`seed_reference_scenario`, `Req 6.4`):**
    - Constantes deterministas fijas: `REFERENCE_TRADE_ID = "FX-EURUSD-0001"`, `EUR/USD`, `ForwardSide.BUY_BASE`, `base_notional = Decimal("100000.00")`, `forward_rate = Decimal("1.1000")`, `REFERENCE_TRADE_DATE = date(2026, 11, 28)`, `REFERENCE_SETTLEMENT_DATE = date(2027, 2, 28)`, `REFERENCE_SIMULATED_AMOUNT = Decimal("111000.00")`, `REFERENCE_TOLERANCE = Decimal("0.01")`.
    - **Con `reset=True`:** resuelve `target = resettable_repo if resettable_repo is not None else self._trade_repo`. Si `resettable_repo is None`, exige además que `self._trade_repo is self._execution_repo` y que `self._defect_service` comparta ese mismo repositorio (si no, lanza `TypeError` para evitar limpieza parcial); valida `isinstance(target, ResettableRepository)`, invoca `target.clear_all()` y siembra desde cero (`was_reset=True`).
    - **Con `reset=False` (idempotente):** si `REFERENCE_TRADE_ID` ya existe y tiene ejecuciones y defectos asociados (incluso si el defecto ya fue cerrado en `RESOLVED` o existen retests), **no escribe nada nuevo** y retorna `DemoSeedResult(trade=existing_trade, execution=existing_execs[0], defect=existing_defects[0], was_reset=False)`. Si el trade no existe, lo registra y ejecuta la validación inicial; si el trade existía sin ejecuciones/defectos iniciales, ejecuta una única vez la validación inicial sin duplicar el trade.
- **Depende de:** `fxqa.domain.models`, `fxqa.domain.rules`, `fxqa.domain.cashflow`, `fxqa.domain.ports.{TradeRepository, ExecutionRepository, ResettableRepository}`, `fxqa.services.defect_service.DefectService`, `fxqa.services.validation_service.ValidationService`.

### 5. Re-exportación pública (`src/fxqa/services/__init__.py`)

- **Responsabilidad:** Exponer la API pública de la capa de aplicación (`ValidationService`, `TradeRegistrationResult`, `ExecutionService`, `ExecutionRunResult`, `DashboardMetrics`, `DemoSeedResult`, `DefectService` y constantes `REFERENCE_TRADE_ID`, `REFERENCE_TRADE_DATE`, `REFERENCE_SETTLEMENT_DATE`, `REFERENCE_SIMULATED_AMOUNT`, `REFERENCE_TOLERANCE`) con `__all__` ordenado alfabéticamente.

## Data Models

### DTOs de respuesta en la capa de servicios (inmutables, `@dataclass(frozen=True)`)

```text
TradeRegistrationResult
├── is_valid: bool
├── status: ExecutionStatus                # PASS | INVALID
├── rule_code: str                         # "OK" | "BR-01".."BR-07"
├── explanation: str
└── trade: FXForwardTrade | None           # None cuando is_valid == False

ExecutionRunResult
├── execution: ValidationExecution         # Registro persistido con execution_id="EXE-NNNN"
├── cashflow: CashflowResult               # Cashflow esperado y patas BUY_BASE / SELL_BASE
├── defect: QADefect | None                # Defecto creado o actualizado si status == FAIL; si no, None
└── linked_defects: tuple[QADefect, ...]   # Defectos activos vinculados al retest si status == PASS

DashboardMetrics
├── total_trades: int
├── total_executions: int
├── pass_count: int
├── fail_count: int
├── invalid_count: int
├── pass_rate: Decimal                     # Decimal("0.00")..Decimal("100.00"), ROUND_HALF_UP
├── open_defects: int                      # Defectos en estado OPEN
├── in_progress_defects: int               # Defectos en estado IN_PROGRESS
├── resolved_defects: int                  # Defectos en estado RESOLVED
├── active_defects: int                    # open_defects + in_progress_defects
└── severity_distribution: Mapping[DefectSeverity, int]  # MappingProxyType inmutable sobre TODOS los defectos persistidos (siempre las 4 claves)

DemoSeedResult
├── trade: FXForwardTrade                  # FX-EURUSD-0001 (EUR/USD 100000.00 @ 1.1000 BUY_BASE)
├── execution: ValidationExecution         # Primera ejecución de referencia (FAIL / AMOUNT_MISMATCH)
├── defect: QADefect                       # Primer defecto de referencia (DEF-0001)
└── was_reset: bool
```

### Extensión retrocompatible de `QADefect` en `src/fxqa/domain/models.py`

```text
QADefect (frozen=True)
├── (11 campos existentes de Fase 1 sin cambiar orden ni tipos)
├── description: str = ""                  # Máx. 500 caracteres (MAX_DESCRIPTION_LENGTH)
├── created_at: datetime | None = None     # UTC aware cuando lo crea DefectService
├── updated_at: datetime | None = None     # UTC aware actualizado en cada mutación
└── @property difference -> Decimal        # abs(expected_amount - actual_amount) cuantizado 0.01 ROUND_HALF_UP
```

## Error Handling

| Situación | Detección | Respuesta | Reintento |
|---|---|---|---|
| Trade inválido (`BR-01`..`BR-07`), `float`/`bool`, `base_notional` cuantizado `<= 0` o fecha/decimal no parseable | Precedencia estricta `BR-01`..`BR-07` + `parse_decimal_input` / `quantize_monetary` / `validate_trade` en `ValidationService` | `TradeRegistrationResult(is_valid=False, status=INVALID, rule_code=..., trade=None)`; **0 escrituras** en repositorio | Sí, tras corregir datos de entrada |
| `trade_id` duplicado al registrar (`BR-01`) | `trade_repo.exists_trade_id()` o captura defensiva de `DuplicateTradeError` | `TradeRegistrationResult(is_valid=False, status=INVALID, rule_code="BR-01", trade=None)` sin sobrescribir el existente | Sí, con nuevo `trade_id` |
| Ejecución solicitada para `trade_id` inexistente | `trade_repo.get_trade(trade_id) is None` en `ExecutionService` | Lanza `TradeNotFoundError` explícito; **0 escrituras** en `ExecutionRepository` ni `DefectRepository` | Sí, tras registrar el trade |
| Importe simulado o tolerancia inválidos en Testing Lab (`BR-08`/`BR-09`, texto corrupto, `float`/`bool`, `< 0`, `NaN`/`Infinity`) | `parse_decimal_input` o `evaluate_cashflow_comparison` en `ExecutionService` | Persiste `ValidationExecution(status=INVALID, rule_code="BR-08"\|"BR-09", difference=None, raw_input=auto/truncado<=500)` y retorna `ExecutionRunResult(defect=None)`; **no crea defecto** | Sí, nueva ejecución (historial intacto) |
| `raw_input` > 500 caracteres en cualquier ejecución de Testing Lab | `len(raw_input) > MAX_RAW_INPUT_LENGTH` en `ExecutionService` | Trunca determinísticamente a los primeros 500 caracteres antes de persistir `ValidationExecution` | No requiere reintento |
| Llamada directa a `record_failed_execution` con ejecución no-`FAIL`/sin ID, o `link_pass_retest` con ejecución no-`PASS`/sin ID | Guardas defensivas al inicio de `DefectService` | Lanza `InvalidExecutionError` sin persistir cambios | No (corregir invocación) |
| Transición ilegal de defecto (`OPEN → RESOLVED`, `RESOLVED → *`, `IN_PROGRESS → OPEN`, cierre sin retest `PASS` posterior al último `FAIL` vinculado, o `FAIL` ausente en historial) | Máquina de estados y verificación *fail-closed* de historial en `DefectService.transition_status` | Lanza `InvalidDefectTransitionError` sin modificar el defecto persistido | Sí, tras ejecutar retest `PASS` o seguir la secuencia `OPEN → IN_PROGRESS → RESOLVED` |
| Edición de `defect_id` inexistente | `defect_repo.get_defect(defect_id) is None` | Lanza `DefectNotFoundError` | No (corregir ID) |
| `description` > 500 caracteres, no-`str`, timestamp no-UTC o enum inválido en `QADefect` / `update_defect_details` | Validación defensiva en `QADefect.__post_init__` y `DefectService` | Lanza `DefectValidationError` sin modificar el defecto persistido | Sí, con texto ≤ 500 caracteres y tipos válidos |
| `defects.json` manipulado con `description > 500` o timestamp no-UTC en disco | Captura de `DefectValidationError` en `JsonRepository._deserialize_defect` | Traduce a `RepositoryCorruptionError` sin sobrescribir el archivo dañado | Sí, tras reparar JSON |
| `seed_reference_scenario(..., reset=True)` sin `ResettableRepository` o con puertos separados sin `resettable_repo` explícito | Validación de protocolo y unicidad de instancia en `ExecutionService` | Lanza `TypeError` explícito sin dejar limpieza parcial | Sí, inyectando un `ResettableRepository` |
| Límite de 500 registros o archivo JSON corrupto en infraestructura | Excepciones `StorageLimitExceededError` / `RepositoryCorruptionError` propagadas desde el puerto | Se propagan sin tragarse silenciosamente para que la UI muestre alerta accionable | Sí, tras reiniciar sesión demo o reparar JSON |

## Testing Strategy

- **Unitarias (`tests/unit/` con repositorio en memoria puro `InMemoryFXQARepository`, 0 I/O de disco):**
  - `tests/unit/test_validation_service.py`: registro válido `BUY_BASE`/`SELL_BASE`, parseo crudo de strings/fechas/`Decimal`, cuantización de `base_notional` (incluyendo rechazo de `0.001` cuantizado a `0.00`), preservación exacta de `forward_rate`, rechazo de `float`/`bool`, precedencia estricta `BR-01`..`BR-07`, duplicado `BR-01` (`Req 1.1`..`1.5`, `NFR-4`, `Property 1`).
  - `tests/unit/test_defect_service.py`: apertura automática con severidad/prioridad `ADR-0005`, deduplicación en `OPEN` e `IN_PROGRESS` (preservando `severity`/`priority`/`description`/`created_at` e idempotencia en `execution_ids`), `link_pass_retest` (verificando que no altera `status`, `actual_amount`, `expected_amount`, `severity`, `priority`, `description`), apertura de nuevo defecto `OPEN` tras `RESOLVED`, matriz completa de transiciones permitidas/prohibidas, cierre bloqueado cuando hay un `FAIL` más reciente que un `PASS` previo y caso *fail-closed* si el `FAIL` no está en el repositorio, guardas `InvalidExecutionError`, edición de `severity`/`priority`/`description` y rechazo de `description > 500` / `defect_id` inexistente (`Req 4.1`..`4.4`, `Req 5.1`..`5.5`, `NFR-4`, `Property 3`, `Property 4`).
  - `tests/unit/test_execution_service.py`: `PASS` (incluyendo borde `0.01 <= 0.01`, `DEFAULT_TOLERANCE`, `rule_code="BR-10"` y cuantización a `0.01`), `FAIL / AMOUNT_MISMATCH` en escenario `EUR/USD`, `TradeNotFoundError`, evidencia `INVALID` (`BR-08`, `BR-09`, texto no parseable, `float`, derivación automática de `raw_input` cuando es `None`, truncamiento a 500 en `INVALID` y en `PASS`/`FAIL`), retests *append-only*, `DashboardMetrics` (denominador excluye `INVALID`, `0/0 -> 0.00`, inmutabilidad `MappingProxyType`, `severity_distribution` sobre todos los defectos incluso tras `RESOLVED`) y `seed_reference_scenario` (idempotente antes y después de `RESOLVED`, `reset=True`, rechazo `TypeError` si puertos separados sin `resettable_repo`) (`Req 2.1`..`2.5`, `Req 3.1`..`3.4`, `Req 6.1`..`6.4`, `Property 2`, `Property 5`).
  - `tests/unit/test_services_architecture.py`: verificación AST de todos los módulos en `src/fxqa/services/*.py` asegurando 0 imports de `streamlit`, `fxqa.repositories`, `json`, `os`, `pathlib`, `tempfile` o `app` (`Req 7.1`, `NFR-3`).
- **Integración (`tests/integration/test_services_integration.py` contra `JsonRepository` real en `tmp_path`, 0 mocks, sin tocar `data/`):**
  - Automatización explícita y etiquetada de los **12 escenarios clave de QA** de punta a punta contra disco real en `tmp_path`, verificando persistencia atómica, round-trip y retrocompatibilidad de `QADefect` (`description`/`created_at`/`updated_at` y `RepositoryCorruptionError` ante `description > 500` en JSON), `clear_all()`, `seed_reference_scenario(reset=True)`, verificación de que `data/` del repositorio nunca se crea ni modifica, y latencia `NFR-2` (`< 100 ms` estricto en memoria; mediana de 5 corridas `< 100 ms` local y `< 500 ms` cuando `os.getenv("CI")` está activo sobre `JsonRepository` real con múltiples `os.fsync()`) (`Req 7.2`, `Req 7.3`, `NFR-1`, `NFR-2`).
- **Propiedades deterministas (`Property 1`..`Property 5`):**
  - Pruebas parametrizadas y generadores deterministas (semilla fija con `random.Random`, sin añadir dependencias fuera de `requirements.txt`) validando las 5 invariantes de `Correctness Properties`.
- **Trazabilidad y cobertura:**
  - Todas las pruebas etiquetadas con `@pytest.mark.req("fase-2-servicios-de-aplicacion:<id>")`, cobertura medida con `.venv/bin/pytest --cov=src/fxqa --cov-report=term-missing` (`≥ 80 %` en `src/fxqa/domain/` y `src/fxqa/services/`), `mypy src/fxqa`, `ruff check`, `ruff format --check` y `kspec trace check` (`Req 7.4`, `NFR-1`, `NFR-3`).

## Decisions

### D1. Cohesión de los 3 servicios aprobados sin crear módulos extra innecesarios
- **Contexto:** `requirements.md` incorpora métricas del QA Dashboard (`Req 6.1`..`6.3`) y *seed/reset* del escenario de referencia `EUR/USD` (`Req 6.4`), mientras `structure.md` define exactamente 3 módulos en `src/fxqa/services/` (`validation_service.py`, `execution_service.py`, `defect_service.py`) bajo la regla de no inventar capas ni archivos "por si acaso".
- **Decisión:** Exponer `get_dashboard_metrics()` y `seed_reference_scenario(...)` como métodos cohesionados de `ExecutionService` (el único servicio que ya coordina los 3 repositorios/servicios: `TradeRepository`, `ExecutionRepository` y `DefectService`), con DTOs inmutables `DashboardMetrics` (usando `MappingProxyType` para `severity_distribution` sobre todos los defectos persistidos) y `DemoSeedResult` con fechas fijas (`2026-11-28` / `2027-02-28`) e idempotencia estricta incluso tras cierre `RESOLVED`.
- **Alternativas descartadas:** Crear un cuarto módulo `dashboard_service.py` y un quinto `demo_seed_service.py`: fragmentaría responsabilidades triviales de agregación y contradiría el árbol mínimo de `structure.md`. Usar `date.today()` en el fixture: rompería el determinismo entre días.
- **Consecuencias:** `src/fxqa/services/` conserva exactamente los 3 módulos previstos en `structure.md` y Vista 4, y `app.py` en Fase 3 solo invoca métodos de servicio ya probados.

### D2. Extensiones retrocompatibles de `QADefect` y puerto segregado `ResettableRepository`
- **Contexto:** En Fase 1, `QADefect` tiene 11 campos sin `description`/`created_at`/`updated_at`, y `tests/unit/test_models_and_ports.py` valida un stub en memoria de 10 métodos contra `isinstance(stub, FXQARepository)`. En Fase 2 se requieren notas editables (`description <= 500`), timestamps UTC en defectos y soporte de `reset=True` para la demo sin que `services/` importe `json_repository.py`.
- **Decisión:** (a) Añadir `description: str = ""`, `created_at: datetime | None = None` y `updated_at: datetime | None = None` al final de `QADefect` con defaults retrocompatibles, validación en `__post_init__` (`DefectValidationError`, traducida a `RepositoryCorruptionError` al leer JSON corrupto) y `@property def difference(self) -> Decimal` cuantizada a `0.01` `ROUND_HALF_UP`; (b) añadir `ResettableRepository` (`clear_all() -> None`) como protocolo segregado en `src/fxqa/domain/ports.py` e implementarlo en `JsonRepository` vaciando atómicamente cada archivo JSON por separado (sujeto a `R-1`).
- **Alternativas descartadas:** Añadir `clear_all()` directamente a `FXQARepository`: rompería el test existente de Fase 1 `test_repository_protocols_structural_subtyping_and_domain_exports` y violaría ISP. Crear un `QADefectV2` separado: duplicaría modelos y serializadores innecesariamente.
- **Consecuencias:** Cero regresiones sobre las 188 pruebas de Fase 1; cualquier `defects.json` de Fase 1 sigue siendo legible por `JsonRepository`; `services/` mantiene 0 imports de `repositories/`. *(No cambia decisiones de `ADR-0002`..`ADR-0005`; no requiere nuevo ADR.)*

### D3. Criterio determinista *fail-closed* de retest `PASS` posterior al último `FAIL` para cerrar un defecto
- **Contexto:** `ADR-0005` y `Req 5.2`–`5.3` exigen al menos un retest `PASS` posterior al fallo antes de pasar de `IN_PROGRESS` a `RESOLVED`. En pruebas rápidas dos ejecuciones pueden compartir el mismo microsegundo, o un defecto puede haber recibido `FAIL (#1) → PASS (#2) → FAIL (#3)` antes de intentar cerrarlo.
- **Decisión:** Verificar en `ExecutionRepository.list_executions(defect.trade_id)` (lista estrictamente *append-only* en orden cronológico) la posición del último `FAIL` vinculado al defecto (`latest_fail_idx`, buscando en `defect.execution_ids` y como respaldo `defect.initial_execution_id`). Si `latest_fail_idx is None` (historial incoherente o ausente), el sistema aplica política **fail-closed** lanzando `InvalidDefectTransitionError`. Si existe, exige al menos una ejecución `PASS` con índice `idx > latest_fail_idx`. Al cerrar en `RESOLVED`, adjunta el último retest `PASS` a `defect.execution_ids` si faltaba, actualiza `latest_execution_id` a dicho `PASS` y `updated_at` UTC.
- **Alternativas descartadas:** Comparar únicamente `pass_exe.executed_at > fail_exe.executed_at`: vulnerable a empates de reloj en tests rápidos. Aceptar cualquier `PASS` histórico del trade: permitiría cerrar un defecto basándose en un `PASS` previo a una regresión posterior.
- **Consecuencias:** Cierre 100 % determinista, libre de condiciones de reloj y auditable ante múltiples ciclos fallo/retest.

### D4. Política diferenciada para tope de 500 caracteres (`raw_input` vs `description`)
- **Contexto:** `tech.md` y `Req 3.3`/`Req 5.5` acotan tanto `raw_input` (evidencia de entrada en Testing Lab) como `description` (nota del analista en Defect Management) a un máximo de 500 caracteres para proteger sesiones públicas (`ADR-0006`).
- **Decisión:** En `ExecutionService`, cuando `status == INVALID` y `raw_input is None` se construye automáticamente la representación textual de la entrada; y en **cualquier** ejecución (`PASS`, `FAIL` o `INVALID`) donde `raw_input` supere `MAX_RAW_INPUT_LENGTH` (500), se **trunca determinísticamente** a los primeros 500 caracteres (`raw_input[:500]`). En `DefectService.update_defect_details` y `QADefect.__post_init__`, `description` superior a `MAX_DESCRIPTION_LENGTH` (500) se **rechaza** con `DefectValidationError` para no truncar silenciosamente el análisis del usuario.
- **Alternativas descartadas:** Rechazar `raw_input > 500` con excepción sin guardar: impediría registrar evidencias `INVALID` en el dashboard ante entradas malformadas largas. Truncar `description` silenciosamente: causaría pérdida silenciosa de notas del analista.
- **Consecuencias:** Protección anti-abuso uniforme (`≤ 500` caracteres por campo) combinada con la mejor semántica para cada flujo.

### D5. Normalización de `rule_code = "BR-10"` en ejecuciones `PASS` y cuantización monetaria en servicios
- **Contexto:** En Fase 1, `evaluate_cashflow_comparison` (`src/fxqa/domain/rules.py`) emite `rule_code = "OK"` cuando `difference <= tolerance` y cuantiza internamente `generated`/`tolerance` sin retornarlos en `ComparisonResult`, mientras `Req 2.2` exige `rule_code = "BR-10"` en `ValidationExecution` y `ADR-0003` exige importes monetarios cuantizados a `0.01` (`ROUND_HALF_UP`).
- **Decisión:** Mantener `evaluate_cashflow_comparison` intacta (cero cambios disruptivos en Fase 1); en `ExecutionService` normalizar `rule_code = "BR-10"` para ejecuciones `PASS` y cuantizar `system_generated_quote_amount` y `tolerance` con `quantize_monetary` antes de persistir `ValidationExecution`; y en `ValidationService` cuantizar `base_notional` a `0.01` verificando `> 0` (conservando `forward_rate` exacto sin truncar).
- **Alternativas descartadas:** Cambiar `rules.py` para retornar `"BR-10"` o alterar la firma de `ComparisonResult`: rompería pruebas unitarias aprobadas de Fase 1 innecesariamente.
- **Consecuencias:** Retrocompatibilidad total con Fase 1, consistencia exacta entre `ValidationExecution.difference` y `QADefect.difference`, y trazabilidad explícita `BR-10` / `AMOUNT_MISMATCH` / `BR-08` / `BR-09`.

### D6. Reloj UTC inyectable en `ExecutionService` y `DefectService`
- **Contexto:** Las ejecuciones y defectos registran timestamps UTC ISO 8601 (`executed_at`, `created_at`, `updated_at`), y las pruebas unitarias deben ser 100 % deterministas.
- **Decisión:** Aceptar un parámetro opcional `clock: Callable[[], datetime] | None = None` (por defecto `lambda: datetime.now(UTC)`) validando que el `datetime` devuelto sea UTC aware.
- **Alternativas descartadas:** Parchear globalmente `datetime.now` con *monkeypatching* o librerías externas (`freezegun`): viola la política de dependencias mínimas (`requirements.txt`).
- **Consecuencias:** Pruebas deterministas sin mocks invasivos ni dependencias nuevas.

### D7. Armonización de contratos `PASS` → `link_pass_retest` y `trade_id` inexistente (`TradeNotFoundError`)
- **Contexto:** `Req 2.2` indica que una ejecución `PASS` no crea ni modifica defectos abiertos, mientras `Req 4.3` exige vincular el `execution_id` del retest `PASS` en `execution_ids` y `latest_execution_id` del defecto activo. Por otro lado, `.kiro/steering/tech.md` L77 mencionaba devolver `INVALID` ante `trade_id` inexistente, mientras `Req 3.1` exige `TradeNotFoundError` sin persistir.
- **Decisión:** (a) Precisar que un `PASS` **nunca crea defectos ni altera `status`, `expected_amount`, `actual_amount`, `severity`, `priority` ni `description`** de defectos activos, limitándose únicamente a adjuntar la evidencia del retest en `execution_ids`, `latest_execution_id` y `updated_at` UTC vía `link_pass_retest`; (b) mantener `TradeNotFoundError` en `ExecutionService` (contrato más limpio al no existir `TradeSnapshot` ni `CashflowResult` para un trade inexistente) y sincronizar `.kiro/steering/tech.md` L77 durante la implementación de la spec.
- **Alternativas descartadas:** No vincular retests `PASS` en `execution_ids`: rompería `Req 4.3` y `ADR-0005`. Devolver `ValidationExecution(INVALID)` sin `TradeSnapshot`: violaría los invariantes del modelo `ValidationExecution` de Fase 1.
- **Consecuencias:** Contrato 100 % coherente entre `Req 2.2`, `Req 4.3`, `Req 3.1`, `ADR-0005` y `tech.md`.

## Principles Check

Revisión del diseño contra los seis pilares de Well-Architected calibrados al perfil **sin nube IaaS productiva / demo gratuita US\$ 0/mes / criticidad baja** de `tech.md` y las reglas del proyecto:

| Principio | Cumple | Evidencia o justificación |
|---|---|---|
| **Excelencia operativa** · IaC con etiquetas `Environment`, `Project` y `Owner` (minúsculas en Google Cloud); se despliega y se revierte sin pasos manuales | N/A | Perfil sin infraestructura cloud IaaS ni recursos provisionados (`tech.md`, `ADR-0001`); el código vive en Git con CI automático de 6 checks y despliegue declarativo desde `main` (`ADR-0006`). |
| **Excelencia operativa** · cada modo de fallo nuevo tiene métrica, alerta y runbook | ✅ | Cada fallo de negocio produce estado trazable (`INVALID`/`FAIL`) reflejado en `DashboardMetrics` (`pass_count`, `fail_count`, `invalid_count`, `open_defects`, `active_defects`) y excepciones tipadas accionables (`TradeNotFoundError`, `InvalidDefectTransitionError`, `DefectNotFoundError`, `DefectValidationError`); monitoreo 24/7 externo queda como riesgo aceptado `R-4`. |
| **Seguridad** · entrada externa validada; secretos fuera del código, los logs y git | ✅ | Validación estricta en borde en `ValidationService` (`BR-01`..`BR-07`, rechazo `float`/`bool`, `trade_id <= 64`), `ExecutionService` (`BR-08`/`BR-09`, `raw_input <= 500` en toda ejecución, `D4`) y `DefectService` (`description <= 500`, enums validados); 100 % datos sintéticos y 0 secretos. |
| **Seguridad** · mínimo privilegio (sin `*`); datos cifrados en reposo y en tránsito | N/A | Sin IAM/cuentas cloud ni cifrado de aplicación sobre datos sintéticos locales/efímeros (riesgos aceptados `R-2` y `R-5` en `tech.md`; HTTPS gestionado por Streamlit Cloud en Fase 3). |
| **Fiabilidad** · timeouts, reintentos e idempotencia ante fallos de dependencias; se mantienen el RTO y el RPO del perfil | ✅ | Deduplicación idempotente de defectos activos (`DefectService.record_failed_execution` y `link_pass_retest`), *seeding* idempotente incluso tras `RESOLVED` (`seed_reference_scenario`), historial estrictamente *append-only*, política *fail-closed* en `D3` y escritura atómica por archivo `os.replace()` en `JsonRepository` (`clear_all` incluido); ausencia de ACID multi-archivo documentada en `R-1`. |
| **Eficiencia del rendimiento** · recursos elegidos y dimensionados con datos; cumple los NFR de latencia | ✅ | Agregaciones y búsquedas en memoria lineal $O(n)$ sobre el tope acotado de 500 registros por archivo JSON, verificado en prueba cronometrada `< 100 ms` en memoria y mediana local `< 100 ms` (`< 500 ms` en CI) sobre `JsonRepository` (`NFR-2`). |
| **Optimización de costos** · la opción más económica que cumple; impacto en el presupuesto de `tech.md` | ✅ | 0 dependencias nuevas en `requirements.txt`, 100 % biblioteca estándar Python + dominio propio; coste mantenido en US\$ 0/mes. |
| **Sostenibilidad** · sin recursos ociosos (escala con la demanda o a cero); retención mínima de datos | ✅ | Ejecución estrictamente bajo demanda sin procesos en segundo plano ni copias redundantes de datasets; tope de 500 registros y acotamiento de textos a 500 caracteres. |
| **Calidad** · cobertura ≥ 80 % de la lógica de negocio; simplicidad, sin abstracciones "por si acaso" | ✅ | Exactamente los 3 servicios de `structure.md` (`D1`), cobertura objetivo `≥ 80 %` en `src/fxqa/services/` verificada con `pytest-cov`, `mypy` y `ruff` en verde (`NFR-1`, `NFR-3`). |
| **Precisión financiera (`ADR-0003`)** · 100 % `Decimal` (`ROUND_HALF_UP`, `0.01`), cero `float`, `forward_rate` exacto | ✅ | `ValidationService` y `ExecutionService` parsean entradas vía `parse_decimal_input` (rechazando `float`/`bool`), cuantizan importes monetarios a `0.01` conservando `forward_rate` exacto (`D5`), delegan en `CashflowCalculator` y calculan `pass_rate` y `QADefect.difference` en `Decimal` puro (`ROUND_HALF_UP` a `0.01`). |
| **Separación de capas (`ADR-0002` / `structure.md`)** · `services/` importa solo `fxqa.domain` y stdlib | ✅ | Todos los servicios dependen únicamente de `fxqa.domain.ports` (`TradeRepository`, `ExecutionRepository`, `DefectRepository`, `ResettableRepository`); verificado con prueba AST dedicada (`Req 7.1`, `NFR-3`). |
| **Honestidad de producto (`AGENTS.md`)** · datos sintéticos, sin afirmaciones de integración Murex MX.3 | ✅ | Escenario de referencia `FX-EURUSD-0001` explícitamente sintético con fechas deterministas fijas; cero referencias o clientes externos a Murex MX.3. |

## Requirements Traceability

| Requisito | Componentes que lo cubren | Decisiones |
|---|---|---|
| 1 | `ValidationService`, `TradeRegistrationResult`, `fxqa.domain.rules`, `fxqa.domain.ports.TradeRepository` | D1, D5, ADR 0002, ADR 0003 |
| 2 | `ExecutionService`, `ExecutionRunResult`, `CashflowCalculator`, `DefectService`, `fxqa.domain.ports.ExecutionRepository` | D1, D5, D6, D7, ADR 0003, ADR 0004 |
| 3 | `ExecutionService`, `TradeNotFoundError`, `ValidationExecution`, `fxqa.domain.rules` (`MAX_RAW_INPUT_LENGTH`) | D4, D6, D7, ADR 0005 |
| 4 | `DefectService`, `QADefect`, `classify_defect_severity`, `fxqa.domain.ports.DefectRepository` | D2, D6, D7, ADR 0005 |
| 5 | `DefectService`, `QADefect`, `InvalidDefectTransitionError`, `DefectNotFoundError`, `DefectValidationError`, `JsonRepository` | D2, D3, D4, ADR 0005 |
| 6 | `ExecutionService` (`get_dashboard_metrics`, `seed_reference_scenario`), `DashboardMetrics`, `DemoSeedResult`, `ResettableRepository`, `JsonRepository.clear_all` | D1, D2, ADR 0003, ADR 0006 |
| 7 | `src/fxqa/services/__init__.py`, `ValidationService`, `ExecutionService`, `DefectService`, suite de 12 escenarios y prueba AST | D1, ADR 0002 |
| NFR-1 | Suite unitaria (`InMemoryFXQARepository`) e integración (`JsonRepository` en `tmp_path`) con `pytest-cov` | D1, D6 |
| NFR-2 | `ValidationService`, `ExecutionService`, `DefectService`, `JsonRepository` (benchmark `< 100 ms` memoria / mediana local) | D1, ADR 0004 |
| NFR-3 | `src/fxqa/services/`, `src/fxqa/domain/`, `src/fxqa/repositories/` (`mypy`, `ruff`, prueba AST) | D1, D2, ADR 0002 |
| NFR-4 | `ValidationService`, `ExecutionService`, `DefectService`, `fxqa.domain.rules` (`MAX_TRADE_ID_LENGTH`, `MAX_RAW_INPUT_LENGTH`, `MAX_DESCRIPTION_LENGTH`) | D4, ADR 0003, ADR 0006 |

## Correctness Properties

### Property 1: Cero trades inválidos o duplicados persistidos
*For any* combinación de parámetros contractuales (tipados o crudos en texto) que incumpla alguna regla `BR-01`..`BR-07`, incluya un `float`/`bool`, tenga `base_notional` cuantizado a `0.00` o repita un `trade_id` ya registrado, `ValidationService` devuelve `TradeRegistrationResult(is_valid=False, status=ExecutionStatus.INVALID, trade=None)` y el conjunto `list_trades()` permanece idéntico al previo a la llamada.
_Validates: Requirements 1.2, 1.3, 1.4_

### Property 2: Historial estrictamente append-only e inmutable de ejecuciones
*For any* secuencia de $k \ge 1$ invocaciones de `ExecutionService.run_validation` sobre trades existentes (mezclando resultados `PASS`, `FAIL` e `INVALID`), `list_executions()` crece exactamente en $+1$ registro por invocación con identificadores `EXE-NNNN` únicos, y cada ejecución previamente registrada conserva exactamente los mismos valores en todos sus campos.
_Validates: Requirements 2.1, 2.5, 3.2, 3.4_

### Property 3: Unicidad de defecto activo y aislamiento tras resolución
*For any* combinación `(trade_id, rule_code)`, después de cualquier secuencia de ejecuciones `FAIL`, existe como máximo un `QADefect` en estado activo (`OPEN` o `IN_PROGRESS`) cuya tupla `execution_ids` contiene en orden todas las ejecuciones `FAIL` asociadas desde su apertura sin duplicados; y si dicho defecto se cierra en `RESOLVED`, un nuevo `FAIL` posterior deja intacto el defecto `RESOLVED` y crea exactamente un nuevo `QADefect` en estado `OPEN` con nuevo `defect_id`.
_Validates: Requirements 4.1, 4.2, 4.4_

### Property 4: Máquina de estados estricta y cierre respaldado por retest `PASS`
*For any* `QADefect` persistido y cualquier estado destino solicitado, `DefectService.transition_status` solo muta el defecto en los casos `OPEN → IN_PROGRESS` y `IN_PROGRESS → RESOLVED` (únicamente cuando existe al menos una `ValidationExecution` con `status == PASS` para el mismo `trade_id` registrada después del último `FAIL` vinculado al defecto); en cualquier otro caso (incluida la ausencia del `FAIL` en historial) lanza `InvalidDefectTransitionError` y el defecto en repositorio permanece sin cambios.
_Validates: Requirements 5.1, 5.2, 5.3_

### Property 5: Invariante de `pass_rate` en métricas del QA Dashboard
*For any* multiconjunto de ejecuciones con $P$ `PASS`, $F$ `FAIL` e $I$ `INVALID`, `ExecutionService.get_dashboard_metrics().pass_rate` es un `Decimal` cuantizado a `Decimal("0.01")` en el rango `[Decimal("0.00"), Decimal("100.00")]`, igual a `Decimal("0.00")` cuando $P + F = 0$, e invariante ante la inserción de cualquier cantidad adicional de ejecuciones `INVALID`.
_Validates: Requirements 6.1, 6.2, 6.3_
