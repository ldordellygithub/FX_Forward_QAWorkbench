"""Pruebas unitarias para modelos inmutables, excepciones y puertos de dominio (Fase 1)."""

from __future__ import annotations

import ast
from dataclasses import FrozenInstanceError
from datetime import UTC, date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

import fxqa.domain as domain_pkg
from fxqa.domain import (
    MAX_DESCRIPTION_LENGTH,
    MAX_RAW_INPUT_LENGTH,
    CashflowResult,
    ComparisonResult,
    DefectNotFoundError,
    DefectPriority,
    DefectRepository,
    DefectSeverity,
    DefectStatus,
    DefectValidationError,
    DuplicateExecutionError,
    DuplicateTradeError,
    ExecutionRepository,
    ExecutionStatus,
    ForwardSide,
    FXForwardTrade,
    FXQAError,
    FXQARepository,
    InvalidDecimalInputError,
    InvalidDefectTransitionError,
    InvalidExecutionError,
    InvalidTradeError,
    QADefect,
    RepositoryCorruptionError,
    RepositoryProtocol,
    ResettableRepository,
    StorageLimitExceededError,
    TradeNotFoundError,
    TradeRepository,
    TradeSnapshot,
    ValidationExecution,
    ValidationResult,
)
from fxqa.domain import rules as domain_rules

REPO_ROOT = Path(__file__).resolve().parents[2]
DOMAIN_DIR = REPO_ROOT / "src" / "fxqa" / "domain"
FORBIDDEN_DOMAIN_IMPORTS = frozenset(
    {"streamlit", "json", "os", "pathlib", "tempfile", "services", "repositories"}
)


def _sample_trade() -> FXForwardTrade:
    return FXForwardTrade(
        trade_id="FX-2026-0001",
        base_currency="EUR",
        quote_currency="USD",
        base_notional=Decimal("100000.00"),
        forward_rate=Decimal("1.1000"),
        trade_date=date(2026, 11, 28),
        settlement_date=date(2026, 12, 28),
        side=ForwardSide.BUY_BASE,
    )


@pytest.mark.req(
    "fase-1-dominio-y-persistencia:1.1", "fase-1-dominio-y-persistencia:NFR-1"
)
def test_fx_forward_trade_is_immutable_with_decimal_fields() -> None:
    """Verifica que FXForwardTrade exponga sus 8 campos y sea inmutable."""
    trade = _sample_trade()

    assert trade.trade_id == "FX-2026-0001"
    assert trade.base_currency == "EUR"
    assert trade.quote_currency == "USD"
    assert trade.base_notional == Decimal("100000.00")
    assert trade.forward_rate == Decimal("1.1000")
    assert trade.trade_date == date(2026, 11, 28)
    assert trade.settlement_date == date(2026, 12, 28)
    assert trade.side is ForwardSide.BUY_BASE
    assert {s.value for s in ForwardSide} == {"BUY_BASE", "SELL_BASE"}
    assert {s.value for s in ExecutionStatus} == {"PASS", "FAIL", "INVALID"}

    with pytest.raises(FrozenInstanceError):
        trade.base_notional = Decimal("200000.00")  # type: ignore[misc]


