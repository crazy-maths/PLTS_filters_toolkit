"""Export of objects and evaluation results to LaTeX reports (TikZ diagrams, tables, key facts).

Every function returns LaTeX source. `document(...)` wraps a body into a compilable article
(preamble in core.latex.PREAMBLE); without it the body can be pasted into a document whose preamble
contains core.latex.PREAMBLE's packages and macros.

A report reads top-down: a header, a box with the key facts, the definitions that apply, a diagram,
then the tables. Colour is used only for structure (headings, the filter, designated states), never
to suggest that a value is "true" or "false": in a paraconsistent setting that depends on the filter.
"""

from __future__ import annotations

import re
from collections import defaultdict
from datetime import date
from typing import Callable, Dict, Iterable, List, Optional, Sequence, Tuple

import networkx as nx

from plts_toolkit.core.algebra import Chain, Lattice, PrimeFilter, ThresholdFilter, TwistFilter, TwistStructure, parse_fraction
from plts_toolkit.core.institution import (FilteredModel, Frame, FrameMorphism, Model, ModelMorphism, ReductOrigin, Signature,
                              SignatureMorphism, World)
from plts_toolkit.core.latex import PREAMBLE, tex_element, tex_name, tex_pair, tex_set, tex_text
from plts_toolkit.visualization.graphs import _hasse_layout

MAX_TIKZ_STATES = 40        # larger structures get tables only
MAX_TABLE_ELEMENTS = 16     # lattice operation tables up to this size
MAX_TWIST_TABLE = 9         # twist operation tables up to this size (NINE); larger ones are unreadable
MAX_TWIST_HASSE = 36        # twist Hasse diagrams up to this size
MAX_NAMES = 12              # names listed in one table cell before "and n more"

# ------------------------------------------------------------------------ helpers
_MATH_SEGMENT = re.compile(r"(\$\$.+?\$\$|\$.+?\$|\\\(.+?\\\)|\\\[.+?\\\])", re.S)


def tex_description(text: str) -> str:
    """A user description: math segments ($…$, \\(…\\), …) are kept, the rest is escaped."""
    parts = _MATH_SEGMENT.split(text or "")
    return "".join(p if i % 2 else tex_text(p).replace("\n\n", "\n\n\\noindent ") for i, p in enumerate(parts))


def document(body: str, title: str = "") -> str:
    head = f"\\section*{{{tex_text(title)}}}\n" if title else ""
    return f"{PREAMBLE}\n\\begin{{document}}\n{head}{body}\n\\end{{document}}\n"


def _m(s: str) -> str:
    return f"${s}$"


def _ids(names: Iterable) -> Dict:
    return {n: f"n{i}" for i, n in enumerate(names)}


def _header(kind: str, name: str) -> str:
    return ("{\\sffamily\\small\\color{muted}PLTS Toolkit report\\hfill " + date.today().isoformat() + "}\\par\n"
            "\\vspace{-0.6em}{\\color{accent}\\rule{\\linewidth}{1pt}}\\par\n"
            "{\\sffamily\\LARGE\\bfseries " + tex_text(name) + "}\\par\\vspace{0.15em}\n"
            "{\\sffamily\\large\\color{muted}" + tex_text(kind) + "}\\par\n")


def _section(title: str) -> str:
    return "\\plsection{" + title + "}\n"


def _figure(title: str, body: str) -> str:
    """A titled picture that is never split from its title: the heading and the picture (with its
    caption) form one unbreakable block that moves to the next page as a whole if needed."""
    return ("\\par\\noindent\\begin{minipage}{\\linewidth}\n" + _section(title) + body
            + "\\end{minipage}\\par\n")


def _description(obj) -> str:
    d = getattr(obj, "description", "")
    return f"\\noindent {tex_description(d)}\n\n" if d else ""


def _facts(rows: Sequence[Tuple[str, str]]) -> str:
    """The key-facts box: (label, LaTeX value) rows."""
    body = " \\\\\n".join(f"{label} & {value}" for label, value in rows)
    return ("\\keyfacts{\\begin{tabular}{@{}>{\\color{muted}}l@{\\hspace{1.5em}}l@{}}\n" + body
            + "\n\\end{tabular}}\n")


def _table(header: Sequence[str], rows: Sequence[Sequence[str]], align: Optional[str] = None,
           long: Optional[bool] = None, size: str = "\\small") -> str:
    """A booktabs table; header/rows already in LaTeX (math cells include their own $…$)."""
    align = align or "l" * len(header)
    head = " & ".join(header) + " \\\\"
    body = "\n".join(" & ".join(r) + " \\\\" for r in rows)
    if long if long is not None else len(rows) > 30:
        return (f"{{{size}\n\\begin{{longtable}}{{{align}}}\n\\toprule\n{head}\n\\midrule\n\\endhead\n{body}\n"
                f"\\bottomrule\n\\end{{longtable}}}}\n")
    return (f"\\begin{{center}}{size}\n\\begin{{tabular}}{{{align}}}\n\\toprule\n{head}\n\\midrule\n{body}\n"
            f"\\bottomrule\n\\end{{tabular}}\n\\end{{center}}\n")


def _names(names: Sequence[str]) -> str:
    """Up to MAX_NAMES names in math mode, then 'and n more'."""
    if not names:
        return "{\\color{muted}none}"
    shown = ", ".join(_m(tex_name(n)) for n in names[:MAX_NAMES])
    rest = len(names) - MAX_NAMES
    return shown + (f" and {rest} more" if rest > 0 else "")


