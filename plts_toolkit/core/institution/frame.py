"""States and weighted Kripke frames."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, Iterable, Iterator, Mapping, Optional, Tuple, Union

from plts_toolkit.core.algebra.twist import Pair, TwistStructure
from plts_toolkit.core.errors import ValidationError, raise_if
from plts_toolkit.core.institution.signature import Signature


@dataclass(frozen=True)
class World:
    """A state. Identified by `name`; `short_name` is only a display label."""
    name: str
    short_name: str = field(default="", compare=False)

    def __post_init__(self):
        if not self.name:
            raise ValidationError(["A state needs a name."])
        if not self.short_name:
            object.__setattr__(self, "short_name", self.name)

    def __str__(self) -> str:
        return self.short_name


WorldRef = Union[World, str]
Transition = Tuple[str, WorldRef, WorldRef, Pair]


class Frame:
    """Weighted frame over a signature Σ = (Act, Prop) and the twist structure A² of a lattice A:

        F = (W, w0, R)   with W non-empty and R_a : W × W → A² for each a ∈ Act   (Definition 2, plus an optional
                         initial state w0: `initial_world` is None when there is none)

    A transition that is not given has the value (0, 1) (the bottom of A²); such weights are not stored.
    """

    def __init__(
        self,
        name: str,
        signature: Signature,
        twist_structure: TwistStructure,
        worlds: Iterable[World],
        initial_world: Optional[WorldRef] = None,
        transitions: Iterable[Transition] = (),
        description: str = "",
    ):
        self.name = name
        self.signature = signature
        self.twist_structure = twist_structure
        self.description = description
        self.origin: Optional[object] = None  # set by constructions such as reducts

        self._worlds: Dict[str, World] = {}
        errors = []
        shorts = set()
        for w in worlds:
            if w.name in self._worlds:
                errors.append(f"Duplicate state '{w.name}'.")
            elif w.short_name in shorts:
                errors.append(f"Duplicate short name '{w.short_name}'.")
            self._worlds[w.name] = w
            shorts.add(w.short_name)
        if not self._worlds:
            errors.append("A frame needs at least one state.")
        raise_if(errors)

        self.initial_world: Optional[World] = None if initial_world in (None, "") else self.world(initial_world)
        self._rel: Dict[str, Dict[World, Dict[World, Pair]]] = {a: {} for a in signature.actions}
        for act, src, tgt, weight in transitions:
            self.set_weight(act, src, tgt, weight)

    # ----------------------------------------------------------------- states
    @property
    def worlds(self) -> Tuple[World, ...]:
        return tuple(self._worlds.values())

    def world(self, ref: WorldRef) -> World:
        name = ref.name if isinstance(ref, World) else ref
        try:
            return self._worlds[name]
        except KeyError:
            raise ValueError(f"'{name}' is not a state of '{self.name}'.") from None

    def has_world(self, ref: WorldRef) -> bool:
        return (ref.name if isinstance(ref, World) else ref) in self._worlds

    @property
    def actions(self):
        return self.signature.actions

    @property
    def propositions(self):
        return self.signature.propositions

    # ------------------------------------------------------------ transitions
    def _action(self, act: str) -> str:
        if act not in self._rel:
            raise ValueError(f"Action '{act}' is not in signature '{self.signature.name}'.")
        return act

    def weight(self, act: str, src: WorldRef, tgt: WorldRef) -> Pair:
        return self._rel[self._action(act)].get(self.world(src), {}).get(self.world(tgt), self.twist_structure.bottom)

    def set_weight(self, act: str, src: WorldRef, tgt: WorldRef, weight) -> None:
        act, w, v = self._action(act), self.world(src), self.world(tgt)
        weight = self.twist_structure.element(weight)
        row = self._rel[act].setdefault(w, {})
        if weight == self.twist_structure.bottom:
            row.pop(v, None)
        else:
            row[v] = weight

    def successors(self, act: str, src: WorldRef) -> Mapping[World, Pair]:
        """Targets v with R_a(src, v) ≠ bottom, with their weights."""
        return dict(self._rel[self._action(act)].get(self.world(src), {}))

    def transitions(self, act: Optional[str] = None) -> Iterator[Tuple[str, World, World, Pair]]:
        """All stored (non-bottom) transitions, in a stable order."""
        acts = [self._action(act)] if act is not None else sorted(self._rel)
        for a in acts:
            for w in self.worlds:
                for v, wt in sorted(self._rel[a].get(w, {}).items(), key=lambda kv: kv[0].name):
                    yield a, w, v, wt

    def __repr__(self) -> str:
        return f"{type(self).__name__}({self.name!r}, {len(self._worlds)} states)"
