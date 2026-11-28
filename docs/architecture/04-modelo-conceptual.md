# 04 · Modelo conceptual del dominio

**Pregunta:** ¿Qué entidades del dominio persiste FX Forward QA Workbench y qué invariantes y relaciones mantienen su trazabilidad?
**Fuentes:** `.kiro/steering/product.md` (Glosario y Reglas financieras), `.kiro/steering/tech.md` (Flujos críticos), `docs/adr/0003-precision-decimal-estricta.md`, `docs/adr/0004-persistencia-json-atomica-e-historial-inmutable.md`.

```mermaid
erDiagram
    TRADE {
        string trade_id "PK único (BR-01)"
        string base_currency "Distinta de quote (BR-02, BR-03 / P-1)"
        string quote_currency "Distinta de base (BR-02, BR-03 / P-1)"
        decimal base_notional "Mayor que 0 (BR-04)"
        decimal forward_rate "Mayor que 0 (BR-05)"
        date trade_date "Fecha contractual"
        date settlement_date "Posterior a trade_date (BR-06)"
        enum side "BUY_BASE o SELL_BASE (BR-07)"
    }

    CASHFLOW_RESULT {
        string receive_currency "Base si BUY_BASE, Quote si SELL_BASE"
        decimal receive_amount "Nominal o Expected Quote Amount"
        string pay_currency "Quote si BUY_BASE, Base si SELL_BASE"
        decimal pay_amount "Expected Quote Amount o Nominal"
        decimal expected_quote_amount "Base Notional x Forward Rate (Decimal / P-2)"
    }

    EXECUTION {
        string execution_id "PK único inmutable (propuesto · T-3)"
        string trade_id "FK a TRADE"
        decimal base_notional_snapshot "Snapshot contractual (propuesto · ADR-0005)"
        decimal forward_rate_snapshot "Snapshot contractual (propuesto · ADR-0005)"
        decimal expected_quote_amount "Importe contractual esperado"
        decimal system_generated_quote_amount "Importe simulado evaluado (BR-08)"
        decimal tolerance "Configurable >= 0 (BR-09)"
        decimal difference "abs(expected - generated) (BR-10)"
        enum status "PASS, FAIL o INVALID (persistencia INVALID en P-4)"
        string rule_code "Regla disparada (p. ej. AMOUNT_MISMATCH)"
        string explanation "Explicación legible del resultado"
        datetime executed_at "Timestamp inmutable (append-only)"
    }

    DEFECT {
        string defect_id "PK único (propuesto · T-3)"
        string trade_id "FK a TRADE"
        string rule_code "Unicidad abierta por (trade_id, rule_code)"
        string initial_execution_id "FK a EXECUTION fallida origen"
        string latest_execution_id "FK a última EXECUTION / retest"
        list execution_ids "Lista append-only de ejecuciones vinculadas (propuesto · ADR-0005)"
        decimal expected_amount "Resultado esperado registrado"
        decimal actual_amount "Resultado obtenido registrado"
        enum severity "Clasificación de severidad (propuesto · P-3)"
        enum priority "Clasificación de prioridad (propuesto · P-3)"
        enum status "OPEN -> IN_PROGRESS -> RESOLVED (propuesto · ADR-0005)"
    }

    TRADE ||--|| CASHFLOW_RESULT : "deriva calculo determinista"
    TRADE ||--o{ EXECUTION : "tiene historial append-only"
    TRADE ||--o{ DEFECT : "genera defectos trazables"
    EXECUTION ||--o{ DEFECT : "origina o valida en retest"
```

> **Invariantes clave:** (1) `TRADE` nunca se persiste si falla `BR-01`..`BR-07` y es inmutable una vez registrado *(Propuesto · ADR-0005)*; (2) `EXECUTION` es inmutable (un retest crea un nuevo registro sin sobrescribir los anteriores; política de persistencia de `INVALID` en `P-4`); (3) no puede existir más de un `DEFECT` en estado abierto (`OPEN`/`IN_PROGRESS`) para la misma tupla `(trade_id, rule_code)` y `execution_ids` preserva todas las ejecuciones vinculadas.
