"""Small reusable widgets."""

from __future__ import annotations

from typing import Iterable, List, Optional, Sequence

from PyQt6.QtCore import QEvent, QModelIndex, QObject, Qt, QTimer
from PyQt6.QtWidgets import (QAbstractItemView, QApplication, QComboBox, QCompleter, QHeaderView, QLabel, QLineEdit,
                             QPushButton, QSizePolicy, QStyledItemDelegate, QTableView, QToolTip, QWidget)

from plts_toolkit.core.algebra import Pair, TwistStructure, pair_str


def label(text: str, role: str = "", wrap: bool = True) -> QLabel:
    """A QLabel with a style role: title, section, hint, error, ok, badge."""
    w = QLabel(text)
    w.setWordWrap(wrap)
    if role:
        w.setProperty("role", role)
    return w


def set_role(w: QLabel, role: str) -> None:
    w.setProperty("role", role)
    w.style().unpolish(w)
    w.style().polish(w)


def button(text: str, slot=None, primary: bool = False, tooltip: str = "") -> QPushButton:
    b = QPushButton(text)
    if primary:
        b.setProperty("primary", True)
        b.setDefault(True)
    if tooltip:
        b.setToolTip(tooltip)
        b.setAccessibleDescription(tooltip)
    if slot:
        b.clicked.connect(slot)
    return b


class SearchableCombo(QComboBox):
    """A drop-down list that becomes searchable when it is long.

    Up to SEARCH_FROM items it is an ordinary drop-down: a click anywhere opens the list. With more
    (the states of a large model, say) the field also takes typing, which filters the list by any part
    of the name ("Search…"); a click on the text selects it, so typing replaces it, and the arrow still
    opens the whole list. Text that matches no item is undone when the field loses focus.
    """

    SEARCH_FROM = 15

    def __init__(self, items: Iterable[str] = (), parent=None):
        super().__init__(parent)
        self.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.setMaxVisibleItems(20)
        self.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.setMinimumContentsLength(8)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)   # as wide as text fields
        self.setPlaceholderText("(none available)")   # shown while the list is empty
        self.set_items(items)

    # ------------------------------------------------------------------ mode
    def _set_searchable(self, on: bool) -> None:
        if on == self.isEditable():
            return
        current = self.currentIndex()
        self.setEditable(on)
        if on:
            completer = QCompleter(self.model(), self)
            completer.setFilterMode(Qt.MatchFlag.MatchContains)
            completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
            completer.setCompletionMode(QCompleter.CompletionMode.PopupCompletion)
            self.setCompleter(completer)
            self.lineEdit().setPlaceholderText("Search…")
            self.lineEdit().installEventFilter(self)
            self.setToolTip("Type to search by any part of the name, or open the list with the arrow")
        else:
            self.setToolTip("")
        self.setCurrentIndex(current)

    def eventFilter(self, obj, event):  # noqa: N802 (Qt API)
        if self.isEditable() and obj is self.lineEdit() and event.type() == QEvent.Type.MouseButtonPress \
                and not self.lineEdit().hasFocus():
            QTimer.singleShot(0, self.lineEdit().selectAll)   # the first click selects, so typing replaces
        return super().eventFilter(obj, event)

    def focusOutEvent(self, event):  # noqa: N802 (Qt API)
        if self.isEditable() and self.count() and self.findText(self.currentText().strip()) < 0:
            self.setEditText(self.itemText(max(self.currentIndex(), 0)))   # undo text that is not an item
        super().focusOutEvent(event)

    # ----------------------------------------------------------------- items
    def set_items(self, items: Iterable[str], keep: Optional[str] = None) -> None:
        keep = self.currentText() if keep is None else keep
        items = list(items)
        self.blockSignals(True)
        self.clear()
        self.addItems(items)
        self._set_searchable(len(items) > self.SEARCH_FROM)
        idx = self.findText(keep)
        self.setCurrentIndex(idx if idx >= 0 else (0 if self.count() else -1))
        self.blockSignals(False)

    def value(self) -> str:
        """The current text, only if it is one of the items."""
        text = self.currentText().strip()
        return text if self.findText(text) >= 0 else ""


