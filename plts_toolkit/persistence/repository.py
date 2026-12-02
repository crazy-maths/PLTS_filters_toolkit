"""The store of everything saved on disk, addressed by (kind, name).

Loading is lazy: `load()` only reads the JSON entries. An object is built the
first time it is requested (with its dependencies) and then cached, so a lattice
shared by several models is a single Python object, and opening the app costs
nothing even with thousands of saved objects.
"""

from __future__ import annotations

import json
import os
import tempfile
from typing import Any, Dict, List, Optional, Set

from plts_toolkit.core.errors import ValidationError
from plts_toolkit.persistence.schema import KIND_BY_KEY, KINDS, SCHEMA_VERSION, Kind, Ref


class RepositoryError(ValueError):
    pass


def dumps(data: Any) -> str:
    """JSON where short values stay on one line, so relations stay readable."""
    def fmt(x: Any, ind: int) -> str:
        flat = json.dumps(x, ensure_ascii=False)
        if not isinstance(x, (dict, list)) or len(flat) <= 80:
            return flat
        pad, inner = " " * ind, " " * (ind + 2)
        if isinstance(x, dict):
            items = [f"{inner}{json.dumps(k, ensure_ascii=False)}: {fmt(v, ind + 2)}" for k, v in x.items()]
            return "{\n" + ",\n".join(items) + "\n" + pad + "}"
        return "[\n" + ",\n".join(inner + fmt(e, ind + 2) for e in x) + "\n" + pad + "]"
    return fmt(data, 0) + "\n"


def write_json_atomic(path: str, data: Any) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path), suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(dumps(data))
        os.replace(tmp, path)
    except BaseException:
        os.unlink(tmp)
        raise


def _detail(e: Exception) -> str:
    return "; ".join(e.errors) if isinstance(e, ValidationError) else str(e)


