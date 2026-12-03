"""Pages of the details panel and of the help, as HTML with LaTeX.

Mathematics is written in LaTeX between \\( … \\) (inline) or \\[ … \\] (display) and typeset by
KaTeX in ui.math_view.MathView, in the theory's notation: ⊓ ⊔ → on the lattice A, and
⩎ ⩏ ⫽ ⊙ ⇒ ≤ₜ (macros \\tmeet \\tjoin \\tneg \\odot \\Rightarrow \\tleq) on the twist structure A².
User descriptions are shown as written, so $…$ in them is typeset too.

Pages are short: a row of chips with the key numbers, then titled sections. Values are never
coloured as "true" or "false": in a paraconsistent setting that depends on the chosen filter.
"""

from __future__ import annotations

import sys
import base64
import json
from html import escape
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence, Tuple

from plts_toolkit.core.algebra import Chain, Lattice, PrimeFilter, ThresholdFilter, TwistFilter, TwistStructure, pair_str
from plts_toolkit.core.institution import (FilteredModel, Frame, FrameMorphism, Model, ModelMorphism, ReductOrigin, Signature,
                              SignatureMorphism)
from plts_toolkit.core.latex import tex_element, tex_name, tex_pair, tex_set

Colors = Dict[str, str]
ROW_LIMIT = 300          # longer tables are cut (Export to LaTeX or the editors show everything)
MATH_CELLS_LIMIT = 80    # beyond this many rows, table cells are plain text (typesetting thousands is slow)
SHORT_DESCRIPTION = 220  # longer descriptions are folded


# ------------------------------------------------------------------ helpers
def M(tex: str) -> str:
    """Inline math."""
    return r"\(" + escape(tex, quote=False) + r"\)"


def D(tex: str) -> str:
    """Display math."""
    return r"\[" + escape(tex, quote=False) + r"\]"


def _p(html: str) -> str:
    return f"<p>{html}</p>"


def _ul(items: Iterable[str]) -> str:
    items = list(items)
    return "<ul>" + "".join(f"<li>{x}</li>" for x in items) + "</ul>" if items else ""


def _table(headers: Sequence[str], rows: Sequence[Sequence[str]]) -> str:
    head = "".join(f"<th>{h}</th>" for h in headers)
    body = "".join("<tr>" + "".join(f"<td>{x}</td>" for x in r) + "</tr>" for r in rows)
    return f"<table><tr>{head}</tr>{body}</table>"


def section(title: str, note: str = "") -> str:
    return f"<h4>{title}" + (f" <span class='count'>{note}</span>" if note else "") + "</h4>"


def chips(*items: Tuple[str, str]) -> str:
    """A row of key numbers: (value, label) pairs."""
    return ("<div class='chips'>" + "".join(f"<span class='chip'><b>{v}</b> {escape(k)}</span>" for v, k in items)
            + "</div>")


def _limit(rows: List, what: str) -> Tuple[List, str]:
    if len(rows) <= ROW_LIMIT:
        return rows, ""
    return rows[:ROW_LIMIT], (f"<p class='muted'>First {ROW_LIMIT} of {len(rows):,} {what} "
                              "(the editor and the LaTeX export show all).</p>")


class _Cells:
    """Formats table cells as math, or as plain text when the table is large."""

    def __init__(self, n_rows: int):
        self.math = n_rows <= MATH_CELLS_LIMIT

    def name(self, s: str) -> str:
        return M(tex_name(s)) if self.math else escape(s)

    def pair(self, p) -> str:
        return M(tex_pair(p)) if self.math else pair_str(p)

    def names(self, xs: Iterable[str]) -> str:
        xs = list(xs)
        if not xs:
            return "<span class='muted'>none</span>"
        return M(", ".join(tex_name(x) for x in xs)) if self.math else ", ".join(escape(x) for x in xs)


def _description(obj) -> str:
    """User text as written ($…$ in it is typeset); long texts are folded."""
    d = getattr(obj, "description", "")
    if not d:
        return ""
    full = escape(d, quote=False).replace("\n", "<br>")
    if len(d) <= SHORT_DESCRIPTION:
        return f"<p class='desc'>{full}</p>"
    return f"<details class='desc'><summary>Description</summary><p>{full}</p></details>"


def _origin(obj) -> str:
    o = getattr(obj, "origin", None)
    if isinstance(o, ReductOrigin):
        return _p("Reduct of <b>" + escape(o.source.name) + "</b> along <b>" + escape(o.sigma.name) + "</b> "
                  + M("=(f,g)") + ": " + M(r"R(w,a,v) = R'(w,g(a),v),\ V(w,p) = V'(w,f(p))"))
    return ""


# ------------------------------------------------------------------ algebra
def _chain_rules(L: Lattice) -> List[str]:
    return [M(r"x \sqcap y = \min(x, y)"), M(r"x \sqcup y = \max(x, y)"),
            M(rf"x \to y = {tex_element(L.top)}") + " if " + M(r"x \leq y") + ", else " + M(r"x \to y = y")]


def _is_chain(L: Lattice) -> bool:
    if isinstance(L, Chain):
        return True
    return all(L.leq(a, b) or L.leq(b, a) for a in L.elements for b in L.elements)


