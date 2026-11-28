<!-- Generado por kspec desde .kiro/steering/tech.md. No lo edites aquí: edita el original. -->

# Tecnología — FX Forward QA Workbench

> Estados: **Decidido** *(Confirmada: aplícalo)*, **Propuesto** *(Supuesto de diseño: no lo implementes sin
> confirmación)* y **Abierto** *(Pendiente de validación: ver [Decisiones abiertas](#decisiones-abiertas), IDs `T-n`)*.

## Perfil de la carga de trabajo

Calibra todas las decisiones de este archivo según los seis pilares de Well-Architected aplicados como principios de
ingeniería para una aplicación local sin nube. Lo que no se aplica va a [Riesgos aceptados](#riesgos-aceptados) con su motivo.

| Dimensión | Valor | Estado |
| --- | --- | --- |
| Proveedor de nube | Sin nube (aplicación local de un solo usuario; el despliegue cloud queda en P2 fuera del alcance del MVP por plazo y simplicidad operativa) | Decidido |
| Criticidad | Baja (prototipo técnico demostrativo local; un día sin disponibilidad no impacta sistemas bancarios reales, solo la sesión de pruebas o demostración) | Decidido |
| Datos | Sintéticos exclusivamente de demostración (sin datos financieros reales, sin datos personales ni credenciales; sin carga regulatoria productiva) | Decidido |
| Usuarios y escala | 1 usuario local por sesión; decenas a pocos cientos de operaciones, ejecuciones y defectos sintéticos por sesión (ver `T-4`) | Decidido |
| Objetivos de recuperación | RTO ≤ 15 min (reinstalación local desde Git y `.venv`) · RPO = 0 ante interrupciones de escritura sobre un archivo JSON individual en disco sano vía `os.replace()` (ante pérdida del equipo o fallo entre dos archivos, ver `R-1` y `R-3`) | Propuesto |
| Disponibilidad | Sin SLO formal (ejecución bajo demanda en estación local durante desarrollo, pruebas y demostraciones) | Decidido |

## Stack

| Capa | Tecnología | Estado | Motivo |
| --- | --- | --- | --- |
| Lenguaje | Python 3.11.9 (comprobado en `.venv`) | Decidido | Exigido por el MVP; soporte nativo de `dataclasses`, `Enum`, `Decimal` y tipado moderno |
| Interfaz (Presentation) | Streamlit 1.67.0 (comprobado en `.venv`) | Decidido | Permite entregar dashboard, formularios y laboratorio QA en plazo corto (< 48 h) sin frontend separado |
| Dominio | Biblioteca estándar Python (`dataclasses`, `Enum`, `Decimal`, `datetime.date`) | Decidido | Cero acoplamiento a frameworks y precisión decimal exacta sin `float` |
| Persistencia | Archivos JSON locales (`pathlib`, `json`, `tempfile`, `os.replace`) y CSV (`csv` para P1) | Decidido | Simplicidad local, inspeccionable en texto plano, coste US\$ 0 y sin servidor de base de datos |
| Gestor de dependencias | `pip` en `.venv` + `requirements.txt` (comprobado `pip 26.3` en `.venv`) | Decidido | Alineado con la estructura de referencia del proyecto y cero tooling extra |
| Infraestructura | Ejecución local exclusivamente (sin nube ni contenedores en MVP) | Decidido | Restricción explícita del MVP y prioridad de entrega rápida |
| CI/CD | Git + GitHub (workflow CI de specs/pruebas en `/ci-setup`) | Propuesto | Valida specs, trazabilidad y pruebas en cada PR; plan gratuito de GitHub Actions (ilimitado en repositorios públicos; cuota mensual limitada en privados según [documentación oficial](https://docs.github.com/en/billing/managing-billing-for-products/managing-billing-for-github-actions/about-billing-for-github-actions)) |
| Calidad | Pytest 9.2.0, `pytest-cov` 7.1.0, Streamlit `AppTest` (comprobados en `.venv`); linter/tipos ver `T-1` | Decidido / Abierto (`T-1`) | Ver [Estándares de calidad](#estándares-de-calidad) |

## Comandos habituales

> Provisionales: aún no existen `requirements.txt`, `app.py`, `src/` ni `tests/`; se validarán contra el repositorio en cuanto se cree la primera spec.

```bash
.venv/bin/pip install -r requirements.txt                    # instalar dependencias (provisional)
.venv/bin/pytest                                             # ejecutar suite de pruebas (provisional)
.venv/bin/pytest --cov=src/fxqa --cov-report=term-missing    # pruebas con cobertura (provisional)
.venv/bin/streamlit run app.py --server.address 127.0.0.1    # ejecutar interfaz local solo en loopback (provisional)
kspec status && kspec steering check && kspec diagrams check # validar fundación, steering y arquitectura (real)
```

## Arquitectura

Arquitectura modular por responsabilidades inspirada en Clean Architecture sin sobrecarga innecesaria; la regla estricta de dependencias está en [structure.md](structure.md#regla-de-dependencias).

```text
[Streamlit UI: app.py]
        │ (DTOs / eventos UI)
        ▼
[Application Services: validation · execution · defect]
        │                                 │
        ▼                                 ▼
[Domain: models · rules · cashflow]   [Repository Protocol]
                                          ▲
                                          │
                                  [JsonRepository] ──► data/{trades,executions,defects}.json
```

Vistas completas (C4, componentes, secuencias, modelo conceptual): [docs/architecture](../../docs/architecture/README.md).

## Flujos críticos

1. **Registro y validación de operación FX Forward (`Trade Registration`):**
   1. La UI recoge los campos como texto/fechas y delega en `ValidationService` (sin lógica financiera en Streamlit).
   2. El dominio valida `BR-01`..`BR-07` (incluyendo unicidad de `trade_id` consultada al repositorio).
   3. Si alguna regla falla → retorna `INVALID` con código y mensaje explicativo; **no persiste nada**.
   4. Si todas pasan → `JsonRepository` persiste de forma atómica en `data/trades.json`.
2. **Validación de cashflow y apertura de defecto (`Testing Lab`):**
   1. `ExecutionService` carga el trade, valida tolerancia (`BR-09`) y el importe simulado (`Decimal` finito `>= 0`, *Propuesto*); si falla la entrada o el trade no existe, emite `INVALID` con explicación (persistencia de evidencia `INVALID` según `P-4`).
   2. Delega el cálculo en `CashflowCalculator` (`Decimal`) y evalúa `BR-08` y `BR-10`: `diff = abs(expected - generated)`; determina `PASS` (`diff <= tol`) o `FAIL` (`AMOUNT_MISMATCH`).
   3. Agrega un nuevo registro inmutable en `data/executions.json` con toda la evidencia (incluyendo snapshot de parámetros del trade) y la regla aplicada.
   4. Si el resultado es `FAIL`, `DefectService` busca un defecto en estado `OPEN` o `IN_PROGRESS` para la misma combinación `(trade_id, rule_code)`: si ya existe, añade el nuevo `execution_id` a su lista de ejecuciones vinculadas (`execution_ids`) sin duplicar el defecto; si no existe, crea uno nuevo en `data/defects.json`.
3. **Corrección y Retest (`Defect Management` / `Testing Lab`):**
   1. Un `Trade` registrado es inmutable en el MVP *(Propuesto)* para preservar la reproducibilidad de evidencias previas; el retest se realiza tras corregir el importe simulado en Testing Lab (o registrando un nuevo `Trade` corregido si el error era contractual).
   2. `ExecutionService` genera una **nueva ejecución** (nuevo `execution_id`, nuevo timestamp) sin sobrescribir ni borrar registros previos en `data/executions.json`.
   3. `DefectService` gestiona las transiciones explícitas del defecto (`OPEN` → `IN_PROGRESS` → `RESOLVED`) conservando el vínculo completo a las ejecuciones originales, intermedias y de retest (`ADR-0005`).
4. **Persistencia atómica JSON (`JsonRepository`):**
   1. Serializa la colección completa a un archivo temporal en el mismo directorio `data/` (mismo sistema de archivos).
   2. Ejecuta `flush()` y `os.fsync()`, cierra el descriptor y reemplaza el archivo destino con `os.replace()`.
   3. Si ocurre un error antes de `os.replace()`, elimina el archivo temporal y deja intacto el JSON previo.

## Requisitos no funcionales

| Atributo | Objetivo *(Propuesto)* | Cómo se verifica |
| --- | --- | --- |
| Latencia | Validación y cálculo de cashflow < 100 ms; renderizado de pantalla Streamlit < 1 s con hasta 500 registros sintéticos | Pruebas de integración cronometradas y ejecución local en Streamlit |
| Disponibilidad | Operación local bajo demanda; fallo en una pantalla o archivo vacío no debe colapsar la app sin mensaje accionable | Pruebas de manejo de excepciones y `AppTest` |
| Tamaño de entrada | Strings acotados (p. ej. `trade_id` ≤ 64 caracteres, descripción ≤ 500), nominal y tasa `Decimal > 0` finitos, `system_generated_quote_amount` `Decimal >= 0` finito *(Propuesto)* y `tolerance >= 0` finito (sin `NaN`/`Infinity`) | Pruebas unitarias parametrizadas de validación de bordes |
| Recuperación | RTO ≤ 15 min reconstruyendo `.venv` desde Git; RPO = 0 ante fallos de guardado sobre un archivo JSON individual en disco sano vía `os.replace()` (sin garantía ACID multi-archivo; ver `R-1`) | Prueba de integración simulando fallo de escritura antes de `os.replace()` |
| Cuotas y límites | Limitado solo por disco/RAM local y lectura lineal de JSON en memoria (ver `T-4` para umbral de registros) | Revisión del tamaño de archivos `data/*.json` y prueba con lote sintético |
| Coste | US\$ 0/mes de infraestructura (sin recursos cloud ni licencias de pago) | Verificación en revisión de dependencias y restricciones del steering |
| Sostenibilidad | Ejecución 100 % bajo demanda (consumo cero cuando no se usa), dependencias mínimas y sin copias redundantes de datasets | Auditoría de `requirements.txt` y ciclo local de archivos en `data/` y `reports/` |

## Entornos y configuración

| Entorno | Propósito | Datos |
| --- | --- | --- |
| `local` | Desarrollo, ejecución interactiva Streamlit y demostración | Datasets sintéticos en `data/{trades,executions,defects}.json` |
| `test` | Pruebas unitarias, integración, regresión, UI y CI | Directorios efímeros aislados (`tmp_path` de Pytest); nunca modifica `data/` del usuario |

- Configuración mediante constantes tipadas y rutas inyectables (con soporte opcional de variables de entorno `FXQA_DATA_DIR`, `FXQA_DEFAULT_TOLERANCE` en `UPPER_SNAKE_CASE`, *Propuesto*).
- Sin secretos ni credenciales en el repositorio; cualquier archivo `.env` local queda excluido por `.gitignore` y `.cursorignore`.

## Seguridad

- Validar todo input externo en el borde (tipos, longitudes, `Decimal.is_finite()`, rangos `> 0` / `>= 0` y catálogo de monedas) antes de persistir o calcular.
- Prohibido almacenar datos financieros reales, datos personales (PII), claves o tokens en código, JSON, logs o fixtures de prueba.
- Rutas de repositorio construidas con `pathlib.Path` restringidas al directorio de datos configurado para evitar path traversal; en exportación CSV (P1), neutralizar celdas que inicien con `=`, `+`, `-`, `@` (prevención de CSV injection).
- **Cuenta y acceso humano:** Sin cuentas cloud ni autenticación de aplicación en el MVP (entorno local monousuario; ver riesgo aceptado `R-5`); Streamlit se enlaza únicamente a loopback (`--server.address 127.0.0.1`) como defensa en profundidad en redes locales, y el repositorio GitHub se protege mediante `/git-strategy`.
- **Cifrado y claves:** No aplica cifrado de aplicación ni KMS para datos sintéticos locales (ver riesgo aceptado `R-2`).
- **Detección y auditoría:** Cada ejecución registra evidencia inmutable con timestamp en `data/executions.json`; las pruebas y hooks pre-commit vigilan secretos antes del commit.
- **Respuesta a incidentes:** Si un secreto o dato real entra por error en el repositorio local, detener commits, eliminar el archivo antes de subirlo (o rotar la credencial de inmediato si llegó a remoto) y limpiar el historial bajo supervisión del propietario.

## Observabilidad

- Logs locales mediante el módulo estándar `logging` de Python con formato legible (`timestamp | level | module | message`), sin volcar información sensible.
- Métricas funcionales de QA calculadas en vivo sobre los registros persistidos y visibles en el QA Dashboard (`total_trades`, `pass_count`, `fail_count`, `invalid_count` según política `P-4`, `pass_rate`, `open_defects`, `severity_distribution`).
- Sin agentes externos ni stack de monitoreo 24/7 (ver `R-4`).

## Operación

- **Alertas:** Notificación inmediata en interfaz (mensajes de estado/error de Streamlit) y salida de código de error en Pytest/CI; sin canales externos de guardia (ver `R-4`).
- **Despliegue y rollback:** Ejecución local directa desde `.venv`; rollback instantáneo vía Git (`git checkout` / `git revert` a commit o tag previo) y respaldo manual de `data/` si se requiere.
- **Runbooks:** No se requiere revisión de producción cloud mientras el proyecto permanezca local con datos sintéticos; las instrucciones de arranque, pruebas y reinicio de datos sintéticos vivirán en `README.md`.

## Estándares de calidad

- **Pruebas:** Pytest 9.2.0 + `pytest-cov` 7.1.0 + `streamlit.testing.v1.AppTest`; cobertura **≥ 80 %** en `src/fxqa/domain/` y `src/fxqa/services/`. Nombres `test_<función>_<escenario>_<resultado>`, estructura Arrange → Act → Assert, uso de `@pytest.mark.parametrize` en tablas de reglas y bordes.
- **Trazabilidad:** El marcador `req` se registrará en `pytest.ini` o `pyproject.toml` (ver `T-2`) con `markers = ["req(ids): criterios EARS que verifica la prueba"]` para compatibilidad con `--strict-markers` y `kspec trace check`.
- **Aislamiento y pruebas reales:** Unit tests sin I/O (repositorios en memoria o mocks en el borde); integration tests contra `JsonRepository` real sobre `tmp_path` (nunca mockeando `json.dump`/`os.replace`). Ninguna prueba se declara aprobada sin haberse ejecutado.
- **Lint, formato y tipos:** Tipado estático completo (`type hints`) en todo `src/fxqa/`; adopción de `ruff` y `mypy` pendiente de confirmar en `T-1`.

## Restricciones

- **Prohibido en el MVP:** FastAPI, React, PostgreSQL, Redis, Celery, Kubernetes, infraestructura AWS/GCP/Azure, integraciones bancarias externas y librerías de valoración de derivados.
- **Prohibido en cálculos monetarios:** Uso de `float` en nominales, tasas, importes esperados, importes generados, diferencias o tolerancias.
- **Integridad documental:** Prohibido afirmar que el prototipo es un clon o integración productiva con Murex MX.3.
- **Dependencias mínimas:** No añadir paquetes a `requirements.txt` sin justificación explícita y aprobación.

## Riesgos aceptados

Prácticas recomendadas que el proyecto decide **no** aplicar, con su motivo.

| ID | Riesgo aceptado | Pilar | Nivel | Motivo y quién lo aprueba | Revisar |
| --- | --- | --- | --- | --- | --- |
| R-1 | Persistencia en JSON local sin motor transaccional ACID multi-archivo ni control de concurrencia multiusuario: escrituras simultáneas podrían pisarse y un fallo entre guardar `executions.json` y `defects.json` puede dejar una ejecución `FAIL` sin su defecto asociado | Fiabilidad | Medio | Prototipo local monousuario y plazo < 48 h; cada archivo individual usa `os.replace()` atómico y la creación de defectos es idempotente al reejecutar/conciliar (aprobado por el propietario en el brief del proyecto) | Si se habilita multiusuario o transacciones ACID (P2) |
| R-2 | Datos almacenados en disco local en texto plano sin cifrado de aplicación ni gestor de secretos en nube | Seguridad | Medio | Solo se procesan datos sintéticos de demostración sin PII ni credenciales; añadir cifrado sería sobreingeniería para la criticidad baja (aprobado por el propietario) | Antes de usar cualquier dato real |
| R-3 | Sin despliegue cloud, sin redundancia multi-zona ni backups automáticos remotos | Fiabilidad | Medio | Restricción explícita de presupuesto US\$ 0/mes y ejecución local bajo demanda; el código vive en GitHub y los datasets son sintéticos reproducibles (aprobado por el propietario) | Si pasa a fase P2 (despliegue cloud) |
| R-4 | Sin monitoreo externo 24/7 ni alertas push automatizadas | Excelencia operativa | Medio | Herramienta interna demostrativa local bajo demanda; la operación 24/7 está fuera del alcance del MVP (aprobado por el propietario) | Si se despliega como servicio continuo |
| R-5 | Sin autenticación ni autorización de usuarios en la interfaz Streamlit | Seguridad | Medio | Aplicación estrictamente local de un único usuario acotada a `127.0.0.1`; la autenticación pertenece a P2 fuera del alcance (aprobado por el propietario) | Antes de exponer la interfaz en red compartida o servidor |

## Cobertura Well-Architected

Cada pilar aplica como principio de ingeniería calibrado al perfil **sin nube / criticidad baja**; todos terminan en controles verificables, decisiones abiertas o riesgos aceptados.

| Pilar | Decisiones (sección o ID) | Abiertas | Riesgos aceptados |
| --- | --- | --- | --- |
| Excelencia operativa | [Operación](#operación), [Observabilidad](#observabilidad), [Estándares de calidad](#estándares-de-calidad), CI de specs en `/ci-setup` | `T-1`, `T-2` | `R-4` |
| Seguridad | [Seguridad](#seguridad) (loopback `127.0.0.1`, validación en borde, anti-CSV injection), [Perfil (Datos sintéticos)](#perfil-de-la-carga-de-trabajo), `.cursorignore` | — | `R-2`, `R-5` |
| Fiabilidad | [Perfil (RTO/RPO)](#perfil-de-la-carga-de-trabajo), [Flujos críticos](#flujos-críticos) (escritura atómica JSON), [NFR Recuperación](#requisitos-no-funcionales) | `T-3`, `T-4` | `R-1`, `R-3` |
| Eficiencia del rendimiento | [Stack](#stack) (Python 3.11.9 + Streamlit 1.67.0 + JSON local), [NFR Latencia](#requisitos-no-funcionales) | `T-4` | — |
| Optimización de costos | [NFR Coste](#requisitos-no-funcionales) (US\$ 0/mes), [Restricciones](#restricciones) (sin nube ni dependencias de pago) | — | — |
| Sostenibilidad | [NFR Sostenibilidad](#requisitos-no-funcionales) (ejecución local bajo demanda, cero recursos ociosos, retención mínima) | — | — |

## Decisiones abiertas

| ID | Pregunta | Recomendación *(Propuesto)* | Bloquea |
| --- | --- | --- | --- |
| T-1 | ¿Qué herramientas de lint, formato y chequeo de tipos se instalan en `.venv` para CI y pre-commit? | Instalar `ruff` (lint + formato en una sola herramienta rápida) y `mypy` (chequeo de tipos estricto en `src/fxqa/`), frente a usar solo `ruff` (más ligero pero sin verificación estática de `Decimal` vs `float`) o no instalar ninguno (menor seguridad en refactors). Prioridad 1 y 3: detectar bugs de tipo `float` antes de ejecución. | `/precommit-setup` y Fase 1 |
| T-2 | ¿Dónde se configura Pytest y el marcador `req` exigido por `kspec trace`? | Usar `pytest.ini` (coherente con la estructura de referencia del brief) registrando `markers = req(ids): criterios EARS que verifica la prueba` y `addopts = --strict-markers`, frente a consolidar en `pyproject.toml` (más moderno pero añade un archivo no previsto en la estructura base). Prioridad 2 y 4: apego directo a la estructura acordada. | Fase 1 (primera spec) |
| T-3 | ¿Cómo se serializan los valores `Decimal` y los identificadores (`execution_id`, `defect_id`) en JSON? | Serializar `Decimal` como `str` exacto (p. ej. `"110000.00"`) para preservar escala y evitar pérdidas de precisión al parsear JSON, con IDs legibles secuenciales/UUID cortos (`EXE-0001`, `DEF-0001`), frente a usar números JSON (riesgo de conversión a `float` al deserializar) o enteros en centavos (rompe tasas a 4 decimales como `1.1000`). Prioridad 1: integridad financiera exacta. | Fase 1 (spec de dominio y persistencia) |
| T-4 | (Origen `D-4`) ¿Qué umbral de registros en JSON y comportamiento ante archivo ausente o corrupto se define? | Dimensionar hasta 500 registros sintéticos por archivo JSON (objetivo de lectura < 50 ms a verificar en prueba de integración cronometrada, alineado con NFR Latencia), inicializar automáticamente `[]` cuando el archivo aún no existe y lanzar `RepositoryCorruptionError` explícito (sin sobrescribir el archivo dañado) si el JSON está corrupto, frente a sobrescribir en silencio (pierde evidencia) o migrar a SQLite (sale del stack JSON exigido). Prioridad 1 y 4: no perder evidencia manteniendo simplicidad. | Fase 1 (spec de persistencia) |
