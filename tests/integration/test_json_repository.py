"""Pruebas de integración reales para JsonRepository sobre tmp_path (Fase 1).

Todos los tests de camino feliz ejecutan E/S real en disco sobre tmp_path sin mocks.
Únicamente los dos tests negativos de Property 6 (Req 5.4) inyectan OSError controlado
en os.fsync y os.replace para verificar limpieza de .tmp e integridad atómica.
"""

from __future__ import annotations

import json
import os
import random
import statistics
import sys
import time
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from fxqa.domain import (
    SUPPORTED_CURRENCIES,
    DefectPriority,
    DefectSeverity,
    DefectStatus,
    DuplicateExecutionError,
    DuplicateTradeError,
    ExecutionStatus,
    ForwardSide,
    FXForwardTrade,
    FXQARepository,
    InvalidDecimalInputError,
    InvalidTradeError,
    QADefect,
    RepositoryCorruptionError,
    RepositoryProtocol,
    ResettableRepository,
    StorageLimitExceededError,
    TradeSnapshot,
    ValidationExecution,
)
from fxqa.repositories import JsonRepository

REPO_ROOT = Path(__file__).resolve().parents[2]


def _make_trade(
    trade_id: str = "FX-2026-0001",
    *,
    base_currency: str = "EUR",
    quote_currency: str = "USD",
    base_notional: Decimal = Decimal("100000.00"),
    forward_rate: Decimal = Decimal("1.1000"),
    side: ForwardSide = ForwardSide.BUY_BASE,
) -> FXForwardTrade:
    return FXForwardTrade(
        trade_id=trade_id,
        base_currency=base_currency,
        quote_currency=quote_currency,
        base_notional=base_notional,
        forward_rate=forward_rate,
        trade_date=date(2026, 11, 28),
        settlement_date=date(2026, 12, 28),
        side=side,
    )


def _make_execution(
    execution_id: str = "",
    *,
    trade_id: str = "FX-2026-0001",
    status: ExecutionStatus = ExecutionStatus.FAIL,
    rule_code: str = "AMOUNT_MISMATCH",
    generated: Decimal | None = Decimal("111000.00"),
    tolerance: Decimal | None = Decimal("0.01"),
    difference: Decimal | None = Decimal("1000.00"),
    raw_input: str | None = None,
    minute_offset: int = 0,
) -> ValidationExecution:
    trade = _make_trade(trade_id=trade_id)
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
        explanation="Evidencia sintética de prueba.",
        executed_at=datetime(2026, 11, 28, 18, 0, 0, tzinfo=UTC)
        + timedelta(minutes=minute_offset),
        raw_input=raw_input,
    )


def _make_unicode_execution(
    index: int,
    *,
    execution_id: str = "",
    minute_offset: int = 0,
) -> ValidationExecution:
    """Construye una ejecución INVALID con texto Unicode en explanation y raw_input."""
    base = _make_execution(
        execution_id=execution_id,
        status=ExecutionStatus.INVALID,
        rule_code="BR-08",
        generated=None,
        tolerance=None,
        difference=None,
        raw_input=(
            f"entrada inválida #{index:03d} — ñandú café € 漢字 привет "
            f"مرحبا 🚀 cafe\u0301"
        ),
        minute_offset=minute_offset,
    )
    return replace(
        base,
        explanation=(
            f"Desviación detectada #{index:03d} — explicación ñandú café € 漢字 "
            f"привет e\u0301"
        ),
    )


def _make_defect(
    defect_id: str = "",
    *,
    trade_id: str = "FX-2026-0001",
    execution_ids: tuple[str, ...] = ("EXE-0001",),
    status: DefectStatus = DefectStatus.OPEN,
    severity: DefectSeverity = DefectSeverity.CRITICAL,
    priority: DefectPriority = DefectPriority.HIGH,
) -> QADefect:
    return QADefect(
        defect_id=defect_id,
        trade_id=trade_id,
        rule_code="AMOUNT_MISMATCH",
        initial_execution_id=execution_ids[0],
        latest_execution_id=execution_ids[-1],
        execution_ids=execution_ids,
        expected_amount=Decimal("110000.00"),
        actual_amount=Decimal("111000.00"),
        severity=severity,
        priority=priority,
        status=status,
    )


# ----------------------------------------------------------------------
# 6.3 Pruebas de integración reales (sin mocks en camino feliz)
# ----------------------------------------------------------------------


def _snapshot_data_dir() -> tuple[bool, list[tuple[str, int]]]:
    """Captura el estado previo de REPO_ROOT/data sin asumir que la carpeta no exista."""
    data_dir = REPO_ROOT / "data"
    if not data_dir.exists():
        return (False, [])
    entries = sorted((p.name, p.stat().st_mtime_ns) for p in data_dir.iterdir())
    return (True, entries)


@pytest.mark.req(
    "fase-1-dominio-y-persistencia:5.1",
    "fase-1-dominio-y-persistencia:7.3",
    "fase-1-dominio-y-persistencia:NFR-1",
    "fase-1-dominio-y-persistencia:NFR-3",
)
def test_json_repository_missing_files_returns_empty_and_creates_base_dir(
    tmp_path: Path,
) -> None:
    """Verifica inicialización automática de base_dir, listas [] y cumplimiento de Protocol."""
    data_before = _snapshot_data_dir()
    nested_dir = tmp_path / "nested" / "session_store"
    assert not nested_dir.exists()

    repo = JsonRepository(nested_dir)

    assert nested_dir.is_dir()
    assert repo.base_dir == nested_dir.resolve()
    assert isinstance(repo, FXQARepository)
    assert isinstance(repo, RepositoryProtocol)
    assert repo.list_trades() == []
    assert repo.list_executions() == []
    assert repo.list_defects() == []
    assert repo.get_trade("FX-NONE") is None
    assert repo.get_execution("EXE-9999") is None
    assert repo.get_defect("DEF-9999") is None
    assert repo.exists_trade_id("FX-NONE") is False
    assert _snapshot_data_dir() == data_before

    with pytest.raises(ValueError, match="max_records_per_file"):
        JsonRepository(tmp_path / "bad", max_records_per_file=0)


