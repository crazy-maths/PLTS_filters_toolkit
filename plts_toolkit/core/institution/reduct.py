"""Reduct functors along a signature morphism σ : Σ → Σ'.

    Frm(σ) : Frm(Σ') → Frm(Σ)     (F'|σ)  R(w, a, v) = R'(w, σ(a), v)
    Mod(σ) : Mod(Σ') → Mod(Σ)     (M'|σ)  R(w, a, v) = R'(w, σ(a), v),  V(w, p) = V'(w, σ(p))

States, initial state and twist structure are unchanged.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Union

from plts_toolkit.core.errors import ValidationError
from plts_toolkit.core.institution.frame import Frame
from plts_toolkit.core.institution.model import Model
from plts_toolkit.core.institution.signature import SignatureMorphism


@dataclass(frozen=True)
class ReductOrigin:
    """Records that a frame/model is the reduct of `source` along `sigma`."""
    source: Union[Frame, Model]
    sigma: SignatureMorphism


def _check(obj: Union[Frame, Model], sigma: SignatureMorphism) -> None:
    if obj.signature != sigma.target:
        raise ValidationError([
            f"'{obj.name}' is over '{obj.signature.name}', but '{sigma.name}' targets "
            f"'{sigma.target.name}'. A reduct along σ : Σ → Σ' needs a structure over Σ'."])


def frame_reduct(frame: Frame, sigma: SignatureMorphism, name: Optional[str] = None) -> Frame:
    _check(frame, sigma)
    reduct = Frame(
        name or f"{frame.name}|{sigma.name}", sigma.source, frame.twist_structure,
        frame.worlds, frame.initial_world,
        ((a, w, v, wt) for a in sigma.source.actions for _, w, v, wt in frame.transitions(sigma.act(a))),
        description=f"Reduct of frame '{frame.name}' along '{sigma.name}'.",
    )
    reduct.origin = ReductOrigin(frame, sigma)
    return reduct


def model_reduct(model: Model, sigma: SignatureMorphism, name: Optional[str] = None) -> Model:
    _check(model, sigma)
    name = name or f"{model.name}|{sigma.name}"
    reduct = Model(
        name, frame_reduct(model.frame, sigma, f"{name} frame"),
        {w: {p: model.value(w, sigma.prop(p)) for p in sigma.source.propositions} for w in model.worlds},
        description=f"Reduct of model '{model.name}' along '{sigma.name}'.",
    )
    reduct.origin = ReductOrigin(model, sigma)
    return reduct
