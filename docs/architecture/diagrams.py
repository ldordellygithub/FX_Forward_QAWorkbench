"""Modelo de los diagramas de arquitectura de FX Forward QA Workbench (fuente de verdad).

Regenerar:  python3 docs/architecture/diagrams.py   ->  arquitectura-fx-forward-qa-workbench.drawio y README.md
Exportar:   kspec diagrams export                   ->  svg/ (necesita draw.io Desktop)
Comprobar:  kspec diagrams check                    ->  modelo, geometría y SVG al día
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / ".kiro" / "tools"))

from kiro_diagrams import (
    ASSOC,
    BAND,
    BOUNDARY,
    BOUNDARY_LOCAL,
    C4_LEGEND,
    COMPONENT,
    CONTAINER_BOX,
    DATA_STORE,
    DATABASE,
    DIAMOND,
    EDGE,
    EDGE_BAD,
    EDGE_DASH,
    EDGE_FUTURE,
    EDGE_STRAIGHT,
    ENTITY_HEAD,
    EXTERNAL,
    FUTURE,
    LANE,
    NOTE,
    PANEL,
    PERSON,
    PERSON_EXT,
    PROCESS,
    STAGE,
    STAGE_BAD,
    STAGE_OK,
    SYSTEM,
    TEXT,
    TRUST_BOUNDARY,
    WARN,
    Diagram,
    label,
    plain,
)

d = Diagram(
    project="FX Forward QA Workbench",
    version="2026-11-29",
    filename="arquitectura-fx-forward-qa-workbench.drawio",
    sources=".kiro/steering/ (discovery, product, tech, structure, git) y docs/adr/ 0001–0007",
)
SMALL = '<br><span style="font-size:9px">{}</span>'

# ======================================================= 1 · Contexto (C4 nivel 1)
p = d.page(
    "contexto",
    "Contexto del sistema · C4 nivel 1",
    "¿Quién usa FX Forward QA Workbench y con qué se relaciona?",
    "Prototipo independiente de QA financiero FX Forward · datos 100 % sintéticos · local + demo gratuita (ADR 0001–0006)",
    h=1200,
)
p.box(
    "qa",
    "<b>QA Engineer / Test Analyst</b>"
    + SMALL.format("[Persona · entorno local]")
    + "<br><br>Registra operaciones FX Forward, ejecuta validaciones de cashflow, gestiona defectos, corre retests y verifica pruebas automatizadas.",
    PERSON,
    130,
    120,
    240,
    205,
)
p.box(
    "int",
    "<b>Entrevistador / Usuario Final</b>"
    + SMALL.format("[Persona · demo web]")
    + "<br><br>Evalúa el prototipo en el navegador sin instalación local; prueba el escenario EUR/USD, defectos y retests en sesión aislada.",
    PERSON,
    130,
    390,
    240,
    205,
)
p.box(
    "ba",
    "<b>Business Analyst / Revisor</b>"
    + SMALL.format("[Persona externa · auditoría]")
    + "<br><br>Consulta el QA Dashboard, revisa PASS/FAIL/INVALID, distribución de severidades, evidencias y exportes CSV (P1).",
    PERSON_EXT,
    130,
    660,
    240,
    200,
)
p.box(
    "sys",
    label(
        "FX Forward QA Workbench",
        "Sistema · Python 3.11 + Streamlit 1.67",
        "Valida condiciones contractuales (BR-01..BR-10), calcula cashflows en Decimal (ROUND_HALF_UP 0.01), "
        "detecta AMOUNT_MISMATCH contra importes simulados, gestiona defectos con historial append-only y presenta QA Dashboard.<br><br>"
        "<b>Prototipo independiente · NO es clon ni integración con Murex MX.3</b>",
    ),
    SYSTEM + "fontSize=11;",
    720,
    330,
    460,
    290,
)
p.box(
    "scc",
    label(
        "Streamlit Community Cloud",
        "Sistema externo · hosting demo US$ 0",
        "Sirve la demo pública (*.streamlit.app) sobre HTTPS desde main con contenedores efímeros y sesiones aisladas (ADR 0006).",
    ),
    EXTERNAL,
    1440,
    140,
    360,
    150,
)
p.box(
    "gh",
    label(
        "GitHub + GitHub Actions",
        "Sistema externo · código y CI/CD",
        "Repositorio público Free, Ruleset en main, 6 checks obligatorios (kiro-specs.yml), Dependabot semanal y Secret Scanning.",
    ),
    EXTERNAL,
    1440,
    405,
    360,
    155,
)
p.box(
    "ghp",
    label(
        "GitHub Pages (*.github.io)",
        "Sistema externo · Fase 4 (P1 opcional)",
        "Landing estática de presentación (sin backend Python) con enlace directo a la demo interactiva en *.streamlit.app.",
    ),
    FUTURE,
    1440,
    670,
    360,
    145,
)
p.e(
    "c1",
    "qa",
    "sys",
    "Registra trades, prueba y retestea<br>[127.0.0.1 · Pytest local]",
    exit=(1, 0.5),
    entry=(0, 0.2),
    pts=[(545, 222), (545, 388)],
    lx=-0.2,
)
p.e(
    "c2",
    "int",
    "sys",
    "Interactúa con la demo online<br>[HTTPS · *.streamlit.app]",
    exit=(1, 0.5),
    entry=(0, 0.5),
)
p.e(
    "c3",
    "ba",
    "sys",
    "Consulta Dashboard, evidencias y CSV (P1)<br>[Navegador local / demo]",
    exit=(1, 0.5),
    entry=(0, 0.8),
    pts=[(545, 760), (545, 562)],
    lx=-0.2,
)
p.e(
    "c4",
    "sys",
    "scc",
    "Publica demo efímera<br>[FXQA_STORAGE_MODE=session_temp]",
    exit=(1, 0.22),
    entry=(0, 0.5),
    pts=[(1310, 394), (1310, 215)],
    lx=0.1,
)
p.e(
    "c5",
    "gh",
    "sys",
    "Versiona specs, ADRs y código<br>[CI 6 checks + deploy main]",
    exit=(0, 0.5),
    entry=(1, 0.52),
)
p.e(
    "c6",
    "ghp",
    "sys",
    "Enlaza a demo (P1)",
    EDGE_FUTURE,
    exit=(0, 0.5),
    entry=(1, 0.82),
    pts=[(1310, 742), (1310, 568)],
    lx=-0.1,
)
p.box(
    "scope",
    "<b>Alcance por fases (MVP · entrega 2026-11-30 13:00 COT)</b><br><br>"
    "<b>Fase 1 (P0)</b> · Dominio FX (BR-01..BR-10), CashflowCalculator en Decimal y JsonRepository atómico<br>"
    "<b>Fase 2 (P0)</b> · ValidationService, ExecutionService, DefectService, deduplicación y retest inmutable<br>"
    "<b>Fase 3 (P0)</b> · Interfaz Streamlit (5 vistas), modo dual (local/session_temp), AppTest y demo en Streamlit Cloud<br>"
    "<b>Fase 4 (P1)</b> · Exportación CSV, landing GitHub Pages, filtros avanzados y métricas adicionales<br>"
    "<b>Fuera (P2)</b> · MTM, curvas, forward points, IRS, opciones, AWS/K8s, FastAPI, React, PostgreSQL, auth, Murex real",
    PANEL,
    130,
    925,
    720,
    205,
)
p.box(
    "rules",
    "<b>Restricciones y principios decididos</b><br><br>"
    "• <b>Precisión</b>: 100 % Decimal (prohibido float); ROUND_HALF_UP 0.01 en importes; forward_rate exacto (ADR 0003)<br>"
    "• <b>Integridad</b>: 0 Trade inválidos en trades.json; historial append-only en executions.json (ADR 0004–0005)<br>"
    "• <b>Calidad</b>: ≥ 80 % cobertura en dominio y servicios; 12 escenarios clave automatizados<br>"
    "• <b>Coste y datos</b>: US$ 0/mes · datos 100 % sintéticos · 0 credenciales · NO conectado a Murex MX.3",
    NOTE,
    880,
    925,
    620,
    205,
)
p.legend(1540, 910, C4_LEGEND[:3] + C4_LEGEND[4:5] + C4_LEGEND[6:8], w=280)

# ======================================================= 2 · Contenedores (C4 nivel 2)
p = d.page(
    "contenedores",
    "Contenedores y modos de ejecución · C4 nivel 2",
    "¿Qué piezas ejecutables existen y cómo funciona el modo dual local vs demo pública?",
    "Mismo código Python/Streamlit y mismo JsonRepository inyectados vía RepositoryProtocol (ADR 0001, 0002, 0004 y 0006)",
    h=1200,
)
p.box(
    "qa",
    "<b>QA Engineer</b>" + SMALL.format("[Local · 127.0.0.1]"),
    PERSON,
    45,
    165,
    200,
    175,
)
p.box(
    "int",
    "<b>Entrevistador / Usuario</b>" + SMALL.format("[Demo web · HTTPS]"),
    PERSON,
    45,
    625,
    200,
    175,
)

p.group(
    "b-loc",
    "Entorno local · estación de trabajo (FXQA_STORAGE_MODE=local)",
    BOUNDARY_LOCAL,
    330,
    110,
    900,
    415,
)
p.box(
    "app-loc",
    label(
        "App Streamlit Local",
        "Proceso · Python 3.11 + Streamlit 1.67",
        "Sirve Dashboard, Trade Registration, Testing Lab, Defect Management y Reports solo en 127.0.0.1.",
    ),
    CONTAINER_BOX,
    365,
    155,
    340,
    165,
)
p.box(
    "fs-loc",
    label(
        "Almacén JSON Local",
        "Archivos · data/*.json",
        "trades.json · executions.json · defects.json<br>Escritura atómica (tempfile + fsync + os.replace) · Decimal str.",
    ),
    DATABASE,
    845,
    155,
    350,
    165,
)
p.box(
    "tst",
    label(
        "Suite Pytest + AppTest",
        "Calidad · Pytest 9.2 + pytest-cov 7.1",
        "Unit (en memoria), Integration (JSON real en tmp_path), UI (AppTest) y Regresión (≥ 80 % cobertura).",
    ),
    CONTAINER_BOX,
    365,
    365,
    340,
    135,
)
p.box(
    "csv",
    label(
        "Exportación CSV",
        "Archivos · reports/*.csv · Fase 4 (P1)",
        "Descarga de evidencias y métricas con saneamiento anti-CSV injection (=, +, -, @).",
    ),
    FUTURE,
    845,
    365,
    350,
    135,
)

p.group(
    "b-dem",
    "Demo pública gratuita · Streamlit Community Cloud (FXQA_STORAGE_MODE=session_temp)",
    BOUNDARY,
    330,
    560,
    900,
    405,
)
p.box(
    "app-dem",
    label(
        "Contenedor Streamlit Cloud",
        "Proceso efímero · *.streamlit.app · US$ 0",
        "Ejecuta el mismo app.py + src/fxqa/ sobre HTTPS. Precarga escenario EUR/USD y ofrece botón «Restablecer datos de demo».",
    ),
    CONTAINER_BOX,
    365,
    655,
    340,
    195,
)
p.box(
    "ses-a",
    label(
        "Sesión A (Entrevistador 1)",
        "Dir temporal · /tmp/fxqa-session-a/",
        "JsonRepository aislado vía st.session_state · tope 500 registros · borrado al caducar/sleep.",
    ),
    DATABASE,
    845,
    600,
    350,
    145,
)
p.box(
    "ses-b",
    label(
        "Sesión B (Entrevistador 2)",
        "Dir temporal · /tmp/fxqa-session-b/",
        "Aislamiento total: nunca ve ni sobrescribe operaciones ni defectos de la Sesión A.",
    ),
    DATABASE,
    845,
    785,
    350,
    145,
)

p.box(
    "gh",
    label(
        "GitHub (Repo público)",
        "Rama main · Ruleset activo",
        "Aloja código, specs, ADRs y diagramas; dispara CI y despliegue continuo de la demo.",
    ),
    EXTERNAL,
    1360,
    165,
    270,
    150,
)
p.box(
    "gha",
    label(
        "GitHub Actions",
        "CI · kiro-specs.yml",
        "6 checks obligatorios: spec-lint, architecture, traceability, pr-title, secrets y python-quality.",
    ),
    EXTERNAL,
    1360,
    365,
    270,
    150,
)
p.box(
    "ghp",
    label(
        "GitHub Pages",
        "Estático · *.github.io · P1",
        "Portada opcional (sin Python) que redirige a la demo *.streamlit.app.",
    ),
    FUTURE,
    1360,
    685,
    270,
    135,
)

p.e("k1", "qa", "app-loc", "Usa<br>[http://127.0.0.1]", exit=(1, 0.45), entry=(0, 0.5))
p.e("k2", "int", "app-dem", "Prueba demo<br>[HTTPS]", exit=(1, 0.55), entry=(0, 0.35))
p.e(
    "k3",
    "app-loc",
    "fs-loc",
    "Lee / escribe<br>[os.replace]",
    exit=(1, 0.5),
    entry=(0, 0.5),
)
p.e(
    "k4",
    "app-loc",
    "csv",
    "Exporta (P1)",
    EDGE_FUTURE,
    exit=(0.8, 1),
    entry=(0, 0.5),
    pts=[(637, 345), (780, 345), (780, 432)],
    lx=-0.2,
)
p.e(
    "k5",
    "tst",
    "app-loc",
    "Verifica dominio,<br>servicios y AppTest",
    EDGE_DASH,
    exit=(0.35, 0),
    entry=(0.35, 1),
)
p.e(
    "k6",
    "app-dem",
    "ses-a",
    "Sesión 1<br>[atómico]",
    exit=(1, 0.25),
    entry=(0, 0.5),
    pts=[(775, 704), (775, 672)],
)
p.e(
    "k7",
    "app-dem",
    "ses-b",
    "Sesión 2<br>[atómico]",
    exit=(1, 0.75),
    entry=(0, 0.5),
    pts=[(775, 801), (775, 857)],
)
p.e("k8", "gh", "gha", "Dispara PR/push", exit=(0.5, 1), entry=(0.5, 0))
p.e(
    "k9",
    "gh",
    "app-dem",
    "Deploy continuo desde main",
    exit=(0, 0.78),
    entry=(0.5, 0),
    pts=[(1295, 282), (1295, 542), (535, 542)],
    lx=-0.15,
)
p.e(
    "k10",
    "ghp",
    "app-dem",
    "Enlaza (P1)",
    EDGE_FUTURE,
    exit=(0, 0.5),
    entry=(0.5, 1),
    pts=[(1275, 752), (1275, 955), (535, 955)],
    lx=-0.35,
)

p.box(
    "note",
    "<b>Claves de lectura (ADR 0002, ADR 0006 y ADR 0007)</b><br>"
    "• <b>Un solo repositorio concreto</b>: JsonRepository implementa RepositoryProtocol (domain/ports.py) y sirve ambos modos cambiando únicamente el Path inyectado por el composition root.<br>"
    "• <b>Sin base de datos ni backend separado</b>: cero FastAPI, PostgreSQL o Redis en el MVP; las pruebas de integración validan JSON real en tmp_path sin tocar data/ del usuario.<br>"
    "• <b>Aislamiento de entrevistadores</b>: session_temp es el modo por defecto (fail-safe); cada visita en *.streamlit.app obtiene su propio /tmp/fxqa-session-&lt;id&gt;/ con EUR/USD precargado.",
    NOTE,
    330,
    995,
    1300,
    130,
)
p.legend(
    1665,
    130,
    [
        C4_LEGEND[0],
        C4_LEGEND[1],
        (DATABASE, "Almacén JSON", "box"),
        C4_LEGEND[2],
        C4_LEGEND[4],
        C4_LEGEND[5],
        C4_LEGEND[6],
        C4_LEGEND[7],
    ],
    w=225,
)

# ======================================================= 3 · Red y despliegue
p = d.page(
    "red-y-despliegue",
    "Despliegue, entornos y límites de confianza",
    "¿Dónde corre cada entorno, qué límites de confianza existen y qué riesgos se aceptan?",
    "Entorno local (127.0.0.1) · GitHub (Free público) · Streamlit Community Cloud (HTTPS efímero US$ 0) · ADR 0001 y ADR 0006",
    h=1240,
)
p.group(
    "z-loc",
    "Zona 1 · Estación local (Ubuntu / .venv)",
    BOUNDARY_LOCAL,
    40,
    110,
    440,
    680,
)
p.box(
    "l-nav",
    label(
        "Navegador local",
        "Cliente · loopback",
        "Accede solo a http://127.0.0.1:8501 (sin exposición LAN).",
    ),
    CONTAINER_BOX,
    75,
    160,
    370,
    110,
)
p.box(
    "l-app",
    label(
        "Streamlit + src/fxqa/",
        "Proceso · Python 3.11.9",
        "FXQA_STORAGE_MODE=local · sin salida a internet ni APIs bancarias.",
    ),
    SYSTEM,
    75,
    325,
    370,
    130,
)
p.box(
    "l-fs",
    label(
        "data/*.json",
        "Disco local · persistente",
        "trades.json · executions.json · defects.json · RPO = 0 en guardado individual (os.replace).",
    ),
    DATABASE,
    75,
    515,
    370,
    130,
)
p.box(
    "l-sec",
    "<b>Protecciones locales</b>: .cursorignore · .gitignore · pre-commit (gitleaks, ruff, mypy, no-commit-to-branch main).",
    PANEL,
    75,
    675,
    370,
    88,
)

p.group(
    "z-gh", "Zona 2 · GitHub (Repo público Free · US$ 0)", BOUNDARY, 535, 110, 415, 680
)
p.box(
    "g-rep",
    label(
        "Repositorio FX_Forward_QAWorkbench",
        "Rama main protegida",
        "Ruleset main.json: PR obligatorio, squash merge, historial lineal, sin force-push ni borrado.",
    ),
    EXTERNAL,
    565,
    160,
    355,
    130,
)
p.box(
    "g-ci",
    label(
        "GitHub Actions (kiro-specs.yml)",
        "6 jobs · SHA-40 · contents: read",
        "spec-lint · architecture · traceability · pr-title · secrets (gitleaks) · python-quality (ruff, mypy, pytest).",
    ),
    CONTAINER_BOX,
    565,
    335,
    355,
    145,
)
p.box(
    "g-sec",
    label(
        "Seguridad continua GitHub",
        "Incluido en repo público",
        "Secret Scanning nativo + Dependabot semanal agrupado (github-actions y pip).",
    ),
    PANEL,
    565,
    520,
    355,
    105,
)
p.box(
    "g-pg",
    label(
        "GitHub Pages (*.github.io)",
        "Solo estático · Fase 4 (P1)",
        "No ejecuta Python; portada opcional con botón hacia *.streamlit.app.",
    ),
    FUTURE,
    565,
    655,
    355,
    105,
)

p.group(
    "z-cld",
    "Zona 3 · Streamlit Community Cloud (Borde público HTTPS)",
    TRUST_BOUNDARY,
    1030,
    110,
    460,
    680,
)
p.box(
    "c-tls",
    label(
        "Borde HTTPS *.streamlit.app",
        "TLS gestionado · sin auth (R-5)",
        "Acceso abierto a entrevistadores; banner permanente «Demo sintética · sin Murex MX.3».",
    ),
    CONTAINER_BOX,
    1058,
    160,
    404,
    120,
)
p.box(
    "c-ctr",
    label(
        "Contenedor efímero Python 3.11",
        "FXQA_STORAGE_MODE=session_temp",
        "Código de main (solo lectura) · 0 secretos · auto-sleep tras ~12 h sin visitas · tope 500 registros/sesión.",
    ),
    SYSTEM,
    1058,
    325,
    404,
    145,
)
p.box(
    "c-sa",
    label(
        "Sesión A (/tmp/fxqa-session-a)",
        "Efímero · aislado",
        "Fixture EUR/USD precargado + botón Reset.",
    ),
    DATABASE,
    1058,
    525,
    192,
    130,
)
p.box(
    "c-sb",
    label(
        "Sesión B (/tmp/fxqa-session-b)",
        "Efímero · aislado",
        "Sin estado compartido con Sesión A.",
    ),
    DATABASE,
    1270,
    525,
    192,
    130,
)
p.box(
    "c-rb",
    "<b>Despliegue y rollback</b>: sincronización automática con main; rollback inmediato vía <b>git revert</b> en main.",
    PANEL,
    1058,
    680,
    404,
    82,
)

p.e("d1", "l-nav", "l-app", "127.0.0.1:8501", exit=(0.5, 1), entry=(0.5, 0))
p.e("d2", "l-app", "l-fs", "os.replace()", exit=(0.5, 1), entry=(0.5, 0))
p.e("d3", "g-rep", "g-ci", "PR / push", exit=(0.5, 1), entry=(0.5, 0))
p.e(
    "d4",
    "g-rep",
    "c-ctr",
    "Deploy<br>main",
    exit=(1, 0.5),
    entry=(0, 0.25),
    pts=[(975, 225), (975, 361)],
    lx=0.15,
)
p.e("d5", "c-tls", "c-ctr", "HTTPS", exit=(0.5, 1), entry=(0.5, 0))
p.e("d6", "c-ctr", "c-sa", "", exit=(0.25, 1), entry=(0.5, 0))
p.e("d7", "c-ctr", "c-sb", "", exit=(0.75, 1), entry=(0.5, 0))
p.e(
    "d8",
    "g-pg",
    "c-tls",
    "Enlace<br>(P1)",
    EDGE_FUTURE,
    exit=(1, 0.5),
    entry=(0, 0.5),
    pts=[(1008, 707), (1008, 220)],
    lx=-0.55,
)

p.box(
    "pol",
    "<b>Políticas de seguridad y límites</b><br><br>"
    "• <b>0 datos reales / 0 PII / 0 secretos</b> en Git, logs, JSON y contenedor.<br><br>"
    "• <b>Validación en borde</b>: captura textual (st.text_input → Decimal), trade_id ≤ 64 chars, descripción ≤ 500, Decimal.is_finite().<br><br>"
    "• <b>Anti-abuso en demo</b>: tope de 500 registros por sesión y neutralización de CSV injection (=, +, -, @).<br><br>"
    "• <b>Sin nube IaaS productiva</b>: sin AWS, GCP, Azure, Kubernetes ni bases de datos gestionadas en el MVP.",
    PANEL,
    1525,
    110,
    360,
    330,
)
p.box(
    "rsk",
    "<b>Riesgos aceptados (nivel Medio · tech.md)</b><br><br>"
    "• <b>R-1</b>: JSON sin ACID multi-archivo ni concurrencia compartida; disco efímero en demo.<br><br>"
    "• <b>R-2</b>: Sin cifrado de aplicación en reposo sobre datos sintéticos.<br><br>"
    "• <b>R-3</b>: Sin HA multi-zona ni backups remotos; auto-sleep en plan gratuito.<br><br>"
    "• <b>R-4</b>: Sin monitoreo externo 24/7 ni alertas push.<br><br>"
    "• <b>R-5</b>: Demo pública sin autenticación (aislada por sesión).",
    NOTE,
    1525,
    465,
    360,
    325,
)
p.table(
    "envtbl",
    40,
    830,
    [150, 310, 250, 440, 300],
    [
        "Entorno",
        "Dónde corre",
        "FXQA_STORAGE_MODE",
        "Persistencia y aislamiento",
        "Exposición y coste",
    ],
    [
        [
            "<b>local</b>",
            "Estación del desarrollador (.venv Python 3.11.9)",
            "local (explícito)",
            "Persistente en data/*.json (atómico os.replace); sin botón Reset (resettable_repo=None)",
            "Solo 127.0.0.1 · US$ 0/mes",
        ],
        [
            "<b>demo</b>",
            "Streamlit Community Cloud (*.streamlit.app desde main)",
            "session_temp (por defecto)",
            "Efímero en /tmp/fxqa-session-&lt;id&gt;/ aislado por st.session_state; EUR/USD + Reset",
            "HTTPS público sin login (R-5) · US$ 0/mes",
        ],
        [
            "<b>test</b>",
            "Local (Pytest) y GitHub Actions (ubuntu-latest)",
            "tmp_path inyectado",
            "Directorio efímero aislado por caso de prueba; nunca toca data/",
            "Sin exposición de red · US$ 0/mes",
        ],
    ],
    row_h=66,
)
p.legend(
    1525,
    830,
    [
        (BOUNDARY_LOCAL, "Entorno local", "box"),
        (BOUNDARY, "Plataforma GitHub", "box"),
        (TRUST_BOUNDARY, "Límite público HTTPS", "box"),
        (FUTURE, "Opcional Fase 4 (P1)", "box"),
        (EDGE_STRAIGHT, "Flujo / despliegue", "line"),
    ],
    w=360,
)

# ======================================================= 4 · Componentes (C4 nivel 3)
p = d.page(
    "componentes",
    "Componentes y regla de dependencias · C4 nivel 3",
    "¿Cómo se organiza por dentro el código y qué imports están permitidos o prohibidos?",
    "Arquitectura modular por capas con dominio 100 % puro (stdlib) e inversión de dependencias vía domain/ports.py · ADR 0002 y ADR 0003",
    h=1200,
)
p.group(
    "b-app",
    "Aplicación FX Forward QA Workbench · src/fxqa/ + app.py (ADR 0002)",
    BOUNDARY,
    30,
    110,
    1210,
    1020,
)
p.box(
    "root",
    "<b>app.py · Composition Root</b> · lee <b>FXQA_STORAGE_MODE</b> (session_temp por defecto | local), <b>FXQA_DATA_DIR</b> y <b>FXQA_DEFAULT_TOLERANCE</b> · "
    "único importador de <b>JsonRepository</b>, inyecta los 3 servicios, monta Sidebar (Reset/Seed) y Error Boundary global.",
    SYSTEM + "fontSize=10;align=left;spacingLeft=10;",
    60,
    145,
    1150,
    60,
)
p.group(
    "l-ui",
    "Presentation Layer · src/fxqa/ui/ (runtime · presenters · guide · views — sin reglas financieras ni fxqa.repositories)",
    BAND + "fillColor=#FDF2E3;strokeColor=#E0A040;fontColor=#8A5A00;",
    60,
    228,
    795,
    185,
)
p.box(
    "u-dash",
    "<b>Dashboard</b><br>Métricas en vivo: total_trades · PASS/FAIL/INVALID<br>pass_rate = pass/(pass+fail)×100 · severidades",
    COMPONENT,
    80,
    260,
    368,
    66,
)
p.box(
    "u-reg",
    "<b>Trade Registration</b><br>Captura textual (st.text_input → Decimal, 0 float)<br>Errores accionables · conserva valores en INVALID",
    COMPONENT,
    467,
    260,
    368,
    66,
)
p.box(
    "u-lab",
    "<b>Testing Lab</b><br>Ejecución contra importe simulado y tolerancia<br>Evidencia PASS/FAIL/INVALID + Retest",
    COMPONENT,
    80,
    336,
    368,
    64,
)
p.box(
    "u-def",
    "<b>Defect Management &amp; Reports</b><br>OPEN → IN_PROGRESS → RESOLVED · edición sev/prio<br>Filtros + evidencia completa · CSV (P1)",
    COMPONENT,
    467,
    336,
    368,
    64,
)

p.group(
    "l-svc",
    "Application Layer · src/fxqa/services/ (orquestación de casos de uso)",
    BAND + "fillColor=#E8F1FB;strokeColor=#3C7FC0;fontColor=#1B4F8A;",
    60,
    438,
    795,
    190,
)
p.box(
    "s-val",
    "<b>validation_service.py · ValidationService</b><br>Orquesta registro FX Forward, verifica unicidad de trade_id vía puerto y rechaza sin persistir si falla BR-01..BR-07.",
    COMPONENT,
    80,
    470,
    244,
    140,
)
p.box(
    "s-exe",
    "<b>execution_service.py · ExecutionService</b><br>Ejecuta validaciones (BR-08..BR-10, raw_input ≤ 500), persiste append-only, coordina DefectService, calcula DashboardMetrics y seed/reset EUR/USD.",
    COMPONENT,
    336,
    470,
    244,
    140,
)
p.box(
    "s-def",
    "<b>defect_service.py · DefectService</b><br>Deduplica activos por (trade_id, rule_code), vincula retest PASS (link_pass_retest), edita notas ≤ 500 y cierra fail-closed OPEN→IN_PROGRESS→RESOLVED.",
    COMPONENT,
    592,
    470,
    243,
    140,
)

p.group(
    "l-dom",
    "Domain Layer · src/fxqa/domain/ (100 % biblioteca estándar Python · sin Streamlit ni I/O)",
    BAND + "fillColor=#EAF6EC;strokeColor=#3C9A50;fontColor=#1E5E2E;",
    60,
    654,
    795,
    250,
)
p.box(
    "d-mod",
    "<b>models.py</b><br>FXForwardTrade (inmutable) · CashflowResult<br>ValidationExecution (snapshot + nulables INVALID)<br>QADefect (execution_ids) · Enums (Side, Status, Severity)",
    COMPONENT,
    80,
    686,
    368,
    96,
)
p.box(
    "d-rul",
    "<b>rules.py</b><br>BR-01..BR-07 (contrato) · BR-08..BR-10 (comparación)<br>PASS (diff ≤ tol) · FAIL (AMOUNT_MISMATCH) · INVALID<br>Tabla determinista de severidad y prioridad",
    COMPONENT,
    467,
    686,
    368,
    96,
)
p.box(
    "d-cf",
    "<b>cashflow.py · CashflowCalculator</b><br>Expected Quote = Base Notional × Forward Rate<br>Decimal ROUND_HALF_UP 0.01 · forward_rate exacto<br>Patas BUY_BASE / SELL_BASE · 5 divisas 2 dec",
    COMPONENT,
    80,
    794,
    368,
    94,
)
p.box(
    "d-prt",
    "<b>ports.py · FXQARepository + ResettableRepository</b><br>Protocolos segregados (Trade · Execution · Defect · Reset)<br>typing.Protocol sin disco, JSON ni frameworks",
    COMPONENT,
    467,
    794,
    368,
    94,
)

p.group(
    "l-inf",
    "Infrastructure Layer · src/fxqa/repositories/",
    BAND + "fillColor=#F3EAF8;strokeColor=#8E44AD;fontColor=#5B2C6F;",
    900,
    228,
    310,
    676,
)
for i, (cid, text) in enumerate(
    [
        (
            "i-rep",
            "<b>json_repository.py · JsonRepository</b><br>Implementa RepositoryProtocol sobre Path inyectado; guarda validate_trade() en save_trade() y upsert en save_defect().",
        ),
        (
            "i-ato",
            "<b>Escritura atómica (ADR 0004)</b><br>Serializa a NamedTemporaryFile en el mismo FS → flush() + os.fsync() → os.replace() atómico.",
        ),
        (
            "i-ser",
            '<b>Serialización exacta (ADR 0005)</b><br>Decimal ↔ str exacto ("110000.00", "1.1000") · date ISO · timestamps UTC ISO 8601 · IDs EXE-/DEF-.',
        ),
        (
            "i-err",
            "<b>Resiliencia e integridad</b><br>Inicializa [] si el archivo falta; lanza RepositoryCorruptionError sin destruir archivos dañados; tope 500 registros.",
        ),
    ]
):
    p.box(cid, text, COMPONENT, 920, 265 + i * 155, 270, 132)

p.box(
    "forbid",
    "<b>✕ Dependencias prohibidas (error de diseño · structure.md)</b>: "
    "domain → services / repositories / streamlit / I/O · services → streamlit / JsonRepository concreto · "
    "presentation → lógica financiera / lectura directa de data/*.json · <b>prohibido float en cálculos monetarios (ADR 0003)</b>.",
    WARN,
    60,
    935,
    1150,
    70,
)
p.text(
    "dip-note",
    "Inversión de dependencias (DIP): services depende únicamente de domain (models, rules y ports.py); JsonRepository implementa RepositoryProtocol y valida BR-01..BR-07 vía domain.rules.",
    60,
    1020,
    1150,
    28,
    TEXT + "fontColor=#5A6B7B;",
)

p.e("c-u-s", "l-ui", "l-svc", "casos de uso / DTOs", exit=(0.3, 1), entry=(0.3, 0))
p.e("c-s-d", "l-svc", "l-dom", "depende solo de domain", exit=(0.3, 1), entry=(0.3, 0))
p.e(
    "c-i-p",
    "l-inf",
    "d-prt",
    "implementa<br>RepositoryProtocol",
    exit=(0, 0.87),
    entry=(1, 0.5),
)
p.e(
    "c-i-m",
    "l-inf",
    "l-dom",
    "usa models y<br>domain.rules",
    EDGE_DASH,
    exit=(0, 0.68),
    entry=(1, 0.2),
)
p.e("c-r-i", "root", "l-inf", "inyecta", EDGE_DASH, exit=(0.91, 1), entry=(0.5, 0))
p.e("c-bad", "l-ui", "l-inf", "", EDGE_BAD, exit=(1, 0.3), entry=(0, 0.08))

p.group(
    "b-sto",
    "Persistencia JSON (data/ en local · /tmp en demo)",
    BOUNDARY_LOCAL,
    1280,
    110,
    610,
    240,
)
p.box(
    "f-tr",
    "<b>trades.json</b><br>Inmutable · 0 inválidos",
    DATABASE + "fontSize=10;",
    1310,
    165,
    170,
    145,
)
p.box(
    "f-ex",
    "<b>executions.json</b><br>Append-only · EXE-*",
    DATABASE + "fontSize=10;",
    1500,
    165,
    170,
    145,
)
p.box(
    "f-df",
    "<b>defects.json</b><br>DEF-* · execution_ids",
    DATABASE + "fontSize=10;",
    1690,
    165,
    170,
    145,
)
p.e(
    "c-i-f",
    "l-inf",
    "b-sto",
    "tempfile +<br>os.replace",
    exit=(1, 0.15),
    entry=(0, 0.65),
    pts=[(1250, 330), (1250, 266)],
)

p.box(
    "t-box",
    "<b>Testing Layer (tests/) y estándares de calidad</b><br><br>"
    "• <b>tests/unit/</b>: reglas BR-01..BR-10, CashflowCalculator, redondeo, bordes NaN/Infinity y servicios con repositorios en memoria.<br><br>"
    "• <b>tests/integration/</b>: servicios + JsonRepository real sobre tmp_path (atomicidad, corrupción, retest sin sobrescritura, deduplicación).<br><br>"
    "• <b>tests/ui/</b>: flujos E2E sobre app.py usando Streamlit AppTest.<br><br>"
    "• <b>Cobertura y trazabilidad</b>: ≥ 80 % en domain, services y ui (pytest-cov) · 12 escenarios parametrizados · @pytest.mark.req → docs/traceability.md · ruff + mypy.",
    PANEL,
    1280,
    385,
    610,
    395,
)
p.legend(
    1280,
    815,
    [
        (COMPONENT, "Módulo / componente", "box"),
        (DATABASE, "Archivo JSON atómico", "box"),
        (BOUNDARY, "Límite de aplicación / almacenamiento", "box"),
        (EDGE_STRAIGHT, "Dependencia permitida", "line"),
        (plain(EDGE_DASH), "Inyección / implementación DIP", "line"),
        (plain(EDGE_BAD), "Dependencia prohibida", "line"),
    ],
    w=360,
)

# ======================================================= 5 · Secuencia: validación y retest
p = d.page(
    "secuencia-validacion-y-retest",
    "Secuencia · Registro, validación de cashflow, defecto y retest",
    "¿En qué orden ocurren los flujos críticos y cómo se garantiza el historial inmutable?",
    "Escenario de referencia EUR/USD 100000.00 @ 1.1000 (esperado 110000.00 vs 111000.00 → FAIL / AMOUNT_MISMATCH → Retest PASS) · ADR 0003–0005",
    h=1740,
)
p.sequence(
    [
        ("qa", "QA Analyst", "p"),
        ("ui", "app.py (UI)", ""),
        ("val", "ValidationSvc", ""),
        ("exe", "ExecutionSvc", ""),
        ("dom", "Domain (BR/FX)", ""),
        ("def", "DefectSvc", ""),
        ("rep", "JsonRepository", ""),
    ],
    [
        ("frame", "Flujo 1 · Registro FX Forward (BR-01..BR-07)", "qa", "rep", 310),
        ("m", "qa", "ui", "ingresa EUR/USD 100000.00 @ 1.1000 BUY_BASE (texto)"),
        ("m", "ui", "val", "register_trade(raw_input) [Decimal sin float]"),
        ("m", "val", "rep", "exists_trade_id(trade_id)"),
        ("m", "val", "dom", "validate_trade(BR-01..BR-07)"),
        ("frame", "alt [regla contractual falla]", "val", "rep", 220),
        ("r", "dom", "val", "INVALID + código y explicación"),
        ("r", "val", "ui", "rechaza sin persistir en trades.json (0 Trade inválidos)"),
        ("sep",),
        (
            "m",
            "val",
            "rep",
            "save_trade(trade) [guarda validate_trade + fsync + os.replace]",
        ),
        ("r", "rep", "val", "OK (Trade inmutable persistido)"),
        ("r", "val", "ui", "operación registrada"),
        ("end",),
        ("end",),
        ("gap", 12),
        (
            "frame",
            "Flujo 2 · Validación de cashflow y apertura de defecto (110000.00 vs 111000.00)",
            "qa",
            "rep",
            480,
        ),
        ("m", "qa", "ui", "ejecuta Testing Lab (generated=111000.00, tol=0.01)"),
        ("m", "ui", "exe", "run_validation(trade_id, generated, tol)"),
        ("m", "exe", "rep", "get_trade(trade_id)"),
        (
            "frame",
            "alt [trade inexistente o falla BR-08 / BR-09 / parseo]",
            "exe",
            "rep",
            310,
        ),
        ("m", "exe", "dom", "parse_decimal_input + evaluate (BR-08/BR-09)"),
        ("r", "dom", "exe", "TradeNotFoundError (sin escribir) o INVALID"),
        (
            "self",
            "exe",
            "Si el Trade existe: persiste INVALID (nulables, raw_input ≤ 500) sin crear defecto",
            36,
        ),
        ("sep",),
        ("m", "exe", "dom", "calculate_cashflow + evaluate(BR-08..BR-10) [Decimal]"),
        (
            "r",
            "dom",
            "exe",
            "expected=110000.00 · diff=1000.00 → FAIL (AMOUNT_MISMATCH)",
        ),
        (
            "m",
            "exe",
            "rep",
            "append_execution(EXE-0001 + snapshot) [inmutable, atómico]",
        ),
        ("m", "exe", "def", "record_failed_execution(EXE-0001)"),
        ("m", "def", "rep", "list_defects(trade_id) [busca activo OPEN/IN_PROGRESS]"),
        ("frame", "alt [ya existe activo vs nuevo defecto]", "def", "rep", 280),
        (
            "m",
            "def",
            "rep",
            "append execution_id a defect.execution_ids (sin duplicar)",
        ),
        ("sep",),
        ("m", "def", "rep", "save_defect(DEF-0001, OPEN, CRITICAL, priority=HIGH)"),
        ("end",),
        ("r", "exe", "ui", "muestra FAIL / AMOUNT_MISMATCH + evidencia + DEF-0001"),
        ("end",),
        ("end",),
        ("gap", 12),
        (
            "frame",
            "Flujo 3 · Investigación, Retest y cierre sin sobrescribir historial",
            "qa",
            "rep",
            420,
        ),
        ("m", "qa", "ui", "toma defecto en revisión (OPEN → IN_PROGRESS)"),
        ("m", "ui", "def", "transition_status(DEF-0001, IN_PROGRESS) → save_defect"),
        ("m", "qa", "ui", "corrige importe simulado (110000.00) y ejecuta Retest"),
        ("m", "ui", "exe", "run_validation(trade_id, 110000.00, 0.01)"),
        ("m", "exe", "dom", "evaluate(BR-08..BR-10) → diff=0.00 → PASS (BR-10)"),
        (
            "m",
            "exe",
            "rep",
            "append_execution(EXE-0002) + link_pass_retest [conserva EXE-0001]",
        ),
        ("m", "qa", "ui", "cierra defecto (IN_PROGRESS → RESOLVED con EXE-0002 PASS)"),
        ("m", "ui", "def", "transition_status(RESOLVED) [fail-closed] + save_defect"),
        ("r", "def", "ui", "DEF-0001 RESOLVED · execution_ids=[EXE-0001, EXE-0002]"),
        ("end",),
    ],
    x0=105,
    gap=215,
    top=105,
)
p.box(
    "notes",
    "<b>Invariantes del flujo (ADR 0003–0005)</b><br><br>"
    "• <b>0 Trade inválidos</b>: ningún fallo BR-01..BR-07 se guarda en trades.json.<br><br>"
    "• <b>Historial append-only</b>: un Retest siempre crea un nuevo EXE-NNNN sin modificar ejecuciones previas.<br><br>"
    "• <b>Deduplicación</b>: máximo 1 defecto abierto (OPEN o IN_PROGRESS) por tupla (trade_id, rule_code).<br><br>"
    "• <b>Cierre estricto</b>: pasar a RESOLVED exige al menos un retest PASS posterior al fallo original.<br><br>"
    "• <b>Reincidencia</b>: un nuevo FAIL tras RESOLVED abre un defecto nuevo (DEF-0002) sin reabrir el cerrado.<br><br>"
    "• <b>Atomicidad</b>: cada JSON usa tempfile + fsync + os.replace() (riesgo multi-archivo documentado en R-1).",
    NOTE,
    1585,
    110,
    305,
    540,
)

# ======================================================= 6 · Modelo conceptual
p = d.page(
    "modelo-conceptual",
    "Modelo conceptual de datos y reglas financieras",
    "¿Qué entidades persiste el sistema y qué invariantes garantizan la trazabilidad?",
    "Entidades del dominio (Decimal exacto, snapshot en Execution, execution_ids en Defect) · product.md y ADR 0003–0005",
    h=1240,
)
geo = {
    "trade": p.entity(
        "trade",
        "FXForwardTrade",
        "data/trades.json · inmutable",
        [
            "<b>trade_id</b>: PK único ≤ 64 chars (BR-01)",
            "base_currency ≠ quote_currency (BR-02)",
            "catálogo 5 divisas 2 dec: EUR, USD, GBP, CHF, CAD (BR-03)",
            "base_notional: Decimal &gt; 0 (BR-04)",
            "forward_rate: Decimal &gt; 0 exacto sin truncar (BR-05)",
            "trade_date &lt; settlement_date (BR-06)",
            "side: BUY_BASE | SELL_BASE (BR-07)",
        ],
        "0 Trade inválidos persistidos; inmutable tras el registro.",
        70,
        140,
        430,
    ),
    "cf": p.entity(
        "cf",
        "CashflowResult",
        "calculado en memoria (CashflowCalculator)",
        [
            "expected_quote_amount: Base Notional × Forward Rate",
            'redondeo ROUND_HALF_UP a Decimal("0.01")',
            "receive_currency / receive_amount",
            "pay_currency / pay_amount",
        ],
        "BUY_BASE recibe base y paga quote; SELL_BASE invierte patas.",
        610,
        140,
        420,
    ),
    "dash": p.entity(
        "dash",
        "DashboardMetrics",
        "agregación en vivo (QA Dashboard)",
        [
            "total_trades · open_defects",
            "pass_count · fail_count · invalid_count",
            "pass_rate = pass / (pass + fail) × 100 (0.00 % si den=0)",
            "severity_distribution (CRITICAL/HIGH/MEDIUM/LOW)",
        ],
        "Calculado desde repositorios sin duplicar estado.",
        1140,
        140,
        410,
    ),
    "exec": p.entity(
        "exec",
        "ValidationExecution",
        "data/executions.json · append-only",
        [
            "<b>execution_id</b>: PK inmutable (EXE-0001…)",
            "trade_id: FK → FXForwardTrade",
            "snapshot: base/quote/side/notional/forward_rate",
            "expected_quote_amount (Decimal str exacto)",
            "system_generated_quote_amount (nullable si INVALID)",
            "tolerance (BR-09, nullable) · difference (BR-10, nullable)",
            "raw_input (opcional si falla parseo en Testing Lab)",
            "status: PASS | FAIL | INVALID · rule_code · explanation",
            "executed_at: timestamp UTC ISO 8601",
        ],
        "Inmutable: los retests añaden nuevas filas sin sobrescribir.",
        50,
        545,
        460,
    ),
    "def": p.entity(
        "def",
        "QADefect",
        "data/defects.json · trazabilidad completa",
        [
            "<b>defect_id</b>: PK único (DEF-0001…)",
            "trade_id: FK → FXForwardTrade · rule_code",
            "unicidad abierta por (trade_id, rule_code)",
            "initial_execution_id · latest_execution_id",
            "execution_ids: lista append-only de ejecuciones",
            "expected_amount · actual_amount · @property difference (0.01)",
            "severity (CRITICAL..LOW) · priority (HIGH..LOW) · description ≤ 500",
            "status: OPEN → IN_PROGRESS → RESOLVED · created_at / updated_at UTC",
        ],
        "Cierre exige retest PASS posterior; nuevo FAIL crea nuevo Defect.",
        680,
        545,
        460,
    ),
}


def body_rel(cid: str, abs_y: float) -> float:
    _, y, _, h = geo[cid]
    return round((abs_y - y - 40) / (h - 40), 3)


tx, ty, tw, th = geo["trade"]
p.e(
    "m1",
    "trade",
    "cf",
    "calcula",
    ASSOC,
    exit=(1, body_rel("trade", 250)),
    entry=(0, body_rel("cf", 250)),
)
p.text("m1a", "1", tx + tw + 6, 232, 20, 16)
p.text("m1b", "1", geo["cf"][0] - 22, 232, 20, 16)

p.e("m2", "trade", "exec-h", "", ASSOC, exit=(0.5, 1), entry=(0.51, 0))
p.text("m2a", "1", tx + tw / 2 + 8, ty + th + 4, 20, 16)
p.text("m2b", "0..*", tx + tw / 2 + 8, 524, 30, 16)

ex, ey, ew, eh = geo["exec"]
p.e(
    "m3",
    "exec",
    "def",
    "origina /<br>retestea",
    ASSOC,
    exit=(1, body_rel("exec", 700)),
    entry=(0, body_rel("def", 700)),
)
p.text("m3a", "1..*", ex + ew + 6, 672, 32, 16)
p.text("m3b", "0..*", geo["def"][0] - 34, 672, 32, 16)

p.e(
    "m4",
    "trade",
    "def-h",
    "",
    ASSOC,
    exit=(0.82, 1),
    entry=(0.25, 0),
    pts=[(tx + tw * 0.82, 480), (680 + 460 * 0.25, 480)],
)
p.text("m4a", "1", tx + tw * 0.82 + 8, ty + th + 4, 20, 16)
p.text("m4b", "0..*", 680 + 460 * 0.25 + 8, 524, 30, 16)

p.e(
    "m5",
    "dash",
    "exec-h",
    "agrega",
    EDGE_DASH,
    exit=(0.2, 1),
    entry=(0.82, 0),
    pts=[(1222, 455), (427, 455)],
    lx=0.35,
)
p.e(
    "m6",
    "dash",
    "def-h",
    "resume abiertos",
    EDGE_DASH,
    exit=(0.5, 1),
    entry=(0.82, 0),
    pts=[(1345, 495), (1057, 495)],
    lx=-0.1,
)

p.box(
    "sev",
    "<b>Regla determinista de severidad y prioridad (ADR 0005)</b><br><br>"
    "• <b>CRITICAL</b>: desviación ≥ 5 % o ≥ 1000.00 en quote_currency (p. ej. escenario EUR/USD diff = 1000.00) → priority <b>HIGH</b><br><br>"
    "• <b>HIGH</b>: desviación ≥ 1 % o ≥ 500.00 en quote_currency → priority <b>HIGH</b><br><br>"
    "• <b>MEDIUM</b>: desviación ≥ 0.1 % → priority <b>MEDIUM</b><br><br>"
    "• <b>LOW</b>: desviación &lt; 0.1 % (y &gt; tolerancia) → priority <b>LOW</b><br><br>"
    "<i>Ambas son editables por el analista en Defect Management.</i>",
    NOTE,
    1200,
    545,
    670,
    275,
)
p.box(
    "fmt",
    "<b>Serialización JSON (ADR 0003 y ADR 0004)</b><br><br>"
    '• Todos los <b>Decimal</b> se almacenan como <b>str</b> exacto ("100000.00", "1.1000", "0.01").<br>'
    "• Archivo ausente → inicializa <b>[]</b> · JSON corrupto → <b>RepositoryCorruptionError</b> sin sobrescribir.",
    PANEL,
    1200,
    845,
    670,
    120,
)
p.legend(
    1200,
    990,
    [
        (ENTITY_HEAD, "Entidad / proyección", "box"),
        (ASSOC, "Asociación con multiplicidad", "line"),
        (plain(EDGE_DASH), "Consulta / agregación", "line"),
    ],
    w=320,
)

# ======================================================= 7 · Flujo de datos y STRIDE
p = d.page(
    "flujo-de-datos",
    "Flujo de datos, límites de confianza y STRIDE",
    "¿Por dónde viajan los datos sintéticos y qué controles protegen la demo pública y el entorno local?",
    "DFD con límites de confianza y análisis STRIDE adaptado al perfil sin PII y demo pública sin login (R-1..R-5, ADR 0003–0006)",
    h=1320,
)
p.box(
    "u-ext",
    label("QA Analyst / Entrevistador", "Entidad externa"),
    EXTERNAL,
    40,
    260,
    190,
    90,
)
p.group(
    "tb1",
    "Límite 1 · Borde web (127.0.0.1 local · HTTPS *.streamlit.app)",
    TRUST_BOUNDARY,
    290,
    115,
    340,
    420,
)
p.box(
    "p-nav",
    "<b>Navegador</b><br>Formularios Streamlit<br>st.text_input (sin float)",
    PROCESS,
    355,
    240,
    210,
    120,
)
p.box(
    "n-ban",
    "<b>Aviso visible</b><br>Datos 100 % sintéticos<br>NO Murex MX.3",
    NOTE,
    355,
    415,
    210,
    90,
)

p.group(
    "tb2",
    "Límite 2 · Proceso Python (Streamlit + src/fxqa/)",
    TRUST_BOUNDARY,
    710,
    115,
    430,
    420,
)
p.box(
    "p-val",
    "<b>Validación en borde y Dominio</b><br>Decimal.is_finite() · BR-01..BR-10<br>longitudes ≤ 64 / ≤ 500 · tope 500 reg.",
    PROCESS,
    800,
    165,
    250,
    120,
)
p.box(
    "p-svc",
    "<b>Servicios + Saneamiento</b><br>Deduplicación defectos · logs sin PII<br>Anti-CSV injection (=, +, -, @)",
    PROCESS,
    800,
    350,
    250,
    125,
)

p.group(
    "tb3",
    "Límite 3 · Sistema de archivos (data/ o /tmp/fxqa-session-&lt;id&gt;)",
    TRUST_BOUNDARY,
    1220,
    115,
    360,
    420,
)
p.box("ds-tr", "<b>trades.json</b> · 0 inválidos", DATA_STORE, 1270, 175, 260, 50)
p.box("ds-ex", "<b>executions.json</b> · append-only", DATA_STORE, 1270, 270, 260, 50)
p.box("ds-df", "<b>defects.json</b> · DEF-*", DATA_STORE, 1270, 365, 260, 50)
p.box("ds-cs", "<b>reports/*.csv (P1)</b> · neutralizado", FUTURE, 1270, 455, 260, 50)

p.e("f1", "u-ext", "p-nav", "entradas", exit=(1, 0.5), entry=(0, 0.5))
p.e(
    "f2",
    "p-nav",
    "p-val",
    "texto / fechas<br>[HTTPS / loopback]",
    exit=(1, 0.3),
    entry=(0, 0.5),
    pts=[(665, 276), (665, 225)],
)
p.e("f3", "p-val", "p-svc", "DTOs válidos<br>(Decimal)", exit=(0.5, 1), entry=(0.5, 0))
p.e(
    "f4",
    "p-svc",
    "ds-tr",
    "atómico",
    exit=(1, 0.2),
    entry=(0, 0.5),
    pts=[(1175, 375), (1175, 200)],
)
p.e(
    "f5",
    "p-svc",
    "ds-ex",
    "atómico",
    exit=(1, 0.45),
    entry=(0, 0.5),
    pts=[(1190, 406), (1190, 295)],
)
p.e(
    "f6",
    "p-svc",
    "ds-df",
    "atómico",
    exit=(1, 0.7),
    entry=(0, 0.5),
    pts=[(1175, 437), (1175, 390)],
)
p.e(
    "f7",
    "p-svc",
    "ds-cs",
    "CSV (P1)",
    EDGE_FUTURE,
    exit=(1, 0.9),
    entry=(0, 0.5),
    pts=[(1160, 462), (1160, 480)],
)

p.legend(
    1620,
    130,
    [
        (TRUST_BOUNDARY, "Límite de confianza", "box"),
        (PROCESS, "Proceso", "box"),
        (DATA_STORE, "Almacén JSON", "box"),
        (EXTERNAL, "Entidad externa", "box"),
        (FUTURE, "Opcional Fase 4 (P1)", "box"),
        (plain(EDGE), "Flujo de datos", "line"),
    ],
    w=260,
)
p.table(
    "stride",
    40,
    585,
    [220, 450, 860, 210],
    [
        "Categoría STRIDE",
        "Amenaza concreta en FX Forward QA Workbench",
        "Mitigación implementada / decidida",
        "Fuente / Riesgo",
    ],
    [
        [
            "<b>S</b> · Suplantación / Acceso público",
            "Acceso no autenticado a la demo pública *.streamlit.app o exposición accidental en red LAN local",
            "En local: bind exclusivo a 127.0.0.1. En demo: acceso público intencional solo con datos sintéticos efímeros y aislamiento total por sesión (st.session_state).",
            "tech.md · R-5 · ADR 0006",
        ],
        [
            "<b>T</b> · Manipulación de cálculos y archivos",
            "Errores binarios por float, inyección de NaN/Infinity, edición in-place de trades o corrupción parcial de JSON",
            "Decimal obligatorio desde texto (0 float), Decimal.is_finite(), Trade inmutable, escritura atómica (tempfile + fsync + os.replace) y RepositoryCorruptionError.",
            "ADR 0003–0005 · R-1",
        ],
        [
            "<b>R</b> · Repudio / Pérdida de evidencia",
            "Sobrescritura del historial al hacer retests o cierre de defectos sin prueba de corrección",
            "executions.json estrictamente append-only con snapshot contractual y timestamp UTC ISO 8601; Defect exige retest PASS posterior para pasar a RESOLVED.",
            "ADR 0004 · ADR 0005",
        ],
        [
            "<b>I</b> · Divulgación de secretos / datos reales",
            "Commit accidental de .env, claves o datos financieros bancarios reales en repositorio público",
            "gitleaks en pre-commit y CI, Secret Scanning nativo en GitHub público, .cursorignore, .gitignore, 0 secretos en Streamlit Cloud y banner de datos sintéticos.",
            "git.md · U-4 · R-2",
        ],
        [
            "<b>D</b> · Denegación de servicio / agotamiento",
            "Envío masivo de registros o textos gigantes en la demo pública para agotar RAM del contenedor gratuito",
            "Tope de 500 registros por sesión, longitudes acotadas (trade_id ≤ 64, desc ≤ 500), sesiones efímeras independientes y auto-sleep gestionado por Streamlit Cloud.",
            "tech.md · R-3 · ADR 0006",
        ],
        [
            "<b>E</b> · Inyección / Path Traversal",
            "Fórmulas maliciosas al abrir exportes CSV en Excel (=CMD|...) o rutas maliciosas en nombres de archivo",
            "Neutralización de celdas CSV iniciadas con =, +, -, @; rutas construidas únicamente con pathlib.Path acotadas al directorio configurado/sesión.",
            "tech.md · Seguridad",
        ],
    ],
    row_h=92,
)

# ======================================================= 8 · CI/CD
p = d.page(
    "ci-cd",
    "CI/CD · de un cambio local a la demo en main",
    "¿Cómo se valida un cambio en local y en GitHub Actions hasta desplegarse en la demo?",
    "pre-commit (commit/msg/push) → kiro-specs.yml (6 checks obligatorios SHA-40) → Ruleset main → Streamlit Community Cloud · git.md",
    h=1180,
)
p.group(
    "lane1",
    "1 · Controles locales (pre-commit 4.7.0 en rama feature/&lt;spec&gt;)",
    LANE,
    30,
    105,
    1860,
    215,
)
p.group(
    "lane2",
    "2 · GitHub Actions (kiro-specs.yml · PR y push · permissions: contents: read)",
    LANE,
    30,
    345,
    1860,
    355,
)
p.group("lane3", "3 · Entrega continua a demo y gobierno", LANE, 30, 725, 1860, 240)

loc_steps = [
    (
        "lc1",
        "<b>pre-commit · higiene</b><br>trailing-whitespace · EOF<br>check-yaml · check-json<br>no-commit-to-branch (main)",
        295,
    ),
    (
        "lc2",
        "<b>pre-commit · secretos</b><br>gitleaks v8.30.1<br>detect-private-key<br>max file 1 MB",
        270,
    ),
    (
        "lc3",
        "<b>pre-commit · Python &amp; Kiro</b><br>ruff-check + ruff-format v0.17.1<br>MYPYPATH=src mypy src/fxqa app.py<br>kspec lint --staged",
        320,
    ),
    (
        "lc4",
        "<b>commit-msg</b><br>conventional-pre-commit v4.4.0<br>feat|fix|refactor|test|docs|chore|ci|perf<br>+ trailer Refs: &lt;spec&gt;#&lt;tarea&gt;",
        350,
    ),
    (
        "lc5",
        "<b>pre-push</b><br>.venv/bin/pytest -q<br>suite local rápida<br>antes de subir la rama",
        290,
    ),
]
xc = 85
for i, (cid, txt, wb) in enumerate(loc_steps):
    p.box(cid, txt, STAGE, xc, 145, wb, 130)
    if i:
        p.e(f"le{i}", loc_steps[i - 1][0], cid, "", EDGE, exit=(1, 0.5), entry=(0, 0.5))
    xc += wb + 55

# Carril 2: 6 jobs en rejilla 3x2 dentro de un grupo paralelo
p.group(
    "ci-par",
    "6 checks obligatorios en paralelo (.github/rulesets/main.json · acciones fijadas por SHA-40)",
    BAND + "fillColor=#EEF4FB;strokeColor=#3C7FC0;fontColor=#1B4F8A;",
    85,
    378,
    1060,
    290,
)
ci_jobs_top = [
    (
        "j-sp",
        "<b>spec-lint</b><br>kiro_spec_lint.py<br>EARS · estructura · trazabilidad",
    ),
    (
        "j-ar",
        "<b>architecture</b><br>kiro_diagrams.py check<br>modelo · geometría · SVGs · ADRs",
    ),
    (
        "j-tr",
        "<b>traceability</b><br>kiro_trace.py check + commits<br>docs/traceability.md sin huérfanas",
    ),
]
ci_jobs_bot = [
    (
        "j-pr",
        "<b>pr-title</b><br>Valida título del PR en<br>Conventional Commits (squash)",
    ),
    (
        "j-sc",
        "<b>secrets</b><br>gitleaks-action v3.0.0<br>escaneo completo del historial",
    ),
    (
        "j-py",
        "<b>python-quality</b><br>requirements.txt · ruff + mypy app.py<br>pytest (incl. AppTest) · cov ≥ 80 %",
    ),
]
for i, (cid, txt) in enumerate(ci_jobs_top):
    p.box(cid, txt, STAGE, 115 + i * 340, 422, 310, 96)
for i, (cid, txt) in enumerate(ci_jobs_bot):
    p.box(cid, txt, STAGE, 115 + i * 340, 545, 310, 96)

p.box("dec", "¿6 checks<br>en verde?", DIAMOND, 1240, 465, 135, 115)
p.box(
    "m-ok",
    "<b>Squash Merge a main</b><br>Autorrevisión + code-reviewer<br>título PR = commit en main<br>borrado automático de rama",
    STAGE_OK,
    1500,
    390,
    350,
    115,
)
p.box(
    "m-ko",
    "<b>PR bloqueado por Ruleset</b><br>No permite merge en rojo;<br>corregir en feature/&lt;spec&gt; y push",
    STAGE_BAD,
    1500,
    540,
    350,
    115,
)

p.e("ci-d", "ci-par", "dec", "", EDGE, exit=(1, 0.5), entry=(0, 0.5))
p.e("d-ok", "dec", "m-ok", "sí", EDGE, exit=(0.5, 0), entry=(0, 0.5), pts=[(1307, 447)])
p.e("d-ko", "dec", "m-ko", "no", EDGE, exit=(0.5, 1), entry=(0, 0.5), pts=[(1307, 597)])
p.e(
    "l-ci",
    "lc5",
    "ci-par",
    "git push / PR",
    EDGE,
    exit=(0.5, 1),
    entry=(0.85, 0),
    pts=[(1655, 330), (986, 330)],
    lx=0.35,
)

# Carril 3
p.box(
    "cd1",
    "<b>Deploy continuo a Demo</b><br>Streamlit Community Cloud detecta push en main<br>y actualiza *.streamlit.app (US$ 0/mes)",
    STAGE_OK,
    85,
    785,
    360,
    115,
)
p.box(
    "cd2",
    "<b>Tags SemVer por fase</b><br>v0.1.0 (Fase 1) · v0.2.0 (Fase 2)<br>v1.0.0 (MVP P0 + demo operativa)",
    STAGE,
    530,
    785,
    330,
    115,
)
p.box(
    "cd3",
    "<b>Mantenimiento continuo</b><br>Dependabot semanal (github-actions + pip)<br>Secret Scanning nativo en GitHub público",
    STAGE,
    910,
    785,
    360,
    115,
)
p.box(
    "cd4",
    "<b>Rollback inmediato</b><br>git revert &lt;sha&gt; en nueva rama + PR a main<br>Streamlit Cloud redespliega commit sano",
    STAGE_BAD,
    1320,
    785,
    320,
    115,
)
p.box(
    "cd-env",
    "<b>Sin secretos en CI</b><br>• 0 credenciales cloud (U-7)<br>• Repo público Free<br>• US$ 0/mes",
    NOTE,
    1675,
    775,
    185,
    135,
)

p.e(
    "m-cd",
    "m-ok",
    "cd1",
    "dispara",
    EDGE,
    exit=(1, 0.5),
    entry=(0.5, 0),
    pts=[(1872, 447), (1872, 710), (265, 710)],
    lx=-0.2,
)
p.e("c12", "cd1", "cd2", "al cerrar<br>fase", EDGE_DASH, exit=(1, 0.5), entry=(0, 0.5))

p.legend(
    30,
    995,
    [
        (STAGE, "Control / job automático", "box"),
        (STAGE_OK, "Aprobado / desplegado", "box"),
        (STAGE_BAD, "Bloqueo / rollback", "box"),
        (NOTE, "Nota de seguridad y coste", "box"),
    ],
    w=320,
)

if __name__ == "__main__":
    sys.exit(d.main(Path(__file__).resolve().parent))
