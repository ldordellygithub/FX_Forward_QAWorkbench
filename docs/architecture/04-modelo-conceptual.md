# 04 · Modelo conceptual del dominio

**Pregunta:** ¿Qué entidades del dominio persiste FX Forward QA Workbench y qué invariantes y relaciones mantienen su trazabilidad?
**Fuentes:** `.kiro/steering/product.md` (Glosario y Reglas financieras), `.kiro/steering/tech.md` (Flujos críticos), `docs/adr/0003-precision-decimal-estricta.md`, `docs/adr/0004-persistencia-json-atomica-e-historial-inmutable.md`, `docs/adr/0005-contrato-modelo-datos-y-ciclo-de-vida-defectos.md`.

```mermaid
erDiagram
    TRADE {
        string trade_id "PK único inmutable (BR-01)"
        string base_currency "Distinta de quote (BR-02, BR-03: EUR/USD/GBP/CHF/CAD)"
        string quote_currency "Distinta de base (BR-02, BR-03: EUR/USD/GBP/CHF/CAD)"
        decimal base_notional "Mayor que 0 (BR-04)"
        decimal forward_rate "Mayor que 0, precisión exacta sin truncar a 2 dec (BR-05)"
        date trade_date "Fecha contractual"
        date settlement_date "Posterior a trade_date (BR-06)"
        enum side "BUY_BASE o SELL_BASE (BR-07)"
    }

    CASHFLOW_RESULT {
        string receive_currency "Base si BUY_BASE, Quote si SELL_BASE"
        decimal receive_amount "Nominal o Expected Quote Amount"
        string pay_currency "Quote si BUY_BASE, Base si SELL_BASE"
        decimal pay_amount "Expected Quote Amount o Nominal"
        decimal expected_quote_amount "Base Notional x Forward Rate (Decimal ROUND_HALF_UP 0.01)"
    }

    EXECUTION {
        string execution_id "PK único inmutable (EXE-0001...)"
        string trade_id "FK a TRADE"
        string base_currency_snapshot "Snapshot contractual (ADR-0005)"
        string quote_currency_snapshot "Snapshot contractual (ADR-0005)"
        enum side_snapshot "Snapshot contractual BUY_BASE/SELL_BASE (ADR-0005)"
        decimal base_notional_snapshot "Snapshot contractual (ADR-0005)"
        decimal forward_rate_snapshot "Snapshot contractual exacto (ADR-0005)"
        decimal expected_quote_amount "Importe contractual esperado (ROUND_HALF_UP 0.01)"
        decimal system_generated_quote_amount "Nullable si status=INVALID por parseo (BR-08)"
        decimal tolerance "Nullable si status=INVALID por parseo (BR-09)"
        decimal difference "Nullable si status=INVALID; abs(expected - generated) (BR-10)"
        string raw_input "Opcional: entrada textual bruta si status=INVALID"
        enum status "PASS, FAIL o INVALID (Testing Lab sobre trade válido)"
        string rule_code "Regla disparada (p. ej. AMOUNT_MISMATCH, BR-09)"
        string explanation "Explicación legible del resultado"
        datetime executed_at "Timestamp UTC ISO 8601 inmutable (append-only)"
    }

    DEFECT {
        string defect_id "PK único (DEF-0001...)"
        string trade_id "FK a TRADE"
        string rule_code "Unicidad abierta por (trade_id, rule_code)"
        string initial_execution_id "FK a EXECUTION fallida origen"
        string latest_execution_id "FK a última EXECUTION / retest"
        list execution_ids "Lista append-only de ejecuciones vinculadas (ADR-0005)"
        decimal expected_amount "Resultado esperado registrado"
        decimal actual_amount "Resultado obtenido registrado"
        enum severity "CRITICAL/HIGH/MEDIUM/LOW automática por umbral, editable"
        enum priority "HIGH/MEDIUM/LOW mapeada inicialmente de severity, editable"
        enum status "OPEN -> IN_PROGRESS -> RESOLVED (requiere PASS posterior; nuevo FAIL crea nuevo Defect)"
    }

    TRADE ||--|| CASHFLOW_RESULT : "deriva calculo determinista"
    TRADE ||--o{ EXECUTION : "tiene historial append-only"
    TRADE ||--o{ DEFECT : "genera defectos trazables"
    EXECUTION ||--o{ DEFECT : "origina o valida en retest"
```

> **Invariantes clave:** (1) `TRADE` nunca se persiste si falla `BR-01`..`BR-07` y es inmutable una vez registrado (`ADR-0005`); (2) `EXECUTION` es inmutable (un retest crea un nuevo registro sin sobrescribir los anteriores; las evaluaciones `INVALID` en Testing Lab sobre un trade válido se registran como evidencia auditable); (3) no puede existir más de un `DEFECT` en estado abierto (`OPEN`/`IN_PROGRESS`) para la misma tupla `(trade_id, rule_code)` y `execution_ids` preserva todas las ejecuciones vinculadas.