@pytest.mark.parametrize(
    ("filename", "corrupted_content"),
    [
        ("trades.json", "{json-truncado"),
        ("trades.json", json.dumps({"not": "a list"})),
        (
            "trades.json",
            json.dumps(
                [
                    {
                        "trade_id": "FX-1",
                        "base_currency": "EUR",
                        "quote_currency": "USD",
                        "base_notional": 100000.0,  # float prohibido en JSON
                        "forward_rate": "1.1000",
                        "trade_date": "2026-11-28",
                        "settlement_date": "2026-12-28",
                        "side": "BUY_BASE",
                    }
                ]
            ),
        ),
        (
            "trades.json",
            json.dumps(
                [
                    {
                        "trade_id": "FX-1",
                        "base_currency": "EUR",
                        "quote_currency": "USD",
                        "base_notional": "100000.00",
                        "forward_rate": "1.1000",
                        "trade_date": "2026-13-99",  # fecha inválida
                        "settlement_date": "2026-12-28",
                        "side": "BUY_BASE",
                    }
                ]
            ),
        ),
        (
            "trades.json",
            json.dumps(
                [
                    {
                        "trade_id": "FX-1",
                        "base_currency": "EUR",
                        "quote_currency": "USD",
                        "base_notional": "100000.00",
                        "forward_rate": "1.1000",
                        "trade_date": "2026-11-28",
                        "settlement_date": "2026-12-28",
                        "side": "UNKNOWN_SIDE",
                    }
                ]
            ),
        ),
        (
            "executions.json",
            json.dumps(
                [
                    {
                        "execution_id": "EXE-0001",
                        "trade_id": "FX-1",
                        "trade_snapshot": {
                            "base_currency": "EUR",
                            "quote_currency": "USD",
                            "side": "BUY_BASE",
                            "base_notional": "100000.00",
                            "forward_rate": "1.1000",
                        },
                        "expected_quote_amount": "110000.00",
                        "system_generated_quote_amount": "110000.00",
                        "tolerance": "0.01",
                        "difference": "0.00",
                        "status": "PASS",
                        "rule_code": "OK",
                        "explanation": "OK",
                        "executed_at": "2026-11-28T13:00:00-05:00",  # no UTC
                        "raw_input": None,
                    }
                ]
            ),
        ),
        (
            "executions.json",
            json.dumps(
                [
                    {
                        "execution_id": "EXE-0001",
                        "trade_id": "FX-1",
                        "trade_snapshot": {
                            "base_currency": "EUR",
                            "quote_currency": "USD",
                            "side": "BUY_BASE",
                            "base_notional": "100000.00",
                            "forward_rate": "1.1000",
                        },
                        "expected_quote_amount": "110000.00",
                        "system_generated_quote_amount": None,  # inválido en PASS
                        "tolerance": "0.01",
                        "difference": "0.00",
                        "status": "PASS",
                        "rule_code": "OK",
                        "explanation": "Incoherente",
                        "executed_at": "2026-11-28T18:00:00Z",
                        "raw_input": None,
                    }
                ]
            ),
        ),
        (
            "defects.json",
            json.dumps(
                [
                    {
                        "defect_id": "DEF-0001",
                        "trade_id": "FX-1",
                        "rule_code": "AMOUNT_MISMATCH",
                        "initial_execution_id": "EXE-0001",
                        "latest_execution_id": "EXE-0001",
                        "execution_ids": "EXE-0001",  # debe ser lista
                        "expected_amount": "110000.00",
                        "actual_amount": "111000.00",
                        "severity": "CRITICAL",
                        "priority": "HIGH",
                        "status": "OPEN",
                    }
                ]
            ),
        ),
    ],
)
@pytest.mark.req(
    "fase-1-dominio-y-persistencia:5.2",
    "fase-1-dominio-y-persistencia:7.3",
    "fase-1-dominio-y-persistencia:NFR-1",
)
def test_json_repository_corrupted_file_raises_without_overwriting(
    tmp_path: Path,
    filename: str,
    corrupted_content: str,
) -> None:
    """Verifica RepositoryCorruptionError sin sobrescribir ni destruir el JSON dañado."""
    repo = JsonRepository(tmp_path)
    target = tmp_path / filename
    target.write_text(corrupted_content, encoding="utf-8")

    with pytest.raises(RepositoryCorruptionError):
        if filename == "trades.json":
            repo.list_trades()
        elif filename == "executions.json":
            repo.list_executions()
        else:
            repo.list_defects()

    # El archivo dañado debe permanecer byte a byte intacto
    assert target.read_text(encoding="utf-8") == corrupted_content


