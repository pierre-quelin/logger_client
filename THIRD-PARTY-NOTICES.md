# Third-Party Notices

Foundation Logger Client itself is licensed under the [MIT License](LICENSE).
Prebuilt binary packages include third-party components under their own licenses,
summarized below.

## Qt 6 and PySide6 (Qt for Python)

- **Version**: `PySide6==6.12.0` / `shiboken6==6.12.0` (Qt 6.12.0)
- **License**: `LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only` (used here under
  **LGPL-3.0**; full texts in `LICENSES/LGPL-3.0.txt` and `LICENSES/GPL-3.0.txt`).
- **Dynamic linking**: Prebuilt releases are packaged in PyInstaller `--onedir`
  mode so the Qt and PySide6 shared libraries remain separate files that end
  users can inspect, debug, or replace with compatible versions.
- **Corresponding source code**:
  - PySide6 / shiboken6: https://code.qt.io/cgit/pyside/pyside-setup.git/ and https://pypi.org/project/PySide6/
  - Qt 6: https://code.qt.io/cgit/qt/ and https://download.qt.io/official_releases/qt/

## Build Tooling

- **PyInstaller** — `GPL-2.0-or-later WITH Bootloader-exception`. The bootloader
  exception explicitly permits distributing combined executables without
  imposing GPL terms on the packaged application.
