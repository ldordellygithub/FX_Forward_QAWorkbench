"""Pruebas unitarias y basadas en propiedades para src/fxqa/ui/runtime y presenters."""

from __future__ import annotations

import logging
import random
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from types import MappingProxyType

import pytest

from fxqa.domain.models import (
    CashflowResult,
    DefectNotFoundError,
    DefectPriority,
    DefectSeverity,
    DefectStatus,
    DefectValidationError,
    ExecutionStatus,
    ForwardSide,
    FXForwardTrade,
    FXQAError,
    InvalidDefectTransitionError,
    QADefect,
    RepositoryCorruptionError,
    StorageLimitExceededError,
    TradeNotFoundError,
    TradeSnapshot,
    ValidationExecution,
)
from fxqa.domain.rules import SUPPORTED_CURRENCIES
from fxqa.services.execution_service import DashboardMetrics, ExecutionRunResult
from fxqa.ui import (
    DASHBOARD_RECENT_LIMIT,
    LOG_FORMAT,
    NAV_VIEWS,
    SESSION_TEMP_PREFIX,
    SIDE_OPTIONS,
    SUPPORTED_CURRENCY_OPTIONS,
    build_disclaimer_text,
    build_execution_evidence,
    classify_defect_outcome,
    configure_logging,
    create_session_temp_dir,
    defects_to_rows,
    escape_markdown,
    executions_to_rows,
    filter_executions,
    format_decimal,
    format_pass_rate,
    format_timestamp_utc,
    map_domain_error,
    resolve_runtime_config,
    severity_distribution_rows,
    trades_to_rows,
)


def _sample_trade(
    trade_id: str = "FX-EURUSD-0001",
    *,
    forward_rate: Decimal = Decimal("1.1000"),
) -> FXForwardTrade:
    return FXForwardTrade(
        trade_id=trade_id,
        base_currency="EUR",
        quote_currency="USD",
        base_notional=Decimal("100000.00"),
        forward_rate=forward_rate,
        trade_date=date(2026, 11, 28),
        settlement_date=date(2027, 2, 28),
        side=ForwardSide.BUY_BASE,
    )


def _sample_execution(
    execution_id: str = "EXE-0001",
    *,
    trade_id: str = "FX-EURUSD-0001",
    status: ExecutionStatus = ExecutionStatus.FAIL,
    rule_code: str = "AMOUNT_MISMATCH",
    generated: Decimal | None = Decimal("111000.00"),
    tolerance: Decimal | None = Decimal("0.01"),
    difference: Decimal | None = Decimal("1000.00"),
    raw_input: str | None = None,
) -> ValidationExecution:
    trade = _sample_trade(trade_id)
    return ValidationExecution(
        execution_id=execution_id,
        trade_id=trade_id,
        trade_snapshot=TradeSnapshot.from_trade(trade),
        expected_quote_amount=Decimal("110000.00"),
        system_generated_quote_amount=generated,
        tolerance=tolerance,
        difference=difference,
        status=status,
        rule_code=rule_code,
        explanation="Diferencia detectada en validación.",
        executed_at=datetime(2026, 11, 29, 15, 0, 0, tzinfo=UTC),
        raw_input=raw_input,
    )


def _sample_defect(
    defect_id: str = "DEF-0001",
    *,
    execution_ids: tuple[str, ...] = ("EXE-0001",),
    description: str = "",
) -> QADefect:
    return QADefect(
        defect_id=defect_id,
        trade_id="FX-EURUSD-0001",
        rule_code="AMOUNT_MISMATCH",
        expected_amount=Decimal("110000.00"),
        actual_amount=Decimal("111000.00"),
        severity=DefectSeverity.CRITICAL,
        priority=DefectPriority.HIGH,
        status=DefectStatus.OPEN,
        initial_execution_id=execution_ids[0],
        latest_execution_id=execution_ids[-1],
        execution_ids=execution_ids,
        description=description,
    )


# ---------------------------------------------------------------------------
# RuntimeConfig, sesiones temporales y logging
# ---------------------------------------------------------------------------


