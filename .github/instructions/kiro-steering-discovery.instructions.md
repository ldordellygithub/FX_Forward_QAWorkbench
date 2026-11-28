---
name: kiro-steering-discovery
description: "Descubrimiento del proyecto (Working Backwards y prioridades operativas) con las preguntas y respuestas de los 8 bloques - resultado de negocio, clientes, fallos y datos, partes interesadas, cumplimiento, recursos, estado actual y prioridades. Léelo antes de escribir requisitos, cambiar el alcance o decidir un trade-off."
---
<!-- Generado por kspec desde .kiro/steering/discovery.md. No lo edites aquí: edita el original. -->

# Descubrimiento — FX Forward QA Workbench

> Registro del descubrimiento del proyecto a partir del contexto y alcance confirmados por el propietario.
> Cada conclusión indica a qué sección del steering llega. Sesiones: 2026-11-28 (bloques 1-8).

## Comunicado (una página)

**FX Forward QA Workbench automatiza la validación contractual, el cálculo de cashflows y la gestión trazable de defectos para operaciones FX Forward en un entorno local verificable.**

Dirigido a analistas de aseguramiento de calidad financiera (QA Engineers / Test Analysts) y analistas de negocio de operaciones de tesorería que necesitan demostrar controles preventivos sobre operaciones FX Forward. Hoy, las discrepancias entre condiciones contractuales registradas y los importes generados durante el procesamiento obligan a revisiones manuales propensas a error, reprocesos costosos y pérdida de evidencia cuando una operación se corrige y se vuelve a probar.

**FX Forward QA Workbench** es un prototipo técnico independiente en Python y Streamlit que registra operaciones FX Forward sintéticas, aplica reglas contractuales explícitas (`BR-01` a `BR-10`), calcula cashflows simplificados con precisión `Decimal`, compara el importe esperado frente al generado por un sistema simulado con tolerancia configurable, abre y gestiona defectos sin duplicados innecesarios y conserva todo el historial de ejecuciones y retests en un dashboard ejecutivo.

El usuario registra una operación (por ejemplo, compra de EUR 100 000.00 frente a USD a forward rate 1.1000, esperado USD 110 000.00), ejecuta la validación contra un importe simulado de USD 111 000.00, obtiene de inmediato `FAIL / AMOUNT_MISMATCH` con diferencia de USD 1 000.00 y evidencia registrada, crea o consulta el defecto en estado `OPEN`, corrige el escenario y ejecuta un retest que pasa a `PASS` sin sobrescribir la evidencia previa.

> «En minutos puedo demostrar de punta a punta cómo detectar una desviación de USD 1 000.00 en un FX Forward, registrar el defecto, retestear tras la corrección y auditar todo el historial con cálculos reproducibles.» — Analista de QA Financiero (perfil objetivo).

Para empezar, se clona el repositorio, se activa `.venv`, se ejecutan las pruebas automatizadas con Pytest y se lanza la interfaz local con Streamlit usando datos sintéticos de demostración. *Nota de honestidad técnica: es una demostración independiente con datos sintéticos; no es un clon ni una integración productiva con Murex MX.3 ni con sistemas bancarios.*

## FAQ

### Del cliente

- **¿Qué pasa cuando falla?** Si una entrada incumple las reglas contractuales (`BR-01` a `BR-07`), el sistema responde `INVALID` con un mensaje comprensible y no persiste datos inválidos. Si la diferencia de importe excede la tolerancia (`BR-08` a `BR-10`), registra `FAIL / AMOUNT_MISMATCH`, conserva la evidencia y habilita la gestión de defecto y posterior retest sin sobrescribir ejecuciones previas. Ante un fallo técnico de escritura en disco, la escritura atómica en JSON evita corromper los archivos existentes.
- **¿Mis datos estarán seguros?** El prototipo opera 100 % en local con datos sintéticos exclusivamente de demostración; no procesa datos bancarios reales, datos personales (PII) ni credenciales, y no realiza conexiones externas.
- **¿Por qué elegiría esto frente a otra opción?** Frente a hojas de cálculo manuales o scripts aislados, combina reglas financieras explícitas en `Decimal`, separación limpia de capas, trazabilidad inmutable de ejecuciones/retests, gestión estructurada de defectos y pruebas automatizadas reproducibles (unitarias, integración, regresión y UI) en una herramienta ligera sin sobrecarga de infraestructura.

### Internas

