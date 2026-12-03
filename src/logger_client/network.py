# Copyright (c) 2021-2026 - Pierre Quelin <pierre.quelin.1972@gmail.com>
# SPDX-License-Identifier: MIT
"""@file network.py
@brief Threaded TCP connections for live Foundation logs.
"""

from __future__ import annotations

from queue import Empty, Queue
import socket
from threading import Event

from PySide6.QtCore import QThread, Signal

from .protocol import (
    CommandChannel,
    LogLevel,
    LineDecoder,
    ProtocolError,
    build_set_level_command,
    parse_logger_inventory,
)


class LoggerConnection(QThread):
    status_changed = Signal(str)
    trace_received = Signal(str)
    inventory_received = Signal(object)
    command_finished = Signal(str, object)
    error_occurred = Signal(str)

    def __init__(
        self,
        host: str,
        trace_port: int,
        command_port: int,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.host = host
        self.trace_port = trace_port
        self.command_port = command_port
        self._stop_requested = Event()
        self._commands: Queue[str] = Queue()

    def run(self) -> None:
        trace_socket: socket.socket | None = None
        command_socket: socket.socket | None = None
        try:
            trace_socket = _connect_socket(
                self.host, self.trace_port, "traces"
            )
            trace_socket.settimeout(0.1)
            command_socket = _connect_socket(
                self.host, self.command_port, "commandes"
            )
            command_socket.settimeout(5)
            command_channel = CommandChannel(command_socket)
            self.status_changed.emit("Connecté")

            try:
                inventory = parse_logger_inventory(command_channel.request("gll"))
                self.inventory_received.emit(inventory)
            except (OSError, ProtocolError, ValueError) as error:
                self.error_occurred.emit(f"Inventaire des modules impossible : {error}")

            decoder = LineDecoder()
            while not self._stop_requested.is_set():
                self._process_commands(command_channel)
                for line in decoder.finish():
                    self.trace_received.emit(line)
                try:
                    data = trace_socket.recv(65536)
                except socket.timeout:
                    continue
                if not data:
                    for line in decoder.finish():
                        self.trace_received.emit(line)
                    self.status_changed.emit("Déconnecté du flux de traces")
                    break
                for line in decoder.feed(data):
                    self.trace_received.emit(line)
            self._process_commands(command_channel)
        except (OSError, ProtocolError, ValueError) as error:
            if not self._stop_requested.is_set():
                self.error_occurred.emit(str(error))
                self.status_changed.emit("Connexion interrompue")
        finally:
            if trace_socket is not None:
                trace_socket.close()
            if command_socket is not None:
                command_socket.close()
            if self._stop_requested.is_set():
                self.status_changed.emit("Déconnecté")

    def send_command(self, command: str) -> None:
        self._commands.put(command)

    def set_log_level(self, module: str, level: LogLevel) -> None:
        self.send_command(build_set_level_command(module, level))

    def stop(self) -> None:
        self._stop_requested.set()
        self.wait(6000)

    def _process_commands(self, channel: CommandChannel) -> None:
        while not self._stop_requested.is_set():
            try:
                command = self._commands.get_nowait()
            except Empty:
                return
            try:
                response = channel.request(command)
            except (OSError, ProtocolError) as error:
                self.error_occurred.emit(f"Commande « {command} » échouée : {error}")
                self.status_changed.emit("Canal commandes interrompu")
                continue
            if command.casefold() == "gll":
                try:
                    self.inventory_received.emit(parse_logger_inventory(response))
                except ProtocolError as error:
                    self.error_occurred.emit(str(error))
            self.command_finished.emit(command, response)


def _connect_socket(host: str, port: int, channel: str) -> socket.socket:
    try:
        return socket.create_connection((host, port), timeout=5)
    except OSError as error:
        raise ConnectionError(
            f"Connexion au canal {channel} ({host}:{port}) impossible : {error}"
        ) from error
