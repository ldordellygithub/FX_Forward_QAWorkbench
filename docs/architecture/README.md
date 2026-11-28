# Diagramas de arquitectura · FX Forward QA Workbench

> Formato Mermaid: cada vista es un archivo `NN-<vista>.md` con un bloque ` ```mermaid `. GitHub, VS Code, Cursor y
> Antigravity los renderizan sin dependencias gráficas. Comprueba con `kspec diagrams check`.

## Vistas vigentes (fase Steering)

| Vista | Pregunta que responde | Archivo |
| --- | --- | --- |
| 1 · Contexto | ¿Quién usa el sistema y con qué se relaciona? | [01-contexto.md](01-contexto.md) |
| 2 · Componentes | ¿Cómo se organiza por dentro el sistema y qué dependencias están permitidas o prohibidas? | [02-componentes.md](02-componentes.md) |
| 3 · Secuencia (Validación y Retest) | ¿En qué orden ocurren registro, cálculo de cashflow, gestión de defectos y retest sin pérdida de historial? | [03-secuencia-validacion-y-retest.md](03-secuencia-validacion-y-retest.md) |
| 4 · Modelo conceptual | ¿Qué entidades del dominio existen y qué relaciones garantizan la trazabilidad? | [04-modelo-conceptual.md](04-modelo-conceptual.md) |
| 5 · Despliegue y entornos | ¿Cómo corre la app en local y en la demo pública gratuita conectada a GitHub con sesiones aisladas? | [05-red-y-despliegue.md](05-red-y-despliegue.md) |

## Vistas del catálogo que no aplican (o se difieren a Spec / CI)

- **Contenedores (`contenedores`):** no aplica en MVP; el sistema corre como un único proceso Python/Streamlit (`ADR-0001`).
- **Modelo físico (`modelo-fisico`):** no aplica; la persistencia es en archivos JSON, no en base de datos relacional (`ADR-0004`).
- **Estados (`estados-defect`):** diferida a la spec de Fase 2 (Defect Management).
- **Flujo de datos STRIDE (`flujo-de-datos`) y Ciclo de vida (`ciclo-de-vida-datos`):** no aplican en MVP; no existen datos personales (PII), datos bancarios reales ni autenticación (`R-2`, `R-5`).
- **Eventos (`eventos`), Integraciones externas (`integraciones-externas`) y Observabilidad productiva (`observabilidad`):** no aplican; no hay colas, integraciones bancarias ni entorno productivo 24/7 (`R-4`).
- **CI/CD (`ci-cd`):** se incorporará al completar `/ci-setup`.

## Índice de ADRs

| ADR | Decisión | Estado |
| --- | --- | --- |
| [0001-aplicacion-local-python-streamlit.md](../adr/0001-aplicacion-local-python-streamlit.md) | Aplicación local monousuario en Python y Streamlit sin despliegue cloud productivo | Aceptado |
| [0002-arquitectura-modular-dominio-puro.md](../adr/0002-arquitectura-modular-dominio-puro.md) | Arquitectura modular por capas con dominio puro libre de UI e I/O | Aceptado |
| [0003-precision-decimal-estricta.md](../adr/0003-precision-decimal-estricta.md) | Precisión financiera estricta con Decimal y prohibición de float | Aceptado |
| [0004-persistencia-json-atomica-e-historial-inmutable.md](../adr/0004-persistencia-json-atomica-e-historial-inmutable.md) | Persistencia JSON local con escritura atómica e historial inmutable de ejecuciones | Aceptado |
| [0005-contrato-modelo-datos-y-ciclo-de-vida-defectos.md](../adr/0005-contrato-modelo-datos-y-ciclo-de-vida-defectos.md) | Contrato del modelo de datos, trazabilidad de defectos y ciclo de estados | Aceptado |
| [0006-despliegue-demo-streamlit-cloud-y-aislamiento-por-sesion.md](../adr/0006-despliegue-demo-streamlit-cloud-y-aislamiento-por-sesion.md) | Publicación de demo gratuita en Streamlit Community Cloud y modo dual de persistencia por sesión | Aceptado |

## Convenciones

- Una vista por archivo, con la pregunta que responde y la fuente (steering y ADR).
- Lo *Propuesto* o P1 se marca con línea discontinua (`-.->`) o con el texto `(propuesto)` / `(P1)`; lo *Abierto*, con su ID (`P-n`, `T-n`).
- Si un cambio afecta a un componente o a un flujo, actualiza la vista en el mismo PR y deja `kspec diagrams check` en verde.
