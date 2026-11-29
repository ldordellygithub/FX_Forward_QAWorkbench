"""Capa de servicios de aplicación de FX Forward QA Workbench.

Orquesta los casos de uso apoyándose exclusivamente en fxqa.domain y sus puertos Protocol.
"""

from fxqa.services.validation_service import TradeRegistrationResult, ValidationService

__all__ = [
    "TradeRegistrationResult",
    "ValidationService",
]
