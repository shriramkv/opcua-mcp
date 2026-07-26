import os
import textwrap

from opcua_mcp.config import load_settings


def test_load_minimal(tmp_path):
    cfg = tmp_path / "config.yaml"
    cfg.write_text(textwrap.dedent("""
        endpoint: "opc.tcp://localhost:4840"
        tags:
          temp: "ns=2;i=2"
    """))
    s = load_settings(str(cfg))
    assert s.endpoint == "opc.tcp://localhost:4840"
    assert s.tags["temp"] == "ns=2;i=2"
    assert s.lock_to_allowlist is True
    assert s.write_enabled is False


def test_env_expansion(tmp_path, monkeypatch):
    monkeypatch.setenv("OPCUA_PASS", "secret")
    cfg = tmp_path / "config.yaml"
    cfg.write_text(textwrap.dedent("""
        endpoint: "opc.tcp://localhost:4840"
        password: "${OPCUA_PASS}"
    """))
    s = load_settings(str(cfg))
    assert s.password == "secret"
