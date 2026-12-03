"""Details panel: the selected object or a help page. Its commands are in the Object menu (and right-click)."""

from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import QHBoxLayout, QToolButton, QVBoxLayout, QWidget

from plts_toolkit.ui.math_view import MathView
from plts_toolkit.ui.widgets import label


class DetailsPanel(QWidget):
    link_activated = pyqtSignal(str)
    back_requested = pyqtSignal()

    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 8, 8, 4)
        header = QHBoxLayout()
        self.back = QToolButton()
        self.back.setText("← Back")
        self.back.setObjectName("back")
        self.back.setToolTip("Previous page (Alt+Left)")
        self.back.setAutoRaise(True)
        self.back.clicked.connect(self.back_requested.emit)
        self.back.setEnabled(False)
        header.addWidget(self.back)
        self.title = label("", "title", wrap=False)
        self.badge = label("", "badge", wrap=False)
        header.addWidget(self.title)
        header.addWidget(self.badge)
        header.addStretch()
        layout.addLayout(header)
        self.browser = MathView()
        self.browser.setAccessibleName("Object details")
        self.browser.link_activated.connect(self.link_activated.emit)
        layout.addWidget(self.browser, 1)
        self.show_page("", "", "")

    def show_object(self, title: str, kind_title: str, html: str, can_visualize: bool, can_edit: bool) -> None:
        self.title.setText(title)
        self.badge.setText(kind_title)
        self.badge.setVisible(True)
        self.browser.set_html(html)

    def show_page(self, title: str, badge: str, html: str) -> None:
        """A page that is not an object (welcome, help)."""
        self.title.setText(title)
        self.badge.setText(badge)
        self.badge.setVisible(bool(badge))
        self.browser.set_html(html)

    def set_back_enabled(self, enabled: bool) -> None:
        self.back.setEnabled(enabled)