@pytest.mark.req(
    "fase-1-dominio-y-persistencia:1.1", "fase-1-dominio-y-persistencia:NFR-1"
)
def test_domain_value_objects_and_exception_hierarchy() -> None:
    """Verifica dataclasses auxiliares inmutables y la jerarquía de excepciones FXQAError."""
    cashflow = CashflowResult(
        expected_quote_amount=Decimal("110000.00"),
        receive_currency="EUR",
        receive_amount=Decimal("100000.00"),
        pay_currency="USD",
        pay_amount=Decimal("110000.00"),
    )
    validation = ValidationResult(
        is_valid=True,
        status=ExecutionStatus.PASS,
        rule_code="OK",
        explanation="Contrato válido.",
    )
    comparison = ComparisonResult(
        status=ExecutionStatus.FAIL,
        rule_code="AMOUNT_MISMATCH",
        difference=Decimal("1000.00"),
        explanation="Desviación de USD 1000.00.",
    )

    assert cashflow.expected_quote_amount == Decimal("110000.00")
    assert validation.is_valid is True
    assert comparison.difference == Decimal("1000.00")

    with pytest.raises(FrozenInstanceError):
        cashflow.pay_amount = Decimal("0.00")  # type: ignore[misc]
    with pytest.raises(FrozenInstanceError):
        validation.is_valid = False  # type: ignore[misc]
    with pytest.raises(FrozenInstanceError):
        comparison.rule_code = "OK"  # type: ignore[misc]

    trade_err = InvalidTradeError("BR-04", "Base notional debe ser > 0.")
    assert isinstance(trade_err, FXQAError)
    assert trade_err.rule_code == "BR-04"
    assert trade_err.explanation == "Base notional debe ser > 0."
    assert str(trade_err) == "[BR-04] Base notional debe ser > 0."

    plain_trade_err = InvalidTradeError("", "Error sin código")
    assert plain_trade_err.rule_code == ""
    assert str(plain_trade_err) == "Error sin código"

    decimal_err = InvalidDecimalInputError("float prohibido")
    assert isinstance(decimal_err, InvalidTradeError)
    assert isinstance(decimal_err, FXQAError)
    assert decimal_err.rule_code == ""
    assert decimal_err.explanation == "float prohibido"

    for exc_cls in (
        InvalidExecutionError,
        DuplicateTradeError,
        DuplicateExecutionError,
        RepositoryCorruptionError,
        StorageLimitExceededError,
    ):
        assert issubclass(exc_cls, FXQAError)


@pytest.mark.req(
    "fase-1-dominio-y-persistencia:1.2", "fase-1-dominio-y-persistencia:NFR-1"
)
def test_validation_execution_stores_snapshot_and_enforces_utc() -> None:
    """Verifica que ValidationExecution registre snapshot de 5 campos y exija UTC."""
    trade = _sample_trade()
    snapshot = TradeSnapshot.from_trade(trade)
    now_utc = datetime(2026, 11, 28, 18, 0, 0, tzinfo=UTC)

    execution = ValidationExecution(
        execution_id="EXE-0001",
        trade_id=trade.trade_id,
        trade_snapshot=snapshot,
        expected_quote_amount=Decimal("110000.00"),
        system_generated_quote_amount=Decimal("111000.00"),
        tolerance=Decimal("0.01"),
        difference=Decimal("1000.00"),
        status=ExecutionStatus.FAIL,
        rule_code="AMOUNT_MISMATCH",
        explanation="Diferencia USD 1000.00 supera tolerancia USD 0.01.",
        executed_at=now_utc,
    )

    assert execution.execution_id == "EXE-0001"
    assert execution.trade_snapshot == TradeSnapshot(
        base_currency="EUR",
        quote_currency="USD",
        side=ForwardSide.BUY_BASE,
        base_notional=Decimal("100000.00"),
        forward_rate=Decimal("1.1000"),
    )
    assert str(execution.trade_snapshot.forward_rate) == "1.1000"
    assert execution.executed_at == now_utc
    assert execution.raw_input is None

    with pytest.raises(FrozenInstanceError):
        snapshot.base_currency = "GBP"  # type: ignore[misc]
    with pytest.raises(FrozenInstanceError):
        execution.status = ExecutionStatus.PASS  # type: ignore[misc]