@pytest.mark.req(
    "fase-1-dominio-y-persistencia:5.3",
    "fase-1-dominio-y-persistencia:6.3",
    "fase-1-dominio-y-persistencia:7.3",
    "fase-1-dominio-y-persistencia:NFR-1",
)
def test_json_repository_serializes_decimals_as_exact_strings_and_utc_z(
    tmp_path: Path,
) -> None:
    """Verifica serialización JSON exacta (Decimal->str, snapshot anidado, UTC 'Z' y '+00:00')."""
    repo = JsonRepository(tmp_path)
    trade = _make_trade(
        base_notional=Decimal("100000.00"), forward_rate=Decimal("1.102555")
    )
    repo.save_trade(trade)

    fail_exec = repo.append_execution(_make_execution())
    invalid_exec = repo.append_execution(
        _make_execution(
            status=ExecutionStatus.INVALID,
            rule_code="BR-08",
            generated=None,
            tolerance=None,
            difference=None,
            raw_input="not-a-decimal",
            minute_offset=5,
        )
    )
    defect = repo.save_defect(_make_defect(execution_ids=(fail_exec.execution_id,)))

    # Inspección directa del JSON crudo en disco (cero floats)
    raw_trades = json.loads((tmp_path / "trades.json").read_text(encoding="utf-8"))
    assert raw_trades[0]["base_notional"] == "100000.00"
    assert raw_trades[0]["forward_rate"] == "1.102555"
    assert isinstance(raw_trades[0]["base_notional"], str)
    assert isinstance(raw_trades[0]["forward_rate"], str)

    raw_execs = json.loads((tmp_path / "executions.json").read_text(encoding="utf-8"))
    assert isinstance(raw_execs[0]["trade_snapshot"], dict)
    assert raw_execs[0]["trade_snapshot"]["forward_rate"] == "1.1000"
    assert raw_execs[0]["executed_at"].endswith("Z")
    assert raw_execs[1]["system_generated_quote_amount"] is None
    assert raw_execs[1]["raw_input"] == "not-a-decimal"

    # Compatibilidad de lectura con "+00:00" además de "Z"
    raw_execs[0]["executed_at"] = raw_execs[0]["executed_at"].replace("Z", "+00:00")
    (tmp_path / "executions.json").write_text(json.dumps(raw_execs), encoding="utf-8")
    loaded_exec = repo.get_execution(fail_exec.execution_id)
    assert loaded_exec == fail_exec
    assert repo.get_execution(invalid_exec.execution_id) == invalid_exec

    raw_defects = json.loads((tmp_path / "defects.json").read_text(encoding="utf-8"))
    assert raw_defects[0]["expected_amount"] == "110000.00"
    assert raw_defects[0]["actual_amount"] == "111000.00"
    assert raw_defects[0]["execution_ids"] == ["EXE-0001"]
    assert repo.get_defect(defect.defect_id) == defect


@pytest.mark.req(
    "fase-1-dominio-y-persistencia:5.5",
    "fase-1-dominio-y-persistencia:7.3",
    "fase-1-dominio-y-persistencia:NFR-1",
)
def test_json_repository_rejects_invalid_trade_duplicates_and_storage_limit(
    tmp_path: Path,
) -> None:
    """Verifica guarda BR-01..BR-07, DuplicateTradeError y tope StorageLimitExceededError."""
    repo = JsonRepository(tmp_path, max_records_per_file=2)

    # 1) Guarda defensiva: trade inválido nunca se persiste
    bad_trade = _make_trade(base_currency="EUR", quote_currency="EUR")
    with pytest.raises(InvalidTradeError) as exc_info:
        repo.save_trade(bad_trade)
    assert exc_info.value.rule_code == "BR-02"
    assert not (tmp_path / "trades.json").exists()

    # 2) Duplicado BR-01 rechazado sin modificar archivo
    t1 = _make_trade("FX-0001")
    repo.save_trade(t1)
    assert repo.exists_trade_id("FX-0001") is True
    assert repo.get_trade("FX-0001") == t1
    with pytest.raises(DuplicateTradeError):
        repo.save_trade(t1)

    # 3) Tope de registros alcanzado en trades.json y executions.json
    repo.save_trade(_make_trade("FX-0002"))
    with pytest.raises(StorageLimitExceededError):
        repo.save_trade(_make_trade("FX-0003"))
    assert len(repo.list_trades()) == 2

    repo.append_execution(_make_execution())
    repo.append_execution(_make_execution(minute_offset=1))
    with pytest.raises(StorageLimitExceededError):
        repo.append_execution(_make_execution(minute_offset=2))
    assert len(repo.list_executions()) == 2


@pytest.mark.req(
    "fase-1-dominio-y-persistencia:6.1",
    "fase-1-dominio-y-persistencia:6.2",
    "fase-1-dominio-y-persistencia:7.3",
    "fase-1-dominio-y-persistencia:NFR-1",
)
def test_json_repository_executions_append_only_sequential_ids_and_trade_filter(
    tmp_path: Path,
) -> None:
    """Verifica IDs EXE-NNNN, DuplicateExecutionError y filtro cronológico por trade_id."""
    repo = JsonRepository(tmp_path)

    e1 = repo.append_execution(
        _make_execution(trade_id="FX-A", status=ExecutionStatus.FAIL, minute_offset=0)
    )
    e2 = repo.append_execution(
        _make_execution(
            trade_id="FX-B",
            status=ExecutionStatus.PASS,
            rule_code="OK",
            generated=Decimal("110000.00"),
            difference=Decimal("0.00"),
            minute_offset=1,
        )
    )
    e3 = repo.append_execution(
        _make_execution(
            execution_id="EXE-0005",
            trade_id="FX-A",
            status=ExecutionStatus.INVALID,
            rule_code="BR-09",
            generated=None,
            tolerance=None,
            difference=None,
            raw_input="-0.5",
            minute_offset=2,
        )
    )
    # Tras salto manual EXE-0005, el siguiente autogenerado debe ser EXE-0006
    e4 = repo.append_execution(
        _make_execution(
            trade_id="FX-A",
            status=ExecutionStatus.PASS,
            rule_code="OK",
            generated=Decimal("110000.00"),
            difference=Decimal("0.00"),
            minute_offset=3,
        )
    )

    assert [e1.execution_id, e2.execution_id, e3.execution_id, e4.execution_id] == [
        "EXE-0001",
        "EXE-0002",
        "EXE-0005",
        "EXE-0006",
    ]

    with pytest.raises(DuplicateExecutionError):
        repo.append_execution(_make_execution(execution_id="EXE-0001"))

    fx_a_history = repo.list_executions(trade_id="FX-A")
    assert fx_a_history == [e1, e3, e4]
    assert [e.status for e in fx_a_history] == [
        ExecutionStatus.FAIL,
        ExecutionStatus.INVALID,
        ExecutionStatus.PASS,
    ]


