# 0005. Contrato del modelo de datos, trazabilidad de defectos y ciclo de estados

- **Estado:** Propuesto
- **Fecha:** 2026-11-28
- **Decisiones relacionadas:** `P-3`, `P-4`, `T-3`, `.kiro/steering/discovery.md` (Bloque 8), `docs/architecture/04-modelo-conceptual.md`

## Contexto

En el bloque 8 del descubrimiento se identificó como decisión difícil de revertir el contrato del modelo de datos entre `Trade`, `Execution` y `Defect`, su serialización JSON (`T-3`) y las reglas de trazabilidad durante múltiples fallos y retests. Si un `Trade` se mutara in-place o si un `Defect` solo guardara dos referencias (`initial_execution_id` y `latest_execution_id`), se perdería reproducibilidad y el vínculo con ejecuciones fallidas intermedias.

## Criterios

En el orden de las prioridades del descubrimiento (bloque 8 de `.kiro/steering/discovery.md`):

1. Integridad financiera y trazabilidad inmutable de evidencias y retests (intocable).
2. Rapidez de entrega dentro del plazo (< 48 h) sin complejidad de versionado de entidades.
3. Claridad y auditabilidad del JSON en texto plano.

## Matriz de decisión

| Opción | Reproducibilidad de evidencias | Complejidad MVP | Trazabilidad multi-retest | Conclusión |
| --- | --- | --- | --- | --- |
| `Trade` inmutable + snapshot en `Execution` + lista append-only `execution_ids` en `Defect` + transición `OPEN → IN_PROGRESS → RESOLVED` | Alta: cada `Execution` es autocontenida y nunca se invalida | Baja: dataclasses simples y listas JSON | Completa: conserva primera, intermedias y retest final | Elegida *(Propuesto)* |
| `Trade` mutable in-place + solo `initial`/`latest` en `Defect` | Baja: editar un trade rompe el contexto de ejecuciones pasadas | Muy baja | Incompleta: un tercer fallo borra la referencia al segundo | Descartada |
| Versionado completo de `Trade` (`trade_version`) estilo Event Sourcing | Muy alta | Alta para plazo < 48 h | Completa | Descartada (sobreingeniería para el perfil) |

## Decisión

Se propone fijar el contrato del modelo de datos con las siguientes invariantes (a confirmar en la spec de Fase 1 al cerrar `P-3`, `P-4` y `T-3`):

1. Un `Trade` registrado es inmutable en el MVP; los retests validan el nuevo importe simulado en Testing Lab o se registran contra un nuevo `Trade` corregido.
2. Cada `Execution` almacena un snapshot de los parámetros contractuales aplicados (`base_currency`, `quote_currency`, `base_notional`, `forward_rate`, `side`) junto con `expected_quote_amount`, `system_generated_quote_amount`, `tolerance`, `difference`, `status`, `rule_code`, `explanation` y `executed_at`.
3. Cada `Defect` mantiene una lista append-only `execution_ids` (además de `initial_execution_id` y `latest_execution_id` derivados o sincronizados) y exige la secuencia de estados `OPEN → IN_PROGRESS → RESOLVED` (no se permite saltar de `OPEN` a `RESOLVED` sin pasar por `IN_PROGRESS` ni reabrir sin registrar evidencia).
4. Los valores `Decimal` se serializan como `str` exacto en JSON (`T-3`).

## Consecuencias

- Garantiza trazabilidad total sin pérdida de ejecuciones intermedias ni corrupción semántica del historial.
- Impide editar un trade ya persistido; si el usuario requiere edición in-place en el futuro, deberá introducir versionado explícito de `Trade`.
- **Qué haría cambiar esta decisión:** Requisito explícito de editar trades registrados in-place en el MVP o adopción de una base de datos relacional normalizada en P2.

## Referencias

- `.kiro/steering/discovery.md` (bloque 8)
- `docs/architecture/04-modelo-conceptual.md`
- `docs/adr/0003-precision-decimal-estricta.md` · `docs/adr/0004-persistencia-json-atomica-e-historial-inmutable.md`
