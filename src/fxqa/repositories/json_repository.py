"""Repositorio JSON atómico que implementa FXQARepository / RepositoryProtocol.

Garantiza:
- Escritura atómica (NamedTemporaryFile en el mismo directorio + flush + os.fsync + os.replace).
- Serialización exacta de Decimal como str (cero float en JSON, ADR-0003 / ADR-0005).
- Prevención de path traversal vía Path.resolve() (NFR-4).
- Guarda defensiva validate_trade() en save_trade() (0 trades inválidos en trades.json).
- Historial estrictamente append-only en executions.json con rechazo de execution_id duplicado.
- Semántica upsert determinista por defect_id en defects.json sin tope de inserción al actualizar.
"""

from __future__ import annotations

import json
import os
import re
import tempfile
from collections.abc import Sequence
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

from fxqa.domain.models import (
    DefectPriority,
    DefectSeverity,
    DefectStatus,
    DefectValidationError,
    DuplicateExecutionError,
    DuplicateTradeError,
    ExecutionStatus,
    ForwardSide,
    FXForwardTrade,
    InvalidDecimalInputError,
    InvalidExecutionError,
    InvalidTradeError,
    QADefect,
    RepositoryCorruptionError,
    StorageLimitExceededError,
    TradeSnapshot,
    ValidationExecution,
)
from fxqa.domain.rules import (
    MAX_RAW_INPUT_LENGTH,
    parse_decimal_input,
    require_finite_decimal,
    validate_trade,
)