@pytest.mark.req("fase-1-dominio-y-persistencia:1.2")
@pytest.mark.parametrize(
    "bad_dt",
    [
        datetime(2026, 11, 28, 18, 0, 0),  # naive sin tzinfo
        datetime(2026, 11, 28, 13, 0, 0, tzinfo=timezone(timedelta(hours=-5))),
        date(2026, 11, 28),  # date en lugar de datetime
    ],
)
def test_validation_execution_rejects_non_utc_executed_at(bad_dt: Any) -> None:
    """Verifica que ValidationExecution rechace fechas naive, no-UTC o no-datetime."""
    snapshot = TradeSnapshot.from_trade(_sample_trade())

    with pytest.raises(InvalidExecutionError, match="UTC"):
        ValidationExecution(
            execution_id="EXE-0001",
            trade_id="FX-2026-0001",
            trade_snapshot=snapshot,
            expected_quote_amount=Decimal("110000.00"),
            system_generated_quote_amount=Decimal("110000.00"),
            tolerance=Decimal("0.01"),
            difference=Decimal("0.00"),
            status=ExecutionStatus.PASS,
            rule_code="OK",
            explanation="Dentro de tolerancia.",
            executed_at=bad_dt,
        )


@pytest.mark.req(
    "fase-1-dominio-y-persistencia:1.3", "fase-1-dominio-y-persistencia:NFR-1"
)
def test_validation_execution_allows_nullables_and_raw_input_when_invalid() -> None:
    """Verifica que campos nulables y raw_input se admitan con status INVALID."""
    snapshot = TradeSnapshot.from_trade(_sample_trade())
    now_utc = datetime(2026, 11, 28, 18, 5, 0, tzinfo=UTC)

    invalid_exec = ValidationExecution(
        execution_id="EXE-0002",
        trade_id="FX-2026-0001",
        trade_snapshot=snapshot,
        expected_quote_amount=Decimal("110000.00"),
        system_generated_quote_amount=None,
        tolerance=None,
        difference=None,
        status=ExecutionStatus.INVALID,
        rule_code="BR-08",
        explanation="Importe generado no numérico.",
        executed_at=now_utc,
        raw_input="abc-not-a-number",
    )
    assert invalid_exec.system_generated_quote_amount is None
    assert invalid_exec.tolerance is None
    assert invalid_exec.difference is None
    assert invalid_exec.raw_input == "abc-not-a-number"


@pytest.mark.req(
    "fase-1-dominio-y-persistencia:1.3", "fase-1-dominio-y-persistencia:NFR-1"
)
@pytest.mark.parametrize("status", [ExecutionStatus.PASS, ExecutionStatus.FAIL])
@pytest.mark.parametrize(
    "missing_field",
    ["system_generated_quote_amount", "tolerance", "difference"],
)
def test_validation_execution_rejects_each_null_field_when_not_invalid(
    status: ExecutionStatus,
    missing_field: str,
) -> None:
    """Verifica rechazo individual de cada campo nulable cuando status es PASS o FAIL."""
    snapshot = TradeSnapshot.from_trade(_sample_trade())
    now_utc = datetime(2026, 11, 28, 18, 5, 0, tzinfo=UTC)
    amounts: dict[str, Decimal | None] = {
        "system_generated_quote_amount": Decimal("110000.00"),
        "tolerance": Decimal("0.01"),
        "difference": Decimal("0.00"),
    }
    amounts[missing_field] = None

    with pytest.raises(InvalidExecutionError, match=missing_field):
        ValidationExecution(
            execution_id="EXE-0003",
            trade_id="FX-2026-0001",
            trade_snapshot=snapshot,
            expected_quote_amount=Decimal("110000.00"),
            system_generated_quote_amount=amounts["system_generated_quote_amount"],
            tolerance=amounts["tolerance"],
            difference=amounts["difference"],
            status=status,
            rule_code="OK" if status is ExecutionStatus.PASS else "AMOUNT_MISMATCH",
            explanation="Inválido por campo faltante.",
            executed_at=now_utc,
        )


