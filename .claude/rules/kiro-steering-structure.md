<!-- Generado por kspec desde .kiro/steering/structure.md. No lo edites aquí: edita el original. -->

# Estructura y convenciones — FX Forward QA Workbench

> Estados: **Decidido** *(Confirmada)* salvo que se marque *Propuesto* *(Supuesto de diseño)*. Las propuestas se
> confirman en la primera spec o en un ADR.

## Organización de carpetas

Árbol **destino** del MVP (estado actual del repositorio: fundación Kiro en `.kiro/`, `AGENTS.md`, `.cursorignore`, `.gitignore`, `.venv/` y documentación arquitectónica en `docs/`; el código en `app.py`, `src/`, `data/` y `tests/` se creará únicamente a partir de las specs aprobadas):

```text
fx-forward-qa-workbench/
├── app.py                        # Punto de entrada Streamlit (Presentation Layer + composition root)
├── requirements.txt              # Dependencias mínimas del MVP (Python 3.11)
├── README.md                     # Documentación de uso local, alcance, reglas y limitaciones
├── pytest.ini                    # Configuración de Pytest (--strict-markers y marcador req)
├── .gitignore                    # Exclusiones Git (.venv, .env, caché, artefactos temporales)
├── .cursorignore                 # Archivos sensibles excluidos de lectura por agentes
├── AGENTS.md                     # Reglas de ingeniería y flujo Kiro para agentes
├── src/
│   └── fxqa/
│       ├── __init__.py
│       ├── domain/               # Modelos, reglas BR-01..BR-10, calculadora de cashflow y puertos Protocol (sin I/O ni UI)
│       │   ├── __init__.py
│       │   ├── models.py         # Trade, CashflowLeg, ExecutionResult, Defect, Enums
│       │   ├── rules.py          # Reglas contractuales y de comparación (BR-01..BR-10)
│       │   ├── cashflow.py       # Cálculo Decimal de importe esperado y patas de intercambio
│       │   └── ports.py          # Contratos Protocol de repositorio (solo typing + models)
│       ├── services/             # Casos de uso / Application Layer (orquestación y transacciones de negocio)
│       │   ├── __init__.py       # Paquete explícito de servicios
│       │   ├── validation_service.py
│       │   ├── execution_service.py
│       │   └── defect_service.py
│       ├── repositories/         # Infrastructure Layer (implementación de persistencia atómica JSON)
│       │   ├── __init__.py
│       │   └── json_repository.py
│       └── ui/                   # Presentation Support (configuración pura, presentadores sin float, guía contextual y 5 vistas Streamlit)
│           ├── __init__.py
│           ├── runtime.py        # Resolución FXQA_* (default session_temp), AppContainer y logging
│           ├── presenters.py     # Formateo Decimal exacto, filtros, disclaimer y mapeo seguro de errores
│           ├── guide.py          # Guías contextuales por vista, tooltips nativos y recorrido QA vivo (0 float)
│           └── views.py          # 5 vistas Streamlit (solo st.text_input para montos/tasas/tolerancias)
├── .streamlit/                   # Configuración de endurecimiento UI (showErrorDetails = "none", sin telemetría)
│   └── config.toml
├── data/                         # Persistencia local sintética (creada en ejecución/demos)
│   ├── trades.json
│   ├── executions.json
│   └── defects.json
├── tests/                        # Pirámide de pruebas locales
│   ├── unit/                     # Dominio y servicios con repositorios en memoria
│   ├── integration/              # Servicios + JsonRepository real sobre tmp_path
│   └── ui/                       # Pruebas de interfaz con Streamlit AppTest
├── reports/                      # Exportaciones CSV (P1) y reportes de cobertura locales
├── docs/
│   ├── adr/                      # Decisiones de arquitectura (NNNN-titulo-en-kebab-case.md)
│   ├── architecture/             # Diagramas como código (README con índice de vistas)
│   └── traceability.md           # Matriz de trazabilidad generada (kspec trace); no se edita a mano
├── .github/                      # CI de specs/pruebas y plantilla de PR (generados en /git-strategy y /ci-setup)
└── .kiro/                        # Steering, specs y hooks
```

