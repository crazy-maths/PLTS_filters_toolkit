# PyInstaller spec for the PLTS Toolkit executables (used by .github/workflows/release.yml).
#
#   python -m pip install ".[build]"
#   python -m PyInstaller --noconfirm packaging/plts_toolkit.spec
#
# Output in dist/: a folder "PLTS-Toolkit" (Windows, Linux) or "PLTS Toolkit.app" (macOS).
# A folder build (not one-file) starts fast: Qt WebEngine is large and is not unpacked on every start.
# The executable keeps the user's data in the user folder (see plts_toolkit/config/config.py), never
# next to the program, so it can be replaced by a newer version without losing anything.

import os
import sys

ROOT = os.path.abspath(os.path.join(SPECPATH, ".."))
sys.path.insert(0, ROOT)
from plts_toolkit import __version__  # noqa: E402

PKG = os.path.join(ROOT, "plts_toolkit")
NAME = "PLTS-Toolkit"

a = Analysis(
    [os.path.join(ROOT, "app.py")],
    pathex=[ROOT],
    datas=[(os.path.join(PKG, "assets"), "plts_toolkit/assets"),
           (os.path.join(PKG, "examples"), "plts_toolkit/examples"),
           (os.path.join(ROOT, "LICENSE"), ".")],
    hiddenimports=["matplotlib.backends.backend_qtagg"],
    # optional extras of networkx/matplotlib that the toolkit never uses (they would add hundreds of MB)
    excludes=["tkinter", "PyQt5", "PySide2", "PySide6", "IPython", "jupyter", "notebook", "pytest",
              "scipy", "pandas", "sympy", "pygraphviz", "pydot", "lxml", "numba", "cupy", "torch"],
    noarchive=False,
)

# Parts of Qt that the toolkit never loads (QML/Quick 3D, Quick Controls, multimedia, …) and the
# translations of Qt and of the web engine other than English: about 100 MB less. The names are
# matched as substrings, so the same rules apply to .dll (Windows), .so (Linux) and frameworks (macOS).
UNUSED_QT = ("Quick3D", "QuickControls2", "QuickDialogs2", "QuickTemplates2", "QuickParticles", "QuickShapes",
             "QuickTimeline", "QuickVectorImage", "QuickEffects", "Multimedia", "SpatialAudio", "RemoteObjects",
             "ShaderTools", "Sensors", "Bluetooth", "Nfc", "SerialPort", "Charts", "DataVisualization", "Graphs",
             "Designer", "UiTools", "Help", "Test", "Qt63D", "Qt3D", "Scxml", "StateMachine", "Lottie",
             "VirtualKeyboard", "TextToSpeech", "LabsAnimation", "LabsFolderListModel", "LabsQmlModels")


def _keep(entry) -> bool:
    dest = entry[0].replace("\\", "/")
    name = dest.rsplit("/", 1)[-1]
    if "/qml/" in dest or dest.endswith("/qml"):
        return False                          # QML modules: the toolkit uses widgets only
    if "qtwebengine_locales" in dest:
        return name == "en-US.pak"            # the web engine needs one locale
    if "/translations/" in dest and name.endswith(".qm"):
        return False                          # the interface is in English
    return not any(part in name for part in UNUSED_QT)


a.binaries = [b for b in a.binaries if _keep(b)]
a.datas = [d for d in a.datas if _keep(d)]

pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name=NAME,
    console=False,          # a window application: no terminal window
    upx=False,
)
coll = COLLECT(exe, a.binaries, a.datas, name=NAME, upx=False)

if sys.platform == "darwin":
    app = BUNDLE(
        coll,
        name="PLTS Toolkit.app",
        bundle_identifier="io.github.plts-toolkit",
        version=__version__,
        info_plist={"NSHighResolutionCapable": True, "CFBundleShortVersionString": __version__},
    )
