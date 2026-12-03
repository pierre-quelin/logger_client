# Copyright (c) 2021-2026 - Pierre Quelin <pierre.quelin.1972@gmail.com>
# SPDX-License-Identifier: MIT
"""@file test_fake_server.py
@brief Integration tests for the fake Foundation logger server.
"""

import socket
import unittest

from logger_client.protocol import (
    CommandChannel,
    LineDecoder,
    LogLevel,
    RemoteCommandError,
    parse_logger_inventory,
)
from tests.fake_foundation_server import FakeFoundationServer


class FakeFoundationServerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.server = FakeFoundationServer()
        self.addCleanup(self.server.close)

    def test_gll_discovers_registered_modules_before_any_trace(self) -> None:
        with socket.create_connection(
            ("127.0.0.1", self.server.command_port), timeout=1
        ) as connection:
            response = CommandChannel(connection).request("gll")

        self.assertEqual(
            parse_logger_inventory(response),
            {"Core": LogLevel.INFO, "Telemetry": LogLevel.DEBUG},
        )

    def test_sll_changes_level_and_gll_reports_it(self) -> None:
        with socket.create_connection(
            ("127.0.0.1", self.server.command_port), timeout=1
        ) as connection:
            channel = CommandChannel(connection)
            result = channel.request("sll Core Warning")
            inventory = parse_logger_inventory(channel.request("gll"))

        self.assertEqual(result, ["Set Log Level of module Core to Warning."])
        self.assertEqual(inventory["Core"], LogLevel.WARNING)

    def test_multiline_command_response_keeps_blank_lines(self) -> None:
        with socket.create_connection(
            ("127.0.0.1", self.server.command_port), timeout=1
        ) as connection:
            response = CommandChannel(connection).request("help")

        self.assertEqual(
            response,
            ["Logger control commands:", "", "  gll [module]", "  sll <module> <level>"],
        )

    def test_remote_command_error_is_preserved(self) -> None:
        with socket.create_connection(
            ("127.0.0.1", self.server.command_port), timeout=1
        ) as connection:
            response = CommandChannel(connection).request("gll Missing")

        with self.assertRaises(RemoteCommandError):
            parse_logger_inventory(response)

    def test_sll_off_suppresses_emission_from_that_module(self) -> None:
        with socket.create_connection(
            ("127.0.0.1", self.server.command_port), timeout=1
        ) as connection:
            response = CommandChannel(connection).request("sll Core Off")

        self.assertEqual(response, ["Set Log Level of module Core to Off."])
        self.assertFalse(self.server.emit_log("Core", "critical", "suppressed"))
        self.assertTrue(self.server.emit_log("Telemetry", "debug", "still active"))

    def test_trace_port_streams_crlf_terminated_lines(self) -> None:
        with socket.create_connection(
            ("127.0.0.1", self.server.trace_port), timeout=1
        ) as connection:
            self.assertTrue(self.server.wait_for_trace_client())
            self.server.publish_trace("[time][1][Core][info] ready")
            decoder = LineDecoder()
            lines: list[str] = []
            while not lines:
                lines.extend(decoder.feed(connection.recv(4096)))
            self.assertEqual(lines, ["[time][1][Core][info] ready"])

    def test_trace_publish_without_clients_is_safe(self) -> None:
        self.server.publish_trace("[time][1][Core][info] no listeners yet")


if __name__ == "__main__":
    unittest.main()
