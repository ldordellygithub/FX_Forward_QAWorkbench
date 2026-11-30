<div align="center">

# FX Forward QA Workbench

**Plataforma interactiva de Quality Assurance Financiero para validación contractual FX Forward (`BR-01`–`BR-10`), cálculo exacto de cashflows en `Decimal` (cero `float`), detección de discrepancias y gestión trazable de defectos con historial inmutable *append-only*.**

<br/>

[![Probar Demo en Vivo](https://img.shields.io/badge/PROBAR_DEMO_INTERACTIVA_EN_VIVO-Streamlit_Cloud-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white)](https://fx-forward-demo-workbench.streamlit.app/)

<br/>

[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![Streamlit](https://img.shields.io/badge/Streamlit-1.67+-FF4B4B?style=flat-square&logo=streamlit&logoColor=white)](https://streamlit.io/)
[![Tests](https://img.shields.io/badge/Pytest-303%20passed-2EA043?style=flat-square&logo=pytest&logoColor=white)](tests/)
[![Coverage](https://img.shields.io/badge/Coverage-98%25-2EA043?style=flat-square)](tests/)
[![Traceability](https://img.shields.io/badge/Traceability-146%2F146%20%28100%25%29-1F6FEB?style=flat-square)](docs/traceability.md)
[![Decimal Only](https://img.shields.io/badge/Precision-Decimal%20%280%20float%29-6F42C1?style=flat-square)](docs/adr/0003-precision-decimal-estricta.md)
[![CI](https://github.com/ldordellygithub/FX_Forward_QAWorkbench/actions/workflows/kiro-specs.yml/badge.svg)](https://github.com/ldordellygithub/FX_Forward_QAWorkbench/actions/workflows/kiro-specs.yml)

</div>

---

> **Aviso de alcance y honestidad técnica:** Este proyecto es un **prototipo técnico independiente** que opera exclusivamente con **datos 100 % sintéticos de demostración**. **No está conectado a Murex MX.3 ni a ningún sistema bancario o feed de mercado real**, y nunca procesa datos financieros reales, información personal (PII) ni credenciales.

---

## Demo interactiva en vivo (sin instalar nada · US$ 0/mes)

- **URL en producción (demo):** **<https://fx-forward-demo-workbench.streamlit.app/>**
- **Aislamiento total por visitante (`session_temp` por defecto · `ADR-0007`):** cada usuario recibe su propio directorio temporal efímero (`/tmp/fxqa-session-*/`) guardado en `st.session_state`, sin compartir datos con otros visitantes y sin secretos ni variables de entorno en Streamlit Community Cloud (desplegado desde `main`, entrypoint `app.py`, **Python 3.11**).
- **Escenario sintético `EUR/USD` precargado al instante:**
  - `Trade ID`: `FX-EURUSD-0001` · `BUY_BASE` · `EUR 100000.00` @ `1.1000` (`2026-11-28` → `2027-02-28`).
  - `Expected Quote Amount`: **`USD 110000.00`** vs `System Generated Quote Amount`: **`USD 111000.00`** (tolerancia `0.01`).
  - Hallazgo inicial reproducible: **`FAIL / AMOUNT_MISMATCH`** · diferencia exacta **`USD 1000.00`** · defecto **`DEF-0001`** (`OPEN` · `CRITICAL` / `HIGH`).
- **Guía interactiva integrada (recorrido en 2 minutos):**
  1. Activa **«Modo guía interactiva»** en la barra lateral para ver la barra de progreso viva de **5 pasos QA** (`1/5 → 5/5`).
  2. Pulsa **«❓ Guía de este módulo»** en cualquier vista para explorar sus 3 pestañas (*Cómo funciona*, *Campos y reglas* y *Qué probar aquí*) y pasa el cursor por los tooltips `?`.
  3. Usa **«Restablecer datos de demo»** en el Sidebar para volver al estado inicial en 1 clic sin afectar a otros visitantes.

---

## Capacidades principales (5 vistas en Streamlit)

| Vista | Qué permite demostrar | Controles clave |
|---|---|---|
| **Dashboard** | Monitoreo ejecutivo de calidad en vivo | KPIs desde `ExecutionService` (`total_trades`, `PASS`/`FAIL`/`INVALID`, `pass_rate` exacto o `N/A`), distribución de severidad y últimas 20 ejecuciones. |
| **Trade Registration** | Validación contractual preventiva | Captura estrictamente textual (`st.text_input`, cero `float`), validación `BR-01`..`BR-07`, 0 trades inválidos persistidos y conservación del formulario ante error. |
| **Testing Lab** | Validación de cashflows y retests auditables | Cálculo exacto `Base Notional × Forward Rate`, desglose de patas recibida/entregada (`BUY_BASE`/`SELL_BASE`), evidencia `INVALID`, historial *append-only* y apertura/vínculo automático de defectos. |
| **Defect Management** | Ciclo de vida trazable de incidencias | Deduplicación de defectos activos, máquina de estados *fail-closed* `OPEN → IN_PROGRESS → RESOLVED` (exige retest `PASS` posterior al último `FAIL`) y edición validada (`description <= 500`). |
| **Reports** | Auditoría de evidencias sin abrir JSON | Historial cronológico completo de ejecuciones y defectos con filtros por `Trade ID` y `Estado`, snapshot contractual, `raw_input`, timestamps UTC (`Z`) y nulos mostrados como `—`. |

---

## Arquitectura limpia por capas

Diseñada bajo **Clean Architecture** (`ADR-0002`), con dominio 100 % libre de frameworks e I/O y persistencia JSON atómica (`tempfile` + `fsync` + `os.replace`, `ADR-0004`). Explora las **8 vistas C4, secuencia, datos, STRIDE y CI/CD** en [`docs/architecture/`](docs/architecture/README.md) y los **7 ADRs** en [`docs/adr/`](docs/adr/).

```mermaid
flowchart TB
    APP["app.py · Presentation Entrypoint & Composition Root<br/>(único importador de JsonRepository · Banner · Sidebar · Error Boundary)"]
    UI["src/fxqa/ui/<br/>runtime.py · presenters.py · guide.py · views.py<br/>(cero float · cero json · cero lógica financiera)"]
    SVC["src/fxqa/services/<br/>ValidationService · ExecutionService · DefectService"]
    DOM["src/fxqa/domain/ (100 % stdlib)<br/>models.py · rules.py · cashflow.py · ports.py"]
    INFRA["src/fxqa/repositories/json_repository.py<br/>Escritura atómica os.replace · tope 500 registros"]

    APP --> UI
    APP --> SVC
    APP -.->|inyecta| INFRA
    UI --> SVC
    SVC --> DOM
    INFRA -.->|implementa Protocol| DOM
```

---

## Reglas financieras (`BR-01` a `BR-10`)

Fórmula contractual: `Expected Quote Amount = Base Notional × Forward Rate` en `Decimal` puro (`ROUND_HALF_UP` a `0.01` en montos monetarios; `forward_rate` conserva su precisión decimal exacta; prohibido `float` en todo el flujo, `ADR-0003`).

| Código | Regla financiera | Resultado ante incumplimiento |
|---|---|---|
| `BR-01` | `Trade ID` obligatorio (≤ 64 caracteres) y único | `INVALID` (0 `Trade` inválidos en `trades.json`) |
| `BR-02` | `Base Currency` y `Quote Currency` deben ser distintas | `INVALID` (no persiste `Trade`) |
| `BR-03` | Ambas divisas pertenecen al catálogo MVP (`EUR`, `USD`, `GBP`, `CHF`, `CAD`) | `INVALID` (no persiste `Trade`) |
| `BR-04` | `Base Notional` estrictamente mayor que cero (`> 0`) | `INVALID` (no persiste `Trade`) |
| `BR-05` | `Forward Rate` estrictamente mayor que cero (`> 0`) y cuantizable | `INVALID` (no persiste `Trade`) |
| `BR-06` | `Settlement Date` estrictamente posterior a `Trade Date` (`>`) | `INVALID` (no persiste `Trade`) |
| `BR-07` | `Side` solo admite `BUY_BASE` o `SELL_BASE` | `INVALID` (no persiste `Trade`) |
| `BR-08` | Comparación del importe simulado (`>= 0`) contra `Expected Quote Amount` | `PASS` / `FAIL` (o evidencia `INVALID` en `executions.json` si falla parseo) |
| `BR-09` | Tolerancia decimal configurable y no negativa (`>= 0`) | Evidencia `INVALID` en `executions.json` sin crear defectos |
| `BR-10` | `difference = abs(Expected Quote Amount - System Generated Quote Amount)` | `PASS` si `difference <= tolerance`; `FAIL / AMOUNT_MISMATCH` si `difference > tolerance` |

---

## Instalación y ejecución local

### 1. Clonar e instalar dependencias mínimas (Python 3.11)

```bash
git clone https://github.com/ldordellygithub/FX_Forward_QAWorkbench.git
cd FX_Forward_QAWorkbench
python3.11 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

Dependencias acotadas en [`requirements.txt`](requirements.txt) (solo 5 paquetes, coste US$ 0/mes): `streamlit`, `pytest`, `pytest-cov`, `ruff`, `mypy`.

### 2. Ejecutar la interfaz en loopback (`127.0.0.1`)

- **Modo persistente local (`data/*.json`, botón Reset destructivo oculto y `resettable_repo = None`):**
  ```bash
  FXQA_STORAGE_MODE=local .venv/bin/streamlit run app.py --server.address 127.0.0.1
  ```
- **Modo efímero por sesión (valor por defecto *fail-safe*, idéntico a la demo online):**
  ```bash
  .venv/bin/streamlit run app.py --server.address 127.0.0.1
  ```

### 3. Variables de entorno (`FXQA_*`)

| Variable | Por defecto | Descripción |
|---|---|---|
| `FXQA_STORAGE_MODE` | `session_temp` | `session_temp` (aislado por sesión en `/tmp/fxqa-session-*/`) o `local` (persistente en `data/` o `FXQA_DATA_DIR`). Ante un valor desconocido cae de forma segura a `session_temp` con aviso visible (`ADR-0007`). |
| `FXQA_DATA_DIR` | `./data` *(solo en `local`)* | Directorio de archivos JSON (`trades.json`, `executions.json`, `defects.json`) cuando `FXQA_STORAGE_MODE=local`. |
| `FXQA_DEFAULT_TOLERANCE` | `0.01` | Tolerancia decimal inicial no negativa (`Decimal >= 0`, cuantizada a `0.01`). Ante un valor inválido cae a `0.01` con aviso visible. |

---

## Calidad, pruebas automatizadas y trazabilidad

```bash
# Suite completa (unitarias, propiedades, AST, integración JSON, AppTest E2E y rendimiento)
.venv/bin/pytest --cov=src/fxqa --cov-report=term-missing

# Lint y formato estricto
.venv/bin/ruff check src tests app.py docs/architecture/diagrams.py
.venv/bin/ruff format --check src tests app.py docs/architecture/diagrams.py

# Chequeo estático de tipos
MYPYPATH=src .venv/bin/mypy src/fxqa app.py
```

| Métrica de ingeniería | Resultado verificado |
|---|---|
| Pruebas automatizadas (`unit` + `integration` + `ui AppTest`) | **303 passed** (sin tocar `data/`, 100 % en `tmp_path`) |
| Cobertura de código (`pytest-cov`) | **98 % total** (`domain/` **100 %** · `services/` **97–100 %** · `ui/` **99–100 %**) |
| Rendimiento UI con 500 registros por entidad | **`< 1.0 s`** en cada una de las 5 vistas (`tests/ui/test_app_performance.py`) |
| Matriz de trazabilidad requisitos → código → pruebas | **[`docs/traceability.md`](docs/traceability.md)** · **146/146 criterios (100 %)**, `0` huérfanas |
| Pipeline CI/CD en GitHub Actions | **6 checks obligatorios** (`spec-lint`, `architecture`, `traceability`, `pr-title`, `secrets`, `python-quality`) |

---

## Exclusiones explícitas del MVP y seguridad

- **Fuera de alcance financiero:** Mark-to-Market (MTM), curvas de descuento, forward points, IRS, opciones, calendarios bancarios internacionales, day-count conventions y cálculo de intereses.
- **Fuera de alcance técnico (P2):** infraestructura cloud productiva (AWS/GCP/Azure/Kubernetes), FastAPI, React, PostgreSQL, Redis, autenticación/autorización, persistencia multiusuario compartida y cualquier integración con Murex MX.3 o sistemas bancarios.
- **Endurecimiento de seguridad:** 100 % datos sintéticos, límite de 500 registros por entidad, escape Markdown en textos controlados por el usuario, `.streamlit/config.toml` (`showErrorDetails = "none"`, `gatherUsageStats = false`), `gitleaks` en pre-commit y CI, y cero secretos en el repositorio.

---

<div align="center">

Desarrollado bajo **Spec-Driven Development** y **Clean Architecture** · [Ver Demo en Vivo](https://fx-forward-demo-workbench.streamlit.app/) · [Arquitectura](docs/architecture/README.md) · [ADRs](docs/adr/) · [Trazabilidad](docs/traceability.md)

</div>
