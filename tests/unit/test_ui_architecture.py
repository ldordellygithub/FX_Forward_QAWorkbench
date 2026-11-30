"""Pruebas AST de arquitectura limpia, cero float y honestidad documental (Fase 3)."""

from __future__ import annotations

import ast
import re
import tomllib
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
APP_FILE = REPO_ROOT / "app.py"
UI_DIR = REPO_ROOT / "src" / "fxqa" / "ui"
CORE_DIRS = (
    REPO_ROOT / "src" / "fxqa" / "domain",
    REPO_ROOT / "src" / "fxqa" / "services",
    REPO_ROOT / "src" / "fxqa" / "repositories",
)
README_FILE = REPO_ROOT / "README.md"
REQUIREMENTS_FILE = REPO_ROOT / "requirements.txt"


def _collect_imports(file_path: Path) -> set[str]:
    """Devuelve todos los módulos y símbolos importados en un archivo Python."""
    tree = ast.parse(file_path.read_text(encoding="utf-8"), filename=str(file_path))
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                found.add(alias.name)
        elif isinstance(node, ast.ImportFrom):
            module = node.module or ""
            if module:
                found.add(module)
            for alias in node.names:
                if module:
                    found.add(f"{module}.{alias.name}")
                else:
                    found.add(alias.name)
    return found


def _collect_call_names(file_path: Path) -> set[str]:
    """Devuelve los nombres de función y atributos invocados en el AST."""
    tree = ast.parse(file_path.read_text(encoding="utf-8"), filename=str(file_path))
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            if isinstance(node.func, ast.Attribute):
                names.add(node.func.attr)
            elif isinstance(node.func, ast.Name):
                names.add(node.func.id)
    return names


@pytest.mark.req(
    "fase-3-interfaz-streamlit-y-demo:5.1",
    "fase-3-interfaz-streamlit-y-demo:10.1",
    "fase-3-interfaz-streamlit-y-demo:NFR-5",
)
def test_property_4_presentation_ast_boundary_and_no_float_widgets() -> None:
    ui_files = sorted(UI_DIR.glob("*.py"))
    assert ui_files, "Debe existir al menos un módulo en src/fxqa/ui/."

    presentation_files = [APP_FILE, *ui_files]
    forbidden_everywhere = {"json", "fxqa.domain.cashflow"}
    forbidden_calls = {"number_input", "slider", "float"}

    for path in presentation_files:
        imports = _collect_imports(path)
        calls = _collect_call_names(path)

        for forbidden in forbidden_everywhere:
            assert not any(
                imp == forbidden or imp.startswith(f"{forbidden}.") for imp in imports
            ), f"{path.name} no debe importar {forbidden}: {sorted(imports)}"

        assert not any(
            imp.endswith((".cashflow", ".CashflowCalculator")) for imp in imports
        ), f"{path.name} no debe importar CashflowCalculator directamente."

        assert not (calls & forbidden_calls), (
            f"{path.name} invoca constructores/widgets productores de float: {calls & forbidden_calls}"
        )

    # fxqa.repositories solo puede importarse en app.py (composition root)
    app_imports = _collect_imports(APP_FILE)
    assert any(
        imp == "fxqa.repositories" or imp.startswith("fxqa.repositories.")
        for imp in app_imports
    ), "app.py debe actuar como composition root importando JsonRepository."

    for ui_path in ui_files:
        ui_imports = _collect_imports(ui_path)
        assert not any(
            imp == "fxqa.repositories"
            or imp.startswith("fxqa.repositories.")
            or imp.endswith(".JsonRepository")
            for imp in ui_imports
        ), f"{ui_path.name} no debe importar fxqa.repositories ni JsonRepository."


@pytest.mark.req("fase-3-interfaz-streamlit-y-demo:10.2")
def test_core_layers_never_import_streamlit_ui_or_app() -> None:
    forbidden_prefixes = ("streamlit", "fxqa.ui", "app")
    for directory in CORE_DIRS:
        for path in sorted(directory.glob("*.py")):
            imports = _collect_imports(path)
            for prefix in forbidden_prefixes:
                assert not any(
                    imp == prefix or imp.startswith(f"{prefix}.") for imp in imports
                ), f"{path} viola la regla de dependencias importando {prefix}."


