"""Application operations on top of the repository.

The repository is everything saved on disk. The *session* is the subset the user
has loaded to work with; only it is shown in the Project Explorer. Rules such as
"a new lattice filter gets a twist filter for every twist structure on that
lattice" live here instead of inside the window code.
"""

from __future__ import annotations

from typing import Any, Dict, List

from plts_toolkit.core.algebra import Chain, Lattice, LatticeFilter, PrimeFilter, ThresholdFilter, TwistFilter, TwistStructure
from plts_toolkit.core.errors import ValidationError
from plts_toolkit.persistence import KINDS, Repository
from plts_toolkit.persistence.schema import Ref
from plts_toolkit.services.logging_service import get_logger

logger = get_logger("Workspace")


def twist_filter_name(lattice_filter: str, twist: str) -> str:
    return f"{lattice_filter}_twist_{twist}"


class Workspace:
    def __init__(self, repo: Repository):
        self.repo = repo
        self._session: Dict[str, Dict[str, None]] = {k.key: {} for k in KINDS}  # ordered sets

    # --------------------------------------------------------------- session
    def session_names(self, kind: str) -> List[str]:
        return sorted(self._session[kind], key=str.casefold)

    def is_open(self, kind: str, name: str) -> bool:
        return name in self._session[kind]

    def open(self, kind: str, name: str, with_dependencies: bool = False) -> List[Ref]:
        """Adds an object (and optionally what it depends on) to the session.
        Builds it, so an invalid object raises instead of appearing. Returns what was added."""
        self.repo.get(kind, name)
        refs = (self.repo.dependencies(kind, name) if with_dependencies else []) + [(kind, name)]
        added = [r for r in refs if r[1] not in self._session[r[0]]]
        for k, n in added:
            self._session[k][n] = None
        return added

    def close(self, kind: str, name: str) -> None:
        self._session[kind].pop(name, None)

    def close_all(self) -> None:
        for names in self._session.values():
            names.clear()

    def prune(self) -> None:
        """Forgets session entries that no longer exist on disk (after a reload)."""
        for kind, names in self._session.items():
            for n in [n for n in names if not self.repo.has(kind, n)]:
                del names[n]

    # ------------------------------------------------------------- creation
    def create(self, obj: Any) -> List[str]:
        """Saves a new object, opens it in the session and creates what derives from it.
        Returns notes on what was derived (or why not)."""
        kind = self.repo.add(obj)
        self._session[kind][obj.name] = None
        logger.info(f"Created {kind} '{obj.name}'.")
        notes: List[str] = []
        if isinstance(obj, Lattice):
            notes += self._top_filter(obj)
        elif isinstance(obj, PrimeFilter):
            for t in self.repo.names("twist_structure"):
                if self.repo.lattice_of("twist_structure", t) == obj.lattice.name:
                    notes += self._twist_filter(self.repo.get("twist_structure", t), obj)
        elif isinstance(obj, TwistStructure):
            for f in self.repo.names("lattice_filter"):
                if self.repo.lattice_of("lattice_filter", f) == obj.lattice.name:
                    notes += self._twist_filter(obj, self.repo.get("lattice_filter", f))
        return notes

    def _top_filter(self, L: Lattice) -> List[str]:
        name = f"Top {L.name}"
        if self.repo.has("lattice_filter", name):
            return []
        try:
            if isinstance(L, Chain):
                F = ThresholdFilter(name, L, L.top)   # {x : x ≥ top} = {top}, prime on any chain
            else:
                F = LatticeFilter(name, L, {L.top})
        except ValidationError:
            return [f"No filter '{name}' was created: {{{L.top}}} is not a prime filter of '{L.name}'."]
        self.repo.add(F)  # a new lattice has no twist structures yet, so nothing cascades
        return [f"Saved lattice filter '{name}' (use Load to show it)."]

    def _twist_filter(self, T: TwistStructure, F: PrimeFilter) -> List[str]:
        name = twist_filter_name(F.name, T.name)
        if self.repo.has("twist_filter", name):
            return []
        self.repo.add(TwistFilter(name, T, F))
        return [f"Saved twist filter '{name}' (use Load to show it)."]

    # ---------------------------------------------------------------- edits
    def replace(self, obj: Any) -> None:
        """Saves a new version of an object; objects built on it are rebuilt on next use."""
        self.repo.add(obj, replace=True)
        logger.info(f"Replaced '{obj.name}'.")

    def delete(self, kind: str, name: str) -> None:
        self.repo.remove(kind, name)
        self.close(kind, name)
        logger.info(f"Deleted {kind} '{name}'.")

    # -------------------------------------------------------------- queries
    def twist_filters_on(self, lattice: str) -> List[str]:
        return [n for n in self.repo.names("twist_filter") if self.repo.lattice_of("twist_filter", n) == lattice]