@pytest.mark.req(
    "fase-1-dominio-y-persistencia:1.4", "fase-1-dominio-y-persistencia:NFR-1"
)
def test_qa_defect_is_immutable_with_execution_ids_tuple() -> None:
    """Verifica que QADefect modele todos sus campos requeridos y tuple inmutable."""
    defect = QADefect(
        defect_id="DEF-0001",
        trade_id="FX-2026-0001",
        rule_code="AMOUNT_MISMATCH",
        initial_execution_id="EXE-0001",
        latest_execution_id="EXE-0002",
        execution_ids=("EXE-0001", "EXE-0002"),
        expected_amount=Decimal("110000.00"),
        actual_amount=Decimal("111000.00"),
        severity=DefectSeverity.CRITICAL,
        priority=DefectPriority.HIGH,
        status=DefectStatus.OPEN,
    )

    assert defect.defect_id == "DEF-0001"
    assert defect.execution_ids == ("EXE-0001", "EXE-0002")
    assert isinstance(defect.execution_ids, tuple)
    assert defect.severity is DefectSeverity.CRITICAL
    assert defect.priority is DefectPriority.HIGH
    assert defect.status is DefectStatus.OPEN
    assert {s.value for s in DefectSeverity} == {"CRITICAL", "HIGH", "MEDIUM", "LOW"}
    assert {p.value for p in DefectPriority} == {"HIGH", "MEDIUM", "LOW"}
    assert {s.value for s in DefectStatus} == {"OPEN", "IN_PROGRESS", "RESOLVED"}

    with pytest.raises(FrozenInstanceError):
        defect.status = DefectStatus.RESOLVED  # type: ignore[misc]


@pytest.mark.req(
    "fase-1-dominio-y-persistencia:1.5", "fase-1-dominio-y-persistencia:NFR-1"
)
def test_repository_protocols_structural_subtyping_and_domain_exports() -> None:
    """Verifica protocolos segregados, alias RepositoryProtocol y re-exportación pública."""

    class InMemoryStubRepository:
        def list_trades(self) -> list[FXForwardTrade]:
            return []

        def get_trade(self, trade_id: str) -> FXForwardTrade | None:
            return None

        def exists_trade_id(self, trade_id: str) -> bool:
            return False

        def save_trade(self, trade: FXForwardTrade) -> FXForwardTrade:
            return trade

        def list_executions(
            self, trade_id: str | None = None
        ) -> list[ValidationExecution]:
            return []

        def get_execution(self, execution_id: str) -> ValidationExecution | None:
            return None

        def append_execution(
            self, execution: ValidationExecution
        ) -> ValidationExecution:
            return execution

        def list_defects(self, trade_id: str | None = None) -> list[QADefect]:
            return []

        def get_defect(self, defect_id: str) -> QADefect | None:
            return None

        def save_defect(self, defect: QADefect) -> QADefect:
            return defect

    class IncompleteStub:
        def list_trades(self) -> list[FXForwardTrade]:
            return []

    stub = InMemoryStubRepository()
    assert RepositoryProtocol is FXQARepository
    assert isinstance(stub, TradeRepository)
    assert isinstance(stub, ExecutionRepository)
    assert isinstance(stub, DefectRepository)
    assert isinstance(stub, FXQARepository)
    assert isinstance(stub, RepositoryProtocol)
    assert not isinstance(IncompleteStub(), TradeRepository)
    assert not isinstance(IncompleteStub(), RepositoryProtocol)

    for symbol in (
        "FXForwardTrade",
        "ValidationExecution",
        "QADefect",
        "TradeRepository",
        "ExecutionRepository",
        "DefectRepository",
        "FXQARepository",
        "RepositoryProtocol",
    ):
        assert symbol in domain_pkg.__all__
        assert hasattr(domain_pkg, symbol)


