"""
Library:         lib_bejson_AI_Managed_Agents_schemas.py
Family:          AI_Managed_Agents
Module Purpose:  Validators, payload builders, and local AGENTS.md / SKILL.md directory bundler for Gemini Managed Agents (/v1beta/agents).
Architecture:    BEJSON 105 Additive Managed Agents Lifecycle Layer (/v1beta/agents CRUD + Sources Bundler; Delegates SSE to AI_Core)
Version:         1.0.0
Release_Version: 350
Date:            2026-12-27
Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
Format_Creator:  Elton Boehnen
RELATIONAL_ID:   b55e5a1c-4374-4068-be5f-069a455ad77c
License:         PolyForm-Noncommercial-1.0.0
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Union

from lib_bejson_AI_Managed_Agents_errors import (
    AIManagedAgentException,
    E_MANAGED_AGENT_BUNDLE_ERROR,
    E_MANAGED_AGENT_INVALID_BASE,
    E_MANAGED_AGENT_INVALID_ID,
    E_MANAGED_AGENT_INVALID_MODEL,
    E_MANAGED_AGENT_INVALID_NETWORK,
    E_MANAGED_AGENT_INVALID_SOURCE,
    E_MANAGED_AGENT_RESERVED_PREFIX,
)

VERSION = "1.0.0"

DEFAULT_BASE_AGENT = "antigravity-preview-09-2026"
DEFAULT_AGENT_MODEL = "gemini-4-hydrogen"

SUPPORTED_BASE_AGENTS = frozenset({
    "antigravity-preview-09-2026",
    "antigravity-preview-05-2026",
})

SUPPORTED_AGENT_MODELS = frozenset({
    "gemini-4-hydrogen",
    "gemini-4-carbon",
    "gemini-4-neon",
    "gemini-3.8-flash",
    "gemini-3.6-flash",
    "gemini-3.5-flash-lite",
})

RESERVED_AGENT_ID_PREFIXES = (
    "antigravity-",
    "veo-",
    "omni-",
    "lyria-",
    "imagen-",
    "gemma-",
    "gemini-",
    "google-",
    "youtube-",
    "android-",
    "chrome-",
    "pixel-",
    "waze-",
    "fitbit-",
    "nest-",
    "kaggle-",
)

AGENT_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,127}$")


def validate_managed_agent_id(agent_id: str) -> str:
    if not isinstance(agent_id, str) or not AGENT_ID_RE.match(agent_id):
        raise AIManagedAgentException(
            E_MANAGED_AGENT_INVALID_ID,
            f"Invalid managed agent id {agent_id!r}. Must match [A-Za-z0-9][A-Za-z0-9_-]{{0,127}}.",
        )
    lowered = agent_id.lower()
    for prefix in RESERVED_AGENT_ID_PREFIXES:
        if lowered.startswith(prefix):
            raise AIManagedAgentException(
                E_MANAGED_AGENT_RESERVED_PREFIX,
                f"Agent id '{agent_id}' cannot start with reserved prefix '{prefix}'.",
            )
    return agent_id


def validate_environment_source(source: Mapping[str, Any]) -> Dict[str, Any]:
    if not isinstance(source, Mapping):
        raise AIManagedAgentException(E_MANAGED_AGENT_INVALID_SOURCE, "Environment source must be a mapping.")
    s_type = source.get("type")
    if s_type == "inline":
        target = source.get("target")
        content = source.get("content")
        if not isinstance(target, str) or not target.strip() or ".." in target.replace("\\", "/").split("/"):
            raise AIManagedAgentException(E_MANAGED_AGENT_INVALID_SOURCE, f"Invalid inline source target: {target!r}")
        if not isinstance(content, str):
            raise AIManagedAgentException(E_MANAGED_AGENT_INVALID_SOURCE, "Inline source requires string 'content'.")
        return {"type": "inline", "target": target, "content": content}
    if s_type == "repository":
        repo_url = source.get("source")
        target = source.get("target")
        if not isinstance(repo_url, str) or not repo_url.startswith("https://"):
            raise AIManagedAgentException(E_MANAGED_AGENT_INVALID_SOURCE, f"Repository source must be https:// URL, got {repo_url!r}.")
        if not isinstance(target, str) or not target.strip():
            raise AIManagedAgentException(E_MANAGED_AGENT_INVALID_SOURCE, "Repository source requires non-empty 'target'.")
        return {"type": "repository", "source": repo_url, "target": target}
    if s_type == "gcs":
        gcs_uri = source.get("source")
        target = source.get("target")
        if not isinstance(gcs_uri, str) or not gcs_uri.startswith("gs://"):
            raise AIManagedAgentException(E_MANAGED_AGENT_INVALID_SOURCE, "GCS source must start with gs://.")
        if not isinstance(target, str) or not target.strip():
            raise AIManagedAgentException(E_MANAGED_AGENT_INVALID_SOURCE, "GCS source requires non-empty 'target'.")
        return {"type": "gcs", "source": gcs_uri, "target": target}
    raise AIManagedAgentException(E_MANAGED_AGENT_INVALID_SOURCE, f"Unsupported source type {s_type!r}.")


def validate_network_config(network: Mapping[str, Any]) -> Dict[str, Any]:
    if not isinstance(network, Mapping):
        raise AIManagedAgentException(E_MANAGED_AGENT_INVALID_NETWORK, "Network config must be a mapping.")
    allowlist = network.get("allowlist")
    if not isinstance(allowlist, list):
        raise AIManagedAgentException(E_MANAGED_AGENT_INVALID_NETWORK, "Network config requires an 'allowlist' list.")
    clean: List[Dict[str, Any]] = []
    for entry in allowlist:
        if not isinstance(entry, Mapping) or not isinstance(entry.get("domain"), str) or not entry["domain"].strip():
            raise AIManagedAgentException(E_MANAGED_AGENT_INVALID_NETWORK, "Each allowlist entry requires a non-empty 'domain'.")
        item: Dict[str, Any] = {"domain": entry["domain"].strip().lower()}
        if "credential" in entry and entry["credential"] is not None:
            item["credential"] = str(entry["credential"])
        if "transform" in entry and entry["transform"] is not None:
            if not isinstance(entry["transform"], Mapping):
                raise AIManagedAgentException(E_MANAGED_AGENT_INVALID_NETWORK, "Allowlist 'transform' must be a header mapping.")
            item["transform"] = {str(k): str(v) for k, v in entry["transform"].items()}
        clean.append(item)
    return {"allowlist": clean}


def bundle_local_agent_sources(
    *,
    agents_md_path: Optional[str | Path] = None,
    skills_dir: Optional[str | Path] = None,
    skill_names: Optional[Sequence[str]] = None,
    repositories: Optional[Sequence[Mapping[str, str]]] = None,
) -> List[Dict[str, Any]]:
    """Package local AGENTS.md and selected skills/<name>/SKILL.md files into inline environment.sources."""
    sources: List[Dict[str, Any]] = []
    if agents_md_path is not None:
        p = Path(agents_md_path)
        if not p.is_file():
            raise AIManagedAgentException(E_MANAGED_AGENT_BUNDLE_ERROR, f"AGENTS.md not found: {p}")
        sources.append({
            "type": "inline",
            "target": ".agents/AGENTS.md",
            "content": p.read_text(encoding="utf-8"),
        })

    if skills_dir is not None:
        s_root = Path(skills_dir)
        if not s_root.is_dir():
            raise AIManagedAgentException(E_MANAGED_AGENT_BUNDLE_ERROR, f"Skills directory not found: {s_root}")
        selected = set(skill_names) if skill_names is not None else None
        for child in sorted(s_root.iterdir()):
            if not child.is_dir():
                continue
            if selected is not None and child.name not in selected:
                continue
            skill_md = child / "SKILL.md"
            if skill_md.is_file():
                sources.append({
                    "type": "inline",
                    "target": f".agents/skills/{child.name}/SKILL.md",
                    "content": skill_md.read_text(encoding="utf-8"),
                })

    for repo in (repositories or ()):
        sources.append(validate_environment_source({"type": "repository", **dict(repo)}))

    return sources


def build_create_agent_payload(
    *,
    agent_id: str,
    base_agent: str = DEFAULT_BASE_AGENT,
    model: Optional[str] = DEFAULT_AGENT_MODEL,
    description: Optional[str] = None,
    system_instruction: Optional[str] = None,
    tools: Optional[Sequence[Mapping[str, Any]]] = None,
    base_environment: Optional[Union[str, Mapping[str, Any]]] = None,
) -> Dict[str, Any]:
    valid_id = validate_managed_agent_id(agent_id)
    if base_agent not in SUPPORTED_BASE_AGENTS:
        raise AIManagedAgentException(
            E_MANAGED_AGENT_INVALID_BASE,
            f"Unsupported base_agent '{base_agent}'. Supported: {sorted(SUPPORTED_BASE_AGENTS)}.",
        )
    payload: Dict[str, Any] = {
        "id": valid_id,
        "base_agent": base_agent,
    }
    if model is not None:
        if model not in SUPPORTED_AGENT_MODELS:
            raise AIManagedAgentException(
                E_MANAGED_AGENT_INVALID_MODEL,
                f"Unsupported managed agent model '{model}'. Supported: {sorted(SUPPORTED_AGENT_MODELS)}.",
            )
        payload["agent_config"] = {"type": "antigravity", "model": model}
    if description is not None:
        payload["description"] = str(description)
    if system_instruction is not None:
        payload["system_instruction"] = str(system_instruction)
    if tools is not None:
        payload["tools"] = [dict(t) for t in tools]
    if base_environment is not None:
        if isinstance(base_environment, str):
            payload["base_environment"] = base_environment
        elif isinstance(base_environment, Mapping):
            env_out: Dict[str, Any] = {"type": str(base_environment.get("type", "remote"))}
            if "sources" in base_environment and base_environment["sources"] is not None:
                env_out["sources"] = [validate_environment_source(s) for s in base_environment["sources"]]
            if "network" in base_environment and base_environment["network"] is not None:
                env_out["network"] = validate_network_config(base_environment["network"])
            payload["base_environment"] = env_out
        else:
            raise AIManagedAgentException(E_MANAGED_AGENT_INVALID_SOURCE, "base_environment must be a string or mapping.")
    return payload


Validate_Managed_Agent_ID = validate_managed_agent_id
Bundle_Local_Agent_Sources = bundle_local_agent_sources
Build_Create_Agent_Payload = build_create_agent_payload