def lattice(L: Lattice, c: Colors) -> str:
    size = str(len(L.elements)) if L.is_finite else "∞"
    head = (_description(L)
            + chips((size, "elements"), (M(tex_element(L.bottom)), "bottom"), (M(tex_element(L.top)), "top"),
                    ("✓", "chain" if _is_chain(L) else "distributive")))
    residuum = D(r"a \sqcap b \leq c \iff b \leq a \to c")
    if not L.is_finite:
        return (head + section("Operations") + _ul(_chain_rules(L) if isinstance(L, Chain) else [])
                + section("Why it is a complete distributive residuated lattice") + _ul(escape(x) for x in L.facts()))
    els = list(L.elements)
    imp = [[M(tex_element(a))] + [M(tex_element(L.implies(a, b))) for b in els] for a in els]
    return (head + section("Elements") + _p(M(tex_set(els)))
            + section("Implication", "residuum of the meet") + residuum
            + _table([M(r"a \to b")] + [M(tex_element(b)) for b in els], imp))


TWIST_DEFINITION = (
    "<table class='defs'>"
    "<tr><td>" + M(r"\tneg(x_1,y_1)") + "</td><td>" + M(r"= (y_1,x_1)") + "</td></tr>"
    "<tr><td>" + M(r"(x_1,y_1) \tleq (x_2,y_2)") + "</td><td>" + M(r"\iff x_1 \leq x_2,\ y_2 \leq y_1") + "</td></tr>"
    "<tr><td>" + M(r"(x_1,y_1) \tmeet (x_2,y_2)") + "</td><td>" + M(r"= (x_1 \sqcap x_2,\ y_1 \sqcup y_2)") + "</td></tr>"
    "<tr><td>" + M(r"(x_1,y_1) \tjoin (x_2,y_2)") + "</td><td>" + M(r"= (x_1 \sqcup x_2,\ y_1 \sqcap y_2)") + "</td></tr>"
    "<tr><td>" + M(r"(x_1,y_1) \odot (x_2,y_2)") + "</td><td>"
    + M(r"= (x_1 \sqcap x_2,\ (x_1 \to y_2) \sqcap (x_2 \to y_1))") + "</td></tr>"
    "<tr><td>" + M(r"(x_1,y_1) \Rightarrow (x_2,y_2)") + "</td><td>"
    + M(r"= ((x_1 \to x_2) \sqcap (y_2 \to y_1),\ x_1 \sqcap y_2)") + "</td></tr></table>")


def twist_structure(T: TwistStructure, c: Colors) -> str:
    L = T.lattice
    size = str(len(T.elements)) if T.is_finite else "∞"
    out = (_description(T)
           + chips((escape(L.name), "base lattice"), (size, "pairs"), (M(tex_pair(T.top)), "top"),
                   (M(tex_pair(T.bottom)), "bottom"))
           + section("Definition", "(t, f): evidence for, evidence against") + TWIST_DEFINITION)
    if not T.is_finite:
        return out + _p("Every pair " + M("(t,f)") + " with " + M(r"t, f \in A") + ", the square "
                        + M("[" + tex_element(L.bottom) + "," + tex_element(L.top) + "]^2") + ".")
    els = sorted(T.elements, key=lambda x: (-sum(T.truth_leq(y, x) for y in T.elements), x))
    return (out + section("Elements", "highest in the truth order first")
            + _p(" &nbsp; ".join(M(tex_pair(x)) for x in els)))


def _filter_set(F: PrimeFilter) -> str:
    if isinstance(F, ThresholdFilter):
        return r"\{x : x " + (">" if F.strict else r"\geq") + " " + tex_element(F.bound) + r"\}"
    return tex_set(sorted(F.elements))


def lattice_filter(F: PrimeFilter, c: Colors) -> str:
    return (_description(F) + chips((escape(F.lattice.name), "lattice"), ("✓", "prime")) + D("F = " + _filter_set(F))
            + section("Why it is prime") + _ul(escape(x) for x in F.facts()))


def twist_filter(F: TwistFilter, c: Colors) -> str:
    LF = F.lattice_filter
    T = F.twist_structure
    out = (chips((escape(T.name), "twist structure"), (escape(LF.name), "prime filter"))
           + D(r"F \times A = \{(t,f) : t \in F\},\qquad F = " + _filter_set(LF)))
    if T.is_finite:
        out += section("Designated values", f"{len(F.elements)} of {len(T.elements)}") + _p(
            " &nbsp; ".join(M(tex_pair(x)) for x in sorted(F.elements)))
    return out


# ----------------------------------------------------------- signatures
def signature(S: Signature, c: Colors) -> str:
    return (chips((str(len(S.propositions)), "propositions"), (str(len(S.actions)), "actions"))
            + section("Propositions") + _p(M(tex_set(sorted(S.propositions), tex_name)))
            + section("Actions") + _p(M(tex_set(sorted(S.actions), tex_name))))


def signature_morphism(s: SignatureMorphism, c: Colors) -> str:
    rows = [[M(tex_name(p)), M(r"\mapsto"), M(tex_name(q))] for p, q in sorted(s.prop_map.items())]
    acts = [[M(tex_name(a)), M(r"\mapsto"), M(tex_name(b))] for a, b in sorted(s.act_map.items())]
    return (chips((escape(s.source.name), "from"), (escape(s.target.name), "to"))
            + section("Propositions", M("f")) + _table([M("p"), "", M("f(p)")], rows)
            + section("Actions", M("g")) + _table([M("a"), "", M("g(a)")], acts))


