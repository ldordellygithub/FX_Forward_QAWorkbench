# Guía de desarrollo — FX Forward QA Workbench

Reglas y comandos diarios para trabajar en este repositorio. La estrategia completa y sus motivos están en
[.kiro/steering/git.md](../.kiro/steering/git.md); la arquitectura y convenciones de código, en
[.kiro/steering/structure.md](../.kiro/steering/structure.md) y [.kiro/steering/tech.md](../.kiro/steering/tech.md).

## Reglas

1. `main` siempre desplegable hacia la demo (`*.streamlit.app`): nada se sube directo; todo entra por Pull Request con CI en verde.
2. GitHub Flow: una rama por spec (`feature/<spec>` o `fix/<spec>`), corta y creada desde `main` actualizado.
3. Un commit por tarea de `tasks.md`, en Conventional Commits y con el trailer `Refs: <spec>#<tarea>`.
4. Cada prueba que verifica un criterio lleva su etiqueta `@pytest.mark.req("<spec>:X.Y")`; la matriz `docs/traceability.md` se commitea al día.
5. Nunca secretos, `.env`, `.venv/` ni datos financieros reales en commits, logs o PR.
6. Squash merge obligatorio en `main` (el título del PR en Conventional Commits es el commit final en `main`), autorrevisión + `code-reviewer` + CI en verde (`0` aprobaciones externas por ser equipo de 1 persona), sin firma obligatoria de commits en el MVP y tags SemVer al cerrar cada fase (`v0.1.0`, `v0.2.0`, `v1.0.0`).

## Preparar el entorno (una vez)

```bash
git clone https://github.com/ldordellygithub/FX_Forward_QAWorkbench.git && cd FX_Forward_QAWorkbench   # (previsto al crear remoto)
python3.11 -m venv .venv                                                                              # crear entorno virtual si no existe
.venv/bin/pip install -r requirements.txt                                                             # instalar dependencias (previsto en Fase 1)
gh auth status                                                                                        # comprobar sesión de GitHub CLI
pre-commit install --hook-type pre-commit --hook-type commit-msg --hook-type pre-push                 # instalar hooks (previsto tras /precommit-setup)
kspec doctor                                                                                          # comprobar el kit Kiro
```

## Flujo de una funcionalidad con Kiro

| Paso | Comando | Qué pasa |
| --- | --- | --- |
| 1. Partir de `main` al día | `git switch main && git pull --ff-only` | Sincroniza la base limpia |
| 2. Requisitos | `/spec-new <funcionalidad>` | Exige la fundación completa (`kspec foundation`) |
| 3. Rama de la spec | `git switch -c feature/<spec>` | Crea rama corta desde `main` |
| 4. Diseño y tareas | `/spec-design` → `/spec-tasks` | Apruebas cada fase antes de avanzar |
| 5. Implementar | `/spec-next` (una tarea) o `/spec-run` | Código tipado, pruebas `@pytest.mark.req` y `docs/traceability.md` al día |
| 6. Commit de la tarea | `git add <archivos> && git commit` | Con tu confirmación, Conventional Commits + `Refs: <spec>#<tarea>` |
| 7. Comprobar la spec | `/spec-converge` | Verifica requisitos, pruebas, lint, diagramas y trazabilidad |
| 8. Pull Request | `/spec-pr` | Push y `gh pr create` con plantilla y tabla de trazabilidad (con confirmación) |
| 9. Fusionar | `gh pr merge --squash --delete-branch` | Con todos los checks de CI en verde |
| 10. Limpiar | `git switch main && git pull --ff-only && git branch -d feature/<spec>` | Deja el entorno listo para la siguiente spec |

## Git

```bash
git status                              # estado actual del árbol de trabajo
git diff                                # cambios sin preparar (--staged para preparados)
git log --oneline --graph -20           # historial reciente
git pull --rebase origin main           # actualizar tu rama con main (historial lineal)
git push -u origin feature/<spec>       # primera subida de la rama
```