# ------------------------------------------------------------------------ pictures
def hasse_tikz(nodes: Sequence, covers: Sequence[Tuple], label: Callable,
               style: Optional[Callable] = None) -> str:
    """A Hasse diagram; style(node) gives extra TikZ options for that node (e.g. a fill colour)."""
    pos = _hasse_layout(list(nodes), list(covers))
    ids = _ids(nodes)
    lines = [r"\begin{center}",
             r"\begin{tikzpicture}[x=1.6cm, y=1.25cm, el/.style={draw=muted!60, fill=white, rounded corners=3pt,"
             r" inner sep=2.5pt, font=\small}]"]
    for n in nodes:
        x, y = pos[n]
        extra = (", " + style(n)) if style and style(n) else ""
        lines.append(f"  \\node[el{extra}] ({ids[n]}) at ({x:.2f},{y:.2f}) {{${label(n)}$}};")
    for a, b in covers:
        lines.append(f"  \\draw[muted] ({ids[a]}) -- ({ids[b]});")
    lines += [r"\end{tikzpicture}", r"\end{center}"]
    return "\n".join(lines) + "\n"


def _interval_tikz(L: Lattice, bound: Optional[str] = None, strict: bool = False) -> str:
    """The interval [a, b] as a segment; with a bound, the filter {x ≥ bound} (or > bound) is highlighted."""
    lo, hi = parse_fraction(L.bottom), parse_fraction(L.top)

    def x(v) -> float:
        return float(10 * (parse_fraction(v) - lo) / (hi - lo)) if hi != lo else 0.0

    lines = [r"\begin{center}", r"\begin{tikzpicture}[x=1cm]",
             r"  \draw[line width=1.2pt, muted] (0,0) -- (10,0);",
             f"  \\foreach \\p/\\t in {{0/${tex_element(L.bottom)}$,10/${tex_element(L.top)}$}}"
             r" \draw[muted] (\p,0.15) -- (\p,-0.15) node[below, text=black] {\t};"]
    if bound is not None:
        b = x(bound)
        lines.append(f"  \\draw[line width=5pt, accent!55] ({b:.2f},0) -- (10,0);")
        mark = "fill=white, draw=accent, thick" if strict else "fill=accent"
        lines.append(f"  \\node[circle, inner sep=2.2pt, {mark}] at ({b:.2f},0) {{}};")
        lines.append(f"  \\node[above=3pt, font=\\small] at ({b:.2f},0) {{${tex_element(bound)}$}};")
        lines.append(f"  \\node[above=3pt, font=\\small\\sffamily, text=accent] at ({(b + 10) / 2:.2f},0.05) {{$F$}};")
    lines += [r"\end{tikzpicture}", r"\end{center}"]
    return "\n".join(lines) + "\n"


def _rhombus_tikz(T: TwistStructure) -> str:
    """The twist structure over an interval: the square A², drawn with ≤t upwards and ≤k to the right."""
    t, b = T.lattice.top, T.lattice.bottom
    corners = [((0, 2), (t, b), "above"), ((2, 0), (t, t), "right"), ((0, -2), (b, t), "below"),
               ((-2, 0), (b, b), "left")]
    lines = [r"\begin{center}", r"\begin{tikzpicture}[x=1.1cm, y=1.1cm]",
             r"  \fill[accent!6] (0,2) -- (2,0) -- (0,-2) -- (-2,0) -- cycle;",
             r"  \draw[muted] (0,2) -- (2,0) -- (0,-2) -- (-2,0) -- cycle;"]
    for (x, y), pair, where in corners:
        lines.append(f"  \\fill[accent] ({x},{y}) circle (2.2pt);")
        lines.append(f"  \\node[{where}=3pt, font=\\small] at ({x},{y}) {{${tex_pair(pair)}$}};")
    lines.append(r"  \draw[->, muted] (-4,-1.6) -- (-4,1.6) node[above, font=\scriptsize, text=black] {$\tleq$};")
    lines.append(r"  \draw[->, muted] (-1.6,-2.9) -- (1.6,-2.9) node[right, font=\scriptsize, text=black] {$\kleq$};")
    lines += [r"\end{tikzpicture}", r"\end{center}"]
    return "\n".join(lines) + "\n"


