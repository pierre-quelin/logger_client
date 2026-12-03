# Copyright (c) 2021-2026 - Pierre Quelin <pierre.quelin.1972@gmail.com>
# SPDX-License-Identifier: MIT
"""@file protocol.py
@brief Text protocol and Foundation log-line parsing.
"""

from __future__ import annotations

from codecs import getincrementaldecoder
from dataclasses import dataclass
from enum import Enum
import re
import socket
from threading import Lock


DEFAULT_TRACE_PORT = 8023
RESPONSE_TERMINATOR = "."
_LOG_LEVELS = {
    "trace": "Trace",
    "debug": "Debug",
    "info": "Info",
    "warn": "Warning",
    "warning": "Warning",
    "error": "Error",
    "critical": "Critical",
    "off": "Off",
}


class LogLevel(str, Enum):
    TRACE = "Trace"
    DEBUG = "Debug"
    INFO = "Info"
    WARNING = "Warning"
    ERROR = "Error"
    CRITICAL = "Critical"
    OFF = "Off"


class ProtocolError(ValueError):
    pass


class IncompleteResponseError(ProtocolError):
    pass


class RemoteCommandError(ProtocolError):
    pass


@dataclass(frozen=True)
class LogEntry:
    raw: str
    timestamp: str
    thread_id: str
    module: str
    level: LogLevel | None
    level_start: int | None
    level_end: int | None
    message: str


class LineDecoder:
    def __init__(self) -> None:
        self._decoder = getincrementaldecoder("utf-8")(errors="replace")
        self._buffer = ""

    def feed(self, data: bytes) -> list[str]:
        self._buffer += self._decoder.decode(data)
        lines: list[str] = []
        while "\n" in self._buffer:
            line, self._buffer = self._buffer.split("\n", 1)
            lines.append(self._without_carriage_return(line))
        return lines

    def finish(self) -> list[str]:
        self._buffer += self._decoder.decode(b"", final=True)
        if not self._buffer:
            return []
        line = self._without_carriage_return(self._buffer)
        self._buffer = ""
        return [line]

    @staticmethod
    def _without_carriage_return(line: str) -> str:
        return line[:-1] if line.endswith("\r") else line


class CommandResponseDecoder:
    def __init__(self) -> None:
        self._lines = LineDecoder()
        self._current_response: list[str] = []

    def feed(self, data: bytes) -> list[tuple[str, ...]]:
        responses: list[tuple[str, ...]] = []
        for line in self._lines.feed(data):
            if line == RESPONSE_TERMINATOR:
                responses.append(tuple(self._current_response))
                self._current_response.clear()
            else:
                self._current_response.append(line)
        return responses

    def finish(self) -> None:
        self._current_response.extend(self._lines.finish())
        raise IncompleteResponseError(
            "The command connection closed before the response terminator."
        )


class CommandChannel:
    def __init__(self, connection: socket.socket) -> None:
        self._connection = connection
        self._decoder = CommandResponseDecoder()
        self._lock = Lock()

    def request(self, command: str) -> list[str]:
        payload = encode_command(command)
        with self._lock:
            self._connection.sendall(payload)
            while True:
                data = self._connection.recv(4096)
                if not data:
                    self._decoder.finish()
                responses = self._decoder.feed(data)
                if len(responses) > 1:
                    raise ProtocolError(
                        "Received more than one response for a single command."
                    )
                if responses:
                    return list(responses[0])


_LOG_LINE_PATTERN = re.compile(
    r"^\[(?P<timestamp>[^\]\r\n]+)\]"
    r"\[(?P<thread_id>[^\]\r\n]+)\]"
    r"\[(?P<module>[^\]\r\n]*)\]"
    r"\[(?P<level>[^\]\r\n]+)\] "
    r"(?P<message>.*)$"
)


def command_port_for(trace_port: int) -> int:
    if not 1 <= trace_port < 65535:
        raise ValueError("The trace port must be between 1 and 65534.")
    return trace_port + 1


def encode_command(command: str) -> bytes:
    if "\r" in command or "\n" in command:
        raise ValueError("A command must contain exactly one line.")
    command = command.strip()
    if not command:
        raise ValueError("A command cannot be empty.")
    return command.encode("utf-8") + b"\n"


def build_set_level_command(module: str, level: LogLevel | str) -> str:
    if not module or any(character.isspace() for character in module):
        raise ValueError("A module name must be a non-empty word.")
    level_name = level.value if isinstance(level, LogLevel) else level
    canonical_level = _LOG_LEVELS.get(level_name.casefold())
    if canonical_level is None:
        raise ValueError(f"Unknown log level: {level_name}")
    return f"sll {module} {canonical_level}"


def parse_logger_inventory(response: list[str]) -> dict[str, LogLevel]:
    if response == ["No loggers registered."]:
        return {}
    if not response:
        raise ProtocolError("The logger inventory response is empty.")

    levels_by_name = {level.value.casefold(): level for level in LogLevel}
    inventory: dict[str, LogLevel] = {}
    for line in response:
        if line.startswith("Error:"):
            raise RemoteCommandError(line)
        module, separator, level_name = line.rpartition(": ")
        if not separator or not module:
            raise ProtocolError(f"Invalid logger inventory row: {line!r}")
        level = levels_by_name.get(level_name.casefold())
        if level is None:
            raise ProtocolError(f"Unknown log level in inventory: {level_name!r}")
        if module in inventory:
            raise ProtocolError(f"Duplicate logger in inventory: {module!r}")
        inventory[module] = level
    return inventory


def parse_log_line(line: str) -> LogEntry | None:
    match = _LOG_LINE_PATTERN.fullmatch(line)
    if match is None:
        return None

    fields = match.groupdict()
    level_name = _LOG_LEVELS.get(fields["level"].casefold())
    level = LogLevel(level_name) if level_name is not None else None
    return LogEntry(
        raw=line,
        timestamp=fields["timestamp"],
        thread_id=fields["thread_id"],
        module=fields["module"],
        level=level,
        level_start=match.start("level") if level is not None else None,
        level_end=match.end("level") if level is not None else None,
        message=fields["message"],
    )
