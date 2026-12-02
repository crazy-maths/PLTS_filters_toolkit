"""Migrates the version-1 JSON files to schema version 2.

Version 1 stored states globally (worlds.json, each with its own valuation) and
models without a signature or initial state. Version 2 introduces signatures and
weighted frames; a model is a frame plus a valuation. For every old model this
creates a signature, a frame and a model with the same name.

    python -m persistence.migrate [data_dir]

The original files are copied to <data_dir>/backup_v1/ first.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import sys
from ast import literal_eval
from typing import Dict, List, Tuple

from plts_toolkit.persistence.repository import Repository, write_json_atomic
from plts_toolkit.persistence.schema import KIND_BY_KEY, SCHEMA_VERSION

V1_ONLY_FILES = ["worlds.json", "morphisms.json"]


def _read(directory: str, filename: str, key: str) -> List[dict]:
    path = os.path.join(directory, filename)
    if not os.path.exists(path) or os.path.getsize(path) == 0:
        return []
    with open(path, encoding="utf-8") as f:
        return json.load(f).get(key, [])


def is_v1(directory: str) -> bool:
    path = os.path.join(directory, "lattices.json")
    if not os.path.exists(path):
        return False
    with open(path, encoding="utf-8") as f:
        return json.load(f).get("version") != SCHEMA_VERSION


def _pair(value) -> Tuple[str, str]:
    v = literal_eval(value) if isinstance(value, str) else value
    if not isinstance(v, (tuple, list)) or len(v) != 2:
        raise ValueError(f"not a pair: {value!r}")
    return (str(v[0]), str(v[1]))


def _choose_initial(state_names: List[str]) -> str:
    """v1 had no initial state: prefer names like 'start', 'init', '*0', else the first alphabetically."""
    for pattern in (r"start|init", r"0$"):
        hits = sorted(n for n in state_names if re.search(pattern, n, re.IGNORECASE))
        if hits:
            return hits[0]
    return sorted(state_names)[0]


def convert(directory: str) -> Tuple[Dict[str, List[dict]], List[str]]:
    """Builds the version-2 entries per kind, plus notes for the user."""
    notes: List[str] = []
    out: Dict[str, List[dict]] = {k: [] for k in KIND_BY_KEY}

    for d in _read(directory, "lattices.json", "lattices"):
        implication = [[*literal_eval(k), v] for k, v in d.get("implication_map", {}).items()]
        out["lattice"].append({"name": d["name"], "elements": d["elements"], "order": d["relations"],
                               "implication": implication})
    for d in _read(directory, "lattice_filters.json", "lattice_filters"):
        out["lattice_filter"].append({"name": d["name"], "lattice": d["lattice_name"],
                                      "elements": d["filter_elements"]})
    twist_lattice = {}
    for d in _read(directory, "twist_structures.json", "twist_structures"):
        out["twist_structure"].append({"name": d["name"], "lattice": d["lattice_name"]})
        twist_lattice[d["name"]] = d["lattice_name"]
    for d in _read(directory, "twist_filters.json", "twist_filters"):
        out["twist_filter"].append({"name": d["name"], "twist_structure": d["twist_name"],
                                    "lattice_filter": d["lattice_filter_name"]})

    lattices = {d["name"]: d for d in _read(directory, "lattices.json", "lattices")}
    worlds = {w["world_name"]: w for w in _read(directory, "worlds.json", "worlds")}
    signatures: Dict[Tuple[frozenset, frozenset], str] = {}
    initial_of: Dict[str, str] = {}

    for m in _read(directory, "models.json", "models"):
        name, ts = m["model_name"], m["twist_structure_name"]
        top = bottom = None
        if ts in twist_lattice and twist_lattice[ts] in lattices:
            lat = lattices[twist_lattice[ts]]
            below = {a for a, b in lat["relations"] if a != b}
            above = {b for a, b in lat["relations"] if a != b}
            top_lat = next(iter(set(lat["elements"]) - below), None)
            bot_lat = next(iter(set(lat["elements"]) - above), None)
            top, bottom = (top_lat, bot_lat), (bot_lat, top_lat)

        rels = m.get("accessibility_relations", {})
        props, acts = frozenset(m.get("props", [])), frozenset(rels)
        sig = signatures.setdefault((props, acts), name)
        if sig == name:
            out["signature"].append({"name": name, "propositions": sorted(props), "actions": sorted(acts)})
        else:
            notes.append(f"Model '{name}' reuses signature '{sig}' (same propositions and actions).")

        state_names = list(m.get("worlds", []))
        missing = [s for s in state_names if s not in worlds]
        if missing:
            notes.append(f"Model '{name}': states not found in worlds.json were dropped: {', '.join(missing)}.")
            state_names = [s for s in state_names if s in worlds]
        initial = _choose_initial(state_names)
        initial_of[name] = initial
        notes.append(f"Model '{name}': initial state set to '{initial}' (v1 had none); please check it.")

        transitions = []
        for act, src_map in rels.items():
            for src, tgts in src_map.items():
                items = tgts.items() if isinstance(tgts, dict) else ((t, top) for t in tgts)
                for tgt, wt in items:
                    wt = _pair(wt)
                    if src in state_names and tgt in state_names and wt != bottom:
                        transitions.append([act, src, tgt, list(wt)])
        out["frame"].append({
            "name": name, "description": f"Frame of model '{name}' (migrated from v1).",
            "signature": sig, "twist_structure": ts,
            "states": [{"name": s, "short": worlds[s].get("short_world_name") or s} for s in state_names],
            "initial_state": initial, "transitions": transitions,
        })

        valuation: Dict[str, Dict[str, list]] = {}
        for s in state_names:
            for p, val in worlds[s].get("assignments", {}).items():
                if p not in props:
                    notes.append(f"Model '{name}': state '{s}' assigns '{p}', which is not a proposition "
                                 f"of the model; dropped.")
                    continue
                pair = _pair(val)
                if pair != bottom:
                    valuation.setdefault(s, {})[p] = list(pair)
            for p in sorted(props - set(worlds[s].get("assignments", {}))):
                notes.append(f"Model '{name}': '{p}' had no value at '{s}'; it is now bottom.")
        out["model"].append({"name": name, "description": m.get("description", ""), "frame": name,
                             "valuation": valuation})

    for d in _read(directory, "filtered_models.json", "filtered_models"):
        out["filtered_model"].append({"name": d["filtered_model_name"], "description": d.get("description", ""),
                                      "model": d["base_model_name"], "twist_filter": d["twist_filter_name"]})
    for d in _read(directory, "morphisms.json", "morphisms"):
        out["model_morphism"].append({"name": d["name"], "description": d.get("description", ""),
                                      "source": d["source_model"], "target": d["target_model"],
                                      "preserve_initial": False, "mapping": d["mapping"]})
        notes.append(f"Morphism '{d['name']}': v1 did not require initial states to be preserved, "
                     f"so 'preserve_initial' is false.")
    return out, notes


def migrate(directory: str) -> List[str]:
    if not is_v1(directory):
        return ["Data is already at schema version 2; nothing to do."]
    backup = os.path.join(directory, "backup_v1")
    if not os.path.exists(backup):
        os.makedirs(backup)
        for f in os.listdir(directory):
            if f.endswith(".json"):
                shutil.copy2(os.path.join(directory, f), backup)

    entries, notes = convert(directory)
    for key, items in entries.items():
        kind = KIND_BY_KEY[key]
        write_json_atomic(os.path.join(directory, kind.filename), {"version": SCHEMA_VERSION, key + "s": items})
    for f in V1_ONLY_FILES:
        path = os.path.join(directory, f)
        if os.path.exists(path):
            os.remove(path)

    repo = Repository(directory)
    problems = repo.load() + repo.validate_all()  # builds everything, checking the old implication tables
    repo.save_all()  # rewrite in canonical form (implication tables are computed, not stored)
    return notes + [f"PROBLEM: {p}" for p in problems] + [f"Original files backed up in {backup}."]


if __name__ == "__main__":
    from plts_toolkit.config.config import JSON_DIR
    for line in migrate(sys.argv[1] if len(sys.argv) > 1 else JSON_DIR):
        print(line)
