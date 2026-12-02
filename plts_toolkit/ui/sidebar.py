"""Project explorer: the objects loaded in this session, grouped by kind, with search."""

from typing import Callable, List, Optional, Tuple

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import QHBoxLayout, QLineEdit, QStackedWidget, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget

from plts_toolkit.persistence import KIND_BY_KEY
from plts_toolkit.ui.widgets import label

GROUPS: List[Tuple[str, List[str]]] = [
    ("Algebra", ["lattice", "lattice_filter", "twist_structure", "twist_filter"]),
    ("Signatures", ["signature", "signature_morphism", "formula"]),
    ("Structures", ["frame", "model", "filtered_model"]),
    ("Morphisms", ["frame_morphism", "model_morphism"]),
]
ROLE = Qt.ItemDataRole.UserRole


class SidebarWidget(QWidget):
    object_selected = pyqtSignal(str, str)        # kind, name
    object_activated = pyqtSignal(str, str)       # double click / Enter
    selection_cleared = pyqtSignal()
    context_menu_requested = pyqtSignal(object)   # QPoint in tree viewport coordinates

    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 4, 8)
        head = QHBoxLayout()
        head.addWidget(label("Project Explorer", "section", wrap=False))
        head.addStretch()
        layout.addLayout(head)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Filter loaded objects  (Ctrl+F)")
        self.search.setClearButtonEnabled(True)
        self.search.setAccessibleName("Filter loaded objects")
        self.search.textChanged.connect(self.apply_filter)
        layout.addWidget(self.search)

        self.stack = QStackedWidget()
        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.setAccessibleName("Loaded objects")
        self.tree.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self.context_menu_requested.emit)
        self.tree.currentItemChanged.connect(self._on_current)
        self.tree.itemActivated.connect(self._on_activated)
        empty = QWidget()
        el = QVBoxLayout(empty)
        el.addStretch()
        el.addWidget(label("Nothing loaded", "section"))
        el.addWidget(label("File → Load…  (Ctrl+O)\nFile → New  (Ctrl+N)", "hint"))
        el.addStretch()
        self.stack.addWidget(self.tree)
        self.stack.addWidget(empty)
        layout.addWidget(self.stack, 1)

    def refresh(self, names_of: Callable[[str], List[str]], select: Optional[Tuple[str, str]] = None) -> None:
        """Rebuilds the tree from the session, keeping collapsed groups and the selection."""
        select = select or self.selected()
        collapsed = {self.tree.topLevelItem(i).text(0).split("  ")[0] for i in range(self.tree.topLevelItemCount())
                     if not self.tree.topLevelItem(i).isExpanded()}
        collapsed |= {it.data(0, ROLE + 1) for it in self._kind_items() if not it.isExpanded()}
        self.tree.blockSignals(True)
        self.tree.clear()
        total = 0
        current = None
        for group, kinds in GROUPS:
            present = [(k, names_of(k)) for k in kinds if names_of(k)]
            if not present:
                continue
            g = QTreeWidgetItem(self.tree, [group])
            g.setFlags(Qt.ItemFlag.ItemIsEnabled)
            font = g.font(0)
            font.setBold(True)
            g.setFont(0, font)
            for kind, names in present:
                k = QTreeWidgetItem(g, [f"{KIND_BY_KEY[kind].plural}  ({len(names):,})"])
                k.setData(0, ROLE + 1, kind)
                k.setFlags(Qt.ItemFlag.ItemIsEnabled)
                for name in names:
                    leaf = QTreeWidgetItem(k, [name])
                    leaf.setData(0, ROLE, (kind, name))
                    leaf.setToolTip(0, f"{KIND_BY_KEY[kind].title}: {name}")
                    if (kind, name) == select:
                        current = leaf
                    total += 1
                k.setExpanded(kind not in collapsed)
            g.setExpanded(group not in collapsed)
        if current is not None:
            self.tree.setCurrentItem(current)
        self.tree.blockSignals(False)
        self.stack.setCurrentIndex(0 if total else 1)
        self.apply_filter(self.search.text())
        if current is None:
            self.selection_cleared.emit()

    def _kind_items(self):
        for i in range(self.tree.topLevelItemCount()):
            g = self.tree.topLevelItem(i)
            for j in range(g.childCount()):
                yield g.child(j)

    def apply_filter(self, text: str) -> None:
        text = text.casefold()
        for i in range(self.tree.topLevelItemCount()):
            g = self.tree.topLevelItem(i)
            any_group = False
            for j in range(g.childCount()):
                k = g.child(j)
                any_kind = False
                for m in range(k.childCount()):
                    leaf = k.child(m)
                    hide = bool(text) and text not in leaf.text(0).casefold()
                    leaf.setHidden(hide)
                    any_kind |= not hide
                k.setHidden(not any_kind)
                if text and any_kind:
                    k.setExpanded(True)
                any_group |= any_kind
            g.setHidden(not any_group)

    def selected(self) -> Optional[Tuple[str, str]]:
        item = self.tree.currentItem()
        return item.data(0, ROLE) if item else None

    def object_at(self, pos) -> Optional[Tuple[str, str]]:
        item = self.tree.itemAt(pos)
        return item.data(0, ROLE) if item else None

    def _on_current(self, item, _prev) -> None:
        data = item.data(0, ROLE) if item else None
        if data:
            self.object_selected.emit(*data)

    def _on_activated(self, item, _col) -> None:
        data = item.data(0, ROLE)
        if data:
            self.object_activated.emit(*data)