# ----------------------------------------------------------- structures
def _structure_chips(obj, *extra: Tuple[str, str]) -> str:
    n_tr = sum(1 for _ in obj.transitions())
    return chips((f"{len(obj.worlds):,}", "states"), (f"{n_tr:,}", "transitions"),
                 (str(len(obj.actions)), "actions"), *extra,
                 (M(tex_name(obj.initial_world.short_name)), "initial"))


def _transitions(obj, weighted: bool = True) -> str:
    items = list(obj.transitions())
    if not items:
        return _p(f"<span class='muted'>No transitions (every weight is {M('(0,1)')}).</span>")
    cells = _Cells(min(len(items), ROW_LIMIT))
    rows = [[cells.name(t[1].short_name), cells.name(t[0]), cells.name(t[2].short_name)]
            + ([cells.pair(t[3])] if weighted else []) for t in items]
    rows, more = _limit(rows, "transitions")
    head = [M("w"), M("a"), M("v")] + ([M("R(w,a,v)")] if weighted else [])
    return _table(head, rows) + more


def frame(F: Frame, c: Colors) -> str:
    return (_description(F) + _origin(F)
            + _structure_chips(F, (escape(F.twist_structure.name), "twist structure"))
            + section("Transitions", M(r"R(w,a,v) \neq (0,1)")) + _transitions(F))


def model(M_: Model, c: Colors) -> str:
    T = M_.twist_structure
    props = sorted(M_.propositions)
    cells = _Cells(min(len(M_.worlds), ROW_LIMIT))
    rows, more = _limit([[cells.name(w.short_name)] + [cells.pair(M_.value(w, p)) for p in props]
                         for w in M_.worlds], "states")
    return (_description(M_) + _origin(M_)
            + _structure_chips(M_, (str(len(props)), "propositions"), (escape(T.name), "twist structure"))
            + section("Transitions", M(r"R(w,a,v) \neq (0,1)")) + _transitions(M_)
            + section("Valuation", M(r"V(w,p)")) + _table([M("w")] + [M(tex_name(p)) for p in props], rows) + more)


def filtered_model(FM: FilteredModel, c: Colors) -> str:
    cells = _Cells(min(len(FM.worlds), ROW_LIMIT))
    props, more = _limit([[cells.name(w.short_name), cells.names(sorted(FM.true_propositions(w)))]
                          for w in FM.worlds], "states")
    return (_description(FM)
            + _structure_chips(FM, (escape(FM.model.name), "PLTS"), (escape(FM.twist_filter.name), "filter"))
            + _p("Keeps what is designated: " + M(r"R(w,a,v) \in F \times A") + ", " + M(r"V(w,p) \in F \times A") + ".")
            + section("Transitions") + _transitions(FM, weighted=False)
            + section("Propositions that hold") + _table([M("w"), ""], props) + more)


def morphism(h: FrameMorphism, c: Colors) -> str:
    is_model = isinstance(h, ModelMorphism)
    conds = [M(r"R(w,a,v) \tleq R'(h(w),a,h(v))")]
    if is_model:
        conds.append(M(r"V(w,p) \tleq V'(h(w),p)"))
    if h.preserve_initial:
        conds.append(M(r"h(w_0) = w'_0"))
    cells = _Cells(min(len(h.mapping), ROW_LIMIT))
    rows, more = _limit([[cells.name(w.name), "↦" if not cells.math else M(r"\mapsto"), cells.name(v.name)]
                         for w, v in h.mapping.items()], "states")
    return (_description(h)
            + chips((escape(h.source.name), "from"), (escape(h.target.name), "to"), (f"{len(h.mapping):,}", "states"))
            + section("Conditions", "all hold") + _ul("✓ " + x for x in conds)
            + section("Mapping") + _table([M("w"), "", M("h(w)")], rows) + more)


# ----------------------------------------------------------- satisfaction results
RESULT_ROWS = 500   # states listed in the panel (the LaTeX report lists all)


def _mark(ok: bool, text: bool = False) -> str:
    if text:
        return f"<span class='mark {'ok' if ok else 'no'}'>{'✓ designated' if ok else '✗ not designated'}</span>"
    return f"<span class='mark {'ok' if ok else 'no'}'>{'✓' if ok else '✗'}</span>"


def designation(value, twist_filter: Optional[TwistFilter]) -> str:
    """✓ / ✗ for membership in the chosen twist filter (nothing without a filter)."""
    return "" if twist_filter is None else _mark(value in twist_filter, text=True)


def verdict(lhs_tex: str, value, twist_filter: Optional[TwistFilter], where: str) -> str:
    """The result line: (… ⊨ φ) = value, and whether the chosen twist filter designates it."""
    mark = designation(value, twist_filter)
    return (f"<div class='verdict'><div class='muted small'>{where}</div>"
            f"<div class='big'>{M(lhs_tex)} = {M(tex_pair(value))}</div>"
            + (f"<div>{mark}</div>" if mark else "") + "</div>")


def _labels(filters: Sequence[TwistFilter]) -> List[str]:
    return [M(f"F_{{{i}}}") for i in range(1, len(filters) + 1)]


def _where(model_name: str, filters: Sequence[TwistFilter], what: str) -> str:
    f = ""
    if len(filters) == 1:
        f = f" · filter <b>{escape(filters[0].name)}</b>"
    elif filters:
        f = f" · {len(filters)} filters compared"
    return f"{what} <b>{escape(model_name)}</b>{f}"


