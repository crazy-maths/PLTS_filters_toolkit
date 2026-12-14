"""Matplotlib figures for the mathematical objects.

Functions return a `matplotlib.figure.Figure` and never call pyplot, so the UI
decides how to show them (embedded in a Qt window).
"""

from __future__ import annotations

import math
import re
from collections import defaultdict
from functools import lru_cache
from typing import Dict, Hashable, List, Optional, Sequence, Tuple

import networkx as nx
from matplotlib.figure import Figure
from matplotlib.mathtext import MathTextParser
from matplotlib.patches import PathPatch, Polygon
from matplotlib.path import Path

from plts_toolkit.core.algebra import Chain, Lattice, PrimeFilter, ThresholdFilter, TwistFilter, TwistStructure, pair_str
from plts_toolkit.core.institution import FilteredModel, Frame, FrameMorphism, Model, ModelMorphism
from plts_toolkit.core.latex import tex_element, tex_name, tex_pair

_MATH_PARSER = MathTextParser("path")
_NICEFRAC = re.compile(r"\\nicefrac\{([^{}]*)\}\{([^{}]*)\}")


@lru_cache(maxsize=20_000)
def mt(tex: str, fallback: str) -> str:
    """A label typeset by matplotlib's mathtext ($…$), or the plain fallback if mathtext cannot parse it."""
    tex = _NICEFRAC.sub(r"{}^{\1}/{}_{\2}", tex.replace(r"\tfrac", r"\frac")).replace(r"\pmodels", r"\models^{P}")
    try:
        _MATH_PARSER.parse(f"${tex}$")
        return f"${tex}$"
    except Exception:  # noqa: BLE001 - any unusual name: show it as plain text
        return fallback


def mt_pair(p) -> str:
    return mt(tex_pair(p), pair_str(p))


def mt_element(e: str) -> str:
    return mt(tex_element(e), e)


NODE_SIZE = 2200
NODE_COLOR = "#A0CBE2"
FILTER_COLOR = "#FFB74D"     # elements of the chosen filter
FILTER_EDGE = "#E65100"
EDGE_COLOR = "#555555"
MAX_DRAWN_STATES = 150  # larger structures are drawn around the initial state (or the first state)


# ------------------------------------------------------------------ Hasse
def _hasse_layout(nodes: Sequence[Hashable], covers: Sequence[Tuple[Hashable, Hashable]]) -> Dict:
    """Layered layout: rank = longest chain from a minimal element; barycentre ordering per layer."""
    preds = defaultdict(list)
    for a, b in covers:
        preds[b].append(a)
    rank: Dict = {}

    def r(n):
        if n not in rank:
            rank[n] = 1 + max((r(p) for p in preds[n]), default=-1)
        return rank[n]

    for n in nodes:
        r(n)
    layers = defaultdict(list)
    for n in nodes:
        layers[rank[n]].append(n)
    x: Dict = {}
    for level in sorted(layers):
        row = layers[level]
        row.sort(key=lambda n: (sum(x[p] for p in preds[n]) / len(preds[n]) if preds[n] else 0, str(n)))
        for i, n in enumerate(row):
            x[n] = (i - (len(row) - 1) / 2) * 1.5
    return {n: (x[n], rank[n]) for n in nodes}


def _filter_test(obj, flt):
    """Membership in the chosen filter, for elements of `obj`. On a twist structure a prime filter F of its
    lattice stands for the designated set F × A, like the twist filter it induces."""
    if flt is None:
        return None
    if isinstance(obj, TwistStructure) and isinstance(flt, PrimeFilter):
        return lambda p: p[0] in flt
    return lambda x: x in flt


def _title(base: str, flt) -> str:
    return f"{base}, filter {flt.name}" if flt is not None else base


