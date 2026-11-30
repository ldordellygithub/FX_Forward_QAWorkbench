# Verificaciones manuales — fase-3-interfaz-streamlit-y-demo

Criterios de `requirements.md` que requieren interacción con el servicio externo gratuito de Streamlit Community Cloud (`share.streamlit.io`) y dos sesiones reales de navegador, por lo que no se ejecutan dentro de Pytest/CI.

- 11.2: Desplegado en Streamlit Community Cloud desde `ldordellygithub/FX_Forward_QAWorkbench` rama `main`, entrypoint `app.py`, Python 3.11 en *Advanced Settings*, sin variables de entorno ni Streamlit Secrets. Verificado en vivo el 2026-11-29 sobre `https://fx-forward-demo-workbench.streamlit.app/` (HTTPS, modo `session_temp` por defecto, banner permanente de datos sintéticos / sin conexión a Murex MX.3, escenario `EUR/USD` precargado, botón Reset y sesiones aisladas) · VERIFICADO 2026-11-29.
- 11.3: URL definitiva publicada en Streamlit Community Cloud (`https://fx-forward-demo-workbench.streamlit.app/`) y enlazada en el encabezado y sección de demo de `README.md` (con verificación automatizada de enlace en `tests/unit/test_ui_architecture.py`) · VERIFICADO 2026-11-29.