def _graph_tikz(obj, weighted: bool, node_style: Optional[Callable[[World], str]] = None,
                note: Optional[Callable[[World], str]] = None) -> str:
    """A PLTS/frame as a graph; node_style(w) gives TikZ options, note(w) LaTeX text under the state."""
    worlds = list(obj.worlds)
    G = nx.DiGraph()
    G.add_nodes_from(w.name for w in worlds)
    edges: Dict[Tuple[str, str], List[str]] = defaultdict(list)
    for t in obj.transitions():
        a, w, v = t[0], t[1], t[2]
        G.add_edge(w.name, v.name)
        label = _m(tex_name(a) + r":\," + tex_pair(t[3])) if weighted else _m(tex_name(a))
        edges[(w.name, v.name)].append(label)
    pos = nx.spring_layout(G, k=2.5, seed=42)
    ids = _ids(w.name for w in worlds)
    lines = [r"\begin{center}",
             r"\begin{tikzpicture}[>={Stealth[length=2.5mm]}, x=4cm, y=4cm, initial text={},"
             r" every state/.style={draw=muted, fill=white, circle, minimum size=9mm, inner sep=1pt, font=\small},"
             r" lbl/.style={fill=white, inner sep=1pt, font=\scriptsize, align=center},"
             r" note/.style={font=\scriptsize, align=center, inner sep=1pt}]"]
    for w in worlds:
        x, y = pos[w.name]
        style = "state, initial" if w == obj.initial_world else "state"
        if node_style:
            style += ", " + node_style(w)
        lines.append(f"  \\node[{style}] ({ids[w.name]}) at ({x:.2f},{y:.2f}) {{${tex_name(w.short_name)}$}};")
        if note and note(w):
            lines.append(f"  \\node[note, below=1pt of {ids[w.name]}] {{{note(w)}}};")
    for (u, v), labels in edges.items():
        text = r"\\".join(labels)
        opt = "loop above" if u == v else ("bend left=15" if (v, u) in edges else "")
        lines.append(f"  \\path[->, muted] ({ids[u]}) edge[{opt}] node[lbl, text=black] {{{text}}} ({ids[v]});")
    lines += [r"\end{tikzpicture}", r"\end{center}"]
    return "\n".join(lines) + "\n"


def _too_big(n: int) -> str:
    return (f"{{\\small\\color{{muted}} The diagram is left out: {n:,} states (diagrams are drawn up to "
            f"{MAX_TIKZ_STATES}).}}\n\n")


# ------------------------------------------------------------------------ algebra
def _is_chain(L: Lattice) -> bool:
    if isinstance(L, Chain):
        return True
    els = L.elements
    return all(L.leq(a, b) or L.leq(b, a) for a in els for b in els)


def lattice_tex(L: Lattice, diagram: bool = True, tables: bool = True) -> str:
    out = _header("Lattice", L.name) + _description(L)
    if L.is_finite:
        kind = f"finite, {len(L.elements)} elements" + (" (a chain)" if _is_chain(L) else "")
        checked = "complete, distributive and residuated (checked on every element)"
    else:
        kind = f"the closed real interval $[{tex_element(L.bottom)},{tex_element(L.top)}]$ (a chain)"
        checked = "complete, distributive and residuated (true for every closed real interval)"
    out += _facts([("Kind", kind), ("Bottom, top", f"$0={tex_element(L.bottom)}$, $1={tex_element(L.top)}$"),
                   ("Structure", checked)])
    out += _section("Operations")
    out += (r"Meet $\sqcap$ and join $\sqcup$ are the greatest lower and least upper bounds; the implication is the "
            r"residuum of the meet:" + "\n"
            r"\[ a\sqcap b\leq c \iff b\leq a\to c, \qquad\text{so}\qquad a\to c=\bigsqcup\{b : a\sqcap b\leq c\}. \]"
            + "\n")
    if not L.is_finite:
        out += ("On a chain this gives " + r"$a\sqcap b=\min(a,b)$, $a\sqcup b=\max(a,b)$ and "
                + f"$a\\to b={tex_element(L.top)}$ if $a\\leq b$, $a\\to b=b$ otherwise.\n")
        if diagram:
            out += _figure("Picture", _interval_tikz(L))
        return out
    els = list(L.elements)
    if diagram:
        out += _figure("Hasse diagram", hasse_tikz(
            els, L.covers(), tex_element,
            lambda e: "fill=accent!12, draw=accent" if e in (L.top, L.bottom) else ""))
    if tables and len(els) <= MAX_TABLE_ELEMENTS:
        out += _section("Operation tables")
        size = "\\small" if len(els) <= 8 else "\\scriptsize"
        for name, sym, op in (("Meet", r"\sqcap", L.meet), ("Join", r"\sqcup", L.join),
                              ("Implication", r"\to", L.implies)):
            out += f"{{\\sffamily\\small {name}}} ${sym}$ (row $a$, column $b$: $a{sym} b$)\n"
            out += _table([_m(sym)] + [_m(tex_element(b)) for b in els],
                          [[_m(tex_element(a))] + [_m(tex_element(op(a, b))) for b in els] for a in els],
                          "c|" + "c" * len(els), size=size)
    elif tables:
        out += f"{{\\small\\color{{muted}} Operation tables are left out: {len(els)} elements.}}\n"
    return out


def _truth_sorted(T: TwistStructure) -> List:
    els = T.elements
    return sorted(els, key=lambda x: (sum(T.truth_leq(y, x) for y in els), x))


TWIST_DEFINITIONS = r"""\begin{align*}
\tneg(x_1,y_1) &= (y_1,\,x_1) &
(x_1,y_1)\tleq(x_2,y_2) &\iff x_1\leq x_2 \text{ and } y_2\leq y_1\\
(x_1,y_1)\tmeet(x_2,y_2) &= (x_1\sqcap x_2,\; y_1\sqcup y_2) &
(x_1,y_1)\tjoin(x_2,y_2) &= (x_1\sqcup x_2,\; y_1\sqcap y_2)\\
(x_1,y_1)\odot(x_2,y_2) &= (x_1\sqcap x_2,\; (x_1\to y_2)\sqcap(x_2\to y_1)) &
(x_1,y_1)\Rightarrow(x_2,y_2) &= ((x_1\to x_2)\sqcap(y_2\to y_1),\; x_1\sqcap y_2)
\end{align*}
"""


