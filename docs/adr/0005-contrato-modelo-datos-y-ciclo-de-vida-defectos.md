# 0005. Contrato del modelo de datos, trazabilidad de defectos y ciclo de estados

- **Estado:** Aceptado
- **Fecha:** 2026-11-28
- **Decisiones relacionadas:** `ADR-0003`, `ADR-0004`, `.kiro/steering/discovery.md` (Bloque 8), `docs/architecture/04-modelo-conceptual.md`

## Contexto

En el bloque 8 del descubrimiento se identificó como decisión difícil de revertir el contrato del modelo de datos entre `Trade`, `Execution` y `Defect`, su serialización JSON, la política de persistencia de ejecuciones `INVALID` y las reglas de trazabilidad durante múltiples fallos y retests. Si un `Trade` se mutara in-place o si un `Defect` solo guardara dos referencias (`initial_execution_id` y `latest_execution_id`), se perdería reproducibilidad y el vínculo con ejecuciones fallidas intermedias.

## Criterios

En el orden de las prioridades del descubrimiento (bloque 8 de `.kiro/steering/discovery.md`):

1. Integridad financiera y trazabilidad inmutable de evidencias y retests (intocable).
2. Rapidez de entrega dentro del plazo (< 48 h) sin complejidad de versionado de entidades.
3. Claridad y auditabilidad del JSON en texto plano.

## Matriz de decisión

| Opción | Reproducibilidad de evidencias | Complejidad MVP | Trazabilidad multi-retest | Conclusión |
| --- | --- | --- | --- | --- |
| `Trade` inmutable + snapshot en `Execution` + lista append-only `execution_ids` en `Defect` + transición `OPEN → IN_PROGRESS → RESOLVED` | Alta: cada `Execution` es autocontenida y nunca se invalida | Baja: dataclasses simples y listas JSON | Completa: conserva primera, intermedias y retest final | Elegida |
| `Trade` mutable in-place + solo `initial`/`latest` en `Defect` | Baja: editar un trade rompe el contexto de ejecuciones pasadas | Muy baja | Incompleta: un tercer fallo borra la referencia al segundo | Descartada |
| Versionado completo de `Trade` (`trade_version`) estilo Event Sourcing | Muy alta | Alta para plazo < 48 h | Completa | Descartada (sobreingeniería para el perfil) |

## Decisión

Se adopta el contrato del modelo de datos con las siguientes invariantes (aprobadas el 2026-11-28):

1. Un `Trade` registrado es inmutable en el MVP y ningún `Trade` inválido (`BR-01`..`BR-07`) se persiste en `trades.json`; los retests validan el nuevo importe simulado en Testing Lab o se registran contra un nuevo `Trade` corregido.
2. Cada `Execution` (ID legible `EXE-0001`, …, `executed_at` en UTC ISO 8601) almacena un snapshot de los parámetros contractuales aplicados (`base_currency`, `quote_currency`, `base_notional`, `forward_rate`, `side`) junto con `expected_quote_amount`, `system_generated_quote_amount`, `tolerance`, `difference`, `status`, `rule_code`, `explanation` y un campo opcional `raw_input` (`str | None`). Las evaluaciones `INVALID` ejecutadas en Testing Lab sobre un `Trade` válido (p. ej. `BR-09` o entrada no parseable) se persisten en `executions.json` admitiendo `Decimal | None` en `system_generated_quote_amount`, `tolerance` y `difference` cuando no puedan calcularse.
3. Cada `Defect` (ID legible `DEF-0001`, …) mantiene una lista append-only `execution_ids` (además de `initial_execution_id` y `latest_execution_id`), calcula severidad automática inicial (`CRITICAL` >= 5 % o >= 1000 en `quote_currency`; `HIGH` >= 1 % o >= 500; `MEDIUM` >= 0.1 %; `LOW` < 0.1 %) y prioridad inicial (`HIGH`/`MEDIUM`/`LOW`, ambas editables), exige la secuencia `OPEN → IN_PROGRESS → RESOLVED` con al menos un retest `PASS` posterior al fallo original para pasar a `RESOLVED`, y abre un **nuevo defecto `OPEN`** si reaparece un `FAIL` después del cierre.
4. Los valores `Decimal` se serializan como `str` exacto en JSON (p. ej. `"110000.00"`, `"1.1000"`).

## Consecuencias

- Garantiza trazabilidad total sin pérdida de ejecuciones intermedias ni corrupción semántica del historial.
- Impide editar un trade ya persistido; si el usuario requiere edición in-place en el futuro, deberá introducir versionado explícito de `Trade`.
- **Qué haría cambiar esta decisión:** Requisito explícito de editar trades registrados in-place en el MVP o adopción de una base de datos relacional normalizada en P2.

## Referencias

- `.kiro/steering/discovery.md` (bloque 8)
- `docs/architecture/04-modelo-conceptual.md`
- `docs/adr/0003-precision-decimal-estricta.md` · `docs/adr/0004-persistencia-json-atomica-e-historial-inmutable.md`