def explain_link(state: str, formula_text: str) -> str:
    """A link that asks the window to explain (state ⊨ formula)."""
    data = base64.urlsafe_b64encode(json.dumps([state, formula_text]).encode()).decode()
    return f"explain:{data}"


def decode_explain_link(arg: str) -> Tuple[str, str]:
    state, text = json.loads(base64.urlsafe_b64decode(arg.encode()).decode())
    return state, text


def local_result(ev, filters: Sequence[TwistFilter], explanation=None, back: bool = False) -> str:
    """The value at one state, read through each chosen filter, and how it is computed."""
    w = ev.world
    where = _where(ev.model.name, filters, f"State <b>{escape(w.name)}</b> of")
    lhs = "(" + tex_name(w.name) + r" \pmodels \varphi)"
    html = "<p class='small'><a href='back:'>← Back to the previous results</a></p>" if back else ""
    html += verdict(lhs, ev.value, filters[0] if len(filters) == 1 else None, where)
    html += _p(M(r"\varphi = " + ev.formula.to_latex()))
    if len(filters) > 1:
        rows = [[lbl, escape(F.name), _mark(ev.value in F, text=True)] for lbl, F in zip(_labels(filters), filters)]
        html += section("Twist filters") + _table(["", "Filter", ""], rows)
    if explanation is not None:
        html += section("How the value is computed") + explanation_html(explanation)
    return html


_KIND_NAMES = {"Const": "constant", "Atom": "valuation", "Not": "negation", "And": "weak meet", "Or": "weak join",
               "Implies": "implication", "Iff": "equivalence", "Diamond": "diamond", "Box": "box"}


def explanation_html(step, depth: int = 0) -> str:
    """The steps of Definition 3 at one state, as a tree: each subformula, its value and the rule; for
    ⟨a⟩ and [a] the terms R(w, a, v) ⊙ (v ⊨ ψ) of the join (the states are links that explain ψ there)."""
    w = tex_name(step.world.name)
    head = (M(f"({w} \\pmodels {step.formula.to_latex()})") + " = " + M(tex_pair(step.value))
            + f" <span class='muted small'>{_KIND_NAMES.get(type(step.formula).__name__, '')}: </span>"
            + f"<span class='small'>{M(step.rule)}</span>")
    body = ""
    if step.terms or step.join is not None:
        box = type(step.formula).__name__ == "Box"
        arg = step.argument
        if not step.terms:
            body += _p("<span class='muted'>No successors by this action: the join is "
                       + M(r"\bot = " + tex_pair(step.join)) + ("; its negation is " + M(tex_pair(step.value))
                                                                   if box else "") + ".</span>")
        else:
            head_row = [M("v"), M("R(w,a,v)"), M((r"\tneg" if box else "") + r"(v \pmodels \psi)"), M(r"R \odot \ldots"), ""]
            rows = []
            for t in step.terms:
                link = f"<a href='{explain_link(t.state.name, str(arg))}' title='Explain ψ at this state'>" \
                       f"{M(tex_name(t.state.name))}</a>"
                rows.append([link, M(tex_pair(t.weight)), M(tex_pair(t.argument)), M(tex_pair(t.product)),
                             "<span class='muted small'>= the join</span>" if t.gives_join else ""])
            body += _p(M(r"\psi = " + arg.to_latex())) + _table(head_row, rows)
            if step.more_terms:
                body += f"<p class='muted small'>…and {step.more_terms:,} more successors.</p>"
            reached = any(t.gives_join for t in step.terms)
            body += _p("Join of the terms: " + M(tex_pair(step.join))
                       + (", negated: " + M(tex_pair(step.value)) if box else "")
                       + ("" if reached else " <span class='muted small'>(not reached by a single successor)"
                                             "</span>"))
    if step.children:
        body += "".join(f"<li>{explanation_html(c, depth + 1)}</li>" for c in step.children).join(
            ["<ul class='tree'>", "</ul>"])
    if not body:
        return head
    opened = " open" if depth < 2 else ""
    return f"<details class='step'{opened}><summary>{head}</summary>{body}</details>"


