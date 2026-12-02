"""Dialogs for signatures and signature morphisms."""

from __future__ import annotations

from typing import Dict

from PyQt6.QtWidgets import QComboBox, QHeaderView, QLabel, QLineEdit, QTableWidget, QTableWidgetItem

from plts_toolkit.core.institution import Signature, SignatureMorphism
from plts_toolkit.ui.dialogs.base import ObjectDialog, parse_list


class SignatureDialog(ObjectDialog):
    kind = "signature"

    def __init__(self, repo, parent=None):
        super().__init__(repo, parent, intro="Σ = (Prop, Act): the propositions and actions.",
                         about="Names may use letters, digits and '_'.")
        self.resize(420, 180)
        self.props_input = QLineEdit()
        self.props_input.setPlaceholderText("comma separated, e.g. p, q, Win1")
        self.actions_input = QLineEdit()
        self.actions_input.setPlaceholderText("comma separated, e.g. a, heads, tails")
        self.form.addRow("Propositions:", self.props_input)
        self.form.addRow("Actions:", self.actions_input)
        self.add_buttons()

    def build(self) -> Signature:
        return Signature(self.name(), parse_list(self.props_input.text()), parse_list(self.actions_input.text()))


class SignatureMorphismDialog(ObjectDialog):
    kind = "signature_morphism"

    def __init__(self, repo, parent=None):
        super().__init__(repo, parent, intro="σ = (f, g): Σ → Σ′ maps every symbol of Σ to one of Σ′.")
        self.resize(560, 520)
        self.combo_source = QComboBox()
        self.combo_target = QComboBox()
        for combo in (self.combo_source, self.combo_target):
            combo.addItems(self.objects("signature"))
            combo.currentTextChanged.connect(self.populate)
        self.form.addRow("Source Σ:", self.combo_source)
        self.form.addRow("Target Σ':", self.combo_target)
        self.prop_combos: Dict[str, QComboBox] = {}
        self.act_combos: Dict[str, QComboBox] = {}
        self.layout_main.addWidget(QLabel("<b>Propositions</b> f: Prop → Prop'"))
        self.table_props = self._table("p", "f(p)")
        self.layout_main.addWidget(QLabel("<b>Actions</b> g: Act → Act'"))
        self.table_acts = self._table("a", "g(a)")
        self.add_buttons()
        self.populate()

    def _table(self, left: str, right: str) -> QTableWidget:
        t = QTableWidget(0, 2)
        t.setHorizontalHeaderLabels([left, right])
        t.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        t.verticalHeader().hide()
        self.layout_main.addWidget(t)
        return t

    @staticmethod
    def _fill(table: QTableWidget, sources, targets, combos: Dict[str, QComboBox]) -> None:
        combos.clear()
        table.setRowCount(len(sources))
        for r, x in enumerate(sources):
            table.setItem(r, 0, QTableWidgetItem(x))
            combo = QComboBox()
            combo.addItems(targets)
            if x in targets:  # identity on shared names is the natural default
                combo.setCurrentText(x)
            combos[x] = combo
            table.setCellWidget(r, 1, combo)

    def populate(self) -> None:
        if not (self.combo_source.currentText() and self.combo_target.currentText()):
            return
        S = self.repo.get("signature", self.combo_source.currentText())
        T = self.repo.get("signature", self.combo_target.currentText())
        self._fill(self.table_props, sorted(S.propositions), sorted(T.propositions), self.prop_combos)
        self._fill(self.table_acts, sorted(S.actions), sorted(T.actions), self.act_combos)

    def build(self) -> SignatureMorphism:
        name = self.name()
        if not self.combo_source.currentText():
            raise ValueError("Create a signature first.")
        return SignatureMorphism(
            name, self.repo.get("signature", self.combo_source.currentText()),
            self.repo.get("signature", self.combo_target.currentText()),
            {p: c.currentText() for p, c in self.prop_combos.items()},
            {a: c.currentText() for a, c in self.act_combos.items()})
