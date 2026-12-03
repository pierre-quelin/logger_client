# Copyright (c) 2021-2026 - Pierre Quelin <pierre.quelin.1972@gmail.com>
# SPDX-License-Identifier: MIT
"""@file fake_foundation_server.py
@brief In-process TCP server simulating Foundation's live logger.
"""

from __future__ import annotations

import socket
from collections.abc import Callable
from datetime import datetime
import itertools
import signal
from threading import Event, Lock, Thread, get_native_id

from logger_client.protocol import LineDecoder, LogLevel


LOG_LEVEL_PRIORITY = {
    LogLevel.TRACE: 0,
    LogLevel.DEBUG: 1,
    LogLevel.INFO: 2,
    LogLevel.WARNING: 3,
    LogLevel.ERROR: 4,
    LogLevel.CRITICAL: 5,
    LogLevel.OFF: 6,
}


class FakeFoundationServer:
    def __init__(self) -> None:
        self.levels = {"Core": "Info", "Telemetry": "Debug"}
        self._stopping = Event()
        self._trace_connected = Event()
        self._lock = Lock()
        self._clients: set[socket.socket] = set()
        self._trace_clients: set[socket.socket] = set()
        self._workers: list[Thread] = []
        self._trace_listener, self._command_listener = self._bind_adjacent_ports()
        self.trace_port = self._trace_listener.getsockname()[1]
        self.command_port = self._command_listener.getsockname()[1]
        self._trace_listener.settimeout(0.1)
        self._command_listener.settimeout(0.1)
        self._acceptors = [
            Thread(
                target=self._accept_loop,
                args=(self._trace_listener, self._handle_trace, True),
                daemon=True,
            ),
            Thread(
                target=self._accept_loop,
                args=(self._command_listener, self._handle_commands, False),
                daemon=True,
            ),
        ]
        for thread in self._acceptors:
            thread.start()

    @staticmethod
    def _bind_adjacent_ports() -> tuple[socket.socket, socket.socket]:
        for _ in range(100):
            trace_listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            command_listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            try:
                trace_listener.bind(("127.0.0.1", 0))
                trace_port = trace_listener.getsockname()[1]
                if trace_port == 65535:
                    trace_listener.close()
                    command_listener.close()
                    continue
                command_listener.bind(("127.0.0.1", trace_port + 1))
                trace_listener.listen()
                command_listener.listen()
                return trace_listener, command_listener
            except OSError:
                trace_listener.close()
                command_listener.close()
        raise RuntimeError("Could not reserve adjacent ports for the fake server.")

    def wait_for_trace_client(self, timeout: float = 1.0) -> bool:
        return self._trace_connected.wait(timeout)

    def has_trace_clients(self) -> bool:
        with self._lock:
            return bool(self._trace_clients)

    def publish_trace(self, line: str) -> None:
        if "\r" in line or "\n" in line:
            raise ValueError("A fake trace must contain one line.")
        payload = line.encode("utf-8") + b"\r\n"
        with self._lock:
            clients = tuple(self._trace_clients)
        for client in clients:
            try:
                client.sendall(payload)
            except OSError:
                self._remove_client(client)

    def emit_log(self, module: str, level_name: str, message: str) -> bool:
        if module not in self.levels:
            return False
        try:
            level = LogLevel(level_name.title())
            configured_level = LogLevel(self.levels[module])
        except ValueError as error:
            raise ValueError(f"Unknown fake logger level: {level_name}") from error
        if level is LogLevel.OFF:
            raise ValueError("Off is a filter setting, not an emitted log level.")
        if (
            configured_level is LogLevel.OFF
            or LOG_LEVEL_PRIORITY[level] < LOG_LEVEL_PRIORITY[configured_level]
        ):
            return False
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
        self.publish_trace(
            f"[{timestamp}][{get_native_id()}][{module}]"
            f"[{level.value.lower()}] {message}"
        )
        return True

    def close(self) -> None:
        self._stopping.set()
        self._trace_listener.close()
        self._command_listener.close()
        with self._lock:
            clients = tuple(self._clients)
        for client in clients:
            try:
                client.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            client.close()
        for thread in self._acceptors:
            thread.join(timeout=1)
        with self._lock:
            workers = tuple(self._workers)
        for thread in workers:
            thread.join(timeout=1)

    def __enter__(self) -> FakeFoundationServer:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def _accept_loop(
        self,
        listener: socket.socket,
        handler: Callable[[socket.socket], None],
        trace_stream: bool,
    ) -> None:
        while not self._stopping.is_set():
            try:
                connection, _ = listener.accept()
            except socket.timeout:
                continue
            except OSError:
                return
            connection.settimeout(0.1)
            with self._lock:
                self._clients.add(connection)
                if trace_stream:
                    self._trace_clients.add(connection)
            thread = Thread(target=handler, args=(connection,), daemon=True)
            with self._lock:
                self._workers.append(thread)
            thread.start()

    def _handle_trace(self, connection: socket.socket) -> None:
        self._trace_connected.set()
        try:
            while not self._stopping.is_set():
                try:
                    if not connection.recv(1024):
                        break
                except socket.timeout:
                    continue
                except OSError:
                    break
        finally:
            self._remove_client(connection)

    def _handle_commands(self, connection: socket.socket) -> None:
        decoder = LineDecoder()
        try:
            while not self._stopping.is_set():
                try:
                    data = connection.recv(4096)
                except socket.timeout:
                    continue
                except OSError:
                    break
                if not data:
                    break
                for command in decoder.feed(data):
                    response = self._process_command(command)
                    payload = "\n".join(response).encode("utf-8") + b"\n.\n"
                    connection.sendall(payload)
        except OSError:
            pass
        finally:
            self._remove_client(connection)

    def _process_command(self, command: str) -> list[str]:
        parts = command.split()
        if not parts:
            return ["Error: empty command"]
        operation = parts[0].casefold()
        if operation == "gll":
            if len(parts) == 1:
                return [f"{name}: {self.levels[name]}" for name in sorted(self.levels)]
            if len(parts) == 2 and parts[1] in self.levels:
                return [f"Log Level of module {parts[1]} is {self.levels[parts[1]]}."]
            return [f'Error: no logger named "{parts[1]}"']
        if operation == "sll":
            if len(parts) != 3:
                return ["Usage: sll <module> <level>"]
            module, level_name = parts[1], parts[2].casefold()
            levels = {
                "trace": "Trace",
                "debug": "Debug",
                "info": "Info",
                "warning": "Warning",
                "warn": "Warning",
                "error": "Error",
                "critical": "Critical",
                "off": "Off",
            }
            if module not in self.levels:
                return [f'Error: no logger named "{module}"']
            if level_name not in levels:
                return [f'Error: unknown log level "{parts[2]}"']
            self.levels[module] = levels[level_name]
            return [f"Set Log Level of module {module} to {levels[level_name]}."]
        if operation == "help":
            return ["Logger control commands:", "", "  gll [module]", "  sll <module> <level>"]
        return [f'Unknown command "{parts[0]}".']

    def _remove_client(self, connection: socket.socket) -> None:
        with self._lock:
            self._clients.discard(connection)
            self._trace_clients.discard(connection)
        connection.close()


def main() -> None:
    server = FakeFoundationServer()
    stopping = Event()

    def request_shutdown(*_: object) -> None:
        stopping.set()

    signal.signal(signal.SIGINT, request_shutdown)
    signal.signal(signal.SIGTERM, request_shutdown)
    levels = itertools.cycle(("info", "debug", "warning", "error"))
    modules = itertools.cycle(("Core", "Telemetry"))
    counter = itertools.count(1)

    print("Fake Foundation logger listening on 127.0.0.1", flush=True)
    print(f"Trace port: {server.trace_port}", flush=True)
    print(f"Command port: {server.command_port}", flush=True)
    print("Commands: gll, sll <module> <level>, help", flush=True)
    print("Connect the client to the trace port to receive demo logs.", flush=True)
    try:
        while not stopping.wait(1):
            if server.has_trace_clients():
                module = next(modules)
                level = next(levels)
                number = next(counter)
                server.emit_log(
                    module,
                    level,
                    f"Demo log message {number}",
                )
    finally:
        server.close()


if __name__ == "__main__":
    main()