@pytest.mark.req(
    "fase-3-interfaz-streamlit-y-demo:1.1",
    "fase-3-interfaz-streamlit-y-demo:1.2",
)
def test_resolve_runtime_config_defaults_and_modes(tmp_path: Path) -> None:
    default_cfg = resolve_runtime_config({}, project_root=tmp_path)
    assert default_cfg.storage_mode == "session_temp"
    assert default_cfg.data_dir is None
    assert default_cfg.default_tolerance == Decimal("0.01")
    assert default_cfg.warnings == ()

    local_default = resolve_runtime_config(
        {"FXQA_STORAGE_MODE": "local"},
        project_root=tmp_path,
    )
    assert local_default.storage_mode == "local"
    assert local_default.data_dir == (tmp_path / "data").resolve()
    assert local_default.warnings == ()

    custom_dir = tmp_path / "custom_data"
    local_custom = resolve_runtime_config(
        {
            "FXQA_STORAGE_MODE": " LOCAL ",
            "FXQA_DATA_DIR": str(custom_dir),
            "FXQA_DEFAULT_TOLERANCE": "0.05",
        },
        project_root=tmp_path,
    )
    assert local_custom.storage_mode == "local"
    assert local_custom.data_dir == custom_dir.resolve()
    assert local_custom.default_tolerance == Decimal("0.05")
    assert local_custom.warnings == ()


@pytest.mark.req(
    "fase-3-interfaz-streamlit-y-demo:1.4", "fase-3-interfaz-streamlit-y-demo:1.5"
)
def test_resolve_runtime_config_invalid_env_fallbacks_with_warnings(
    tmp_path: Path,
) -> None:
    long_bad_mode = "invalid_mode_" + "x" * 100
    cfg = resolve_runtime_config(
        {
            "FXQA_STORAGE_MODE": long_bad_mode,
            "FXQA_DEFAULT_TOLERANCE": "-5.00",
        },
        project_root=tmp_path,
    )
    assert cfg.storage_mode == "session_temp"
    assert cfg.data_dir is None
    assert cfg.default_tolerance == Decimal("0.01")
    assert len(cfg.warnings) == 2
    assert "FXQA_STORAGE_MODE" in cfg.warnings[0]
    assert "..." in cfg.warnings[0]
    assert "FXQA_DEFAULT_TOLERANCE" in cfg.warnings[1]


@pytest.mark.req(
    "fase-3-interfaz-streamlit-y-demo:1.1", "fase-3-interfaz-streamlit-y-demo:1.3"
)
def test_create_session_temp_dir_creates_distinct_prefixed_dirs(tmp_path: Path) -> None:
    dir_a = create_session_temp_dir(base_tmp=tmp_path)
    dir_b = create_session_temp_dir(base_tmp=tmp_path)
    assert dir_a.is_dir()
    assert dir_b.is_dir()
    assert dir_a != dir_b
    assert dir_a.name.startswith(SESSION_TEMP_PREFIX)
    assert dir_b.name.startswith(SESSION_TEMP_PREFIX)


@pytest.mark.req("fase-3-interfaz-streamlit-y-demo:9.4")
def test_configure_logging_is_idempotent_and_formatted() -> None:
    name = "fxqa.ui.test_idempotent_logger"
    logger_1 = configure_logging(name)
    handler_count = len(logger_1.handlers)
    logger_2 = configure_logging(name)
    assert logger_1 is logger_2
    assert len(logger_2.handlers) == handler_count == 1
    handler = logger_2.handlers[0]
    assert isinstance(handler, logging.StreamHandler)
    assert logger_2.propagate is False
    assert handler.formatter is not None
    assert handler.formatter._fmt == LOG_FORMAT
    record = logging.LogRecord(
        name=name,
        level=logging.ERROR,
        pathname=__file__,
        lineno=1,
        msg="evento-auditable",
        args=(),
        exc_info=None,
    )
    formatted = handler.format(record)
    parts = formatted.split(" | ")
    assert len(parts) == 4
    assert parts[1] == "ERROR"
    assert parts[2] == name
    assert parts[3] == "evento-auditable"


# ---------------------------------------------------------------------------
# Property 1: modo fail-safe ante cualquier valor ausente o desconocido
# ---------------------------------------------------------------------------


