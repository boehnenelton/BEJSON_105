"""
Library:         lib_bejson_modern_agent_action_composer.py
Family:          Modern_Agent
Description:     Builds the Tier 5 action and gatekeeper stack by resolving components through the config-gated router
Version:         10104
Release_Version: 301
Date:            2026-11-24
Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
RELATIONAL_ID:   c7486082-e000-4000-b404-0319f6543cce
License:         PolyForm-Noncommercial-1.0.0
"""
import sys as _sys
from pathlib import Path as _Path
_MA_ROOT = str(_Path(__file__).resolve().parents[1])
if _MA_ROOT not in _sys.path:
    _sys.path.insert(0, _MA_ROOT)
from dataclasses import dataclass
from typing import Awaitable, Callable, Optional

from registry.lib_bejson_Modern_Agent_component_router import ComponentRouter
from registry.lib_bejson_Modern_Agent_process_composer import ProcessStack
from registry.lib_bejson_Modern_Agent_storage_composer import StorageStack
from spi.lib_bejson_Modern_Agent_interfaces import (
    ActionRequest, CapabilityTokenInterface, ConfirmationDispatcherInterface,
    ContainmentInterface, GatekeeperInterface, RiskAssessment,
    ToolExecutorInterface,
)

VERSION = 10102
ACTION_SUBSYSTEM = "action"


@dataclass
class ActionStack:
    capability_tokens: CapabilityTokenInterface
    confirmation_dispatcher: ConfirmationDispatcherInterface
    gatekeeper: GatekeeperInterface
    containment: ContainmentInterface
    tool_executor: ToolExecutorInterface


def compose_action_stack(router: ComponentRouter,
                         storage_stack: StorageStack,
                         process_stack: ProcessStack,
                         decision_callback: Optional[Callable[[ActionRequest, RiskAssessment], Awaitable[str]]] = None,
                         signing_secret: Optional[bytes] = None) -> ActionStack:
    config = router.config
    resolve = lambda component, interface, **arguments: router.resolve(  # noqa: E731
        ACTION_SUBSYSTEM, component, interface, **arguments)

    capability_tokens = resolve(
        "capability_tokens",
        CapabilityTokenInterface,
        signing_secret=signing_secret,
    )
    confirmation_dispatcher = resolve(
        "confirmation_dispatcher",
        ConfirmationDispatcherInterface,
        auto_approve_up_to=str(config.get("gatekeeper_auto_approve_up_to", "HIGH")),
        decision_callback=decision_callback,
        timeout_seconds=float(config.get("gatekeeper_confirmation_timeout_seconds", 10.0)),
    )
    gatekeeper = resolve(
        "gatekeeper",
        GatekeeperInterface,
        confirmation_dispatcher=confirmation_dispatcher,
        capability_tokens=capability_tokens,
        require_confirmation_from=str(config.get("gatekeeper_require_confirmation_from", "HIGH")),
    )
    containment = resolve(
        "containment",
        ContainmentInterface,
        require_namespace_sandbox=config.get("containment_require_namespace_sandbox", False) is True,
    )
    tool_executor = resolve(
        "tool_executor",
        ToolExecutorInterface,
        gatekeeper=gatekeeper,
        containment=containment,
        process_supervisor=process_stack.supervisor,
        atomic_writer=storage_stack.atomic_writer,
    )
    return ActionStack(
        capability_tokens=capability_tokens,
        confirmation_dispatcher=confirmation_dispatcher,
        gatekeeper=gatekeeper,
        containment=containment,
        tool_executor=tool_executor,
    )