def twist_tex(T: TwistStructure, diagram: bool = True, tables: bool = True) -> str:
    L = T.lattice
    out = _header("Twist structure", T.name) + _description(T)
    size = f"{len(T.elements)} pairs" if T.is_finite else "infinite"
    out += _facts([("Base lattice", tex_text(L.name)), ("Elements", f"$A\\times A$, {size}"),
                   ("Values", r"a pair $(t,f)$: $t$ evidence for, $f$ evidence against"),
                   ("Top, bottom of $\\tleq$", f"${tex_pair(T.top)}$, ${tex_pair(T.bottom)}$")])
    out += _section("Definition") + TWIST_DEFINITIONS
    if not T.is_finite:
        if diagram:
            out += _figure("Picture", _rhombus_tikz(T) + (
                "{\\small Every pair $(t,f)$ with $t,f$ in "
                f"$[{tex_element(L.bottom)},{tex_element(L.top)}]$ is a point of the square, ordered by "
                "$\\tleq$ upwards and by $\\kleq$ to the right.}\n\n"))
        return out
    els = _truth_sorted(T)
    if diagram and len(els) <= MAX_TWIST_HASSE:
        out += _figure("Truth order", hasse_tikz(list(T.elements), T.truth_covers(), tex_pair))
    if tables and len(els) <= MAX_TWIST_TABLE:
        out += _section("Operation tables")
        for name, sym, op in (("Product", r"\odot", T.product), ("Implication", r"\Rightarrow", T.implies)):
            out += f"{{\\sffamily\\small {name}}} ${sym}$ (row $x$, column $y$: $x{sym} y$)\n"
            out += _table([_m(sym)] + [_m(tex_pair(b)) for b in els],
                          [[_m(tex_pair(a))] + [_m(tex_pair(op(a, b))) for b in els] for a in els],
                          "c|" + "c" * len(els), size="\\scriptsize")
    return out


def filter_tex(F: PrimeFilter) -> str:
    L = F.lattice
    out = _header("Prime filter", F.name) + _description(F)
    if isinstance(F, ThresholdFilter):
        rel = ">" if F.strict else r"\geq"
        s = r"\{x : x " + rel + " " + tex_element(F.bound) + r"\}"
        kind = "threshold (an up-set of the chain)"
    else:
        s = tex_set(sorted(F.elements))
        kind = f"{len(F.elements)} of {len(L.elements)} elements"
    out += _facts([("Lattice", tex_text(L.name)), ("Filter", f"$F={s}$"), ("Kind", kind),
                   ("Checked", r"non-empty, proper ($0\notin F$) and prime")])
    out += _section("Prime filter conditions")
    out += (r"\[ a\in F \text{ and } b\in F \iff a\sqcap b\in F \qquad\qquad "
            r"a\in F \text{ or } b\in F \iff a\sqcup b\in F \]" + "\n")
    if isinstance(F, ThresholdFilter):
        out += _figure("Picture", _interval_tikz(L, F.bound, F.strict))
    elif L.is_finite:
        out += _figure("Picture", hasse_tikz(list(L.elements), L.covers(), tex_element,
                                             lambda e: "fill=accent!25, draw=accent" if e in F else "")
                       + "{\\small\\color{muted} Shaded: the elements of $F$.}\n")
    return out


def twist_filter_tex(F: TwistFilter) -> str:
    T = F.twist_structure
    out = _header("Twist filter", F.name)
    out += _facts([("Twist structure", tex_text(T.name)), ("Prime filter", tex_text(F.lattice_filter.name)),
                   ("Designated values", r"$F\times A=\{(t,f) : t\in F\}$")])
    if T.is_finite and len(T.elements) <= MAX_TWIST_HASSE:
        n = sum(p in F for p in T.elements)
        out += _figure("Designated values in the truth order",
                       hasse_tikz(list(T.elements), T.truth_covers(), tex_pair,
                                  lambda p: "fill=accent!25, draw=accent" if p in F else "")
                       + f"{{\\small\\color{{muted}} Shaded: the {n} designated values.}}\n")
    return out


# ------------------------------------------------------------------------ signatures
def signature_tex(S: Signature) -> str:
    props, acts = sorted(S.propositions), sorted(S.actions)
    out = _header("Signature", S.name)
    out += _facts([("Propositions", f"{len(props)}"), ("Actions", f"{len(acts)}"),
                   ("Notation", r"$\Sigma=(\mathrm{Prop},\mathrm{Act})$")])
    n = max(len(props), len(acts))
    rows = [[_m(tex_name(props[i])) if i < len(props) else "", _m(tex_name(acts[i])) if i < len(acts) else ""]
            for i in range(n)]
    return out + _section("Symbols") + _table([r"$\mathrm{Prop}$", r"$\mathrm{Act}$"], rows, "ll")


def sigma_tex(s: SignatureMorphism) -> str:
    out = _header("Signature morphism", s.name)
    out += _facts([("From", tex_text(s.source.name)), ("To", tex_text(s.target.name)),
                   ("Notation", r"$\sigma=(f,g):\Sigma\to\Sigma'$")])
    rows = [[_m(tex_name(p)), _m(r"\mapsto"), _m(tex_name(q))] for p, q in sorted(s.prop_map.items())]
    acts = [[_m(tex_name(a)), _m(r"\mapsto"), _m(tex_name(b))] for a, b in sorted(s.act_map.items())]
    return (out + _section("Propositions") + _table([_m("p"), "", _m("f(p)")], rows, "rcl")
            + _section("Actions") + _table([_m("a"), "", _m("g(a)")], acts, "rcl"))