@pytest.mark.req(
    "fase-3-interfaz-streamlit-y-demo:1.1", "fase-3-interfaz-streamlit-y-demo:1.4"
)
def test_property_1_unknown_storage_mode_always_falls_back_to_session_temp(
    tmp_path: Path,
) -> None:
    rng = random.Random(20261129)
    alphabet = "abcdefghijklmnopqrstuvwxyz0123456789-_ /:"
    cases: list[dict[str, str]] = [
        {},
        {"FXQA_STORAGE_MODE": ""},
        {"FXQA_STORAGE_MODE": "   "},
        {"FXQA_STORAGE_MODE": "prod"},
        {"FXQA_STORAGE_MODE": "postgres"},
    ]
    for _ in range(30):
        token = "".join(rng.choices(alphabet, k=rng.randint(1, 80)))
        if token.strip().lower() in {"local", "session_temp", ""}:
            continue
        cases.append({"FXQA_STORAGE_MODE": token})

    for env in cases:
        cfg = resolve_runtime_config(env, project_root=tmp_path)
        assert cfg.storage_mode == "session_temp"
        assert cfg.data_dir is None
        raw = env.get("FXQA_STORAGE_MODE", "").strip()
        if raw:
            assert any("FXQA_STORAGE_MODE" in warning for warning in cfg.warnings)
        else:
            assert cfg.warnings == ()


# ---------------------------------------------------------------------------
# Property 2: tolerancia fail-safe y precisión textual Decimal exacta
# ---------------------------------------------------------------------------


@pytest.mark.req(
    "fase-3-interfaz-streamlit-y-demo:1.5",
    "fase-3-interfaz-streamlit-y-demo:5.5",
    "fase-3-interfaz-streamlit-y-demo:8.2",
    "fase-3-interfaz-streamlit-y-demo:NFR-5",
)
def test_property_2_invalid_tolerance_fallback_and_exact_decimal_formatting(
    tmp_path: Path,
) -> None:
    invalid_tolerances = [
        "abc",
        "-0.01",
        "-100",
        "NaN",
        "Infinity",
        "-Infinity",
        "1e500",
        "0.01 USD",
        "1" * 65,
    ]
    for bad_tol in invalid_tolerances:
        cfg = resolve_runtime_config(
            {"FXQA_DEFAULT_TOLERANCE": bad_tol},
            project_root=tmp_path,
        )
        assert cfg.default_tolerance == Decimal("0.01")
        assert any("FXQA_DEFAULT_TOLERANCE" in w for w in cfg.warnings)

    rng = random.Random(20261130)
    assert format_decimal(None) == "—"
    for _ in range(50):
        whole = rng.randint(1, 9_999_999)
        frac_digits = rng.randint(2, 6)
        frac = "".join(str(rng.randint(0, 9)) for _ in range(frac_digits))
        raw = f"{whole}.{frac}"
        dec = Decimal(raw)
        assert format_decimal(dec) == raw
        assert isinstance(format_decimal(dec), str)

    trade = _sample_trade(forward_rate=Decimal("1.104567"))
    row = trades_to_rows([trade])[0]
    assert row["Base Notional"] == "100000.00"
    assert row["Forward Rate"] == "1.104567"

    ev = build_execution_evidence(
        _sample_execution(
            status=ExecutionStatus.INVALID,
            rule_code="BR-09",
            difference=None,
            tolerance=None,
        )
    )
    assert ev["Expected Quote Amount"] == "110000.00"
    assert ev["Difference"] == "—"
    assert ev["Tolerance"] == "—"


# ---------------------------------------------------------------------------
# Presenters, disclaimer, filtros, evidencias y mapeo seguro de errores
# ---------------------------------------------------------------------------


@pytest.mark.req(
    "fase-3-interfaz-streamlit-y-demo:3.1",
    "fase-3-interfaz-streamlit-y-demo:3.2",
    "fase-3-interfaz-streamlit-y-demo:3.4",
)
def test_navigation_constants_and_disclaimer_honesty() -> None:
    assert NAV_VIEWS == (
        "Dashboard",
        "Trade Registration",
        "Testing Lab",
        "Defect Management",
        "Reports",
    )
    assert set(SUPPORTED_CURRENCY_OPTIONS) == SUPPORTED_CURRENCIES
    assert SUPPORTED_CURRENCY_OPTIONS[:2] == ("EUR", "USD")
    assert SIDE_OPTIONS == ("BUY_BASE", "SELL_BASE")

    temp_msg = build_disclaimer_text("session_temp")
    assert "sintéticos" in temp_msg.lower()
    assert "no está conectada a murex mx.3" in temp_msg.lower()
    assert "efímera" in temp_msg.lower()

    local_msg = build_disclaimer_text("local")
    assert "sintéticos" in local_msg.lower()
    assert "no está conectada a murex mx.3" in local_msg.lower()
    assert "efímera" not in local_msg.lower()


