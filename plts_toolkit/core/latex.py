"""LaTeX for mathematical objects: shared by the KaTeX views of the app and by the export.

Notation (the theory's): ⊓ ⊔ → on the lattice A; ⩎ ⩏ ⫽ ⊙ ⇒ ≤ₜ on the twist structure A²;
¬ ∧ ∨ ▷ ▷◁ ⟨a⟩ [a] ⊤ ⊥ in formulas. Symbols that are not in plain LaTeX are macros defined in
`MACROS_TEX` (for documents) and in ui.math_view.MACROS (for KaTeX), with the same names:

    \\tmeet ⩎   \\tjoin ⩏   \\tneg ⫽   \\tleq ≤ₜ   \\kleq ≤ₖ   \\limp ▷   \\liff ▷◁
"""

from __future__ import annotations

import re
from typing import Iterable, Tuple

Pair = Tuple[str, str]

_TEXT_ESCAPES = {"\\": r"\textbackslash{}", "{": r"\{", "}": r"\}", "$": r"\$", "&": r"\&", "#": r"\#",
                 "%": r"\%", "_": r"\_", "^": r"\^{}", "~": r"\~{}"}
# Greek letters in names (σ, Σ', …): pdflatex has no Unicode Greek in text, so they become math symbols
_GREEK_LOWER = ("alpha beta gamma delta epsilon zeta eta theta iota kappa lambda mu nu xi omicron pi rho "
                "varsigma sigma tau upsilon phi chi psi omega").split()
_GREEK_UPPER = {"Γ": r"\Gamma", "Δ": r"\Delta", "Θ": r"\Theta", "Λ": r"\Lambda", "Ξ": r"\Xi", "Π": r"\Pi",
                "Σ": r"\Sigma", "Υ": r"\Upsilon", "Φ": r"\Phi", "Ψ": r"\Psi", "Ω": r"\Omega"}
GREEK = {chr(0x3B1 + i): ("o" if n == "omicron" else "\\" + n) for i, n in enumerate(_GREEK_LOWER)}
GREEK.update(_GREEK_UPPER)
GREEK.update({u: l for u, l in zip("ΑΒΕΖΗΙΚΜΝΟΡΤΧ", "ABEZHIKMNOPTX")})
_MATH_ESCAPES = dict(_TEXT_ESCAPES, **{g: "{" + t + "}" for g, t in GREEK.items()})
_TEXT_ESCAPES_GREEK = dict(_TEXT_ESCAPES, **{g: (r"\ensuremath{" + t + "}" if t.startswith("\\") else t)
                                            for g, t in GREEK.items()})
_FRACTION = re.compile(r"^(-?)(\d+)/(\d+)$")
_NUMBER = re.compile(r"^-?\d+(\.\d+)?$")