# ------------------------------------------------------------------------ structures
def _transitions_table(obj, weighted: bool = True) -> str:
    order = {w: i for i, w in enumerate(obj.worlds)}
    items = sorted(obj.transitions(), key=lambda t: (order[t[1]], t[0], order[t[2]]))
    if not items:
        return "{\\small\\color{muted} No transitions: every weight is $(0,1)$.}\n"
    rows = [[_m(tex_name(t[1].name)), _m(tex_name(t[0])), _m(tex_name(t[2].name))]
            + ([_m(tex_pair(t[3]))] if weighted else []) for t in items]
    head = [_m("w"), _m("a"), _m("v")] + ([_m(r"R(w,a,v)")] if weighted else [])
    return _table(head, rows, "lll" + ("c" if weighted else ""))


def _origin(obj) -> List[Tuple[str, str]]:
    o = getattr(obj, "origin", None)
    if isinstance(o, ReductOrigin):
        return [("Reduct of", f"{tex_text(o.source.name)} along {tex_text(o.sigma.name)} $=(f,g)$: "
                              r"$R(w,a,v)=R'(w,g(a),v)$, $V(w,p)=V'(w,f(p))$")]
    return []


def _structure_facts(obj) -> List[Tuple[str, str]]:
    n_tr = sum(1 for _ in obj.transitions())
    return [("Signature", tex_text(obj.signature.name)),
            ("States", f"{len(obj.worlds):,}, initial ${tex_name(obj.initial_world.name)}$"),
            ("Actions", _names(sorted(obj.actions))),
            ("Transitions", f"{n_tr:,} with $R(w,a,v)\\neq(0,1)$")]


def frame_tex(F: Frame, diagram: bool = True, tables: bool = True) -> str:
    out = _header("Frame", F.name) + _description(F)
    out += _facts(_structure_facts(F) + [("Twist structure", tex_text(F.twist_structure.name))] + _origin(F))
    out += r"A frame is $(W,w_0,R)$ with $R:W\times\mathrm{Act}\times W\to A^2$; a weight $(0,1)$ means no transition." + "\n"
    if diagram:
        out += _figure("Diagram", _graph_tikz(F, True) if len(F.worlds) <= MAX_TIKZ_STATES
                       else _too_big(len(F.worlds)))
    if tables:
        out += _section("Transitions") + _transitions_table(F)
    return out


def model_tex(M: Model, diagram: bool = True, tables: bool = True) -> str:
    T = M.twist_structure
    out = _header("PLTS model", M.name) + _description(M)
    frame = [] if isinstance(M.origin, ReductOrigin) else [("Frame", tex_text(M.frame.name))]
    out += _facts(frame + _structure_facts(M)
                  + [("Propositions", _names(sorted(M.propositions))), ("Twist structure", tex_text(T.name))]
                  + _origin(M))
    out += (r"A PLTS is $(W,R,V)$ with $R:W\times\mathrm{Act}\times W\to A^2$ and "
            r"$V:W\times\mathrm{Prop}\to A^2$; values not listed are $(0,1)$." + "\n")
    if diagram:
        out += _figure("Diagram", _graph_tikz(M, True) if len(M.worlds) <= MAX_TIKZ_STATES
                       else _too_big(len(M.worlds)))
    if tables:
        out += _section("Transitions") + _transitions_table(M)
        props = sorted(M.propositions)
        out += _section("Valuation")
        rows = [[_m(tex_name(w.name))] + [_m(tex_pair(M.value(w, p))) for p in props] for w in M.worlds]
        out += _table([_m("w")] + [_m(f"V(w,{tex_name(p)})") for p in props], rows, "l" + "c" * len(props),
                      size="\\small" if len(props) <= 6 else "\\scriptsize")
    return out


def filtered_model_tex(FM: FilteredModel, diagram: bool = True, tables: bool = True) -> str:
    out = _header("Filtered model", FM.name) + _description(FM)
    out += _facts([("PLTS", tex_text(FM.model.name)), ("Twist filter", tex_text(FM.twist_filter.name))]
                  + _structure_facts(FM)[1:])
    out += (r"The crisp model keeps what is designated: $(w,a,v)$ is a transition iff $R(w,a,v)\in F\times A$, "
            r"and $p$ holds at $w$ iff $V(w,p)\in F\times A$." + "\n")

    def note(w: World) -> str:
        ps = sorted(FM.true_propositions(w))
        return _m(", ".join(tex_name(p) for p in ps[:4]) + (r",\dots" if len(ps) > 4 else "")) if ps else ""
    if diagram:
        out += _figure("Diagram", (_graph_tikz(FM, False, note=note) if len(FM.worlds) <= MAX_TIKZ_STATES
                                   else _too_big(len(FM.worlds)))
                       + "{\\small\\color{muted} Under each state: the propositions that hold there.}\n")
    if tables:
        out += _section("Transitions") + _transitions_table(FM, weighted=False)
        rows = [[_m(tex_name(w.name)), _names(sorted(FM.true_propositions(w)))] for w in FM.worlds]
        out += _section("Propositions that hold") + _table([_m("w"), "propositions"], rows, "ll")
    return out


