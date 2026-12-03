"""Dialogs for lattices, twist structures and filters (finite and infinite)."""

from __future__ import annotations

from html import escape
from itertools import permutations
from typing import List

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (QCheckBox, QComboBox, QFormLayout, QHBoxLayout, QLineEdit, QListWidget,
                             QListWidgetItem, QMessageBox, QStackedWidget, QVBoxLayout, QWidget)

from plts_toolkit.core.algebra import (FiniteLattice, Lattice, LatticeFilter, PrimeFilter, RealInterval, ThresholdFilter,
                          TwistFilter, TwistStructure)
from plts_toolkit.core.algebra.checks import lattice_laws, prime_filter_laws, twist_laws
from plts_toolkit.core.algebra.lattice import excluded_order_pairs
from plts_toolkit.ui.dialogs.base import ObjectDialog, fill_combo, parse_list
from plts_toolkit.ui.widgets import SearchableCombo, button, label


def _fill_checklist(lst: QListWidget, items, checked=()) -> None:
    lst.clear()
    for text in items:
        item = QListWidgetItem(text)
        item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
        item.setCheckState(Qt.CheckState.Checked if text in checked else Qt.CheckState.Unchecked)
        lst.addItem(item)


def _checked(lst: QListWidget):
    return [lst.item(i) for i in range(lst.count()) if lst.item(i).checkState() == Qt.CheckState.Checked]


def _page(*rows) -> QWidget:
    w = QWidget()
    lay = QVBoxLayout(w)
    lay.setContentsMargins(0, 0, 0, 0)
    for r in rows:
        if isinstance(r, (QFormLayout, QHBoxLayout, QVBoxLayout)):
            lay.addLayout(r)
        else:
            lay.addWidget(r)
    lay.addStretch()
    return w


def _report(parent, title: str, facts: List[str], failures: List[str], what: str) -> None:
    facts_html = "".join(f"<li>{escape(f)}</li>" for f in facts)
    if failures:
        result = ("<p><b>The sample check found problems</b> (this indicates a bug):</p><ul>"
                  + "".join(f"<li>{escape(f)}</li>" for f in failures) + "</ul>")
        QMessageBox.warning(parent, title, f"<p><b>Why it is valid:</b></p><ul>{facts_html}</ul>{result}")
    else:
        QMessageBox.information(parent, title, f"<p><b>Why it is valid:</b></p><ul>{facts_html}</ul>"
                                f"<p>✓ The {what} laws also held on 2,000 random combinations of elements "
                                "(including bottom and top). Sampling checks the implementation, it is not a "
                                "proof; the statements above are the proof.</p>")


LATTICE_KINDS = [
    ("finite", "Finite (list the elements and the order)"),
    ("real_interval", "Closed real interval [a, b]  (e.g. the unit interval [0, 1])"),
]


