"""A non-modal window that shows a matplotlib Figure with zoom/pan/save toolbar.

Optionally a "Filter" drop-down redraws the picture with the chosen filter's elements in a second colour."""

from typing import Callable, Optional, Sequence

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QComboBox, QDialog, QHBoxLayout, QLabel, QVBoxLayout, QWidget
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg, NavigationToolbar2QT
from matplotlib.figure import Figure

NO_FILTER = "(none)"


class FigureWindow(QDialog):
    def __init__(self, figure: Figure, title: str, parent: QWidget = None,
                 filters: Sequence[str] = (), redraw: Optional[Callable[[Optional[str]], Figure]] = None,
                 current: str = ""):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setWindowFlag(Qt.WindowType.WindowMaximizeButtonHint)
        self.layout_main = QVBoxLayout(self)
        self.redraw = redraw
        self.canvas = self.toolbar = None
        if redraw is not None and filters:
            row = QHBoxLayout()
            lbl = QLabel("&Filter:")
            self.combo_filter = QComboBox()
            self.combo_filter.addItems([NO_FILTER, *filters])
            self.combo_filter.setToolTip("Paint the elements of a filter in a second colour")
            lbl.setBuddy(self.combo_filter)
            if current in filters:
                self.combo_filter.setCurrentText(current)
            self.combo_filter.currentTextChanged.connect(self.on_filter)
            row.addWidget(lbl)
            row.addWidget(self.combo_filter, 1)
            self.layout_main.addLayout(row)
        self.set_figure(figure)
        w, h = figure.get_size_inches()
        self.resize(int(w * 85), int(h * 85) + 40 + (30 if filters else 0))

    def set_figure(self, figure: Figure) -> None:
        for old in (self.toolbar, self.canvas):
            if old is not None:
                self.layout_main.removeWidget(old)
                old.deleteLater()
        self.canvas = FigureCanvasQTAgg(figure)
        self.toolbar = NavigationToolbar2QT(self.canvas, self)
        self.layout_main.addWidget(self.toolbar)
        self.layout_main.addWidget(self.canvas, 1)

    def on_filter(self, text: str) -> None:
        fig = self.redraw(None if text == NO_FILTER else text)
        if fig is not None:
            self.set_figure(fig)
