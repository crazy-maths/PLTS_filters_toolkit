"""Morphisms in Frm(Σ) and Mod(Σ): structure-preserving maps between frames or
models over the same signature Σ and twist structure A.

Morphisms across different signatures are obtained by reducing first:
a map M → M' "along σ" is a morphism M → M'|σ in Mod(Σ).
"""

from __future__ import annotations

from typing import Dict, List, Mapping, Union

from plts_toolkit.core.errors import raise_if
from plts_toolkit.core.institution.frame import Frame, World, WorldRef
from plts_toolkit.core.institution.model import Model

FrameLike = Union[Frame, Model]


class FrameMorphism:
    """h : F → F'  such that
        (total)  h is defined on every state of F,
        (init)   h(w0) = w0'                     — only if `preserve_initial`,
        (acc)    R(w, a, v) ≤t R'(h w, a, h v)   for every action a and states w, v.
    """

    def __init__(self, name: str, source: FrameLike, target: FrameLike,
                 mapping: Mapping[WorldRef, WorldRef], preserve_initial: bool = True,
                 description: str = ""):
        self.name = name
        self.source = source
        self.target = target
        self.preserve_initial = preserve_initial
        self.description = description
        self.mapping: Dict[World, World] = {}
        raise_if(self._errors(mapping))

    def __call__(self, w: WorldRef) -> World:
        return self.mapping[self.source.world(w)]

    def _errors(self, raw: Mapping[WorldRef, WorldRef]) -> List[str]:
        src, tgt = self.source, self.target
        if src.signature != tgt.signature:
            return [f"'{src.name}' is over '{src.signature.name}' but '{tgt.name}' is over "
                    f"'{tgt.signature.name}'. Take a reduct first to relate different signatures."]
        if not src.twist_structure.same_structure(tgt.twist_structure):
            return [f"'{src.name}' and '{tgt.name}' use different twist structures."]

        errors = []
        for w, v in raw.items():
            try:
                self.mapping[src.world(w)] = tgt.world(v)
            except ValueError as e:
                errors.append(str(e))
        errors += [f"State '{w.name}' has no image." for w in src.worlds if w not in self.mapping]
        if errors:
            return errors

        if self.preserve_initial and self.mapping[src.initial_world] != tgt.initial_world:
            errors.append(f"(init) h({src.initial_world.name}) = {self.mapping[src.initial_world].name}, "
                          f"not the initial state {tgt.initial_world.name}.")
        leq = tgt.twist_structure.truth_leq
        for a, w, v, wt in src.transitions():
            hw, hv = self.mapping[w], self.mapping[v]
            twt = tgt.weight(a, hw, hv)
            if not leq(wt, twt):
                errors.append(f"(acc) R({w.name}, {a}, {v.name}) = {wt} ≰ "
                              f"R'({hw.name}, {a}, {hv.name}) = {twt}.")
        errors += self._extra_errors()
        return errors

    def _extra_errors(self) -> List[str]:
        return []

    def __repr__(self) -> str:
        return f"{type(self).__name__}({self.name!r}: {self.source.name} → {self.target.name})"


class ModelMorphism(FrameMorphism):
    """A frame morphism between models that also satisfies
        (val)  V(w, p) ≤t V'(h w, p)   for every state w and proposition p.
    """

    def __init__(self, name: str, source: Model, target: Model,
                 mapping: Mapping[WorldRef, WorldRef], preserve_initial: bool = True,
                 description: str = ""):
        if not isinstance(source, Model) or not isinstance(target, Model):
            raise TypeError("A model morphism relates two Models.")
        super().__init__(name, source, target, mapping, preserve_initial, description)

    def _extra_errors(self) -> List[str]:
        src, tgt = self.source, self.target
        leq = tgt.twist_structure.truth_leq
        errors = []
        for w, p, val in src.valuation():
            hw = self.mapping[w]
            tval = tgt.value(hw, p)
            if not leq(val, tval):
                errors.append(f"(val) V({w.name},{p}) = {val} ≰ V'({hw.name},{p}) = {tval}.")
        return errors