No se crearán capas, abstracciones ni archivos vacíos sin necesidad demostrable; la capa de presentación se mantiene acotada a `app.py` (composition root) y los cuatro módulos cohesivos de `src/fxqa/ui/` (`runtime.py`, `presenters.py`, `guide.py`, `views.py`).

## Regla de dependencias

Un import que viole esta tabla es un error de diseño.

| Capa | Ruta | Puede importar | Nunca importa |
| --- | --- | --- | --- |
| Domain | `src/fxqa/domain/` | Solo biblioteca estándar (`dataclasses`, `enum`, `decimal`, `datetime`, `typing`) | `services`, `repositories`, `ui`, `streamlit`, `json`, `pathlib` de disco, librerías UI/I/O |
| Application | `src/fxqa/services/` | `fxqa.domain` (modelos, reglas, cashflow y `ports.py`) y biblioteca estándar | `streamlit`, `fxqa.repositories`, `fxqa.ui`, `app.py`, detalles de formato visual |
| Infrastructure | `src/fxqa/repositories/` | `fxqa.domain` (`models`, `rules` y `ports.py`) y biblioteca estándar (`json`, `pathlib`, `tempfile`, `os`) | `streamlit`, `fxqa.services`, `fxqa.ui`, `app.py` |
| Presentation (UI Support) | `src/fxqa/ui/` | `streamlit` (solo en `views.py`), `fxqa.services`, DTOs/enums/constantes/puertos de `fxqa.domain` y biblioteca estándar | `fxqa.repositories`, `fxqa.domain.cashflow`, `json`, cálculo directo de cashflows, reglas `BR-*` duplicadas o widgets `float` (`number_input`/`slider`) |
| Presentation (Entrypoint) | `app.py` | `streamlit`, `fxqa.ui`, `fxqa.services`, excepciones de `fxqa.domain`, y `fxqa.repositories.JsonRepository` **únicamente** en el composition root | `fxqa.domain.cashflow`, `json`, cálculo directo de cashflows, reglas `BR-*` duplicadas o widgets `float` |
| Testing | `tests/` | Cualquier capa según nivel (`unit`, `integration`, `ui`) y `pytest` / `AppTest` | Datos productivos o escritura sobre `data/` del usuario (usar `tmp_path`) |

- **Puertos y ensamblaje:** Las interfaces de repositorio (`Protocol` de `typing`) se definen en `src/fxqa/domain/ports.py` sin dependencias de I/O y las implementa `JsonRepository` en `src/fxqa/repositories/`; así `services/` depende únicamente de `domain/` y el ensamblaje (composition root) ocurre en `app.py` inyectando la implementación concreta.
- **Verificación automática:** Revisión en `code-reviewer`, pruebas unitarias del dominio sin dependencias externas y regla de imports verificable en CI *(se confirma en `/ci-setup`)*.

## Idioma del código

- **Código e identificadores:** Inglés técnico consistente en nombres de módulos, clases, dataclasses, enums, funciones, métodos, variables, constantes y claves JSON (p. ej. `Trade`, `ForwardSide.BUY_BASE`, `expected_quote_amount`, `AMOUNT_MISMATCH`).
- **Documentación y comentarios:** Español en documentación (`.kiro/`, `docs/`, `README.md`), docstrings si el equipo lo prefiere en español técnico y comentarios de código únicamente cuando aporten claridad sobre el *porqué*.
- **Caracteres:** Solo ASCII en identificadores Python, nombres de archivos de código y claves JSON (sin tildes ni `ñ`).

## Convenciones de nombres

