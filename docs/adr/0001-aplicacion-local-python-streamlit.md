# 0001. Aplicación local monousuario en Python y Streamlit sin despliegue cloud

- **Estado:** Aceptado
- **Fecha:** 2026-11-28
- **Decisiones relacionadas:** `R-3`, `R-4`, `R-5`, `ADR-0006`, `.kiro/steering/tech.md` (Perfil y Stack), `.kiro/steering/product.md` (Alcance y Fuera de alcance)

## Contexto

FX Forward QA Workbench es un prototipo técnico independiente de aseguramiento de calidad financiera con fecha límite fija el lunes 30 de noviembre de 2026 a la 1:00 p. m. hora de Colombia (< 48 horas desde la fundación), presupuesto de operación US\$ 0/mes, 1 usuario local y datos 100 % sintéticos. El entorno virtual `.venv` cuenta ya con Python 3.11.9, Streamlit 1.67.0, Pytest 9.2.0 y pytest-cov 7.1.0.

## Criterios

En el orden de las prioridades del descubrimiento (bloque 8 de `.kiro/steering/discovery.md`):

1. Integridad financiera y pruebas automatizadas verificables en local.
2. Cumplimiento del plazo duro (2026-11-30 13:00 COT).
3. Claridad arquitectónica y mantenibilidad sin dependencias innecesarias.
4. Coste operativo US\$ 0/mes.

## Matriz de decisión

| Opción | Integridad y testing | Plazo (< 48 h) | Complejidad y dependencias | Coste mensual | Conclusión |
| --- | --- | --- | --- | --- | --- |
| Python 3.11 + Streamlit 1.67 local | Pytest 9.2 + `pytest-cov` + Streamlit `AppTest` ya instalados en `.venv` | Viable: UI, formularios y dashboard en un solo lenguaje | Mínima: 1 proceso local, sin API ni frontend separado | US\$ 0/mes | Elegida |
| FastAPI + React + PostgreSQL | Requiere suite backend + frontend + contenedor BD | Alto riesgo de incumplir el plazo (< 48 h) | Alta: 3 capas de despliegue y tooling JS/SQL | US\$ 0 local / variable en nube | Descartada (explícitamente excluida del MVP) |
| CLI puro en Python sin interfaz visual | Muy fácil de probar con Pytest | Rápido | Muy baja | US\$ 0/mes | Descartada (no cumple requisito de QA Dashboard e interfaz institucional) |

## Decisión

El MVP de FX Forward QA Workbench se implementa exclusivamente en Python 3.11 y Streamlit 1.67 sin infraestructura cloud productiva (AWS/GCP/Azure/Kubernetes), sin API REST, sin base de datos externa y sin autenticación. La ejecución principal de desarrollo y pruebas es local; la publicación gratuita de una demo interactiva conectada a GitHub se rige por `ADR-0006`.

## Consecuencias

- Se gana velocidad de entrega en P0, cero coste de operación y foco total en la calidad de las reglas financieras y pruebas automatizadas.
- Se acepta no soportar multiusuario, autenticación ni disponibilidad 24/7 en el MVP (riesgos aceptados `R-3`, `R-4` y `R-5`).
- **Qué haría cambiar esta decisión:** Requisito de acceso simultáneo de múltiples analistas, integración con sistemas externos reales o paso formal a fase P2 (despliegue cloud con API REST y BD relacional).

## Referencias

- Documentación oficial de Streamlit (`AppTest` y ejecución local): <https://docs.streamlit.io/>
- `.kiro/steering/discovery.md` (bloques 1, 6 y 8)