@pytest.mark.req(
    "fase-1-dominio-y-persistencia:6.3",
    "fase-1-dominio-y-persistencia:7.3",
    "fase-1-dominio-y-persistencia:NFR-1",
)
def test_json_repository_defect_upsert_and_update_at_500_record_boundary(
    tmp_path: Path,
) -> None:
    """Verifica upsert de QADefect incluyendo actualización in-place del defecto #500."""
    repo = JsonRepository(tmp_path, max_records_per_file=500)

    # Sembramos 499 defectos (DEF-0001..DEF-0499) y guardamos #500 con ID explícito nuevo
    seeded = [
        _make_defect(defect_id=f"DEF-{i:04d}", trade_id=f"FX-{i:04d}")
        for i in range(1, 500)
    ]
    repo._atomic_write_records(
        repo._resolve_store_path(JsonRepository.DEFECTS_FILENAME),
        [repo._serialize_defect(d) for d in seeded],
    )
    defect_500 = repo.save_defect(
        _make_defect(defect_id="DEF-0500", trade_id="FX-0500")
    )
    assert defect_500.defect_id == "DEF-0500"
    assert len(repo.list_defects()) == 500

    # Insertar un defecto #501 (autogenerado o con ID nuevo) debe fallar con StorageLimitExceededError
    with pytest.raises(StorageLimitExceededError):
        repo.save_defect(_make_defect(defect_id="", trade_id="FX-0501"))
    with pytest.raises(StorageLimitExceededError):
        repo.save_defect(_make_defect(defect_id="DEF-0501", trade_id="FX-0501"))

    # Actualizar in-place el defecto #500 DEBE funcionar sin duplicar ni chocar con el tope de 500
    updated_500 = replace(
        defect_500,
        latest_execution_id="EXE-0002",
        execution_ids=("EXE-0001", "EXE-0002"),
        status=DefectStatus.RESOLVED,
    )
    saved = repo.save_defect(updated_500)

    assert saved == updated_500
    assert len(repo.list_defects()) == 500
    assert repo.get_defect("DEF-0500") == updated_500
    assert repo.list_defects(trade_id="FX-0500") == [updated_500]


@pytest.mark.req(
    "fase-1-dominio-y-persistencia:6.4",
    "fase-1-dominio-y-persistencia:7.3",
    "fase-1-dominio-y-persistencia:NFR-1",
)
def test_json_repository_isolates_distinct_directories_for_local_and_session_temp(
    tmp_path: Path,
) -> None:
    """Verifica aislamiento total entre dos instancias de JsonRepository en directorios distintos."""
    repo_local = JsonRepository(tmp_path / "local_data")
    repo_session = JsonRepository(tmp_path / "session_temp")

    repo_local.save_trade(_make_trade("FX-LOCAL-1"))
    repo_session.save_trade(_make_trade("FX-SESSION-1"))

    assert [t.trade_id for t in repo_local.list_trades()] == ["FX-LOCAL-1"]
    assert [t.trade_id for t in repo_session.list_trades()] == ["FX-SESSION-1"]
    assert repo_local.get_trade("FX-SESSION-1") is None
    assert repo_session.get_trade("FX-LOCAL-1") is None


@pytest.mark.parametrize(
    "bad_filename",
    [
        "",
        "../trades.json",
        "../../etc/passwd",
        "/etc/passwd",
        "subdir/trades.json",
        "subdir\\trades.json",
    ],
)
@pytest.mark.req(
    "fase-1-dominio-y-persistencia:NFR-4",
    "fase-1-dominio-y-persistencia:7.3",
)
def test_json_repository_blocks_path_traversal_attempts(
    tmp_path: Path,
    bad_filename: str,
) -> None:
    """Verifica prevención de path traversal mediante Path.resolve() (NFR-4)."""
    repo = JsonRepository(tmp_path)

    with pytest.raises(ValueError):
        repo._resolve_store_path(bad_filename)


@pytest.mark.req(
    "fase-1-dominio-y-persistencia:NFR-2",
    "fase-1-dominio-y-persistencia:7.3",
)
def test_json_repository_500_records_read_and_atomic_write_latency(
    tmp_path: Path,
) -> None:
    """Verifica NFR-2 (mediana de 5 corridas): lectura 500 < 50 ms; fsync < 50 ms local / < 500 ms CI."""
    repo = JsonRepository(tmp_path, max_records_per_file=500)
    trades_495 = [_make_trade(f"FX-{i:04d}") for i in range(1, 496)]
    path = repo._resolve_store_path(JsonRepository.TRADES_FILENAME)
    repo._atomic_write_records(path, [repo._serialize_trade(t) for t in trades_495])

    # Mediana de 5 escrituras atómicas reales (registros #496..#500 con os.fsync)
    # para filtrar picos puntuales de commit del journal del sistema de archivos.
    write_samples_ms: list[float] = []
    for idx in range(496, 501):
        t0_write = time.perf_counter()
        repo.save_trade(_make_trade(f"FX-{idx:04d}"))
        write_samples_ms.append((time.perf_counter() - t0_write) * 1000.0)

    # Mediana de 5 lecturas completas de los 500 registros
    read_samples_ms: list[float] = []
    loaded: list[FXForwardTrade] = []
    for _ in range(5):
        t0_read = time.perf_counter()
        loaded = repo.list_trades()
        read_samples_ms.append((time.perf_counter() - t0_read) * 1000.0)

    median_read_ms = statistics.median(read_samples_ms)
    median_write_ms = statistics.median(write_samples_ms)

    assert len(loaded) == 500
    assert median_read_ms < 50.0, (
        f"Mediana de lectura de 500 registros excedió 50 ms: {median_read_ms:.2f} ms"
    )
    write_limit_ms = (
        500.0 if os.getenv("CI") else (150.0 if sys.gettrace() is not None else 50.0)
    )
    assert median_write_ms < write_limit_ms, (
        f"Mediana de escritura atómica con fsync excedió {write_limit_ms:.0f} ms: "
        f"{median_write_ms:.2f} ms"
    )


