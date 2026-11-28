# 01 · Contexto del sistema (C4 nivel 1)

**Pregunta:** ¿Quién usa FX Forward QA Workbench y con qué se relaciona en su entorno local?
**Fuentes:** `.kiro/steering/product.md` (Usuarios, Casos de uso, Fuera de alcance), `.kiro/steering/tech.md` (Perfil y Arquitectura), `docs/adr/0001-aplicacion-local-python-streamlit.md`.

```mermaid
flowchart TB
    qa["QA Engineer / Financial Test Analyst\n(Usuario local único)"]
    ba["Business Analyst / Revisor técnico\n(Consulta local de evidencias)"]

    subgraph local_machine["Estación de trabajo local (Sin nube · Sin integraciones bancarias)"]
        wb["FX Forward QA Workbench\n[Python 3.11 + Streamlit 1.67]\nValidación FX Forward · Cashflow Decimal\nGestión de Defectos · QA Dashboard"]
        fs[("Almacenamiento JSON local\ndata/trades.json\ndata/executions.json\ndata/defects.json")]
        csv[("Reportes CSV (P1)\nreports/*.csv")]
        pytest["Suite automatizada\n[Pytest 9.2 + pytest-cov + AppTest]"]
    end

    git["Git / GitHub\n(Control de versiones y CI de specs)"]

    qa -->|"Registra trades, ejecuta pruebas,\ngestiona defectos y retests [Navegador local]"| wb
    ba -->|"Consulta dashboard, severidades\ny evidencias [Navegador local]"| wb
    wb -->|"Lectura / escritura atómica\n(tempfile + os.replace)"| fs
    wb -.->|"Exportación CSV (P1 opcional)"| csv
    pytest -->|"Verifica dominio, servicios,\npersistencia (tmp_path) y UI"| wb
    qa -.->|"Versionado de código, specs y ADRs"| git
```

> **Notas de alcance:** Prototipo independiente con datos 100 % sintéticos. No existe conexión con Murex MX.3 ni con sistemas bancarios productivos.
