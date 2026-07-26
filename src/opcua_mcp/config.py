"""Configuration loading for the OPC-UA MCP bridge."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

import yaml


@dataclass
class Settings:
    endpoint: str
    timeout: float = 10.0
    username: str | None = None
    password: str | None = None
    security_string: str | None = None
    # Friendly-name to node-id mapping the agent is allowed to read.
    tags: dict[str, str] = field(default_factory=dict)
    # When true, only allowlisted tags can be read and browsing is blocked.
    lock_to_allowlist: bool = True
    # Writes are off unless explicitly enabled, and only for listed tags.
    write_enabled: bool = False
    writable_tags: list[str] = field(default_factory=list)


def load_settings(path: str | None = None) -> Settings:
    """Load settings from a YAML file.

    Path resolution order: explicit argument, then the OPCUA_MCP_CONFIG env var,
    then ./config.yaml. Secrets in the YAML may reference env vars as ${VAR}.
    """
    config_path = path or os.environ.get("OPCUA_MCP_CONFIG") or "config.yaml"
    data = yaml.safe_load(Path(config_path).read_text()) or {}

    def expand(value):
        if isinstance(value, str) and value.startswith("${") and value.endswith("}"):
            return os.environ.get(value[2:-1], "")
        return value

    return Settings(
        endpoint=expand(data["endpoint"]),
        timeout=float(data.get("timeout", 10.0)),
        username=expand(data.get("username")),
        password=expand(data.get("password")),
        security_string=expand(data.get("security_string")),
        tags={k: str(v) for k, v in (data.get("tags") or {}).items()},
        lock_to_allowlist=bool(data.get("lock_to_allowlist", True)),
        write_enabled=bool(data.get("write_enabled", False)),
        writable_tags=list(data.get("writable_tags") or []),
    )
