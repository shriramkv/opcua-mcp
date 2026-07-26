"""FastMCP server exposing OPC-UA tags as agent tools."""

from __future__ import annotations

from typing import Any

from mcp.server.fastmcp import FastMCP

from .config import load_settings
from .opcua_client import OpcuaBridge

settings = load_settings()
bridge = OpcuaBridge(settings)

mcp = FastMCP("opcua-mcp")


@mcp.tool()
async def list_tags() -> list[dict[str, str]]:
    """List the friendly tag names and node ids the agent may read."""
    return await bridge.list_tags()


@mcp.tool()
async def read_tag(tag: str) -> Any:
    """Read the current value of a tag by friendly name or raw node id."""
    return await bridge.read_tag(tag)


@mcp.tool()
async def read_many(tags: list[str]) -> dict[str, Any]:
    """Read several tags at once. Returns a name-to-value map; failures are inline."""
    return await bridge.read_many(tags)


@mcp.tool()
async def browse(node_id: str | None = None) -> list[dict[str, str]]:
    """Browse child nodes under a node id (or the Objects folder if omitted).

    Disabled when lock_to_allowlist is true.
    """
    return await bridge.browse(node_id)


@mcp.tool()
async def write_tag(tag: str, value: Any) -> str:
    """Write a value to a tag. Requires write_enabled and an allowlisted tag."""
    return await bridge.write_tag(tag, value)


@mcp.tool()
async def server_info() -> dict[str, Any]:
    """Return endpoint, connection state, namespaces, and the write policy."""
    return await bridge.server_info()


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
