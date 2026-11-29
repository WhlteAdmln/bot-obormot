# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Loopback HTTP endpoints for redirect handling tests."""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from typing import Self, cast


class _RedirectHandler(BaseHTTPRequestHandler):
    # pylint: disable-next=invalid-name  # required HTTP handler method
    def do_GET(self) -> None:
        """Record authorization and return the configured response."""
        server = cast("_RedirectServer", self.server)
        server.authorization_values.append(self.headers.get("Authorization"))
        if server.redirect_to is None:
            self.send_response(200)
        else:
            self.send_response(302)
            self.send_header("Location", server.redirect_to)
        self.end_headers()


class _RedirectServer(ThreadingHTTPServer):
    def __init__(
        self,
        server_address: tuple[str, int],
        *,
        redirect_to: str | None,
        authorization_values: list[str | None],
    ) -> None:
        super().__init__(server_address, _RedirectHandler)
        self.redirect_to = redirect_to
        self.authorization_values = authorization_values


class FakeRedirectServers:
    """Run a redirecting loopback endpoint and a recording destination."""

    def __init__(self) -> None:
        """Prepare request records and server state."""
        self.source_authorization_values: list[str | None] = []
        self.destination_authorization_values: list[str | None] = []
        self.source_url = ""
        self.destination_url = ""
        self._servers: list[_RedirectServer] = []
        self._threads: list[Thread] = []

    def __enter__(self) -> Self:
        """Start both local HTTP endpoints."""
        destination = _RedirectServer(
            ("127.0.0.1", 0),
            redirect_to=None,
            authorization_values=self.destination_authorization_values,
        )
        destination_port = destination.server_address[1]
        self.destination_url = f"http://localhost:{destination_port}"
        source = _RedirectServer(
            ("127.0.0.1", 0),
            redirect_to=f"{self.destination_url}/health",
            authorization_values=self.source_authorization_values,
        )
        source_port = source.server_address[1]
        self.source_url = f"http://127.0.0.1:{source_port}"
        self._servers = [source, destination]
        self._threads = [
            Thread(target=server.serve_forever, daemon=True) for server in self._servers
        ]
        for thread in self._threads:
            thread.start()
        return self

    def __exit__(self, *_args: object) -> None:
        """Stop the endpoints and join their server threads."""
        for server in self._servers:
            server.shutdown()
        for thread in self._threads:
            thread.join()
        for server in self._servers:
            server.server_close()
