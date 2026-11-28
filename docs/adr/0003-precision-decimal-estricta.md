# 0003. Precisión financiera estricta con Decimal y prohibición de float

- **Estado:** Aceptado
- **Fecha:** 2026-11-28
- **Decisiones relacionadas:** `ADR-0005`, `.kiro/steering/product.md` (Reglas financieras), `.kiro/steering/tech.md` (Restricciones)

## Contexto

En Python, el tipo binario IEEE 754 `float` no representa exactamente fracciones decimales comunes (p. ej. `0.1 + 0.2 != 0.3` o errores acumulados al multiplicar nominales por forward rates y comparar contra una tolerancia de `USD 0.01`). En un workbench de QA financiero, un error de representación binaria produciría falsos `FAIL` o falsos `PASS` en valores límite.

## Criterios

En el orden de las prioridades del descubrimiento (bloque 8 de `.kiro/steering/discovery.md`):

1. Integridad y reproducibilidad exacta de cálculos monetarios (intocable).
2. Simplicidad y cero dependencias externas adicionales.
3. Claridad de auditoría y serialización en JSON.

## Matriz de decisión

| Opción | Exactitud decimal | Dependencias | Riesgo en valores límite (`tol = 0.01`) | Conclusión |
| --- | --- | --- | --- | --- |
| `decimal.Decimal` (stdlib) con `ROUND_HALF_UP` (`Decimal("0.01")`) | Exacta en base 10 con escala controlada | Ninguna (biblioteca estándar Python) | Cero error binario; reproducible al 100 % | Elegida |
| `float` nativo con `math.isclose` | Aproximación binaria IEEE 754 | Ninguna | Riesgo de falsos positivos/negativos en bordes de tolerancia | Descartada (prohibida por las reglas del producto) |
| Enteros en unidades mínimas (centavos) | Exacta para importes de 2 decimales | Ninguna | Incómoda para `forward_rate` (4+ decimales) y escalas distintas | Descartada (peor claridad en multiplicación tasa × nominal) |

## Decisión

Todos los valores monetarios y numéricos financieros (`base_notional`, `forward_rate`, `expected_quote_amount`, `system_generated_quote_amount`, `difference`, `tolerance`) se modelan y operan exclusivamente con `decimal.Decimal` sobre el catálogo MVP de 5 divisas de 2 decimales (`EUR`, `USD`, `GBP`, `CHF`, `CAD`). La cuantización a `Decimal("0.01")` con redondeo explícito `ROUND_HALF_UP` aplica exclusivamente a los **importes monetarios** (`base_notional`, `expected_quote_amount`, `system_generated_quote_amount`, `difference`, `tolerance`); `forward_rate` conserva su precisión decimal exacta (4–6+ decimales, nunca truncado a 2). El uso de `float` en cálculos financieros queda prohibido; la capa de presentación captura texto (`st.text_input`) y convierte directamente con `Decimal(raw_str.strip())` sin pasar por aritmética `float` intermedia.

## Consecuencias

- Garantiza cálculos reproducibles y comparaciones exactas contra la tolerancia `USD 0.01` en el escenario principal `EUR/USD`.
- Obliga a serializar `Decimal` como `str` exacto en `JsonRepository` (`ADR-0005`) y a validar `Decimal.is_finite()` contra `NaN`/`Infinity`.
- **Qué haría cambiar esta decisión:** Ningún cambio en el dominio financiero justifica abandonar aritmética decimal exacta; solo cambiaría la precisión por divisa si en una fase futura se incorporan monedas con 0 o 3 decimales.

## Referencias

- Documentación oficial de Python `decimal`: <https://docs.python.org/3.11/library/decimal.html>
- `.kiro/steering/product.md#reglas-financieras-y-convenciones-del-dominio`
