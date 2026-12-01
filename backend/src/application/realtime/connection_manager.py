from __future__ import annotations

import asyncio
import logging
from typing import Any, Optional, Protocol

logger = logging.getLogger(__name__)


class DashboardSocket(Protocol):
    async def accept(self) -> None: ...
    async def send_json(self, data: Any) -> None: ...


class ConnectionManager:
    """Keeps the dashboard's open WebSocket connections and fans messages out to them.

    broadcast() is synchronous and thread-safe. Publishers run in worker threads (request
    handlers, the sampler), so it hands the actual sending to the event loop that owns the
    sockets. With no loop or no clients it does nothing."""

    def __init__(self) -> None:
        self._clients: set = set()
        self._loop: Optional[asyncio.AbstractEventLoop] = None

    @property
    def client_count(self) -> int:
        return len(self._clients)

    async def connect(self, socket: DashboardSocket) -> None:
        self._loop = asyncio.get_running_loop()
        await socket.accept()
        self._clients.add(socket)

    def disconnect(self, socket: DashboardSocket) -> None:
        self._clients.discard(socket)

    def broadcast(self, message: dict) -> None:
        loop = self._loop
        if loop is None or not self._clients:
            return
        asyncio.run_coroutine_threadsafe(self._send_all(message), loop)

    async def _send_all(self, message: dict) -> None:
        for socket in list(self._clients):
            try:
                await socket.send_json(message)
            except Exception:
                logger.info("dropping a dashboard socket that failed to receive")
                self._clients.discard(socket)


# One manager for the process: the bus subscriber and the WebSocket route share it.
connection_manager = ConnectionManager()