@pytest.mark.req(
    "fase-1-dominio-y-persistencia:5.3",
    "fase-1-dominio-y-persistencia:NFR-2",
    "fase-1-dominio-y-persistencia:7.3",
)
def test_json_repository_500_unicode_executions_roundtrip_and_latency(
    tmp_path: Path,
) -> None:
    """Verifica 500 ejecuciones con Unicode en explanation/raw_input sin escapes ni latencia NFR-2."""
    before_data = _snapshot_data_dir()
    repo = JsonRepository(tmp_path, max_records_per_file=500)
    executions_path = repo._resolve_store_path(JsonRepository.EXECUTIONS_FILENAME)

    seeded = [
        _make_unicode_execution(i, execution_id=f"EXE-{i:04d}", minute_offset=i)
        for i in range(1, 496)
    ]
    repo._atomic_write_records(
        executions_path, [repo._serialize_execution(e) for e in seeded]
    )

    # Registros #496..#500 por la API pública append_execution con fsync real
    write_samples_ms: list[float] = []
    expected_history = list(seeded)
    for idx in range(496, 501):
        candidate = _make_unicode_execution(idx, execution_id="", minute_offset=idx)
        t0_write = time.perf_counter()
        persisted = repo.append_execution(candidate)
        write_samples_ms.append((time.perf_counter() - t0_write) * 1000.0)
        assert persisted.execution_id == f"EXE-{idx:04d}"
        expected_history.append(persisted)

    read_samples_ms: list[float] = []
    loaded: list[ValidationExecution] = []
    for _ in range(5):
        t0_read = time.perf_counter()
        loaded = repo.list_executions()
        read_samples_ms.append((time.perf_counter() - t0_read) * 1000.0)

    assert len(loaded) == 500
    assert loaded == expected_history
    assert repo.get_execution("EXE-0500") == expected_history[-1]
    assert repo.list_executions(trade_id="FX-2026-0001") == expected_history

    # Inspección cruda: UTF-8 válido y Unicode literal (ensure_ascii=False, sin escapes)
    raw_text = executions_path.read_text(encoding="utf-8")
    raw_records = json.loads(raw_text)
    assert len(raw_records) == 500
    assert raw_records[0]["explanation"] == expected_history[0].explanation
    assert raw_records[0]["raw_input"] == expected_history[0].raw_input
    assert raw_records[-1]["explanation"] == expected_history[-1].explanation
    assert raw_records[-1]["raw_input"] == expected_history[-1].raw_input
    assert "ñandú" in raw_text
    assert "漢字" in raw_text
    assert "🚀" in raw_text
    assert "\\u00f1" not in raw_text

    median_read_ms = statistics.median(read_samples_ms)
    median_write_ms = statistics.median(write_samples_ms)
    assert median_read_ms < 50.0, (
        f"Mediana de lectura de 500 ejecuciones Unicode excedió 50 ms: "
        f"{median_read_ms:.2f} ms"
    )
    write_limit_ms = (
        500.0 if os.getenv("CI") else (150.0 if sys.gettrace() is not None else 50.0)
    )
    assert median_write_ms < write_limit_ms, (
        f"Mediana de escritura de 500 ejecuciones Unicode excedió "
        f"{write_limit_ms:.0f} ms: {median_write_ms:.2f} ms"
    )

    assert [p.name for p in tmp_path.iterdir()] == [JsonRepository.EXECUTIONS_FILENAME]
    assert _snapshot_data_dir() == before_data


# ----------------------------------------------------------------------
# 6.4 Property 4: Round-trip exacto y upsert determinista
# ----------------------------------------------------------------------


@pytest.mark.req(
    "fase-1-dominio-y-persistencia:5.3",
    "fase-1-dominio-y-persistencia:6.3",
    "fase-1-dominio-y-persistencia:6.4",
    "fase-1-dominio-y-persistencia:7.3",
)
def test_property_4_exact_decimal_round_trip_and_deterministic_defect_upsert(
    tmp_path: Path,
) -> None:
    """Property 4: round-trip exacto de Decimal/escala y upsert sin duplicados."""
    rng = random.Random(2026112904)
    repo_a = JsonRepository(tmp_path / "repo_a", max_records_per_file=30)
    repo_b = JsonRepository(tmp_path / "repo_b", max_records_per_file=30)

    currencies = sorted(SUPPORTED_CURRENCIES)
    for i in range(1, 31):
        base_ccy, quote_ccy = rng.sample(currencies, 2)
        notional = Decimal(f"{rng.randint(100, 999999)}.{rng.randint(0, 99):02d}")
        rate = Decimal(f"{rng.randint(0, 2)}.{rng.randint(1, 999999):06d}")
        side = rng.choice((ForwardSide.BUY_BASE, ForwardSide.SELL_BASE))
        trade = _make_trade(
            trade_id=f"FX-P4-{i:03d}",
            base_currency=base_ccy,
            quote_currency=quote_ccy,
            base_notional=notional,
            forward_rate=rate,
            side=side,
        )
        repo_a.save_trade(trade)
        reloaded = repo_a.get_trade(trade.trade_id)
        assert reloaded == trade
        assert reloaded is not None
        assert str(reloaded.base_notional) == str(trade.base_notional)
        assert str(reloaded.forward_rate) == str(trade.forward_rate)

        defect = repo_a.save_defect(
            _make_defect(
                defect_id="",
                trade_id=trade.trade_id,
                execution_ids=(f"EXE-{i:04d}",),
            )
        )
        assert defect.defect_id == f"DEF-{i:04d}"

    # Al tope de 30 defectos, actualizar repetidamente cualquier defecto existente no duplica
    for target_idx in (1, 15, 30):
        target_id = f"DEF-{target_idx:04d}"
        current = repo_a.get_defect(target_id)
        assert current is not None
        updated = replace(
            current,
            latest_execution_id="EXE-9999",
            execution_ids=(*current.execution_ids, "EXE-9999"),
            status=DefectStatus.RESOLVED,
        )
        repo_a.save_defect(updated)
        assert repo_a.get_defect(target_id) == updated
        assert len(repo_a.list_defects()) == 30

    # Aislamiento verificado: repo_b sigue completamente vacío
    assert repo_b.list_trades() == []
    assert repo_b.list_defects() == []


