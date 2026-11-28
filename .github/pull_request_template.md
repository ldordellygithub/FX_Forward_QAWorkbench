<!-- Título del PR en Conventional Commits (p. ej. feat(domain): implement fx cashflow calculator):
     es el mensaje del commit squash en main. /spec-pr rellena esta plantilla desde la spec y la trazabilidad. -->

## Resumen

<qué cambia y por qué, en 2 a 4 líneas>

## Spec

- Spec: `.kiro/specs/<spec>/` · tareas: <N, N.M…>
- Requisitos y criterios cubiertos: <IDs>
- Decisiones y ADR: <ADR-NNNN o —>

## Trazabilidad

<extracto de `kspec trace --commits <spec>`: criterio → tareas → commits → estado>

## Verificación

- [ ] Pruebas ejecutadas y en verde: `.venv/bin/pytest --cov=src/fxqa --cov-report=term-missing` (≥ 80 % en `domain` y `services`)
- [ ] Lint, formato y tipos sin errores (`.venv/bin/ruff check src tests && .venv/bin/mypy src/fxqa`)
- [ ] Cálculos 100 % en `Decimal` (cero `float`), 0 `Trade` inválidos en `trades.json` y sin sobrescritura del historial de ejecuciones
- [ ] `kspec lint <spec>` y `kspec trace check` sin errores
- [ ] `kspec diagrams check` en verde y ADRs actualizados (si cambia la arquitectura)
- [ ] `/spec-converge`: «Convergencia: completa»

## Seguridad y alcance

- [ ] Sin secretos, `.env`, `.venv/` ni datos financieros reales en el diff, los logs ni este PR
- [ ] Sin dependencias fuera del stack aprobado y sin afirmaciones de integración real con Murex MX.3
- [ ] Entradas externas validadas en borde (topes de tamaño y prevención de CSV injection si aplica)

## Cómo probarlo

<pasos reproducibles en local y/o demo Streamlit Community Cloud>
