# 0007. Modo `session_temp` por defecto (*fail-safe*) para persistencia dual

- **Estado:** Aceptado
- **Fecha:** 2026-11-29
- **Decisiones relacionadas:** Enmienda parcialmente `ADR-0006` (sección 2) · Relacionado con `ADR-0001`, `ADR-0002`, `ADR-0004`, `R-1`, `R-3`, `R-5`, `.kiro/steering/tech.md`

## Contexto

`ADR-0006` estableció inicialmente `local` como modo por defecto de `FXQA_STORAGE_MODE` y `session_temp` como opción para el despliegue público en Streamlit Community Cloud. Sin embargo, al preparar la Fase 3 (`app.py`), se detectó un riesgo operativo: si la aplicación se despliega en Streamlit Community Cloud desde la rama `main` sin variables de entorno ni Streamlit Secrets configurados manualmente, un valor por defecto `local` haría que todos los visitantes concurrentes escribieran sobre el mismo directorio `data/` dentro del contenedor, provocando colisiones entre entrevistadores.

## Criterios

En el orden de prioridades del descubrimiento (bloque 8 de `.kiro/steering/discovery.md`):

1. Seguridad *fail-safe* en la demo pública sin secretos ni configuración manual obligatoria.
2. Cero colisiones entre sesiones de entrevistadores concurrentes.
3. Claridad operativa para el desarrollo local persistente.
4. Inmutabilidad del registro histórico de ADRs aceptados (`structure.md`).

## Matriz de decisión

| Opción | Fail-safe público | Cero config en Streamlit Cloud | Claridad local | Conclusión |
| --- | --- | --- | --- | --- |
| **`session_temp` por defecto; `local` explícito (`FXQA_STORAGE_MODE=local`)** | Alta (nunca escribe en un `data/` compartido) | Sí (0 env vars / 0 secrets) | Alta (1 env var explícita documentada en `README.md` y `tech.md`) | **Elegida** |
| `local` por defecto; `session_temp` vía env/secret | Baja (un olvido de configuración comparte estado en nube) | No (obliga a configurar Secrets en Streamlit Cloud) | Alta | Descartada |
| Detección heurística de entorno (`HOSTNAME` / `/mount/src`) | Media (frágil ante cambios de plataforma) | Media | Baja (comportamiento implícito difícil de predecir) | Descartada |

## Decisión

1. **Valor por defecto *fail-safe*:** Cuando `FXQA_STORAGE_MODE` no esté definida, esté vacía o contenga un valor no reconocido, `app.py` opera en modo `session_temp` (en el caso de un valor no reconocido, mostrando además un aviso visible en la interfaz sin escribir en `data/`).
2. **Aislamiento por sesión:** En `session_temp`, cada sesión de Streamlit recibe un directorio temporal único creado con `tempfile.mkdtemp(prefix="fxqa-session-")` y guardado en `st.session_state`, con precarga idempotente del escenario `EUR/USD` y botón «Restablecer datos de demo».
3. **Modo `local` explícito y protegido:** El modo persistente sobre `data/` (o `FXQA_DATA_DIR`) se activa explícitamente con `FXQA_STORAGE_MODE=local`. En este modo `AppContainer.resettable_repo` es `None`, se oculta el botón destructivo «Restablecer datos de demo» y solo se ofrece «Cargar escenario de referencia» (`reset=False`, idempotente).
4. **Enmienda documentada:** Esta decisión enmienda parcialmente el punto 2 de `ADR-0006` sin reescribir su contexto histórico.

## Consecuencias

- El despliegue en Streamlit Community Cloud conectado a `main` funciona de inmediato con **0 variables de entorno y 0 Streamlit Secrets**, garantizando aislamiento total por sesión desde el primer arranque.
- En desarrollo local, el comando documentado pasa a incluir `FXQA_STORAGE_MODE=local` (`FXQA_STORAGE_MODE=local .venv/bin/streamlit run app.py --server.address 127.0.0.1`).
- Los directorios `/tmp/fxqa-session-*` no se purgan activamente al expirar una sesión; se limpian con el reinicio/*auto-sleep* del contenedor, aceptado explícitamente en `R-3` dado el tope de 500 registros por sesión y el tráfico puntual de demostración.
- **Qué haría cambiar esta decisión:** Migración post-MVP (P2) a persistencia compartida multiusuario con base de datos gestionada y autenticación.

## Referencias

- `docs/adr/0006-despliegue-demo-streamlit-cloud-y-aislamiento-por-sesion.md`
- `.kiro/specs/fase-3-interfaz-streamlit-y-demo/design.md` (`D1`)
- Documentación oficial de configuración de Streamlit: <https://docs.streamlit.io/develop/api-reference/configuration/config.toml>