@pytest.mark.req(
    "fase-3-interfaz-streamlit-y-demo:4.2",
    "fase-3-interfaz-streamlit-y-demo:4.3",
    "fase-3-interfaz-streamlit-y-demo:4.4",
)
def test_format_pass_rate_severity_and_execution_rows() -> None:
    empty_metrics = DashboardMetrics(
        total_trades=0,
        total_executions=1,
        pass_count=0,
        fail_count=0,
        invalid_count=1,
        pass_rate=Decimal("0.00"),
        open_defects=0,
        in_progress_defects=0,
        resolved_defects=0,
        active_defects=0,
        severity_distribution=MappingProxyType(
            {
                DefectSeverity.CRITICAL: 0,
                DefectSeverity.HIGH: 0,
                DefectSeverity.MEDIUM: 0,
                DefectSeverity.LOW: 0,
            }
        ),
    )
    assert format_pass_rate(empty_metrics) == "N/A"

    non_empty_metrics = DashboardMetrics(
        total_trades=1,
        total_executions=2,
        pass_count=1,
        fail_count=1,
        invalid_count=0,
        pass_rate=Decimal("50.00"),
        open_defects=1,
        in_progress_defects=0,
        resolved_defects=0,
        active_defects=1,
        severity_distribution=MappingProxyType(
            {
                DefectSeverity.CRITICAL: 1,
                DefectSeverity.HIGH: 0,
                DefectSeverity.MEDIUM: 0,
                DefectSeverity.LOW: 0,
            }
        ),
    )
    assert format_pass_rate(non_empty_metrics) == "50.00 %"
    sev_rows = severity_distribution_rows(non_empty_metrics)
    assert [row["Severity"] for row in sev_rows] == [
        "CRITICAL",
        "HIGH",
        "MEDIUM",
        "LOW",
    ]
    assert sev_rows[0]["Count"] == 1

    executions = [
        _sample_execution(f"EXE-{idx:04d}")
        for idx in range(1, DASHBOARD_RECENT_LIMIT + 6)
    ]
    recent = executions_to_rows(
        executions,
        newest_first=True,
        limit=DASHBOARD_RECENT_LIMIT,
    )
    assert len(recent) == DASHBOARD_RECENT_LIMIT
    assert recent[0]["Execution ID"] == f"EXE-{DASHBOARD_RECENT_LIMIT + 5:04d}"
    assert recent[0]["Difference"] == "1000.00"
    assert recent[0]["Executed At (UTC)"].endswith("Z")
    assert format_timestamp_utc(None) == "—"


@pytest.mark.req(
    "fase-3-interfaz-streamlit-y-demo:6.2",
    "fase-3-interfaz-streamlit-y-demo:8.1",
    "fase-3-interfaz-streamlit-y-demo:8.2",
    "fase-3-interfaz-streamlit-y-demo:NFR-5",
)
def test_filters_evidence_defects_and_defect_outcome_classification() -> None:
    exe_fail = _sample_execution("EXE-0001", status=ExecutionStatus.FAIL)
    exe_pass = _sample_execution(
        "EXE-0002",
        trade_id="FX-GBPUSD-0002",
        status=ExecutionStatus.PASS,
        rule_code="BR-10",
        generated=Decimal("110000.00"),
        difference=Decimal("0.00"),
    )
    exe_invalid = _sample_execution(
        "EXE-0003",
        status=ExecutionStatus.INVALID,
        rule_code="BR-09",
        generated=Decimal("110000.00"),
        tolerance=None,
        difference=None,
        raw_input="amount=110000.00; tolerance=-1",
    )

    assert [
        e.execution_id
        for e in filter_executions(
            [exe_fail, exe_pass, exe_invalid],
            trade_id="FX-EURUSD-0001",
            status=ExecutionStatus.INVALID,
        )
    ] == ["EXE-0003"]

    ev = build_execution_evidence(exe_invalid)
    assert ev["Expected Quote Amount"] == "110000.00"
    assert ev["Tolerance"] == "—"
    assert ev["Difference"] == "—"
    assert ev["Raw Input"] == "amount=110000.00; tolerance=-1"
    assert ev["Executed At (UTC)"] == "2026-11-29T15:00:00Z"

    ev_no_raw = build_execution_evidence(exe_fail)
    assert "Raw Input" not in ev_no_raw

    cashflow = CashflowResult(
        expected_quote_amount=Decimal("110000.00"),
        receive_currency="EUR",
        receive_amount=Decimal("100000.00"),
        pay_currency="USD",
        pay_amount=Decimal("110000.00"),
    )
    new_defect = _sample_defect("DEF-0001", execution_ids=("EXE-0001",))
    res_new = ExecutionRunResult(
        execution=exe_fail,
        cashflow=cashflow,
        defect=new_defect,
    )
    msg_new = classify_defect_outcome(res_new)
    assert msg_new is not None
    assert "creó el defecto nuevo DEF-0001" in msg_new

    dedup_defect = _sample_defect("DEF-0001", execution_ids=("EXE-0001", "EXE-0004"))
    res_linked = ExecutionRunResult(
        execution=_sample_execution("EXE-0004"),
        cashflow=cashflow,
        defect=dedup_defect,
    )
    msg_linked = classify_defect_outcome(res_linked)
    assert msg_linked is not None
    assert "vinculó al defecto activo existente DEF-0001" in msg_linked

    res_none = ExecutionRunResult(execution=exe_pass, cashflow=cashflow, defect=None)
    assert classify_defect_outcome(res_none) is None

    defect_rows = defects_to_rows([new_defect])
    assert defect_rows[0]["Difference"] == "1000.00"
    assert defect_rows[0]["Description"] == "—"