def hasse_figure(obj, flt=None) -> Figure:
    """Hasse diagram; the elements of the filter `flt` (a prime filter, or on a twist structure also a
    twist filter) are painted in a second colour."""
    if isinstance(obj, Lattice):
        nodes, covers, label, plain = list(obj.elements), obj.covers(), mt_element, str
        title = f"Lattice {obj.name}"
    elif isinstance(obj, TwistStructure):
        nodes, covers, label, plain = list(obj.elements), obj.truth_covers(), mt_pair, pair_str
        title = f"Twist structure {obj.name}"
    else:
        raise TypeError(f"No Hasse diagram for {type(obj).__name__}.")
    pos = _hasse_layout(nodes, covers)
    fig = Figure(figsize=(7, 8))
    ax = fig.add_subplot()
    G = nx.DiGraph(covers)
    G.add_nodes_from(nodes)
    labels = {n: label(n) for n in nodes}
    size = 900 + 220 * max(len(plain(n)) for n in nodes)
    nx.draw_networkx_edges(G, pos, ax=ax, arrows=False, width=1.5, edge_color="gray")
    inside = _filter_test(obj, flt)
    marked = [n for n in nodes if inside and inside(n)]
    rest = [n for n in nodes if n not in set(marked)]
    nx.draw_networkx_nodes(G, pos, ax=ax, nodelist=rest, node_size=size, node_color=NODE_COLOR, edgecolors="black")
    if marked:
        nx.draw_networkx_nodes(G, pos, ax=ax, nodelist=marked, node_size=size, node_color=FILTER_COLOR,
                               edgecolors=FILTER_EDGE, linewidths=2.5)
    nx.draw_networkx_labels(G, pos, ax=ax, labels=labels, font_size=10, font_weight="bold")
    ax.set_title(_title(title, flt))
    ax.axis("off")
    fig.tight_layout()
    return fig


# ------------------------------------------------------- infinite structures
def _diamond(ax, corners, labels, fill: str) -> None:
    """A filled rhombus: corners = bottom, right, top, left (as (x, y))."""
    ax.add_patch(Polygon(corners, closed=True, facecolor=fill, edgecolor="black", linewidth=1.5, alpha=0.6))
    offsets = [(0, -0.09, "center", "top"), (0.06, 0, "left", "center"), (0, 0.09, "center", "bottom"),
               (-0.06, 0, "right", "center")]
    for (x, y), text, (dx, dy, ha, va) in zip(corners, labels, offsets):
        ax.plot([x], [y], "o", color="black")
        ax.text(x + dx, y + dy, text, ha=ha, va=va, fontsize=11, fontweight="bold")


def _threshold(flt) -> Optional[Tuple[float, ThresholdFilter]]:
    """(position of the bound in [0, 1], the threshold filter) for a threshold filter, or None."""
    F = flt.lattice_filter if isinstance(flt, TwistFilter) else flt
    if not isinstance(F, ThresholdFilter):
        return None
    L = F.lattice
    try:
        lo, hi = float(L.key(L.bottom)), float(L.key(L.top))
        return (float(L.key(F.bound)) - lo) / (hi - lo), F
    except (TypeError, ValueError, ZeroDivisionError, OverflowError):
        return None


