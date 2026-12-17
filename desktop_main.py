"""PyInstaller entry point for the livephoto-toolkit desktop app.

The GUI itself lives in ``livephoto_toolkit.gui`` (installed with the package);
this thin wrapper exists so PyInstaller has a top-level script to freeze:

    pip install . pyinstaller
    pyinstaller --onefile --windowed --name livephoto-toolkit-desktop desktop_main.py

On macOS ``--windowed`` produces ``dist/livephoto-toolkit-desktop.app``; on Windows
``dist/livephoto-toolkit-desktop.exe``; on Linux ``dist/livephoto-toolkit-desktop``.
"""

from livephoto_toolkit.gui import main

if __name__ == "__main__":
    raise SystemExit(main())
