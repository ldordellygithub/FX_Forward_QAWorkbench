# 02 · Componentes y regla de dependencias (C4 nivel 3)

**Pregunta:** ¿Cómo se organiza por dentro el sistema y qué dependencias entre capas están permitidas o prohibidas?
**Fuentes:** `.kiro/steering/structure.md` (Organización de carpetas y Regla de dependencias), `docs/adr/0002-arquitectura-modular-dominio-puro.md`, `docs/adr/0003-precision-decimal-estricta.md`.

```mermaid
flowchart TB
    subgraph presentation["Presentation Layer"]
        app["app.py (Streamlit)\nDashboard · Trade Registration\nTesting Lab · Defect Management · Reports\n(Composition Root)"]
    end

    subgraph application["Application Layer (src/fxqa/services/)"]
        val_svc["validation_service.py\nOrquesta registro y unicidad"]
        exe_svc["execution_service.py\nOrquesta cashflow, comparación y retest"]
        def_svc["defect_service.py\nDeduplicación y estados OPEN/IN_PROGRESS/RESOLVED"]
    end

    subgraph domain["Domain Layer (src/fxqa/domain/) — Solo stdlib Python"]
        models["models.py\nDataclasses y Enums\n(Trade, Execution, Defect)"]
        rules["rules.py\nReglas BR-01..BR-10\nPASS / FAIL / INVALID"]
        cashflow["cashflow.py\nCashflowCalculator en Decimal\n(P-1 monedas · P-2 redondeo)"]
        ports["ports.py (propuesto)\nContratos Protocol de repositorio\n(solo typing + models)"]
    end

    subgraph infrastructure["Infrastructure Layer (src/fxqa/repositories/)"]
        repo["json_repository.py\nPersistencia atómica JSON\n(T-3 serialización · T-4 corrupción)"]
    end

    subgraph storage["Sistema de archivos local"]
        files[("data/trades.json\ndata/executions.json\ndata/defects.json")]
    end

    subgraph testing["Testing Layer (tests/)"]
        t_unit["tests/unit/"]
        t_int["tests/integration/"]
        t_ui["tests/ui/ (AppTest)"]
    end

    app -->|"DTOs y casos de uso"| val_svc
    app -->|"Ejecución y retest"| exe_svc
    app -->|"Gestión de defectos"| def_svc
    app -.->|"Ensamblaje en composition root"| repo

    val_svc --> models
    val_svc --> rules
    val_svc -->|"Depende de contrato"| ports
    exe_svc --> models
    exe_svc --> rules
    exe_svc --> cashflow
    exe_svc --> def_svc
    exe_svc -->|"Depende de contrato"| ports
    def_svc --> models
    def_svc -->|"Depende de contrato"| ports

    repo --> models
    repo -.->|"Implementa Protocol (DIP)"| ports
    repo -->|"tempfile + fsync + os.replace"| files

    t_unit -.-> domain
    t_unit -.-> application
    t_int -.-> application
    t_int -.-> infrastructure
    t_ui -.-> presentation
```

> **Dependencias prohibidas (error de diseño):** `domain` nunca importa `services`, `repositories`, `streamlit` ni I/O de disco; `services` nunca importa `streamlit`; `presentation` nunca implementa cálculos financieros ni lee/escribe `data/*.json` directamente.