@pytest.mark.req(
    "fase-1-dominio-y-persistencia:1.5",
    "fase-1-dominio-y-persistencia:NFR-1",
    "fase-1-dominio-y-persistencia:NFR-3",
)
def test_domain_package_modules_use_only_pure_stdlib_imports() -> None:
    """Verifica vía AST que ningún módulo de src/fxqa/domain/ importa UI, I/O ni otras capas."""
    domain_files = sorted(DOMAIN_DIR.glob("*.py"))
    scanned_names = {py_file.name for py_file in domain_files}
    assert {"__init__.py", "models.py", "ports.py", "rules.py", "cashflow.py"}.issubset(
        scanned_names
    )

    for py_file in domain_files:
        tree = ast.parse(py_file.read_text(encoding="utf-8"))
        imported_roots: set[str] = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    imported_roots.update(alias.name.split("."))
            elif isinstance(node, ast.ImportFrom):
                if node.module:
                    imported_roots.update(node.module.split("."))
                for alias in node.names:
                    imported_roots.update(alias.name.split("."))

        forbidden_found = imported_roots & FORBIDDEN_DOMAIN_IMPORTS
        assert not forbidden_found, (
            f"Imports prohibidos en {py_file.name}: {sorted(forbidden_found)}"
        )


@pytest.mark.req(
    "fase-2-servicios-de-aplicacion:3.1",
    "fase-2-servicios-de-aplicacion:4.1",
    "fase-2-servicios-de-aplicacion:5.3",
    "fase-2-servicios-de-aplicacion:5.4",
    "fase-2-servicios-de-aplicacion:5.5",
    "fase-2-servicios-de-aplicacion:6.4",
    "fase-2-servicios-de-aplicacion:NFR-3",
    "fase-2-servicios-de-aplicacion:NFR-4",
)
def test_phase2_domain_extensions_exceptions_constants_and_resettable_protocol() -> (
    None
):
    """Verifica nuevas excepciones, constantes de tope 500, ResettableRepository y exports."""
    for exc_cls in (
        TradeNotFoundError,
        DefectNotFoundError,
        InvalidDefectTransitionError,
        DefectValidationError,
    ):
        assert issubclass(exc_cls, FXQAError)
        assert exc_cls.__name__ in domain_pkg.__all__

    assert MAX_RAW_INPUT_LENGTH == 500
    assert MAX_DESCRIPTION_LENGTH == 500
    assert domain_rules.MAX_RAW_INPUT_LENGTH == 500
    assert domain_rules.MAX_DESCRIPTION_LENGTH == 500

    class ResettableStub:
        def clear_all(self) -> None:
            return None

    class NonResettableStub:
        pass

    assert isinstance(ResettableStub(), ResettableRepository)
    assert not isinstance(NonResettableStub(), ResettableRepository)
    assert "ResettableRepository" in domain_pkg.__all__
    assert domain_pkg.__all__ == sorted(
        domain_pkg.__all__, key=lambda s: (s.isupper() is False, s)
    )


