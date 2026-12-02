"""Item models for the large editors (states, transitions, matrix, valuation, mapping).

Qt views only ask for the visible cells, so these stay fast with thousands of
states, unlike a table holding one widget per cell.
"""

from __future__ import annotations

from typing import Callable, Dict, List, Sequence, Tuple

from PyQt6.QtCore import QAbstractTableModel, QModelIndex, Qt, pyqtSignal
from PyQt6.QtGui import QBrush, QColor

from plts_toolkit.core.algebra import Pair, TwistStructure, pair_str

Display, Edit = Qt.ItemDataRole.DisplayRole, Qt.ItemDataRole.EditRole
EDITABLE = Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsEditable
READONLY = Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable


class _Table(QAbstractTableModel):
    headers: List[str] = []

    def columnCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.headers)

    def headerData(self, section, orientation, role=Display):
        if role == Display and orientation == Qt.Orientation.Horizontal:
            return self.headers[section]
        if role == Display:
            return str(section + 1)
        return None

    def reset(self) -> None:
        self.beginResetModel()
        self.endResetModel()


# ------------------------------------------------------------------- states
class StatesModel(_Table):
    """Rows (name, short label). Emits renamed(old, new) when a name is edited."""
    headers = ["Name", "Short label (optional)"]
    renamed = pyqtSignal(str, str)
    changed = pyqtSignal()

    def __init__(self, rows: Sequence[Tuple[str, str]] = ()):
        super().__init__()
        self.rows: List[List[str]] = [[n, s] for n, s in rows]

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.rows)

    def data(self, index, role=Display):
        if role in (Display, Edit):
            return self.rows[index.row()][index.column()]
        return None

    def flags(self, index):
        return EDITABLE

    def setData(self, index, value, role=Edit):
        value = str(value).strip()
        r, c = index.row(), index.column()
        old = self.rows[r][c]
        if value == old or (c == 0 and (not value or value in self.names())):
            return False
        self.rows[r][c] = value
        self.dataChanged.emit(index, index)
        if c == 0:
            self.renamed.emit(old, value)
        self.changed.emit()
        return True

    def names(self) -> List[str]:
        return [r[0] for r in self.rows]

    def add(self, rows: Sequence[Tuple[str, str]]) -> List[str]:
        """Appends rows whose name is new; returns the names skipped as duplicates."""
        existing = set(self.names())
        new, skipped = [], []
        for n, s in rows:
            (skipped if n in existing else new).append((n, s))
            existing.add(n)
        if new:
            self.beginInsertRows(QModelIndex(), len(self.rows), len(self.rows) + len(new) - 1)
            self.rows.extend([n, s] for n, s in new)
            self.endInsertRows()
            self.changed.emit()
        return [n for n, _ in skipped]

    def remove(self, row_numbers: Sequence[int]) -> List[str]:
        drop = set(row_numbers)
        removed = [self.rows[r][0] for r in drop]
        self.beginResetModel()
        self.rows = [row for i, row in enumerate(self.rows) if i not in drop]
        self.endResetModel()
        self.changed.emit()
        return removed


# -------------------------------------------------------------- transitions
class TransitionStore:
    """Shared data of the list and matrix views: (action, source, target) -> weight, bottom not stored."""

    def __init__(self, items: Dict[Tuple[str, str, str], Pair] = None):
        self.items: Dict[Tuple[str, str, str], Pair] = dict(items or {})

    def set(self, key: Tuple[str, str, str], value: Pair, bottom: Pair) -> None:
        if value == bottom:
            self.items.pop(key, None)
        else:
            self.items[key] = value

    def rename_state(self, old: str, new: str) -> None:
        self.items = {(a, new if s == old else s, new if t == old else t): w for (a, s, t), w in self.items.items()}

    def drop_states(self, names) -> None:
        names = set(names)
        self.items = {k: w for k, w in self.items.items() if k[1] not in names and k[2] not in names}

    def keep(self, predicate: Callable[[Tuple[str, str, str], Pair], bool]) -> None:
        self.items = {k: w for k, w in self.items.items() if predicate(k, w)}


class TransitionsModel(_Table):
    headers = ["Source w", "Action a", "Target v", "Weight R(w, a, v)"]
    KEY_INDEX = (1, 0, 2)   # column -> position in the key (action, source, target)

    def __init__(self, store: TransitionStore, twist: Callable[[], TwistStructure], order: Callable[[], Dict[str, int]]):
        super().__init__()
        self.store, self.twist, self.order = store, twist, order
        self.keys: List[Tuple[str, str, str]] = []
        self.reset()

    def reset(self) -> None:
        self.beginResetModel()
        pos = self.order()
        self.keys = sorted(self.store.items, key=lambda k: (k[0], pos.get(k[1], 0), pos.get(k[2], 0)))
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.keys)

    def data(self, index, role=Display):
        key = self.keys[index.row()]
        if index.column() < 3:
            return key[self.KEY_INDEX[index.column()]] if role in (Display, Edit) else None
        w = self.store.items.get(key)
        if role == Edit:
            return w
        if role == Display:
            return pair_str(w) if w else "—"
        return None

    def flags(self, index):
        return EDITABLE if index.column() == 3 else READONLY

    def setData(self, index, value, role=Edit):
        if index.column() != 3 or value is None:
            return False
        self.store.set(self.keys[index.row()], value, self.twist().bottom)
        self.dataChanged.emit(index, index)
        return True


