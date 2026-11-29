# 0006. Publicación de demo gratuita en Streamlit Community Cloud y modo dual de persistencia por sesión

- **Estado:** Aceptado *(enmendado parcialmente en la sección 2 por [ADR-0007](0007-modo-session-temp-por-defecto-fail-safe.md): `session_temp` pasa a ser el modo por defecto fail-safe)*
- **Fecha:** 2026-11-28
- **Decisiones relacionadas:** `ADR-0001`, `ADR-0002`, `ADR-0004`, `ADR-0007`, `R-1`, `R-3`, `R-5`, `.kiro/steering/tech.md` (Entornos y Seguridad)

## Contexto

Al terminar el MVP, el propietario necesita que entrevistadores técnicos y usuarios finales puedan abrir un enlace público gratuito desde el repositorio de GitHub e interactuar con la herramienta en el navegador sin instalar Python localmente. Inicialmente se planteó desplegar en GitHub Pages (`*.github.io`), pero GitHub Pages es estrictamente un servicio de hosting de archivos estáticos y no ejecuta runtimes server-side de Python ni Streamlit. Además, en contenedores gratuitos compartidos el sistema de archivos es efímero (se limpia tras inactividad/sleep o redeploy) y múltiples visitantes concurrentes se pisarían entre sí si escribieran sobre el mismo `data/*.json`.

## Criterios

En el orden de las prioridades del descubrimiento (bloque 8 de `.kiro/steering/discovery.md`):

1. Integridad de cálculos `Decimal` y paridad 100 % con las pruebas locales (intocable).
2. Rapidez y bajo riesgo técnico dentro del plazo (< 48 h hasta 2026-11-30 13:00 COT).
3. Experiencia limpia para entrevistadores concurrentes (cero colisiones entre sesiones).
4. Coste operativo US\$ 0/mes y cero dependencias nuevas.

## Matriz de decisión

| Opción | Compatibilidad Python/Streamlit 1.67 | Riesgo en < 48 h | Aislamiento entre entrevistadores | Coste mensual | Conclusión |
| --- | --- | --- | --- | --- | --- |
| **Streamlit Community Cloud (`*.streamlit.app`) conectado a GitHub `main` + `JsonRepository` en modo dual (`local` / `session_temp`)** | 100 % nativo (`app.py` + `requirements.txt`, sin cambios al dominio) | Muy bajo (despliegue directo en minutos desde GitHub) | Total: directorio temporal por `st.session_state` con escenario `EUR/USD` precargado + botón Reset | US\$ 0/mes (plan gratuito para repos públicos) | Elegida |
| `stlite` (Pyodide/WebAssembly) en GitHub Pages (`*.github.io`) | Parcial: proyecto comunitario con desfase de versión y limitaciones de FS virtual (`fsync`/`os.replace`) | Alto (arranque lento 10–30 s y bugs de compatibilidad de última hora) | Total (corre en el navegador) | US\$ 0/mes | Descartada |
| Streamlit Community Cloud con `data/*.json` compartido en el contenedor | 100 % nativo | Muy bajo | Ninguno: dos entrevistadores simultáneos pisan los mismos archivos JSON | US\$ 0/mes | Descartada |

## Decisión

1. **Hosting demostrativo gratuito:** La demo pública interactiva se despliega en **Streamlit Community Cloud (`*.streamlit.app`)** conectada directamente a la rama `main` del repositorio de GitHub, con coste US\$ 0/mes. Opcionalmente (P1), una landing estática en GitHub Pages (`*.github.io`) o el `README.md` enlaza directamente a la demo interactiva.
2. **Modo dual de persistencia vía `RepositoryProtocol` (`FXQA_STORAGE_MODE`):**
   - `local` (por defecto en desarrollo): `JsonRepository` persiste de forma atómica en `data/{trades,executions,defects}.json`.
   - `session_temp` (en demo pública): el composition root en `app.py` crea un directorio temporal único por sesión (`tempfile.mkdtemp()` almacenado en `st.session_state`), instancia el **mismo `JsonRepository`** apuntando a ese directorio, precarga automáticamente el escenario de referencia `EUR/USD` (`100000.00 @ 1.1000`) y ofrece un botón **«Restablecer datos de demo»**.
3. **Controles de demo pública:** Aviso permanente de que los datos son 100 % sintéticos y efímeros (sin conexión con Murex MX.3), tope estricto de 500 registros por sesión y prohibición absoluta de secretos o datos reales.

## Consecuencias

- Permite que cualquier entrevistador técnico pruebe el prototipo real de Python/Streamlit desde su navegador en segundos sin colisiones ni instalación local, reutilizando exactamente el mismo `JsonRepository` probado en integración.
- Acepta almacenamiento efímero, modo sleep por inactividad (~12 h en plan gratuito con arranque en frío de segundos) y ausencia de autenticación en la demo pública (`R-1`, `R-3`, `R-5`).
- **Qué haría cambiar esta decisión:** Requisito de persistencia duradera entre visitas, datos reales de clientes, autenticación o SLO formal de disponibilidad (transición a P2 con base de datos gestionada).

## Referencias

- Documentación oficial de Streamlit Community Cloud (despliegue gratuito desde GitHub y sistema de archivos efímero): <https://docs.streamlit.io/deploy/streamlit-community-cloud>
- Documentación oficial de GitHub Pages (hosting exclusivamente estático): <https://docs.github.com/en/pages/getting-started-with-github-pages/about-github-pages>
- `.kiro/steering/tech.md#entornos-y-configuración` · `docs/architecture/05-red-y-despliegue.md`