# ----------------------------------------------------------------------
# 6.5 Property 5: Monotonicidad append-only y unicidad de ejecuciones
# ----------------------------------------------------------------------


@pytest.mark.req(
    "fase-1-dominio-y-persistencia:6.1",
    "fase-1-dominio-y-persistencia:6.2",
    "fase-1-dominio-y-persistencia:7.3",
)
def test_property_5_execution_history_append_only_monotonicity_and_utc(
    tmp_path: Path,
) -> None:
    """Property 5: N appends conservan prefijo inmutable, orden cronológico, UTC y unicidad."""
    rng = random.Random(2026112905)
    repo = JsonRepository(tmp_path)
    expected_history: list[ValidationExecution] = []

    for step in range(40):
        trade_id = rng.choice(("FX-ALPHA", "FX-BETA", "FX-GAMMA"))
        status = rng.choice(
            (ExecutionStatus.PASS, ExecutionStatus.FAIL, ExecutionStatus.INVALID)
        )
        if status is ExecutionStatus.INVALID:
            candidate = _make_execution(
                execution_id="",
                trade_id=trade_id,
                status=ExecutionStatus.INVALID,
                rule_code="BR-08",
                generated=None,
                tolerance=None,
                difference=None,
                raw_input=f"bad-{step}",
                minute_offset=step,
            )
        elif status is ExecutionStatus.PASS:
            candidate = _make_execution(
                execution_id="",
                trade_id=trade_id,
                status=ExecutionStatus.PASS,
                rule_code="OK",
                generated=Decimal("110000.00"),
                tolerance=Decimal("0.01"),
                difference=Decimal("0.00"),
                minute_offset=step,
            )
        else:
            candidate = _make_execution(
                execution_id="",
                trade_id=trade_id,
                status=ExecutionStatus.FAIL,
                rule_code="AMOUNT_MISMATCH",
                generated=Decimal("111000.00"),
                tolerance=Decimal("0.01"),
                difference=Decimal("1000.00"),
                minute_offset=step,
            )

        persisted = repo.append_execution(candidate)
        expected_history.append(persisted)

        current_all = repo.list_executions()
        assert len(current_all) == step + 1
        # Ninguna ejecución anterior i < k cambió su contenido
        assert current_all == expected_history
        assert persisted.executed_at.tzinfo is UTC

    # Unicidad: re-insertar cualquier ID existente debe fallar con DuplicateExecutionError
    seen_ids = [e.execution_id for e in expected_history]
    assert len(set(seen_ids)) == 40
    for sample_id in (seen_ids[0], seen_ids[19], seen_ids[-1]):
        with pytest.raises(DuplicateExecutionError):
            repo.append_execution(_make_execution(execution_id=sample_id))

    # Filtro por trade_id preserva exactamente la subsecuencia cronológica
    for tid in ("FX-ALPHA", "FX-BETA", "FX-GAMMA"):
        assert repo.list_executions(trade_id=tid) == [
            e for e in expected_history if e.trade_id == tid
        ]


# ----------------------------------------------------------------------
# 6.6 Property 6: Integridad atómica (únicos 2 tests con inyección OSError)
# ----------------------------------------------------------------------


@pytest.mark.parametrize(
    "entity_kind",
    ["trades", "executions", "defects"],
)
@pytest.mark.req(
    "fase-1-dominio-y-persistencia:5.3",
    "fase-1-dominio-y-persistencia:5.4",
    "fase-1-dominio-y-persistencia:7.3",
)
def test_property_6_atomic_write_preserves_file_and_cleans_tmp_on_fsync_error(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    entity_kind: str,
) -> None:
    """Property 6 (a): fallo OSError durante os.fsync con .tmp abierto deja original intacto y 0 .tmp."""
    repo = JsonRepository(tmp_path)

    if entity_kind == "trades":
        repo.save_trade(_make_trade("FX-ORIG"))
        target = tmp_path / JsonRepository.TRADES_FILENAME
    elif entity_kind == "executions":
        repo.append_execution(_make_execution())
        target = tmp_path / JsonRepository.EXECUTIONS_FILENAME
    else:
        repo.save_defect(_make_defect())
        target = tmp_path / JsonRepository.DEFECTS_FILENAME

    original_bytes = target.read_bytes()

    def _failing_fsync(_fd: int) -> None:
        raise OSError("Fallo simulado en os.fsync")

    monkeypatch.setattr(os, "fsync", _failing_fsync)

    with pytest.raises(OSError, match="os.fsync"):
        if entity_kind == "trades":
            repo.save_trade(_make_trade("FX-NEW"))
        elif entity_kind == "executions":
            repo.append_execution(_make_execution(minute_offset=10))
        else:
            repo.save_defect(_make_defect(trade_id="FX-NEW"))

    assert target.read_bytes() == original_bytes
    assert [p.name for p in tmp_path.iterdir()] == [target.name]