# For LaTeX documents: compiles with any TeX distribution; a document that loads stix2 or
# unicode-math first keeps its own \Sqcap/\Sqcup. stmaryrd is used for ⫽ when it is installed.
MACROS_TEX = r"""% --- PLTS toolkit notation -------------------------------------------------
\providecommand{\Sqcap}{\mathbin{\sqcap\mkern-15.2mu\sqcap}}   % twist meet  (U+2A4E)
\providecommand{\Sqcup}{\mathbin{\sqcup\mkern-15.2mu\sqcup}}   % twist join  (U+2A4F)
\providecommand{\tmeet}{\Sqcap}
\providecommand{\tjoin}{\Sqcup}
\IfFileExists{stmaryrd.sty}{\usepackage{stmaryrd}\providecommand{\tneg}{\mathord{\sslash}\,}}%
  {\providecommand{\tneg}{\mathord{/\mkern-5mu/}\,}}             % twist negation (U+2AFD)
\providecommand{\tbigmeet}{\mathop{\vcenter{\hbox{\Large$\sqcap\mkern-15.2mu\sqcap$}}}\limits}   % big twist meet
\providecommand{\tbigjoin}{\mathop{\vcenter{\hbox{\Large$\sqcup\mkern-15.2mu\sqcup$}}}\limits}   % big twist join
\IfFileExists{nicefrac.sty}{\usepackage{nicefrac}}%
  {\providecommand{\nicefrac}[2]{{}^{#1}\!/{}_{#2}}}              % slanted fraction, e.g. (1, 1/2)
\providecommand{\pmodels}{\models^{P}}                          % paraconsistent satisfaction
\providecommand{\tleq}{\leq_{t}}
\providecommand{\kleq}{\leq_{k}}
\providecommand{\limp}{\mathrel{\rhd}}                          % formula implication
\providecommand{\liff}{\mathrel{\rhd\!\!\lhd}}                  % formula equivalence
% --- report layout (needs xcolor and tikz) -----------------------------------
\definecolor{accent}{HTML}{2B5797}
\definecolor{muted}{HTML}{6B7280}
\providecommand{\yes}{\textcolor{accent}{\ensuremath{\checkmark}}}   % designated by the chosen filter
\providecommand{\no}{\textcolor{muted}{\ensuremath{\times}}}          % not designated
\providecommand{\plsection}[1]{\par\bigskip{\sffamily\large\bfseries\color{accent}#1}\par\nopagebreak\smallskip}
\providecommand{\keyfacts}[1]{\par\smallskip\noindent\fcolorbox{accent!40}{accent!4}{%
  \begin{minipage}{\dimexpr\linewidth-2\fboxsep-2\fboxrule\relax}\sffamily\small #1\end{minipage}}\par\smallskip}
% ----------------------------------------------------------------------------
"""

PREAMBLE = r"""\documentclass[11pt]{article}
\usepackage[T1]{fontenc}
\usepackage{lmodern}
\usepackage{microtype}
\usepackage{amsmath,amssymb}
\usepackage{xcolor}
\usepackage{tikz}
\usetikzlibrary{arrows.meta,automata,positioning}
\usepackage{array,booktabs,longtable}
\usepackage[margin=2.2cm]{geometry}
\usepackage[hidelinks]{hyperref}
\setlength{\parindent}{0pt}
\setlength{\parskip}{0.5em}
\renewcommand{\arraystretch}{1.15}
""" + MACROS_TEX


def tex_text(s: str, greek: bool = True) -> str:
    """Escapes arbitrary text for LaTeX text mode. For pdflatex documents Greek letters become
    \\ensuremath{…}; with greek=False they are kept (for KaTeX, which has Unicode text but no \\ensuremath)."""
    table = _TEXT_ESCAPES_GREEK if greek else _TEXT_ESCAPES
    return "".join(table.get(ch, ch) for ch in str(s))


def tex_math_text(s: str) -> str:
    """Escapes text for \\mathrm{} in math mode (LaTeX and KaTeX; Greek letters become \\sigma etc.)."""
    return "".join(_MATH_ESCAPES.get(ch, ch) for ch in str(s))


def tex_name(s: str) -> str:
    """A state, proposition or action name in math mode: one letter italic, longer names upright."""
    s = str(s)
    if len(s) == 1 and s.isalpha():
        return GREEK.get(s, s)
    return r"\mathrm{" + tex_math_text(s) + "}"


def tex_element(e: str) -> str:
    """A lattice element in math mode: 1/2 → \\nicefrac{1}{2} (slanted, so the surrounding parentheses
    stay taller than it), 0.25 → 0.25, other names upright."""
    s = str(e).strip()
    m = _FRACTION.match(s)
    if m:
        return f"{m.group(1)}\\nicefrac{{{m.group(2)}}}{{{m.group(3)}}}"
    if _NUMBER.match(s):
        return s
    return tex_name(s)


def tex_pair(p: Pair) -> str:
    return f"({tex_element(p[0])},\\,{tex_element(p[1])})"


def tex_set(items: Iterable[str], element=tex_element) -> str:
    return r"\{" + ",\\ ".join(element(x) for x in items) + r"\}"


def math(s: str) -> str:
    """Inline math: $…$."""
    return f"${s}$"