def continuum_figure(obj, flt=None) -> Optional[Figure]:
    """Pictures of infinite structures: an interval is a segment, the twist structure over it is the
    square A × A turned so that truth goes up. A threshold filter is painted in a second colour."""
    fig = Figure(figsize=(7, 7))
    ax = fig.add_subplot()
    th = _threshold(flt) if flt is not None else None
    if isinstance(obj, Chain):
        ax.plot([0, 0], [0, 1], color="#0a5fc2", linewidth=6, solid_capstyle="round")
        if th:
            c, F = th
            ax.plot([0, 0], [c, 1], color=FILTER_COLOR, linewidth=10, solid_capstyle="butt", zorder=2)
            if 0.05 < c < 0.95:
                ax.text(0.06, c, F.bound, va="center", fontsize=12, fontweight="bold", color=FILTER_EDGE)
        for y, text in ((0, obj.bottom), (1, obj.top)):
            ax.plot([0], [y], "o", color="black", markersize=9, zorder=4)
            ax.text(0.06, y, text, va="center", fontsize=12, fontweight="bold")
        if th:  # the bound, on top: filled when it belongs to the filter
            ax.plot([0], [th[0]], "o", markersize=15, markeredgewidth=3, zorder=5,
                    markerfacecolor="white" if th[1].strict else FILTER_COLOR, markeredgecolor=FILTER_EDGE)
        ax.set_xlim(-0.5, 0.8)
        ax.set_ylim(-0.15, 1.15)
        ax.set_title(_title(f"Lattice {obj.name}", flt))
    elif isinstance(obj, TwistStructure) and isinstance(obj.lattice, Chain):
        L = obj.lattice
        b, t = L.bottom, L.top
        _diamond(ax, [(0, -1), (1, 0), (0, 1), (-1, 0)],
                 [mt_pair((b, t)), mt_pair((t, t)), mt_pair((t, b)), mt_pair((b, b))],
                 "#cfe2fb")
        if th:  # designated: t ≥ c (or > c); (t, f) sits at x = t + f - 1, y = t - f
            c = th[0]
            ax.add_patch(Polygon([(c - 1, c), (0, 1), (1, 0), (c, c - 1)], closed=True, facecolor=FILTER_COLOR,
                                 edgecolor=FILTER_EDGE, linewidth=2, alpha=0.75,
                                 linestyle="--" if th[1].strict else "-", zorder=2))
            ax.plot([c - 1, c], [c, c - 1], color=FILTER_EDGE, linewidth=5, solid_capstyle="round", zorder=3,
                    linestyle=(0, (2, 1.5)) if th[1].strict else "-")  # the line t = c
        ax.set_xlim(-2.4, 2.4)
        ax.set_ylim(-1.3, 1.3)
        ax.set_title(_title(f"Twist structure {obj.name}", flt))
    else:
        return None
    ax.set_aspect("equal")
    ax.axis("off")
    fig.tight_layout()
    return fig


# --------------------------------------------------------------- PLTS graphs
def _edge_label(ax, x: float, y: float, text: str, color: str = "darkblue", fontsize: int = 8) -> None:
    ax.text(x, y, text, ha="center", va="center", fontsize=fontsize, color=color, zorder=3,
            bbox=dict(facecolor="white", edgecolor="lightgray", alpha=0.9, boxstyle="round,pad=0.2"))


def _self_loop(ax, x: float, y: float, text: str, color: str = EDGE_COLOR, label_color: str = "darkblue",
               size: float = 0.3) -> None:
    dx, dy = size, size * 0.9
    path = Path([(x, y), (x + dx, y + dy), (x - dx, y + dy), (x, y)],
                [Path.MOVETO, Path.CURVE4, Path.CURVE4, Path.CURVE4])
    ax.add_patch(PathPatch(path, edgecolor=color, linewidth=1.4, facecolor="none", zorder=1.5))
    _edge_label(ax, x, y + dy * 0.75, text, label_color)


def _draw_edges(ax, G, pos, edges: Dict[Tuple[str, str], List[str]], color: str = EDGE_COLOR,
                label_color: str = "darkblue") -> None:
    for (u, v), labels in edges.items():
        text = "\n".join(labels)
        (x1, y1), (x2, y2) = pos[u], pos[v]
        if u == v:
            _self_loop(ax, x1, y1, text, color, label_color)
            continue
        rad = 0.2 if (v, u) in edges else 0.0
        nx.draw_networkx_edges(G, pos, ax=ax, edgelist=[(u, v)], connectionstyle=f"arc3,rad={rad}",
                               arrowstyle="-|>", arrowsize=20, edge_color=color, width=1.5, node_size=NODE_SIZE)
        dist = math.hypot(x2 - x1, y2 - y1) or 1.0
        off = rad * dist * 0.6
        _edge_label(ax, (x1 + x2) / 2 + (y2 - y1) / dist * off, (y1 + y2) / 2 - (x2 - x1) / dist * off,
                    text, label_color)


