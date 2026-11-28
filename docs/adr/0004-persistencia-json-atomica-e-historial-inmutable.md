# 0004. Persistencia JSON local con escritura atómica e historial inmutable de ejecuciones

- **Estado:** Aceptado
- **Fecha:** 2026-11-28
- **Decisiones relacionadas:** `R-1`, `ADR-0005`, `.kiro/steering/tech.md` (Flujos críticos y Riesgos aceptados)

## Contexto

El MVP exige persistencia local en tres archivos JSON (`data/trades.json`, `data/executions.json`, `data/defects.json`) sin PostgreSQL ni bases de datos externas. Al mismo tiempo, las reglas de negocio exigen: (1) 0 `Trade` inválidos persistidos en `trades.json`, (2) no sobrescribir ni perder el historial de ejecuciones anteriores al realizar un retest y (3) evitar corrupción de archivos si una escritura se interrumpe.

## Criterios

En el orden de las prioridades del descubrimiento (bloque 8 de `.kiro/steering/discovery.md`):

1. Integridad de la evidencia e inmutabilidad del historial de ejecuciones (intocable).
2. Apego al stack exigido (JSON con `pathlib` y `json`) y simplicidad local.
3. Facilidad de pruebas reales de integración (`tmp_path`).

## Matriz de decisión

| Opción | Integridad ante fallos de escritura | Cumple stack MVP | Complejidad | Conclusión |
| --- | --- | --- | --- | --- |
| JSON por entidad con escritura atómica (`tempfile` + `fsync` + `os.replace`) y ejecuciones append-only | Evita archivos truncados/corruptos; historial inmutable | Sí (`json`, `pathlib`, `os`) | Baja (~30 líneas en `JsonRepository`) | Elegida |
| Escritura directa con `Path.write_text()` | Un fallo a mitad de escritura trunca y corrompe el archivo JSON | Sí | Muy baja | Descartada (riesgo alto de pérdida de evidencia) |
| SQLite local embebido | Transacciones ACID nativas | No (el brief fija explícitamente archivos `data/{trades,executions,defects}.json`) | Media | Descartada (fuera de la especificación de persistencia del MVP) |

## Decisión

`JsonRepository` encapsula toda lectura y escritura sobre `data/trades.json`, `data/executions.json` y `data/defects.json` (dimensionados hasta 500 registros sintéticos por archivo). Si un archivo no existe, se inicializa automáticamente con `[]`; si el JSON está corrupto, lanza `RepositoryCorruptionError` explícito sin sobrescribir el archivo dañado. Cada guardado serializa `Decimal` como `str` exacto en un archivo temporal dentro del mismo directorio, ejecuta `flush()` y `os.fsync()` y reemplaza el archivo destino mediante `os.replace()`. Las ejecuciones en `executions.json` siguen política estrictamente append-only (un retest siempre crea un registro nuevo sin modificar los previos).

## Consecuencias

- Se logra RPO = 0 ante interrupciones de escritura sobre un archivo individual en disco sano y se preserva íntegro el historial auditable de ejecuciones y retests.
- Se acepta que el mecanismo no soporta escrituras concurrentes de múltiples procesos ni transacciones ACID multi-archivo entre `executions.json` y `defects.json` (riesgo aceptado `R-1`, mitigado mediante idempotencia al conciliar/recrear defectos).
- **Qué haría cambiar esta decisión:** Necesidad de acceso multiusuario concurrente, transacciones multi-tabla estrictas o volúmenes superiores al umbral de 500 registros por archivo.

## Referencias

- Documentación oficial de Python `os.replace`: <https://docs.python.org/3.11/library/os.html#os.replace>
- `.kiro/steering/tech.md#flujos-críticos`
