"""Pruebas arquitectónicas AST y de API pública para src/fxqa/services/ (Fase 2)."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

import fxqa.services as services_pkg

REPO_ROOT = Path(__file__).resolve().parents[2]
SERVICES_DIR = REPO_ROOT / "src" / "fxqa" / "services"
FORBIDDEN_SERVICE_IMPORTS = frozenset(
    {
        "streamlit",
        "repositories",
        "json",
        "os",
        "pathlib",
        "tempfile",
        "app",
    }
)


@pytest.mark.req(
    "fase-2-servicios-de-aplicacion:7.1",
    "fase-2-servicios-de-aplicacion:NFR-1",
    "fase-2-servicios-de-aplicacion:NFR-3",
)
def test_services_package_respects_clean_architecture_dependency_rules_via_ast() -> (
    None
):
    """Verifica vía AST que src/fxqa/services/ importa solo fxqa.domain y stdlib (ADR-0002)."""
    service_files = sorted(SERVICES_DIR.glob("*.py"))
    scanned_names = {py_file.name for py_file in service_files}
    assert {
        "__init__.py",
        "validation_service.py",
        "defect_service.py",
        "execution_service.py",
    } == scanned_names

    for py_file in service_files:
        tree = ast.parse(py_file.read_text(encoding="utf-8"))
        imported_segments: set[str] = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    imported_segments.update(alias.name.split("."))
            elif isinstance(node, ast.ImportFrom):
                if node.module:
                    imported_segments.update(node.module.split("."))
                for alias in node.names:
                    imported_segments.update(alias.name.split("."))

        forbidden_found = imported_segments & FORBIDDEN_SERVICE_IMPORTS
        assert not forbidden_found, (
            f"Imports prohibidos en {py_file.name}: {sorted(forbidden_found)}"
        )


@pytest.mark.req(
    "fase-2-servicios-de-aplicacion:7.1",
    "fase-2-servicios-de-aplicacion:NFR-3",
)
def test_services_package_public_exports_are_complete_and_sorted() -> None:
    """Verifica que src/fxqa/services/__init__.py exporte todos los servicios, DTOs y constantes."""
    expected_exports = {
        "REFERENCE_BASE_CURRENCY",
        "REFERENCE_BASE_NOTIONAL",
        "REFERENCE_FORWARD_RATE",
        "REFERENCE_QUOTE_CURRENCY",
        "REFERENCE_SETTLEMENT_DATE",
        "REFERENCE_SIDE",
        "REFERENCE_SIMULATED_AMOUNT",
        "REFERENCE_TOLERANCE",
        "REFERENCE_TRADE_DATE",
        "REFERENCE_TRADE_ID",
        "DashboardMetrics",
        "DefectService",
        "DemoSeedResult",
        "ExecutionRunResult",
        "ExecutionService",
        "TradeRegistrationResult",
        "ValidationService",
    }
    assert set(services_pkg.__all__) == expected_exports
    assert services_pkg.__all__ == sorted(
        services_pkg.__all__, key=lambda s: (not s.isupper(), s)
    )
    for symbol in expected_exports:
        assert hasattr(services_pkg, symbol)


@pytest.mark.req(
    "fase-2-servicios-de-aplicacion:7.4",
    "fase-2-servicios-de-aplicacion:NFR-3",
)
def test_phase2_traceability_matrix_exists_and_tracks_spec() -> None:
    """Verifica que docs/traceability.md registre la spec fase-2-servicios-de-aplicacion."""
    trace_file = REPO_ROOT / "docs" / "traceability.md"
    assert trace_file.is_file()
    content = trace_file.read_text(encoding="utf-8")
    assert "fase-2-servicios-de-aplicacion" in content
    assert "| 7.4 |" in content