class HistoryLineEdit(QLineEdit):
    """Line edit that remembers submitted entries (Up/Down to browse)."""

    def __init__(self, parent=None, limit: int = 100):
        super().__init__(parent)
        self.history: List[str] = []
        self._pos = 0
        self._limit = limit

    def remember(self) -> None:
        text = self.text().strip()
        if text:
            if text in self.history:
                self.history.remove(text)
            self.history.append(text)
            del self.history[:-self._limit]
        self._pos = len(self.history)

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key.Key_Up, Qt.Key.Key_Down) and self.history:
            self._pos = max(0, self._pos - 1) if e.key() == Qt.Key.Key_Up else min(len(self.history), self._pos + 1)
            self.setText(self.history[self._pos] if self._pos < len(self.history) else "")
            return
        super().keyPressEvent(e)


def truth_sorted(T: TwistStructure) -> List[Pair]:
    """Twist values from bottom to top of the truth order (finite twist structures only)."""
    els = T.elements
    return sorted(els, key=lambda x: (sum(T.truth_leq(y, x) for y in els), x))


INFINITE_HINT = "type a pair (t, f), e.g. (0.75, 1/4)"


class TwistValueField(QComboBox):
    """Chooses a twist value. Finite structures: a list from top to bottom. Infinite ones: typed
    '(t, f)' with a few suggestions; the text is checked by `value()`."""

    def __init__(self, T: TwistStructure, value: Optional[Pair] = None, allow_random: bool = False,
                 random_label: str = "random", parent=None, skip_bottom: bool = False):
        super().__init__(parent)
        self.T, self.random_label = T, random_label
        if allow_random:
            self.addItem(random_label, None)
        if T.is_finite:
            for x in reversed(truth_sorted(T)):
                if not (skip_bottom and x == T.bottom):
                    self.addItem(pair_str(x), x)
        else:
            self.setEditable(True)
            self.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
            self.lineEdit().setPlaceholderText(INFINITE_HINT)
            self.setToolTip(f"Elements of {T.lattice.describe()}; {INFINITE_HINT}. "
                            "Exact fractions such as 1/3 are kept exactly.")
            for x in T.examples():
                if not (skip_bottom and x == T.bottom):
                    self.addItem(pair_str(x), x)
        if value is not None:
            self.set_value(value)

    def set_value(self, value: Pair) -> None:
        idx = next((i for i in range(self.count()) if self.itemData(i) == value), -1)
        if idx >= 0:
            self.setCurrentIndex(idx)
        elif self.isEditable():
            self.setEditText(pair_str(value))

    def value(self) -> Optional[Pair]:
        """The chosen pair; None means random. ValueError if typed text is not an element."""
        if not self.isEditable():
            return self.currentData()
        text = self.currentText().strip()
        if text == self.random_label:
            return None
        return self.T.element(text)


class TwistDelegate(QStyledItemDelegate):
    """Edits a cell holding a twist value (EditRole = the pair): a drop-down for finite twist
    structures, a text field '(t, f)' for infinite ones (invalid text is rejected)."""

    def __init__(self, twist_getter, parent=None, bottom_label: str = ""):
        super().__init__(parent)
        self.twist_getter = twist_getter
        self.bottom_label = bottom_label

    def createEditor(self, parent, option, index: QModelIndex):
        T = self.twist_getter()
        if not T.is_finite:
            edit = QLineEdit(parent)
            edit.setPlaceholderText(INFINITE_HINT)
            return edit
        combo = QComboBox(parent)
        for x in truth_sorted(T):
            combo.addItem(pair_str(x) + (f"  {self.bottom_label}" if x == T.bottom and self.bottom_label else ""), x)
        combo.activated.connect(lambda _: self._chosen(combo))
        combo.view().setMinimumWidth(combo.view().sizeHintForColumn(0) + 36)   # pairs never cut in narrow cells
        return combo

    def _chosen(self, combo) -> None:
        """A value was picked: store it and close the drop-down (one click per cell)."""
        self.commitData.emit(combo)
        self.closeEditor.emit(combo, QStyledItemDelegate.EndEditHint.NoHint)

    def setEditorData(self, editor, index: QModelIndex):
        value = index.data(Qt.ItemDataRole.EditRole)
        if isinstance(editor, QLineEdit):
            editor.setText(pair_str(value) if value else "")
            editor.selectAll()
            return
        idx = next((i for i in range(editor.count()) if editor.itemData(i) == value), 0)
        editor.setCurrentIndex(idx)
        # The view calls this again whenever the cell's data changes (also right after a choice is
        # committed); the list is opened only the first time, so it does not drop down again.
        if not editor.property("opened"):
            editor.setProperty("opened", True)
            editor.showPopup()

    def setModelData(self, editor, model, index: QModelIndex):
        if isinstance(editor, QLineEdit):
            try:
                value = self.twist_getter().element(editor.text())
            except ValueError as e:
                QToolTip.showText(editor.mapToGlobal(editor.rect().bottomLeft()), str(e), editor)
                return
            model.setData(index, value, Qt.ItemDataRole.EditRole)
            return
        model.setData(index, editor.currentData(), Qt.ItemDataRole.EditRole)


