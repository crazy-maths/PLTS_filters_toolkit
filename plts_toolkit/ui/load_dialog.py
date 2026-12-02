"""Choose saved objects to load into the session (the Project Explorer)."""

from __future__ import annotations

from typing import List, Optional, Tuple

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (QAbstractItemView, QCheckBox, QDialog, QDialogButtonBox, QHBoxLayout, QLineEdit,
                             QListWidget, QListWidgetItem, QSplitter, QVBoxLayout, QWidget)

from plts_toolkit.persistence import KINDS, Repository
from plts_toolkit.services import Workspace
from plts_toolkit.ui.widgets import button, label

ROLE = Qt.ItemDataRole.UserRole


class LoadDialog(QDialog):
    def __init__(self, repo: Repository, workspace: Workspace, parent: QWidget = None, kind: Optional[str] = None):
        super().__init__(parent)
        self.setWindowTitle("Load saved objects")
        self.resize(760, 520)
        self.repo, self.workspace = repo, workspace
        self.selected: List[Tuple[str, str]] = []

        lay = QVBoxLayout(self)
        lay.addWidget(label("Choose a kind on the left, then the objects to load. Loaded objects appear in the "
                            "Project Explorer; everything else stays on disk until you need it.", "hint"))
        split = QSplitter()
        self.kinds = QListWidget()
        self.kinds.setAccessibleName("Kinds of objects")
        for k in KINDS:
            item = QListWidgetItem(f"{k.plural}  ({len(repo.names(k.key)):,})")
            item.setData(ROLE, k.key)
            if not repo.names(k.key):
                item.setForeground(self.palette().placeholderText())
            self.kinds.addItem(item)
        self.kinds.currentItemChanged.connect(lambda *_: self.fill())
        split.addWidget(self.kinds)

        right = QWidget()
        rl = QVBoxLayout(right)
        rl.setContentsMargins(0, 0, 0, 0)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search by name…")
        self.search.setClearButtonEnabled(True)
        self.search.setAccessibleName("Search objects")
        self.search.textChanged.connect(self.apply_search)
        rl.addWidget(self.search)
        self.names = QListWidget()
        self.names.setAccessibleName("Saved objects")
        self.names.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.names.itemDoubleClicked.connect(lambda _: self.accept())
        rl.addWidget(self.names, 1)
        row = QHBoxLayout()
        row.addWidget(button("Select all shown", self.select_all_shown))
        row.addStretch()
        self.count = label("", "hint", wrap=False)
        row.addWidget(self.count)
        rl.addLayout(row)
        split.addWidget(right)
        split.setSizes([230, 530])
        lay.addWidget(split, 1)

        self.with_deps = QCheckBox("Also load the objects they are built on (lattice, signature, frame, …)")
        self.with_deps.setChecked(True)
        lay.addWidget(self.with_deps)
        box = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        box.addButton(button("Load", None, primary=True), QDialogButtonBox.ButtonRole.AcceptRole)
        box.accepted.connect(self.accept)
        box.rejected.connect(self.reject)
        lay.addWidget(box)

        start = next((i for i, k in enumerate(KINDS) if k.key == kind), None)
        if start is None:  # first kind that has something saved
            start = next((i for i, k in enumerate(KINDS) if repo.names(k.key)), 0)
        self.kinds.setCurrentRow(start)
        self.search.setFocus()

    def kind(self) -> str:
        return self.kinds.currentItem().data(ROLE)

    def fill(self) -> None:
        self.names.clear()
        kind = self.kind()
        for n in self.repo.names(kind):
            open_ = self.workspace.is_open(kind, n)
            item = QListWidgetItem(f"{n}   ✓ loaded" if open_ else n)
            item.setData(ROLE, n)
            if open_:
                item.setForeground(self.palette().placeholderText())
            self.names.addItem(item)
        self.apply_search(self.search.text())

    def apply_search(self, text: str) -> None:
        text = text.casefold()
        shown = 0
        for i in range(self.names.count()):
            item = self.names.item(i)
            hide = bool(text) and text not in item.data(ROLE).casefold()
            item.setHidden(hide)
            shown += not hide
        self.count.setText(f"{shown:,} of {self.names.count():,}")

    def select_all_shown(self) -> None:
        for i in range(self.names.count()):
            item = self.names.item(i)
            if not item.isHidden():
                item.setSelected(True)

    def accept(self) -> None:
        kind = self.kind()
        self.selected = [(kind, it.data(ROLE)) for it in self.names.selectedItems()]
        if self.selected:
            super().accept()
