"""Signatures Σ = (Prop, Act) and signature morphisms σ = (f, g)."""

from __future__ import annotations

from typing import Dict, FrozenSet, Iterable, List, Mapping, Optional

from plts_toolkit.core.errors import ValidationError, raise_if

RESERVED = {"0", "1", "TOP", "BOT"}


def identifier_error(kind: str, s: str) -> Optional[str]:
    """Propositions and actions must be identifiers the formula parser can read."""
    if not s or not all(ch.isalnum() or ch == "_" for ch in s):
        return f"{kind} '{s}' must be non-empty and use only letters, digits and '_'."
    if s.upper() in RESERVED:
        return f"{kind} '{s}' is reserved for a constant."
    return None


class Signature:
    """Σ = (Prop, Act): a set of propositions and a set of actions."""

    def __init__(self, name: str, propositions: Iterable[str], actions: Iterable[str]):
        self.name = name
        self.propositions: FrozenSet[str] = frozenset(propositions)
        self.actions: FrozenSet[str] = frozenset(actions)
        errors = [e for p in sorted(self.propositions) if (e := identifier_error("Proposition", p))]
        errors += [e for a in sorted(self.actions) if (e := identifier_error("Action", a))]
        raise_if(errors)

    def __eq__(self, other: object) -> bool:
        return (isinstance(other, Signature) and self.name == other.name
                and self.propositions == other.propositions and self.actions == other.actions)

    def __hash__(self) -> int:
        return hash((self.name, self.propositions, self.actions))

    def __repr__(self) -> str:
        return f"Signature({self.name!r}, props={sorted(self.propositions)}, acts={sorted(self.actions)})"


class SignatureMorphism:
    """σ = (f, g): Σ → Σ' with f: Prop → Prop' and g: Act → Act' total functions."""

    def __init__(self, name: str, source: Signature, target: Signature,
                 prop_map: Mapping[str, str], act_map: Mapping[str, str]):
        self.name = name
        self.source = source
        self.target = target
        self.prop_map: Dict[str, str] = dict(prop_map)
        self.act_map: Dict[str, str] = dict(act_map)
        raise_if(self._errors())

    def _errors(self) -> List[str]:
        errors = []
        for kind, dom, cod, m in (("Proposition", self.source.propositions, self.target.propositions, self.prop_map),
                                  ("Action", self.source.actions, self.target.actions, self.act_map)):
            for x in sorted(dom):
                if not m.get(x):
                    errors.append(f"{kind} '{x}' has no image.")
                elif m[x] not in cod:
                    errors.append(f"{kind} '{x}' ↦ '{m[x]}', which is not in '{self.target.name}'.")
            for x in sorted(set(m) - dom):
                errors.append(f"{kind} '{x}' is mapped but is not in '{self.source.name}'.")
        return errors

    def prop(self, p: str) -> str:
        return self.prop_map[p]

    def act(self, a: str) -> str:
        return self.act_map[a]

    @classmethod
    def identity(cls, sig: Signature, name: Optional[str] = None) -> "SignatureMorphism":
        return cls(name or f"id_{sig.name}", sig, sig,
                   {p: p for p in sig.propositions}, {a: a for a in sig.actions})

    def then(self, other: "SignatureMorphism", name: Optional[str] = None) -> "SignatureMorphism":
        """Composition  other ∘ self : Σ → Σ''."""
        if other.source != self.target:
            raise ValidationError([f"Cannot compose: '{self.name}' ends at '{self.target.name}' "
                                   f"but '{other.name}' starts at '{other.source.name}'."])
        return SignatureMorphism(
            name or f"{other.name}∘{self.name}", self.source, other.target,
            {p: other.prop(q) for p, q in self.prop_map.items()},
            {a: other.act(b) for a, b in self.act_map.items()})

    def __repr__(self) -> str:
        return f"SignatureMorphism({self.name!r}: {self.source.name} → {self.target.name})"
