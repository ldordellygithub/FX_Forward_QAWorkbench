# 05 · Despliegue y entornos (Local vs Demo pública gratuita)

**Pregunta:** ¿Dónde corre FX Forward QA Workbench en desarrollo local y cómo se expone la demo interactiva gratuita para entrevistadores técnicos sin colisiones ni costes?
**Fuentes:** `.kiro/steering/tech.md` (Entornos, Seguridad, Riesgos `R-1`, `R-3`, `R-5`), `docs/adr/0001-aplicacion-local-python-streamlit.md`, `docs/adr/0006-despliegue-demo-streamlit-cloud-y-aislamiento-por-sesion.md`.

```mermaid
flowchart TB
    subgraph github["GitHub (Control de versiones · US$ 0)"]
        repo["Repositorio FX_Forward_QAWorkbench\nRama main (app.py, src/fxqa, requirements.txt)"]
        pages["GitHub Pages (*.github.io)\nSolo estático (P1 opcional: enlace a demo)"]
    end

    subgraph local_env["Entorno local (Desarrollo y pruebas · 127.0.0.1)"]
        dev_app["Streamlit local\nFXQA_STORAGE_MODE=local"]
        local_data[("data/trades.json\ndata/executions.json\ndata/defects.json\n(persistente, atómico)")]
    end

    subgraph demo_env["Entorno demo pública (Streamlit Community Cloud · US$ 0/mes · HTTPS)"]
        cloud_app["Contenedor efímero Python 3.11 + Streamlit\nFXQA_STORAGE_MODE=session_temp\n(auto-sleep tras inactividad · sin secretos · sin auth R-5)"]
        sess_a[("Sesión A (Entrevistador 1)\n/tmp/fxqa_sess_a/*.json\nFixture EUR/USD precargado")]
        sess_b[("Sesión B (Entrevistador 2)\n/tmp/fxqa_sess_b/*.json\nFixture EUR/USD precargado")]
    end

    dev["Autor / QA Engineer"] -->|"http://127.0.0.1:8501"| dev_app
    dev_app -->|"JsonRepository (os.replace)"| local_data

    int1["Entrevistador 1"] -->|"HTTPS *.streamlit.app"| cloud_app
    int2["Entrevistador 2"] -->|"HTTPS *.streamlit.app"| cloud_app
    int1 -.->|"Opcional (P1)"| pages
    pages -.->|"Botón Abrir Demo"| cloud_app

    repo -->|"Deploy continuo desde main"| cloud_app
    cloud_app -->|"JsonRepository aislado (st.session_state)"| sess_a
    cloud_app -->|"JsonRepository aislado (st.session_state)"| sess_b
```

> **Límites de confianza y notas operativas:** (1) En `local`, el servidor escucha únicamente en `127.0.0.1`. (2) En `demo`, HTTPS lo gestiona Streamlit Community Cloud y cada visitante recibe su propio directorio temporal efímero (tope 500 registros, sin datos reales ni secretos, reiniciable con un botón «Restablecer datos de demo»). (3) Ningún entorno se conecta a Murex MX.3 ni a sistemas bancarios.