class LatticeDialog(ObjectDialog):
    kind = "lattice"

    def __init__(self, repo, parent=None):
        super().__init__(repo, parent, intro="A finite lattice, or a closed real interval [a, b].",
                         about="A complete distributive residuated lattice (A, ≤): bounded by 0 and 1, with ⊓, ⊔ and "
                               "the implication given by a ⊓ b ≤ c iff b ≤ a → c (computed, never typed). A closed "
                               "real interval [a, b] is an infinite complete chain, valid by construction.")
        self.resize(560, 620)
        self.combo_kind = QComboBox()
        for key, text in LATTICE_KINDS:
            self.combo_kind.addItem(text, key)
        self.form.addRow("&Kind:", self.combo_kind)
        self.stack = QStackedWidget()
        self.layout_main.addWidget(self.stack, 1)

        # finite
        self.elements_input = QLineEdit()
        self.elements_input.setPlaceholderText("comma separated, e.g. 0, 1/2, 1")
        self.elements_input.editingFinished.connect(self.populate)
        f = QFormLayout()
        f.addRow("Elements:", self.elements_input)
        self.pairs = QListWidget()
        self.pairs.itemChanged.connect(self.update_excluded)
        self.stack.addWidget(_page(f, button("List possible order pairs", self.populate),
                                   label("Tick the pairs a < b. Covering pairs are enough: reflexivity and "
                                         "transitivity are added automatically. A pair is greyed out when the "
                                         "reverse already follows from the ticked pairs (both would make the two "
                                         "elements equal).", "hint"), self.pairs,
                                   label("→ is computed: a → c is the largest b with a ⊓ b ≤ c.", "hint")))
        # real interval
        self.lower, self.upper = QLineEdit("0"), QLineEdit("1")
        f = QFormLayout()
        f.addRow("Lower end a:", self.lower)
        f.addRow("Upper end b:", self.upper)
        self.stack.addWidget(_page(f, label("Exact numbers: decimals (0.25) or fractions (1/3). The elements are "
                                            "the reals between a and b; values typed later are kept exactly as "
                                            "rationals.", "hint")))
        self.combo_kind.currentIndexChanged.connect(self.stack.setCurrentIndex)
        self.layout_main.addWidget(button("Why is it valid?  (and check on samples)", self.explain,
                                          tooltip="Shows the theorems behind the construction and tests the laws on "
                                                  "random elements"))
        self.add_buttons()

    def populate(self) -> None:
        elements = parse_list(self.elements_input.text())
        checked = {it.data(Qt.ItemDataRole.UserRole) for it in _checked(self.pairs)}
        self.pairs.blockSignals(True)
        self.pairs.clear()
        for a, b in permutations(elements, 2):
            item = QListWidgetItem(f"{a}  <  {b}")
            item.setData(Qt.ItemDataRole.UserRole, (a, b))
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked if (a, b) in checked else Qt.CheckState.Unchecked)
            self.pairs.addItem(item)
        self.pairs.blockSignals(False)
        self.update_excluded()

    def update_excluded(self, *_args) -> None:
        """Antisymmetry: a < b cannot be ticked once b < a follows from the ticked pairs (directly or
        through a chain b < … < a), since both would make a = b. Such pairs are greyed out, with the reason."""
        items = [self.pairs.item(i) for i in range(self.pairs.count())]
        ticked = [it.data(Qt.ItemDataRole.UserRole) for it in items if it.checkState() == Qt.CheckState.Checked]
        excluded = excluded_order_pairs(parse_list(self.elements_input.text()), ticked)
        self.pairs.blockSignals(True)
        for it in items:
            a, b = it.data(Qt.ItemDataRole.UserRole)
            chain = excluded.get((a, b)) if it.checkState() != Qt.CheckState.Checked else None
            if chain:
                why = "  <  ".join(chain)
                it.setFlags(it.flags() & ~Qt.ItemFlag.ItemIsEnabled)
                it.setText(f"{a}  <  {b}      (excluded: {why} is ticked)")
                it.setToolTip(f"{why} is already ticked, so {b} ≤ {a}. Ticking {a} < {b} as well would make "
                              f"{a} = {b} (antisymmetry). Untick a pair of {why} to allow it.")
            else:
                it.setFlags(it.flags() | Qt.ItemFlag.ItemIsEnabled)
                it.setText(f"{a}  <  {b}")
                it.setToolTip("")
        self.pairs.blockSignals(False)

    def _build(self, name: str) -> Lattice:
        kind = self.combo_kind.currentData()
        if kind == "finite":
            elements = parse_list(self.elements_input.text())
            if not elements:
                raise ValueError("List the elements first.")
            return FiniteLattice(name, elements, [it.data(Qt.ItemDataRole.UserRole) for it in _checked(self.pairs)])
        return RealInterval(name, self.lower.text(), self.upper.text())

    def explain(self) -> None:
        try:
            L = self._build(self.name_input.text().strip() or "L")
        except ValueError as e:
            self.show_errors(e)
            return
        _report(self, L.describe().capitalize(), L.facts() + L.operation_rules(), lattice_laws(L),
                "lattice, distributivity and adjunction")

    def build(self) -> Lattice:
        return self._build(self.name())


class LatticeFilterDialog(ObjectDialog):
    """Prime filter: a set of elements (finite lattices) or a threshold (closed real intervals)."""
    kind = "lattice_filter"

    def __init__(self, repo, parent=None):
        super().__init__(repo, parent, intro="A prime filter F of a lattice.",
                         about="(a ∈ F and b ∈ F) iff a ⊓ b ∈ F, and (a ∈ F or b ∈ F) iff a ⊔ b ∈ F; "
                               "non-empty and proper.")
        self.resize(480, 460)
        self.combo = SearchableCombo(self.objects("lattice"))
        self.combo.currentTextChanged.connect(lambda _: self.populate())
        self.form.addRow("&Lattice:", self.combo)
        self.kind_note = label("", "hint")
        self.layout_main.addWidget(self.kind_note)
        self.stack = QStackedWidget()
        self.layout_main.addWidget(self.stack, 1)
        # 0: finite set
        self.elements = QListWidget()
        self.stack.addWidget(_page(label("Tick the elements of F:", "section"), self.elements))
        # 1: threshold on a chain
        self.bound = QLineEdit()
        self.strict = QCheckBox("strict:  x > t  instead of  x ≥ t")
        f = QFormLayout()
        f.addRow("Threshold t:", self.bound)
        f.addRow("", self.strict)
        self.stack.addWidget(_page(label("On a chain every proper filter is {x : x ≥ t} or {x : x > t}, and all of "
                                         "them are prime.", "hint"), f))
        self.layout_main.addWidget(button("Why is it prime?  (and check on samples)", self.explain))
        self.add_buttons()
        self.populate()

    def lattice(self):
        name = self.combo.value()
        return self.repo.get("lattice", name) if name else None

    def populate(self) -> None:
        L = self.lattice()
        if L is None:
            self.kind_note.setText("Create a lattice first.")
            return
        self.kind_note.setText(f"'{L.name}' is {L.describe()}.")
        if L.is_finite:
            self.stack.setCurrentIndex(0)
            # the bottom is never in a prime filter (a filter containing it is the whole lattice)
            _fill_checklist(self.elements, [e for e in L.elements if e != L.bottom])
            self.kind_note.setText(f"'{L.name}' is {L.describe()}. Its bottom {L.bottom} is not listed: "
                                   "a prime filter is proper, so it never contains the bottom.")
        else:
            self.stack.setCurrentIndex(1)
            examples = L.examples()
            self.bound.setPlaceholderText(f"an element, e.g. {examples[len(examples) // 2]}")

    def _build(self, name: str) -> PrimeFilter:
        L = self.lattice()
        if L is None:
            raise ValueError("Choose a lattice.")
        if L.is_finite:
            return LatticeFilter(name, L, [it.text() for it in _checked(self.elements)])
        if not self.bound.text().strip():
            raise ValueError("Give the threshold t.")
        return ThresholdFilter(name, L, self.bound.text(), self.strict.isChecked())

    def explain(self) -> None:
        try:
            F = self._build(self.name_input.text().strip() or "F")
        except ValueError as e:
            self.show_errors(e)
            return
        _report(self, f"F = {F.describe()}", F.facts(), prime_filter_laws(F), "prime filter")

    def build(self) -> PrimeFilter:
        return self._build(self.name())


