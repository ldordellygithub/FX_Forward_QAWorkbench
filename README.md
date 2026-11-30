# FX Forward QA Workbench

> **Aviso de alcance y honestidad técnica:** Este proyecto es un **prototipo técnico independiente** que opera exclusivamente con **datos 100 % sintéticos de demostración**. **No está conectado a Murex MX.3 ni a ningún sistema bancario o feed de mercado real**, y nunca procesa datos reales, información personal (PII) ni credenciales.

**FX Forward QA Workbench** automatiza la validación contractual de operaciones FX Forward (`BR-01` a `BR-10`), el cálculo determinista de cashflows simplificados con precisión exacta `Decimal` (cero `float`), la comparación frente a importes generados por un sistema simulado con tolerancia configurable, la gestión trazable de defectos (`OPEN → IN_PROGRESS → RESOLVED`) y los retests con historial inmutable *append-only*.

---

## Demo pública interactiva (Streamlit Community Cloud · US\$ 0/mes)

- **URL principal de demo:** <https://fx-forward-qa-workbench.streamlit.app> *(plan B en caso de subdominio ocupado al desplegar: <https://fx-forward-qa-demo.streamlit.app>)*
- **Comportamiento de la demo:**
  - Arranca automáticamente en modo seguro **`session_temp`** (sin variables de entorno ni Streamlit Secrets).
  - Crea un directorio temporal efímero aislado por visitante (`/tmp/fxqa-session-*/`) guardado en `st.session_state`; tus pruebas nunca se mezclan con las de otros usuarios.
  - Precarga automáticamente el **escenario sintético de referencia `EUR/USD`**:
    - `Trade ID`: `FX-EURUSD-0001` · `BUY_BASE` · `EUR 100000.00` @ `1.1000` (`2026-11-28` → `2027-02-28`).
    - `Expected Quote Amount`: `USD 110000.00` vs `System Generated Quote Amount`: `USD 111000.00` (tolerancia `0.01`).
    - Resultado inicial: `FAIL / AMOUNT_MISMATCH` con diferencia `USD 1000.00` y defecto `DEF-0001` en estado `OPEN` (`CRITICAL` / `HIGH`).
  - Incluye el botón **«Restablecer datos de demo»** en la barra lateral para volver al estado inicial en 1 clic sin afectar a otros visitantes.
  - Desplegado directamente desde la rama `main` con punto de entrada `app.py` y **Python 3.11** (seleccionado en *Advanced Settings* de Streamlit Community Cloud).

---

## Instalación y ejecución local

### Requisitos previos
- Python **3.11** (verificado con Python `3.11.9` en `.venv`).

### 1. Clonar e instalar dependencias mínimas

```bash
git clone https://github.com/ldordellygithub/FX_Forward_QAWorkbench.git
cd FX_Forward_QAWorkbench
python3.11 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

Dependencias acotadas en [`requirements.txt`](requirements.txt) (5 paquetes): `streamlit`, `pytest`, `pytest-cov`, `ruff`, `mypy`.

### 2. Ejecutar la interfaz local (solo loopback `127.0.0.1`)

- **Modo persistente local (`data/*.json`):**

```bash
FXQA_STORAGE_MODE=local .venv/bin/streamlit run app.py --server.address 127.0.0.1
```

En modo `local`, el botón destructivo «Restablecer datos de demo» permanece oculto y `resettable_repo` es `None` para proteger `data/`. En su lugar se ofrece el botón idempotente **«Cargar escenario de referencia»**.

- **Modo efímero por sesión (valor por defecto *fail-safe*):**

```bash
.venv/bin/streamlit run app.py --server.address 127.0.0.1
```

---

## Variables de entorno (`FXQA_*`)

| Variable | Valor por defecto | Descripción |
| --- | --- | --- |
| `FXQA_STORAGE_MODE` | `session_temp` | Modo de persistencia: `session_temp` (aislado por sesión en `/tmp/fxqa-session-*/`) o `local` (persistente en `data/` o `FXQA_DATA_DIR`). Ante un valor desconocido cae de forma segura a `session_temp` con aviso visible (`ADR-0007`). |
| `FXQA_DATA_DIR` | `./data` (solo en `local`) | Directorio de archivos JSON (`trades.json`, `executions.json`, `defects.json`) cuando `FXQA_STORAGE_MODE=local`. |
| `FXQA_DEFAULT_TOLERANCE` | `0.01` | Tolerancia decimal inicial no negativa (`Decimal >= 0`, cuantizada a `0.01`) precargada en `Testing Lab`. Ante un valor inválido cae a `0.01` con aviso visible. |

---

## Pruebas automatizadas y calidad

```bash
# Suite completa (unitarias, integración, arquitectura AST, E2E AppTest y rendimiento)
.venv/bin/pytest --cov=src/fxqa --cov-report=term-missing