class NameDelegate(QStyledItemDelegate):
    """Edits a cell by choosing one of a (possibly long) list of names."""

    def __init__(self, names_getter, parent=None):
        super().__init__(parent)
        self.names_getter = names_getter

    def createEditor(self, parent, option, index):
        combo = SearchableCombo(self.names_getter(), parent)
        combo.activated.connect(lambda _: self.commitData.emit(combo))
        return combo

    def setEditorData(self, editor: SearchableCombo, index):
        editor.setCurrentText(index.data(Qt.ItemDataRole.EditRole) or "")

    def setModelData(self, editor: SearchableCombo, model, index):
        if editor.value():
            model.setData(index, editor.value(), Qt.ItemDataRole.EditRole)


def table_view(model, stretch: bool = True, sortable: bool = False) -> QTableView:
    v = QTableView()
    if model is not None:
        v.setModel(model)
    v.setAlternatingRowColors(True)
    v.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    v.setEditTriggers(QAbstractItemView.EditTrigger.DoubleClicked | QAbstractItemView.EditTrigger.EditKeyPressed
                      | QAbstractItemView.EditTrigger.SelectedClicked)
    v.verticalHeader().setDefaultSectionSize(26)
    v.setSortingEnabled(sortable)
    if stretch:
        v.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
    return v


def unique(items: Sequence[str]) -> List[str]:
    seen, out = set(), []
    for x in items:
        if x not in seen:
            seen.add(x)
            out.append(x)
    return out


class FitToScreen(QObject):
    """Application-wide event filter: a window that is about to be shown never exceeds the screen it is on
    (dialogs ask for a comfortable size; on small or scaled screens they shrink and are centred)."""

    MARGIN = 0.92

    def eventFilter(self, obj, event):  # noqa: N802 (Qt API)
        if event.type() == QEvent.Type.Show and isinstance(obj, QWidget) and obj.isWindow() \
                and not obj.property("fitted") and not obj.isMaximized() and not obj.isFullScreen():
            obj.setProperty("fitted", True)
            screen = obj.screen() or QApplication.primaryScreen()
            if screen is not None:
                area = screen.availableGeometry()
                w = min(obj.width(), int(area.width() * self.MARGIN))
                h = min(obj.height(), int(area.height() * self.MARGIN))
                if (w, h) != (obj.width(), obj.height()):
                    obj.resize(w, h)
                    frame = obj.frameGeometry()
                    frame.moveCenter(area.center())
                    obj.move(frame.topLeft())
        return False


class OwnTaskbarButtons(QObject):
    """Application-wide event filter (Windows): every secondary window that can be minimised (editors, drawings,
    export and load dialogs) gets its own taskbar button. Windows owned by the main window have none, so a
    minimised one disappeared and clicking the app's taskbar button to find it minimised the whole app; with its
    own button, minimising hides only that window and the taskbar brings it back."""

    GWL_STYLE, GWL_EXSTYLE = -16, -20
    WS_MINIMIZEBOX, WS_EX_APPWINDOW, WS_EX_TOOLWINDOW = 0x00020000, 0x00040000, 0x00000080

    def eventFilter(self, obj, event):  # noqa: N802 (Qt API)
        if event.type() == QEvent.Type.Show and isinstance(obj, QWidget) and obj.isWindow() \
                and obj.parentWidget() is not None and not obj.property("own_taskbar_button"):
            obj.setProperty("own_taskbar_button", True)
            self.give_button(obj)
        return False

    @classmethod
    def give_button(cls, w: QWidget) -> None:
        import ctypes
        user32 = ctypes.windll.user32
        hwnd = int(w.winId())
        ex = user32.GetWindowLongW(hwnd, cls.GWL_EXSTYLE)
        if user32.GetWindowLongW(hwnd, cls.GWL_STYLE) & cls.WS_MINIMIZEBOX and not ex & cls.WS_EX_TOOLWINDOW:
            user32.SetWindowLongW(hwnd, cls.GWL_EXSTYLE, ex | cls.WS_EX_APPWINDOW)
