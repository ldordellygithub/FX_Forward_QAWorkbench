"""Prueba cronometrada de rendimiento UI (< 1.0 s por vista con 500 registros)."""

from __future__ import annotations

import json
import time
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from fxqa.ui.presenters import NAV_VIEWS

REPO_ROOT = Path(__file__).resolve().parents[2]
APP_FILE = REPO_ROOT / "app.py"


def _seed_500_synthetic_records(data_dir: Path) -> None:
    """Genera 500 trades, 500 ejecuciones y 500 defectos sintéticos válidos."""
    trades = []
    executions = []
    defects = []

    for idx in range(1, 501):
        trade_id = f"FX-PERF-{idx:04d}"
        exe_id = f"EXE-{idx:04d}"
        def_id = f"DEF-{idx:04d}"

        trades.append(
            {
                "trade_id": trade_id,
                "base_currency": "EUR",
                "quote_currency": "USD",
                "base_notional": "100000.00",
                "forward_rate": "1.1000",
                "trade_date": "2026-11-28",
                "settlement_date": "2027-02-28",
                "side": "BUY_BASE",
            }
        )
        executions.append(
            {
                "execution_id": exe_id,
                "trade_id": trade_id,
                "trade_snapshot": {
                    "base_currency": "EUR",
                    "quote_currency": "USD",
                    "side": "BUY_BASE",
                    "base_notional": "100000.00",
                    "forward_rate": "1.1000",
                },
                "expected_quote_amount": "110000.00",
                "system_generated_quote_amount": "111000.00",
                "tolerance": "0.01",
                "difference": "1000.00",
                "status": "FAIL",
                "rule_code": "AMOUNT_MISMATCH",
                "explanation": "Diferencia sintética de rendimiento.",
                "executed_at": "2026-11-29T15:00:00Z",
                "raw_input": None,
            }
        )
        defects.append(
            {
                "defect_id": def_id,
                "trade_id": trade_id,
                "rule_code": "AMOUNT_MISMATCH",
                "expected_amount": "110000.00",
                "actual_amount": "111000.00",
                "severity": "CRITICAL",
                "priority": "HIGH",
                "status": "OPEN",
                "initial_execution_id": exe_id,
                "latest_execution_id": exe_id,
                "execution_ids": [exe_id],
                "description": "Defecto sintético de carga.",
                "created_at": "2026-11-29T15:00:00Z",
                "updated_at": "2026-11-29T15:00:00Z",
            }
        )

    (data_dir / "trades.json").write_text(json.dumps(trades), encoding="utf-8")
    (data_dir / "executions.json").write_text(json.dumps(executions), encoding="utf-8")
    (data_dir / "defects.json").write_text(json.dumps(defects), encoding="utf-8")


@pytest.mark.req(
    "fase-3-interfaz-streamlit-y-demo:10.4", "fase-3-interfaz-streamlit-y-demo:NFR-1"
)
def test_all_five_views_render_under_one_second_with_500_records(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    repo_data = REPO_ROOT / "data"
    existed_before = repo_data.exists()

    _seed_500_synthetic_records(tmp_path)
    monkeypatch.setenv("FXQA_STORAGE_MODE", "local")
    monkeypatch.setenv("FXQA_DATA_DIR", str(tmp_path))

    # Arranque inicial (calienta import de módulos Streamlit)
    at = AppTest.from_file(str(APP_FILE), default_timeout=20)
    at.run()
    assert not at.exception

    timings: dict[str, float] = {}
    for view_name in NAV_VIEWS:
        start = time.perf_counter()
        at.sidebar.radio(key="fxqa_nav_view").set_value(view_name).run()
        elapsed = time.perf_counter() - start
        assert not at.exception
        timings[view_name] = elapsed

    for view_name, elapsed in timings.items():
        assert elapsed < 1.0, (
            f"La vista '{view_name}' tardó {elapsed:.3f}s (>= 1.0s) con 500 registros."
        )

    if not existed_before:
        assert not repo_data.exists()