@pytest.mark.req(
    "fase-2-servicios-de-aplicacion:4.1",
    "fase-2-servicios-de-aplicacion:5.4",
    "fase-2-servicios-de-aplicacion:5.5",
    "fase-2-servicios-de-aplicacion:NFR-4",
)
def test_qa_defect_optional_metadata_difference_and_validation_guards() -> None:
    """Verifica defaults retrocompatibles, difference cuantizado 0.01 y guardas de QADefect."""
    ts_utc = datetime(2026, 11, 29, 12, 30, 0, tzinfo=UTC)
    defect = QADefect(
        defect_id="DEF-0001",
        trade_id="FX-EURUSD-0001",
        rule_code="AMOUNT_MISMATCH",
        initial_execution_id="EXE-0001",
        latest_execution_id="EXE-0001",
        execution_ids=("EXE-0001",),
        expected_amount=Decimal("110000.00"),
        actual_amount=Decimal("111000.005"),
        severity=DefectSeverity.CRITICAL,
        priority=DefectPriority.HIGH,
        status=DefectStatus.OPEN,
        description="A" * 500,
        created_at=ts_utc,
        updated_at=ts_utc,
    )

    # 111000.005 - 110000.00 = 1000.005 -> ROUND_HALF_UP a 0.01 => 1000.01
    assert defect.difference == Decimal("1000.01")
    assert defect.description == "A" * 500
    assert defect.created_at == ts_utc
    assert defect.updated_at == ts_utc

    with pytest.raises(DefectValidationError, match="description"):
        QADefect(
            defect_id="DEF-0002",
            trade_id="FX-EURUSD-0001",
            rule_code="AMOUNT_MISMATCH",
            initial_execution_id="EXE-0001",
            latest_execution_id="EXE-0001",
            execution_ids=("EXE-0001",),
            expected_amount=Decimal("110000.00"),
            actual_amount=Decimal("111000.00"),
            severity=DefectSeverity.CRITICAL,
            priority=DefectPriority.HIGH,
            status=DefectStatus.OPEN,
            description="B" * 501,
        )

    with pytest.raises(DefectValidationError, match="description"):
        QADefect(
            defect_id="DEF-0003",
            trade_id="FX-EURUSD-0001",
            rule_code="AMOUNT_MISMATCH",
            initial_execution_id="EXE-0001",
            latest_execution_id="EXE-0001",
            execution_ids=("EXE-0001",),
            expected_amount=Decimal("110000.00"),
            actual_amount=Decimal("111000.00"),
            severity=DefectSeverity.CRITICAL,
            priority=DefectPriority.HIGH,
            status=DefectStatus.OPEN,
            description=123,  # type: ignore[arg-type]
        )

    naive_dt = datetime(2026, 11, 29, 12, 30, 0)
    non_utc_dt = datetime(2026, 11, 29, 7, 30, 0, tzinfo=timezone(timedelta(hours=-5)))
    for bad_field, bad_ts in (("created_at", naive_dt), ("updated_at", non_utc_dt)):
        kwargs: dict[str, Any] = {bad_field: bad_ts}
        with pytest.raises(DefectValidationError, match=bad_field):
            QADefect(
                defect_id="DEF-0004",
                trade_id="FX-EURUSD-0001",
                rule_code="AMOUNT_MISMATCH",
                initial_execution_id="EXE-0001",
                latest_execution_id="EXE-0001",
                execution_ids=("EXE-0001",),
                expected_amount=Decimal("110000.00"),
                actual_amount=Decimal("111000.00"),
                severity=DefectSeverity.CRITICAL,
                priority=DefectPriority.HIGH,
                status=DefectStatus.OPEN,
                **kwargs,
            )

    bad_amount_defect = QADefect(
        defect_id="DEF-0005",
        trade_id="FX-EURUSD-0001",
        rule_code="AMOUNT_MISMATCH",
        initial_execution_id="EXE-0001",
        latest_execution_id="EXE-0001",
        execution_ids=("EXE-0001",),
        expected_amount=Decimal("NaN"),
        actual_amount=Decimal("111000.00"),
        severity=DefectSeverity.CRITICAL,
        priority=DefectPriority.HIGH,
        status=DefectStatus.OPEN,
    )
    with pytest.raises(InvalidDecimalInputError, match="expected_amount"):
        _ = bad_amount_defect.difference

    extreme_defect = QADefect(
        defect_id="DEF-0006",
        trade_id="FX-EURUSD-0001",
        rule_code="AMOUNT_MISMATCH",
        initial_execution_id="EXE-0001",
        latest_execution_id="EXE-0001",
        execution_ids=("EXE-0001",),
        expected_amount=Decimal("1e30"),
        actual_amount=Decimal(0),
        severity=DefectSeverity.CRITICAL,
        priority=DefectPriority.HIGH,
        status=DefectStatus.OPEN,
    )
    with pytest.raises(InvalidDecimalInputError, match="precisión decimal"):
        _ = extreme_defect.difference