## GitHub CLI

```bash
gh repo create FX_Forward_QAWorkbench --public --source=. --remote=origin   # crear remoto público (con confirmación)
gh pr status                                                                # PR abiertos y estado de CI
gh pr checks                                                                # checks del PR actual
gh pr view --web                                                            # abrir el PR en el navegador
gh run watch                                                                # seguir CI en tiempo real
```

## Kit Kiro

```bash
kspec status                       # specs, aprobaciones, fundación, arquitectura y trazabilidad
kspec foundation                   # qué falta antes de la primera spec
kspec steering check               # valida perfil, pilares, IDs, enlaces y fuentes
kspec lint <spec>                  # estructura y trazabilidad de una spec
kspec trace                        # regenera docs/traceability.md
kspec trace check                  # matriz al día, sin pruebas huérfanas
kspec trace --commits [spec]       # criterio → tareas → commits
kspec diagrams check               # documentación arquitectónica y ADRs al día
kspec github plan                  # diferencias entre .github/ y GitHub (solo lectura)
kspec github apply --yes           # aplica .github/ en GitHub (solo con confirmación)
```

## Calidad, pruebas y seguridad

| Momento | Qué se comprueba | Comando a mano |
| --- | --- | --- |
| Commit | Secretos (`gitleaks`), formato, `ruff`, `mypy`, rama protegida, specs | `pre-commit run --all-files` *(previsto tras `/precommit-setup`)* |
| Push | Suite Pytest | `.venv/bin/pytest` *(previsto en Fase 1)* |
| Pull Request | Specs, arquitectura, trazabilidad, título PR, pruebas, `ruff`, `mypy`, `gitleaks` | `gh pr checks` |

Comandos del stack (en `.venv`, ver `.kiro/steering/tech.md`):

```bash
.venv/bin/pytest                                             # pruebas automatizadas (previsto en Fase 1)
.venv/bin/pytest --cov=src/fxqa --cov-report=term-missing    # cobertura ≥ 80 % en domain y services (previsto en Fase 1)
.venv/bin/ruff check src tests && .venv/bin/mypy src/fxqa    # lint y chequeo de tipos (previsto tras /precommit-setup)
.venv/bin/streamlit run app.py --server.address 127.0.0.1    # interfaz local solo en loopback (previsto en Fase 3)
```

## Releases

Al cerrar cada fase en `main` (con CI en verde y demo verificada):

```bash
git switch main && git pull --ff-only
git tag -a v0.1.0 -m "Fase 1: Dominio FX y persistencia JSON atómica"
git push origin v0.1.0
gh release create v0.1.0 --title "v0.1.0 — Fase 1: Dominio FX y persistencia" --generate-notes
```

Hitos previstos: `v0.1.0` (Fase 1), `v0.2.0` (Fase 2), `v1.0.0` (MVP P0 completo + demo pública en Streamlit Community Cloud).

## Recuperar errores

| Situación | Comando |
| --- | --- |
| Deshacer el último commit sin perder cambios (aún sin push) | `git reset --soft HEAD~1` |
| Corregir el mensaje del último commit (aún sin push) | `git commit --amend` |
| Revertir un commit ya fusionado en `main` | `git revert <sha>` en una rama nueva y PR |
| Resolver un conflicto al actualizar con `main` | editar, `git add <archivo>` y `git rebase --continue` |
| Recuperar un commit aparentemente perdido | `git reflog` y `git switch -c rescate <sha>` |

## Nunca

- `git push --force` sobre `main` (en tu propia rama solo `--force-with-lease` si hiciste rebase).
- Comandos destructivos sobre el repositorio (`rm -rf`, `git reset --hard`, `git clean -fd`).
- Commitear `.env`, `.venv/`, credenciales o datos financieros reales.
- Fusionar con CI en rojo o saltarse los hooks con `--no-verify`.
