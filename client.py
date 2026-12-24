"""Talk to the C++ VectorDB server (claude.md, section 6)."""

import json
import socket
import struct
from typing import Any

import config

PROBE_TIMEOUT = 2.0
REQUEST_TIMEOUT = 30.0


class CppClient:
    """
    Every request uses its own TCP connection. In both directions a message is
    its length (4 bytes, big-endian) followed by JSON.
    """

    def __init__(self, host: str | None = None, port: int | None = None):
        self.host = host or config.CPP_SERVER_HOST
        self.port = port or config.CPP_SERVER_PORT

    def is_alive(self) -> bool:
        try:
            self._connect(PROBE_TIMEOUT).close()
        except OSError:
            return False
        return True

    def store_chunk(
        self, chunk_id: str, doc_id: str, text: str, metadata: dict[str, Any] | None = None
    ) -> dict:
        """Add a chunk, or replace the one with the same ID."""
        return self._send_request({
            "action": "store",
            "chunk_id": chunk_id,
            "doc_id": doc_id,
            "text": text,
            "metadata": metadata or {},
        })

    def search(self, query: str, top_k: int = 5, doc_id: str = "") -> list[dict]:
        """Return the best chunks (chunk_id, score, text, metadata), of one document if given."""
        request: dict[str, Any] = {"action": "search", "query": query, "top_k": top_k}
        if doc_id:
            request["doc_id"] = doc_id
        return self._send_request(request).get("results", [])

    def _connect(self, timeout: float) -> socket.socket:
        connection = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        connection.settimeout(timeout)
        try:
            connection.connect((self.host, self.port))
        except OSError:
            connection.close()
            raise
        return connection

    def _send_request(self, request: dict) -> dict:
        payload = json.dumps(request).encode("utf-8")
        connection = self._connect(REQUEST_TIMEOUT)
        try:
            connection.sendall(struct.pack("!I", len(payload)) + payload)
            (length,) = struct.unpack("!I", self._recv_exact(connection, 4))
            response = json.loads(self._recv_exact(connection, length))
        finally:
            connection.close()

        if response.get("status") == "error":
            raise RuntimeError(f"Server error: {response.get('message', 'unknown')}")
        return response

    @staticmethod
    def _recv_exact(connection: socket.socket, size: int) -> bytes:
        """recv may return less than asked for, so repeat until everything has arrived."""
        received = bytearray()
        while len(received) < size:
            part = connection.recv(size - len(received))
            if not part:
                raise ConnectionError("Connection closed while reading response")
            received.extend(part)
        return bytes(received)
