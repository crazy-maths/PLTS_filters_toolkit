"""Export to LaTeX: shows the generated source, copies it, saves it, and optionally compiles a PDF.

Files are saved in the LaTeX folder of the toolkit (see `export.folders`), every export in a new folder.
"""

from __future__ import annotations

import os
import subprocess
from typing import Callable, Optional

from PyQt6.QtCore import Qt, QUrl
from PyQt6.QtGui import QDesktopServices, QFontDatabase
from PyQt6.QtWidgets import (QApplication, QCheckBox, QDialog, QHBoxLayout, QMessageBox, QPlainTextEdit, QVBoxLayout,
                             QWidget)

from plts_toolkit.config import latex_dir
from plts_toolkit.export.folders import new_export_folder, slug
from plts_toolkit.export.pdflatex import find_pdflatex, run_pdflatex
from plts_toolkit.ui.widgets import button, label

PDFLATEX = find_pdflatex()


class ExportDialog(QDialog):
    """`generate(diagram, tables, standalone)` returns LaTeX source; it is saved as
    LaTeX/<group>/<stem>_<date>_<time>/<stem>.tex."""

    def __init__(self, title: str, group: str, stem: str, generate: Callable[[bool, bool, bool], str],
                 has_diagram: bool = True, has_tables: bool = True, parent: QWidget = None,
                 root: Optional[str] = None):
        super().__init__(parent)
        self.setWindowTitle(f"Export to LaTeX — {title}")
        self.resize(820, 660)
        self.generate, self.group, self.stem, self.root = generate, group, slug(stem), root or latex_dir()
        self.saved = None   # (source, path of the .tex) of the last save, reused by "compile" if unchanged
        lay = QVBoxLayout(self)
        lay.addWidget(label("A report with key facts, diagrams and tables; it compiles with any TeX distribution.",
                            "hint"))
        row = QHBoxLayout()
        self.standalone = QCheckBox("Complete document (compilable)")
        self.standalone.setChecked(True)
        self.standalone.setToolTip("Unticked: only the body, to paste into your own document (copy the macros "
                                   "from a complete export once)")
        self.diagram = QCheckBox("Diagram (TikZ)")
        self.diagram.setChecked(has_diagram)
        self.diagram.setVisible(has_diagram)
        self.tables = QCheckBox("Tables")
        self.tables.setChecked(has_tables)
        self.tables.setVisible(has_tables)
        for w in (self.standalone, self.diagram, self.tables):
            w.toggled.connect(self.refresh)
            row.addWidget(w)
        row.addStretch()
        lay.addLayout(row)
        self.code = QPlainTextEdit()
        self.code.setReadOnly(True)
        self.code.setFont(QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont))
        self.code.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.code.setAccessibleName("LaTeX source")
        lay.addWidget(self.code, 1)
        buttons = QHBoxLayout()
        buttons.addWidget(button("Copy to clipboard", self.copy, primary=True))
        buttons.addWidget(button("Save .tex", self.save, tooltip=f"Saves in a new folder under LaTeX/{group}"))
        self.btn_pdf = button("Save and compile PDF", self.compile,
                              tooltip="Runs pdflatex and opens the PDF" if PDFLATEX else
                              "pdflatex was not found: install MiKTeX (Windows), MacTeX (macOS) or TeX Live (Linux)")
        self.btn_pdf.setEnabled(bool(PDFLATEX))
        buttons.addWidget(self.btn_pdf)
        self.btn_folder = button("Open folder", self.open_folder, tooltip="Show the saved files")
        self.btn_folder.setEnabled(False)
        buttons.addWidget(self.btn_folder)
        buttons.addStretch()
        buttons.addWidget(button("Close", self.accept))
        lay.addLayout(buttons)
        self.where = label(f"Saved files go to {os.path.join(self.root, group)}, each export in a new folder.", "hint")
        self.where.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        lay.addWidget(self.where)
        self.refresh()

    def source(self) -> str:
        return self.generate(self.diagram.isChecked(), self.tables.isChecked(), self.standalone.isChecked())

    def refresh(self) -> None:
        self.code.setPlainText(self.source())

    def copy(self) -> None:
        QApplication.clipboard().setText(self.code.toPlainText())

    def save(self) -> str:
        """Writes the source into a new folder (or returns the last file if the source has not changed)."""
        source = self.code.toPlainText()
        if self.saved and self.saved[0] == source and os.path.exists(self.saved[1]):
            return self.saved[1]
        try:
            folder = new_export_folder(self.group, self.stem, self.root)
            path = os.path.join(folder, self.stem + ".tex")
            with open(path, "w", encoding="utf-8") as f:
                f.write(source)
        except OSError as e:
            QMessageBox.warning(self, "Export to LaTeX", f"Could not save the file: {e}")
            return ""
        self.saved = (source, path)
        self.where.setText(f"Saved: {path}")
        self.btn_folder.setEnabled(True)
        return path

    def open_folder(self) -> None:
        if self.saved:
            QDesktopServices.openUrl(QUrl.fromLocalFile(os.path.dirname(self.saved[1])))

    def compile(self) -> None:
        if not self.standalone.isChecked():
            self.standalone.setChecked(True)   # only a complete document can be compiled
        path = self.save()
        if not path:
            return
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            r = run_pdflatex(PDFLATEX, path)
        except (OSError, subprocess.TimeoutExpired) as e:
            QApplication.restoreOverrideCursor()
            QMessageBox.warning(self, "pdflatex", f"pdflatex could not run: {e}")
            return
        QApplication.restoreOverrideCursor()
        pdf = os.path.splitext(path)[0] + ".pdf"
        if r.returncode == 0 and os.path.exists(pdf):
            for ext in (".aux", ".out"):   # keep the .tex, .pdf and .log
                try:
                    os.remove(os.path.splitext(path)[0] + ext)
                except OSError:
                    pass
            self.where.setText(f"Saved: {path}  and  {os.path.basename(pdf)}")
            QDesktopServices.openUrl(QUrl.fromLocalFile(pdf))
        else:
            errors = [line for line in r.stdout.splitlines() if line.startswith("!")]
            QMessageBox.warning(self, "pdflatex", "Compilation failed:\n\n" + "\n".join(errors[:8] or
                                                                                      r.stdout.splitlines()[-15:]))