class TwistStructureDialog(ObjectDialog):
    kind = "twist_structure"

    def __init__(self, repo, parent=None):
        super().__init__(repo, parent, intro="Pairs (t, f) over a lattice: evidence for and against.",
                         about="The twist structure A × A. A twist filter is created automatically for every prime "
                               "filter of the base lattice. Over [0, 1] it is the square [0, 1] × [0, 1].")
        self.combo = SearchableCombo(self.objects("lattice"))
        self.form.addRow("Base lattice:", self.combo)
        self.layout_main.addWidget(button("Why is it valid?  (and check on samples)", self.explain))
        self.add_buttons()

    def explain(self) -> None:
        if not self.combo.value():
            return
        T = TwistStructure(self.name_input.text().strip() or "T", self.repo.get("lattice", self.combo.value()))
        L = T.lattice
        facts = [f"The base lattice is {L.describe()}, a complete distributive residuated lattice "
                 "(a ⊓ b ≤ c iff b ≤ a → c)."] + L.facts()[:1] + [
            "Truth order: (a, b) ≤ (c, d) iff a ≤ c and d ≤ b. The weak meet (a ∧ c, b ∨ d) and weak join "
            "(a ∨ c, b ∧ d) are its infimum and supremum, so A × A is again a complete distributive lattice.",
            "Definition 1: (x1, y1) ⊙ (x2, y2) = (x1 ⊓ x2, (x1 → y2) ⊓ (x2 → y1)) and (x1, y1) ⇒ (x2, y2) = "
            "((x1 → x2) ⊓ (y2 → y1), x1 ⊓ y2); ⇒ is the right adjoint of ⊙: x ⊙ y ≤t z iff x ≤t y ⇒ z.",
            "Negation ~(a, b) = (b, a) is an involution that reverses the truth order."]
        _report(self, f"Twist structure over {L.name}", facts, twist_laws(T), "twist (involution, ≤t, product "
                "and residuation)")

    def build(self) -> TwistStructure:
        if not self.combo.value():
            raise ValueError("Choose a lattice.")
        return TwistStructure(self.name(), self.repo.get("lattice", self.combo.value()))


class TwistFilterDialog(ObjectDialog):
    kind = "twist_filter"

    def __init__(self, repo, parent=None):
        super().__init__(repo, parent, intro="Designated values F × A from a prime filter F.",
                         about="The pairs (t, f) whose first component t is in F.")
        self.combo_twist = QComboBox()
        self.combo_twist.addItems(self.objects("twist_structure"))
        self.combo_twist.currentTextChanged.connect(self.populate)
        self.combo_filter = QComboBox()
        self.form.addRow("Twist structure:", self.combo_twist)
        self.form.addRow("Prime filter:", self.combo_filter)
        self.add_buttons()
        self.populate()

    def populate(self) -> None:
        names = []
        if self.combo_twist.currentText():
            lat = self.repo.lattice_of("twist_structure", self.combo_twist.currentText())
            names = [n for n in self.repo.names("lattice_filter") if self.repo.lattice_of("lattice_filter", n) == lat]
        fill_combo(self.combo_filter, sorted(names))

    def build(self) -> TwistFilter:
        name = self.name()
        if not self.combo_filter.currentText():
            raise ValueError("The twist structure's lattice has no filters yet.")
        return TwistFilter(name, self.repo.get("twist_structure", self.combo_twist.currentText()),
                           self.repo.get("lattice_filter", self.combo_filter.currentText()))
