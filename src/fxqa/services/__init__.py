"""Capa de servicios de aplicación de FX Forward QA Workbench.

Orquesta los casos de uso apoyándose exclusivamente en fxqa.domain y sus puertos Protocol.
"""

from fxqa.services.defect_service import DefectService
from fxqa.services.execution_service import (
    REFERENCE_BASE_CURRENCY,
    REFERENCE_BASE_NOTIONAL,
    REFERENCE_FORWARD_RATE,
    REFERENCE_QUOTE_CURRENCY,
    REFERENCE_SETTLEMENT_DATE,
    REFERENCE_SIDE,
    REFERENCE_SIMULATED_AMOUNT,
    REFERENCE_TOLERANCE,
    REFERENCE_TRADE_DATE,
    REFERENCE_TRADE_ID,
    DashboardMetrics,
    DemoSeedResult,
    ExecutionRunResult,
    ExecutionService,
)
from fxqa.services.validation_service import TradeRegistrationResult, ValidationService

__all__ = [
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
]