def global_result(ev, filters: Sequence[TwistFilter], only_disagree: bool = False) -> str:
    """The global value, the filters side by side, and every state's value (the first RESULT_ROWS).
    With several filters, `only_disagree` lists only the states where the filters answer differently."""
    items = list(ev.values.items())
    n = len(items)
    where = _where(ev.model.name, filters, f"Meet over all {n:,} states of")
    g = ev.value
    if len(filters) == 1:
        F = filters[0]
        html = verdict(r"M \pmodels \varphi", g, F, where)
        html += f"<p><b>{ev.count(F):,}</b> of {n:,} states designated</p>"
    else:
        html = verdict(r"M \pmodels \varphi", g, None, where)
    labels = _labels(filters)
    disagree = [(w, v) for w, v in items if len({v in F for F in filters}) > 1] if len(filters) > 1 else []
    if len(filters) > 1:
        rows = [[lbl, escape(F.name), _mark(g in F), f"<b>{ev.count(F):,}</b> of {n:,}"]
                for lbl, F in zip(labels, filters)]
        html += (section("Twist filters side by side")
                 + _table(["", "Filter", M(r"M \pmodels_F \varphi"), "states designating " + M(r"\varphi")], rows)
                 + f"<p class='muted'>The filters agree at {n - len(disagree):,} of {n:,} states.</p>")
    shown = disagree if only_disagree and len(filters) > 1 else items
    cells = _Cells(len(shown) if len(shown) <= MATH_CELLS_LIMIT else MATH_CELLS_LIMIT + 1)
    text = str(ev.formula)
    rows = [[f"<a href='{explain_link(w.name, text)}' title='How this value is computed'>{cells.name(w.name)}</a>",
             cells.pair(v)] + [_mark(v in F) for F in filters] for w, v in shown[:RESULT_ROWS]]
    head = [M("w"), M(r"(w \pmodels \varphi)")] + (["designated"] if len(filters) == 1 else labels)
    note = ""
    if len(filters) > 1:
        note = (f"<a href='view:all'>show all {n:,}</a>" if only_disagree
                else f"<a href='view:disagree'>show only the {len(disagree):,} where the filters disagree</a>"
                if disagree else "")
    html += section("States where the filters disagree" if only_disagree and len(filters) > 1 else "States",
                    note)
    if shown:
        html += _table(head, rows)
    else:
        html += "<p class='muted'>None: the filters agree everywhere.</p>"
    html += "<p class='muted small'>Click a state to see how its value is computed.</p>"
    if len(shown) > RESULT_ROWS:
        html += f"<p class='muted'>First {RESULT_ROWS} of {len(shown):,} states; Export report… lists all.</p>"
    return html


def library_result(evaluations: Sequence, filters: Sequence[TwistFilter], world=None) -> str:
    """Several saved formulas checked in one model: a row per formula, a column per filter."""
    if not evaluations:
        return "<p class='muted'>Tick the formulas to check in the library.</p>"
    M_ = evaluations[0].model
    n = len(M_.worlds)
    html = (f"<div class='muted small'>{_where(M_.name, filters, f'{len(evaluations)} formulas in')}</div>")
    labels = _labels(filters)
    if len(filters) > 1:
        html += "<p class='small'>" + " · ".join(f"{lbl} {escape(F.name)}" for lbl, F in zip(labels, filters)) + "</p>"
    head = ["Formula", M(r"\varphi"), M(r"(M \pmodels \varphi)")]
    if world is not None:
        head.append(M("(" + tex_name(world.name) + r" \pmodels \varphi)"))
    head += labels if len(filters) > 1 else (["designated"] if filters else [])
    rows = []
    for e in evaluations:
        row = [f"<b>{escape(e.name)}</b>", M(e.formula.to_latex()), M(tex_pair(e.value))]
        if world is not None:
            row.append(M(tex_pair(e.values[world])))
        row += [f"{_mark(e.value in F)} <span class='muted small'>{e.count(F):,}/{n:,}</span>" for F in filters]
        rows.append(row)
    html += _table(head, rows)
    if filters:
        html += ("<p class='muted small'>✓ / ✗: whether the filter designates the global value; "
                 "k/n: the states where it designates φ.</p>")
    return html


# ------------------------------------------------- classical ⊨ in a filtered model M_F
def _classical_where(fm, what: str) -> str:
    return (f"{what} <b>{escape(fm.name)}</b> · the LTS of <b>{escape(fm.model.name)}</b> filtered by "
            f"<b>{escape(fm.twist_filter.name)}</b> · classical")


def _holds(ok: bool) -> str:
    return f"<span class='mark {'ok' if ok else 'no'}'>{'✓ holds' if ok else '✗ does not hold'}</span>"


def _classical_verdict(lhs_tex: str, rhs_tex: str, ok: bool, where: str) -> str:
    rel = r"\models" if ok else r"\not\models"
    return (f"<div class='verdict'><div class='muted small'>{where}</div>"
            f"<div class='big'>{M(lhs_tex + ' ' + rel + ' ' + rhs_tex)}</div><div>{_holds(ok)}</div></div>")


def classical_local_result(ev) -> str:
    """w ⊨ φ in M_F (classical satisfaction of an LTS)."""
    w = ev.world
    html = _classical_verdict(tex_name(w.name), r"\varphi", ev.holds,
                              _classical_where(ev.fmodel, f"State <b>{escape(w.name)}</b> of"))
    return html + _p(M(r"\varphi = " + ev.formula.to_latex()))


def classical_global_result(ev) -> str:
    """M_F ⊨ φ, and the states where φ holds (the first RESULT_ROWS)."""
    worlds = list(ev.fmodel.worlds)
    n, k = len(worlds), len(ev.states)
    html = _classical_verdict("M_F", r"\varphi", ev.holds, _classical_where(ev.fmodel, f"All {n:,} states of"))
    html += _p(M(r"\varphi = " + ev.formula.to_latex()))
    html += f"<p><b>{k:,}</b> of {n:,} states satisfy " + M(r"\varphi") + "</p>"
    shown = worlds[:RESULT_ROWS]
    cells = _Cells(len(shown))
    html += section("States") + _table([M("w"), M(r"w \models \varphi")],
                                       [[cells.name(w.name), _mark(w in ev.states)] for w in shown])
    if n > RESULT_ROWS:
        html += f"<p class='muted'>First {RESULT_ROWS} of {n:,} states; Export report… lists all.</p>"
    return html


