# Copyright (c) 2021-2026 - Pierre Quelin <pierre.quelin.1972@gmail.com>
# SPDX-License-Identifier: MIT
"""@file test_network.py
@brief Tests for live logger socket connection diagnostics.
"""

import socket
import unittest

from logger_client.network import _connect_socket


class NetworkConnectionTests(unittest.TestCase):
    def test_connection_error_identifies_the_channel_and_port(self) -> None:
        listener = socket.socket()
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
        listener.close()

        with self.assertRaises(ConnectionError) as context:
            _connect_socket("127.0.0.1", port, "traces")

        self.assertIn("canal traces", str(context.exception))
        self.assertIn(f"127.0.0.1:{port}", str(context.exception))


if __name__ == "__main__":
    unittest.main()