def visible_states(obj, limit: int = MAX_DRAWN_STATES) -> List:
    """All states, or the `limit` states closest to the initial state, or to the first state when there is
    none (breadth-first, any action)."""
    if len(obj.worlds) <= limit:
        return list(obj.worlds)
    succ = defaultdict(list)
    for t in obj.transitions():
        succ[t[1]].append(t[2])
    start = obj.initial_world or obj.worlds[0]
    seen, queue = {start: None}, [start]
    for w in queue:
        for v in succ[w]:
            if v not in seen and len(seen) < limit:
                seen[v] = None
                queue.append(v)
    for w in obj.worlds:  # disconnected: fill up with the remaining states in order
        if len(seen) >= limit:
            break
        seen.setdefault(w, None)
    return list(seen)


def _structure_edges(obj, prefix: str = "", shown=None) -> Dict[Tuple[str, str], List[str]]:
    edges: Dict[Tuple[str, str], List[str]] = defaultdict(list)
    shown = set(obj.worlds if shown is None else shown)
    for t in obj.transitions():
        a, w, v = t[0], t[1], t[2]
        if w in shown and v in shown:
            text = (mt(tex_name(a), a) if isinstance(obj, FilteredModel)
                    else mt(tex_name(a) + r":\ " + tex_pair(t[3]), f"{a}: {pair_str(t[3])}"))
            edges[(prefix + w.short_name, prefix + v.short_name)].append(text)
    return edges


def _state_notes(obj) -> Dict[str, str]:
    """Text under each state of a filtered model: the propositions it satisfies. Models and frames are
    drawn without notes (the valuation is listed in the details panel, not in the drawing)."""
    if isinstance(obj, FilteredModel):
        return {w.short_name: ", ".join(sorted(obj.true_propositions(w))) for w in obj.worlds
                if obj.true_propositions(w)}
    return {}


def _layout(obj, prefix: str = "", dx: float = 0.0, k: float = 3.0, shown=None) -> Dict[str, Tuple[float, float]]:
    shown = obj.worlds if shown is None else shown
    G = nx.DiGraph()
    G.add_nodes_from(w.short_name for w in shown)
    G.add_edges_from((u, v) for u, v in _structure_edges(obj, shown=shown))
    return {prefix + n: (x + dx, y) for n, (x, y) in nx.spring_layout(G, k=k, seed=42).items()}


def structure_figure(obj) -> Figure:
    """Frame, model or filtered model as a labelled directed graph (initial state in red)."""
    if not isinstance(obj, (Frame, Model, FilteredModel)):
        raise TypeError(f"Cannot draw {type(obj).__name__}.")
    kind = {Frame: "Frame", Model: "PLTS", FilteredModel: "Filtered model"}[type(obj)]
    fig = Figure(figsize=(11, 9))
    ax = fig.add_subplot()
    shown = visible_states(obj)
    pos = _layout(obj, shown=shown)
    G = nx.DiGraph()
    G.add_nodes_from(pos)
    _draw_edges(ax, G, pos, _structure_edges(obj, shown=shown))
    init = obj.initial_world.short_name if obj.initial_world else None
    nx.draw_networkx_nodes(G, pos, ax=ax, node_size=NODE_SIZE, edgecolors="black", linewidths=1.5,
                           node_color=["#ff8a80" if n == init else "#99ccff" for n in G.nodes])
    nx.draw_networkx_labels(G, pos, ax=ax, font_size=10, font_weight="bold")
    for n, note in _state_notes(obj).items():
        if n not in pos:
            continue
        x, y = pos[n]
        ax.text(x, y - 0.17, note, ha="center", va="top", fontsize=8, color="#333333", zorder=4)
    nearest = "the initial state" if init else f"state {obj.worlds[0].name}"
    part = (f"\nshowing the {len(shown)} of {len(obj.worlds):,} states nearest {nearest}"
            if len(shown) < len(obj.worlds) else "")
    red = "   (initial state in red)" if init else ""
    ax.set_title(f"{kind}: {obj.name}{red}{part}", fontsize=13, fontweight="bold")
    ax.axis("off")
    ax.margins(0.12)
    fig.tight_layout()
    return fig