def classical_library_result(evaluations: Sequence, world=None) -> str:
    """Several saved formulas checked classically in one filtered model."""
    if not evaluations:
        return "<p class='muted'>Tick the formulas to check in the library.</p>"
    fm = evaluations[0].fmodel
    n = len(fm.worlds)
    html = f"<div class='muted small'>{_classical_where(fm, f'{len(evaluations)} formulas in')}</div>"
    head = ["Formula", M(r"\varphi"), M(r"M_F \models \varphi")]
    if world is not None:
        head.append(M(tex_name(world.name) + r" \models \varphi"))
    head.append("states")
    rows = []
    for e in evaluations:
        row = [f"<b>{escape(e.name)}</b>", M(e.formula.to_latex()), _mark(e.holds)]
        if world is not None:
            row.append(_mark(e.holds_at(world)))
        rows.append(row + [f"<span class='muted small'>{len(e.states):,}/{n:,}</span>"])
    return html + _table(head, rows) + ("<p class='muted small'>✓ / ✗: whether φ holds; "
                                        "k/n: the states where it holds.</p>")


def formula(f, c: Colors) -> str:
    """A saved formula of the library."""
    atoms, acts = sorted(f.formula.atoms()), sorted(f.formula.actions())
    return (_description(f)
            + chips((escape(f.signature.name), "signature"), (str(len(atoms)), "propositions"),
                    (str(len(acts)), "actions"))
            + D(r"\varphi = " + f.to_latex())
            + _p("<span class='muted'>As typed:</span> <code>" + escape(f.text) + "</code>")
            + _p(f"<a href='use:{escape(f.name)}'>Use in the Satisfaction panel</a> · "
                 f"<a href='translate:{escape(f.name)}'>Translate along a signature morphism…</a>"))


def condition_result(check) -> str:
    """The satisfaction condition (M'|σ, w ⊨ φ) = (M', w ⊨ σ(φ)) at every state."""
    rows_all = check.rows
    bad = [r for r in rows_all if not r.holds]
    n = len(rows_all)
    sigma = check.sigma
    equation = M(r"(M'|_\sigma, w \pmodels \varphi) = (M', w \pmodels \sigma(\varphi))")
    outcome = "holds at all" if not bad else f"fails at {len(bad):,} of"
    html = (f"<div class='verdict'><div class='muted small'>Satisfaction condition for <b>{escape(sigma.name)}</b> "
            f"in <b>{escape(check.model.name)}</b></div>"
            f"<div class='big'>{equation}</div>"
            f"<div>{_mark(not bad)} {outcome} {n:,} states</div></div>")
    html += (_p(M(r"\varphi = " + check.formula.to_latex()) + " over " + escape(sigma.source.name))
             + _p(M(r"\sigma(\varphi) = " + check.translated.to_latex()) + " over " + escape(sigma.target.name)))
    shown = (bad or rows_all)[:RESULT_ROWS]
    cells = _Cells(len(shown) if len(shown) <= MATH_CELLS_LIMIT else MATH_CELLS_LIMIT + 1)
    rows = [[cells.name(r.state.name), cells.pair(r.reduct_value), cells.pair(r.translated_value), _mark(r.holds)]
            for r in shown]
    html += section("States" if not bad else "States where the two sides differ") + _table(
        [M("w"), M(r"(M'|_\sigma, w \pmodels \varphi)"), M(r"(M', w \pmodels \sigma(\varphi))"), "equal"], rows)
    if len(bad or rows_all) > RESULT_ROWS:
        html += f"<p class='muted'>First {RESULT_ROWS} of {len(bad or rows_all):,}; Export report… lists all.</p>"
    return html


RENDERERS: Dict[str, Callable[[Any, Colors], str]] = {
    "lattice": lattice, "lattice_filter": lattice_filter, "twist_structure": twist_structure,
    "twist_filter": twist_filter, "signature": signature, "signature_morphism": signature_morphism,
    "frame": frame, "model": model, "filtered_model": filtered_model,
    "frame_morphism": morphism, "model_morphism": morphism, "formula": formula,
}


def render(kind: str, obj: Any, colors: Colors) -> str:
    return RENDERERS[kind](obj, colors)


# ------------------------------------------------------------------ help
LEGEND = [  # button, what to type, name, meaning
    (r"\Box", "[a]", "Box", r"[a]\varphi = \neg\langle a\rangle\neg\varphi"),
    (r"\Diamond", "&lt;a&gt;", "Diamond", r"(w \pmodels \langle a\rangle\varphi) = "
                                          r"\tbigjoin_{v \in W} R(w,a,v) \odot (v \pmodels \varphi)"),
    (r"\neg", "~", "Negation", r"(w \pmodels \neg\varphi) = \tneg(w \pmodels \varphi)"),
    (r"\limp", "-&gt;", "Implication", r"\varphi \limp \psi = \neg(\varphi \wedge \neg\psi)"),
    (r"\liff", "&lt;-&gt;", "Equivalence", r"\varphi \liff \psi = (\varphi \limp \psi) \wedge (\psi \limp \varphi)"),
    (r"\wedge", "&amp;", "Conjunction", r"(w \pmodels \varphi \wedge \psi) = (w \pmodels \varphi) \tmeet (w \pmodels \psi)"),
    (r"\vee", "|", "Disjunction", r"\varphi \vee \psi = \neg(\neg\varphi \wedge \neg\psi)"),
    (r"\bot", "0 or BOT", "Bottom", r"(w \pmodels \bot) = (0, 1)"),
    (r"\top", "1 or TOP", "Top", r"\top = \neg\bot, \ (w \pmodels \top) = (1, 0)"),
]