- **¿Es rentable o sostenible?** Sí: coste de infraestructura US\$ 0/mes al ejecutarse completamente en entorno local sobre herramientas open-source (Python, Streamlit, Pytest, JSON). Se sostiene como activo técnico demostrativo de capacidades de QA financiero y arquitectura limpia.
- **¿Tenemos los recursos para que funcione?** Sí, siempre que el alcance se mantenga estrictamente en el MVP local (P0 obligatorio) y se recorten elementos P1 si peligra la fecha límite del lunes 30 de noviembre de 2026 a las 13:00 hora de Colombia.

## Bloques

### 1. Resultado de negocio

| Pregunta | Respuesta | Conclusión → dónde |
| --- | --- | --- |
| ¿Qué tiene que ser verdad cuando esto exista? | Debe existir un prototipo local independiente que registre operaciones FX Forward, valide reglas contractuales (`BR-01` a `BR-10`), calcule cashflows en `Decimal`, detecte diferencias contra importes simulados (`PASS`/`FAIL`/`INVALID`), gestione defectos con retest e historial intacto y muestre métricas en un QA Dashboard. | Visión y capacidades núcleo → [product.md](product.md#visión) |
| ¿Por qué ahora? | Necesidad de demostrar de forma tangible y verificable capacidades completas de QA financiero (Functional, Integration, Regression, E2E, UAT, Cashflow Validation y Defect Management) con entrega fija el 30 de noviembre de 2026 a la 1:00 p. m. COT. | Contexto de negocio y plazo → [product.md](product.md#contexto-de-negocio) |
| ¿Qué pasa si no se hace o se retrasa? | Sin controles automatizados preventivos, las inconsistencias en nominales, monedas, tasas, fechas o importes obligan a investigación manual, reprocesos y riesgo operativo; además se incumple el hito de entrega del 30 de noviembre de 2026. | Problema y urgencia → [product.md](product.md#problema) |
| ¿Cómo sabrás, con un número, que funcionó? | Cobertura automatizada ≥ 80 % en dominio y servicios, los 12 escenarios clave de prueba en verde, 0 operaciones (`Trade`) inválidas persistidas en `trades.json`, 0 pérdidas de historial tras retest y ejecución reproducible del escenario de referencia EUR/USD (diferencia USD 1 000.00 → `FAIL / AMOUNT_MISMATCH`). | Métricas cuantificables → [product.md](product.md#métricas-de-éxito) |
| ¿Qué no debe intentar resolver? | No es un clon ni integración con Murex MX.3 ni sistemas bancarios; excluye valoración de mercado (MTM), curvas de descuento, forward points, IRS, opciones, calendarios bancarios, day-count, intereses, despliegue cloud, API REST, auth y multiusuario. | Límites explícitos → [product.md](product.md#fuera-de-alcance-mvp) |

### 2. Clientes y necesidades

| Pregunta | Respuesta | Conclusión → dónde |
| --- | --- | --- |
| ¿Quién lo va a usar? | Un usuario técnico local (QA Engineer / Test Analyst financiero o evaluador técnico) en sesiones interactivas desde navegador local para registrar trades, ejecutar pruebas de cashflow, gestionar defectos y revisar métricas. | Perfil de usuario y monousuario → [product.md](product.md#usuarios) |
| ¿Qué intenta lograr y qué hace hoy en su lugar? | Comprobar consistencia entre condiciones contractuales FX Forward y resultados generados; hoy suele hacerse con validaciones manuales, hojas de cálculo o controles dispersos sin trazabilidad de defectos ni retests automatizados. | Problema operativo → [product.md](product.md#problema) |
| ¿Qué es lo que más le frustra del modo actual? | Errores silenciosos por redondeos en punto flotante, pérdida de evidencia histórica al reejecutar pruebas, defectos duplicados para el mismo fallo y falta de reproducibilidad en regresión. | Principios de producto → [product.md](product.md#principios-de-producto) |
| ¿Por qué elegiría esto frente a lo que ya tiene? | Entrega validación determinista en `Decimal`, explicación explícita de la regla disparada, historial inmutable de ejecuciones, deduplicación de defectos abiertos y una interfaz institucional limpia con pruebas automatizadas locales. | Propuesta de valor → [product.md](product.md#casos-de-uso-principales) |
| ¿Qué tendría que pasar para que deje de usarlo? | Que los cálculos financieros pierdan precisión o reproducibilidad, que un retest sobrescriba evidencia anterior, que persista datos corruptos/inválidos o que las pruebas locales fallen al reproducirse. | Requisitos de calidad → [tech.md](tech.md#estándares-de-calidad) |

### 3. Confianza, fallos y datos

| Pregunta | Respuesta | Conclusión → dónde |
| --- | --- | --- |
| Si el sistema no funciona una hora, un día o una semana, ¿qué pasa? | Impacto bajo en producción porque no atiende operaciones bancarias reales; solo afecta la sesión local de pruebas o demostración técnica, aunque sí sería crítico si ocurre justo durante la entrega del 30 de noviembre de 2026. | Criticidad baja → [tech.md](tech.md#perfil-de-la-carga-de-trabajo) |
| ¿Qué datos maneja y qué pasaría si se perdieran, filtraran o fueran incorrectos? | Exclusivamente datos sintéticos de demostración (trades, ejecuciones, defectos en JSON y exportes CSV opcionales); sin PII ni datos reales. La filtración tiene impacto nulo, pero datos incorrectos o corruptos invalidarían la credibilidad técnica del QA. | Clasificación de datos e integridad → [tech.md](tech.md#perfil-de-la-carga-de-trabajo) |
| ¿Cuántos datos se pueden perder como máximo sin daño real? | Para operaciones ya confirmadas en disco, RPO = 0 local mediante escritura atómica (archivo temporal + reemplazo seguro); ante pérdida total del equipo, los datasets sintéticos son reproducibles desde el repositorio/fixtures. | RPO y recuperación → [tech.md](tech.md#requisitos-no-funcionales) |
| ¿En qué momentos sería peor un fallo? | Durante la ventana de entrega y demostración del lunes 30 de noviembre de 2026 a la 1:00 p. m. hora de Colombia. | Ventana crítica de entrega → [product.md](product.md#prioridades-y-restricciones) |
| ¿Qué espera el usuario que pase con sus datos si deja de usarlo? | Al vivir en archivos JSON locales dentro de `data/` (y exportes en `reports/`), el usuario conserva control total para archivarlos, versionar fixtures sintéticos o eliminarlos localmente. | Ciclo de vida local → [tech.md](tech.md#entornos-y-configuración) |

### 4. Partes interesadas y gobierno

| Pregunta | Respuesta | Conclusión → dónde |
| --- | --- | --- |
| ¿Quién patrocina o paga el proyecto y qué espera a cambio? | El propietario/ingeniero del proyecto (sin patrocinador bancario externo); espera un prototipo limpio, mantenible, completamente probado y listo para demostración técnica. | Patrocinio interno → [product.md](product.md#partes-interesadas) |
| ¿Quién decide el alcance y quién aprueba cambios o excepciones? | El propietario del proyecto aprueba cada fase del flujo Spec-Driven (steering, requisitos, diseño, tareas y cualquier cambio a reglas financieras). | Gobierno de cambios → [product.md](product.md#partes-interesadas) |
| ¿Quién lo opera y da soporte, y en qué horario? | El propio autor/usuario en su máquina local bajo demanda; no existe operación 24/7 ni soporte productivo. | Operación local → [tech.md](tech.md#operación) |
| ¿Qué otras personas, equipos o sistemas se ven afectados? | Evaluadores o revisores técnicos que inspeccionen el repositorio, ejecuten las pruebas y revisen la demostración; ningún sistema externo ni bancario se ve afectado. | Partes interesadas → [product.md](product.md#partes-interesadas) |
| ¿Quién debe enterarse cuando algo falla? | El propio usuario/desarrollador en tiempo real mediante mensajes claros en la interfaz Streamlit, salidas de Pytest y logs locales; no se requieren alertas externas. | Observabilidad y alertas → [tech.md](tech.md#observabilidad) |

### 5. Cumplimiento, gobierno y riesgo

| Pregunta | Respuesta | Conclusión → dónde |
| --- | --- | --- |
| ¿Qué leyes, normas o contratos aplican? | No aplican regulaciones bancarias productivas ni normativas de datos personales porque el prototipo es independiente y prohíbe expresamente datos reales y PII; sí aplica honestidad de marca (no presentarlo como integración con Murex MX.3). | Alcance normativo y restricciones → [product.md](product.md#prioridades-y-restricciones) |
| ¿Dónde deben vivir los datos? ¿Hay restricciones de país o región? | Exclusivamente en el sistema de archivos local del usuario (`data/*.json`, `reports/*.csv`); sin almacenamiento ni transferencia a regiones en la nube. | Residencia local → [tech.md](tech.md#perfil-de-la-carga-de-trabajo) |
| ¿Alguien va a auditar el sistema? ¿Qué evidencia pediría? | Revisores técnicos y de QA auditarán código, specs, trazabilidad de requisitos a pruebas (`docs/traceability.md`), cobertura ≥ 80 %, reproducibilidad de cálculos `Decimal` y evidencias históricas de ejecuciones/defectos. | Evidencia y trazabilidad → [structure.md](structure.md#reglas-para-generar-specs) |
| ¿Qué es lo que más preocupa que pase? | Errores de precisión monetaria (uso accidental de `float`), persistencia de datos inválidos, sobrescritura del historial de ejecuciones, corrupción de JSON por escritura parcial o fuga accidental de secretos/datos reales al repositorio Git. | Riesgos técnicos y de seguridad → [product.md](product.md#supuestos-y-riesgos) |
| ¿Hay políticas internas que deban respetarse? | Spec-Driven Development estricto, arquitectura limpia sin acoplar dominio a UI/persistencia, no introducir dependencias fuera del stack sin justificación, no alterar reglas financieras sin actualizar specs y no declarar pruebas aprobadas sin ejecutarlas. | Políticas de ingeniería → [tech.md](tech.md#restricciones) |

### 6. Recursos y viabilidad

| Pregunta | Respuesta | Conclusión → dónde |
| --- | --- | --- |
| ¿Cuál es el presupuesto mensual de operación y construcción? | US\$ 0/mes de operación en nube (ejecución 100 % local con software open-source); no se permite incorporar infraestructura paga ni servicios cloud en el MVP. | Presupuesto cero → [tech.md](tech.md#requisitos-no-funcionales) |
| ¿Hay una fecha límite real? ¿Qué la provoca? | Sí: lunes 30 de noviembre de 2026 a la 1:00 p. m., hora de Colombia (menos de 48 horas desde la fundación el 28 de noviembre de 2026). | Fecha límite dura → [product.md](product.md#prioridades-y-restricciones) |
| ¿Quién lo construye, qué sabe hacer y cuánto tiempo dedica? | Ingeniero propietario asistido por agentes bajo Kiro/KSpec, con dominio de Python, Clean Architecture y testing; dedicación intensiva enfocada al MVP dentro de la ventana hasta el 30 de noviembre de 2026. | Capacidad del equipo → [product.md](product.md#contexto-de-negocio) |
| ¿Cómo se sostiene el proyecto? | Uso personal/portafolio profesional y demostración técnica de QA financiero; sin dependencia de ingresos ni facturación cloud. | Sostenibilidad → [product.md](product.md#contexto-de-negocio) |
| ¿Hay tecnologías obligatorias o prohibidas? | Obligatorias: Python 3 (3.11.9 en `.venv`), Streamlit, `dataclasses`/`Enum`/`Decimal`/`datetime`, JSON (`pathlib`, `json`), Pytest, `pytest-cov`, Streamlit AppTest, Git/GitHub. Prohibidas en MVP: FastAPI, React, PostgreSQL, Redis, Celery, Kubernetes y AWS/cloud. | Stack y restricciones → [tech.md](tech.md#stack) |

### 7. Estado actual e integraciones

| Pregunta | Respuesta | Conclusión → dónde |
| --- | --- | --- |
| ¿Qué existe hoy? | Repositorio Git inicializado en rama `feature/fundacion_proyecto`, entorno virtual `.venv` con Python 3.11.9, Streamlit 1.67.0, Pytest 9.2.0 y pytest-cov 7.1.0, más las plantillas base de Kiro (`.kiro/`, `AGENTS.md`, `.cursorignore`). No existe código de aplicación aún. | Línea base del repo → [structure.md](structure.md#organización-de-carpetas) |
| ¿Qué datos hay que migrar o importar? | Ninguna migración desde sistemas productivos; se inicializarán datasets sintéticos de demostración en `data/` (incluyendo el escenario de referencia EUR/USD 100 000.00 @ 1.1000). | Datos iniciales → [tech.md](tech.md#entornos-y-configuración) |
| ¿Con qué sistemas o servicios externos tiene que hablar? | Ninguno en tiempo de ejecución; el sistema simulado se modela localmente mediante el importe generado suministrado en el laboratorio de pruebas. Solo Git/GitHub para control de versiones y CI. | Cero integraciones externas → [tech.md](tech.md#arquitectura) |
| ¿Cuánto volumen hay hoy y cómo crece? | Volumen bajo y controlado de demostración (decenas a pocos cientos de operaciones, ejecuciones y defectos en archivos JSON locales; sin picos concurrentes). Ver `D-4`. | Escala del perfil → [tech.md](tech.md#perfil-de-la-carga-de-trabajo) |
| ¿Hay usuarios en varios países o zonas horarias? | Uso local en una única máquina (referencia horaria: Colombia, UTC-5); las fechas contractuales FX se modelan como `date` sin ambigüedad horaria y las marcas de tiempo de auditoría en UTC ISO 8601 (*Propuesto*). | Manejo de fechas → [tech.md](tech.md#arquitectura) |

### 8. Prioridades y trade-offs

| Pregunta | Respuesta | Conclusión → dónde |
| --- | --- | --- |
| Si hubiera que sacrificar algo, ¿en qué orden? | Primero funcionalidades P2 (fuera de alcance: cloud, API, auth, multiusuario), luego funcionalidades P1 (exportación CSV, filtros avanzados, métricas adicionales, cobertura detallada) y estética decorativa; nunca pruebas principales ni integridad de cálculos. | Orden de prioridades → [product.md](product.md#prioridades-y-restricciones) |
| ¿Qué es intocable aunque cueste más? | Precisión monetaria con `Decimal` (cero `float`), cumplimiento exacto de `BR-01` a `BR-10`, preservación inmutable del historial de ejecuciones/retests, no persistir datos inválidos y suite de pruebas automatizadas en verde. | Intocables → [product.md](product.md#prioridades-y-restricciones) |
| ¿Qué aceptarías hacer a mano al principio para salir antes? | Carga manual o por fixture JSON de datos sintéticos, operación local manual sin despliegue automatizado y filtros básicos si el plazo apremia. | Simplificaciones válidas → [product.md](product.md#alcance-del-mvp) |
| ¿Qué decisión sería difícil de revertir y conviene pensar con calma? | El contrato de los modelos de dominio (serialización exacta de `Decimal`, estructura inmutable de ejecuciones y vinculación trade-ejecución-defecto) y el límite limpio entre dominio, servicios y persistencia. | Candidatos a ADR → [structure.md](structure.md#decisiones-de-arquitectura-vigentes) |
| ¿Qué riesgo estás dispuesto a asumir conscientemente? | Persistencia local en JSON sin concurrencia multiusuario ni transacciones ACID de base de datos, ausencia de autenticación, ausencia de cifrado de aplicación sobre datos sintéticos y ausencia de despliegue cloud/monitoreo 24/7. | Candidatos a Riesgos aceptados → [tech.md](tech.md#riesgos-aceptados) |

## Ideas para el diseño

- Mantener `src/fxqa/domain/` 100 % libre de dependencias externas (solo biblioteca estándar Python) para facilitar pruebas unitarias instantáneas y portabilidad futura si se migra a PostgreSQL o FastAPI en una fase post-MVP.
- Encapsular la persistencia JSON detrás de protocolos/interfaces en repositorios con escritura atómica (`tempfile.NamedTemporaryFile` en el mismo directorio + `os.replace`) y validación al leer.
- Usar `streamlit.testing.v1.AppTest` para validar flujos clave de interfaz sin levantar navegador externo.
- Incluir un botón o fixture para cargar el escenario de referencia EUR/USD (100 000.00 @ 1.1000 vs 111 000.00) facilitando la demostración inmediata.

## Preguntas abiertas

| ID | Pregunta | Por qué importa | Bloquea |
| --- | --- | --- | --- |
| D-1 | ¿Qué códigos de moneda ISO 4217 exactos conforman el conjunto soportado por `BR-03` en el MVP además de `EUR` y `USD`? | Define el catálogo de validación en dominio y las opciones de los formularios de registro. | Fase 1 (spec de dominio) |
| D-2 | ¿Qué modo de redondeo `Decimal` explícito se adopta (`ROUND_HALF_UP` vs `ROUND_HALF_EVEN`) para el cálculo a 2 decimales? | Las reglas financieras exigen redondeo explícito y documentado para garantizar reproducibilidad en valores límite (p. ej. `.005`). | Fase 1 (spec de dominio) |
| D-3 | ¿Cómo se determinan la severidad y prioridad de un defecto creado desde un `FAIL`: mediante regla automática por magnitud/regla o asignación editable con valor por defecto? | Define los campos obligatorios y la lógica de `DefectService` y del módulo Defect Management. | Fase 2 (spec de servicios) |
| D-4 | ¿Qué volumen máximo de registros sintéticos se espera en los archivos JSON locales (p. ej. hasta 500 vs miles de registros)? | Confirma si la lectura/escritura completa de JSON en memoria cumple el objetivo de latencia sin índices adicionales. | Fase 1 (spec de persistencia) |
| D-5 | ¿Las evaluaciones con resultado `INVALID` en Testing Lab (p. ej. fallo de `BR-09`) deben persistirse en `executions.json` como evidencia de auditoría para el QA Dashboard o solo contarse en memoria de sesión? | Resuelve la coherencia entre el contador `INVALID` del QA Dashboard y la política de no persistir `Trade` inválidos. | Fase 1 (spec de dominio y persistencia) |
