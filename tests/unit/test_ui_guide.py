"""Pruebas unitarias y basadas en propiedades para src/fxqa/ui/guide.py."""

from __future__ import annotations

import ast
import itertools
import re
from datetime import date
from decimal import Decimal
from pathlib import Path
from types import MappingProxyType

import pytest

from fxqa.domain.models import DefectSeverity, ForwardSide, FXForwardTrade
from fxqa.services.execution_service import REFERENCE_TRADE_ID, DashboardMetrics
from fxqa.ui import (
    NAV_VIEWS,
    VIEW_GUIDES,
    WIDGET_TOOLTIPS,
    evaluate_qa_journey,
    get_view_guide,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
GUIDE_FILE = REPO_ROOT / "src" / "fxqa" / "ui" / "guide.py"


def _make_metrics(
    *,
    total_trades: int = 0,
    pass_count: int = 0,
    fail_count: int = 0,
    invalid_count: int = 0,
    resolved_defects: int = 0,
) -> DashboardMetrics:
    return DashboardMetrics(
        total_trades=total_trades,
        total_executions=pass_count + fail_count + invalid_count,
        pass_count=pass_count,
        fail_count=fail_count,
        invalid_count=invalid_count,
        pass_rate=Decimal("0.00"),
        open_defects=fail_count,
        in_progress_defects=0,
        resolved_defects=resolved_defects,
        active_defects=fail_count,
        severity_distribution=MappingProxyType(
            {
                DefectSeverity.CRITICAL: 0,
                DefectSeverity.HIGH: 0,
                DefectSeverity.MEDIUM: 0,
                DefectSeverity.LOW: 0,
            }
        ),
    )


def _make_trade(trade_id: str) -> FXForwardTrade:
    return FXForwardTrade(
        trade_id=trade_id,
        base_currency="GBP",
        quote_currency="USD",
        base_notional=Decimal("25000.00"),
        forward_rate=Decimal("1.2500"),
        trade_date=date(2026, 11, 28),
        settlement_date=date(2027, 3, 15),
        side=ForwardSide.SELL_BASE,
    )


@pytest.mark.req(
    "guia-interactiva-ui:1.1",
    "guia-interactiva-ui:1.3",
    "guia-interactiva-ui:1.4",
    "guia-interactiva-ui:3.3",
)
def test_view_guides_cover_all_five_views_with_honest_complete_content() -> None:
    assert tuple(VIEW_GUIDES.keys()) == NAV_VIEWS

    for view_name in NAV_VIEWS:
        guide = get_view_guide(view_name)
        assert guide.view_name == view_name
        assert guide.summary.strip()
        assert len(guide.how_it_works) >= 2
        assert len(guide.fields) >= 3
        assert len(guide.try_this) >= 2
        for field in guide.fields:
            assert field.field_name.strip()
            assert field.description.strip()
            assert field.rule_code.strip()
            assert field.example.strip()

    with pytest.raises(KeyError):
        get_view_guide("VistaInexistente")

    assert len(WIDGET_TOOLTIPS) >= 20
    for key, tooltip in WIDGET_TOOLTIPS.items():
        assert key.strip()
        assert tooltip.strip()

    # Honestidad: sin menciones a Murex MX.3 ni HTML inseguro en guía y vistas
    source_text = GUIDE_FILE.read_text(encoding="utf-8")
    assert "unsafe_allow_html" not in source_text
    assert not re.search(r"murex", source_text, re.IGNORECASE)
    for ui_file in (
        REPO_ROOT / "app.py",
        REPO_ROOT / "src" / "fxqa" / "ui" / "views.py",
    ):
        assert "unsafe_allow_html" not in ui_file.read_text(encoding="utf-8")


@pytest.mark.req(
    "guia-interactiva-ui:2.2",
    "guia-interactiva-ui:2.3",
    "guia-interactiva-ui:2.5",
    "guia-interactiva-ui:3.2",
    "guia-interactiva-ui:3.3",
)
def test_property_1_evaluate_qa_journey_all_32_combinations_integer_progress() -> None:
    """Property 1: exhaustivo sobre las 2^5 = 32 combinaciones binarias de hitos."""
    for s1, s2, s3, s4, s5 in itertools.product((False, True), repeat=5):
        trades: list[FXForwardTrade] = []
        if s1:
            trades.append(_make_trade(REFERENCE_TRADE_ID))
        if s2:
            trades.append(_make_trade("FX-GBPUSD-0002"))

        metrics = _make_metrics(
            total_trades=len(trades),
            fail_count=1 if s1 else 0,
            pass_count=1 if s3 else 0,
            resolved_defects=1 if s4 else 0,
            invalid_count=1 if s5 else 0,
        )
        progress = evaluate_qa_journey(metrics, trades)
        expected_flags = (s1, s2, s3, s4, s5)
        expected_completed = sum(1 for flag in expected_flags if flag)

        assert progress.total_count == 5
        assert len(progress.steps) == 5
        assert tuple(step.completed for step in progress.steps) == expected_flags
        assert progress.completed_count == expected_completed
        assert type(progress.progress_percent) is int
        assert progress.progress_percent == (expected_completed * 100) // 5

        if expected_completed == 5:
            assert progress.next_step is None
        else:
            assert progress.next_step is not None
            assert progress.next_step.completed is False
            first_pending = expected_flags.index(False) + 1
            assert progress.next_step.step_number == first_pending


@pytest.mark.req(
    "guia-interactiva-ui:3.1",
    "guia-interactiva-ui:3.2",
    "guia-interactiva-ui:NFR-3",
)
def test_guide_module_ast_is_pure_and_float_free() -> None:
    tree = ast.parse(GUIDE_FILE.read_text(encoding="utf-8"), filename=str(GUIDE_FILE))
    imports: set[str] = set()
    calls: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imports.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imports.add(node.module)
        elif isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name):
                calls.add(node.func.id)
            elif isinstance(node.func, ast.Attribute):
                calls.add(node.func.attr)

    for forbidden in ("streamlit", "json", "fxqa.repositories", "fxqa.domain.cashflow"):
        assert not any(
            imp == forbidden or imp.startswith(f"{forbidden}.") for imp in imports
        ), f"guide.py no debe importar {forbidden}"
    assert "float" not in calls
