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

Para empezar, se clona el repositorio, se activa `.venv`, se ejecutan las pruebas automatizadas con Pytest y se lanza la interfaz local con Streamlit; además, al finalizar el MVP se publica una demo interactiva gratuita en **Streamlit Community Cloud (`*.streamlit.app`)** conectada al repositorio de GitHub (opcionalmente enlazada desde `README.md` o una landing estática en GitHub Pages `*.github.io`), donde entrevistadores técnicos y usuarios finales pueden probar la herramienta en su navegador con sesiones aisladas precargadas con el escenario `EUR/USD`. *Nota de honestidad técnica: es una demostración independiente con datos sintéticos; no es un clon ni una integración productiva con Murex MX.3 ni con sistemas bancarios.*

## FAQ

### Del cliente

- **¿Qué pasa cuando falla?** Si una entrada incumple las reglas contractuales (`BR-01` a `BR-07`), el sistema responde `INVALID` con un mensaje comprensible y nunca persiste un `Trade` inválido en `trades.json`. Si falla una validación de entrada en Testing Lab sobre un trade válido (p. ej. `BR-09`), registra la evidencia `INVALID` en `executions.json` para el QA Dashboard. Si la diferencia de importe excede la tolerancia (`BR-08` a `BR-10`), registra `FAIL / AMOUNT_MISMATCH`, conserva la evidencia y habilita la gestión de defecto y posterior retest sin sobrescribir ejecuciones previas. Ante un fallo técnico de escritura en disco, la escritura atómica en JSON evita corromper los archivos existentes.
- **¿Mis datos estarán seguros?** El prototipo opera con datos sintéticos exclusivamente de demostración tanto en local como en la demo pública en Streamlit Community Cloud; no procesa datos bancarios reales, datos personales (PII) ni credenciales, y en la demo web cada sesión se aísla en un directorio temporal efímero sin compartir estado entre visitantes.
- **¿Por qué elegiría esto frente a otra opción?** Frente a hojas de cálculo manuales o scripts aislados, combina reglas financieras explícitas en `Decimal`, separación limpia de capas, trazabilidad inmutable de ejecuciones/retests, gestión estructurada de defectos y pruebas automatizadas reproducibles (unitarias, integración, regresión y UI) en una herramienta ligera sin sobrecarga de infraestructura.

### Internas

- **¿Es rentable o sostenible?** Sí: coste de infraestructura US\$ 0/mes ejecutándose en local y publicando la demo interactiva en el plan gratuito de Streamlit Community Cloud conectado a GitHub (con opción de landing estática en GitHub Pages). Se sostiene como activo técnico demostrativo de capacidades de QA financiero y arquitectura limpia.
- **¿Tenemos los recursos para que funcione?** Sí, siempre que el alcance se mantenga estrictamente en el MVP local (P0 obligatorio) y se recorten elementos P1 si peligra la fecha límite del lunes 30 de noviembre de 2026 a las 13:00 hora de Colombia.

## Bloques

### 1. Resultado de negocio