def symbol_legend(c: Colors) -> str:
    rows = [[M(sym), f"<code>{typed}</code>", name, M(meaning)] for sym, typed, name, meaning in LEGEND]
    return (_table(["Symbol", "Type", "Name", "Meaning"], rows)
            + _p(r"Precedence, loosest first: \(\liff\), \(\limp\) (to the right), \(\vee\), \(\wedge\), "
                 r"then \(\neg\), \(\langle a\rangle\), \([a]\).")
            + _p("In descriptions you can write LaTeX between <code>$…$</code> (inline) or <code>$$…$$</code> "
                 "(display). Besides standard LaTeX, the twist notation is available as "
                 + ", ".join(f"<code>{escape(k)}</code> {M(k)}" for k in
                             (r"\tmeet", r"\tjoin", r"\tneg", r"\tleq", r"\limp", r"\liff")) + "."))


DEFINITIONS = r"""
    <h3>Base algebra (Section 2)</h3>
    <p>\(A = (A, \leq)\) is a complete distributive residuated lattice: bounded by \(0\) and \(1\), with \(\sqcap\),
    \(\sqcup\) satisfying the distributive laws, and the implication given by</p>
    \[a \sqcap b \leq c \iff b \leq a \to c.\]
    <p>The toolkit computes \(a \to c\) as the largest \(b\) with \(a \sqcap b \leq c\); it is never typed in.
    A closed real interval \([a, b]\) is an infinite complete chain: \(x \sqcap y = \min(x,y)\),
    \(x \sqcup y = \max(x,y)\), and \(x \to y\) is the top if \(x \leq y\) and \(y\) otherwise. Values are exact
    rationals.</p>
    <h3>Twist structure (Definition 1)</h3>
    <p>\((A^2, \tleq)\) with, for \(x_1, x_2, y_1, y_2 \in A\):</p>
    <p>@TWIST@</p>
    <p>\(\Rightarrow\) is the right adjoint of \(\odot\): \(x \odot y \tleq z \iff x \tleq y \Rightarrow z\);
    \(\tneg\) is an involution reversing \(\tleq\).</p>
    <h3>PLTS (Definition 2)</h3>
    <p>An \((A, \mathrm{Act}, \mathrm{Prop})\)-PLTS is \((W, R, V)\) with \(W\) non-empty,
    \(R : W \times \mathrm{Act} \times W \to A^2\) and \(V : W \times \mathrm{Prop} \to A^2\); anything not given is
    \((0, 1)\).</p>
    <h3>Satisfaction (Definition 3 and (1))</h3>
    <p>\(\pmodels\) is the paraconsistent satisfaction of a PLTS (its values are in \(A^2\)); \(\models\) is
    reserved for the classical satisfaction of an LTS.</p>
    \[(w \pmodels \bot) = (0,1) \qquad (w \pmodels p) = V(w,p) \qquad (w \pmodels \neg\varphi) = \tneg(w \pmodels \varphi)\]
    \[(w \pmodels \varphi \wedge \varphi') = (w \pmodels \varphi) \tmeet (w \pmodels \varphi') \qquad
      (w \pmodels \langle a\rangle\varphi) = \tbigjoin_{v \in W} \big(R(w,a,v) \odot (v \pmodels \varphi)\big)\]
    \[(M \pmodels \varphi) = \tbigmeet_{w \in W} (w \pmodels \varphi)\]
    <p>Abbreviations: \(\top = \neg\bot\), \(\varphi \vee \varphi' = \neg(\neg\varphi \wedge \neg\varphi')\),
    \(\varphi \limp \varphi' = \neg(\varphi \wedge \neg\varphi')\),
    \(\varphi \liff \varphi' = (\varphi \limp \varphi') \wedge (\varphi' \limp \varphi)\),
    \([a]\varphi = \neg\langle a\rangle\neg\varphi\).</p>
    <h3>Toolkit extensions</h3>
    <ul>
      <li><b>Prime filter</b> \(F \subsetneq A\), non-empty: \(a \in F \text{ and } b \in F \iff a \sqcap b \in F\)
          and \(a \in F \text{ or } b \in F \iff a \sqcup b \in F\); its <b>twist filter</b> is \(F \times A\).</li>
      <li><b>Signature</b> \(\Sigma = (\mathrm{Prop}, \mathrm{Act})\) and <b>signature morphisms</b>
          \(\sigma = (f, g) : \Sigma \to \Sigma'\); a <b>frame</b> is \((W, w_0, R)\) and a <b>PLTS model</b> adds
          \(V\).</li>
      <li><b>Filtered model</b> \(M_F\): the LTS that keeps the transitions and propositions whose value is in
          \(F \times A\). It is evaluated with the classical satisfaction \(\models\) (choose it in the
          Satisfaction panel): \(w \models p\) iff \(V(w,p) \in F \times A\); \(\neg\), \(\wedge\) as usual;
          \(w \models \langle a\rangle\varphi\) iff \(v \models \varphi\) for some \(v\) with
          \(R(w,a,v) \in F \times A\); \(M_F \models \varphi\) iff \(w \models \varphi\) for every \(w\).</li>
      <li><b>Reduct</b> \(M'|_\sigma\): \(R(w,a,v) = R'(w,g(a),v)\), \(V(w,p) = V'(w, f(p))\), and
          \((M'|_\sigma \pmodels \varphi) = (M' \pmodels \sigma(\varphi))\).</li>
      <li><b>Frame morphism</b> \(h\): total, \(h(w_0) = w'_0\) (optional), \(R(w,a,v) \tleq R'(h(w),a,h(v))\);
          a <b>model morphism</b> also has \(V(w,p) \tleq V'(h(w), p)\).</li>
    </ul>"""


