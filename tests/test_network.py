# Copyright (c) 2021-2026 - Pierre Quelin <pierre.quelin.1972@gmail.com>
# SPDX-License-Identifier: MIT
"""@file test_network.py
@brief Tests for live logger socket connection diagnostics and stream framing.
"""

import os
import socket
import time
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QCoreApplication

from logger_client.network import LoggerConnection, _connect_socket
from tests.fake_foundation_server import FakeFoundationServer


class NetworkConnectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QCoreApplication.instance() or QCoreApplication([])

    def test_connection_error_identifies_the_channel_and_port(self) -> None:
        listener = socket.socket()
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
        listener.close()

        with self.assertRaises(ConnectionError) as context:
            _connect_socket("127.0.0.1", port, "traces")

        self.assertIn("canal traces", str(context.exception))
        self.assertIn(f"127.0.0.1:{port}", str(context.exception))

    def test_fragmented_tcp_packets_across_timeouts_reassemble_intact_lines(self) -> None:
        server = FakeFoundationServer()
        self.addCleanup(server.close)

        received: list[str] = []
        conn = LoggerConnection("127.0.0.1", server.trace_port, server.command_port)
        conn.trace_received.connect(received.append)
        conn.start()
        self.addCleanup(conn.stop)

        self.assertTrue(server.wait_for_trace_client())
        expected = "[2026-12-21 10:00:00.000][7][Core][info] temp\u00e9rature \u00e9lev\u00e9e"
        raw_frame = expected.encode("utf-8") + b"\r\n"

        # Split in the middle of a multi-byte UTF-8 character across a socket.timeout (>0.1s)
        split_idx = raw_frame.index(b"\xc3\xa9") + 1
        with server._lock:
            client_sock = next(iter(server._trace_clients))
            client_sock.sendall(raw_frame[:split_idx])

        time.sleep(0.25)

        with server._lock:
            client_sock.sendall(raw_frame[split_idx:])

        deadline = time.monotonic() + 2.0
        while time.monotonic() < deadline and not received:
            self.app.processEvents()
            time.sleep(0.01)

        self.assertEqual(received, [expected])


if __name__ == "__main__":
    unittest.main()
