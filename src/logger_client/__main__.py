# Copyright (c) 2021-2026 - Pierre Quelin <pierre.quelin.1972@gmail.com>
# SPDX-License-Identifier: MIT
"""@file __main__.py
@brief Application startup entry point.
"""

from PySide6.QtWidgets import QApplication

from .main_window import MainWindow


def main() -> int:
    app = QApplication([])
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
