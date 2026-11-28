# 0002. Arquitectura modular por capas con dominio puro libre de UI e I/O

- **Estado:** Aceptado
- **Fecha:** 2026-11-28
- **Decisiones relacionadas:** `.kiro/steering/structure.md` (Regla de dependencias), `.kiro/steering/tech.md` (Arquitectura)

## Contexto

Streamlit reejecuta el script de presentación en cada interacción del usuario. Mezclar reglas financieras (`BR-01`..`BR-10`), cálculo de cashflows y lectura/escritura JSON dentro de `app.py` acoplaría la lógica de negocio a la UI, dificultaría lograr cobertura ≥ 80 % en dominio y servicios, e impediría verificar cálculos de forma determinista y aislada.

## Criterios

En el orden de las prioridades del descubrimiento (bloque 8 de `.kiro/steering/discovery.md`):

1. Integridad financiera y pruebas unitarias aisladas (≥ 80 % cobertura).
2. Rapidez de implementación sin sobreingeniería.
3. Mantenibilidad y facilidad de evolución futura (p. ej. cambiar JSON por BD o Streamlit por API).

## Matriz de decisión

| Opción | Testabilidad aislada | Simplicidad en < 48 h | Acoplamiento UI/I/O | Conclusión |
| --- | --- | --- | --- | --- |
| Modular por capas (`domain` / `services` / `repositories` / `app.py`) | Dominio 100 % stdlib testeable en milisegundos sin Streamlit ni disco | 4 carpetas claras, sin frameworks DI ni boilerplate | Cero en `domain`; dependencias invertidas por `Protocol` | Elegida |
| Script monolítico en `app.py` con funciones auxiliares | Difícil de aislar; depende del estado de sesión de Streamlit | Muy rápido al inicio, frágil al agregar defectos y retest | Alto acoplamiento entre UI, cálculo y JSON | Descartada (viola separación de responsabilidades) |
| Hexagonal estricta con CQRS, bus de eventos y múltiples adaptadores | Alta | Excesiva para plazo < 48 h; añade capas sin necesidad demostrable | Cero | Descartada (sobreingeniería para el perfil) |

## Decisión

Se adopta una arquitectura modular por responsabilidades inspirada en Clean Architecture con cuatro capas: `Presentation` (`app.py`), `Application` (`src/fxqa/services/`), `Domain` (`src/fxqa/domain/`) e `Infrastructure` (`src/fxqa/repositories/`). `domain` solo importa biblioteca estándar Python y nunca depende de `streamlit`, `services` ni `repositories`.

## Consecuencias

- Las reglas `BR-01`..`BR-10` y `CashflowCalculator` se prueban con Pytest puro sin I/O ni UI, garantizando reproducibilidad y cobertura ≥ 80 %.
- Exige disciplina en los imports (ver tabla de dependencias en `.kiro/steering/structure.md`) y pasar DTOs/tipos de dominio entre capas.
- **Qué haría cambiar esta decisión:** Solo un cambio radical de arquitectura hacia servicios distribuidos, donde el núcleo `domain` seguiría siendo reutilizable sin cambios.

## Referencias

- `.kiro/steering/structure.md#regla-de-dependencias`
- `.kiro/steering/discovery.md` (bloques 5 y 8)