def definitions(c: Colors) -> str:
    return DEFINITIONS.replace("@TWIST@", TWIST_DEFINITION)


WELCOME_STEPS = [  # (link, title, LaTeX or text under it)
    ("new:lattice", "Lattice", r"\((A, \sqcap, \sqcup, \to)\)"),
    ("new:twist_structure", "Twist structure", r"\(A \times A\)"),
    ("new:lattice_filter", "Prime filter", r"\(F \subsetneq A\)"),
    ("new:signature", "Signature", r"\((\mathrm{Prop}, \mathrm{Act})\)"),
    ("new:frame", "Frame", r"\((W, w_0, R)\)"),
    ("new:model", "PLTS model", r"\((W, R, V)\)"),
]
WELCOME_MORE = [
    ("load:", "Load saved objects", "Ctrl+O"), ("calc:", "Algebra calculator", "Ctrl+K"),
    ("help:definitions", "Definitions", "the theory"), ("help:shortcuts", "Shortcuts", "keyboard"),
]


def welcome(c: Colors) -> str:
    """A start page: the order in which objects are built, as cards; each card opens its editor."""
    steps = "<span class='arrow'>→</span>".join(
        f"<a class='tile' href='{href}'><b>{title}</b><span class='sub'>{sub}</span></a>" for href, title, sub in WELCOME_STEPS)
    more = "".join(f"<a class='tile small' href='{href}'><b>{title}</b><span class='sub'>{keys(sub)}</span></a>"
                   for href, title, sub in WELCOME_MORE)
    return (f"<h2>PLTS Toolkit</h2><p class='muted'>Paraconsistent labelled transition systems over twist "
            f"structures.</p>{section('Build')}<div class='tiles'>{steps}</div>"
            f"{section('Then')}<p class='muted small'>Evaluate formulas below · File → New for filtered models, "
            f"reducts and morphisms · Object → Export to LaTeX</p><div class='tiles'>{more}</div>")


SHORTCUTS = [
    ("Ctrl+O", "Load saved objects"), ("Ctrl+N", "New object menu"), ("Ctrl+K", "Algebra calculator"),
    ("Ctrl+E", "Edit the selected frame or model"), ("Ctrl+D", "Draw (visualize) the selected object"),
    ("Ctrl+Shift+E", "Export the selected object to LaTeX"),
    ("Ctrl+W", "Close the selected object (it stays saved)"), ("Shift+Del", "Delete the selected object from disk"),
    ("Ctrl+F", "Search the Project Explorer"), ("Ctrl+L", "Go to the formula field"),
    ("Enter / Ctrl+Enter", "Local / global satisfaction"), ("Up / Down in the formula field", "Formula history"),
    ("Ctrl+S in the formula field", "Save the formula to the library"),
    ("Ctrl+Z / Ctrl+Y (Ctrl+Shift+Z)", "Undo / redo in the frame and model editors"),
    ("Ctrl+= / Ctrl+- / Ctrl+0", "Larger / smaller / default text"), ("Ctrl+Shift+D", "Light / dark theme"),
    ("Alt+Left (⌘[ on macOS)", "Back to the previous page of the details panel"),
    ("F5", "Re-read the files from disk"), ("Esc", "Close the notice at the top of the window"),
]


def keys(text: str) -> str:
    """Shortcut text as the platform shows it: Ctrl is ⌘ on macOS (Qt maps it there too)."""
    return text.replace("Ctrl+", "⌘").replace("Shift+", "⇧") if sys.platform == "darwin" else text


def shortcuts(c: Colors) -> str:
    return _table(["Keys", "Action"], [[f"<code>{keys(k)}</code>", d] for k, d in SHORTCUTS])


def about(version: str, user_dir: str, data_dir: str, latex_root: str, log_file: str) -> str:
    """Version and the folders in use (Help → About)."""
    rows = [["Your folder", f"<code>{escape(user_dir)}</code>"], ["Objects and formulas", f"<code>{escape(data_dir)}</code>"],
            ["LaTeX exports", f"<code>{escape(latex_root)}</code>"], ["Log", f"<code>{escape(log_file)}</code>"]]
    return (chips((escape(version), "version"))
            + _p("An editor for paraconsistent labelled transition systems, following the institution of "
                 "twist structures, signatures, frames, models, filters, reducts and morphisms.")
            + section("Folders") + "<table class='defs'>" + "".join(
                f"<tr><td class='muted'>{a}</td><td>{b}</td></tr>" for a, b in rows) + "</table>"
            + _p("<span class='muted'>Tools → Open the data folder / Open the LaTeX folder. Set the environment "
                 "variable <code>PLTS_TOOLKIT_HOME</code> to keep everything in one folder of your choice.</span>"))