| Elemento | Convención | Ejemplo |
| --- | --- | --- |
| Archivos y módulos Python | `snake_case` (inglés) | `cashflow.py`, `json_repository.py` |
| Clases, Dataclasses y Enums | `PascalCase` (inglés) | `FXForwardTrade`, `ExecutionStatus`, `CashflowResult` |
| Funciones, métodos y variables | `snake_case` (inglés) | `calculate_expected_quote_amount`, `base_notional` |
| Constantes y miembros Enum | `UPPER_SNAKE_CASE` (inglés) | `BUY_BASE`, `SELL_BASE`, `AMOUNT_MISMATCH`, `DEFAULT_TOLERANCE` |
| Excepciones / errores de dominio | `PascalCase` terminando en `Error` | `DuplicateTradeError`, `InvalidTradeError`, `RepositoryCorruptionError` |
| Reglas de negocio | `BR-NN` | `BR-01` .. `BR-10` |
| Archivos de datos JSON | `snake_case` plural en `data/` | `trades.json`, `executions.json`, `defects.json` |
| Pruebas Pytest | `test_<función>_<escenario>_<resultado>` | `test_validate_cashflow_amount_mismatch_returns_fail` |
| Variables de entorno | `UPPER_SNAKE_CASE` con prefijo `FXQA_` | `FXQA_STORAGE_MODE`, `FXQA_DATA_DIR`, `FXQA_DEFAULT_TOLERANCE` |
| Ramas | `feature/<spec>`, `fix/<spec>`, `hotfix/<tema>` (GitHub Flow; detalle en [git.md](git.md#ramas)) | `feature/fx-domain` |
| Commits | Conventional Commits (`feat`, `fix`, `refactor`, `test`, `docs`, `chore`, `ci`, `perf`) + `Refs: <spec>#<tarea>` ([git.md](git.md#commits)) | `feat(domain): implement cashflow calculator` |
| Pull Requests | Título en Conventional Commits; 1 spec por PR; squash merge ([git.md](git.md#pull-requests)) | `feat(domain): fx trade validator and cashflow engine` |
| ADRs | `NNNN-titulo-kebab.md` en `docs/adr/` | `0001-aplicacion-local-python-streamlit.md` |

## Reglas Git (resumen)

La estrategia completa, sus motivos y los comandos están en [git.md](git.md) y [docs/guia-de-desarrollo.md](../../docs/guia-de-desarrollo.md).

- `main` siempre desplegable hacia la demo (`*.streamlit.app`): nada se sube directo; todo entra por PR con CI en verde (ruleset en `.github/rulesets/main.json`).
- GitHub Flow: una rama corta por spec desde `main`; un commit por tarea con `Refs: <spec>#<tarea>` tras confirmación; squash merge con historial lineal y borrado automático de rama.
- Nunca commitear secretos, `.env`, `.venv/` ni datos financieros reales (`gitleaks` + Secret Scanning en repo público GitHub Free).
- Tags SemVer al cerrar cada fase (`v0.1.0`, `v0.2.0`, `v1.0.0`) y prohibidos comandos destructivos (`rm -rf`, `git reset --hard`, `git clean -fd`).

## Decisiones de arquitectura vigentes

| Decisión | Consecuencia | ADR |
| --- | --- | --- |
| Estrategia Git y GitHub (repo público Free, GitHub Flow, squash merge, ruleset en `main`, Dependabot + `gitleaks`, SemVer por fase) | Habilita protección de ramas, CI ilimitado y demo gratuita en Streamlit Cloud a US\$ 0/mes; historial lineal en `main` | [git.md](git.md) |
| Aplicación Python 3.11 + Streamlit sin backend/BD productiva (sin AWS/K8s/FastAPI/React/PostgreSQL) | Entrega viable antes del 30 de noviembre de 2026 con coste US\$ 0/mes; renuncia explícita a persistencia multiusuario compartida, autenticación e infraestructura productiva (`R-3`, `R-4`, `R-5`) | [ADR-0001](../../docs/adr/0001-aplicacion-local-python-streamlit.md) |
| Arquitectura modular por capas con dominio puro libre de UI e I/O | Permite cobertura ≥ 80 % rápida y determinista, y facilita migración futura de persistencia o UI sin reescribir reglas financieras | [ADR-0002](../../docs/adr/0002-arquitectura-modular-dominio-puro.md) |
| Precisión financiera estricta con `Decimal` y redondeo `ROUND_HALF_UP` (prohibido `float`) | Garantiza exactitud y reproducibilidad en validaciones FX Forward; exige captura textual en UI y serialización JSON como `str` exacto (`ADR-0005`) | [ADR-0003](../../docs/adr/0003-precision-decimal-estricta.md) |
| Persistencia en archivos JSON locales con escritura atómica (`tempfile` + `os.replace`) e historial inmutable de ejecuciones | Evita corrupción parcial y conserva trazabilidad de retests sin servidor de BD; acepta límite monousuario (`R-1`) | [ADR-0004](../../docs/adr/0004-persistencia-json-atomica-e-historial-inmutable.md) |
| Contrato del modelo de datos (`Trade` inmutable, `Execution` con snapshot, `Defect` con `execution_ids`, `Decimal` como `str` y ciclo `OPEN → IN_PROGRESS → RESOLVED`) | Asegura trazabilidad completa en retests, auditoría `INVALID` sin contaminar `trades.json` y serialización JSON exacta | [ADR-0005](../../docs/adr/0005-contrato-modelo-datos-y-ciclo-de-vida-defectos.md) |
| Publicación gratuita de demo en Streamlit Community Cloud conectado a GitHub y modo dual de persistencia (`local` vs `session_temp`) | Permite que entrevistadores y usuarios finales prueben la herramienta online (US\$ 0/mes) con sesiones aisladas efímeras sin reescribir el stack ni usar `stlite` en GitHub Pages *(enmendado parcialmente por ADR-0007)* | [ADR-0006](../../docs/adr/0006-despliegue-demo-streamlit-cloud-y-aislamiento-por-sesion.md) |
| Modo `session_temp` por defecto (*fail-safe*) para `FXQA_STORAGE_MODE` y `local` explícito | Evita escrituras compartidas en `data/` al desplegar en Streamlit Community Cloud sin env vars ni secrets; en `local` `resettable_repo = None` protege `data/` | [ADR-0007](../../docs/adr/0007-modo-session-temp-por-defecto-fail-safe.md) |

Toda decisión nueva o que cambie una de estas se registra como ADR en `docs/adr/`. Los cambios de componentes o de flujos actualizan también los diagramas de `docs/architecture/`.

## Reglas para generar specs

Mantienen las specs cortas, verificables y revisables:

- Un requisito = una capacidad que se pueda probar. Máximo **8 requisitos** por spec.
- Máximo **5 criterios de aceptación** por requisito, en formato EARS:
  `WHEN <evento> THEN the system SHALL <respuesta>`.
- El diseño nombra solo los componentes que existirán. No inventes capas "por si acaso".
- Las tareas son cambios pequeños y verificables; máximo **25 tareas** por spec, cada una con
  `_Requirements: X.Y_`.
- Una spec no resuelve una decisión abierta (`P-n`, `T-n`) por su cuenta: la cita y pide aprobación.
- Si una spec supera estos límites, propón dividirla. Una fase puede tener varias specs; su criterio de "hecho"
  se comprueba al cerrar la última.
- Toda spec documenta su impacto arquitectónico: `Architecture Views` en el diseño, decisiones «→ ADR» registradas y
  `kspec diagrams check` en verde. La última spec de una fase comprueba la cobertura completa del catálogo.
- Trazabilidad: el diseño enlaza cada requisito con sus componentes y decisiones (`Requirements Traceability`); cada
  prueba que verifica un criterio lleva su etiqueta (`@pytest.mark.req("<spec>:2.1")`, marcador registrado en
  `pytest.ini`/`pyproject.toml`), y lo no automatizable va en `manual-checks.md`.
  `docs/traceability.md` se regenera y se commitea; al cerrar una spec, todos sus criterios tienen prueba o
  verificación manual (`kspec trace check`).

## Definición de hecho (por tarea)

- [ ] Pruebas escritas, ejecutadas realmente y en verde; cobertura ≥ 80 % en dominio y servicios ([tech.md](tech.md#estándares-de-calidad)).
- [ ] Cálculos financieros 100 % en `Decimal` (cero `float`), 0 `Trade` inválidos persistidos en `trades.json` y sin sobrescritura del historial de ejecuciones.
- [ ] Código tipado, legible y sin violaciones de la [regla de dependencias](#regla-de-dependencias).
- [ ] Diagramas de `docs/architecture/` actualizados si cambia un componente, un flujo o una entidad (`kspec diagrams check` en verde).
- [ ] ADR registrado y Aceptado si la tarea materializa una decisión «→ ADR» del diseño.
- [ ] Pruebas nuevas etiquetadas con `@pytest.mark.req` y `docs/traceability.md` regenerada, sin pruebas huérfanas (`kspec trace check`).
- [ ] Sin secretos, `.env`, datos financieros reales ni afirmaciones de integración real con Murex en el diff ni en los logs.
