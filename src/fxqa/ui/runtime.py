"""Configuración de runtime, logging y contenedor de servicios para la capa UI.

Este módulo no importa ``streamlit``, ``json`` ni ``fxqa.repositories`` para
mantener una separación estricta de capas (ADR-0002) y facilitar pruebas
unitarias puras sin infraestructura visual.
"""

from __future__ import annotations

import logging
import os
import tempfile
from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Literal

from fxqa.domain.models import InvalidDecimalInputError
from fxqa.domain.ports import ResettableRepository
from fxqa.domain.rules import (
    DEFAULT_TOLERANCE,
    parse_decimal_input,
    quantize_monetary,
)
from fxqa.services import DefectService, ExecutionService, ValidationService

StorageMode = Literal["local", "session_temp"]

SESSION_TEMP_PREFIX: str = "fxqa-session-"
DEFAULT_STORAGE_MODE: StorageMode = "session_temp"
LOG_FORMAT: str = "%(asctime)s | %(levelname)s | %(name)s | %(message)s"
_MAX_WARNING_VALUE_PREVIEW: int = 64


@dataclass(frozen=True)
class RuntimeConfig:
    """Configuración inmutable resuelta desde variables de entorno ``FXQA_*``."""

    storage_mode: StorageMode
    data_dir: Path | None
    default_tolerance: Decimal
    warnings: tuple[str, ...] = ()


@dataclass(frozen=True)
class AppContainer:
    """Contenedor de dependencias de aplicación por sesión de Streamlit.

    En modo ``local``, ``resettable_repo`` es ``None`` por diseño defensivo para
    hacer imposible una limpieza destructiva de ``data/`` desde la UI.
    """

    config: RuntimeConfig
    active_data_dir: Path
    validation_service: ValidationService
    defect_service: DefectService
    execution_service: ExecutionService
    resettable_repo: ResettableRepository | None = None


def _truncate_preview(raw_value: str) -> str:
    cleaned = raw_value.strip()
    if len(cleaned) <= _MAX_WARNING_VALUE_PREVIEW:
        return cleaned
    return f"{cleaned[:_MAX_WARNING_VALUE_PREVIEW]}..."


def resolve_runtime_config(
    env: Mapping[str, str] | None = None,
    project_root: Path | None = None,
) -> RuntimeConfig:
    """Resuelve ``FXQA_STORAGE_MODE``, ``FXQA_DATA_DIR`` y ``FXQA_DEFAULT_TOLERANCE``.

    Aplica política *fail-safe* (ADR-0007): si ``FXQA_STORAGE_MODE`` falta, está
    vacío o contiene un valor desconocido, selecciona ``session_temp`` y nunca
    apunta a ``data/``.
    """
    source = os.environ if env is None else env
    root = (
        Path.cwd().resolve() if project_root is None else Path(project_root).resolve()
    )
    warnings: list[str] = []

    raw_mode = source.get("FXQA_STORAGE_MODE", "").strip()
    normalized_mode = raw_mode.lower()

    storage_mode: StorageMode
    data_dir: Path | None
    if normalized_mode == "" or normalized_mode == "session_temp":
        storage_mode = "session_temp"
        data_dir = None
    elif normalized_mode == "local":
        storage_mode = "local"
        raw_data_dir = source.get("FXQA_DATA_DIR", "").strip()
        if raw_data_dir:
            data_dir = Path(raw_data_dir).expanduser().resolve()
        else:
            data_dir = (root / "data").resolve()
    else:
        storage_mode = DEFAULT_STORAGE_MODE
        data_dir = None
        warnings.append(
            f"Valor no reconocido en FXQA_STORAGE_MODE ('{_truncate_preview(raw_mode)}'). "
            "Se ignora y se opera en modo seguro 'session_temp' sin escribir en data/."
        )

    default_tolerance = DEFAULT_TOLERANCE
    raw_tolerance = source.get("FXQA_DEFAULT_TOLERANCE", "").strip()
    if raw_tolerance:
        try:
            parsed_tol = parse_decimal_input(raw_tolerance, "FXQA_DEFAULT_TOLERANCE")
            if parsed_tol < Decimal(0):
                raise InvalidDecimalInputError(
                    "FXQA_DEFAULT_TOLERANCE",
                    "FXQA_DEFAULT_TOLERANCE debe ser mayor o igual a cero.",
                )
            default_tolerance = quantize_monetary(parsed_tol, "FXQA_DEFAULT_TOLERANCE")
        except InvalidDecimalInputError:
            warnings.append(
                f"Valor inválido en FXQA_DEFAULT_TOLERANCE ('{_truncate_preview(raw_tolerance)}'). "
                f"Se aplica la tolerancia por defecto {DEFAULT_TOLERANCE}."
            )
            default_tolerance = DEFAULT_TOLERANCE

    return RuntimeConfig(
        storage_mode=storage_mode,
        data_dir=data_dir,
        default_tolerance=default_tolerance,
        warnings=tuple(warnings),
    )


def create_session_temp_dir(base_tmp: Path | None = None) -> Path:
    """Crea un directorio temporal único aislado para una sesión ``session_temp``."""
    parent = None if base_tmp is None else str(Path(base_tmp).resolve())
    created = tempfile.mkdtemp(prefix=SESSION_TEMP_PREFIX, dir=parent)
    return Path(created).resolve()


def configure_logging(logger_name: str = "fxqa.ui") -> logging.Logger:
    """Configura un logger estándar de Python de forma idempotente en reruns."""
    logger = logging.getLogger(logger_name)
    logger.setLevel(logging.INFO)
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter(LOG_FORMAT))
        logger.addHandler(handler)
    logger.propagate = False
    return logger