def morphism_figure(h: FrameMorphism) -> Figure:
    src, tgt = h.source, h.target
    fig = Figure(figsize=(14, 8))
    ax = fig.add_subplot()
    s_shown, t_shown = visible_states(src, MAX_DRAWN_STATES // 2), visible_states(tgt, MAX_DRAWN_STATES // 2)
    pos = {**_layout(src, "src:", -1.6, k=2.0, shown=s_shown), **_layout(tgt, "tgt:", 1.6, k=2.0, shown=t_shown)}
    G = nx.DiGraph()
    G.add_nodes_from(pos)
    _draw_edges(ax, G, pos, _structure_edges(src, "src:", s_shown), "darkblue", "darkblue")
    _draw_edges(ax, G, pos, _structure_edges(tgt, "tgt:", t_shown), "darkorange", "darkorange")
    mapping = [(f"src:{w.short_name}", f"tgt:{v.short_name}") for w, v in h.mapping.items()
               if f"src:{w.short_name}" in pos and f"tgt:{v.short_name}" in pos]
    nx.draw_networkx_edges(G, pos, ax=ax, edgelist=mapping, edge_color="gray", style="dotted", width=2.0,
                           arrowstyle="-|>", arrowsize=16, node_size=NODE_SIZE,
                           connectionstyle="arc3,rad=0.1")
    for prefix, face, edge in (("src:", "#99ccff", "darkblue"), ("tgt:", "#ffcc99", "darkorange")):
        nodes = [n for n in G.nodes if n.startswith(prefix)]
        nx.draw_networkx_nodes(G, pos, ax=ax, nodelist=nodes, node_size=NODE_SIZE, node_color=face,
                               edgecolors=edge, linewidths=2.0)
    nx.draw_networkx_labels(G, pos, ax=ax, labels={n: n[4:] for n in G.nodes}, font_size=9, font_weight="bold")
    top = max(y for _, y in pos.values()) + 0.35
    ax.text(-1.6, top, f"Source: {src.name}", ha="center", fontsize=11, fontweight="bold", color="darkblue")
    ax.text(1.6, top, f"Target: {tgt.name}", ha="center", fontsize=11, fontweight="bold", color="darkorange")
    kind = "Model morphism" if isinstance(h, ModelMorphism) else "Frame morphism"
    cut = len(s_shown) < len(src.worlds) or len(t_shown) < len(tgt.worlds)
    note = "\n(large structures: only part of the states is shown)" if cut else ""
    ax.set_title(f"{kind}: {h.name}{note}", fontsize=13, fontweight="bold")
    ax.axis("off")
    ax.margins(0.1)
    fig.tight_layout()
    return fig


def figure_for(obj, flt=None) -> Optional[Figure]:
    """The natural picture of an object, or None if it has none. For a lattice or twist structure, `flt`
    is a filter on it whose elements are painted in a second colour; a filter is drawn on its structure."""
    if isinstance(obj, PrimeFilter):
        return figure_for(obj.lattice, obj)
    if isinstance(obj, TwistFilter):
        return figure_for(obj.twist_structure, obj)
    if isinstance(obj, (Lattice, TwistStructure)):
        return hasse_figure(obj, flt) if obj.is_finite else continuum_figure(obj, flt)
    if isinstance(obj, (Frame, Model, FilteredModel)):
        return structure_figure(obj)
    if isinstance(obj, FrameMorphism):
        return morphism_figure(obj)
    return None
