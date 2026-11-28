# 03 · Secuencia: Registro, validación de cashflow, defecto y retest

**Pregunta:** ¿En qué orden se ejecutan los flujos críticos del MVP y cómo se protege la integridad de los datos y el historial?
**Fuentes:** `.kiro/steering/product.md` (Escenario de referencia, BR-01..BR-10), `.kiro/steering/tech.md` (Flujos críticos), `docs/adr/0004-persistencia-json-atomica-e-historial-inmutable.md`, `docs/adr/0005-contrato-modelo-datos-y-ciclo-de-vida-defectos.md`.

```mermaid
sequenceDiagram
    actor Analyst as QA Analyst
    participant UI as app.py (Streamlit)
    participant ValSvc as ValidationService
    participant ExeSvc as ExecutionService
    participant Domain as Domain (rules + cashflow)
    participant DefSvc as DefectService
    participant Repo as JsonRepository

    Note over Analyst,Repo: Flujo 1 — Registro de operación FX Forward (EUR/USD 100000.00 @ 1.1000)
    Analyst->>UI: Ingresa operación en Trade Registration
    UI->>ValSvc: register_trade(trade_input)
    ValSvc->>Repo: exists_trade_id(trade_id)
    ValSvc->>Domain: validate_trade(BR-01..BR-07)
    alt Alguna regla BR-01..BR-07 falla
        Domain-->>ValSvc: INVALID + explicación de regla
        ValSvc-->>UI: Rechazo sin persistir en trades.json
    else Todas las reglas válidas
        ValSvc->>Repo: save_trade(trade) [escritura atómica]
        Repo-->>ValSvc: OK
        ValSvc-->>UI: Trade registrado
    end

    Note over Analyst,Repo: Flujo 2 — Validación de cashflow y apertura de defecto (110000.00 vs 111000.00)
    Analyst->>UI: Ejecuta validación en Testing Lab (generated=111000.00, tol=0.01)
    UI->>ExeSvc: run_validation(trade_id, generated_amount, tolerance)
    ExeSvc->>Repo: get_trade(trade_id)
    alt Trade inexistente o falla BR-09 / generated inválido
        ExeSvc->>Domain: validate_execution_inputs(BR-09)
        Domain-->>ExeSvc: INVALID + explicación de regla
        Note over ExeSvc,Repo: Si el Trade existe, persiste evidencia INVALID en executions.json (0 Trade inválidos en trades.json)
        ExeSvc-->>UI: Muestra INVALID + mensaje accionable
    else Entradas y Trade válidos
        ExeSvc->>Domain: calculate_cashflow + evaluate(BR-08..BR-10) [Decimal]
        Domain-->>ExeSvc: expected=110000.00, diff=1000.00 -> FAIL (AMOUNT_MISMATCH)
        ExeSvc->>Repo: append_execution(execution_1) [inmutable con snapshot, atómico]
        ExeSvc->>DefSvc: handle_failed_execution(execution_1)
        DefSvc->>Repo: find_open_defect(trade_id, AMOUNT_MISMATCH)
        alt Ya existe defecto OPEN o IN_PROGRESS
            DefSvc->>Repo: append_execution_id_to_defect(defect_id, execution_1)
        else No existe defecto abierto para (trade_id, rule)
            DefSvc->>Repo: create_defect(OPEN, expected, actual, auto_severity_editable)
        end
        ExeSvc-->>UI: Muestra FAIL / AMOUNT_MISMATCH + evidencia + defecto
    end

    Note over Analyst,Repo: Flujo 3 — Gestión de estado, corrección y Retest sin sobrescribir historial
    Analyst->>UI: Toma el defecto en investigación (OPEN -> IN_PROGRESS)
    UI->>DefSvc: update_defect_status(defect_id, IN_PROGRESS)
    DefSvc->>Repo: save_defect(defect) [atómico]
    Analyst->>UI: Corrige importe simulado y ejecuta Retest (generated=110000.00)
    UI->>ExeSvc: run_validation(trade_id, 110000.00, 0.01)
    ExeSvc->>Domain: evaluate(BR-08..BR-10) -> diff=0.00 -> PASS
    ExeSvc->>Repo: append_execution(execution_2) [conserva execution_1 intacta]
    Analyst->>UI: Cierra el defecto tras retest PASS (IN_PROGRESS -> RESOLVED; requiere PASS posterior)
    UI->>DefSvc: update_defect_status(defect_id, RESOLVED, execution_2)
    DefSvc->>Repo: save_defect(defect) [atómico]
    DefSvc-->>UI: Defecto RESOLVED con execution_ids=[execution_1, execution_2] (nuevo FAIL futuro abrirá nuevo Defect)
```
