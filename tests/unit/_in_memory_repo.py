"""Repositorio en memoria puro para pruebas unitarias de servicios (0 I/O de disco)."""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import replace

from fxqa.domain import (
    DuplicateExecutionError,
    DuplicateTradeError,
    FXForwardTrade,
    InvalidTradeError,
    QADefect,
    StorageLimitExceededError,
    ValidationExecution,
    validate_trade,
)


class InMemoryFXQARepository:
    """Implementa FXQARepository y ResettableRepository en memoria sin I/O."""

    def __init__(self, max_records: int = 500) -> None:
        self._max_records = max_records
        self._trades: list[FXForwardTrade] = []
        self._executions: list[ValidationExecution] = []
        self._defects: list[QADefect] = []

    @staticmethod
    def _next_id(existing_ids: Sequence[str], prefix: str) -> str:
        pattern = re.compile(rf"^{re.escape(prefix)}-(\d+)$")
        max_num = 0
        for item_id in existing_ids:
            match = pattern.match(item_id)
            if match:
                max_num = max(max_num, int(match.group(1)))
        return f"{prefix}-{max_num + 1:04d}"

    def list_trades(self) -> list[FXForwardTrade]:
        return list(self._trades)

    def get_trade(self, trade_id: str) -> FXForwardTrade | None:
        for trade in self._trades:
            if trade.trade_id == trade_id:
                return trade
        return None

    def exists_trade_id(self, trade_id: str) -> bool:
        return self.get_trade(trade_id) is not None

    def save_trade(self, trade: FXForwardTrade) -> FXForwardTrade:
        validation = validate_trade(trade)
        if not validation.is_valid:
            raise InvalidTradeError(validation.rule_code, validation.explanation)
        if self.exists_trade_id(trade.trade_id):
            raise DuplicateTradeError(
                f"Ya existe una operación registrada con trade_id={trade.trade_id!r} (BR-01)."
            )
        if len(self._trades) >= self._max_records:
            raise StorageLimitExceededError(
                f"Se alcanzó el límite máximo de {self._max_records} trades."
            )
        self._trades.append(trade)
        return trade

    def list_executions(self, trade_id: str | None = None) -> list[ValidationExecution]:
        if trade_id is None:
            return list(self._executions)
        return [exe for exe in self._executions if exe.trade_id == trade_id]

    def get_execution(self, execution_id: str) -> ValidationExecution | None:
        for execution in self._executions:
            if execution.execution_id == execution_id:
                return execution
        return None

    def append_execution(self, execution: ValidationExecution) -> ValidationExecution:
        if execution.execution_id == "":
            new_id = self._next_id([e.execution_id for e in self._executions], "EXE")
            to_store = replace(execution, execution_id=new_id)
        else:
            if any(e.execution_id == execution.execution_id for e in self._executions):
                raise DuplicateExecutionError(
                    f"Ya existe una ejecución con execution_id={execution.execution_id!r}."
                )
            to_store = execution
        if len(self._executions) >= self._max_records:
            raise StorageLimitExceededError(
                f"Se alcanzó el límite máximo de {self._max_records} ejecuciones."
            )
        self._executions.append(to_store)
        return to_store

    def list_defects(self, trade_id: str | None = None) -> list[QADefect]:
        if trade_id is None:
            return list(self._defects)
        return [defect for defect in self._defects if defect.trade_id == trade_id]

    def get_defect(self, defect_id: str) -> QADefect | None:
        for defect in self._defects:
            if defect.defect_id == defect_id:
                return defect
        return None

    def save_defect(self, defect: QADefect) -> QADefect:
        if defect.defect_id == "":
            if len(self._defects) >= self._max_records:
                raise StorageLimitExceededError(
                    f"Se alcanzó el límite máximo de {self._max_records} defectos."
                )
            new_id = self._next_id([d.defect_id for d in self._defects], "DEF")
            to_store = replace(defect, defect_id=new_id)
            self._defects.append(to_store)
            return to_store

        for idx, existing in enumerate(self._defects):
            if existing.defect_id == defect.defect_id:
                self._defects[idx] = defect
                return defect

        if len(self._defects) >= self._max_records:
            raise StorageLimitExceededError(
                f"Se alcanzó el límite máximo de {self._max_records} defectos."
            )
        self._defects.append(defect)
        return defect

    def clear_all(self) -> None:
        self._trades.clear()
        self._executions.clear()
        self._defects.clear()
