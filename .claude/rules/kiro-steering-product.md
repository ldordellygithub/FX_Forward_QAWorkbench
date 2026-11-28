<!-- Generado por kspec desde .kiro/steering/product.md. No lo edites aquí: edita el original. -->

# Producto — FX Forward QA Workbench

> **Cómo leer este documento.** Cada afirmación es **Decidido** *(Confirmada)* salvo que se marque como
> *Propuesto* *(Supuesto de diseño)* o figure en [Decisiones abiertas](#decisiones-abiertas) *(Pendiente de validación)*.
> Un agente no debe tratar una propuesta como decisión ni resolver una decisión abierta por su cuenta:
> debe preguntar o citar el ID (`P-n`).

## Visión

Proveer un prototipo técnico independiente, verificable y demostrable (en ejecución local y mediante demo pública gratuita conectada a GitHub) que automatice la validación contractual de operaciones FX Forward, el cálculo de cashflows simplificados con precisión exacta, la detección de desviaciones frente a resultados simulados y la gestión trazable de defectos con historial intacto de retests.

## Problema

Las entidades financieras necesitan garantizar consistencia entre las condiciones contractuales de una operación FX Forward y los resultados generados por sus sistemas de procesamiento. Una inconsistencia en nominales, monedas, tipos de cambio, fechas o importes produce reprocesos, investigación manual y riesgo operativo. Los controles manuales (como hojas de cálculo aisladas) sufren errores de redondeo en punto flotante, pérdida de evidencia al reejecutar pruebas y defectos duplicados sin trazabilidad.

**Escenario de referencia (Confirmado):**
- Instrumento: `FX Forward` · Par: `EUR/USD` · Base notional: `100000.00` · Forward rate: `1.1000`.
- Expected quote amount: `USD 110000.00` · System generated quote amount: `USD 111000.00`.
- Diferencia detectada: `USD 1000.00` (> tolerancia `USD 0.01`) → Resultado: `FAIL / AMOUNT_MISMATCH`.
- El sistema registra la evidencia, gestiona el defecto y permite retestear tras la corrección conservando el historial previo.

## Contexto de negocio

Conclusiones del [descubrimiento](discovery.md) (bloques 1 y 6).

- **Resultado esperado:** Demostrar de extremo a extremo capacidades de Quality Assurance financiero (Functional, Integration, Regression, E2E, UAT, Financial Data Validation, Cashflow Validation, Defect Management y Automated Testing); ver [Métricas de éxito](#métricas-de-éxito).
- **Por qué ahora:** Entrega comprometida para el lunes 30 de noviembre de 2026 a la 1:00 p. m., hora de Colombia (UTC-5).
- **Coste de no hacerlo:** Falta de evidencia reproducible de controles preventivos de QA financiero e incumplimiento de la fecha límite de entrega.
- **Sostenibilidad del proyecto:** Prototipo técnico independiente con coste de operación US\$ 0/mes (ejecución local + demo interactiva gratuita en Streamlit Community Cloud conectado a GitHub, opcionalmente enlazada desde GitHub Pages); datos sintéticos exclusivamente de demostración. **No es un clon de Murex MX.3, no está conectado a sistemas bancarios y nunca debe presentarse como una integración productiva con Murex.**

## Usuarios

| Perfil | Necesidad principal | Cómo usa el producto |
| --- | --- | --- |
| QA Engineer / Financial Test Analyst | Registrar operaciones FX Forward sintéticas, ejecutar validaciones de cashflow, gestionar defectos y ejecutar retests auditables | Interfaz web local Streamlit y suite local Pytest |
| Entrevistador técnico / Usuario final de demo | Probar interactivamente la herramienta sin instalar nada local, validar el escenario `EUR/USD`, explorar defectos/retests y consultar el QA Dashboard | Demo web pública gratuita (`*.streamlit.app`, enlazada desde GitHub/README o GitHub Pages) con sesión aislada y botón de reinicio |
| Business Analyst / Revisor técnico | Consultar el QA Dashboard, revisar evidencias de ejecuciones `PASS`/`FAIL`/`INVALID`, severidad de defectos y exportar reportes | Interfaz Streamlit (local o demo pública: Dashboard y Reports) |

Alcance de usuarios: en local opera como herramienta monousuario sobre `data/*.json`; en la demo pública online cada visitante opera en una **sesión efímera aislada** sin autenticación ni persistencia compartida entre usuarios (`ADR-0006`).

## Partes interesadas

| Rol | Quién | Qué espera | Participa en |
| --- | --- | --- | --- |
| Patrocina y decide | Propietario técnico del proyecto | Prototipo limpio, preciso, probado y entregable antes del 30 de noviembre de 2026 13:00 COT | Alcance, aprobaciones de specs y decisiones abiertas |
| Opera | Propietario técnico (entorno local) | Arranque simple en local, pruebas reproducibles y cero corrupción de datos | Ejecución local, mantenimiento y pruebas |
| Evalúa / audita | Revisores técnicos o de QA | Evidencia verificable de reglas financieras, arquitectura limpia, pruebas y trazabilidad | Revisión del repositorio, dashboard y reportes |

## Casos de uso principales

1. **Registrar operación FX Forward**: capturar y validar condiciones contractuales (`BR-01` a `BR-07`), rechazando datos inválidos o identificadores duplicados antes de persistir. *(Fase 1 y 3)*
2. **Validar cashflow y comparar importes**: calcular `Expected Quote Amount`, determinar pata recibida y entregada (`BUY_BASE` / `SELL_BASE`), comparar contra el importe generado con tolerancia decimal y emitir `PASS`, `FAIL` o `INVALID` explicando la regla disparada. *(Fase 1, 2 y 3)*
3. **Gestionar defectos con trazabilidad**: crear defectos únicos vinculados a operación y ejecución fallida, evitar duplicados de defectos abiertos para la misma operación y regla, asignar severidad/prioridad automática por umbral de desviación (editable por el analista) y transicionar estados (`OPEN` → `IN_PROGRESS` → `RESOLVED`). *(Fase 2 y 3)*
4. **Corregir y ejecutar retest**: volver a ejecutar la validación tras una corrección sin sobrescribir ni eliminar el historial de ejecuciones y evidencias anteriores. *(Fase 2 y 3)*
5. **Monitorear calidad en QA Dashboard**: visualizar operaciones registradas, ejecuciones por estado (`PASS`, `FAIL`, `INVALID`), defectos abiertos, porcentaje de aprobación, distribución de severidad y detalle de evidencias. *(Fase 3)*
6. **Probar demo interactiva online con reinicio limpio**: permitir que un entrevistador técnico o usuario final explore la herramienta en `*.streamlit.app` con el escenario de referencia `EUR/USD` precargado en su propia sesión aislada y un botón «Restablecer datos de demo» sin afectar a otros visitantes. *(Fase 3 · cierre de entrega)*
7. **Exportar resultados a CSV**: descargar evidencias/resultados en formato CSV para revisión externa. *(Fase 4 · P1 si el tiempo lo permite)*

## Principios de producto

- **Precisión financiera sin compromisos.** Todo cálculo monetario usa `Decimal` con redondeo explícito y documentado; jamás `float`.
- **Historial inmutable y trazable.** Ningún retest sobrescribe ejecuciones previas; toda decisión de `PASS`/`FAIL`/`INVALID` explica la regla que la produjo.
- **Integridad preventiva.** Ninguna operación inválida o duplicada se persiste en disco.
- **Claridad institucional sobre decoración.** Interfaz limpia con navegación lateral (`Dashboard`, `Trade Registration`, `Testing Lab`, `Defect Management`, `Reports`), tablas legibles y errores accionables.
- **Honestidad de alcance.** Datos 100 % sintéticos y prototipo independiente; cero afirmaciones de integración real con Murex MX.3.

## Reglas financieras y convenciones del dominio

Convenciones contractuales **Decididas** *(Confirmadas)* para el MVP:

- **Base currency**: primera moneda del par. **Quote currency**: segunda moneda del par.
- **Forward rate**: unidades de quote currency por una unidad de base currency.
- **Fórmula**: `Expected Quote Amount = Base Notional × Forward Rate` (ejemplo: `EUR 100000 × 1.1000 = USD 110000`).
- **Dirección de flujos**: `BUY_BASE` → recibe base currency, paga quote currency; `SELL_BASE` → paga base currency, recibe quote currency.
- **Precisión y tolerancia**: `Decimal` obligatorio (prohibido `float`). La cuantización `Decimal("0.01")` con redondeo explícito `ROUND_HALF_UP` aplica a todos los **importes monetarios** (`base_notional`, `expected_quote_amount`, `system_generated_quote_amount`, `difference`, `tolerance`); `forward_rate` conserva su precisión decimal exacta (4–6+ decimales, nunca truncado a 2). Catálogo MVP de 5 divisas de 2 decimales (`EUR`, `USD`, `GBP`, `CHF`, `CAD`) con `EUR`/`USD` por defecto y tolerancia inicial `USD 0.01`.
- **Política de persistencia ante `INVALID`**: invariante estricta de **0 `Trade` inválidos en `trades.json`** (rechazos de `BR-01`..`BR-07` nunca se persisten); las evaluaciones `INVALID` ejecutadas en Testing Lab sobre un trade válido (p. ej. fallo de `BR-09` o entrada no parseable) sí se registran en `executions.json` (con campos numéricos nulables cuando no se puedan calcular) como evidencia reproducible para `invalid_count` en el QA Dashboard.
- **Métrica de aprobación (`pass_rate`)**: `pass_rate = (pass_count / (pass_count + fail_count)) × 100` con redondeo `ROUND_HALF_UP` a 2 decimales (excluye `invalid_count` del denominador para medir calidad real de cashflows evaluables; si `pass_count + fail_count == 0`, devuelve `0.00 %` / `N/A` en UI).
- **Severidad, prioridad y ciclo de vida de defectos**: asignación automática inicial al crearse desde un `FAIL` (editable por el analista en Defect Management) usando desviación relativa respecto a `expected_quote_amount` o monto absoluto en `quote_currency`: `CRITICAL` si `>= 5 %` o `>= 1000.00`; `HIGH` si `>= 1 %` o `>= 500.00`; `MEDIUM` si `>= 0.1 %`; `LOW` si `< 0.1 %` (pero `> tolerance`). `priority` usa escala `HIGH`/`MEDIUM`/`LOW` con valor inicial mapeado desde `severity` (`CRITICAL`/`HIGH` → `HIGH`, `MEDIUM` → `MEDIUM`, `LOW` → `LOW`). Transición obligatoria `OPEN → IN_PROGRESS → RESOLVED`, exigiendo al menos un retest `PASS` posterior al fallo original para pasar a `RESOLVED`; un nuevo `FAIL` posterior al cierre crea un nuevo defecto `OPEN` sin reabrir el resuelto.

| Código | Regla financiera | Resultado ante incumplimiento |
| --- | --- | --- |
| `BR-01` | `Trade ID` obligatorio y único | `INVALID` (no persiste `Trade`) |
| `BR-02` | Base currency y quote currency deben ser diferentes | `INVALID` (no persiste `Trade`) |
| `BR-03` | Ambas monedas deben pertenecer al catálogo MVP (`EUR`, `USD`, `GBP`, `CHF`, `CAD`) | `INVALID` (no persiste `Trade`) |
| `BR-04` | Base notional debe ser estrictamente mayor que cero (`> 0`) | `INVALID` (no persiste `Trade`) |
| `BR-05` | Forward rate debe ser estrictamente mayor que cero (`> 0`) | `INVALID` (no persiste `Trade`) |
| `BR-06` | `Settlement Date` debe ser estrictamente posterior a `Trade Date` (`>`) | `INVALID` (no persiste `Trade`) |
| `BR-07` | `Side` solo admite `BUY_BASE` o `SELL_BASE` | `INVALID` (no persiste `Trade`) |
| `BR-08` | El importe generado por el sistema simulado se compara contra el importe esperado | Evalúa `PASS` / `FAIL` |
| `BR-09` | La tolerancia decimal debe ser configurable y no negativa (`>= 0`) | `INVALID` (evidencia en Testing Lab) |
| `BR-10` | La diferencia se calcula como `abs(Expected Quote Amount - System Generated Quote Amount)` | `PASS` si `diff <= tol`; `FAIL` (`AMOUNT_MISMATCH`) si `diff > tol` |

## Alcance del MVP

Entrega por fases; cada fase tiene una o más specs en `.kiro/specs/` y su "hecho" se mide al cerrar la última, con la documentación arquitectónica al día (`docs/architecture/` y `docs/adr/`).

| Fase | Prioridad | Capacidad | Incluye | Criterio de "hecho" |
| --- | --- | --- | --- | --- |
| 1 | P0 | Dominio FX y persistencia JSON | Modelos (`Trade`, `Cashflow`, `Execution`, `Defect`), reglas `BR-01`..`BR-10`, `CashflowCalculator` en `Decimal`, `JsonRepository` atómico | Pruebas unitarias y de persistencia en verde; ≥ 80 % cobertura en dominio; escenario de referencia reproducible |
| 2 | P0 | Servicios de aplicación (Validación, Ejecución y Defectos) | `ValidationService`, `ExecutionService`, `DefectService`, deduplicación de defectos abiertos, retest con historial inmutable | Pruebas unitarias e integración en verde para los 12 escenarios clave; ≥ 80 % cobertura en servicios |
| 3 | P0 | Interfaz Streamlit, QA Dashboard y publicación de demo | `app.py` con navegación lateral (`Dashboard`, `Trade Registration`, `Testing Lab`, `Defect Management`, `Reports`), métricas ejecutivas, modo dual (`local` / `session_temp`) con escenario `EUR/USD` precargado + botón «Restablecer datos de demo» y despliegue gratuito en Streamlit Community Cloud conectado a GitHub | Flujos E2E verificados con Streamlit `AppTest`, suite de regresión en verde y URL pública de demo operativa con sesiones aisladas |
| 4 | P1 | Reportes, landing GitHub Pages y mejoras opcionales | Exportación CSV, landing estática en GitHub Pages (`*.github.io`) enlazando a la demo `*.streamlit.app`, filtros de dashboard, métricas adicionales y reporte detallado de cobertura | Solo si P0 está cerrado sin comprometer el plazo del 30 de noviembre de 2026 13:00 COT |

## Fuera de alcance (MVP)

- **Capacidades financieras excluidas:** Market valuation, Mark-to-Market (MTM), discount curves, forward points, interest rate swaps (IRS), opciones financieras, calendarios bancarios internacionales, day-count conventions complejas, cálculos de intereses, otros instrumentos financieros.
- **Capacidades técnicas P2 excluidas:** Infraestructura cloud productiva (AWS, GCP, Azure, Kubernetes, contenedores gestionados propios), FastAPI, React, PostgreSQL, Redis, Celery, autenticación/autorización, API REST, persistencia multiusuario compartida con concurrencia ACID, transacciones bancarias productivas e integraciones externas (incluyendo Murex MX.3 o feeds de mercado). *(La publicación demostrativa gratuita en Streamlit Community Cloud con sesiones efímeras aisladas de datos sintéticos sí está incluida como entrega de demo; ver `ADR-0006`.)*

## Métricas de éxito

| Métrica | Tipo | Objetivo | Estado |
| --- | --- | --- | --- |
| Cobertura de pruebas automatizadas en dominio y servicios | Calidad | ≥ 80 % medido con `pytest-cov` | Decidido |
| Cobertura funcional de los 12 escenarios clave de testing | Calidad | 12/12 escenarios automatizados y en verde localmente | Decidido |
| Integridad de persistencia | Fiabilidad | 0 `Trade` inválidos persistidos en `trades.json` y 0 pérdidas de historial en retests | Decidido |
| Reproducibilidad del escenario de referencia (`EUR/USD`) | Negocio | Diferencia exacta `USD 1000.00` → `FAIL / AMOUNT_MISMATCH` en 100 % de corridas | Decidido |
| Cumplimiento de entrega MVP (P0) | Negocio | 100 % de P0 entregado antes del 2026-11-30 13:00 COT | Decidido |

## Prioridades y restricciones

Del bloque 8 del [descubrimiento](discovery.md): calibra los trade-offs de todo el steering.

- **Orden de prioridad:** 1. Integridad de cálculos financieros y pruebas automatizadas · 2. Cumplimiento del plazo (2026-11-30 13:00 COT) · 3. Separación limpia de responsabilidades y mantenibilidad · 4. Simplicidad local y cero dependencias innecesarias · 5. Funcionalidades P1 (CSV, filtros, métricas extra).
- **Intocable:** Precisión `Decimal` sin `float`, reglas `BR-01`..`BR-10`, preservación del historial de ejecuciones/retests, 0 `Trade` inválidos persistidos en `trades.json` y ejecución real de las pruebas principales.
- **Restricciones de negocio:** Fecha límite dura lunes 30 de noviembre de 2026 13:00 hora de Colombia; presupuesto de nube US\$ 0/mes (ver [tech.md](tech.md#requisitos-no-funcionales)); solo datos sintéticos; prohibido afirmar integración real con Murex MX.3; stack acotado al MVP local.

## Supuestos y riesgos

| Tipo | Descripción | Mitigación |
| --- | --- | --- |
| Supuesto | En entorno local el usuario opera secuencialmente sobre `data/*.json`; en la demo pública online cada visitante opera en una sesión efímera aislada (`session_temp`) sin estado compartido | Declarar ambos modos en README y `tech.md`; usar el mismo `JsonRepository` atómico sobre `data/` (local) o directorio temporal por sesión (demo) |
| Supuesto | Los datos iniciales de demostración pueden cargarse desde fixtures sintéticos reproducibles en `data/` y precargarse automáticamente al iniciar cada sesión de la demo web | Incluir el escenario de referencia `EUR/USD` en pruebas, fixture local y precarga automática + botón Reset en demo |
| Riesgo | Plazo muy ajustado (< 48 h hasta 2026-11-30 13:00 COT) pueda presionar el alcance | Aplicar recorte estricto: sacrificar P1 (CSV, landing GitHub Pages, filtros extra) antes que pruebas, integridad de dominio o publicación básica de la demo |
| Riesgo | Exposición pública de la demo sin login (`*.streamlit.app`): sueño del contenedor tras inactividad (cold start), almacenamiento efímero o abuso de entradas | Mostrar aviso visible de «Demo sintética efímera (sin Murex)», aislar datos por sesión, imponer tope de 500 registros y longitudes estrictas por sesión, y cero secretos/datos reales |
| Riesgo | Uso accidental de `float` en UI (widgets numéricos como `st.number_input`) que degrade precisión al pasar al dominio | Exigir captura textual (`st.text_input`) y parseo directo `Decimal(raw_str.strip())` en el borde de la UI sin paso por `float` (`ADR-0003`); cubrir con unit tests |
| Riesgo | Confusión sobre el propósito del prototipo frente a plataformas comerciales como Murex MX.3 | Documentar en README, UI y `AGENTS.md` que es un prototipo independiente con datos sintéticos |
| Riesgo | Fuga accidental de datos reales o secretos al repositorio Git | Mantener `.cursorignore`, `.gitignore` y revisión pre-commit (fase `/precommit-setup`) |

## Decisiones abiertas

Ninguna decisión de producto abierta pendiente. Las decisiones fundacionales previas (catálogo de 5 divisas de 2 decimales, redondeo `ROUND_HALF_UP`, severidad automática editable y registro de evidencias `INVALID` en Testing Lab manteniendo 0 `Trade` inválidos en `trades.json`) fueron aprobadas el 2026-11-28 e incorporadas en [Reglas financieras y convenciones del dominio](#reglas-financieras-y-convenciones-del-dominio) y `docs/adr/0003`–`0005`.

## Glosario

| Término | Significado |
| --- | --- |
| FX Forward | Contrato financiero para intercambiar dos divisas a un tipo de cambio pactado (`Forward Rate`) en una fecha futura (`Settlement Date`). |
| Trade ID | Identificador contractual único y obligatorio de una operación FX Forward (`BR-01`, hasta 64 caracteres). |
| Base Currency | Primera moneda del par de divisas cuyo nominal se expresa en `Base Notional` (p. ej. `EUR` en `EUR/USD`). |
| Quote Currency | Segunda moneda del par en la que se cotiza el `Forward Rate` y se calcula el importe esperado (p. ej. `USD` en `EUR/USD`). |
| Base Notional | Monto principal contractual expresado en `Base Currency` (`Decimal > 0`). |
| Forward Rate | Tipo de cambio pactado expresado en unidades de `Quote Currency` por 1 unidad de `Base Currency` (`Decimal > 0`, precisión decimal exacta sin truncar a 2 decimales). |
| Side | Dirección contractual del intercambio FX Forward (`BUY_BASE` o `SELL_BASE`, regla `BR-07`). |
| Cashflow | Flujo monetario contractual derivado de una operación FX Forward, compuesto por sus dos patas de intercambio (`Cashflow Leg`). |
| Cashflow Leg | Cada una de las dos patas del intercambio FX Forward: la moneda/importe que se recibe y la moneda/importe que se paga según `Side`. |
| Expected Quote Amount | Importe contractual esperado calculado por el motor como `Base Notional × Forward Rate` con precisión `Decimal` (`ROUND_HALF_UP`, `0.01`). |
| System Generated Quote Amount | Importe en `Quote Currency` reportado por el sistema simulado para contrastar contra `Expected Quote Amount`. |
| BUY_BASE | Dirección de operación en la que se recibe `Base Currency` y se paga `Quote Currency`. |
| SELL_BASE | Dirección de operación en la que se paga `Base Currency` y se recibe `Quote Currency`. |
| Trade Date | Fecha contractual en la que se acuerda la operación FX Forward. |
| Settlement Date | Fecha futura de liquidación del intercambio; debe ser estrictamente posterior a `Trade Date` (`BR-06`). |
| Tolerance | Margen decimal no negativo configurable (`Decimal >= 0`, inicial `USD 0.01`) dentro del cual una diferencia se considera `PASS`. |
| Rule Code | Código identificador de la regla financiera o hallazgo que produjo un resultado (p. ej. `BR-01`..`BR-10`, `AMOUNT_MISMATCH`). |
| PASS | Estado de ejecución cuando todas las reglas contractuales se cumplen y `abs(expected - generated) <= tolerance`. |
| FAIL | Estado de ejecución cuando la operación es válida pero `abs(expected - generated) > tolerance` (p. ej. código `AMOUNT_MISMATCH`). |
| INVALID | Estado cuando fallan condiciones de entrada o reglas contractuales (`BR-01`..`BR-07`, `BR-09`); ningún `Trade` inválido se persiste en `trades.json`, mientras que las evaluaciones `INVALID` de Testing Lab sobre un trade válido se registran en `executions.json` como evidencia auditable. |
| AMOUNT_MISMATCH | Código de regla/hallazgo emitido cuando la diferencia absoluta entre el importe esperado y el generado supera la tolerancia. |
| Execution | Registro histórico inmutable de una corrida de validación sobre un trade, con entradas, importes, diferencia, resultado y explicación de regla. |
| Defect | Incidencia trazable asociada a un trade, una regla y una ejecución fallida, con severidad, prioridad y ciclo de estados `OPEN` → `IN_PROGRESS` → `RESOLVED`. |
| Retest | Nueva ejecución de validación tras corregir una operación o escenario, que agrega un registro nuevo sin sobrescribir el historial anterior. |
| Evidence | Conjunto de datos verificables de una ejecución (valores esperados, generados, diferencia, tolerancia, regla disparada y timestamp). |
| UAT | User Acceptance Testing; validación funcional desde la perspectiva del analista financiero sobre escenarios de negocio reales/sintéticos. |
