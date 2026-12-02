"""Dialogs for frames, models, filtered models, reducts and morphisms.

Frames and models are edited through item models (see tables.py), with bulk
generators and text import/export, so they work with thousands of states.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Tuple

from PyQt6.QtCore import QSortFilterProxyModel, Qt, QTimer
from PyQt6.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QHBoxLayout, QHeaderView, QLineEdit,
                             QTabWidget, QVBoxLayout, QWidget)

from plts_toolkit.core.algebra import Pair, TwistStructure, pair_str
from plts_toolkit.core.institution import (FilteredModel, Frame, FrameMorphism, Model, ModelMorphism, World, frame_reduct,
                              model_reduct)
from plts_toolkit.core.institution import generators as gen
from plts_toolkit.ui.dialogs.base import ObjectDialog, bullet_html, error_lines, fill_combo
from plts_toolkit.ui.dialogs.bulk_dialogs import (GenerateStatesDialog, GenerateTransitionsDialog, SetValuesDialog,
                                     TextImportDialog, export_text)
from plts_toolkit.ui.dialogs.history import EditorHistory
from plts_toolkit.ui.dialogs.tables import MappingModel, MatrixModel, StatesModel, TransitionsModel, TransitionStore, ValuationModel
from plts_toolkit.ui.widgets import (NameDelegate, SearchableCombo, TwistDelegate, TwistValueField, button, label, set_role,
                        table_view)

MATRIX_LIMIT = 400  # beyond this many states the matrix is still available, but the list is easier


def _toolbar(*widgets) -> QHBoxLayout:
    row = QHBoxLayout()
    for w in widgets:
        if w is None:
            row.addStretch()
        else:
            row.addWidget(w)
    return row


def _filter_box(proxy: QSortFilterProxyModel, placeholder: str) -> QLineEdit:
    box = QLineEdit()
    box.setPlaceholderText(placeholder)
    box.setClearButtonEnabled(True)
    proxy.setFilterCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
    proxy.setFilterKeyColumn(-1)
    box.textChanged.connect(proxy.setFilterFixedString)
    return box


def _selected_rows(view, proxy: Optional[QSortFilterProxyModel] = None) -> List[int]:
    rows = {i.row() for i in view.selectionModel().selectedIndexes()}
    if proxy is not None:
        rows = {proxy.mapToSource(proxy.index(r, 0)).row() for r in rows}
    return sorted(rows)


# =================================================================== frame
class FrameDialog(ObjectDialog):
    """States, initial state and weighted transitions, as a list and as a matrix per action."""
    kind = "frame"

    def __init__(self, repo, parent=None, existing: Optional[Frame] = None):
        super().__init__(repo, parent, existing,
                         intro="States, an initial state and weighted transitions R(w, a, v).",
                         about="A frame over a signature Σ and a twist structure A: R(w, a, v) ∈ A for every "
                               "action a. The bottom weight (0, 1) means 'no transition'.")
        self.resize(900, 720)
        self.desc = self.add_description(existing.description if existing else "")
        self.combo_sig = SearchableCombo(self.objects("signature"))
        self.combo_twist = SearchableCombo(self.objects("twist_structure"))
        self.form.addRow("&Signature:", self.combo_sig)
        self.form.addRow("&Twist structure:", self.combo_twist)

        self.store = TransitionStore()
        self.states = StatesModel()
        self.states.renamed.connect(self.on_state_renamed)
        self.states.changed.connect(self.on_states_changed)

        self.history = EditorHistory(self, self._snapshot, self._restore)
        self.layout_main.addLayout(self.history.buttons())
        self.tabs = QTabWidget()
        self.layout_main.addWidget(self.tabs, 1)
        self.tabs.addTab(self._states_tab(), "")
        self.tabs.addTab(self._transitions_tab(), "")
        self.tabs.addTab(self._matrix_tab(), "Matrix")
        self.tabs.currentChanged.connect(self.on_tab)
        self.combo_twist.currentTextChanged.connect(self.on_twist_changed)
        self.combo_sig.currentTextChanged.connect(lambda _: self.refresh_actions())
        self.add_buttons()

        if existing:
            self.combo_sig.setCurrentText(existing.signature.name)
            self.combo_twist.setCurrentText(existing.twist_structure.name)
            self.states.add([(w.name, w.short_name if w.short_name != w.name else "") for w in existing.worlds])
            self.initial.setCurrentText(existing.initial_world.name)
            self.store.items = {(a, w.name, v.name): wt for a, w, v, wt in existing.transitions()}
        self.refresh_actions()
        self.on_states_changed()
        self.list_model.reset()

        # every change of the data is a step of the undo history
        for signal in (self.states.changed, self.states.dataChanged, self.list_model.modelReset,
                       self.list_model.dataChanged, self.matrix_model.dataChanged, self.initial.currentTextChanged,
                       self.combo_sig.currentTextChanged, self.combo_twist.currentTextChanged):
            signal.connect(self.history.schedule)
        self.history.reset()

    # ----------------------------------------------------------- undo/redo
    def _snapshot(self):
        return (self.combo_sig.currentText(), self.combo_twist.currentText(),
                tuple(tuple(r) for r in self.states.rows), dict(self.store.items), self.initial.currentText())

    def _restore(self, state) -> None:
        sig, twist, rows, items, initial = state
        self.combo_sig.setCurrentText(sig)
        self.combo_twist.setCurrentText(twist)
        self.states.rows = [list(r) for r in rows]
        self.states.reset()
        self.on_states_changed()
        self.store.items = dict(items)
        self.list_model.reset()
        names = self.states.names()
        self.add_src.set_items(names)
        self.add_tgt.set_items(names)
        self.matrix_model.set_action(self.matrix_action.currentText())
        self.initial.setCurrentText(initial)

    # -------------------------------------------------------------- helpers
    def twist(self) -> Optional[TwistStructure]:
        name = self.combo_twist.value()
        return self.repo.get("twist_structure", name) if name else None

    def actions(self) -> List[str]:
        name = self.combo_sig.value()
        return sorted(self.repo.get("signature", name).actions) if name else []

    def _need_twist(self) -> TwistStructure:
        T = self.twist()
        if T is None:
            raise ValueError("Choose a twist structure first.")
        return T

    def _guard(self, fn):
        try:
            fn()
        except ValueError as e:
            self.show_errors(e, "Not done:")

    # --------------------------------------------------------------- states
    def _states_tab(self) -> QWidget:
        tab = QWidget()
        lay = QVBoxLayout(tab)
        self.states_view = table_view(self.states)
        self.states_view.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        lay.addLayout(_toolbar(
            button("Add one", self.add_one_state, tooltip="Append a state named after the next free number"),
            button("Generate many…", self.generate_states, tooltip="Create s0 … s(n-1) in one go"),
            button("Import…", self.import_states, tooltip="Paste or load one state per line"),
            button("Export…", lambda: export_text(self, f"{self.name_input.text() or 'frame'}_states.csv",
                                                  gen.format_states(self.states.rows))),
            None,
            button("Remove selected", self.remove_states)))
        lay.addWidget(self.states_view, 1)
        row = QHBoxLayout()
        row.addWidget(label("&Initial state:", wrap=False))
        self.initial = SearchableCombo()
        row.itemAt(0).widget().setBuddy(self.initial)
        row.addWidget(self.initial, 1)
        lay.addLayout(row)
        lay.addWidget(label("Double-click a cell to rename. Renaming a state keeps its transitions.", "hint"))
        return tab

    def add_one_state(self) -> None:
        names = set(self.states.names())
        i = len(names)
        while f"s{i}" in names:
            i += 1
        self.states.add([(f"s{i}", "")])
        self.states_view.scrollToBottom()

    def generate_states(self) -> None:
        d = GenerateStatesDialog(len(self.states.rows), self)
        if d.exec():
            skipped = self.states.add(d.rows)
            if skipped:
                self.show_note(f"{len(skipped):,} names already existed and were skipped.")

    def import_states(self) -> None:
        d = TextImportDialog("Import states", "One state per line: name[, short label].", gen.parse_states, self,
                             "s0\ns1, start\ns2")
        if d.exec():
            if d.replace:
                self.store.items.clear()
                self.states.remove(range(len(self.states.rows)))
            skipped = self.states.add(d.output)
            if skipped:
                self.show_note(f"{len(skipped):,} duplicate names were skipped.")

    def remove_states(self) -> None:
        rows = _selected_rows(self.states_view)
        if rows:
            self.store.drop_states(self.states.remove(rows))

    def on_state_renamed(self, old: str, new: str) -> None:
        self.store.rename_state(old, new)
        if self.initial.currentText() == old:
            self.initial.setCurrentText(new)

    def on_states_changed(self) -> None:
        self.initial.set_items(self.states.names())
        self.tabs.setTabText(0, f"States ({len(self.states.rows):,})")

    # ---------------------------------------------------------- transitions
    def _transitions_tab(self) -> QWidget:
        tab = QWidget()
        lay = QVBoxLayout(tab)
        self.list_model = TransitionsModel(self.store, lambda: self.twist(),
                                           lambda: {n: i for i, n in enumerate(self.states.names())})
        self.list_model.modelReset.connect(self.update_counts)
        self.list_model.dataChanged.connect(lambda *_: self.update_counts())
        self.list_proxy = QSortFilterProxyModel()
        self.list_proxy.setSourceModel(self.list_model)
        self.list_view = table_view(self.list_proxy)  # rows are kept ordered by action, then state order
        self.list_view.setItemDelegateForColumn(3, TwistDelegate(lambda: self.twist(), self, "(remove)"))
        self.list_view.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)

        self.add_action, self.add_src, self.add_tgt = QComboBox(), SearchableCombo(), SearchableCombo()
        self.add_weight = QComboBox()
        add_row = self.add_row = _toolbar(label("Add R(", wrap=False), self.add_src, label(",", wrap=False),
                                          self.add_action, label(",", wrap=False), self.add_tgt,
                                          label(") =", wrap=False), self.add_weight,
                                          button("Add", self.add_transition))
        for w, name in ((self.add_action, "action"), (self.add_src, "source state"), (self.add_tgt, "target state"),
                        (self.add_weight, "weight")):
            w.setAccessibleName(f"New transition {name}")
            w.setToolTip(f"New transition: {name}")
        self.add_src.setMinimumWidth(110)
        self.add_tgt.setMinimumWidth(110)
        lay.addLayout(add_row)
        lay.addLayout(_toolbar(
            button("Generate…", self.generate_transitions, tooltip="Chains, cycles, random graphs, complete graphs"),
            button("Import…", self.import_transitions),
            button("Export…", lambda: export_text(self, f"{self.name_input.text() or 'frame'}_transitions.csv",
                                                  gen.format_transitions((*k, w) for k, w in self.store.items.items()))),
            None,
            button("Remove selected", self.remove_transitions)))
        lay.addWidget(_filter_box(self.list_proxy, "Filter transitions by action or state…"))
        lay.addWidget(self.list_view, 1)
        lay.addWidget(label("Only transitions whose weight is not bottom are listed. Double-click a weight to change "
                            "it; choosing bottom removes the transition.", "hint"))
        return tab

    def refresh_actions(self) -> None:
        acts = self.actions()
        fill_combo(self.add_action, acts)
        fill_combo(self.matrix_action, acts)
        T = self.twist()
        if T:
            field = TwistValueField(T, T.top, skip_bottom=True)
            field.setAccessibleName("New transition weight")
            field.setToolTip("Weight of the new transition")
            self.add_row.replaceWidget(self.add_weight, field)
            self.add_weight.deleteLater()
            self.add_weight = field

    def on_twist_changed(self) -> None:
        T = self.twist()
        if T:
            self.store.keep(lambda k, w: w in T)
        self.refresh_actions()
        self.list_model.reset()
        self.matrix_model.set_action(self.matrix_action.currentText())

    def add_transition(self) -> None:
        def go():
            T = self._need_twist()
            a, s, t = self.add_action.currentText(), self.add_src.value(), self.add_tgt.value()
            if not (a and s and t):
                raise ValueError("Choose an action and two existing states.")
            self.store.set((a, s, t), self.add_weight.value(), T.bottom)
            self.list_model.reset()
        self._guard(go)

    def generate_transitions(self) -> None:
        def go():
            T = self._need_twist()
            if not self.states.rows or not self.actions():
                raise ValueError("Add states and choose a signature with actions first.")
            d = GenerateTransitionsDialog(self.actions(), self.states.names(), T, self)
            if d.exec():
                if d.replace.isChecked():
                    act = d.action.currentText()
                    self.store.keep(lambda k, w: k[0] != act)
                for a, s, t, w in d.output:
                    self.store.set((a, s, t), w, T.bottom)
                self.list_model.reset()
        self._guard(go)

    def import_transitions(self) -> None:
        def go():
            T = self._need_twist()
            d = TextImportDialog("Import transitions",
                                 "One per line: action, source, target[, t, f]. Without a weight the top "
                                 f"value {pair_str(T.top)} is used. States must exist; actions must be in Σ.",
                                 lambda text: gen.parse_transitions(text, T), self, "a, s0, s1\na, s1, s2, 1, 0")
            if not d.exec():
                return
            names, acts = set(self.states.names()), set(self.actions())
            bad = [f"{a}, {s}, {t}" for a, s, t, _ in d.output if a not in acts or s not in names or t not in names]
            if bad:
                raise ValueError(f"{len(bad)} lines mention unknown states or actions, e.g. {bad[0]}. "
                                 "Nothing was imported.")
            if d.replace:
                self.store.items.clear()
            for a, s, t, w in d.output:
                self.store.set((a, s, t), w, T.bottom)
            self.list_model.reset()
        self._guard(go)

    def remove_transitions(self) -> None:
        keys = {self.list_model.keys[r] for r in _selected_rows(self.list_view, self.list_proxy)}
        self.store.keep(lambda k, w: k not in keys)
        self.list_model.reset()

    def update_counts(self) -> None:
        self.tabs.setTabText(1, f"Transitions ({len(self.store.items):,})")

    # --------------------------------------------------------------- matrix
    def _matrix_tab(self) -> QWidget:
        tab = QWidget()
        lay = QVBoxLayout(tab)
        self.matrix_action = QComboBox()
        self.matrix_action.setAccessibleName("Matrix action")
        lay.addLayout(_toolbar(label("Action:", wrap=False), self.matrix_action, None))
        self.matrix_model = MatrixModel(self.store, lambda: self.twist(), self.states.names)
        self.matrix_view = table_view(self.matrix_model, stretch=False)
        self.matrix_view.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectItems)
        self.matrix_view.setEditTriggers(QAbstractItemView.EditTrigger.AllEditTriggers)
        self.matrix_view.setItemDelegate(TwistDelegate(lambda: self.twist(), self, "(none)"))
        self.matrix_view.horizontalHeader().setDefaultSectionSize(72)
        lay.addWidget(self.matrix_view, 1)
        self.matrix_note = label("Row = source, column = target. Click a cell to choose its weight; · means bottom "
                                 "(no transition).", "hint")
        lay.addWidget(self.matrix_note)
        self.matrix_action.currentTextChanged.connect(self.matrix_model.set_action)
        return tab

    def on_tab(self, index: int) -> None:
        if index == 1:
            self.list_model.reset()
            names = self.states.names()
            self.add_src.set_items(names)
            self.add_tgt.set_items(names)
        elif index == 2:
            self.matrix_model.set_action(self.matrix_action.currentText())
            if len(self.states.rows) > MATRIX_LIMIT:
                set_role(self.matrix_note, "error")
                self.matrix_note.setText(f"{len(self.states.rows):,} states: the matrix is large. The Transitions "
                                         "tab and the generators are easier to use at this size.")

    # ---------------------------------------------------------------- build
    def build(self) -> Frame:
        name = self.name()
        T = self._need_twist()
        if not self.combo_sig.value():
            raise ValueError("Choose a signature.")
        if not self.states.rows:
            raise ValueError("Add at least one state.")
        sig = self.repo.get("signature", self.combo_sig.value())
        stale = [k for k in self.store.items if k[0] not in sig.actions]
        if stale:
            raise ValueError(f"{len(stale)} transitions use actions that are not in '{sig.name}' "
                             f"(e.g. '{stale[0][0]}'). Remove them or choose another signature.")
        return Frame(name, sig, T, [World(n, s) for n, s in self.states.rows], self.initial.currentText(),
                     [(a, s, t, w) for (a, s, t), w in self.store.items.items()], self.desc.toPlainText().strip())


# =================================================================== model
class ModelDialog(ObjectDialog):
    """A frame plus a valuation V(state, proposition)."""
    kind = "model"

    def __init__(self, repo, parent=None, existing: Optional[Model] = None):
        super().__init__(repo, parent, existing,
                         intro="A frame plus values V(w, p); unset values are (0, 1).")
        self.resize(820, 620)
        self.desc = self.add_description(existing.description if existing else "")
        self.combo_frame = SearchableCombo(self.objects("frame"))
        self.form.addRow("&Frame:", self.combo_frame)
        self.values: Dict[Tuple[str, str], Pair] = {}
        if existing:
            self.values = {(w.name, p): v for w, p, v in existing.valuation()}
            self.combo_frame.setCurrentText(existing.frame.name)

        self.model: Optional[ValuationModel] = None
        self.history = EditorHistory(self, self._snapshot, self._restore)
        self.layout_main.addLayout(self.history.buttons())
        self.view = table_view(None)
        self.view.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectItems)
        self.view.setEditTriggers(QAbstractItemView.EditTrigger.AllEditTriggers)
        self.view.setItemDelegate(TwistDelegate(lambda: self.model.twist, self))
        self.filter = QLineEdit()
        self.filter.setPlaceholderText("Show only states whose name contains…")
        self.filter.setClearButtonEnabled(True)
        self.filter.textChanged.connect(self.apply_filter)
        self.layout_main.addLayout(_toolbar(
            button("Set values…", self.set_values, tooltip="Set a value on many states at once"),
            button("Import…", self.import_values), button("Export…", self.export_values), None,
            button("Reset all to bottom", self.reset_values)))
        self.layout_main.addWidget(self.filter)
        self.layout_main.addWidget(self.view, 1)
        self.count = label("", "hint")
        self.layout_main.addWidget(self.count)
        self.add_buttons()
        self.combo_frame.currentTextChanged.connect(lambda _: self.rebuild())
        self.combo_frame.currentTextChanged.connect(self.history.schedule)
        self.rebuild()
        self.history.reset()

    def _snapshot(self):
        return self.combo_frame.currentText(), (dict(self.model.values) if self.model else {})

    def _restore(self, state) -> None:
        frame, values = state
        if self.combo_frame.currentText() != frame:
            self.combo_frame.setCurrentText(frame)   # rebuilds the table
        if self.model is not None:
            self.model.beginResetModel()
            self.model.values = dict(values)
            self.model.endResetModel()

    def rebuild(self) -> None:
        if self.model is not None:
            self.values.update(self.model.values)
        name = self.combo_frame.value()
        if not name:
            return
        F = self.repo.get("frame", name)
        T = F.twist_structure
        values = {k: v for k, v in self.values.items() if v in T}
        self.model = ValuationModel(T, [w.name for w in F.worlds], sorted(F.propositions), values)
        self.model.dataChanged.connect(self.history.schedule)
        self.model.modelReset.connect(self.history.schedule)
        self.view.setModel(self.model)
        self.apply_filter(self.filter.text())
        self.view.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.count.setText(f"{len(F.worlds):,} states × {len(F.propositions)} propositions. "
                           "Click a cell to choose a value.")

    def apply_filter(self, text: str) -> None:
        if self.model is None:
            return
        for r, s in enumerate(self.model.states):
            self.view.setRowHidden(r, bool(text) and text.lower() not in s.lower())

    def set_values(self) -> None:
        if self.model:
            d = SetValuesDialog(self.model.headers, self.model.states, self.model.twist, self)
            if d.exec():
                n = self.model.bulk(d.output)
                self.count.setText(f"{n:,} values set.")

    def import_values(self) -> None:
        if not self.model:
            return
        T = self.model.twist
        d = TextImportDialog("Import valuation", "One per line: state, proposition, t, f.",
                             lambda text: gen.parse_valuation(text, T), self, "s0, p, 1, 0\ns1, p, 1/2, 1/2")
        if d.exec():
            if d.replace:
                self.model.bulk({k: T.bottom for k in list(self.model.values)})
            n = self.model.bulk(d.output)
            skipped = len(d.output) - n
            self.count.setText(f"{n:,} values imported" + (f", {skipped:,} skipped (unknown state or proposition)."
                                                          if skipped else "."))

    def export_values(self) -> None:
        if self.model:
            export_text(self, f"{self.name_input.text() or 'model'}_valuation.csv",
                        gen.format_valuation((s, p, v) for (s, p), v in sorted(self.model.values.items())))

    def reset_values(self) -> None:
        if self.model:
            self.model.bulk({k: self.model.twist.bottom for k in list(self.model.values)})

    def build(self) -> Model:
        name = self.name()
        if not self.combo_frame.value():
            raise ValueError("Choose a frame.")
        F = self.repo.get("frame", self.combo_frame.value())
        valuation: Dict[str, Dict[str, Pair]] = {}
        for (w, p), v in self.model.values.items():
            valuation.setdefault(w, {})[p] = v
        return Model(name, F, valuation, self.desc.toPlainText().strip())


# ========================================================== filtered model
class FilteredModelDialog(ObjectDialog):
    kind = "filtered_model"

    def __init__(self, repo, parent=None):
        super().__init__(repo, parent, intro="Keeps what a twist filter F × A designates.",
                         about="The crisp model: the transitions and propositions whose value is in F × A.")
        self.resize(500, 260)
        self.desc = self.add_description()
        self.combo_model = SearchableCombo(self.objects("model"))
        self.combo_filter = QComboBox()
        self.combo_model.currentTextChanged.connect(lambda _: self.populate())
        self.combo_filter.currentTextChanged.connect(lambda _: self.suggest_name())
        self.form.addRow("PLTS &model:", self.combo_model)
        self.form.addRow("Twist &filter:", self.combo_filter)
        self.add_buttons()
        self.populate()

    def populate(self) -> None:
        names = []
        if self.combo_model.value():
            lat = self.repo.lattice_of("model", self.combo_model.value())
            names = [n for n in self.repo.names("twist_filter") if self.repo.lattice_of("twist_filter", n) == lat]
        fill_combo(self.combo_filter, names)
        self.suggest_name()

    def suggest_name(self) -> None:
        self.name_input.setPlaceholderText(f"{self.combo_model.currentText()}_filtered_{self.combo_filter.currentText()}")

    def build(self) -> FilteredModel:
        if not self.name_input.text().strip():
            self.name_input.setText(self.name_input.placeholderText())
        name = self.name()
        if not (self.combo_model.value() and self.combo_filter.currentText()):
            raise ValueError("Choose a model and a twist filter on its lattice.")
        return FilteredModel(name, self.repo.get("model", self.combo_model.value()),
                             self.repo.get("twist_filter", self.combo_filter.currentText()),
                             self.desc.toPlainText().strip())


# ================================================================== reduct
class ReductDialog(ObjectDialog):
    """F'|σ or M'|σ for σ : Σ → Σ' and a frame/model over Σ'."""
    kind = "model"
    KINDS = {"PLTS model": "model", "Frame": "frame"}

    def __init__(self, repo, parent=None):
        super().__init__(repo, parent, title="New Reduct",
                         intro="Reads a structure over Σ′ along σ : Σ → Σ′.",
                         about="Keeps the states and reads every action a as σ(a) and every proposition p as σ(p).")
        self.resize(560, 320)
        self.combo_kind = QComboBox()
        self.combo_kind.addItems(list(self.KINDS))
        self.combo_sigma = SearchableCombo(self.objects("signature_morphism"))
        self.combo_source = SearchableCombo()
        for c in (self.combo_kind, self.combo_sigma):
            c.currentTextChanged.connect(lambda _: self.populate())
        self.combo_source.currentTextChanged.connect(lambda _: self.update_preview())
        self.form.addRow("Reduct of a:", self.combo_kind)
        self.form.addRow("Signature morphism σ:", self.combo_sigma)
        self.form.addRow("Structure over Σ':", self.combo_source)
        self.preview = self.add_note("")
        self.add_buttons()
        self.populate()

    def populate(self) -> None:
        self.kind = self.KINDS[self.combo_kind.currentText()]
        names = []
        if self.combo_sigma.value():
            target = self.repo.entry("signature_morphism", self.combo_sigma.value())["target"]
            names = [n for n in self.repo.names(self.kind) if self.repo.signature_of(self.kind, n) == target]
        self.combo_source.set_items(names)
        self.update_preview()

    def update_preview(self) -> None:
        sig, src = self.combo_sigma.value(), self.combo_source.value()
        if not sig:
            self.preview.setText("Create a signature morphism first.")
            return
        sigma = self.repo.get("signature_morphism", sig)
        if not src:
            self.preview.setText(f"No {self.combo_kind.currentText().lower()} over '{sigma.target.name}' is saved.")
            return
        self.name_input.setPlaceholderText(f"{src}|{sig}")
        acts = ", ".join(f"R(w, {a}, v) := R'(w, {b}, v)" for a, b in sorted(sigma.act_map.items()))
        props = ", ".join(f"V(w,{p}) := V'(w,{q})" for p, q in sorted(sigma.prop_map.items()))
        text = f"Same states and initial state as '{src}', now over '{sigma.source.name}'.\n{acts}"
        self.preview.setText(text + (f"\n{props}" if self.kind == "model" else ""))

    def build(self):
        if not self.name_input.text().strip():
            self.name_input.setText(self.name_input.placeholderText())
        name = self.name()
        if not self.combo_source.value():
            raise ValueError("Choose a structure over the target signature of σ.")
        sigma = self.repo.get("signature_morphism", self.combo_sigma.value())
        src = self.repo.get(self.kind, self.combo_source.value())
        return (model_reduct if self.kind == "model" else frame_reduct)(src, sigma, name)


# =============================================================== morphisms
class MorphismDialog(ObjectDialog):
    """Frame or model morphism h, with a live check of its conditions."""

    def __init__(self, repo, kind: str, parent=None):
        self.kind = kind  # "frame_morphism" or "model_morphism"
        self.obj_kind = "frame" if kind == "frame_morphism" else "model"
        self.cls = FrameMorphism if kind == "frame_morphism" else ModelMorphism
        conditions = "R(w, a, v) ≤ R'(h w, a, h v)" + (" and V(w,p) ≤ V'(h w, p)" if kind == "model_morphism" else "")
        super().__init__(repo, parent, intro=f"A map h between the states of two {self.obj_kind}s.",
                         about=f"Same signature and twist structure, with {conditions} (truth order).")
        self.resize(660, 620)
        self.desc = self.add_description()
        self.combo_source = SearchableCombo(self.objects(self.obj_kind))
        self.combo_target = SearchableCombo()
        self.combo_source.currentTextChanged.connect(lambda _: self.populate_targets())
        self.combo_target.currentTextChanged.connect(lambda _: self.populate_mapping())
        self.preserve = QCheckBox("h maps the initial state to the initial state")
        self.preserve.setChecked(True)
        self.preserve.toggled.connect(lambda _: self.schedule_check())
        self.form.addRow("&Source:", self.combo_source)
        self.form.addRow("&Target:", self.combo_target)
        self.form.addRow("", self.preserve)

        self.mapping = MappingModel()
        self.mapping.changed.connect(self.schedule_check)
        self.proxy = QSortFilterProxyModel()
        self.proxy.setSourceModel(self.mapping)
        self.view = table_view(self.proxy)
        self.view.setEditTriggers(QAbstractItemView.EditTrigger.AllEditTriggers)
        self.view.setItemDelegateForColumn(1, NameDelegate(self.target_names, self))
        self.layout_main.addLayout(_toolbar(
            label("State mapping h:", "section", wrap=False), None,
            button("Map equal names", self.map_equal_names, tooltip="h(w) = w whenever the target has a state w"),
            button("Map all to…", self.map_all)))
        self.layout_main.addWidget(_filter_box(self.proxy, "Filter states…"))
        self.layout_main.addWidget(self.view, 1)
        self.status = label("")
        self.layout_main.addWidget(self.status)
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(250)
        self.timer.timeout.connect(self.check)
        self.add_buttons()
        self.populate_targets()

    def _get(self, combo: SearchableCombo):
        return self.repo.get(self.obj_kind, combo.value()) if combo.value() else None

    def target_names(self) -> List[str]:
        T = self._get(self.combo_target)
        return [w.name for w in T.worlds] if T else []

    def populate_targets(self) -> None:
        names = []
        if self.combo_source.value():
            src = self.combo_source.value()
            sig, lat = self.repo.signature_of(self.obj_kind, src), self.repo.lattice_of(self.obj_kind, src)
            names = [n for n in self.repo.names(self.obj_kind)
                     if self.repo.signature_of(self.obj_kind, n) == sig and self.repo.lattice_of(self.obj_kind, n) == lat]
        self.combo_target.set_items(names, keep=self.combo_target.currentText() or self.combo_source.value())
        self.populate_mapping()

    def populate_mapping(self) -> None:
        S, T = self._get(self.combo_source), self._get(self.combo_target)
        if not (S and T):
            self.mapping.load([], {})
            return
        targets = {w.name for w in T.worlds}
        default = {w.name: (T.initial_world.name if w == S.initial_world else
                            w.name if w.name in targets else T.initial_world.name) for w in S.worlds}
        self.mapping.load([w.name for w in S.worlds], default)

    def map_equal_names(self) -> None:
        targets = set(self.target_names())
        self.mapping.load(self.mapping.sources, {s: (s if s in targets else t) for s, t in self.mapping.mapping.items()})

    def map_all(self) -> None:
        from PyQt6.QtWidgets import QInputDialog
        names = self.target_names()
        if names:
            t, ok = QInputDialog.getItem(self, "Map all states to", "Target state:", names, 0, False)
            if ok:
                self.mapping.load(self.mapping.sources, {s: t for s in self.mapping.sources})

    def _make(self, name: str):
        S, T = self._get(self.combo_source), self._get(self.combo_target)
        if not (S and T):
            raise ValueError("Choose a source and a compatible target.")
        return self.cls(name, S, T, self.mapping.mapping, self.preserve.isChecked(), self.desc.toPlainText().strip())

    def schedule_check(self) -> None:
        self.timer.start()

    def check(self) -> None:
        try:
            self._make("check")
            set_role(self.status, "ok")
            self.status.setText("✓ h satisfies every morphism condition.")
        except ValueError as e:
            set_role(self.status, "error")
            lines = error_lines(e)
            self.status.setText(f"✗ Not a morphism ({len(lines)} problem{'s' if len(lines) > 1 else ''}):"
                                f"{bullet_html(lines[:6])}")

    def build(self):
        return self._make(self.name())
