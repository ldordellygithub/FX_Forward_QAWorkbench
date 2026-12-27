# Instrucciones para agentes

Este proyecto usa desarrollo guiado por specs, al estilo de Kiro.

- Contexto permanente: `.kiro/steering/*.md` (product, tech, structure y los que añadas).
  Antes de proponer cambios, lee los que no tienen front matter o tienen `inclusion: always`.
  Los demás se cargan según su `inclusion` (`fileMatch`, `auto`, `manual`), como en Kiro.
  Cursor y VS Code generan rules/instructions `kiro-steering-*`: edita el steering, no esas copias.
- Cada funcionalidad vive en `.kiro/specs/<nombre>/` con `requirements.md`, `design.md` y
  `tasks.md` (o `bugfix.md` en lugar de `requirements.md` para un bug).
- Tres fases con aprobación del usuario entre una y otra. No avances de fase sin aprobación
  explícita y no escribas código de la funcionalidad durante las fases de spec.
- Criterios de aceptación en EARS: `WHEN <evento> THEN the system SHALL <respuesta>`.
- Cada tarea cita los requisitos que cubre: `_Requirements: X.Y_`.
- Comandos: `/spec-new`, `/spec-design`, `/spec-tasks`, `/spec-next`, `/spec-run`,
  `/spec-quick`, `/spec-bugfix`, `/spec-new-design-first`, `/spec-requirements`,
  `/spec-analyze`, `/spec-sync`, `/spec-converge`, `/spec-lint`, `/spec-status`, `/steering-generate`,
  `/architecture-diagrams`.
- Diagramas de arquitectura como código en `docs/architecture/` (modelo `diagrams.py` o vistas Mermaid).
  Si un cambio afecta a un componente, un flujo o una entidad, actualízalos y deja `kspec diagrams check` en verde.
- Decisiones de arquitectura como ADR en `docs/adr/` (`kspec adr new "<título>"`). La documentación arquitectónica
  bloquea: `kspec lint`, `kspec diagrams check`, `/spec-converge` y CI fallan si falta.
- Fase 0 · Fundación antes de la primera spec: steering, estrategia Git (`/git-strategy` → `.kiro/steering/git.md`),
  pre-commit y CI. `kspec foundation` dice qué falta; sin ella, `/spec-new` se detiene.
- Negocio y necesidades en `.kiro/steering/discovery.md` (`/discovery`, 8 bloques): léelo antes de escribir
  requisitos o cambiar el alcance. Cada spec nueva empieza con sus 5 preguntas «Por funcionalidad».
- Arquitectura según los seis pilares de Well-Architected del proveedor del perfil (AWS por defecto, Google Cloud
  como segunda opción; etiquetas en minúsculas en Google Cloud): el perfil de la carga de `tech.md` calibra las
  decisiones; lo que no se aplica va a "Riesgos aceptados" con su motivo. Antes del primer despliegue con datos
  reales: `/production-readiness` y `kspec readiness` en verde.
- Git: nunca se trabaja sobre `main`; una rama por spec y un commit por tarea con `Refs: <spec>#<tarea>`, siempre con
  confirmación del usuario. El PR se abre con `/spec-pr`. Reglas y comandos: `docs/guia-de-desarrollo.md`.
- Matriz de trazabilidad en `docs/traceability.md`, generada con `kspec trace` (no se edita a mano). Cada prueba
  que verifica un criterio lleva su etiqueta: `@pytest.mark.req("<spec>:2.1")` o `[req <spec>:2.1]` en el título.
  `kspec trace check` y CI fallan si la matriz está desactualizada, si hay pruebas huérfanas o si una spec cerrada
  tiene criterios sin prueba ni verificación manual (`manual-checks.md`).
- Hooks del proyecto en `.kiro/hooks/*.json` (formato de Kiro 1.x; también se leen los `*.kiro.hook` de 0.x). Solo se ejecutan si el usuario
  los aprobó con `kspec hooks trust`; nunca ejecutes ese comando tú.
- Nunca leas ni escribas secretos. Respeta `.cursorignore`.

## Reglas específicas de FX Forward QA Workbench

Además del flujo general de Kiro, todo agente de desarrollo o revisión que trabaje en este repositorio debe cumplir sin excepción:

- **Leer el steering antes de actuar:** revisar `.kiro/steering/product.md`, `tech.md`, `structure.md` y `discovery.md` antes de proponer diseño o escribir código.
- **Consultar especificaciones vigentes:** trabajar exclusivamente contra specs aprobadas en `.kiro/specs/`; no implementar capacidades fuera del MVP ni resolver por cuenta propia decisiones abiertas (`P-n`, `T-n`, `D-n`).
- **Proteger las reglas financieras:** nunca alterar las reglas `BR-01` a `BR-10`, la fórmula `Expected Quote Amount = Base Notional × Forward Rate`, las direcciones `BUY_BASE`/`SELL_BASE`, la regla de aceptación (`PASS`/`FAIL`/`INVALID`) ni el uso obligatorio de `Decimal` (prohibido `float`) sin actualizar antes la especificación correspondiente y obtener aprobación.
- **Respetar la separación de capas:** mantener `src/fxqa/domain/` libre de Streamlit e I/O; no colocar cálculos financieros en `app.py` ni omitir el repositorio JSON atómico.
- **Dependencias mínimas:** no introducir nuevas dependencias (ni FastAPI, React, PostgreSQL, Redis, Celery, Kubernetes o servicios cloud productivos) sin justificación explícita y aprobación previa. La publicación demostrativa gratuita en Streamlit Community Cloud con sesiones aisladas y datos sintéticos está aprobada en `docs/adr/0006-despliegue-demo-streamlit-cloud-y-aislamiento-por-sesion.md`.
- **Cambios pequeños, verificables y probados:** implementar cambios incrementales, añadir pruebas automatizadas (`@pytest.mark.req`) para cada regla o comportamiento nuevo y **ejecutar las pruebas localmente antes de declarar completada una tarea**. Nunca declarar una prueba como aprobada sin haberla ejecutado.
- **Preservar integridad e historial:** nunca persistir operaciones inválidas ni sobrescribir el historial de ejecuciones anteriores al realizar un retest.
- **Documentar decisiones y limitaciones:** registrar decisiones arquitectónicas relevantes en `docs/adr/` y mantener documentadas las exclusiones financieras y técnicas del prototipo.
- **Honestidad de producto y datos sintéticos:** **nunca afirmar ni insinuar que existe una integración productiva con Murex MX.3** ni con sistemas bancarios; utilizar exclusivamente datos sintéticos de demostración y jamás datos reales ni credenciales.
- **Seguridad del repositorio:** conservar `.venv` y el historial Git; prohibido ejecutar comandos destructivos (`rm -rf`, `git reset --hard`, `git clean -fd`) o sobrescribir documentos existentes perdiendo contexto.
- **Prohibido `git commit --no-verify`:** nunca saltar los hooks de pre-commit (gitleaks, detect-private-key, ruff, mypy, kiro-spec-lint). `--no-verify` desactiva la primera línea de defensa contra secretos y claves privadas. Solo en emergencia documentada y con justificación escrita en el commit message.
