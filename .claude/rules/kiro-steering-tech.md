<!-- Generado por kspec desde .kiro/steering/tech.md. No lo edites aquí: edita el original. -->

# Tecnología — FX Forward QA Workbench

> Estados: **Decidido** *(Confirmada: aplícalo)*, **Propuesto** *(Supuesto de diseño: no lo implementes sin
> confirmación)* y **Abierto** *(Pendiente de validación: ver [Decisiones abiertas](#decisiones-abiertas), IDs `T-n`)*.

## Perfil de la carga de trabajo

Calibra todas las decisiones de este archivo según los seis pilares de Well-Architected aplicados como principios de
ingeniería para una aplicación local sin nube. Lo que no se aplica va a [Riesgos aceptados](#riesgos-aceptados) con su motivo.

| Dimensión | Valor | Estado |
| --- | --- | --- |
| Proveedor de nube | Sin nube IaaS/PaaS productiva (desarrollo y pruebas locales; únicamente publicación de demo interactiva gratuita US\$ 0/mes en Streamlit Community Cloud conectado a GitHub; ver `ADR-0006` — infraestructura productiva cloud queda en P2) | Decidido |
| Criticidad | Baja (prototipo técnico demostrativo; no atiende operaciones bancarias reales; solo impacta la sesión local o la demo para entrevistadores) | Decidido |
| Datos | Sintéticos exclusivamente de demostración (sin datos financieros reales, sin datos personales ni credenciales; sin carga regulatoria productiva) | Decidido |
| Usuarios y escala | Local: 1 usuario secuencial; Demo pública (`*.streamlit.app`): visitas puntuales de entrevistadores técnicos con sesiones aisladas efímeras y hasta 500 registros sintéticos por sesión | Decidido |
| Objetivos de recuperación | Local: RTO ≤ 15 min (reinstalación desde Git y `.venv`) y RPO = 0 ante fallo de guardado en archivo JSON individual en disco sano vía `os.replace()`. Demo pública: almacenamiento efímero por sesión (RPO N/A; reinicio instantáneo a fixture `EUR/USD` en 1 clic; ver `R-1`, `R-3`) | Decidido |
| Disponibilidad | Sin SLO formal (local bajo demanda; en demo gratuita Streamlit Community Cloud las apps inactivas pasan a modo sleep y despiertan en segundos al recibir una visita) | Decidido |

## Stack

| Capa | Tecnología | Estado | Motivo |
| --- | --- | --- | --- |
| Lenguaje | Python 3.11.9 (comprobado en `.venv`) | Decidido | Exigido por el MVP; soporte nativo de `dataclasses`, `Enum`, `Decimal` y tipado moderno |
| Interfaz (Presentation) | Streamlit 1.67.0 (comprobado en `.venv`) | Decidido | Permite entregar dashboard, formularios y laboratorio QA en plazo corto (< 48 h) sin frontend separado |
| Dominio | Biblioteca estándar Python (`dataclasses`, `Enum`, `Decimal`, `datetime.date`) | Decidido | Cero acoplamiento a frameworks y precisión decimal exacta sin `float` |
| Persistencia | Archivos JSON locales (`pathlib`, `json`, `tempfile`, `os.replace`) y CSV (`csv` para P1) | Decidido | Simplicidad local, inspeccionable en texto plano, coste US\$ 0 y sin servidor de base de datos |
| Gestor de dependencias | `pip` en `.venv` + `requirements.txt` (comprobado `pip 26.3` en `.venv`) | Decidido | Alineado con la estructura de referencia del proyecto y cero tooling extra |
| Infraestructura | Local (desarrollo/pruebas) + Streamlit Community Cloud (plan gratuito US\$ 0/mes conectado a GitHub `main` para demo interactiva; GitHub Pages `*.github.io` es solo estático y puede enlazar a la demo en P1; ver `ADR-0006`) | Decidido | Permite que el entrevistador pruebe la app Python/Streamlit real en el navegador sin cambiar arquitectura ni incurrir en costes |
| CI/CD | Git + GitHub Actions (`.github/workflows/kiro-specs.yml`: `spec-lint`, `architecture`, `traceability`, `pr-title`, `secrets`, `python-quality`) | Decidido | Valida specs, diagramas, trazabilidad, secretos, `ruff`, `mypy` y Pytest en cada PR; plan gratuito de GitHub Actions (ilimitado en repositorios públicos según [documentación oficial](https://docs.github.com/en/billing/managing-billing-for-products/managing-billing-for-github-actions/about-billing-for-github-actions)) |
| Calidad | Pytest 9.2.0, `pytest-cov` 7.1.0, Streamlit `AppTest` (comprobados en `.venv`); `ruff` + `mypy` (decidido; se instalan en `/precommit-setup` / Fase 1) | Decidido | Ver [Estándares de calidad](#estándares-de-calidad) |

## Comandos habituales

```bash
.venv/bin/pip install -r requirements.txt                                        # instalar dependencias acotadas
.venv/bin/pytest                                                                 # ejecutar suite completa (unit, integration, ui)
.venv/bin/pytest --cov=src/fxqa --cov-report=term-missing                        # pruebas con cobertura (≥ 80 % domain, services, ui)
.venv/bin/ruff check src tests app.py && .venv/bin/ruff format --check src tests app.py
MYPYPATH=src .venv/bin/mypy src/fxqa app.py                                      # chequeo de tipos estático
FXQA_STORAGE_MODE=local .venv/bin/streamlit run app.py --server.address 127.0.0.1 # interfaz local persistente en data/ (solo loopback)
.venv/bin/streamlit run app.py --server.address 127.0.0.1                        # interfaz local en modo seguro session_temp (por defecto)
kspec status && kspec steering check && kspec diagrams check && kspec trace check # validar specs, steering, arquitectura y trazabilidad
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
   1. `ExecutionService` carga el trade, valida tolerancia (`BR-09`) y el importe simulado (`Decimal` finito `>= 0`); si el trade no existe, lanza `TradeNotFoundError` explícito sin persistir; si el trade es válido pero fallan los parámetros de ejecución (`BR-08`/`BR-09` o entrada no parseable), registra la evidencia `INVALID` en `data/executions.json` con campos numéricos nulables (`Decimal | None`) y `raw_input` acotado a `<= 500` caracteres (manteniendo 0 `Trade` inválidos en `trades.json`).
   2. Delega el cálculo en `CashflowCalculator` (`Decimal`: `forward_rate` exacto sin truncar; importes monetarios con `ROUND_HALF_UP` a `Decimal("0.01")`) y evalúa `BR-08` y `BR-10`: `diff = abs(expected - generated)`; determina `PASS` (`diff <= tol`) o `FAIL` (`AMOUNT_MISMATCH`).
   3. Agrega un nuevo registro inmutable (`EXE-0001`, …, timestamp UTC ISO 8601) en `data/executions.json` con toda la evidencia (incluyendo snapshot completo del trade y `Decimal` serializado como `str` exacto) y la regla aplicada.
   4. Si el resultado es `FAIL`, `DefectService` busca un defecto en estado `OPEN` o `IN_PROGRESS` para la misma combinación `(trade_id, rule_code)`: si ya existe, añade el nuevo `execution_id` a `execution_ids` sin duplicar el defecto; si no existe (incluso si hubo uno previo ya `RESOLVED`), crea un nuevo defecto (`DEF-0001`, …) en `data/defects.json` con severidad/prioridad automática por umbral (editable).
3. **Corrección y Retest (`Defect Management` / `Testing Lab`):**
   1. Un `Trade` registrado es inmutable en el MVP para preservar la reproducibilidad de evidencias previas; el retest se realiza tras corregir el importe simulado en Testing Lab (o registrando un nuevo `Trade` corregido si el error era contractual).
   2. `ExecutionService` genera una **nueva ejecución** (nuevo `execution_id`, nuevo timestamp UTC ISO 8601) sin sobrescribir ni borrar registros previos en `data/executions.json`.
   3. `DefectService` gestiona las transiciones explícitas del defecto (`OPEN` → `IN_PROGRESS` → `RESOLVED`), exigiendo al menos un retest `PASS` posterior al fallo original para cerrar en `RESOLVED` y conservando el vínculo completo a todas las ejecuciones en `execution_ids` (`ADR-0005`).
4. **Persistencia atómica JSON (`JsonRepository`):**
   1. Si el archivo destino aún no existe, se inicializa automáticamente con `[]`; si el JSON está corrupto, lanza `RepositoryCorruptionError` explícito sin sobrescribir ni destruir el archivo dañado.
   2. Serializa la colección completa (`Decimal` como `str` exacto) a un archivo temporal en el mismo directorio `data/` (mismo sistema de archivos).
   3. Ejecuta `flush()` y `os.fsync()`, cierra el descriptor y reemplaza el archivo destino con `os.replace()`.
   4. Si ocurre un error antes de `os.replace()`, elimina el archivo temporal y deja intacto el JSON previo.

## Requisitos no funcionales

| Atributo | Objetivo | Cómo se verifica |
| --- | --- | --- |
| Latencia | Validación y cálculo de cashflow < 100 ms; lectura JSON objetivo < 50 ms y renderizado de pantalla Streamlit < 1 s con hasta 500 registros sintéticos | Pruebas de integración cronometradas y ejecución local en Streamlit |
| Disponibilidad | Operación local bajo demanda; fallo en una pantalla o archivo vacío no debe colapsar la app sin mensaje accionable | Pruebas de manejo de excepciones y `AppTest` |
| Tamaño de entrada | Strings acotados (`trade_id` ≤ 64 caracteres, descripción ≤ 500), nominal y tasa `Decimal > 0` finitos, `system_generated_quote_amount` `Decimal >= 0` finito y `tolerance >= 0` finito (sin `NaN`/`Infinity`) | Pruebas unitarias parametrizadas de validación de bordes |
| Recuperación | RTO ≤ 15 min reconstruyendo `.venv` desde Git; RPO = 0 ante fallos de guardado sobre un archivo JSON individual en disco sano vía `os.replace()` (sin garantía ACID multi-archivo; ver `R-1`) | Prueba de integración simulando fallo de escritura antes de `os.replace()` |
| Cuotas y límites | Limitado por disco/RAM local y umbral de diseño de hasta 500 registros sintéticos por archivo JSON | Revisión del tamaño de archivos `data/*.json` y prueba con lote sintético |
| Coste | US\$ 0/mes de infraestructura (sin recursos cloud ni licencias de pago) | Verificación en revisión de dependencias y restricciones del steering |
| Sostenibilidad | Ejecución 100 % bajo demanda (consumo cero cuando no se usa), dependencias mínimas y sin copias redundantes de datasets | Auditoría de `requirements.txt` y ciclo local de archivos en `data/` y `reports/` |

## Entornos y configuración

| Entorno | Propósito | Datos |
| --- | --- | --- |
| `local` | Desarrollo, ejecución interactiva local y demostración offline | `FXQA_STORAGE_MODE=local` (explícito): datasets sintéticos persistentes en `data/{trades,executions,defects}.json` o `FXQA_DATA_DIR`, sin botón destructivo Reset |
| `demo` | Demo interactiva pública en Streamlit Community Cloud (`*.streamlit.app`) para entrevistadores y usuarios finales | `FXQA_STORAGE_MODE=session_temp` (**por defecto *fail-safe***, `ADR-0007`): directorio temporal `/tmp/fxqa-session-*/` aislado por sesión (`st.session_state`), precargado con el escenario `EUR/USD` + botón «Restablecer datos de demo» |
| `test` | Pruebas unitarias, integración, regresión, UI y CI | Directorios efímeros aislados (`tmp_path` de Pytest); nunca modifica `data/` del usuario |

- Configuración mediante constantes tipadas y rutas inyectables con variables de entorno en `UPPER_SNAKE_CASE` (`FXQA_STORAGE_MODE` = `session_temp` por defecto | `local`, `FXQA_DATA_DIR`, `FXQA_DEFAULT_TOLERANCE` por defecto `0.01`).
- Sin secretos ni credenciales en el repositorio ni en Streamlit Secrets; cualquier archivo `.env` local queda excluido por `.gitignore` y `.cursorignore`.

## Seguridad

- Validar todo input externo en el borde (tipos, longitudes, `Decimal.is_finite()`, rangos `> 0` / `>= 0`, catálogo de monedas y tope de 500 registros por sesión para evitar agotamiento de memoria en la demo pública) antes de persistir o calcular.
- Prohibido almacenar datos financieros reales, datos personales (PII), claves o tokens en código, JSON, logs o fixtures de prueba; la demo pública muestra un aviso permanente de que todos los datos son sintéticos y efímeros.
- Rutas de repositorio construidas con `pathlib.Path` restringidas al directorio de datos configurado o al directorio temporal de sesión para evitar path traversal; en exportación CSV (P1), neutralizar celdas que inicien con `=`, `+`, `-`, `@` (prevención de CSV injection).
- **Cuenta y acceso humano:** Sin autenticación de aplicación en el MVP (ver riesgo aceptado `R-5`). En `local`, Streamlit se enlaza únicamente a loopback (`--server.address 127.0.0.1`); en `demo` (`Streamlit Community Cloud`), el acceso público se sirve sobre HTTPS gestionado por la plataforma con sesiones aisladas sin datos reales, y el repositorio GitHub se protege mediante `/git-strategy`.
- **Cifrado y claves:** En tránsito, HTTPS gestionado por Streamlit Community Cloud en el entorno `demo`; en reposo, no aplica cifrado de aplicación ni KMS para datos sintéticos efímeros/locales (ver riesgo aceptado `R-2`).
- **Detección y auditoría:** Cada ejecución registra evidencia inmutable con timestamp en `data/executions.json`; las pruebas y hooks pre-commit vigilan secretos antes del commit.
- **Respuesta a incidentes:** Si un secreto o dato real entra por error en el repositorio local, detener commits, eliminar el archivo antes de subirlo (o rotar la credencial de inmediato si llegó a remoto) y limpiar el historial bajo supervisión del propietario.

## Observabilidad

- Logs locales mediante el módulo estándar `logging` de Python con formato legible (`timestamp | level | module | message`), sin volcar información sensible.
- Métricas funcionales de QA calculadas en vivo sobre los registros persistidos y visibles en el QA Dashboard (`total_trades`, `pass_count`, `fail_count`, `invalid_count` desde evidencias `INVALID` de Testing Lab, `pass_rate = pass_count / (pass_count + fail_count) × 100` con `0.00 %` si el denominador es 0, `open_defects`, `severity_distribution`).
- Sin agentes externos ni stack de monitoreo 24/7 (ver `R-4`).

## Operación

- **Alertas:** Notificación inmediata en interfaz (mensajes de estado/error de Streamlit) y salida de código de error en Pytest/CI; sin canales externos de guardia (ver `R-4`).
- **Despliegue y rollback:** En `local`, ejecución directa desde `.venv`. En `demo`, despliegue continuo gratuito en Streamlit Community Cloud conectado a la rama `main` de GitHub (`requirements.txt` + `app.py`); rollback inmediato vía `git revert` en `main` o redeploy del commit anterior.
- **Runbooks:** No se requiere revisión de producción cloud mientras el proyecto permanezca local con datos sintéticos; las instrucciones de arranque, pruebas y reinicio de datos sintéticos vivirán en `README.md`.

## Estándares de calidad

- **Pruebas:** Pytest 9.2.0 + `pytest-cov` 7.1.0 + `streamlit.testing.v1.AppTest`; cobertura **≥ 80 %** en `src/fxqa/domain/`, `src/fxqa/services/` y `src/fxqa/ui/`. Nombres `test_<función>_<escenario>_<resultado>`, estructura Arrange → Act → Assert, uso de `@pytest.mark.parametrize` en tablas de reglas y bordes.
- **Trazabilidad:** El marcador `req` se registra en `pytest.ini` con `addopts = --strict-markers` y `markers = req(ids): criterios EARS que verifica la prueba` para compatibilidad con `kspec trace check`.
- **Aislamiento y pruebas reales:** Unit tests sin I/O (repositorios en memoria o mocks en el borde); integration tests contra `JsonRepository` real sobre `tmp_path` sin mocks en todo el camino feliz (admitiendo únicamente dos tests negativos de inyección controlada de `OSError` en `os.fsync` y `os.replace` para verificar limpieza de temporales e integridad atómica en `Req 5.4`). Ninguna prueba se declara aprobada sin haberse ejecutado.
- **Lint, formato y tipos:** Tipado estático completo (`type hints`) en todo `src/fxqa/`; `ruff` (lint + formato) y `mypy` (chequeo de tipos estricto) decididos para instalación en `.venv` durante `/precommit-setup` y Fase 1.

## Restricciones

- **Prohibido en el MVP:** FastAPI, React, PostgreSQL, Redis, Celery, Kubernetes, infraestructura cloud productiva (AWS, GCP, Azure), integraciones bancarias externas y librerías de valoración de derivados. *(Permitido: publicación demostrativa gratuita de `app.py` en Streamlit Community Cloud conectado a GitHub; ver `ADR-0006`.)*
- **Prohibido en cálculos monetarios:** Uso de `float` en nominales, tasas, importes esperados, importes generados, diferencias o tolerancias.
- **Integridad documental:** Prohibido afirmar que el prototipo es un clon o integración productiva con Murex MX.3.
- **Dependencias mínimas:** No añadir paquetes a `requirements.txt` sin justificación explícita y aprobación.

## Riesgos aceptados

Prácticas recomendadas que el proyecto decide **no** aplicar, con su motivo.

| ID | Riesgo aceptado | Pilar | Nivel | Motivo y quién lo aprueba | Revisar |
| --- | --- | --- | --- | --- | --- |
| R-1 | Persistencia en JSON sin motor transaccional ACID multi-archivo ni persistencia compartida: en local escrituras simultáneas podrían pisarse y un fallo entre `executions.json` y `defects.json` puede dejar un `FAIL` sin defecto; en demo pública (`Streamlit Community Cloud`) el sistema de archivos es efímero y se borra al reiniciar o dormir el contenedor | Fiabilidad | Medio | En local es monousuario con `os.replace()` atómico e idempotencia al conciliar defectos; en demo pública el modo `session_temp` aísla a cada entrevistador y recarga el escenario `EUR/USD` en 1 clic (aprobado por el propietario; ver `ADR-0006`) | Si se requiere persistencia colaborativa multiusuario (P2) |
| R-2 | Datos almacenados en disco local/efímero en texto plano sin cifrado de aplicación ni gestor de secretos en nube | Seguridad | Medio | Solo se procesan datos sintéticos de demostración sin PII ni credenciales; añadir cifrado en reposo sería sobreingeniería para la criticidad baja (aprobado por el propietario) | Antes de usar cualquier dato real |
| R-3 | Sin infraestructura cloud productiva, sin redundancia multi-zona, sin backups remotos, con modo sleep por inactividad en el plan gratuito de Streamlit Community Cloud y sin purga activa de directorios `/tmp/fxqa-session-*` al expirar sesiones individuales | Fiabilidad | Medio | Restricción explícita de presupuesto US\$ 0/mes y naturaleza demostrativa; el código vive en GitHub, los datos sintéticos se restauran instantáneamente y los directorios `/tmp/fxqa-session-*` se limpian al dormir/reiniciar el contenedor, aceptable con el tope de 500 registros por sesión y visitas puntuales de entrevistadores (aprobado por el propietario; ver `ADR-0006`, `ADR-0007`) | Si pasa a operación productiva con SLO (P2) |
| R-4 | Sin monitoreo externo 24/7 ni alertas push automatizadas | Excelencia operativa | Medio | Herramienta demostrativa local y demo pública bajo demanda; la operación 24/7 está fuera del alcance del MVP (aprobado por el propietario) | Si se despliega como servicio continuo |
| R-5 | Sin autenticación ni autorización de usuarios en la interfaz Streamlit (incluida la URL pública de la demo en `*.streamlit.app`) | Seguridad | Medio | La demo está pensada para que entrevistadores técnicos y usuarios finales la prueben sin barreras de registro, con sesiones efímeras aisladas, límites de tamaño/volumen y datos 100 % sintéticos (aprobado por el propietario; ver `ADR-0006`) | Antes de manejar datos reales, clientes o persistencia compartida |

## Cobertura Well-Architected

Cada pilar aplica como principio de ingeniería calibrado al perfil **sin nube IaaS productiva / demo gratuita / criticidad baja**; todos terminan en controles verificables o riesgos aceptados.

| Pilar | Decisiones (sección o ID) | Abiertas | Riesgos aceptados |
| --- | --- | --- | --- |
| Excelencia operativa | [Operación](#operación) (local + deploy GitHub → Streamlit Cloud), [Observabilidad](#observabilidad), [Estándares de calidad](#estándares-de-calidad) (`ruff`, `mypy`, `pytest.ini`), CI de specs en `/ci-setup` | — | `R-4` |
| Seguridad | [Seguridad](#seguridad) (loopback en local, HTTPS + sesiones aisladas + límites anti-abuso en demo, validación en borde, anti-CSV injection), [Perfil (Datos sintéticos)](#perfil-de-la-carga-de-trabajo), `.cursorignore` | — | `R-2`, `R-5` |
| Fiabilidad | [Perfil (RTO/RPO)](#perfil-de-la-carga-de-trabajo), [Flujos críticos](#flujos-críticos) (JSON atómico, `str` exacto, `RepositoryCorruptionError`), [NFR Recuperación](#requisitos-no-funcionales), `ADR-0004`–`ADR-0006` | — | `R-1`, `R-3` |
| Eficiencia del rendimiento | [Stack](#stack) (Python 3.11.9 + Streamlit 1.67.0 + JSON local/sesión), [NFR Latencia](#requisitos-no-funcionales) (hasta 500 registros por sesión) | — | — |
| Optimización de costos | [NFR Coste](#requisitos-no-funcionales) (US\$ 0/mes en local y Streamlit Community Cloud gratuito), [Restricciones](#restricciones), `ADR-0001`, `ADR-0006` | — | — |
| Sostenibilidad | [NFR Sostenibilidad](#requisitos-no-funcionales) (ejecución local bajo demanda, auto-sleep por inactividad en Streamlit Community Cloud, retención mínima efímera) | — | — |

## Decisiones abiertas

Ninguna decisión técnica abierta pendiente. Las decisiones fundacionales previas (`ruff` + `mypy`, `pytest.ini` con `--strict-markers` y `req`, serialización `Decimal` como `str` con IDs `EXE-0001`/`DEF-0001`, y umbral de 500 registros con inicialización `[]` y `RepositoryCorruptionError`) fueron aprobadas el 2026-11-28 e incorporadas en [Stack](#stack), [Flujos críticos](#flujos-críticos), [Estándares de calidad](#estándares-de-calidad) y `docs/adr/0003`–`0005`.