@pytest.mark.parametrize(
    "entity_kind",
    ["trades", "executions", "defects"],
)
@pytest.mark.req(
    "fase-1-dominio-y-persistencia:5.3",
    "fase-1-dominio-y-persistencia:5.4",
    "fase-1-dominio-y-persistencia:7.3",
)
def test_property_6_atomic_write_preserves_file_and_cleans_tmp_on_replace_error(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    entity_kind: str,
) -> None:
    """Property 6 (b): fallo OSError en os.replace deja original intacto y 0 archivos .tmp."""
    repo = JsonRepository(tmp_path)

    if entity_kind == "trades":
        repo.save_trade(_make_trade("FX-ORIG"))
        target = tmp_path / JsonRepository.TRADES_FILENAME
    elif entity_kind == "executions":
        repo.append_execution(_make_execution())
        target = tmp_path / JsonRepository.EXECUTIONS_FILENAME
    else:
        repo.save_defect(_make_defect())
        target = tmp_path / JsonRepository.DEFECTS_FILENAME

    original_bytes = target.read_bytes()

    def _failing_replace(_src: Any, _dst: Any) -> None:
        raise OSError("Fallo simulado en os.replace")

    monkeypatch.setattr(os, "replace", _failing_replace)

    with pytest.raises(OSError, match="os.replace"):
        if entity_kind == "trades":
            repo.save_trade(_make_trade("FX-NEW"))
        elif entity_kind == "executions":
            repo.append_execution(_make_execution(minute_offset=10))
        else:
            repo.save_defect(_make_defect(trade_id="FX-NEW"))

    assert target.read_bytes() == original_bytes
    assert [p.name for p in tmp_path.iterdir()] == [target.name]


@pytest.mark.parametrize(
    "bad_decimal",
    [Decimal("NaN"), Decimal("Infinity"), 110000.0],
)
@pytest.mark.req(
    "fase-1-dominio-y-persistencia:5.3",
    "fase-1-dominio-y-persistencia:6.1",
    "fase-1-dominio-y-persistencia:6.3",
    "fase-1-dominio-y-persistencia:7.3",
)
def test_json_repository_rejects_non_finite_or_float_decimals_on_execution_and_defect_write(
    tmp_path: Path,
    bad_decimal: Any,
) -> None:
    """Verifica que append_execution y save_defect bloqueen float/NaN/Infinity antes de escribir."""
    repo = JsonRepository(tmp_path)

    bad_exec = _make_execution(generated=bad_decimal)
    with pytest.raises(InvalidDecimalInputError):
        repo.append_execution(bad_exec)
    assert not (tmp_path / JsonRepository.EXECUTIONS_FILENAME).exists()

    bad_defect = replace(_make_defect(), actual_amount=bad_decimal)
    with pytest.raises(InvalidDecimalInputError):
        repo.save_defect(bad_defect)
    assert not (tmp_path / JsonRepository.DEFECTS_FILENAME).exists()


@pytest.mark.req(
    "fase-2-servicios-de-aplicacion:4.1",
    "fase-2-servicios-de-aplicacion:4.2",
    "fase-2-servicios-de-aplicacion:5.4",
    "fase-2-servicios-de-aplicacion:7.3",
    "fase-2-servicios-de-aplicacion:NFR-3",
)
def test_json_repository_defect_metadata_roundtrip_and_phase1_backward_compat(
    tmp_path: Path,
) -> None:
    """Verifica round-trip de description/created_at/updated_at y lectura de JSON estilo Fase 1."""
    before_data = _snapshot_data_dir()
    repo = JsonRepository(tmp_path)

    created_utc = datetime(2026, 11, 29, 13, 0, 0, tzinfo=UTC)
    updated_utc = datetime(2026, 11, 29, 13, 5, 0, tzinfo=UTC)
    defect = QADefect(
        defect_id="",
        trade_id="FX-EURUSD-0001",
        rule_code="AMOUNT_MISMATCH",
        initial_execution_id="EXE-0001",
        latest_execution_id="EXE-0002",
        execution_ids=("EXE-0001", "EXE-0002"),
        expected_amount=Decimal("110000.00"),
        actual_amount=Decimal("111000.00"),
        severity=DefectSeverity.CRITICAL,
        priority=DefectPriority.HIGH,
        status=DefectStatus.IN_PROGRESS,
        description="Desviación de 1000.00 USD bajo investigación.",
        created_at=created_utc,
        updated_at=updated_utc,
    )
    saved = repo.save_defect(defect)
    reloaded = repo.get_defect(saved.defect_id)

    assert reloaded == saved
    assert reloaded is not None
    assert reloaded.description == "Desviación de 1000.00 USD bajo investigación."
    assert reloaded.created_at == created_utc
    assert reloaded.updated_at == updated_utc
    assert reloaded.difference == Decimal("1000.00")

    raw_json = json.loads(
        (tmp_path / JsonRepository.DEFECTS_FILENAME).read_text(encoding="utf-8")
    )
    assert raw_json[0]["created_at"].endswith("Z")
    assert raw_json[0]["updated_at"].endswith("Z")

    # Retrocompatibilidad: archivo defects.json de Fase 1 (solo 11 campos)
    legacy_dir = tmp_path / "legacy_phase1"
    legacy_dir.mkdir()
    legacy_record = {
        "defect_id": "DEF-0001",
        "trade_id": "FX-LEGACY-001",
        "rule_code": "AMOUNT_MISMATCH",
        "initial_execution_id": "EXE-0001",
        "latest_execution_id": "EXE-0001",
        "execution_ids": ["EXE-0001"],
        "expected_amount": "110000.00",
        "actual_amount": "111000.00",
        "severity": "CRITICAL",
        "priority": "HIGH",
        "status": "OPEN",
    }
    (legacy_dir / JsonRepository.DEFECTS_FILENAME).write_text(
        json.dumps([legacy_record]), encoding="utf-8"
    )
    legacy_repo = JsonRepository(legacy_dir)
    loaded_legacy = legacy_repo.get_defect("DEF-0001")
    assert loaded_legacy is not None
    assert loaded_legacy.description == ""
    assert loaded_legacy.created_at is None
    assert loaded_legacy.updated_at is None
    assert loaded_legacy.difference == Decimal("1000.00")
    assert _snapshot_data_dir() == before_data