class MatrixModel(_Table):
    """R(row, a, column) for one action a."""

    def __init__(self, store: TransitionStore, twist: Callable[[], TwistStructure], states: Callable[[], List[str]]):
        super().__init__()
        self.store, self.twist, self.states_fn = store, twist, states
        self.action = ""
        self.states: List[str] = []
        self.muted = QBrush(QColor("#8a8f98"))

    def set_action(self, action: str) -> None:
        self.beginResetModel()
        self.action = action
        self.states = self.states_fn()
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() or not self.action else len(self.states)

    def columnCount(self, parent=QModelIndex()):
        return self.rowCount(parent)

    def headerData(self, section, orientation, role=Display):
        return self.states[section] if role == Display else None

    def data(self, index, role=Display):
        key = (self.action, self.states[index.row()], self.states[index.column()])
        w = self.store.items.get(key)
        if role == Edit:
            return w or self.twist().bottom
        if role == Display:
            return pair_str(w) if w else "·"
        if role == Qt.ItemDataRole.ForegroundRole and not w:
            return self.muted
        if role == Qt.ItemDataRole.TextAlignmentRole:
            return Qt.AlignmentFlag.AlignCenter
        if role == Qt.ItemDataRole.ToolTipRole:
            return f"R({key[1]}, {key[0]}, {key[2]}) = {pair_str(w) if w else 'bottom (no transition)'}"
        return None

    def flags(self, index):
        return EDITABLE

    def setData(self, index, value, role=Edit):
        if value is None:
            return False
        self.store.set((self.action, self.states[index.row()], self.states[index.column()]), value,
                       self.twist().bottom)
        self.dataChanged.emit(index, index)
        return True


# ---------------------------------------------------------------- valuation
class ValuationModel(_Table):
    """V(state, proposition); unset cells are bottom."""

    def __init__(self, twist: TwistStructure, states: List[str], props: List[str],
                 values: Dict[Tuple[str, str], Pair]):
        super().__init__()
        self.twist, self.states, self.headers = twist, states, props
        self.values = {k: v for k, v in values.items() if v != twist.bottom}
        self.muted = QBrush(QColor("#8a8f98"))

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.states)

    def headerData(self, section, orientation, role=Display):
        if role != Display:
            return None
        return self.headers[section] if orientation == Qt.Orientation.Horizontal else self.states[section]

    def data(self, index, role=Display):
        v = self.values.get((self.states[index.row()], self.headers[index.column()]))
        if role == Edit:
            return v or self.twist.bottom
        if role == Display:
            return pair_str(v or self.twist.bottom)
        if role == Qt.ItemDataRole.ForegroundRole and not v:
            return self.muted
        if role == Qt.ItemDataRole.TextAlignmentRole:
            return Qt.AlignmentFlag.AlignCenter
        return None

    def flags(self, index):
        return EDITABLE

    def setData(self, index, value, role=Edit):
        if value is None:
            return False
        self.set_value(self.states[index.row()], self.headers[index.column()], value)
        self.dataChanged.emit(index, index)
        return True

    def set_value(self, state: str, prop: str, value: Pair) -> None:
        if value == self.twist.bottom:
            self.values.pop((state, prop), None)
        else:
            self.values[(state, prop)] = value

    def bulk(self, values: Dict[Tuple[str, str], Pair]) -> int:
        n = 0
        self.beginResetModel()
        props, states = set(self.headers), set(self.states)
        for (s, p), v in values.items():
            if s in states and p in props:
                self.set_value(s, p, v)
                n += 1
        self.endResetModel()
        return n


# ------------------------------------------------------------------ mapping
class MappingModel(_Table):
    """State mapping h: source state -> target state."""
    headers = ["w (source)", "h(w) (target)"]
    changed = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.sources: List[str] = []
        self.mapping: Dict[str, str] = {}

    def load(self, sources: List[str], mapping: Dict[str, str]) -> None:
        self.beginResetModel()
        self.sources, self.mapping = sources, dict(mapping)
        self.endResetModel()
        self.changed.emit()

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.sources)

    def data(self, index, role=Display):
        s = self.sources[index.row()]
        if role in (Display, Edit):
            return s if index.column() == 0 else self.mapping.get(s, "")
        return None

    def flags(self, index):
        return EDITABLE if index.column() == 1 else READONLY

    def setData(self, index, value, role=Edit):
        if index.column() != 1 or not value:
            return False
        self.mapping[self.sources[index.row()]] = value
        self.dataChanged.emit(index, index)
        self.changed.emit()
        return True
