"""Deterministic, web-independent simulation core for ORACLE."""

from .config import ENGINE_VERSION, WorldConfig, ValidationError, TEMPLATES
from .engine import create_world, step_world, validate_state
from .metrics import metric_definitions

__all__ = [
    "ENGINE_VERSION",
    "WorldConfig",
    "ValidationError",
    "TEMPLATES",
    "create_world",
    "step_world",
    "validate_state",
    "metric_definitions",
]