# Lint y formato estricto
.venv/bin/ruff check src tests app.py
.venv/bin/ruff format --check src tests app.py

# Chequeo estático de tipos
MYPYPATH=src .venv/bin/mypy src/fxqa app.py
```

- Cobertura objetivo: **≥ 80 %** en `src/fxqa/domain/`, `src/fxqa/services/` y `src/fxqa/ui/`.
- Todas las pruebas operan sobre directorios temporales aislados (`tmp_path`) y nunca crean ni modifican `data/`.
- La matriz de trazabilidad requisitos → diseño → pruebas vive en [`docs/traceability.md`](docs/traceability.md).

---

## Reglas financieras (`BR-01` a `BR-10`)

Fórmula contractual: `Expected Quote Amount = Base Notional × Forward Rate` en `Decimal` puro (`ROUND_HALF_UP` a `0.01` para importes monetarios; `forward_rate` conserva su precisión decimal exacta; prohibido `float` en todo el flujo, `ADR-0003`).

| Código | Regla | Comportamiento ante incumplimiento |
| --- | --- | --- |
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

## Arquitectura por capas

El proyecto sigue una separación estricta inspirada en Clean Architecture (`ADR-0002`), documentada con vistas C4, componentes, secuencias, flujo de datos y CI/CD en [`docs/architecture/`](docs/architecture/README.md) y decisiones en [`docs/adr/`](docs/adr/):

```text
app.py (Presentation Entrypoint + Composition Root — único importador de JsonRepository)
  └── src/fxqa/ui/          # runtime.py · presenters.py · views.py (cero float, cero json)
        └── src/fxqa/services/     # ValidationService · ExecutionService · DefectService
              ├── src/fxqa/domain/ # models · rules · cashflow · ports (100 % stdlib)
              └── src/fxqa/repositories/json_repository.py (escritura atómica os.replace)
```

### Vistas de la interfaz Streamlit
1. **Dashboard:** KPIs ejecutivos (`total_trades`, `PASS`/`FAIL`/`INVALID`, `pass_rate`, conteo y severidad de defectos) y últimas 20 ejecuciones.
2. **Trade Registration:** alta contractual con captura textual (`st.text_input`) y validación preventiva `BR-01`..`BR-07`.
3. **Testing Lab:** ejecución de validaciones y retests *append-only*, desglose de patas recibida/entregada y apertura/vínculo automático de defectos.
4. **Defect Management:** filtro por estado, ciclo controlado `OPEN → IN_PROGRESS → RESOLVED` (exigiendo retest `PASS` posterior al último `FAIL`) y edición de `severity`, `priority` y `description`.
5. **Reports:** historial cronológico completo de ejecuciones y defectos con filtros y visor de evidencia detallada por ejecución.

---

## Exclusiones explícitas del MVP y datos sintéticos

- **Fuera de alcance financiero:** Mark-to-Market (MTM), curvas de descuento, forward points, IRS, opciones, calendarios bancarios internacionales, day-count conventions y cálculo de intereses.
- **Fuera de alcance técnico (P2):** infraestructura cloud productiva (AWS/GCP/Azure/Kubernetes), FastAPI, React, PostgreSQL, Redis, autenticación/autorización, persistencia multiusuario compartida y cualquier integración con Murex MX.3 o sistemas bancarios.
- **Privacidad y seguridad:** 100 % datos sintéticos, límite de 500 registros por archivo JSON, cero secretos en el repositorio y `.streamlit/config.toml` con `showErrorDetails = "none"` y telemetría desactivada.
