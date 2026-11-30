# Diagramas de arquitectura · FX Forward QA Workbench

> Generado por `docs/architecture/diagrams.py`. No edites este archivo ni el `.drawio` a mano: cambia el modelo y regenera.

| Vista | Pregunta que responde | Imagen |
| --- | --- | --- |
| 1 · Contexto del sistema · C4 nivel 1 | ¿Quién usa FX Forward QA Workbench y con qué se relaciona? | [01-contexto.svg](svg/01-contexto.svg) |
| 2 · Contenedores y modos de ejecución · C4 nivel 2 | ¿Qué piezas ejecutables existen y cómo funciona el modo dual local vs demo pública? | [02-contenedores.svg](svg/02-contenedores.svg) |
| 3 · Despliegue, entornos y límites de confianza | ¿Dónde corre cada entorno, qué límites de confianza existen y qué riesgos se aceptan? | [03-red-y-despliegue.svg](svg/03-red-y-despliegue.svg) |
| 4 · Componentes y regla de dependencias · C4 nivel 3 | ¿Cómo se organiza por dentro el código y qué imports están permitidos o prohibidos? | [04-componentes.svg](svg/04-componentes.svg) |
| 5 · Secuencia · Registro, validación de cashflow, defecto y retest | ¿En qué orden ocurren los flujos críticos y cómo se garantiza el historial inmutable? | [05-secuencia-validacion-y-retest.svg](svg/05-secuencia-validacion-y-retest.svg) |
| 6 · Modelo conceptual de datos y reglas financieras | ¿Qué entidades persiste el sistema y qué invariantes garantizan la trazabilidad? | [06-modelo-conceptual.svg](svg/06-modelo-conceptual.svg) |
| 7 · Flujo de datos, límites de confianza y STRIDE | ¿Por dónde viajan los datos sintéticos y qué controles protegen la demo pública y el entorno local? | [07-flujo-de-datos.svg](svg/07-flujo-de-datos.svg) |
| 8 · CI/CD · de un cambio local a la demo en main | ¿Cómo se valida un cambio en local y en GitHub Actions hasta desplegarse en la demo? | [08-ci-cd.svg](svg/08-ci-cd.svg) |

## Decisiones de arquitectura (ADR)

| ADR | Decisión | Estado |
| --- | --- | --- |
| [0001](../adr/0001-aplicacion-local-python-streamlit.md) | Aplicación local monousuario en Python y Streamlit sin despliegue cloud | Aceptado |
| [0002](../adr/0002-arquitectura-modular-dominio-puro.md) | Arquitectura modular por capas con dominio puro libre de UI e I/O | Aceptado |
| [0003](../adr/0003-precision-decimal-estricta.md) | Precisión financiera estricta con Decimal y prohibición de float | Aceptado |
| [0004](../adr/0004-persistencia-json-atomica-e-historial-inmutable.md) | Persistencia JSON local con escritura atómica e historial inmutable de ejecuciones | Aceptado |
| [0005](../adr/0005-contrato-modelo-datos-y-ciclo-de-vida-defectos.md) | Contrato del modelo de datos, trazabilidad de defectos y ciclo de estados | Aceptado |
| [0006](../adr/0006-despliegue-demo-streamlit-cloud-y-aislamiento-por-sesion.md) | Publicación de demo gratuita en Streamlit Community Cloud y modo dual de persistencia por sesión | Aceptado * |
| [0007](../adr/0007-modo-session-temp-por-defecto-fail-safe.md) | Modo `session_temp` por defecto (*fail-safe*) para persistencia dual | Aceptado |

## Steering

Contexto, decisiones abiertas y restricciones: [product.md](../../.kiro/steering/product.md) · [tech.md](../../.kiro/steering/tech.md) · [structure.md](../../.kiro/steering/structure.md).

## Regenerar

```bash
python3 docs/architecture/diagrams.py        # modelo -> arquitectura-fx-forward-qa-workbench.drawio y README.md
kspec diagrams export                        # arquitectura-fx-forward-qa-workbench.drawio -> svg/ (necesita draw.io Desktop)
kspec diagrams check                         # modelo, geometría y SVG al día (también en CI)
```

## Convenciones

- Colores C4: persona en azul oscuro, contenedor propio en azul, sistema externo en gris violeta y dispositivo en gris.
- Lo *Propuesto* y las fases futuras van en gris discontinuo; las decisiones abiertas, en notas rojas con su ID.
- Las vistas de infraestructura usan los iconos oficiales de AWS (biblioteca `aws4` de draw.io).
- Los nombres de clases de las vistas de componentes son orientativos: los fija cada spec.
- Si un cambio afecta a un componente o a un flujo, actualiza el modelo y regenera en el mismo PR.
