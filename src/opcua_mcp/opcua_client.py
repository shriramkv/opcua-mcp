"""Thin async wrapper around asyncua with connection reuse and safety guards."""

from __future__ import annotations

import asyncio
from typing import Any

from asyncua import Client, ua

from .config import Settings


class OpcuaBridge:
    """Manages a single reused OPC-UA connection and enforces access policy.

    The bridge connects lazily on first use and reconnects transparently if the
    session drops. All tag access is checked against the configured allowlists so
    an agent can only touch nodes the operator has explicitly exposed.
    """

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._client: Client | None = None
        self._lock = asyncio.Lock()

    async def _ensure_connected(self) -> Client:
        async with self._lock:
            if self._client is not None:
                try:
                    # Cheap liveness probe; forces a reconnect if the session died.
                    await self._client.get_namespace_array()
                    return self._client
                except Exception:
                    await self._safe_disconnect()

            client = Client(url=self._settings.endpoint, timeout=self._settings.timeout)

            if self._settings.username:
                client.set_user(self._settings.username)
            if self._settings.password:
                client.set_password(self._settings.password)
            if self._settings.security_string:
                await client.set_security_string(self._settings.security_string)

            await client.connect()
            self._client = client
            return client

    async def _safe_disconnect(self) -> None:
        if self._client is not None:
            try:
                await self._client.disconnect()
            except Exception:
                pass
            self._client = None

    async def close(self) -> None:
        async with self._lock:
            await self._safe_disconnect()

    # --- resolution helpers -------------------------------------------------

    def _resolve_node_id(self, name_or_id: str) -> str:
        """Map a friendly tag name to a node id, or pass through a raw node id."""
        if name_or_id in self._settings.tags:
            return self._settings.tags[name_or_id]
        if self._settings.lock_to_allowlist and name_or_id not in self._settings.tags.values():
            raise PermissionError(
                f"'{name_or_id}' is not an allowlisted tag and free browsing is disabled."
            )
        return name_or_id

    def _check_writable(self, name_or_id: str, node_id: str) -> None:
        if not self._settings.write_enabled:
            raise PermissionError("Writes are disabled. Set write_enabled: true to allow them.")
        allowed = set(self._settings.writable_tags)
        if name_or_id not in allowed and node_id not in allowed:
            raise PermissionError(f"'{name_or_id}' is not in the writable_tags allowlist.")

    # --- operations ---------------------------------------------------------

    async def list_tags(self) -> list[dict[str, str]]:
        return [{"name": n, "node_id": nid} for n, nid in self._settings.tags.items()]

    async def read_tag(self, name_or_id: str) -> Any:
        node_id = self._resolve_node_id(name_or_id)
        client = await self._ensure_connected()
        node = client.get_node(node_id)
        return await node.read_value()

    async def read_many(self, names_or_ids: list[str]) -> dict[str, Any]:
        out: dict[str, Any] = {}
        for item in names_or_ids:
            try:
                out[item] = await self.read_tag(item)
            except Exception as exc:  # report per-tag failures without aborting the batch
                out[item] = f"ERROR: {exc}"
        return out

    async def browse(self, node_id: str | None = None) -> list[dict[str, str]]:
        if self._settings.lock_to_allowlist:
            raise PermissionError("Browsing is disabled while lock_to_allowlist is true.")
        client = await self._ensure_connected()
        node = client.get_node(node_id) if node_id else client.nodes.objects
        children = await node.get_children()
        result = []
        for child in children:
            display = await child.read_display_name()
            result.append({"node_id": child.nodeid.to_string(), "name": display.Text})
        return result

    async def write_tag(self, name_or_id: str, value: Any) -> str:
        node_id = self._resolve_node_id(name_or_id)
        self._check_writable(name_or_id, node_id)
        client = await self._ensure_connected()
        node = client.get_node(node_id)
        # Preserve the node's existing datatype so the write is well typed.
        current = await node.read_data_value()
        variant_type = current.Value.VariantType
        await node.write_value(ua.DataValue(ua.Variant(value, variant_type)))
        return f"Wrote {value!r} to {name_or_id} ({node_id})."

    async def server_info(self) -> dict[str, Any]:
        client = await self._ensure_connected()
        ns = await client.get_namespace_array()
        return {
            "endpoint": self._settings.endpoint,
            "connected": True,
            "namespaces": ns,
            "write_enabled": self._settings.write_enabled,
        }
