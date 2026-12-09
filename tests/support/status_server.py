# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Real-wire HTTP server that answers every GET with one fixed status and body."""

from __future__ import annotations

import functools
import http.server
import threading
from typing import TYPE_CHECKING, Self

if TYPE_CHECKING:
    import socket
    import socketserver
    from http import HTTPStatus
    from types import TracebackType


class _StatusHandler(http.server.BaseHTTPRequestHandler):
    def __init__(
        self,
        request: socket.socket | tuple[bytes, socket.socket],
        client_address: object,
        server: socketserver.BaseServer,
        *,
        owner: StatusServer,
    ) -> None:
        self._owner = owner
        super().__init__(request, client_address, server)

    # pylint: disable-next=invalid-name  # name required by BaseHTTPRequestHandler
    def do_GET(self) -> None:
        """Record the request and answer with the configured status."""
        self._owner.paths.append(self.path)
        self.send_response(self._owner.status)
        if self._owner.location is not None:
            self.send_header("Location", self._owner.location)
        self.send_header("Content-Length", str(len(self._owner.body)))
        self.end_headers()
        self.wfile.write(self._owner.body)

    def log_message(self, *_args: object) -> None:
        """Keep the test output free of access logs."""


class StatusServer:
    """Serve a fixed status, an optional Location header and a body on 127.0.0.1."""

    def __init__(
        self, status: HTTPStatus, location: str | None = None, *, body: bytes = b""
    ) -> None:
        """Bind the server to a free port; it serves inside the with block."""
        self.status = status
        self.location = location
        self.body = body
        self.paths: list[str] = []
        self._server = http.server.ThreadingHTTPServer(
            ("127.0.0.1", 0), functools.partial(_StatusHandler, owner=self)
        )
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)

    @property
    def url(self) -> str:
        """Return the base URL of the server."""
        return f"http://127.0.0.1:{self._server.server_address[1]}"

    def __enter__(self) -> Self:
        """Start serving in a daemon thread."""
        self._thread.start()
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """Stop serving and close the socket."""
        self._server.shutdown()
        self._server.server_close()
        self._thread.join(timeout=5)