def morphism_tex(h: FrameMorphism) -> str:
    is_model = isinstance(h, ModelMorphism)
    kind = "Model morphism" if is_model else "Frame morphism"
    out = _header(kind, h.name) + _description(h)
    out += _facts([("From", tex_text(h.source.name)), ("To", tex_text(h.target.name)),
                   ("States mapped", f"{len(h.mapping):,}"),
                   ("Initial state", "preserved" if h.preserve_initial else "not required to be preserved")])
    conds = [r"$h$ is defined on every state", r"$R(w,a,v)\tleq R'(h(w),a,h(v))$ for every $w,a,v$"]
    if is_model:
        conds.append(r"$V(w,p)\tleq V'(h(w),p)$ for every $w,p$")
    if h.preserve_initial:
        conds.append(r"$h(w_0)=w'_0$")
    out += _section("Conditions (all checked)")
    out += "\\begin{itemize}\n" + "".join(f"  \\item[\\yes] {c}\n" for c in conds) + "\\end{itemize}\n"
    rows = [[_m(tex_name(w.name)), _m(r"\mapsto"), _m(tex_name(v.name))] for w, v in h.mapping.items()]
    return out + _section("Mapping") + _table([_m("w"), "", _m("h(w)")], rows, "rcl")


# ------------------------------------------------------------------------ results
def _as_filters(filters) -> List[TwistFilter]:
    if filters is None:
        return []
    if isinstance(filters, TwistFilter):
        return [filters]
    return list(filters)


def filter_labels(filters: Sequence[TwistFilter]) -> List[str]:
    """Short names for table columns: F_1, F_2, … (the full names are listed once)."""
    return [f"F_{{{i}}}" for i in range(1, len(filters) + 1)]


def _filters_fact(filters: Sequence[TwistFilter]) -> str:
    if not filters:
        return "none"
    if len(filters) == 1:
        return tex_text(filters[0].name)
    return f"{len(filters)}, compared below"


def _filter_legend(filters: Sequence[TwistFilter]) -> str:
    rows = [[_m(lbl), tex_text(F.name), tex_text(F.lattice_filter.name)]
            for lbl, F in zip(filter_labels(filters), filters)]
    return _table(["", "Twist filter", "from the prime filter"], rows, "lll")


def agreement(values: Dict[World, tuple], filters: Sequence[TwistFilter]) -> int:
    """The number of states where all the filters give the same answer (all designate φ, or none does)."""
    return sum(1 for v in values.values() if len({v in F for F in filters}) == 1)


def results_tex(formula, model: Model, values: Dict[World, tuple], filters=None,
                world: Optional[World] = None) -> str:
    """A satisfaction report. `filters` is None, one twist filter, or several (then they are compared
    side by side). With `world` the report is about the value at that state only."""
    filters = _as_filters(filters)
    T = model.twist_structure
    phi = formula.to_latex()
    labels = filter_labels(filters)
    n = len(values)

    out = _header("Satisfaction report", model.name)
    out += _facts([("PLTS", tex_text(model.name)), ("Twist structure", tex_text(T.name)),
                   ("Twist filters" if len(filters) > 1 else "Twist filter", _filters_fact(filters)),
                   ("State" if world is not None else "States",
                    _m(tex_name(world.name)) if world is not None else f"{n:,}")])
    out += "\\[ \\varphi \\;=\\; " + phi + " \\]\n"

    if world is not None:
        v = values[world]
        out += _section("Value at the state " + _m(tex_name(world.name)))
        out += "\\[ (" + tex_name(world.name) + r"\pmodels\varphi) \;=\; " + tex_pair(v) + " \\]\n"
        if filters:
            rows = [[_m(lbl), tex_text(F.name), "\\yes" if v in F else "\\no"] for lbl, F in zip(labels, filters)]
            out += _table(["", "Twist filter", "designated"], rows, "llc")
        return out

    g = T.meet_all(values.values())
    out += _section("Global value")
    out += r"\[ (M\pmodels\varphi) \;=\; \tbigmeet_{w\in W}(w\pmodels\varphi) \;=\; " + tex_pair(g) + r" \]" + "\n"
    if len(filters) == 1:
        F = filters[0]
        inside = sum(1 for v in values.values() if v in F)
        out += ("With the twist filter " + tex_text(F.name) + ": "
                + ("\\yes\\ $M\\pmodels_F\\varphi$, the global value is designated."
                   if g in F else "\\no\\ $M\\not\\pmodels_F\\varphi$, the global value is not designated."))
        out += (f"\n\n$\\varphi$ is designated at {inside:,} of {n:,} states"
                + (" (all of them)." if inside == n else "."))
    elif filters:
        out += ("Whether a value counts as true depends on the twist filter; the same values are read "
                "through each of the filters below.\n")
    else:
        out += "{\\small\\color{muted} No twist filter was chosen, so nothing is designated.}"
    attained = [w.name for w, v in values.items() if v == g]
    out += ("\n\nThe global value is the $\\tleq$-meet of the values at all states, so no state is below it; "
            + (f"it is reached at {_names(attained)}." if attained else "no single state has exactly this value.")
            + "\n")

    if len(filters) > 1:
        out += _section("Twist filters side by side")
        rows = [[_m(lbl), tex_text(F.name), "\\yes" if g in F else "\\no",
                 f"{sum(1 for v in values.values() if v in F):,} of {n:,}"] for lbl, F in zip(labels, filters)]
        out += _table(["", "Twist filter", r"$M\pmodels_F\varphi$", "states designating $\\varphi$"], rows, "llcr")
        agree = agreement(values, filters)
        out += (f"The filters agree at {agree:,} of {n:,} states"
                + (" (all of them)." if agree == n else
                   "; at the others some filter designates $\\varphi$ and another does not.") + "\n")

    if n <= MAX_TIKZ_STATES:
        style = None
        caption = ""
        if len(filters) == 1:
            F = filters[0]
            style = (lambda w: "fill=accent!25, draw=accent, thick" if values[w] in F else "")
            caption = r"Shaded: the states where $\varphi$ is designated. "
        out += _figure("Diagram", _graph_tikz(model, True, node_style=style, note=lambda w: _m(tex_pair(values[w])))
                       + "{\\small\\color{muted} " + caption + "Under each state: $(w\\pmodels\\varphi)$.}\n")

    if len(filters) == 1:
        outside = [w.name for w, v in values.items() if v not in filters[0]]
        if outside:
            out += _section("Where $\\varphi$ is not designated")
            out += _names(outside) + "\n"

    if len(filters) > 1:
        differ = [w for w, v in values.items() if len({v in F for F in filters}) > 1]
        if differ:
            out += _section("States where the filters disagree")
            rows = [[_m(tex_name(w.name)), _m(tex_pair(values[w]))]
                    + [("\\yes" if values[w] in F else "\\no") for F in filters] for w in differ]
            out += _table([_m("w"), _m(r"(w\pmodels\varphi)")] + [_m(lbl) for lbl in labels], rows,
                          "lc" + "c" * len(filters))

    out += _section("Value at every state")
    if len(filters) == 1:
        head = [_m("w"), _m(r"(w\pmodels\varphi)"), "designated"]
    else:
        head = [_m("w"), _m(r"(w\pmodels\varphi)")] + [_m(lbl) for lbl in labels]
    rows = [[_m(tex_name(w.name)), _m(tex_pair(v))] + [("\\yes" if v in F else "\\no") for F in filters]
            for w, v in values.items()]
    return out + _table(head, rows, "lc" + "c" * len(filters))