@pytest.mark.req(
    "fase-3-interfaz-streamlit-y-demo:9.1",
    "fase-3-interfaz-streamlit-y-demo:9.2",
    "fase-3-interfaz-streamlit-y-demo:9.3",
    "fase-3-interfaz-streamlit-y-demo:9.4",
    "fase-3-interfaz-streamlit-y-demo:NFR-6",
)
def test_map_domain_error_actionable_and_hides_internal_details() -> None:
    corrupt_temp = map_domain_error(
        RepositoryCorruptionError(
            "Archivo JSON corrupto: [Errno 13] Permission denied: '/mount/src/secret/trades.json'"
        ),
        "session_temp",
    )
    assert "Restablecer datos de demo" in corrupt_temp
    assert "/mount/src/secret" not in corrupt_temp

    corrupt_local = map_domain_error(
        RepositoryCorruptionError(
            "Archivo JSON corrupto: [Errno 13] Permission denied: '/home/user/data/trades.json'"
        ),
        "local",
    )
    assert "sin sobrescribir" in corrupt_local
    assert "/home/user/data" not in corrupt_local

    # Escape Markdown para entradas controladas por el usuario
    raw_md = "FX` ![img](https://evil.tld) [clic](https://evil.tld) *bold* $100"
    escaped = escape_markdown(raw_md)
    assert r"\`" in escaped
    assert r"\!\[img\]\(https://evil.tld\)" in escaped
    assert r"\[clic\]\(https://evil.tld\)" in escaped
    assert r"\*bold\*" in escaped
    assert r"\$100" in escaped
    assert escape_markdown("FX-EURUSD-0001") == "FX-EURUSD-0001"

    limit_temp = map_domain_error(
        StorageLimitExceededError("Límite 500 alcanzado"),
        "session_temp",
    )
    assert "500" in limit_temp
    assert "Restablecer datos de demo" in limit_temp

    limit_local = map_domain_error(
        StorageLimitExceededError("Límite 500 alcanzado"),
        "local",
    )
    assert "500" in limit_local
    assert "Restablecer datos de demo" not in limit_local

    not_found = map_domain_error(TradeNotFoundError("FX-NO-EXISTE"), "session_temp")
    assert "No se registró ninguna ejecución" in not_found

    assert "inválida" in map_domain_error(
        InvalidDefectTransitionError("Transición inválida"),
        "session_temp",
    )
    assert "500" in map_domain_error(
        DefectValidationError("Supera 500"),
        "session_temp",
    )
    assert "DEF-9999" in map_domain_error(
        DefectNotFoundError("DEF-9999 no existe"),
        "session_temp",
    )
    assert "dominio" in map_domain_error(FXQAError("Error de dominio"), "session_temp")

    secret_path_exc = RuntimeError(
        "Traceback /home/secret/internal/path.py token=supersecret"
    )
    generic = map_domain_error(secret_path_exc, "session_temp")
    assert "/home/secret" not in generic
    assert "supersecret" not in generic
    assert "Traceback" not in generic
    assert "logs locales" in generic
