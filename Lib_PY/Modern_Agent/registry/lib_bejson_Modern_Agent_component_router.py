"""
Library:         lib_bejson_modern_agent_component_router.py
Family:          Modern_Agent
Description:     Single router: resolves each component from config booleans, allow-listed import, interface check
Version:         10104
Release_Version: 301
Date:            2026-11-24
Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
RELATIONAL_ID:   23198dff-15af-427e-aaa0-3c1bb1c3fb17
License:         PolyForm-Noncommercial-1.0.0
"""
import sys as _sys
from pathlib import Path as _Path
_MA_ROOT = str(_Path(__file__).resolve().parents[1])
if _MA_ROOT not in _sys.path:
    _sys.path.insert(0, _MA_ROOT)
import importlib
from dataclasses import dataclass
from typing import Any, Dict, Optional, Tuple

from lib_bejson_Modern_Agent_errors import (
    E_AGENT_ENGINE_DISABLED, E_AGENT_ENGINE_PATH_REJECTED, E_AGENT_GATE_DISABLED_CASCADE, AgentError,
)
from primitives.lib_bejson_Modern_Agent_config import ModularConfig

VERSION = 10102


@dataclass(frozen=True)
class DisabledComponent:
    """Typed result returned by resolve_or_disabled when a gate is off."""
    subsystem_name: str
    component_name: str
    error_code: int


class ComponentRouter:
    def __init__(self, config: ModularConfig):
        self.config = config
        self._instances: Dict[Tuple[str, str], Any] = {}

    def effective_enabled(self, subsystem_name: str, component_name: str) -> bool:
        """AND of the subsystem gate and the component gate."""
        return (self.config.subsystem_enabled(subsystem_name)
                and self.config.component_enabled(subsystem_name, component_name))

    def _disabled_code(self, subsystem_name: str) -> int:
        return E_AGENT_GATE_DISABLED_CASCADE if not self.config.subsystem_enabled(subsystem_name) \
            else E_AGENT_ENGINE_DISABLED

    def resolve(self, subsystem_name: str, component_name: str, interface: type, **init_arguments) -> Any:
        """Return the configured implementation (singleton per component); never imports when disabled."""
        if not self.effective_enabled(subsystem_name, component_name):
            raise AgentError(f"{subsystem_name}.{component_name} disabled", self._disabled_code(subsystem_name))
        cache_key = (subsystem_name, component_name)
        if cache_key in self._instances:
            return self._instances[cache_key]
        class_path = self.config.component_implementation(subsystem_name, component_name)
        if not class_path.startswith(self.config.import_allow_prefixes()) or "." not in class_path:
            raise AgentError(f"implementation path rejected: {class_path!r}", E_AGENT_ENGINE_PATH_REJECTED)
        module_name, _, class_name = class_path.rpartition(".")
        implementation_class = getattr(importlib.import_module(module_name), class_name)
        if not (isinstance(implementation_class, type) and issubclass(implementation_class, interface)):
            raise AgentError(f"{class_path} does not implement {interface.__name__}", E_AGENT_ENGINE_PATH_REJECTED)
        instance = implementation_class(**init_arguments)
        self._instances[cache_key] = instance
        return instance

    def resolve_or_disabled(self, subsystem_name: str, component_name: str, interface: type,
                            **init_arguments) -> Any:
        try:
            return self.resolve(subsystem_name, component_name, interface, **init_arguments)
        except AgentError as caught_error:
            if caught_error.code in (E_AGENT_ENGINE_DISABLED, E_AGENT_GATE_DISABLED_CASCADE):
                return DisabledComponent(subsystem_name, component_name, caught_error.code)
            raise

    def reset(self, subsystem_name: Optional[str] = None, component_name: Optional[str] = None) -> None:
        """Drop cached instances (used at a turn boundary when switching implementations)."""
        if subsystem_name is None:
            self._instances.clear()
        else:
            self._instances.pop((subsystem_name, component_name), None)
