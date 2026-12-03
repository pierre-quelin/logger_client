# Copyright (c) 2021-2026 - Pierre Quelin <pierre.quelin.1972@gmail.com>
# SPDX-License-Identifier: MIT
"""@file main_window.py
@brief Main PySide6 window for the Foundation logger client.
"""

from __future__ import annotations

from collections import deque
import json

from PySide6.QtCore import QCoreApplication, Qt, QSettings, Slot
from PySide6.QtGui import QColor, QFont, QTextCharFormat, QTextCursor
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDockWidget,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QListWidget,
    QListWidgetItem,
    QPlainTextEdit,
    QPushButton,
    QSplitter,
    QSpinBox,
    QStatusBar,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
    QInputDialog,
)

from .network import LoggerConnection
from .protocol import (
    DEFAULT_TRACE_PORT,
    LogEntry,
    LogLevel,
    command_port_for,
    parse_log_line,
)

APP_NAME = "Foundation Logger Client"
ORGANIZATION_NAME = "Foundation"
MAX_RECENT_TARGETS = 8
DEFAULT_MAX_LINES = 20_000
LEVEL_COLORS = {
    LogLevel.TRACE: "#8a8a8a",
    LogLevel.DEBUG: "#3975a8",
    LogLevel.INFO: "#202020",
    LogLevel.WARNING: "#aa7300",
    LogLevel.ERROR: "#c53030",
    LogLevel.CRITICAL: "#8c1d40",
    LogLevel.OFF: "#777777",
}
DISPLAY_LEVELS = tuple(level for level in LogLevel if level is not LogLevel.OFF)


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        QSettings.setDefaultFormat(QSettings.IniFormat)
        QCoreApplication.setOrganizationName(ORGANIZATION_NAME)
        QCoreApplication.setApplicationName(APP_NAME)
        self._settings = QSettings()
        self._connection: LoggerConnection | None = None
        self._entries: deque[tuple[str, LogEntry | None]] = deque()
        self._known_modules: set[str] = set()
        self._selected_modules: set[str] | None = None
        self._selected_levels: set[LogLevel] | None = None
        self._level_filter_checks: dict[LogLevel, QCheckBox] = {}
        self._max_lines = self._read_max_lines()
        self._build_ui()
        self._load_recent_targets()
        self.setWindowTitle(APP_NAME)
        self.resize(1100, 700)

    def _build_ui(self) -> None:
        root = QWidget(self)
        layout = QVBoxLayout(root)
        layout.setContentsMargins(8, 8, 8, 8)

        connection_row = QHBoxLayout()
        self._target_combo = QComboBox()
        self._target_combo.setEditable(True)
        self._target_combo.setInsertPolicy(QComboBox.NoInsert)
        self._target_combo.setPlaceholderText("Hôte ou adresse IP")
        self._target_combo.setEditText("127.0.0.1")
        self._target_combo.currentIndexChanged.connect(
            self._select_recent_target
        )
        self._target_combo.setMinimumWidth(180)
        self._trace_port = QSpinBox()
        self._trace_port.setRange(1, 65534)
        self._trace_port.setValue(DEFAULT_TRACE_PORT)
        self._trace_port.setToolTip(
            f"Port commandes : {self._trace_port.value() + 1}"
        )
        self._connect_button = QPushButton("Connecter")
        self._connect_button.clicked.connect(self._toggle_connection)
        self._status_label = QLabel("Déconnecté")
        self._status_label.setFixedWidth(150)
        connection_row.addWidget(QLabel("Cible"))
        connection_row.addWidget(self._target_combo, 1)
        connection_row.addWidget(QLabel("Port traces"))
        connection_row.addWidget(self._trace_port)
        connection_row.addWidget(self._connect_button)
        connection_row.addWidget(self._status_label)
        layout.addLayout(connection_row)

        self._console = QPlainTextEdit()
        self._console.setReadOnly(True)
        self._console.setLineWrapMode(QPlainTextEdit.NoWrap)
        font = QFont("monospace")
        font.setStyleHint(QFont.Monospace)
        self._console.setFont(font)
        self._console.document().setMaximumBlockCount(self._max_lines)
        layout.addWidget(self._console, 1)

        controls = QHBoxLayout()
        clear_button = QPushButton("Effacer")
        clear_button.clicked.connect(self._clear_console)
        controls.addStretch(1)
        controls.addWidget(clear_button)
        layout.addLayout(controls)

        command_row = QHBoxLayout()
        self._command_input = QLineEdit()
        self._command_input.setPlaceholderText("Commande logger, par ex. help ou gll")
        self._command_input.returnPressed.connect(self._send_command)
        self._send_button = QPushButton("Envoyer")
        command_row.addWidget(QLabel("Commande"))
        command_row.addWidget(self._command_input, 1)
        command_row.addWidget(self._send_button)
        layout.addLayout(command_row)
        self._send_button.clicked.connect(lambda: self._send_command())
        self.setCentralWidget(root)

        dock_contents = QWidget(self)
        dock_layout = QVBoxLayout(dock_contents)
        dock_layout.setContentsMargins(4, 4, 4, 4)
        dock_splitter = QSplitter(Qt.Vertical, dock_contents)

        filter_group = QGroupBox("Filtres d'affichage", dock_splitter)
        filter_layout = QVBoxLayout(filter_group)
        filter_layout.addWidget(QLabel("Modules"))
        self._module_search = QLineEdit()
        self._module_search.setPlaceholderText("Rechercher un module")
        self._module_search.textChanged.connect(self._filter_module_items)
        filter_layout.addWidget(self._module_search)
        self._module_filter_list = QListWidget()
        self._module_filter_list.setMinimumHeight(100)
        self._module_filter_list.itemChanged.connect(
            self._module_selection_changed
        )
        filter_layout.addWidget(self._module_filter_list, 1)

        module_buttons = QHBoxLayout()
        select_all_modules = QPushButton("Tous")
        select_all_modules.clicked.connect(lambda: self._select_all_modules())
        clear_modules = QPushButton("Aucun")
        clear_modules.clicked.connect(lambda: self._clear_module_selection())
        module_buttons.addWidget(select_all_modules)
        module_buttons.addWidget(clear_modules)
        filter_layout.addLayout(module_buttons)

        filter_layout.addWidget(QLabel("Niveaux affichés"))
        level_layout = QGridLayout()
        for index, level in enumerate(DISPLAY_LEVELS):
            check = QCheckBox(level.value)
            check.setChecked(True)
            check.toggled.connect(
                lambda checked, selected_level=level:
                    self._level_selection_changed(selected_level, checked)
            )
            self._level_filter_checks[level] = check
            level_layout.addWidget(check, index // 3, index % 3)
        filter_layout.addLayout(level_layout)
        level_buttons = QHBoxLayout()
        select_all_levels = QPushButton("Tous les niveaux")
        select_all_levels.clicked.connect(lambda: self._select_all_levels())
        clear_levels = QPushButton("Aucun niveau")
        clear_levels.clicked.connect(lambda: self._clear_level_selection())
        level_buttons.addWidget(select_all_levels)
        level_buttons.addWidget(clear_levels)
        filter_layout.addLayout(level_buttons)

        logger_group = QGroupBox("Niveaux du logger distant", dock_splitter)
        logger_layout = QVBoxLayout(logger_group)
        self._modules = QTreeWidget()
        self._modules.setHeaderLabels(["Sous-module", "Niveau"])
        self._modules.setRootIsDecorated(False)
        logger_layout.addWidget(self._modules)
        dock_splitter.setChildrenCollapsible(False)
        dock_splitter.setSizes([420, 280])
        dock_layout.addWidget(dock_splitter)

        dock = QDockWidget("Modules, niveaux et filtres", self)
        dock.setObjectName("ModulesDock")
        dock.setWidget(dock_contents)
        self.addDockWidget(Qt.RightDockWidgetArea, dock)

        self._create_menus()
        self.setStatusBar(QStatusBar(self))
        self._trace_port.valueChanged.connect(
            lambda port: self._trace_port.setToolTip(
                f"Port commandes : {port + 1}"
            )
        )

    def _create_menus(self) -> None:
        settings_menu = self.menuBar().addMenu("Préférences")
        settings_menu.addAction("Limite de lignes…", self._configure_max_lines)

    def _read_max_lines(self) -> int:
        try:
            value = int(self._settings.value("display/max_lines", DEFAULT_MAX_LINES))
        except (TypeError, ValueError):
            value = DEFAULT_MAX_LINES
        return min(max(value, 100), 1_000_000)

    @Slot()
    def _configure_max_lines(self) -> None:
        value, accepted = QInputDialog.getInt(
            self,
            APP_NAME,
            "Nombre maximal de lignes conservées :",
            self._max_lines,
            100,
            1_000_000,
            1000,
        )
        if not accepted:
            return
        self._set_max_lines(value)

    def _set_max_lines(self, value: int) -> None:
        self._max_lines = value
        self._settings.setValue("display/max_lines", value)
        self._console.document().setMaximumBlockCount(value)
        while len(self._entries) > value:
            self._entries.popleft()
        self._rebuild_console()

    @Slot()
    def _toggle_connection(self) -> None:
        if self._connection is not None:
            self._disconnect()
            return
        host = self._target_combo.currentText().strip()
        if not host:
            QMessageBox.warning(self, APP_NAME, "Saisissez un hôte ou une adresse IP.")
            return
        try:
            command_port = command_port_for(self._trace_port.value())
        except ValueError as error:
            QMessageBox.warning(self, APP_NAME, str(error))
            return
        self._remember_target(host, self._trace_port.value())
        connection = LoggerConnection(
            host,
            self._trace_port.value(),
            command_port,
            self,
        )
        connection.status_changed.connect(self._set_connection_status)
        connection.trace_received.connect(self._append_trace)
        connection.inventory_received.connect(self._set_inventory)
        connection.command_finished.connect(self._display_command_response)
        connection.error_occurred.connect(self._display_error)
        connection.finished.connect(self._connection_finished)
        self._connection = connection
        self._connect_button.setText("Déconnecter")
        self._set_connection_status("Connexion…")
        connection.start()

    def _disconnect(self) -> None:
        connection = self._connection
        if connection is None:
            return
        self._connection = None
        self._connect_button.setText("Connecter")
        self._set_connection_status("Déconnexion…")
        connection.stop()
        self._set_connection_status("Déconnecté")

    @Slot()
    def _connection_finished(self) -> None:
        connection = self.sender()
        if connection is self._connection:
            self._connection = None
            self._connect_button.setText("Connecter")

    @Slot(str)
    def _set_connection_status(self, status: str) -> None:
        self._status_label.setText(status)
        self._status_label.setToolTip(status)
        if status in {"Connexion interrompue", "Déconnecté du flux de traces"}:
            self._connect_button.setText("Connecter")

    @Slot(str)
    def _display_error(self, message: str) -> None:
        self.statusBar().showMessage(message, 10_000)
        self._append_console_text(f"[Client] Erreur : {message}", "#c53030")

    @Slot(object)
    def _set_inventory(self, inventory: dict[str, LogLevel]) -> None:
        self._modules.clear()
        self._known_modules.update(inventory)
        for module, level in sorted(inventory.items()):
            item = QTreeWidgetItem([module, level.value])
            self._modules.addTopLevelItem(item)
            selector = QComboBox(self._modules)
            selector.addItems([level.value for level in LogLevel])
            selector.setCurrentText(level.value)
            selector.currentTextChanged.connect(
                lambda new_level, module_name=module:
                    self._change_level(module_name, new_level)
            )
            self._modules.setItemWidget(item, 1, selector)
        self._refresh_module_filter()

    def _change_level(self, module: str, level_name: str) -> None:
        if self._connection is None:
            return
        try:
            level = LogLevel(level_name)
        except ValueError:
            return
        self._connection.set_log_level(module, level)

    def _send_command(self, command: str | None = None) -> None:
        if self._connection is None:
            self._display_error("Connectez-vous avant d'envoyer une commande.")
            return
        text = self._command_input.text().strip() if command is None else command
        if not text:
            return
        self._append_console_text(f"> {text}", "#555555")
        self._connection.send_command(text)
        if command is None:
            self._command_input.clear()

    @Slot(str, object)
    def _display_command_response(self, command: str, response: list[str]) -> None:
        self.statusBar().showMessage(f"Réponse à : {command}", 3000)
        for line in response:
            self._append_console_text(line, "#555555")

    @Slot(str)
    def _append_trace(self, line: str) -> None:
        entry = parse_log_line(line)
        self._entries.append((line, entry))
        if len(self._entries) > self._max_lines:
            self._entries.popleft()
        if entry is not None and entry.module not in self._known_modules:
            self._refresh_module_filter()
        if self._passes_filters(entry):
            self._render_console_line(line, entry)

    def _append_console_text(self, text: str, color: str) -> None:
        self._append_transcript_line(text, None, color)

    def _append_transcript_line(
        self,
        text: str,
        entry: LogEntry | None,
        color: str | None = None,
    ) -> None:
        self._entries.append((text, entry))
        if len(self._entries) > self._max_lines:
            self._entries.popleft()
        self._render_console_line(text, entry, color)

    def _render_console_line(
        self,
        text: str,
        entry: LogEntry | None,
        color: str | None = None,
    ) -> None:
        scrollbar = self._console.verticalScrollBar()
        scroll_value = scrollbar.value()
        follow_tail = scroll_value >= scrollbar.maximum()
        cursor = self._console.textCursor()
        cursor.movePosition(QTextCursor.End)
        if color is not None:
            format_ = QTextCharFormat()
            format_.setForeground(QColor(color))
            cursor.insertText(text, format_)
        elif (
            entry is not None
            and entry.level is not None
            and entry.level_start is not None
            and entry.level_end is not None
        ):
            level_format = QTextCharFormat()
            level_format.setForeground(QColor(LEVEL_COLORS[entry.level]))
            cursor.insertText(text[: entry.level_start], QTextCharFormat())
            cursor.insertText(
                text[entry.level_start : entry.level_end],
                level_format,
            )
            cursor.insertText(text[entry.level_end :], QTextCharFormat())
        else:
            cursor.insertText(text, QTextCharFormat())
        cursor.insertText("\n", QTextCharFormat())
        self._console.setTextCursor(cursor)
        if follow_tail:
            self._scroll_to_bottom()
        else:
            scrollbar.setValue(scroll_value)

    def _append_log_line(self, line: str, entry: LogEntry | None) -> None:
        self._render_console_line(line, entry)

    def _passes_filters(self, entry: LogEntry | None) -> bool:
        if entry is None:
            return True
        if (
            self._selected_modules is not None
            and entry.module not in self._selected_modules
        ):
            return False
        if self._selected_levels is not None and (
            entry.level is None or entry.level not in self._selected_levels
        ):
            return False
        return True

    def _refresh_module_filter(self) -> None:
        self._known_modules.update(
            {entry.module for _, entry in self._entries if entry is not None}
            | {
                self._modules.topLevelItem(index).text(0)
                for index in range(self._modules.topLevelItemCount())
            }
        )
        if self._selected_modules is not None:
            self._selected_modules.intersection_update(self._known_modules)
            if self._selected_modules == self._known_modules:
                self._selected_modules = None

        self._module_filter_list.blockSignals(True)
        self._module_filter_list.clear()
        for module in sorted(self._known_modules):
            item = QListWidgetItem(module)
            item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
            item.setCheckState(
                Qt.Checked
                if self._selected_modules is None
                or module in self._selected_modules
                else Qt.Unchecked
            )
            self._module_filter_list.addItem(item)
        self._module_filter_list.blockSignals(False)
        self._filter_module_items(self._module_search.text())

    @Slot(str)
    def _filter_module_items(self, query: str) -> None:
        normalized_query = query.casefold()
        for index in range(self._module_filter_list.count()):
            item = self._module_filter_list.item(index)
            item.setHidden(normalized_query not in item.text().casefold())

    @Slot()
    def _select_all_modules(self) -> None:
        self._selected_modules = None
        self._sync_module_filter_items()
        self._rebuild_console()

    @Slot()
    def _clear_module_selection(self) -> None:
        self._selected_modules = set()
        self._sync_module_filter_items()
        self._rebuild_console()

    def _module_selection_changed(self, item: QListWidgetItem) -> None:
        if self._selected_modules is None:
            self._selected_modules = set(self._known_modules)
        if item.checkState() == Qt.Checked:
            self._selected_modules.add(item.text())
        else:
            self._selected_modules.discard(item.text())
        if self._selected_modules == self._known_modules:
            self._selected_modules = None
        self._rebuild_console()

    def _sync_module_filter_items(self) -> None:
        self._module_filter_list.blockSignals(True)
        for index in range(self._module_filter_list.count()):
            item = self._module_filter_list.item(index)
            item.setCheckState(
                Qt.Checked
                if self._selected_modules is None
                or item.text() in self._selected_modules
                else Qt.Unchecked
            )
        self._module_filter_list.blockSignals(False)

    def _level_selection_changed(
        self,
        level: LogLevel,
        checked: bool,
    ) -> None:
        selected_levels = (
            set(DISPLAY_LEVELS)
            if self._selected_levels is None
            else set(self._selected_levels)
        )
        if checked:
            selected_levels.add(level)
        else:
            selected_levels.discard(level)
        self._selected_levels = (
            None if selected_levels == set(DISPLAY_LEVELS) else selected_levels
        )
        self._rebuild_console()

    @Slot()
    def _select_all_levels(self) -> None:
        self._selected_levels = None
        self._sync_level_filter_checks()
        self._rebuild_console()

    @Slot()
    def _clear_level_selection(self) -> None:
        self._selected_levels = set()
        self._sync_level_filter_checks()
        self._rebuild_console()

    def _sync_level_filter_checks(self) -> None:
        for level, checkbox in self._level_filter_checks.items():
            checkbox.blockSignals(True)
            checkbox.setChecked(
                self._selected_levels is None or level in self._selected_levels
            )
            checkbox.blockSignals(False)

    @Slot()
    def _rebuild_console(self) -> None:
        self._console.clear()
        for line, entry in self._entries:
            if self._passes_filters(entry):
                self._append_log_line(line, entry)

    @Slot()
    def _clear_console(self) -> None:
        self._entries.clear()
        self._console.clear()

    def _scroll_to_bottom(self) -> None:
        scrollbar = self._console.verticalScrollBar()
        scrollbar.setValue(scrollbar.maximum())

    def _load_recent_targets(self) -> None:
        targets = self._read_recent_targets()
        self._target_combo.blockSignals(True)
        for host, port in targets:
            self._target_combo.addItem(f"{host}:{port}", (host, port))
        self._target_combo.setCurrentIndex(-1)
        self._target_combo.setEditText("127.0.0.1")
        self._target_combo.blockSignals(False)

    def _read_recent_targets(self) -> list[tuple[str, int]]:
        stored = self._settings.value("connection/recent_targets", "[]")
        if isinstance(stored, str):
            try:
                values = json.loads(stored)
            except json.JSONDecodeError:
                values = []
        elif isinstance(stored, list):
            values = stored
        else:
            values = []
        targets: list[tuple[str, int]] = []
        for value in values:
            if isinstance(value, dict):
                host, port = value.get("host"), value.get("port")
            elif isinstance(value, str):
                host, port = value, DEFAULT_TRACE_PORT
            else:
                continue
            if isinstance(host, str) and host and isinstance(port, int):
                if 1 <= port <= 65534 and (host, port) not in targets:
                    targets.append((host, port))
        return targets[:MAX_RECENT_TARGETS]

    def _remember_target(self, host: str, port: int) -> None:
        recent = [(host, port)] + [
            target for target in self._read_recent_targets()
            if target != (host, port)
        ]
        recent = recent[:MAX_RECENT_TARGETS]
        self._settings.setValue(
            "connection/recent_targets",
            json.dumps(
                [{"host": target_host, "port": target_port} for target_host, target_port in recent]
            ),
        )
        self._target_combo.clear()
        for target_host, target_port in recent:
            self._target_combo.addItem(
                f"{target_host}:{target_port}", (target_host, target_port)
            )
        self._target_combo.setCurrentIndex(-1)
        self._target_combo.setEditText(host)
        self._trace_port.setValue(port)

    @Slot(int)
    def _select_recent_target(self, index: int) -> None:
        target = self._target_combo.itemData(index)
        if not isinstance(target, tuple) or len(target) != 2:
            return
        host, port = target
        if not isinstance(host, str) or not isinstance(port, int):
            return
        self._target_combo.blockSignals(True)
        self._target_combo.setCurrentIndex(-1)
        self._target_combo.setEditText(host)
        self._target_combo.blockSignals(False)
        self._trace_port.setValue(port)

    def closeEvent(self, event) -> None:
        if self._connection is not None:
            self._disconnect()
        super().closeEvent(event)
