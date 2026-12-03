# Copyright (c) 2021-2026 - Pierre Quelin <pierre.quelin.1972@gmail.com>
# SPDX-License-Identifier: MIT
"""@file test_main_window.py
@brief Tests for the live logger client window.
"""

import os
import tempfile
import time
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEvent, QSettings, Qt
from PySide6.QtGui import QTextCursor
from PySide6.QtWidgets import QApplication

from logger_client.main_window import DEFAULT_MAX_LINES, MainWindow
from logger_client.protocol import LogLevel
from tests.fake_foundation_server import FakeFoundationServer


class MainWindowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.settings_dir = tempfile.TemporaryDirectory()
        QSettings.setPath(
            QSettings.IniFormat,
            QSettings.UserScope,
            cls.settings_dir.name,
        )
        cls.app = QApplication.instance() or QApplication([])

    @classmethod
    def tearDownClass(cls) -> None:
        cls.app.quit()
        cls.app = None
        cls.settings_dir.cleanup()

    def setUp(self) -> None:
        self.window = MainWindow()

    def tearDown(self) -> None:
        self.window.close()
        self.window.deleteLater()
        self.app.sendPostedEvents(None, QEvent.DeferredDelete)
        self.window = None

    def test_default_filter_keeps_first_log_from_unlisted_module(self) -> None:
        line = "[2026-12-01 21:00:00.123][42][NewModule][info] first trace"

        self.window._append_trace(line)

        self.assertIn(line, self.window._console.toPlainText())

    def test_only_recognized_level_word_is_colored(self) -> None:
        line = "[time][1][Core][error] message mentions error"
        self.window._append_trace(line)
        level_start = line.index("error")
        level_end = level_start + len("error")
        level_cursor = QTextCursor(self.window._console.document())
        level_cursor.setPosition(level_start)
        level_cursor.setPosition(level_end, QTextCursor.KeepAnchor)
        message_start = line.index("message")
        message_cursor = QTextCursor(self.window._console.document())
        message_cursor.setPosition(message_start)
        message_cursor.setPosition(
            message_start + len("message"),
            QTextCursor.KeepAnchor,
        )

        self.assertEqual(
            level_cursor.charFormat().foreground().color().name(),
            "#c53030",
        )
        self.assertNotEqual(
            message_cursor.charFormat().foreground().color().name(),
            "#c53030",
        )

    def test_module_filter_selects_multiple_modules_and_keeps_client_messages(self) -> None:
        self.window._append_trace("[time][1][Core][info] core message")
        self.window._append_trace("[time][1][Other][error] other message")
        self.window._append_trace("[time][1][Telemetry][debug] telemetry message")
        self.window._append_console_text("> help", "#555555")
        self.window._clear_module_selection()
        for module in ("Core", "Telemetry"):
            matches = self.window._module_filter_list.findItems(
                module, Qt.MatchExactly
            )
            self.assertEqual(len(matches), 1)
            matches[0].setCheckState(Qt.Checked)

        self.assertIn("core message", self.window._console.toPlainText())
        self.assertNotIn("other message", self.window._console.toPlainText())
        self.assertIn("telemetry message", self.window._console.toPlainText())
        self.assertIn("> help", self.window._console.toPlainText())

    def test_level_filter_selects_multiple_levels(self) -> None:
        self.window._append_trace("[time][1][Core][info] info message")
        self.window._append_trace("[time][1][Core][warning] warning message")
        self.window._append_trace("[time][1][Core][error] error message")
        self.assertNotIn(LogLevel.OFF, self.window._level_filter_checks)
        self.window._clear_level_selection()
        self.window._level_filter_checks[LogLevel.INFO].setChecked(True)
        self.window._level_filter_checks[LogLevel.ERROR].setChecked(True)

        text = self.window._console.toPlainText()
        self.assertIn("info message", text)
        self.assertNotIn("warning message", text)
        self.assertIn("error message", text)

    def test_module_search_filters_checklist_items(self) -> None:
        self.window._append_trace("[time][1][Core][info] core message")
        self.window._append_trace("[time][1][Telemetry][info] telemetry message")
        self.window._module_search.setText("tele")

        core = self.window._module_filter_list.findItems(
            "Core", Qt.MatchExactly
        )[0]
        telemetry = self.window._module_filter_list.findItems(
            "Telemetry", Qt.MatchExactly
        )[0]
        self.assertTrue(core.isHidden())
        self.assertFalse(telemetry.isHidden())

    def test_inventory_populates_module_level_selector(self) -> None:
        self.window._set_inventory({"Core": LogLevel.INFO})

        self.assertEqual(self.window._modules.topLevelItemCount(), 1)
        self.assertEqual(self.window._modules.topLevelItem(0).text(0), "Core")
        self.assertEqual(self.window._modules.topLevelItem(0).text(1), "Info")

    def test_default_line_limit_is_configured_on_console_document(self) -> None:
        self.assertEqual(self.window._console.document().maximumBlockCount(), DEFAULT_MAX_LINES)

    def test_recent_target_keeps_its_trace_port(self) -> None:
        self.window._remember_target("logger.example", 8123)
        self.window._load_recent_targets()
        self.window._target_combo.setCurrentIndex(0)

        self.assertEqual(self.window._target_combo.currentText(), "logger.example")
        self.assertEqual(self.window._trace_port.value(), 8123)

    def test_line_limit_bounds_retained_trace_history(self) -> None:
        self.window._set_max_lines(2)
        lines = [
            f"[time][1][Core][info] message {number}"
            for number in range(3)
        ]
        for line in lines:
            self.window._append_trace(line)

        self.assertEqual(len(self.window._entries), 2)
        self.assertNotIn("message 0", self.window._console.toPlainText())

    def test_scrolling_up_pauses_follow_and_returning_to_bottom_resumes(self) -> None:
        self.window.show()
        self.app.processEvents()
        initial_geometry = self.window.geometry()
        initial_size_hint = self.window.sizeHint()
        self.window._set_inventory(
            {"An unusually long logger module name": LogLevel.INFO}
        )
        self.window._set_connection_status("Déconnecté du flux de traces")
        for number in range(100):
            self.window._append_trace(
                f"[time][1][Core][info] before pause {number}"
            )
        self.app.processEvents()
        scrollbar = self.window._console.verticalScrollBar()
        self.assertGreater(scrollbar.maximum(), 0)
        scrollbar.setValue(0)
        self.app.processEvents()

        for number in range(100):
            self.window._append_trace(
                f"[time][1][Core][info] while paused {number}"
            )
        self.app.processEvents()
        self.assertEqual(scrollbar.value(), 0)

        scrollbar.setValue(scrollbar.maximum())
        self.app.processEvents()
        for number in range(5):
            self.window._append_trace(
                f"[time][1][Core][info] after resume {number}"
            )
        self.app.processEvents()

        self.assertEqual(scrollbar.value(), scrollbar.maximum())
        self.assertEqual(self.window.geometry(), initial_geometry)
        self.assertEqual(self.window.sizeHint(), initial_size_hint)

    def test_live_connection_receives_logs_and_controls_module_level(self) -> None:
        server = FakeFoundationServer()
        self.addCleanup(server.close)
        self.window._target_combo.setEditText("127.0.0.1")
        self.window._trace_port.setValue(server.trace_port)
        self.window._toggle_connection()
        self._process_events_until(
            lambda: self.window._modules.topLevelItemCount() == 2
        )
        self.assertEqual(self.window._status_label.text(), "Connecté")

        trace = "[time][1][Core][info] live trace"
        server.publish_trace(trace)
        self._process_events_until(lambda: trace in self.window._console.toPlainText())

        self.window._command_input.setText("sll Core Warning")
        self.window._send_button.click()
        self._process_events_until(lambda: server.levels["Core"] == "Warning")
        self.assertEqual(self.window._command_input.text(), "")
        self.assertIn(
            "Set Log Level of module Core to Warning.",
            self.window._console.toPlainText(),
        )
        self.window._disconnect()

    def _process_events_until(self, predicate, timeout: float = 3.0) -> None:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            self.app.processEvents()
            if predicate():
                return
            time.sleep(0.01)
        self.fail("Timed out waiting for the expected live UI state.")


if __name__ == "__main__":
    unittest.main()