class JsonRepository:
    """Implementación atómica en archivos JSON locales o de sesión efímera (ADR-0004/0006)."""

    TRADES_FILENAME = "trades.json"
    EXECUTIONS_FILENAME = "executions.json"
    DEFECTS_FILENAME = "defects.json"

    def __init__(self, base_dir: Path, max_records_per_file: int = 500) -> None:
        if max_records_per_file < 1:
            raise ValueError("max_records_per_file debe ser mayor o igual a 1.")
        self._base_dir: Path = Path(base_dir).resolve()
        self._max_records_per_file: int = max_records_per_file
        self._base_dir.mkdir(parents=True, exist_ok=True)

    @property
    def base_dir(self) -> Path:
        """Directorio base resuelto donde residen los archivos JSON."""
        return self._base_dir

    # ------------------------------------------------------------------
    # Infraestructura interna: rutas, lectura estricta, escritura atómica
    # ------------------------------------------------------------------

    def _resolve_store_path(self, filename: str) -> Path:
        """Resuelve la ruta de un archivo JSON garantizando confinamiento en base_dir."""
        if (
            not filename
            or "/" in filename
            or "\\" in filename
            or ".." in filename
            or Path(filename).is_absolute()
        ):
            raise ValueError(f"Nombre de archivo no permitido: {filename!r}")

        resolved = (self._base_dir / filename).resolve()
        if resolved.parent != self._base_dir or resolved.name != filename:
            raise ValueError(
                f"Ruta fuera del directorio base configurado: {filename!r}"
            )
        return resolved

    def _read_records(self, path: Path) -> list[dict[str, Any]]:
        """Lee una lista de objetos JSON; retorna [] si el archivo no existe."""
        self._base_dir.mkdir(parents=True, exist_ok=True)
        if not path.exists():
            return []

        try:
            raw_text = path.read_text(encoding="utf-8")
            parsed = json.loads(raw_text)
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise RepositoryCorruptionError(
                f"Archivo JSON corrupto o ilegible ({path.name}): {exc}"
            ) from exc

        if not isinstance(parsed, list) or not all(
            isinstance(item, dict) for item in parsed
        ):
            raise RepositoryCorruptionError(
                f"Esquema inválido en {path.name}: se esperaba una lista JSON de objetos."
            )
        return parsed

    def _atomic_write_records(self, path: Path, records: list[dict[str, Any]]) -> None:
        """Persiste atómicamente records en path sin corromper el archivo previo ante fallos."""
        self._base_dir.mkdir(parents=True, exist_ok=True)
        tmp_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=self._base_dir,
                prefix=f".{path.name}.",
                suffix=".tmp",
                delete=False,
            ) as tmp_file:
                tmp_path = Path(tmp_file.name)
                json.dump(records, tmp_file, ensure_ascii=False, indent=2)
                tmp_file.write("\n")
                tmp_file.flush()
                os.fsync(tmp_file.fileno())
            os.replace(tmp_path, path)
        except BaseException:
            if tmp_path is not None:
                try:
                    tmp_path.unlink(missing_ok=True)
                except OSError:
                    pass
            raise

    @staticmethod
    def _next_id(existing_ids: Sequence[str], prefix: str) -> str:
        """Genera el siguiente identificador secuencial determinista (<PREFIX>-NNNN)."""
        pattern = re.compile(rf"^{re.escape(prefix)}-(\d+)$")
        max_num = 0
        for eid in existing_ids:
            match = pattern.match(eid)
            if match:
                max_num = max(max_num, int(match.group(1)))
        return f"{prefix}-{max_num + 1:04d}"

    # ------------------------------------------------------------------
    # Serialización / deserialización estricta (ADR-0003 y ADR-0005)
    # ------------------------------------------------------------------

    @staticmethod
    def _require_str(record: dict[str, Any], key: str, source: str) -> str:
        value = record.get(key)
        if not isinstance(value, str):
            raise RepositoryCorruptionError(
                f"Campo '{key}' ausente o no textual en {source}."
            )
        return value

    @staticmethod
    def _require_decimal_str(record: dict[str, Any], key: str, source: str) -> Decimal:
        value = record.get(key)
        if not isinstance(value, str):
            raise RepositoryCorruptionError(
                f"Campo Decimal '{key}' debe ser string exacto en {source} "
                f"(se recibió {type(value).__name__})."
            )
        try:
            return parse_decimal_input(value, key)
        except InvalidDecimalInputError as exc:
            raise RepositoryCorruptionError(
                f"Campo Decimal '{key}' inválido en {source}: {exc.explanation}"
            ) from exc

    @classmethod
    def _optional_decimal_str(
        cls, record: dict[str, Any], key: str, source: str
    ) -> Decimal | None:
        if key not in record:
            raise RepositoryCorruptionError(
                f"Campo requerido '{key}' ausente en {source}."
            )
        if record[key] is None:
            return None
        return cls._require_decimal_str(record, key, source)

    @classmethod
    def _require_date(cls, record: dict[str, Any], key: str, source: str) -> date:
        raw = cls._require_str(record, key, source)
        try:
            return date.fromisoformat(raw)
        except ValueError as exc:
            raise RepositoryCorruptionError(
                f"Fecha ISO inválida en '{key}' de {source}: {raw!r}"
            ) from exc

    @classmethod
    def _require_utc_datetime(
        cls, record: dict[str, Any], key: str, source: str
    ) -> datetime:
        raw = cls._require_str(record, key, source)
        try:
            parsed = datetime.fromisoformat(raw)
        except ValueError as exc:
            raise RepositoryCorruptionError(
                f"Timestamp ISO inválido en '{key}' de {source}: {raw!r}"
            ) from exc
        if parsed.tzinfo is None or parsed.utcoffset() != timedelta(0):
            raise RepositoryCorruptionError(
                f"Timestamp '{key}' en {source} debe estar en UTC ('Z' o '+00:00'): {raw!r}"
            )
        return parsed.astimezone(UTC)

    @classmethod
    def _optional_utc_datetime(
        cls, record: dict[str, Any], key: str, source: str
    ) -> datetime | None:
        if key not in record or record[key] is None:
            return None
        return cls._require_utc_datetime(record, key, source)

    @staticmethod
    def _format_utc_datetime(value: datetime) -> str:
        return value.astimezone(UTC).isoformat().replace("+00:00", "Z")

    @staticmethod
    def _format_decimal_str(value: Decimal, field_name: str) -> str:
        return str(require_finite_decimal(value, field_name))

    @classmethod
    def _serialize_trade(cls, trade: FXForwardTrade) -> dict[str, Any]:
        return {
            "trade_id": trade.trade_id,
            "base_currency": trade.base_currency,
            "quote_currency": trade.quote_currency,
            "base_notional": cls._format_decimal_str(
                trade.base_notional, "base_notional"
            ),
            "forward_rate": cls._format_decimal_str(trade.forward_rate, "forward_rate"),
            "trade_date": trade.trade_date.isoformat(),
            "settlement_date": trade.settlement_date.isoformat(),
            "side": trade.side.value,
        }

    @classmethod
    def _deserialize_trade(cls, record: dict[str, Any]) -> FXForwardTrade:
        source = cls.TRADES_FILENAME
        side_raw = cls._require_str(record, "side", source)
        try:
            side = ForwardSide(side_raw)
        except ValueError as exc:
            raise RepositoryCorruptionError(
                f"ForwardSide inválido en {source}: {side_raw!r}"
            ) from exc

        trade = FXForwardTrade(
            trade_id=cls._require_str(record, "trade_id", source),
            base_currency=cls._require_str(record, "base_currency", source),
            quote_currency=cls._require_str(record, "quote_currency", source),
            base_notional=cls._require_decimal_str(record, "base_notional", source),
            forward_rate=cls._require_decimal_str(record, "forward_rate", source),
            trade_date=cls._require_date(record, "trade_date", source),
            settlement_date=cls._require_date(record, "settlement_date", source),
            side=side,
        )
        validation = validate_trade(trade)
        if not validation.is_valid:
            raise RepositoryCorruptionError(
                f"Trade inválido en {source} [{validation.rule_code}]: {validation.explanation}"
            )
        return trade

    @classmethod
    def _serialize_execution(cls, execution: ValidationExecution) -> dict[str, Any]:
        snap = execution.trade_snapshot
        return {
            "execution_id": execution.execution_id,
            "trade_id": execution.trade_id,
            "trade_snapshot": {
                "base_currency": snap.base_currency,
                "quote_currency": snap.quote_currency,
                "side": snap.side.value,
                "base_notional": cls._format_decimal_str(
                    snap.base_notional, "trade_snapshot.base_notional"
                ),
                "forward_rate": cls._format_decimal_str(
                    snap.forward_rate, "trade_snapshot.forward_rate"
                ),
            },
            "expected_quote_amount": cls._format_decimal_str(
                execution.expected_quote_amount, "expected_quote_amount"
            ),
            "system_generated_quote_amount": (
                None
                if execution.system_generated_quote_amount is None
                else cls._format_decimal_str(
                    execution.system_generated_quote_amount,
                    "system_generated_quote_amount",
                )
            ),
            "tolerance": (
                None
                if execution.tolerance is None
                else cls._format_decimal_str(execution.tolerance, "tolerance")
            ),
            "difference": (
                None
                if execution.difference is None
                else cls._format_decimal_str(execution.difference, "difference")
            ),
            "status": execution.status.value,
            "rule_code": execution.rule_code,
            "explanation": execution.explanation,
            "executed_at": cls._format_utc_datetime(execution.executed_at),
            "raw_input": execution.raw_input,
        }

    @classmethod
    def _deserialize_execution(cls, record: dict[str, Any]) -> ValidationExecution:
        source = cls.EXECUTIONS_FILENAME
        snap_raw = record.get("trade_snapshot")
        if not isinstance(snap_raw, dict):
            raise RepositoryCorruptionError(
                f"Campo 'trade_snapshot' ausente o no es objeto JSON en {source}."
            )

        snap_side_raw = cls._require_str(snap_raw, "side", f"{source}.trade_snapshot")
        try:
            snap_side = ForwardSide(snap_side_raw)
        except ValueError as exc:
            raise RepositoryCorruptionError(
                f"ForwardSide inválido en {source}.trade_snapshot: {snap_side_raw!r}"
            ) from exc

        snapshot = TradeSnapshot(
            base_currency=cls._require_str(
                snap_raw, "base_currency", f"{source}.trade_snapshot"
            ),
            quote_currency=cls._require_str(
                snap_raw, "quote_currency", f"{source}.trade_snapshot"
            ),
            side=snap_side,
            base_notional=cls._require_decimal_str(
                snap_raw, "base_notional", f"{source}.trade_snapshot"
            ),
            forward_rate=cls._require_decimal_str(
                snap_raw, "forward_rate", f"{source}.trade_snapshot"
            ),
        )

        status_raw = cls._require_str(record, "status", source)
        try:
            status = ExecutionStatus(status_raw)
        except ValueError as exc:
            raise RepositoryCorruptionError(
                f"ExecutionStatus inválido en {source}: {status_raw!r}"
            ) from exc

        raw_input = record.get("raw_input")
        if raw_input is not None and not isinstance(raw_input, str):
            raise RepositoryCorruptionError(
                f"Campo 'raw_input' inválido en {source}: debe ser str o null."
            )
        if raw_input is not None and len(raw_input) > MAX_RAW_INPUT_LENGTH:
            raise RepositoryCorruptionError(
                f"Campo 'raw_input' supera el máximo de {MAX_RAW_INPUT_LENGTH} caracteres en {source}."
            )

        try:
            return ValidationExecution(
                execution_id=cls._require_str(record, "execution_id", source),
                trade_id=cls._require_str(record, "trade_id", source),
                trade_snapshot=snapshot,
                expected_quote_amount=cls._require_decimal_str(
                    record, "expected_quote_amount", source
                ),
                system_generated_quote_amount=cls._optional_decimal_str(
                    record, "system_generated_quote_amount", source
                ),
                tolerance=cls._optional_decimal_str(record, "tolerance", source),
                difference=cls._optional_decimal_str(record, "difference", source),
                status=status,
                rule_code=cls._require_str(record, "rule_code", source),
                explanation=cls._require_str(record, "explanation", source),
                executed_at=cls._require_utc_datetime(record, "executed_at", source),
                raw_input=raw_input,
            )
        except InvalidExecutionError as exc:
            raise RepositoryCorruptionError(
                f"Registro de ejecución incoherente en {source}: {exc}"
            ) from exc

    @classmethod
    def _serialize_defect(cls, defect: QADefect) -> dict[str, Any]:
        return {
            "defect_id": defect.defect_id,
            "trade_id": defect.trade_id,
            "rule_code": defect.rule_code,
            "initial_execution_id": defect.initial_execution_id,
            "latest_execution_id": defect.latest_execution_id,
            "execution_ids": list(defect.execution_ids),
            "expected_amount": cls._format_decimal_str(
                defect.expected_amount, "expected_amount"
            ),
            "actual_amount": cls._format_decimal_str(
                defect.actual_amount, "actual_amount"
            ),
            "severity": defect.severity.value,
            "priority": defect.priority.value,
            "status": defect.status.value,
            "description": defect.description,
            "created_at": (
                None
                if defect.created_at is None
                else cls._format_utc_datetime(defect.created_at)
            ),
            "updated_at": (
                None
                if defect.updated_at is None
                else cls._format_utc_datetime(defect.updated_at)
            ),
        }

    @classmethod
    def _deserialize_defect(cls, record: dict[str, Any]) -> QADefect:
        source = cls.DEFECTS_FILENAME
        exec_ids_raw = record.get("execution_ids")
        if not isinstance(exec_ids_raw, list) or not all(
            isinstance(eid, str) for eid in exec_ids_raw
        ):
            raise RepositoryCorruptionError(
                f"Campo 'execution_ids' inválido en {source}: se esperaba lista de strings."
            )

        severity_raw = cls._require_str(record, "severity", source)
        priority_raw = cls._require_str(record, "priority", source)
        status_raw = cls._require_str(record, "status", source)
        try:
            severity = DefectSeverity(severity_raw)
            priority = DefectPriority(priority_raw)
            status = DefectStatus(status_raw)
        except ValueError as exc:
            raise RepositoryCorruptionError(
                f"Valor Enum de defecto inválido en {source}: {exc}"
            ) from exc

        description_raw = record.get("description", "")
        created_at = cls._optional_utc_datetime(record, "created_at", source)
        updated_at = cls._optional_utc_datetime(record, "updated_at", source)

        try:
            return QADefect(
                defect_id=cls._require_str(record, "defect_id", source),
                trade_id=cls._require_str(record, "trade_id", source),
                rule_code=cls._require_str(record, "rule_code", source),
                initial_execution_id=cls._require_str(
                    record, "initial_execution_id", source
                ),
                latest_execution_id=cls._require_str(
                    record, "latest_execution_id", source
                ),
                execution_ids=tuple(exec_ids_raw),
                expected_amount=cls._require_decimal_str(
                    record, "expected_amount", source
                ),
                actual_amount=cls._require_decimal_str(record, "actual_amount", source),
                severity=severity,
                priority=priority,
                status=status,
                description=description_raw,
                created_at=created_at,
                updated_at=updated_at,
            )
        except DefectValidationError as exc:
            raise RepositoryCorruptionError(
                f"Registro de defecto inválido en {source}: {exc}"
            ) from exc

    # ------------------------------------------------------------------
    # TradeRepository
    # ------------------------------------------------------------------

    def list_trades(self) -> list[FXForwardTrade]:
        """Retorna todas las operaciones FX Forward persistidas en trades.json."""
        path = self._resolve_store_path(self.TRADES_FILENAME)
        return [self._deserialize_trade(rec) for rec in self._read_records(path)]

    def get_trade(self, trade_id: str) -> FXForwardTrade | None:
        """Retorna el trade con el trade_id indicado o None si no existe."""
        for trade in self.list_trades():
            if trade.trade_id == trade_id:
                return trade
        return None

    def exists_trade_id(self, trade_id: str) -> bool:
        """Indica si el trade_id ya existe en trades.json."""
        return self.get_trade(trade_id) is not None

    def save_trade(self, trade: FXForwardTrade) -> FXForwardTrade:
        """Valida BR-01..BR-07, comprueba unicidad y tope de 500, y persiste atómicamente."""
        validation = validate_trade(trade)
        if not validation.is_valid:
            raise InvalidTradeError(validation.rule_code, validation.explanation)

        path = self._resolve_store_path(self.TRADES_FILENAME)
        existing_trades = [
            self._deserialize_trade(rec) for rec in self._read_records(path)
        ]

        if any(item.trade_id == trade.trade_id for item in existing_trades):
            raise DuplicateTradeError(
                f"Ya existe una operación registrada con trade_id={trade.trade_id!r} (BR-01)."
            )

        if len(existing_trades) >= self._max_records_per_file:
            raise StorageLimitExceededError(
                f"Se alcanzó el límite máximo de {self._max_records_per_file} registros "
                f"en {self.TRADES_FILENAME}."
            )

        updated = [*existing_trades, trade]
        self._atomic_write_records(path, [self._serialize_trade(t) for t in updated])
        return trade

    # ------------------------------------------------------------------
    # ExecutionRepository (estrictamente append-only)
    # ------------------------------------------------------------------

    def list_executions(self, trade_id: str | None = None) -> list[ValidationExecution]:
        """Lista ejecuciones en orden cronológico de inserción, filtrables por trade_id."""
        path = self._resolve_store_path(self.EXECUTIONS_FILENAME)
        executions = [
            self._deserialize_execution(rec) for rec in self._read_records(path)
        ]
        if trade_id is None:
            return executions
        return [exe for exe in executions if exe.trade_id == trade_id]

    def get_execution(self, execution_id: str) -> ValidationExecution | None:
        """Busca una ejecución por su execution_id; retorna None si no existe."""
        for execution in self.list_executions():
            if execution.execution_id == execution_id:
                return execution
        return None

    def append_execution(self, execution: ValidationExecution) -> ValidationExecution:
        """Agrega una ejecución al final de executions.json sin modificar registros previos."""
        path = self._resolve_store_path(self.EXECUTIONS_FILENAME)
        existing = [
            self._deserialize_execution(rec) for rec in self._read_records(path)
        ]

        if execution.execution_id == "":
            new_id = self._next_id([e.execution_id for e in existing], "EXE")
            to_store = replace(execution, execution_id=new_id)
        else:
            if any(e.execution_id == execution.execution_id for e in existing):
                raise DuplicateExecutionError(
                    f"Ya existe una ejecución con execution_id={execution.execution_id!r}."
                )
            to_store = execution

        if len(existing) >= self._max_records_per_file:
            raise StorageLimitExceededError(
                f"Se alcanzó el límite máximo de {self._max_records_per_file} registros "
                f"en {self.EXECUTIONS_FILENAME}."
            )

        updated = [*existing, to_store]
        self._atomic_write_records(
            path, [self._serialize_execution(e) for e in updated]
        )
        return to_store

    # ------------------------------------------------------------------
    # DefectRepository (upsert determinista por defect_id)
    # ------------------------------------------------------------------

    def list_defects(self, trade_id: str | None = None) -> list[QADefect]:
        """Lista defectos persistidos en defects.json, filtrables por trade_id."""
        path = self._resolve_store_path(self.DEFECTS_FILENAME)
        defects = [self._deserialize_defect(rec) for rec in self._read_records(path)]
        if trade_id is None:
            return defects
        return [defect for defect in defects if defect.trade_id == trade_id]

    def get_defect(self, defect_id: str) -> QADefect | None:
        """Busca un defecto por su defect_id; retorna None si no existe."""
        for defect in self.list_defects():
            if defect.defect_id == defect_id:
                return defect
        return None

    def save_defect(self, defect: QADefect) -> QADefect:
        """Upsert determinista por defect_id; el tope de 500 solo aplica a nuevas inserciones."""
        path = self._resolve_store_path(self.DEFECTS_FILENAME)
        existing = [self._deserialize_defect(rec) for rec in self._read_records(path)]

        if defect.defect_id == "":
            if len(existing) >= self._max_records_per_file:
                raise StorageLimitExceededError(
                    f"Se alcanzó el límite máximo de {self._max_records_per_file} registros "
                    f"en {self.DEFECTS_FILENAME}."
                )
            new_id = self._next_id([d.defect_id for d in existing], "DEF")
            to_store = replace(defect, defect_id=new_id)
            updated = [*existing, to_store]
        else:
            existing_index = next(
                (i for i, d in enumerate(existing) if d.defect_id == defect.defect_id),
                None,
            )
            if existing_index is not None:
                # Actualización in-place: NO aplica el límite de inserción de 500.
                to_store = defect
                updated = list(existing)
                updated[existing_index] = to_store
            else:
                if len(existing) >= self._max_records_per_file:
                    raise StorageLimitExceededError(
                        f"Se alcanzó el límite máximo de {self._max_records_per_file} registros "
                        f"en {self.DEFECTS_FILENAME}."
                    )
                to_store = defect
                updated = [*existing, to_store]

        self._atomic_write_records(path, [self._serialize_defect(d) for d in updated])
        return to_store

    # ------------------------------------------------------------------
    # ResettableRepository (vaciado atómico por archivo individual; R-1)
    # ------------------------------------------------------------------

    def clear_all(self) -> None:
        """Vacía cada archivo JSON individualmente de forma atómica (sujeto a R-1)."""
        for filename in (
            self.TRADES_FILENAME,
            self.EXECUTIONS_FILENAME,
            self.DEFECTS_FILENAME,
        ):
            path = self._resolve_store_path(filename)
            self._atomic_write_records(path, [])
