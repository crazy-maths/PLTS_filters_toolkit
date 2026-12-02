"""Finding and running pdflatex on Windows, macOS and Linux.

Apps started from the Finder (macOS) or a desktop launcher (Linux) often do not see the PATH of a
terminal, so besides PATH the usual install locations of MacTeX, TeX Live, TinyTeX and MiKTeX are tried.
"""

from __future__ import annotations

import glob
import os
import shutil
import subprocess
import sys
from typing import List, Optional

_CANDIDATES = [
    "/Library/TeX/texbin", "/usr/texbin", "/opt/homebrew/bin", "/usr/local/bin", "/usr/bin",   # macOS, Linux
    "~/Library/TinyTeX/bin/*", "~/.TinyTeX/bin/*", "/usr/local/texlive/*/bin/*",
    "%LOCALAPPDATA%/Programs/MiKTeX/miktex/bin/x64", "%PROGRAMFILES%/MiKTeX/miktex/bin/x64",           # Windows
    "C:/texlive/*/bin/windows", "C:/texlive/*/bin/win64", "C:/texlive/*/bin/win32", "%APPDATA%/TinyTeX/bin/*",
]


def find_pdflatex() -> Optional[str]:
    found = shutil.which("pdflatex")
    if found:
        return found
    exe = "pdflatex.exe" if sys.platform == "win32" else "pdflatex"
    for pattern in _CANDIDATES:
        pattern = os.path.expandvars(os.path.expanduser(pattern))
        for folder in sorted(glob.glob(pattern), reverse=True):   # newest TeX Live year first
            path = os.path.join(folder, exe)
            if os.path.isfile(path) and os.access(path, os.X_OK):
                return path
    return None


def run_pdflatex(pdflatex: str, tex_path: str, timeout: int = 300) -> subprocess.CompletedProcess:
    """Compiles tex_path in its own folder (no console window on Windows)."""
    folder, name = os.path.split(tex_path)
    args: List[str] = [pdflatex, "-interaction=nonstopmode", "-halt-on-error", name]
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform == "win32" else 0
    return subprocess.run(args, cwd=folder, capture_output=True, text=True, encoding="utf-8", errors="replace",
                          timeout=timeout, creationflags=flags)