def library_tex(evaluations: Sequence, filters=None, world: Optional[World] = None) -> str:
    """A report on several formulas checked in one model: one row per formula, one column per filter.
    `evaluations` are global core.logic.Evaluation objects; `world` adds the value at that state."""
    filters = _as_filters(filters)
    labels = filter_labels(filters)
    M_ = evaluations[0].model
    T = M_.twist_structure
    n = len(M_.worlds)
    out = _header("Formula library check", M_.name)
    out += _facts([("PLTS", tex_text(M_.name)), ("Signature", tex_text(M_.signature.name)),
                   ("Twist structure", tex_text(T.name)),
                   ("Twist filters" if len(filters) > 1 else "Twist filter", _filters_fact(filters)),
                   ("States", f"{n:,}"), ("Formulas", f"{len(evaluations)}")])
    if len(filters) > 1:
        out += _filter_legend(filters)

    out += _section("Formulas")
    out += _table(["Name", _m(r"\varphi")],
                  [[tex_text(e.name), _m(e.formula.to_latex())] for e in evaluations], "ll")

    out += _section("Results")
    head = ["Name", _m(r"(M\pmodels\varphi)")]
    if world is not None:
        head.append(_m("(" + tex_name(world.name) + r"\pmodels\varphi)"))
    head += [_m(lbl) for lbl in labels] if len(filters) > 1 else (["designated"] if filters else [])
    rows = []
    for e in evaluations:
        g = e.value
        row = [tex_text(e.name), _m(tex_pair(g))]
        if world is not None:
            row.append(_m(tex_pair(e.values[world])))
        row += [("\\yes" if g in F else "\\no") + f"\\,{e.count(F):,}/{n:,}" for F in filters]
        rows.append(row)
    out += _table(head, rows, "ll" + ("c" if world is not None else "") + "c" * len(filters))
    if filters:
        out += ("{\\small\\color{muted} \\yes\\ / \\no: whether the filter designates the global value "
                "($M\\pmodels_F\\varphi$); $k/n$: the number of states where it designates $\\varphi$.}\n")

    if n <= MAX_TIKZ_STATES and len(evaluations) <= 8:
        out += _section("Values at every state")
        head = [_m("w")] + [tex_text(e.name) for e in evaluations]
        rows = [[_m(tex_name(w.name))] + [_m(tex_pair(e.values[w])) for e in evaluations] for w in M_.worlds]
        out += _table(head, rows, "l" + "c" * len(evaluations))
    return out


