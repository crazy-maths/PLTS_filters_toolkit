"""Launcher for running from a source checkout: `python app.py` (run.bat / run.sh call it).
After `pip install .` the same program starts with `plts-toolkit` or `python -m plts_toolkit`."""

import sys

if sys.version_info < (3, 11):
    sys.exit(f"PLTS Toolkit needs Python 3.11 or newer; this is Python {sys.version.split()[0]}.\n"
             "See 'Requirements' in README.md.")

try:
    import PyQt6.QtWebEngineWidgets  # noqa: F401  (also: must be imported before the QApplication exists)
    import matplotlib  # noqa: F401
    import networkx  # noqa: F401
except ImportError as e:
    sys.exit(f"A requirement is missing or cannot be loaded: {e}\n"
             "Start the toolkit with run.bat (Windows) or 'sh run.sh' (macOS, Linux), which installs the\n"
             "requirements, or install them yourself: python -m pip install -r requirements.txt\n"
             "On Linux, a missing system library is the usual cause: see 'Linux system libraries' in README.md.")

from plts_toolkit.app import main  # noqa: E402

if __name__ == "__main__":
    main()
