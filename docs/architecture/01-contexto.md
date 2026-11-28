# 01 · Contexto del sistema (C4 nivel 1)

**Pregunta:** ¿Quién usa FX Forward QA Workbench y con qué se relaciona en modo local y en la demo pública gratuita?
**Fuentes:** `.kiro/steering/product.md` (Usuarios, Casos de uso, Fuera de alcance), `.kiro/steering/tech.md` (Perfil y Entornos), `docs/adr/0001-aplicacion-local-python-streamlit.md`, `docs/adr/0006-despliegue-demo-streamlit-cloud-y-aislamiento-por-sesion.md`.

```mermaid
flowchart TB
    qa["QA Engineer / Financial Test Analyst\n(Desarrollo y pruebas locales)"]
    int["Entrevistador técnico / Usuario final\n(Prueba interactiva en navegador)"]

    subgraph runtime["FX Forward QA Workbench [Python 3.11 + Streamlit 1.67]"]
        wb["Aplicación modular\nValidación FX Forward · Cashflow Decimal\nGestión de Defectos · QA Dashboard"]
        fs_local[("Modo local (FXQA_STORAGE_MODE=local)\ndata/{trades,executions,defects}.json")]
        fs_demo[("Modo demo (FXQA_STORAGE_MODE=session_temp)\nDir temporal efímero por sesión\n(EUR/USD precargado + botón Reset)")]
        csv[("Exportación CSV (P1)\nDescarga / reports/*.csv")]
    end

    pytest["Suite automatizada local y CI\n[Pytest 9.2 + pytest-cov + AppTest]"]
    git["GitHub\n(Código, specs, ADRs y CI)"]
    ghp["GitHub Pages (*.github.io)\n(Landing estática opcional P1)"]

    qa -->|"127.0.0.1 [Navegador local]"| wb
    int -->|"HTTPS *.streamlit.app\n(Streamlit Community Cloud · US$ 0)"| wb
    int -.->|"Enlace desde portada (P1)"| ghp
    ghp -.->|"Redirige a demo interactiva"| wb
    wb -->|"Escritura atómica local"| fs_local
    wb -->|"Escritura atómica aislada por sesión"| fs_demo
    wb -.->|"Exportación CSV (P1)"| csv
    pytest -->|"Verifica dominio, servicios, JSON y UI"| wb
    git -->|"Deploy continuo desde main"| wb
```

> **Notas de alcance:** Prototipo independiente con datos 100 % sintéticos. No existe conexión con Murex MX.3 ni con sistemas bancarios productivos. GitHub Pages solo sirve contenido estático (P1 opcional); el runtime Python/Streamlit de la demo corre gratuitamente en Streamlit Community Cloud (`ADR-0006`).
