# Copyright (c) 2021-2026 - Pierre Quelin <pierre.quelin.1972@gmail.com>
# SPDX-License-Identifier: MIT
"""@file test_protocol.py
@brief Unit tests for the Foundation text protocol.
"""

import socket
import threading
import unittest

from logger_client.protocol import (
    CommandChannel,
    CommandResponseDecoder,
    IncompleteResponseError,
    LineDecoder,
    LogLevel,
    ProtocolError,
    RemoteCommandError,
    build_set_level_command,
    command_port_for,
    encode_command,
    parse_log_line,
    parse_logger_inventory,
)


class LineDecoderTests(unittest.TestCase):
    def test_decodes_fragmented_and_coalesced_utf8_lines(self) -> None:
        decoder = LineDecoder()

        self.assertEqual(decoder.feed(b"first\r"), [])
        self.assertEqual(decoder.feed(b"\ncaf\xc3"), ["first"])
        self.assertEqual(decoder.feed(b"\xa9\nlast\n"), ["café", "last"])
        self.assertEqual(decoder.finish(), [])

    def test_finish_returns_a_final_line_without_newline(self) -> None:
        decoder = LineDecoder()

        self.assertEqual(decoder.feed(b"partial"), [])
        self.assertEqual(decoder.finish(), ["partial"])


class CommandProtocolTests(unittest.TestCase):
    def test_response_decoder_preserves_blank_lines_and_multiple_frames(self) -> None:
        decoder = CommandResponseDecoder()

        self.assertEqual(decoder.feed(b"help line\n\n"), [])
        self.assertEqual(
            decoder.feed(b"more help\n.\nModule: Debug\n.\n"),
            [("help line", "", "more help"), ("Module: Debug",)],
        )

    def test_command_encoding_rejects_line_injection(self) -> None:
        self.assertEqual(encode_command("  gll  "), b"gll\n")
        with self.assertRaises(ValueError):
            encode_command("gll\nsll Core Off")

    def test_set_level_command_uses_canonical_level_name(self) -> None:
        self.assertEqual(
            build_set_level_command("Core", "warn"),
            "sll Core Warning",
        )
        self.assertEqual(
            build_set_level_command("Core", LogLevel.DEBUG),
            "sll Core Debug",
        )

    def test_set_level_command_rejects_invalid_module_and_level(self) -> None:
        with self.assertRaises(ValueError):
            build_set_level_command("Core Module", LogLevel.INFO)
        with self.assertRaises(ValueError):
            build_set_level_command("Core", "verbose")

    def test_command_port_is_adjacent_and_validated(self) -> None:
        self.assertEqual(command_port_for(8023), 8024)
        with self.assertRaises(ValueError):
            command_port_for(65535)

    def test_inventory_parses_modules_registered_before_logging(self) -> None:
        self.assertEqual(
            parse_logger_inventory(["Core: Debug", "Telemetry: Warning"]),
            {"Core": LogLevel.DEBUG, "Telemetry": LogLevel.WARNING},
        )
        self.assertEqual(parse_logger_inventory(["No loggers registered."]), {})

    def test_inventory_reports_remote_and_malformed_responses(self) -> None:
        with self.assertRaises(RemoteCommandError):
            parse_logger_inventory(['Error: no logger named "Missing"'])
        with self.assertRaises(ProtocolError):
            parse_logger_inventory(["not an inventory row"])
        with self.assertRaises(ProtocolError):
            parse_logger_inventory(["Core: Verbose"])

    def test_command_channel_reports_incomplete_response(self) -> None:
        client, server = socket.socketpair()

        def close_after_read() -> None:
            server.recv(1024)
            server.close()

        peer = threading.Thread(target=close_after_read)
        peer.start()
        try:
            with self.assertRaises(IncompleteResponseError):
                CommandChannel(client).request("gll")
        finally:
            client.close()
            peer.join(timeout=1)


class LogLineTests(unittest.TestCase):
    def test_parses_spdlog_line_and_level(self) -> None:
        line = (
            "[2026-12-01 21:00:00.123][42][Core][warning] "
            "device temperature high"
        )

        entry = parse_log_line(line)

        self.assertIsNotNone(entry)
        assert entry is not None
        self.assertEqual(entry.raw, line)
        self.assertEqual(entry.timestamp, "2026-12-01 21:00:00.123")
        self.assertEqual(entry.thread_id, "42")
        self.assertEqual(entry.module, "Core")
        self.assertEqual(entry.level, LogLevel.WARNING)
        self.assertEqual(
            line[entry.level_start : entry.level_end],
            "warning",
        )
        self.assertEqual(entry.message, "device temperature high")

    def test_preserves_unknown_or_malformed_lines_for_raw_display(self) -> None:
        unknown_level = parse_log_line("[time][1][Core][notice] message")
        self.assertIsNotNone(unknown_level)
        assert unknown_level is not None
        self.assertIsNone(unknown_level.level)
        self.assertEqual(unknown_level.raw, "[time][1][Core][notice] message")
        self.assertIsNone(parse_log_line("not a spdlog line"))


if __name__ == "__main__":
    unittest.main()
