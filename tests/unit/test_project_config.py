"""Pruebas de configuración mínima de dependencias del proyecto (Fase 1)."""

from __future__ import annotations

import configparser
import importlib
import importlib.metadata
import re
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
REQUIREMENTS_FILE = REPO_ROOT / "requirements.txt"
PYTEST_INI_FILE = REPO_ROOT / "pytest.ini"

APPROVED_MVP_PACKAGES = frozenset({"streamlit", "pytest", "pytest-cov", "ruff", "mypy"})
FORBIDDEN_MVP_PACKAGES = frozenset(
    {
        "fastapi",
        "react",
        "psycopg2",
        "psycopg2-binary",
        "psycopg",
        "sqlalchemy",
        "redis",
        "celery",
        "boto3",
        "kubernetes",
        "google-cloud-storage",
        "pydantic",
    }
)


def _parse_requirement_specs(path: Path) -> dict[str, str]:
    """Lee requirements.txt y devuelve un mapa {paquete_normalizado: especificador}."""
    specs: dict[str, str] = {}
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        match = re.match(r"^([A-Za-z0-9_.-]+)(.*)$", line)
        assert match is not None, f"Línea inválida en requirements.txt: {line!r}"
        pkg_name = match.group(1).lower()
        specifier = match.group(2).strip()
        specs[pkg_name] = specifier
    return specs


@pytest.mark.req("fase-1-dominio-y-persistencia:7.1")
def test_requirements_txt_contains_only_approved_mvp_dependencies() -> None:
    """Verifica que requirements.txt declare únicamente las dependencias mínimas del MVP."""
    assert REQUIREMENTS_FILE.is_file(), (
        "Debe existir requirements.txt en la raíz del repo"
    )
    specs = _parse_requirement_specs(REQUIREMENTS_FILE)

    assert set(specs.keys()) == APPROVED_MVP_PACKAGES
    assert set(specs.keys()).isdisjoint(FORBIDDEN_MVP_PACKAGES)

    for pkg, spec in specs.items():
        assert ">=" in spec and "<" in spec, (
            f"La dependencia {pkg!r} debe declarar rango acotado (>= y <), encontrado: {spec!r}"
        )


@pytest.mark.req(
    "fase-1-dominio-y-persistencia:7.1", "fase-1-dominio-y-persistencia:NFR-3"
)
def test_quality_tools_ruff_and_mypy_are_available_in_active_env() -> None:
    """Verifica que las dependencias MVP y herramientas ruff/mypy estén en el entorno activo."""
    for pkg in APPROVED_MVP_PACKAGES:
        assert importlib.metadata.version(pkg), (
            f"Paquete {pkg!r} no instalado en el entorno activo"
        )

    env_bin = Path(sys.executable).parent
    for tool in ("ruff", "mypy"):
        assert (env_bin / tool).is_file(), (
            f"Herramienta de calidad {tool!r} no encontrada en {env_bin}"
        )


@pytest.mark.req("fase-1-dominio-y-persistencia:7.2")
def test_pytest_ini_configures_strict_markers_and_req_marker() -> None:
    """Verifica que pytest.ini configure --strict-markers, pythonpath y marcador req."""
    assert PYTEST_INI_FILE.is_file(), "Debe existir pytest.ini en la raíz del repo"
    parser = configparser.ConfigParser()
    parser.read(PYTEST_INI_FILE, encoding="utf-8")

    assert parser.has_section("pytest")
    pytest_cfg = parser["pytest"]
    assert pytest_cfg.get("testpaths") == "tests"
    assert pytest_cfg.get("pythonpath") == "src"
    assert "--strict-markers" in pytest_cfg.get("addopts", "").split()
    markers_block = pytest_cfg.get("markers", "")
    assert "req(ids):" in markers_block


@pytest.mark.req(
    "fase-1-dominio-y-persistencia:7.2", "fase-1-dominio-y-persistencia:NFR-3"
)
def test_base_packages_are_importable_from_src_pythonpath() -> None:
    """Verifica que los paquetes base de fxqa se importen correctamente desde src/."""
    for module_name in ("fxqa", "fxqa.domain", "fxqa.repositories"):
        module = importlib.import_module(module_name)
        assert module.__file__ is not None
        assert Path(module.__file__).resolve().is_relative_to(REPO_ROOT / "src")
