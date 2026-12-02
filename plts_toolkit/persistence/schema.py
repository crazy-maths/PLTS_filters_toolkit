"""JSON schema (version 2): how each kind of object is written and read.

Objects refer to each other by name. Each kind lives in its own file as
    {"version": 2, "<key>": [entry, ...]}
Frames and models are either defined explicitly or as a reduct:
    {"name": ..., "reduct_of": {"frame"|"model": <name>, "signature_morphism": <name>}}

Infinite structures are stored by their description, never by their elements:
    lattices        {"name", "elements", "order"}                       finite (no "type")
                    {"name", "type": "real_interval", "lower", "upper"}
    lattice filters {"name", "lattice", "elements"}                     finite
                    {"name", "lattice", "type": "threshold", "bound", "strict"}
Saved formulas (Σ-sentences) are {"name", "signature", "formula": text, "description"}.
Element values are exact strings ("1/3", "0.25"). The implication of a lattice is never
stored: it is determined by the order through a ⊓ b ≤ c iff b ≤ a → c.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Tuple

from plts_toolkit.core.algebra import (FiniteLattice, Lattice, LatticeFilter, PrimeFilter, RealInterval, ThresholdFilter,
                          TwistFilter, TwistStructure)
from plts_toolkit.core.logic.library import NamedFormula
from plts_toolkit.core.institution import (FilteredModel, Frame, FrameMorphism, Model, ModelMorphism, ReductOrigin,
                              Signature, SignatureMorphism, World, frame_reduct, model_reduct)

SCHEMA_VERSION = 2

Getter = Callable[[str, str], Any]   # (kind, name) -> already loaded object
Ref = Tuple[str, str]                 # (kind, name)


# ------------------------------------------------------------------ algebra
def _dump_lattice(L: Lattice) -> dict:
    if isinstance(L, FiniteLattice):
        return {"name": L.name, "elements": list(L.elements), "order": [list(c) for c in L.covers()]}
    if isinstance(L, RealInterval):
        return {"name": L.name, "type": L.kind, "lower": L.bottom, "upper": L.top}
    raise TypeError(f"Cannot store lattices of type {type(L).__name__}.")


def _load_lattice(d: dict, get: Getter) -> Lattice:
    kind = d.get("type", "finite")
    if "multiplication" in d or d.get("t_norm", "godel") != "godel":
        raise ValueError("it defines a multiplication other than ⊓; in the theory the implication of A is "
                         "determined by a ⊓ b ≤ c iff b ≤ a → c, so this is not a supported lattice.")
    if kind == "finite":
        # "implication" (optional, [[a, b, a→b], ...]) is only checked against the computed residuum.
        implication = {(a, b): c for a, b, c in d.get("implication", [])}
        return FiniteLattice(d["name"], d["elements"], [tuple(p) for p in d["order"]], implication or None)
    if kind == "real_interval":
        return RealInterval(d["name"], d["lower"], d["upper"])
    raise ValueError(f"lattice type '{kind}' is not supported (only finite lattices and closed real intervals).")


def _lattice_refs(d: dict) -> List[Ref]:
    return []


def _dump_lattice_filter(F: PrimeFilter) -> dict:
    d = {"name": F.name, "lattice": F.lattice.name}
    if isinstance(F, ThresholdFilter):
        d.update(type=F.kind, bound=F.bound, strict=F.strict)
    else:
        d["elements"] = sorted(F.elements)
    return d


def _load_lattice_filter(d: dict, get: Getter) -> PrimeFilter:
    L = get("lattice", d["lattice"])
    kind = d.get("type", "set")
    if kind == "set":
        return LatticeFilter(d["name"], L, d["elements"])
    if kind == "threshold":
        return ThresholdFilter(d["name"], L, d["bound"], bool(d.get("strict", False)))
    raise ValueError(f"filter type '{kind}' is not supported.")


def _lattice_filter_refs(d: dict) -> List[Ref]:
    return [("lattice", d["lattice"])]


def _dump_twist(T: TwistStructure) -> dict:
    return {"name": T.name, "lattice": T.lattice.name}


def _load_twist(d: dict, get: Getter) -> TwistStructure:
    return TwistStructure(d["name"], get("lattice", d["lattice"]))


def _dump_twist_filter(F: TwistFilter) -> dict:
    return {"name": F.name, "twist_structure": F.twist_structure.name, "lattice_filter": F.lattice_filter.name}


def _load_twist_filter(d: dict, get: Getter) -> TwistFilter:
    return TwistFilter(d["name"], get("twist_structure", d["twist_structure"]),
                       get("lattice_filter", d["lattice_filter"]))


# ------------------------------------------------------------- institution
def _dump_signature(S: Signature) -> dict:
    return {"name": S.name, "propositions": sorted(S.propositions), "actions": sorted(S.actions)}


def _load_signature(d: dict, get: Getter) -> Signature:
    return Signature(d["name"], d["propositions"], d["actions"])


def _dump_sigma(s: SignatureMorphism) -> dict:
    return {"name": s.name, "source": s.source.name, "target": s.target.name,
            "propositions": dict(sorted(s.prop_map.items())), "actions": dict(sorted(s.act_map.items()))}


def _load_sigma(d: dict, get: Getter) -> SignatureMorphism:
    return SignatureMorphism(d["name"], get("signature", d["source"]), get("signature", d["target"]),
                             d["propositions"], d["actions"])


def _dump_formula(f: NamedFormula) -> dict:
    return {"name": f.name, "description": f.description, "signature": f.signature.name, "formula": f.text}


def _load_formula(d: dict, get: Getter) -> NamedFormula:
    return NamedFormula(d["name"], get("signature", d["signature"]), d["formula"], d.get("description", ""))


def _reduct_entry(name: str, kind: str, origin: ReductOrigin) -> dict:
    return {"name": name, "reduct_of": {kind: origin.source.name, "signature_morphism": origin.sigma.name}}


def _dump_frame(F: Frame) -> dict:
    if isinstance(F.origin, ReductOrigin):
        return _reduct_entry(F.name, "frame", F.origin)
    return {
        "name": F.name,
        "description": F.description,
        "signature": F.signature.name,
        "twist_structure": F.twist_structure.name,
        "states": [{"name": w.name, "short": w.short_name} for w in F.worlds],
        "initial_state": F.initial_world.name,
        "transitions": [[a, w.name, v.name, list(wt)] for a, w, v, wt in F.transitions()],
    }


def _load_frame(d: dict, get: Getter) -> Frame:
    if "reduct_of" in d:
        r = d["reduct_of"]
        return frame_reduct(get("frame", r["frame"]), get("signature_morphism", r["signature_morphism"]), d["name"])
    return Frame(d["name"], get("signature", d["signature"]), get("twist_structure", d["twist_structure"]),
                 [World(s["name"], s.get("short", "")) for s in d["states"]], d["initial_state"],
                 [(a, w, v, wt) for a, w, v, wt in d.get("transitions", [])], d.get("description", ""))


def _dump_model(M: Model) -> dict:
    if isinstance(M.origin, ReductOrigin):
        return _reduct_entry(M.name, "model", M.origin)
    bottom = M.twist_structure.bottom
    valuation: Dict[str, Dict[str, list]] = {}
    for w, p, val in M.valuation():
        if val != bottom:
            valuation.setdefault(w.name, {})[p] = list(val)
    return {"name": M.name, "description": M.description, "frame": M.frame.name, "valuation": valuation}


def _load_model(d: dict, get: Getter) -> Model:
    if "reduct_of" in d:
        r = d["reduct_of"]
        return model_reduct(get("model", r["model"]), get("signature_morphism", r["signature_morphism"]), d["name"])
    return Model(d["name"], get("frame", d["frame"]), d.get("valuation", {}), d.get("description", ""))


def _dump_filtered(FM: FilteredModel) -> dict:
    return {"name": FM.name, "description": FM.description, "model": FM.model.name,
            "twist_filter": FM.twist_filter.name}


def _load_filtered(d: dict, get: Getter) -> FilteredModel:
    return FilteredModel(d["name"], get("model", d["model"]), get("twist_filter", d["twist_filter"]),
                         d.get("description", ""))


def _dump_morphism(h: FrameMorphism) -> dict:
    return {"name": h.name, "description": h.description, "source": h.source.name, "target": h.target.name,
            "preserve_initial": h.preserve_initial,
            "mapping": {w.name: v.name for w, v in h.mapping.items()}}


def _morphism_loader(cls, obj_kind: str):
    def load(d: dict, get: Getter):
        return cls(d["name"], get(obj_kind, d["source"]), get(obj_kind, d["target"]), d["mapping"],
                   d.get("preserve_initial", True), d.get("description", ""))
    return load


# ------------------------------------------------------------ dependencies
# Computed from the stored entries, so they can be answered without building objects.
def _reduct_refs(kind: str):
    def refs(d: dict) -> List[Ref]:
        r = d.get("reduct_of")
        if r:
            return [(kind, r[kind]), ("signature_morphism", r["signature_morphism"])]
        if kind == "frame":
            return [("signature", d["signature"]), ("twist_structure", d["twist_structure"])]
        return [("frame", d["frame"])]
    return refs


def _fields(*pairs: Tuple[str, str]):
    return lambda d: [(kind, d[field]) for kind, field in pairs]


@dataclass(frozen=True)
class Kind:
    key: str            # identifier and JSON list key (plural is `key + "s"`)
    filename: str
    title: str          # human readable, singular
    plural: str
    cls: type
    dump: Callable[[Any], dict]
    load: Callable[[dict, Getter], Any]
    refs: Callable[[dict], List[Ref]]   # direct dependencies of a stored entry


# Ordered so that every kind only depends on kinds listed before it.
KINDS: List[Kind] = [
    Kind("lattice", "lattices.json", "Lattice", "Lattices", Lattice,
         _dump_lattice, _load_lattice, _lattice_refs),
    Kind("lattice_filter", "lattice_filters.json", "Prime Filter", "Prime Filters", PrimeFilter,
         _dump_lattice_filter, _load_lattice_filter, _lattice_filter_refs),
    Kind("twist_structure", "twist_structures.json", "Twist Structure", "Twist Structures", TwistStructure,
         _dump_twist, _load_twist, _fields(("lattice", "lattice"))),
    Kind("twist_filter", "twist_filters.json", "Twist Filter", "Twist Filters", TwistFilter,
         _dump_twist_filter, _load_twist_filter,
         _fields(("twist_structure", "twist_structure"), ("lattice_filter", "lattice_filter"))),
    Kind("signature", "signatures.json", "Signature", "Signatures", Signature,
         _dump_signature, _load_signature, _fields()),
    Kind("signature_morphism", "signature_morphisms.json", "Signature Morphism", "Signature Morphisms",
         SignatureMorphism, _dump_sigma, _load_sigma, _fields(("signature", "source"), ("signature", "target"))),
    Kind("formula", "formulas.json", "Formula", "Formulas", NamedFormula,
         _dump_formula, _load_formula, _fields(("signature", "signature"))),
    Kind("frame", "frames.json", "Frame", "Frames", Frame, _dump_frame, _load_frame, _reduct_refs("frame")),
    Kind("model", "models.json", "PLTS Model", "PLTS Models", Model, _dump_model, _load_model,
         _reduct_refs("model")),
    Kind("filtered_model", "filtered_models.json", "Filtered Model", "Filtered Models", FilteredModel,
         _dump_filtered, _load_filtered, _fields(("model", "model"), ("twist_filter", "twist_filter"))),
    Kind("frame_morphism", "frame_morphisms.json", "Frame Morphism", "Frame Morphisms", FrameMorphism,
         _dump_morphism, _morphism_loader(FrameMorphism, "frame"), _fields(("frame", "source"), ("frame", "target"))),
    Kind("model_morphism", "model_morphisms.json", "Model Morphism", "Model Morphisms", ModelMorphism,
         _dump_morphism, _morphism_loader(ModelMorphism, "model"), _fields(("model", "source"), ("model", "target"))),
]

KIND_BY_KEY: Dict[str, Kind] = {k.key: k for k in KINDS}