@pytest.mark.req(
    "fase-3-interfaz-streamlit-y-demo:3.4",
    "fase-3-interfaz-streamlit-y-demo:11.1",
    "fase-3-interfaz-streamlit-y-demo:NFR-4",
    "fase-3-interfaz-streamlit-y-demo:NFR-6",
)
def test_readme_sections_honesty_and_bounded_requirements() -> None:
    readme = README_FILE.read_text(encoding="utf-8")
    readme_lower = readme.lower()

    required_snippets = [
        "datos 100 % sintéticos",
        "no está conectado a murex mx.3",
        ".venv",
        "requirements.txt",
        "FXQA_STORAGE_MODE=local",
        "--server.address 127.0.0.1",
        "pytest",
        "ruff",
        "mypy",
        "BR-01",
        "BR-10",
        "docs/architecture/",
        "FXQA_STORAGE_MODE",
        "FXQA_DATA_DIR",
        "FXQA_DEFAULT_TOLERANCE",
        "Python 3.11",
        "https://fx-forward-demo-workbench.streamlit.app",
    ]
    for snippet in required_snippets:
        assert snippet.lower() in readme_lower, f"Falta en README.md: {snippet}"

    # Ningún texto en UI o README debe afirmar conexión real con Murex MX.3
    false_claim_pattern = re.compile(
        r"(conectad[oa]\s+a\s+murex|integraci[oó]n\s+(productiva|real)\s+con\s+murex)",
        re.IGNORECASE,
    )
    for file_path in [APP_FILE, *sorted(UI_DIR.glob("*.py")), README_FILE]:
        text = file_path.read_text(encoding="utf-8")
        for match in false_claim_pattern.finditer(text):
            context_start = max(0, match.start() - 25)
            context = text[context_start : match.end()].lower()
            assert any(neg in context for neg in ("no ", "sin ", "ni ")), (
                f"Posible afirmación falsa de integración Murex en {file_path.name}: {context!r}"
            )

    # NFR-4: requirements.txt mantiene exactamente las 5 dependencias acotadas
    req_lines = [
        line.strip()
        for line in REQUIREMENTS_FILE.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]
    package_names = [re.split(r"[<>=!~]", line, maxsplit=1)[0] for line in req_lines]
    assert package_names == ["streamlit", "pytest", "pytest-cov", "ruff", "mypy"]


@pytest.mark.req(
    "fase-3-interfaz-streamlit-y-demo:9.4",
    "fase-3-interfaz-streamlit-y-demo:10.5",
    "fase-3-interfaz-streamlit-y-demo:10.6",
    "fase-3-interfaz-streamlit-y-demo:11.4",
    "fase-3-interfaz-streamlit-y-demo:NFR-3",
    "fase-3-interfaz-streamlit-y-demo:NFR-6",
)
def test_ci_workflow_manual_checks_adr_and_architecture_docs_synced() -> None:
    ci_text = (REPO_ROOT / ".github" / "workflows" / "kiro-specs.yml").read_text(
        encoding="utf-8"
    )
    assert "pip install -r requirements.txt" in ci_text
    assert "ruff check $TARGETS" in ci_text
    assert "ruff format --check $TARGETS" in ci_text
    assert "app.py" in ci_text
    assert "MYPYPATH=src mypy" in ci_text

    precommit_text = (REPO_ROOT / ".pre-commit-config.yaml").read_text(encoding="utf-8")
    assert "MYPYPATH=src" in precommit_text
    assert "app.py" in precommit_text

    st_config = tomllib.loads(
        (REPO_ROOT / ".streamlit" / "config.toml").read_text(encoding="utf-8")
    )
    assert st_config["client"]["showErrorDetails"] == "none"
    assert st_config["browser"]["gatherUsageStats"] is False

    manual_checks = (
        REPO_ROOT
        / ".kiro"
        / "specs"
        / "fase-3-interfaz-streamlit-y-demo"
        / "manual-checks.md"
    ).read_text(encoding="utf-8")
    assert "- 11.2:" in manual_checks
    assert "- 11.3:" in manual_checks

    trace_text = (REPO_ROOT / "docs" / "traceability.md").read_text(encoding="utf-8")
    assert "fase-3-interfaz-streamlit-y-demo" in trace_text
    assert "Pruebas huérfanas" in trace_text
    assert "Ninguna" in trace_text

    adr_0007 = (
        REPO_ROOT / "docs" / "adr" / "0007-modo-session-temp-por-defecto-fail-safe.md"
    )
    assert adr_0007.is_file()
    arch_readme = (REPO_ROOT / "docs" / "architecture" / "README.md").read_text(
        encoding="utf-8"
    )
    assert "0007" in arch_readme
    tech_steering = (REPO_ROOT / ".kiro" / "steering" / "tech.md").read_text(
        encoding="utf-8"
    )
    assert "FXQA_STORAGE_MODE=local" in tech_steering
    assert "session_temp" in tech_steering
