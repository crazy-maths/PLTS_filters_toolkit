"""PLTS models (a frame plus a valuation) and the crisp models induced by filters."""

from __future__ import annotations

from typing import Dict, Iterator, Mapping, Optional, Set, Tuple

from plts_toolkit.core.algebra.filters import TwistFilter
from plts_toolkit.core.algebra.twist import Pair
from plts_toolkit.core.errors import ValidationError
from plts_toolkit.core.institution.frame import Frame, World, WorldRef


class Model:
    """PLTS model  M = (F, V)  with F a weighted frame and V : W × Prop → A²  (Definition 2).

    V(w, p) = (0, 1), the bottom of A², when not stored. Several models may share the same frame.
    """

    def __init__(self, name: str, frame: Frame,
                 valuation: Optional[Mapping[WorldRef, Mapping[str, object]]] = None,
                 description: str = ""):
        self.name = name
        self.frame = frame
        self.description = description
        self.origin: Optional[object] = None
        self._val: Dict[World, Dict[str, Pair]] = {}
        for w, assignment in (valuation or {}).items():
            for p, value in assignment.items():
                self.set_value(w, p, value)

    # ------------------------------------------------------- frame delegation
    @property
    def signature(self):
        return self.frame.signature

    @property
    def twist_structure(self):
        return self.frame.twist_structure

    @property
    def worlds(self) -> Tuple[World, ...]:
        return self.frame.worlds

    @property
    def initial_world(self) -> World:
        return self.frame.initial_world

    @property
    def actions(self):
        return self.frame.actions

    @property
    def propositions(self):
        return self.frame.propositions

    def world(self, ref: WorldRef) -> World:
        return self.frame.world(ref)

    def weight(self, act: str, src: WorldRef, tgt: WorldRef) -> Pair:
        return self.frame.weight(act, src, tgt)

    def successors(self, act: str, src: WorldRef) -> Mapping[World, Pair]:
        return self.frame.successors(act, src)

    def transitions(self, act: Optional[str] = None):
        return self.frame.transitions(act)

    # -------------------------------------------------------------- valuation
    def _prop(self, p: str) -> str:
        if p not in self.propositions:
            raise ValueError(f"Proposition '{p}' is not in signature '{self.signature.name}'.")
        return p

    def value(self, world: WorldRef, p: str) -> Pair:
        return self._val.get(self.world(world), {}).get(self._prop(p), self.twist_structure.bottom)

    def set_value(self, world: WorldRef, p: str, value) -> None:
        w, p = self.world(world), self._prop(p)
        value = self.twist_structure.element(value)
        row = self._val.setdefault(w, {})
        if value == self.twist_structure.bottom:
            row.pop(p, None)
        else:
            row[p] = value

    def valuation(self) -> Iterator[Tuple[World, str, Pair]]:
        """Every (world, proposition, value), including bottom values."""
        for w in self.worlds:
            for p in sorted(self.propositions):
                yield w, p, self.value(w, p)

    def __repr__(self) -> str:
        return f"Model({self.name!r} on frame {self.frame.name!r})"


class FilteredModel:
    """Crisp model M_F induced by a model M and a twist filter F (same lattice):

        (w, a, v) is a transition   iff  R(w, a, v) ∈ F
        p holds at w                iff  V(w, p) ∈ F

    It is computed from M on demand, so it always reflects the current M.
    """

    def __init__(self, name: str, model: Model, twist_filter: TwistFilter, description: str = ""):
        if not model.twist_structure.same_structure(twist_filter.twist_structure):
            raise ValidationError([
                f"Twist filter '{twist_filter.name}' is on '{twist_filter.twist_structure.name}', "
                f"but model '{model.name}' uses '{model.twist_structure.name}'."])
        self.name = name
        self.model = model
        self.twist_filter = twist_filter
        self.description = description

    @property
    def signature(self):
        return self.model.signature

    @property
    def worlds(self) -> Tuple[World, ...]:
        return self.model.worlds

    @property
    def initial_world(self) -> World:
        return self.model.initial_world

    @property
    def actions(self):
        return self.model.actions

    @property
    def propositions(self):
        return self.model.propositions

    def related(self, act: str, src: WorldRef, tgt: WorldRef) -> bool:
        return self.model.weight(act, src, tgt) in self.twist_filter

    def holds(self, world: WorldRef, p: str) -> bool:
        return self.model.value(world, p) in self.twist_filter

    def true_propositions(self, world: WorldRef) -> Set[str]:
        return {p for p in self.propositions if self.holds(world, p)}

    def transitions(self, act: Optional[str] = None) -> Iterator[Tuple[str, World, World]]:
        for a, w, v, wt in self.model.transitions(act):
            if wt in self.twist_filter:
                yield a, w, v

    def __repr__(self) -> str:
        return f"FilteredModel({self.name!r}: {self.model.name!r} / {self.twist_filter.name!r})"
