---
name: kiro-steering-git
description: "Estrategia Git y GitHub del proyecto (ramas, commits, Pull Requests, revisiones, releases, controles y configuración de GitHub). Léelo antes de crear una rama, un commit o un PR, o de tocar .github/."
---
<!-- Generado por kspec desde .kiro/steering/git.md. No lo edites aquí: edita el original. -->

# Estrategia Git y GitHub — FX Forward QA Workbench

> Estados: **Decidido** *(aplícalo)*, **Propuesto** *(pendiente de aprobar)* y **Abierto** *(ver
> [Decisiones abiertas](#decisiones-abiertas), IDs `G-n`)*. Comandos paso a paso: [docs/guia-de-desarrollo.md](../../docs/guia-de-desarrollo.md).

## Perfil del proyecto

| Dimensión | Valor | Fuente |
| --- | --- | --- |
| Equipo | 1 desarrollador propietario (`ldordellygithub`) asistido por agentes Kiro/Antigravity | [product.md](product.md#partes-interesadas), `gh auth status` |
| Arquitectura del repositorio | Un único componente Python 3.11 + Streamlit 1.67 (`src/fxqa/`, `app.py`, `tests/`) | [structure.md](structure.md#organización-de-carpetas) |
| Riesgo | Criticidad baja · datos 100 % sintéticos (sin PII ni datos bancarios reales) · sin secretos en Git · demo pública sin autenticación (`R-5`) | [product.md](product.md#supuestos-y-riesgos), [tech.md](tech.md#perfil-de-la-carga-de-trabajo) |
| Despliegue | Local (`127.0.0.1`) + demo interactiva gratuita en Streamlit Community Cloud conectada a `main` (`ADR-0006`) + `test` en CI | [tech.md](tech.md#entornos-y-configuración), [ADR-0006](../../docs/adr/0006-despliegue-demo-streamlit-cloud-y-aislamiento-por-sesion.md) |
| Repositorio | GitHub público con plan Free (US\$ 0/mes); habilita Rulesets, Secret Scanning, CI ilimitado y Streamlit Community Cloud gratuito | Decisión `A-7` · [GitHub Rulesets](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets) |

## Reglas universales

Se aplican siempre. Cada una tiene un control técnico que la hace cumplir; el texto explica el porqué.

| ID | Regla | Control |
| --- | --- | --- |
| U-1 | `main` siempre desplegable hacia la demo; nada se sube directo a `main` | Ruleset en `.github/rulesets/main.json` (`pull_request`, `deletion`, `non_fast_forward`) y hook `no-commit-to-branch` |
| U-2 | Todo cambio entra por Pull Request con CI en verde | Ruleset `required_status_checks` (`spec-lint`, `architecture`, `traceability`, `pr-title`, más el job de pruebas al completar `/ci-setup`) |
| U-3 | Commits y títulos de PR en Conventional Commits | Hook `commit-msg` y job `pr-title` |
| U-4 | Nunca secretos, `.env`, `.venv/` ni datos financieros reales en el repositorio | `gitleaks` (pre-commit y CI), Secret Scanning nativo en repo público, `.gitignore` y `.cursorignore` |
| U-5 | El historial de `main` no se reescribe | Ruleset `non_fast_forward` y `required_linear_history` |
| U-6 | Acciones de CI fijadas por SHA y permisos mínimos (`contents: read`) | Revisión del workflow en `/ci-setup` |
| U-7 | Sin credenciales de larga duración en CI | **N/A para OIDC cloud en MVP:** no existe despliegue IaaS/PaaS desde CI; Streamlit Community Cloud sincroniza `main` sin claves en GitHub Actions |
| U-8 | Cada PR enlaza su spec, sus tareas y su evidencia de trazabilidad | `.github/pull_request_template.md`, `/spec-pr` y job `traceability` |

## Prácticas adoptadas

| ID | Práctica | Decisión | Motivo | Estado |
| --- | --- | --- | --- | --- |
| A-1 | Modelo de ramas | GitHub Flow (ramas cortas desde `main`) | Plazo < 48 h, 1 desarrollador y 1 única versión activa desplegada a demo; sin sobrecarga de GitFlow ni feature flags de trunk-based | Decidido |
| A-2 | Unidad de PR | Una spec por PR (o la fundación inicial en un PR) | Mantiene PRs acotados, revisables y alineados con `/spec-converge` y `/spec-pr` | Decidido |
| A-3 | Método de merge | Squash merge con historial lineal | Deja 1 commit limpio por PR en `main` (título PR = Conventional Commit validado por `pr-title`); los commits por tarea quedan visibles en el PR | Decidido |
| A-4 | Revisiones | `0` aprobaciones externas + autorrevisión + `code-reviewer` + CI obligatorio | En equipo de 1 persona exigir 1 aprobación bloquearía el merge; se compensa con checks obligatorios, plantilla de PR y revisión por subagente | Decidido |
| A-5 | Firma de commits | Sin firma obligatoria (`required_signatures` desactivada) | Prioridad de plazo (< 48 h) y criticidad baja sin datos reales; puede activarse con SSH tras el MVP sin romper el historial previo | Decidido |
| A-6 | Versionado y releases | Tags SemVer al cerrar cada fase (`v0.1.0` Fase 1, `v0.2.0` Fase 2, `v1.0.0` MVP + demo) | Marca hitos claros y auditables para revisores/entrevistadores y permite rollback instantáneo | Decidido |
| A-7 | Visibilidad y plan de GitHub | Repositorio público en GitHub Free (US\$ 0/mes) | Cumple presupuesto US\$ 0 y desbloquea gratis Rulesets en `main`, Secret Scanning, CI ilimitado y demo en Streamlit Community Cloud (`ADR-0006`) | Decidido |
| A-8 | Actualización de dependencias | Dependabot semanal agrupado (`github-actions` y `pip`) | Reduce ruido agrupando PRs semanales por ecosistema en `.github/dependabot.yml` | Decidido |
| A-9 | Escaneo de seguridad | `gitleaks` (pre-commit y CI) + Secret Scanning + Dependabot security updates | Protección completa contra fuga de secretos y CVEs en dependencias a coste US\$ 0 y sin ralentizar PRs con CodeQL en ventana de 48 h | Decidido |
| A-10 | Entornos de despliegue | Sin entornos OIDC en GitHub Actions | No hay despliegue cloud con secretos desde CI; Streamlit Community Cloud despliega directo desde `main` (`ADR-0006`) | Decidido |

> **Nota sobre `A-11` (Monorepo):** No aplica; el repositorio aloja un único componente Python/Streamlit.

## Ramas

- **Rama principal:** `main` (siempre verde y desplegable hacia Streamlit Community Cloud).
- **Ramas de trabajo:** `feature/<spec>` (nueva funcionalidad o fase), `fix/<spec>` (bugfix bajo `/spec-bugfix`), `hotfix/<tema>` (corrección urgente en demo/main), siempre cortas y creadas desde `main` actualizado.
- **Rama actual de fundación:** `feature/fundacion_proyecto` (entra a `main` por PR al completar `/git-strategy`, `/precommit-setup` y `/ci-setup`).
- **Actualización y borrado:** Actualizar con `git pull --rebase origin main`; al hacer squash merge, GitHub elimina la rama remota automáticamente (`delete_branch_on_merge: true`) y se borra la rama local con `git branch -d <rama>`.

## Commits

- **Formato:** `<tipo>(<scope>): <descripción en imperativo>` (coherente con el job `pr-title`).
- **Tipos permitidos:** `feat`, `fix`, `refactor`, `test`, `docs`, `chore`, `ci`, `perf`.
- **Scopes permitidos (minúsculas ASCII con guiones):** `domain`, `services`, `repositories`, `ui`, `tests`, `docs`, `steering`, `ci`, `deps`, `foundation`.
- **Trailer de trazabilidad:** línea en blanco + `Refs: <spec>#<tarea>` (p. ej. `Refs: fx-domain#1.2` o `Refs: foundation#git`); varias tareas separadas por comas.
- **Tamaño:** un commit por tarea de `tasks.md`, autocontenido y con las pruebas relevantes ejecutadas y en verde. Ningún agente hace commit ni push sin confirmación explícita del usuario.

## Pull Requests

- **Título:** Conventional Commits (`<tipo>(<scope>): <resumen>`); al usar **squash merge** (`squash_merge_commit_title: "PR_TITLE"`), el título se convierte en el commit definitivo de `main` y es validado por `pr-title`.
- **Descripción:** plantilla `.github/pull_request_template.md`, rellenada con `/spec-pr` incluyendo el extracto de `kspec trace --commits <spec>`.
- **Checks obligatorios en `.github/rulesets/main.json`:** `spec-lint`, `architecture`, `traceability`, `pr-title` *(al ejecutar `/ci-setup` se añadirá el id exacto del job de pruebas/lint/gitleaks antes de aplicar el ruleset con `kspec github apply --yes`)*.
- **Revisiones y merge:** autorrevisión del propietario + `code-reviewer` + `spec-verifier` en las tareas; el propietario ejecuta el squash merge con CI en verde.

## Integración con el flujo Kiro

| Paso | Git y GitHub |
| --- | --- |
| `/spec-new` | Exige la fundación completa (`kspec foundation` en verde) |
| `/spec-next`, `/spec-run` | Trabajan en `feature/<spec>` (o `fix/<spec>`); proponen un commit por tarea con `Refs:` en doble formato (terminal + UI) y nunca commitean sin confirmación |
| `/spec-converge` | Verifica requisitos, pruebas, `kspec lint`, `kspec trace check` y `kspec diagrams check` antes del PR |
| `/spec-pr` | Propone push de la rama y apertura del PR con la plantilla y `kspec trace --commits`, solo con confirmación |
| Merge | Squash merge en `main` con CI en verde (`gh pr merge --squash --delete-branch`); Streamlit Community Cloud despliega `main` automáticamente |

## Controles de calidad y seguridad

| Momento | Control | Herramienta | Bloquea |
| --- | --- | --- | --- |
| Commit | Secretos, formato, `ruff`, `mypy`, rama protegida `main`, lint de specs | `pre-commit` + `gitleaks` (configurado en `/precommit-setup`) | Sí |
| Mensaje | Conventional Commits | Hook `commit-msg` | Sí |
| Push | Suite local de pruebas Pytest | Hook `pre-push` (cuando existan pruebas en Fase 1) | Sí |
| Pull Request | Specs, arquitectura, trazabilidad, título, pruebas, `ruff`/`mypy`, `gitleaks` | GitHub Actions (`/ci-setup`) + ruleset `main` | Sí |
| Continuo | Dependencias vulnerables y secretos expuestos | Dependabot (`github-actions`, `pip`) + Secret Scanning nativo | No (abre PR / alerta) |

## Configuración de GitHub

Vive como código en `.github/repo-settings.json`, `.github/rulesets/main.json` y `.github/dependabot.yml`.
`kspec github plan` muestra las diferencias frente al repositorio remoto (solo lectura) y `kspec github apply --yes` las aplica **solo tras confirmación explícita del usuario** y una vez creado el remoto público en GitHub.

## Releases y versionado

- **Formato:** Semantic Versioning (`vMAJOR.MINOR.PATCH`) con tags anotados (`git tag -a v0.1.0 -m "Fase 1: Dominio FX y persistencia atómica"`).
- **Hitos planificados:**
  - `v0.1.0` — Cierre Fase 1 (Dominio FX, reglas `BR-01`..`BR-10`, `CashflowCalculator` y `JsonRepository`).
  - `v0.2.0` — Cierre Fase 2 (Servicios de validación, ejecución, gestión de defectos y retest inmutable).
  - `v1.0.0` — Cierre MVP P0 (Interfaz Streamlit, QA Dashboard, `AppTest` y demo publicada en Streamlit Community Cloud).
- **Contenido de cada release note:** resumen de capacidades entregadas, enlace a specs cerradas y ADRs nuevos, resultados de cobertura `pytest-cov` y enlace a la demo interactiva.

## Decisiones abiertas

Ninguna decisión Git/GitHub abierta pendiente (`0` abiertas). Si al completar `/ci-setup` se añade un job adicional de pruebas/seguridad, su id exacto se incorporará a `required_status_checks` en `.github/rulesets/main.json` antes de ejecutar `kspec github apply --yes`.
