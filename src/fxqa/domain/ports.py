"""Contratos estructurales (typing.Protocol) de persistencia para el dominio FX Forward.

Define puertos segregados (ISP/DIP) sin ningún acoplamiento a JSON, disco ni Streamlit.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from fxqa.domain.models import FXForwardTrade, QADefect, ValidationExecution


@runtime_checkable
class TradeRepository(Protocol):
    """Puerto de persistencia para operaciones FX Forward."""

    def list_trades(self) -> list[FXForwardTrade]:
        """Retorna todas las operaciones FX Forward registradas."""
        ...

    def get_trade(self, trade_id: str) -> FXForwardTrade | None:
        """Busca una operación por su trade_id; retorna None si no existe."""
        ...

    def exists_trade_id(self, trade_id: str) -> bool:
        """Indica si ya existe una operación registrada con el trade_id dado."""
        ...

    def save_trade(self, trade: FXForwardTrade) -> FXForwardTrade:
        """Persiste una operación FX Forward válida y única."""
        ...


@runtime_checkable
class ExecutionRepository(Protocol):
    """Puerto de persistencia append-only para ejecuciones de validación."""

    def list_executions(self, trade_id: str | None = None) -> list[ValidationExecution]:
        """Lista ejecuciones en orden cronológico, opcionalmente filtradas por trade_id."""
        ...

    def get_execution(self, execution_id: str) -> ValidationExecution | None:
        """Busca una ejecución por su execution_id; retorna None si no existe."""
        ...

    def append_execution(self, execution: ValidationExecution) -> ValidationExecution:
        """Agrega una ejecución inmutable al historial sin alterar registros previos."""
        ...


@runtime_checkable
class DefectRepository(Protocol):
    """Puerto de persistencia con semántica upsert para defectos QA."""

    def list_defects(self, trade_id: str | None = None) -> list[QADefect]:
        """Lista defectos registrados, opcionalmente filtrados por trade_id."""
        ...

    def get_defect(self, defect_id: str) -> QADefect | None:
        """Busca un defecto por su defect_id; retorna None si no existe."""
        ...

    def save_defect(self, defect: QADefect) -> QADefect:
        """Inserta un defecto nuevo o actualiza in-place uno existente por defect_id."""
        ...


@runtime_checkable
class ResettableRepository(Protocol):
    """Puerto segregado para vaciar cada colección en demos y pruebas."""

    def clear_all(self) -> None:
        """Limpia las colecciones de trades, ejecuciones y defectos."""
        ...


@runtime_checkable
class FXQARepository(TradeRepository, ExecutionRepository, DefectRepository, Protocol):
    """Protocolo compuesto que unifica los tres puertos de persistencia del MVP."""


RepositoryProtocol = FXQARepository
