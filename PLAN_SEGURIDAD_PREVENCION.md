# Plan: Medidas preventivas de seguridad (secreto evadido via --no-verify)

## Contexto
Incidente `SECRET_BYPASS_PUSH_PROTECTION`: intento de push con secreto tras evadir pre-commit con `--no-verify`.
Gitleaks local escaneó 22 commits: **0 leaks**. Forgejo local revisado: **nada encontrado**. GitHub `main` sincronizado con local (commit `a1864cf`).
No hay evidencia de secreto expuesto. Se aplican medidas preventivas para que no se repita.

## Objetivo
Endurecer el repositorio contra commits/pushes con secretos, sin modificar código de producción ni specs.

## Tareas

### Tarea 1: Documentar prohibición de `--no-verify` en AGENTS.md
- **Qué:** Agregar regla explícita en la sección "Seguridad del repositorio" de AGENTS.md prohibiendo `git commit --no-verify` salvo emergencia documentada.
- **Por qué:** `--no-verify` salta gitleaks y detect-private-key; es la causa raíz del incidente.
- **Espec:** No aplica (configuración del repo, no feature).
- **Prueba:** grep en AGENTS.md confirnando la regla; `git diff --stat` mostrando solo AGENTS.md modificado.

### Tarea 2: Instalar pre-commit y verificar hooks de seguridad
- **Qué:** Ejecutar `pre-commit install` para activar todos los hooks declarados en `.pre-commit-config.yaml` (gitleaks, detect-private-key, ruff, mypy, kiro-spec-lint).
- **Por qué:** Sin `pre-commit install`, los hooks no se ejecutan en commits locales.
- **Espec:** No aplica.
- **Prueba:** `pre-commit install` exitosa; `ls .git/hooks/` contiene `pre-commit`.

### Tarea 3: Añadir hook `pre-push` automático con gitleaks
- **Qué:** Modificar `.pre-commit-config.yaml` para mover `pytest-pre-push` de `stages: [manual]` a `stages: [pre-push]` y añadir un hook de gitleaks en `pre-push` como segunda línea de defensa antes de cualquier push.
- **Por qué:** Si un secreto escapa al commit, `pre-push` lo detiene antes de salir del cliente.
- **Espec:** No aplica.
- **Prueba:** `.pre-commit-config.yaml` contiene `stages: [pre-push]` para el hook de seguridad; `pre-commit run --hook-stage pre-push --files <algún-archivo>` ejecuta sin error.

### Tarea 4: Ejecutar pre-commit install y verificar
- **Qué:** Correr `pre-commit install --install-hooks` y verificar que todos los hooks están instalados.
- **Por qué:** Asegurar que los hooks descargados estén disponibles.
- **Prueba:** `pre-commit install` exitosa sin errores.

### Tarea 5: Ejecutar gitleaks detect sobre todo el historial
- **Qué:** Correr `gitleaks detect --source .` para confirmar 0 leaks en todo el historial local.
- **Por qué:** Evidencia de que no hay secretos expuestos antes de commitear las medidas preventivas.
- **Prueba:** Código de salida 0, "no leaks found".

### Tarea 6: Ejecutar suite de pruebas del proyecto
- **Qué:** Correr `.venv/bin/pytest -q` para asegurar que ningún cambio de configuración rompió algo.
- **Por qué:** Las medidas preventivas no deben romper las pruebas existentes.
- **Prueba:** Suite completa en verde.

### Tarea 7: Commit en rama nueva (sin push)
- **Qué:** Crear rama `feat/seguridad-prevencion-secretos`, commitear todos los cambios con Conventional Commits.
- **Por qué:** Los cambios viven en una rama aislada; el usuario decidirá si hace push a Forgejo y/o GitHub.
- **Prueba:** `git status` limpio después del commit; `git log --oneline -1` muestra el commit de seguridad.

## Criterios de aceptación (global)
- [ ] AGENTS.md contiene regla explícita contra `--no-verify`
- [ ] `.pre-commit-config.yaml` tiene hook de seguridad en `pre-push`
- [ ] `pre-commit install` ejecutado exitosamente
- [ ] `gitleaks detect` → 0 leaks
- [ ] `pytest` suite completa en verde
- [ ] Commit realizado en rama nueva (no en `main`)
- [ ] Sin push realizado (pendiente de confirmación del usuario)

## Restricciones
- No modificar código de producción (`src/fxqa/`, `app.py`, `tests/`).
- No modificar specs de Kiro (`.kiro/specs/`).
- No hacer push a ningún remote sin confirmación explícita del usuario.
- No usar `git reset`, `git revert`, `git push --force`.