class Repository:
    def __init__(self, directory: str):
        self.directory = directory
        self._raw: Dict[str, Dict[str, dict]] = {k.key: {} for k in KINDS}
        self._extra: Dict[str, List[dict]] = {k.key: [] for k in KINDS}   # unreadable/duplicate entries, kept
        self._cache: Dict[str, Dict[str, Any]] = {k.key: {} for k in KINDS}
        self._building: Set[Ref] = set()

    # ------------------------------------------------------------------ files
    def _path(self, kind: Kind) -> str:
        return os.path.join(self.directory, kind.filename)

    def _write(self, kind: Kind) -> None:
        entries = list(self._raw[kind.key].values()) + self._extra[kind.key]
        write_json_atomic(self._path(kind), {"version": SCHEMA_VERSION, kind.key + "s": entries})

    def load(self) -> List[str]:
        """Reads the index of every file (no objects are built). Returns file-level problems."""
        problems: List[str] = []
        for kind in KINDS:
            for store in (self._raw, self._extra, self._cache):
                store[kind.key].clear()
            path = self._path(kind)
            if not os.path.exists(path) or os.path.getsize(path) == 0:
                continue
            try:
                with open(path, encoding="utf-8") as f:
                    data = json.load(f)
                if data.get("version") != SCHEMA_VERSION:
                    raise RepositoryError(f"not schema version {SCHEMA_VERSION}; run the migration")
            except (OSError, ValueError) as e:
                problems.append(f"{kind.filename}: {e}")
                continue
            for d in data.get(kind.key + "s", []):
                name = d.get("name") if isinstance(d, dict) else None
                if not name or name in self._raw[kind.key]:
                    self._extra[kind.key].append(d)
                    problems.append(f"{kind.filename}: entry {'without a name' if not name else repr(name)} "
                                    f"{'' if not name else 'is a duplicate '}was skipped.")
                else:
                    self._raw[kind.key][name] = d
        return problems

    # ------------------------------------------------------------------ query
    def has(self, kind: str, name: str) -> bool:
        return name in self._raw[kind]

    def names(self, kind: str) -> List[str]:
        return sorted(self._raw[kind], key=str.casefold)

    def entry(self, kind: str, name: str) -> dict:
        try:
            return self._raw[kind][name]
        except KeyError:
            raise RepositoryError(f"No {KIND_BY_KEY[kind].title.lower()} named '{name}'.") from None

    def is_loaded(self, kind: str, name: str) -> bool:
        return name in self._cache[kind]

    def get(self, kind: str, name: str) -> Any:
        """The object, built (with its dependencies) on first use."""
        if name in self._cache[kind]:
            return self._cache[kind][name]
        d = self.entry(kind, name)
        key = (kind, name)
        if key in self._building:
            raise RepositoryError(f"'{name}' depends on itself.")
        self._building.add(key)
        try:
            obj = KIND_BY_KEY[kind].load(d, self.get)
        except (ValueError, KeyError, TypeError) as e:  # RepositoryError is a ValueError: chain the context
            raise RepositoryError(f"{KIND_BY_KEY[kind].title} '{name}' could not be loaded: {_detail(e)}") from e
        finally:
            self._building.discard(key)
        self._cache[kind][name] = obj
        return obj

    def validate_all(self) -> List[str]:
        """Builds every object; returns the problems found (used after a migration)."""
        problems = []
        for kind in KINDS:
            for name in self.names(kind.key):
                try:
                    self.get(kind.key, name)
                except RepositoryError as e:
                    problems.append(str(e))
        return problems

    def refs(self, kind: str, name: str) -> List[Ref]:
        return KIND_BY_KEY[kind].refs(self.entry(kind, name))

    def dependencies(self, kind: str, name: str) -> List[Ref]:
        """All transitive dependencies, each listed after the ones it needs."""
        order: List[Ref] = []

        def visit(ref: Ref):
            for dep in self.refs(*ref):
                if dep not in order and self.has(*dep):
                    visit(dep)
                    order.append(dep)
        visit((kind, name))
        return order

    def dependents(self, kind: str, name: str) -> List[Ref]:
        return [(k.key, n) for k in KINDS for n, d in self._raw[k.key].items() if (kind, name) in k.refs(d)]

    def kind_of(self, obj: Any) -> str:
        for k in reversed(KINDS):  # ModelMorphism before FrameMorphism
            if isinstance(obj, k.cls):
                return k.key
        raise TypeError(f"Cannot store objects of type {type(obj).__name__}.")

    # ---------------------------------------------------- compatibility (no building)
    def signature_of(self, kind: str, name: str) -> Optional[str]:
        """Signature name of a frame or model, read from the stored entries."""
        d = self.entry(kind, name)
        r = d.get("reduct_of")
        if r:
            return self.entry("signature_morphism", r["signature_morphism"])["source"]
        return d["signature"] if kind == "frame" else self.signature_of("frame", d["frame"])

    def lattice_of(self, kind: str, name: str) -> Optional[str]:
        """Base lattice name of a twist structure, filter, frame or model."""
        d = self.entry(kind, name)
        if kind in ("lattice_filter", "twist_structure"):
            return d["lattice"]
        if kind == "twist_filter":
            return self.lattice_of("twist_structure", d["twist_structure"])
        r = d.get("reduct_of")
        if r:
            return self.lattice_of(kind, r[kind])
        if kind == "frame":
            return self.lattice_of("twist_structure", d["twist_structure"])
        return self.lattice_of("frame", d["frame"])

    # ----------------------------------------------------------------- change
    def _invalidate(self, kind: str, name: str) -> None:
        """Drops cached objects built on (kind, name), so they are rebuilt on next use."""
        for dep in self.dependents(kind, name):
            if self._cache[dep[0]].pop(dep[1], None) is not None:
                self._invalidate(*dep)

    def add(self, obj: Any, replace: bool = False) -> str:
        kind = KIND_BY_KEY[self.kind_of(obj)]
        if not replace and self.has(kind.key, obj.name):
            raise RepositoryError(f"A {kind.title.lower()} named '{obj.name}' already exists.")
        d = kind.dump(obj)
        for ref_kind, ref_name in kind.refs(d):
            if not self.has(ref_kind, ref_name):
                raise RepositoryError(f"{kind.title} '{obj.name}' depends on {KIND_BY_KEY[ref_kind].title.lower()} "
                                      f"'{ref_name}', which is not saved.")
        self._raw[kind.key][obj.name] = d
        self._cache[kind.key][obj.name] = obj
        if replace:
            self._invalidate(kind.key, obj.name)
        self._write(kind)
        return kind.key

    def remove(self, kind: str, name: str) -> None:
        self.entry(kind, name)
        deps = self.dependents(kind, name)
        if deps:
            listing = ", ".join(f"{KIND_BY_KEY[k].title.lower()} '{n}'" for k, n in deps)
            raise RepositoryError(f"Cannot delete '{name}': it is used by {listing}.")
        del self._raw[kind][name]
        self._cache[kind].pop(name, None)
        self._write(KIND_BY_KEY[kind])

    def save_all(self) -> None:
        """Rewrites every file; entries that were built are rewritten in canonical form."""
        for kind in KINDS:
            for name, obj in self._cache[kind.key].items():
                self._raw[kind.key][name] = kind.dump(obj)
            self._write(kind)