@pytest.mark.parametrize(
    "corrupt_patch",
    [
        {"description": "X" * 501},
        {"description": 999},
        {"created_at": "2026-11-29T08:00:00-05:00"},
        {"updated_at": "not-a-timestamp"},
    ],
)
@pytest.mark.req(
    "fase-2-servicios-de-aplicacion:5.5",
    "fase-2-servicios-de-aplicacion:7.3",
    "fase-2-servicios-de-aplicacion:NFR-4",
)
def test_json_repository_translates_invalid_defect_metadata_to_corruption_error(
    tmp_path: Path,
    corrupt_patch: dict[str, Any],
) -> None:
    """Verifica que metadata corrupta en defects.json lance RepositoryCorruptionError sin sobrescribir."""
    base_record: dict[str, Any] = {
        "defect_id": "DEF-0001",
        "trade_id": "FX-EURUSD-0001",
        "rule_code": "AMOUNT_MISMATCH",
        "initial_execution_id": "EXE-0001",
        "latest_execution_id": "EXE-0001",
        "execution_ids": ["EXE-0001"],
        "expected_amount": "110000.00",
        "actual_amount": "111000.00",
        "severity": "CRITICAL",
        "priority": "HIGH",
        "status": "OPEN",
        "description": "",
        "created_at": None,
        "updated_at": None,
    }
    base_record.update(corrupt_patch)
    defects_path = tmp_path / JsonRepository.DEFECTS_FILENAME
    raw_content = json.dumps([base_record])
    defects_path.write_text(raw_content, encoding="utf-8")

    repo = JsonRepository(tmp_path)
    with pytest.raises(RepositoryCorruptionError):
        repo.list_defects()
    assert defects_path.read_text(encoding="utf-8") == raw_content


@pytest.mark.req(
    "fase-2-servicios-de-aplicacion:6.4",
    "fase-2-servicios-de-aplicacion:7.3",
    "fase-2-servicios-de-aplicacion:NFR-3",
)
def test_json_repository_clear_all_implements_resettable_protocol_atomically(
    tmp_path: Path,
) -> None:
    """Verifica que clear_all vacía trades/executions/defects sin .tmp residuales ni tocar data/."""
    before_data = _snapshot_data_dir()
    repo = JsonRepository(tmp_path)
    assert isinstance(repo, FXQARepository)
    assert isinstance(repo, ResettableRepository)

    repo.save_trade(_make_trade("FX-CLEAR-001"))
    repo.append_execution(_make_execution(trade_id="FX-CLEAR-001"))
    repo.save_defect(_make_defect(trade_id="FX-CLEAR-001"))

    assert len(repo.list_trades()) == 1
    assert len(repo.list_executions()) == 1
    assert len(repo.list_defects()) == 1

    repo.clear_all()

    assert repo.list_trades() == []
    assert repo.list_executions() == []
    assert repo.list_defects() == []
    assert sorted(p.name for p in tmp_path.iterdir()) == [
        JsonRepository.DEFECTS_FILENAME,
        JsonRepository.EXECUTIONS_FILENAME,
        JsonRepository.TRADES_FILENAME,
    ]

    # Tras clear_all los consecutivos vuelven limpiamente a EXE-0001 / DEF-0001
    exe = repo.append_execution(_make_execution(trade_id="FX-CLEAR-002"))
    defect = repo.save_defect(_make_defect(trade_id="FX-CLEAR-002"))
    assert exe.execution_id == "EXE-0001"
    assert defect.defect_id == "DEF-0001"
    assert _snapshot_data_dir() == before_data


@pytest.mark.req(
    "fase-2-servicios-de-aplicacion:3.3",
    "fase-2-servicios-de-aplicacion:7.3",
    "fase-2-servicios-de-aplicacion:NFR-4",
)
def test_json_repository_revalidates_trades_and_raw_input_cap_on_deserialize(
    tmp_path: Path,
) -> None:
    """Detecta trades.json o executions.json manipulados en disco sin sobrescribirlos."""
    trades_path = tmp_path / JsonRepository.TRADES_FILENAME
    bad_trade_raw = json.dumps(
        [
            {
                "trade_id": "FX-CORRUPT-01",
                "base_currency": "JPY",
                "quote_currency": "USD",
                "base_notional": "-10.00",
                "forward_rate": "1.1000",
                "trade_date": "2026-11-28",
                "settlement_date": "2027-02-28",
                "side": "BUY_BASE",
            }
        ]
    )
    trades_path.write_text(bad_trade_raw, encoding="utf-8")

    repo = JsonRepository(tmp_path)
    with pytest.raises(RepositoryCorruptionError, match="Trade inválido"):
        repo.list_trades()
    assert trades_path.read_text(encoding="utf-8") == bad_trade_raw

    execs_path = tmp_path / JsonRepository.EXECUTIONS_FILENAME
    bad_exec_raw = json.dumps(
        [
            {
                "execution_id": "EXE-0001",
                "trade_id": "FX-EURUSD-0001",
                "trade_snapshot": {
                    "base_currency": "EUR",
                    "quote_currency": "USD",
                    "side": "BUY_BASE",
                    "base_notional": "100000.00",
                    "forward_rate": "1.1000",
                },
                "expected_quote_amount": "110000.00",
                "system_generated_quote_amount": None,
                "tolerance": "0.01",
                "difference": None,
                "status": "INVALID",
                "rule_code": "BR-08",
                "explanation": "Entrada inválida.",
                "executed_at": "2026-11-29T15:00:00Z",
                "raw_input": "X" * 501,
            }
        ]
    )
    execs_path.write_text(bad_exec_raw, encoding="utf-8")

    with pytest.raises(RepositoryCorruptionError, match="raw_input"):
        repo.list_executions()
    assert execs_path.read_text(encoding="utf-8") == bad_exec_raw