| Pregunta | Respuesta | Conclusión → dónde |
| --- | --- | --- |
| ¿Qué tiene que ser verdad cuando esto exista? | Debe existir un prototipo local independiente que registre operaciones FX Forward, valide reglas contractuales (`BR-01` a `BR-10`), calcule cashflows en `Decimal`, detecte diferencias contra importes simulados (`PASS`/`FAIL`/`INVALID`), gestione defectos con retest e historial intacto y muestre métricas en un QA Dashboard. | Visión y capacidades núcleo → [product.md](product.md#visión) |
| ¿Por qué ahora? | Necesidad de demostrar de forma tangible y verificable capacidades completas de QA financiero (Functional, Integration, Regression, E2E, UAT, Cashflow Validation y Defect Management) con entrega fija el 30 de noviembre de 2026 a la 1:00 p. m. COT. | Contexto de negocio y plazo → [product.md](product.md#contexto-de-negocio) |
| ¿Qué pasa si no se hace o se retrasa? | Sin controles automatizados preventivos, las inconsistencias en nominales, monedas, tasas, fechas o importes obligan a investigación manual, reprocesos y riesgo operativo; además se incumple el hito de entrega del 30 de noviembre de 2026. | Problema y urgencia → [product.md](product.md#problema) |
| ¿Cómo sabrás, con un número, que funcionó? | Cobertura automatizada ≥ 80 % en dominio y servicios, los 12 escenarios clave de prueba en verde, 0 operaciones (`Trade`) inválidas persistidas en `trades.json`, 0 pérdidas de historial tras retest y ejecución reproducible del escenario de referencia EUR/USD (diferencia USD 1 000.00 → `FAIL / AMOUNT_MISMATCH`). | Métricas cuantificables → [product.md](product.md#métricas-de-éxito) |
| ¿Qué no debe intentar resolver? | No es un clon ni integración con Murex MX.3 ni sistemas bancarios; excluye valoración de mercado (MTM), curvas de descuento, forward points, IRS, opciones, calendarios bancarios, day-count, intereses, infraestructura cloud productiva (AWS/Kubernetes/BD gestionada), API REST, autenticación y persistencia multiusuario compartida. | Límites explícitos → [product.md](product.md#fuera-de-alcance-mvp) |

### 2. Clientes y necesidades

| Pregunta | Respuesta | Conclusión → dónde |
| --- | --- | --- |
| ¿Quién lo va a usar? | 1) Un usuario técnico local (QA Engineer / Test Analyst) en desarrollo y pruebas; 2) Entrevistadores técnicos y usuarios finales que interactúan con la demo pública gratuita (`*.streamlit.app`) desde su navegador para registrar trades, ejecutar validaciones de cashflow, gestionar defectos y revisar el dashboard. | Perfiles de usuario (local + demo web) → [product.md](product.md#usuarios) |
| ¿Qué intenta lograr y qué hace hoy en su lugar? | Comprobar consistencia entre condiciones contractuales FX Forward y resultados generados; hoy suele hacerse con validaciones manuales, hojas de cálculo o controles dispersos sin trazabilidad de defectos ni retests automatizados. | Problema operativo → [product.md](product.md#problema) |
| ¿Qué es lo que más le frustra del modo actual? | Errores silenciosos por redondeos en punto flotante, pérdida de evidencia histórica al reejecutar pruebas, defectos duplicados para el mismo fallo y falta de reproducibilidad en regresión. | Principios de producto → [product.md](product.md#principios-de-producto) |
| ¿Por qué elegiría esto frente a lo que ya tiene? | Entrega validación determinista en `Decimal`, explicación explícita de la regla disparada, historial inmutable de ejecuciones, deduplicación de defectos abiertos y una interfaz institucional limpia con pruebas automatizadas locales. | Propuesta de valor → [product.md](product.md#casos-de-uso-principales) |
| ¿Qué tendría que pasar para que deje de usarlo? | Que los cálculos financieros pierdan precisión o reproducibilidad, que un retest sobrescriba evidencia anterior, que persista datos corruptos/inválidos o que las pruebas locales fallen al reproducirse. | Requisitos de calidad → [tech.md](tech.md#estándares-de-calidad) |

### 3. Confianza, fallos y datos

| Pregunta | Respuesta | Conclusión → dónde |
| --- | --- | --- |
| Si el sistema no funciona una hora, un día o una semana, ¿qué pasa? | Impacto bajo en producción porque no atiende operaciones bancarias reales; solo afecta la sesión local de pruebas o demostración técnica, aunque sí sería crítico si ocurre justo durante la entrega del 30 de noviembre de 2026. | Criticidad baja → [tech.md](tech.md#perfil-de-la-carga-de-trabajo) |
| ¿Qué datos maneja y qué pasaría si se perdieran, filtraran o fueran incorrectos? | Exclusivamente datos sintéticos de demostración (trades, ejecuciones, defectos en JSON y exportes CSV opcionales); sin PII ni datos reales. La filtración tiene impacto nulo, pero datos incorrectos o corruptos invalidarían la credibilidad técnica del QA. | Clasificación de datos e integridad → [tech.md](tech.md#perfil-de-la-carga-de-trabajo) |
| ¿Cuántos datos se pueden perder como máximo sin daño real? | En local, RPO = 0 ante interrupciones de guardado sobre un archivo JSON individual mediante escritura atómica (`os.replace`). En la demo pública (`Streamlit Community Cloud`), el almacenamiento es intencionalmente efímero y aislado por sesión, precargado con el escenario `EUR/USD` y restaurable en 1 clic. | RPO y recuperación → [tech.md](tech.md#requisitos-no-funcionales) |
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
| ¿Dónde deben vivir los datos? ¿Hay restricciones de país o región? | En local viven en `data/*.json` y `reports/*.csv`; en la demo pública en Streamlit Community Cloud viven en un directorio temporal efímero aislado por sesión sin retención permanente. Al ser 100 % sintéticos sin PII, no hay restricción regulatoria de residencia. | Residencia y efimeridad → [tech.md](tech.md#perfil-de-la-carga-de-trabajo) |
| ¿Alguien va a auditar el sistema? ¿Qué evidencia pediría? | Revisores técnicos y de QA auditarán código, specs, trazabilidad de requisitos a pruebas (`docs/traceability.md`), cobertura ≥ 80 %, reproducibilidad de cálculos `Decimal` y evidencias históricas de ejecuciones/defectos. | Evidencia y trazabilidad → [structure.md](structure.md#reglas-para-generar-specs) |
| ¿Qué es lo que más preocupa que pase? | Errores de precisión monetaria (uso accidental de `float`), persistencia de `Trade` inválidos en `trades.json`, sobrescritura del historial de ejecuciones, corrupción de JSON por escritura parcial o fuga accidental de secretos/datos reales al repositorio Git. | Riesgos técnicos y de seguridad → [product.md](product.md#supuestos-y-riesgos) |
| ¿Hay políticas internas que deban respetarse? | Spec-Driven Development estricto, arquitectura limpia sin acoplar dominio a UI/persistencia, no introducir dependencias fuera del stack sin justificación, no alterar reglas financieras sin actualizar specs y no declarar pruebas aprobadas sin ejecutarlas. | Políticas de ingeniería → [tech.md](tech.md#restricciones) |

### 6. Recursos y viabilidad

| Pregunta | Respuesta | Conclusión → dónde |
| --- | --- | --- |
| ¿Cuál es el presupuesto mensual de operación y construcción? | US\$ 0/mes: ejecución local open-source + despliegue demostrativo en el plan gratuito de Streamlit Community Cloud conectado a GitHub (y opcionalmente GitHub Pages estático); prohibido incorporar infraestructura paga. | Presupuesto cero → [tech.md](tech.md#requisitos-no-funcionales) |
| ¿Hay una fecha límite real? ¿Qué la provoca? | Sí: lunes 30 de noviembre de 2026 a la 1:00 p. m., hora de Colombia (menos de 48 horas desde la fundación el 28 de noviembre de 2026). | Fecha límite dura → [product.md](product.md#prioridades-y-restricciones) |
| ¿Quién lo construye, qué sabe hacer y cuánto tiempo dedica? | Ingeniero propietario asistido por agentes bajo Kiro/KSpec, con dominio de Python, Clean Architecture y testing; dedicación intensiva enfocada al MVP dentro de la ventana hasta el 30 de noviembre de 2026. | Capacidad del equipo → [product.md](product.md#contexto-de-negocio) |
| ¿Cómo se sostiene el proyecto? | Uso personal/portafolio profesional y demostración técnica de QA financiero; sin dependencia de ingresos ni facturación cloud. | Sostenibilidad → [product.md](product.md#contexto-de-negocio) |
| ¿Hay tecnologías obligatorias o prohibidas? | Obligatorias: Python 3 (3.11.9 en `.venv`), Streamlit, `dataclasses`/`Enum`/`Decimal`/`datetime`, JSON (`pathlib`, `json`), Pytest, `pytest-cov`, Streamlit AppTest, Git/GitHub. Prohibidas en MVP: FastAPI, React, PostgreSQL, Redis, Celery, Kubernetes y AWS/cloud. | Stack y restricciones → [tech.md](tech.md#stack) |

### 7. Estado actual e integraciones

| Pregunta | Respuesta | Conclusión → dónde |
| --- | --- | --- |
| ¿Qué existe hoy? | Repositorio Git inicializado en rama `feature/fundacion_proyecto`, entorno virtual `.venv` con Python 3.11.9, Streamlit 1.67.0, Pytest 9.2.0 y pytest-cov 7.1.0, más las plantillas base de Kiro (`.kiro/`, `AGENTS.md`, `.cursorignore`). No existe código de aplicación aún. | Línea base del repo → [structure.md](structure.md#organización-de-carpetas) |
| ¿Qué datos hay que migrar o importar? | Ninguna migración desde sistemas productivos; se inicializarán datasets sintéticos de demostración en `data/` (incluyendo el escenario de referencia EUR/USD 100 000.00 @ 1.1000). | Datos iniciales → [tech.md](tech.md#entornos-y-configuración) |
| ¿Con qué sistemas o servicios externos tiene que hablar? | Ningún sistema bancario ni API financiera externa en tiempo de ejecución; el sistema simulado se modela localmente en el laboratorio de pruebas. GitHub aloja el repositorio y CI, y Streamlit Community Cloud despliega la demo interactiva desde la rama `main`. | Integraciones y publicación demo → [tech.md](tech.md#arquitectura) |
| ¿Cuánto volumen hay hoy y cómo crece? | Volumen bajo y controlado de demostración (hasta 500 registros sintéticos por archivo JSON local; sin picos concurrentes). | Escala del perfil → [tech.md](tech.md#perfil-de-la-carga-de-trabajo) |
| ¿Hay usuarios en varios países o zonas horarias? | Uso local en una única máquina (referencia horaria: Colombia, UTC-5); las fechas contractuales FX se modelan como `date` sin ambigüedad horaria y las marcas de tiempo de auditoría en UTC ISO 8601. | Manejo de fechas → [tech.md](tech.md#arquitectura) |

### 8. Prioridades y trade-offs

| Pregunta | Respuesta | Conclusión → dónde |
| --- | --- | --- |
| Si hubiera que sacrificar algo, ¿en qué orden? | Primero capacidades P2 (infraestructura cloud productiva AWS/K8s, API REST, auth, persistencia multiusuario compartida), luego funcionalidades P1 (exportación CSV, landing estática GitHub Pages, filtros avanzados, métricas adicionales) y estética decorativa; nunca pruebas principales ni integridad de cálculos. | Orden de prioridades → [product.md](product.md#prioridades-y-restricciones) |
| ¿Qué es intocable aunque cueste más? | Precisión monetaria con `Decimal` (cero `float`), cumplimiento exacto de `BR-01` a `BR-10`, preservación inmutable del historial de ejecuciones/retests, 0 `Trade` inválidos en `trades.json` y suite de pruebas automatizadas en verde. | Intocables → [product.md](product.md#prioridades-y-restricciones) |
| ¿Qué aceptarías hacer a mano al principio para salir antes? | Carga manual o por fixture JSON de datos sintéticos, operación local manual sin despliegue automatizado y filtros básicos si el plazo apremia. | Simplificaciones válidas → [product.md](product.md#alcance-del-mvp) |
| ¿Qué decisión sería difícil de revertir y conviene pensar con calma? | El contrato de los modelos de dominio (serialización exacta de `Decimal`, estructura inmutable de ejecuciones y vinculación trade-ejecución-defecto) y el límite limpio entre dominio, servicios y persistencia. | Candidatos a ADR → [structure.md](structure.md#decisiones-de-arquitectura-vigentes) |
| ¿Qué riesgo estás dispuesto a asumir conscientemente? | Persistencia local en JSON sin concurrencia multiusuario ni transacciones ACID de base de datos, ausencia de autenticación, ausencia de cifrado de aplicación sobre datos sintéticos y ausencia de despliegue cloud/monitoreo 24/7. | Candidatos a Riesgos aceptados → [tech.md](tech.md#riesgos-aceptados) |

## Ideas para el diseño

- Mantener `src/fxqa/domain/` 100 % libre de dependencias externas (solo biblioteca estándar Python) para facilitar pruebas unitarias instantáneas y portabilidad futura si se migra a PostgreSQL o FastAPI en una fase post-MVP.
- Encapsular la persistencia JSON detrás de protocolos/interfaces en repositorios con escritura atómica (`tempfile.NamedTemporaryFile` en el mismo directorio + `os.replace`) y validación al leer.
- Usar `streamlit.testing.v1.AppTest` para validar flujos clave de interfaz sin levantar navegador externo.
- Incluir un botón o fixture para cargar el escenario de referencia EUR/USD (100 000.00 @ 1.1000 vs 111 000.00) facilitando la demostración inmediata.

## Preguntas abiertas

Ninguna pregunta abierta pendiente. Las cinco preguntas levantadas en el descubrimiento inicial (catálogo de divisas, estrategia de redondeo `Decimal`, asignación de severidad/prioridad, umbral de registros JSON y política de auditoría de ejecuciones `INVALID`) fueron resueltas y aprobadas por el propietario el 2026-11-28, quedando incorporadas como decisiones firmes en [product.md](product.md), [tech.md](tech.md) y `docs/adr/0003`–`0005`.