def classical_tex(evaluations: Sequence, world: Optional[World] = None) -> str:
    """Classical satisfaction ⊨ in the LTS M_F of a filtered model, for one or several formulas
    (core.logic.classical.ClassicalEvaluation objects, global); `world` adds w ⊨ φ at that state."""
    fm = evaluations[0].fmodel
    worlds = list(fm.worlds)
    n = len(worlds)
    yes_no = (lambda ok: "\\yes" if ok else "\\no")
    out = _header("Classical satisfaction", fm.name)
    out += _facts([("Filtered model", tex_text(fm.name)), ("PLTS", tex_text(fm.model.name)),
                   ("Twist filter", tex_text(fm.twist_filter.name)), ("States", f"{n:,}"),
                   ("Semantics", r"classical $\models$ in the LTS $M_F$")])
    out += ("{\\small\\color{muted} $M_F$ keeps the transitions and propositions whose value is in the twist "
            "filter $F$; $w\\models\\langle a\\rangle\\varphi$ iff some $a$-successor of $w$ in $M_F$ satisfies "
            "$\\varphi$, and $M_F\\models\\varphi$ iff every state does.}\n")
    if len(evaluations) == 1 and evaluations[0].name == "":
        e = evaluations[0]
        out += "\\[ \\varphi \\;=\\; " + e.formula.to_latex() + " \\]\n"
        if world is not None:
            rel = r"\models" if e.holds_at(world) else r"\not\models"
            out += "\\[ " + tex_name(world.name) + " " + rel + r" \varphi \]" + "\n"
        rel = r"\models" if e.holds else r"\not\models"
        out += "\\[ M_F " + rel + r" \varphi \]" + "\n"
        out += f"$\\varphi$ holds at {len(e.states):,} of {n:,} states.\n"
        out += _section("States")
        out += _table([_m("w"), _m(r"w\models\varphi")],
                      [[_m(tex_name(w.name)), yes_no(w in e.states)] for w in worlds], "lc")
        return out
    out += _section("Formulas")
    out += _table(["Name", _m(r"\varphi")],
                  [[tex_text(e.name), _m(e.formula.to_latex())] for e in evaluations], "ll")
    out += _section("Results")
    head = ["Name", _m(r"M_F\models\varphi")] + ([_m(tex_name(world.name) + r"\models\varphi")] if world else [])
    rows = [[tex_text(e.name), yes_no(e.holds)] + ([yes_no(e.holds_at(world))] if world else [])
            + [f"{len(e.states):,}/{n:,}"] for e in evaluations]
    out += _table(head + ["states"], rows, "lc" + ("c" if world else "") + "r")
    return out


def formula_tex(f) -> str:
    """A saved formula (a Σ-sentence) of the library."""
    out = _header("Formula", f.name)
    out += _facts([("Signature", tex_text(f.signature.name)),
                   ("Propositions used", ", ".join(_m(tex_name(p)) for p in sorted(f.formula.atoms())) or "none"),
                   ("Actions used", ", ".join(_m(tex_name(a)) for a in sorted(f.formula.actions())) or "none")])
    out += _description(f)
    out += "\\[ \\varphi \\;=\\; " + f.to_latex() + " \\]\n"
    return out + "{\\small\\color{muted} As typed: \\texttt{" + tex_text(f.text) + "}}\n"


def condition_tex(check) -> str:
    """The satisfaction condition (M'|σ, w ⊨ φ) = (M', w ⊨ σ(φ)) at every state of a Σ'-model M'."""
    sigma, M_ = check.sigma, check.model
    bad = [r for r in check.rows if not r.holds]
    n = len(check.rows)
    out = _header("Satisfaction condition", M_.name)
    out += _facts([("Signature morphism", _m(r"\sigma") + " = " + tex_text(sigma.name) + ": "
                    + tex_text(sigma.source.name) + " $\\to$ " + tex_text(sigma.target.name)),
                   ("PLTS $M'$", tex_text(M_.name)), ("Reduct", "$M'|_\\sigma$"), ("States", f"{n:,}")])
    out += ("\\[ \\varphi \\;=\\; " + check.formula.to_latex() + " \\qquad \\sigma(\\varphi) \\;=\\; "
            + check.translated.to_latex() + " \\]\n")
    out += _section("Result")
    out += r"\[ (M'|_\sigma, w\pmodels\varphi) \;=\; (M', w\pmodels\sigma(\varphi)) \]" + "\n"
    out += (f"\\yes\\ holds at all {n:,} states." if not bad else
            f"\\no\\ fails at {len(bad):,} of {n:,} states.") + "\n"
    out += _section("Values at every state" if not bad else "States where the two sides differ")
    rows = [[_m(tex_name(r.state.name)), _m(tex_pair(r.reduct_value)), _m(tex_pair(r.translated_value)),
             "\\yes" if r.holds else "\\no"] for r in (bad or check.rows)]
    return out + _table([_m("w"), _m(r"(M'|_\sigma, w\pmodels\varphi)"), _m(r"(M', w\pmodels\sigma(\varphi))"),
                         "equal"], rows, "lccc")


EXPORTERS = {
    "lattice": lattice_tex, "twist_structure": twist_tex, "lattice_filter": lambda o, **k: filter_tex(o),
    "twist_filter": lambda o, **k: twist_filter_tex(o), "signature": lambda o, **k: signature_tex(o),
    "signature_morphism": lambda o, **k: sigma_tex(o), "frame": frame_tex, "model": model_tex,
    "filtered_model": filtered_model_tex, "frame_morphism": lambda o, **k: morphism_tex(o),
    "model_morphism": lambda o, **k: morphism_tex(o), "formula": lambda o, **k: formula_tex(o),
}


def export_object(kind: str, obj, diagram: bool = True, tables: bool = True, standalone: bool = True) -> str:
    body = EXPORTERS[kind](obj, diagram=diagram, tables=tables)
    return document(body) if standalone else body
