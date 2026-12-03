"""HTML view with LaTeX: pages are rendered by Qt WebEngine and every $…$, \\(…\\), $$…$$ or \\[…\\]
is typeset by KaTeX (bundled in plts_toolkit/assets/katex, so it works offline).

The paper's notation is available as macros in every page and in user descriptions:

    \\tmeet ⩎   \\tjoin ⩏   \\tneg ⫽   \\tbigjoin (big ⩏)   \\tbigmeet (big ⩎)   \\tleq ≤ₜ   \\kleq ≤ₖ
    \\limp ▷   \\liff ▷◁   \\twist (A²)

Links with the schemes used by the app (new:, load:, calc:, help:) are not followed but emitted
through `link_activated`, so the window decides what they do.
"""

from __future__ import annotations

import html as html_lib
import json
import os
import re

from PyQt6.QtCore import QUrl, pyqtSignal
from PyQt6.QtWebEngineCore import QWebEnginePage
from PyQt6.QtWebEngineWidgets import QWebEngineView

from plts_toolkit.config.config import PATHS

KATEX_DIR = os.path.join(PATHS["assets"], "katex")

MACROS = {
    r"\tmeet": r'\mathbin{\char"2A4E}',
    r"\tjoin": r'\mathbin{\char"2A4F}',
    r"\tneg": r'\mathord{\char"2AFD}\,',
    r"\tbigjoin": r'\mathop{\Large\char"2A4F}\limits',
    r"\tbigmeet": r'\mathop{\Large\char"2A4E}\limits',
    r"\nicefrac": r"{}^{#1}\!/\!{}_{#2}",
    r"\pmodels": r"\models^{P}",
    r"\tleq": r"\leq_{t}",
    r"\kleq": r"\leq_{k}",
    r"\limp": r"\mathrel{\rhd}",
    r"\liff": r"\mathrel{\rhd\!\!\lhd}",
}

TEMPLATE = """<!DOCTYPE html>
<html><head><meta charset="utf-8">
<link rel="stylesheet" href="katex.min.css">
<script src="katex.min.js"></script>
<script src="contrib/auto-render.min.js"></script>
<script src="contrib/copy-tex.min.js"></script>
<style>
  html, body {{ background: {bg}; color: {text}; margin: 0; }}
  body {{ font-family: system-ui, -apple-system, "Segoe UI", "Helvetica Neue", Ubuntu, Cantarell, "Noto Sans",
         Arial, sans-serif; font-size: {size}pt; padding: {padding}; line-height: 1.45; overflow-wrap: anywhere; }}
  a {{ color: {accent}; text-decoration: none; font-weight: 600; }}
  a:hover {{ text-decoration: underline; }}
  a:focus {{ outline: 2px solid {accent}; outline-offset: 2px; }}
  h2, h3 {{ margin: 0.3em 0 0.4em 0; }}
  h4 {{ margin: 1.1em 0 0.35em 0; font-size: 0.82em; text-transform: uppercase; letter-spacing: 0.06em;
        color: {muted}; font-weight: 700; }}
  h4 .count {{ text-transform: none; letter-spacing: 0; font-weight: 400; margin-left: 0.4em; }}
  p {{ margin: 0.35em 0; }}
  table {{ border-collapse: collapse; margin: 0.3em 0; }}
  th, td {{ padding: 3px 14px 3px 0; text-align: left; vertical-align: middle; }}
  th {{ color: {muted}; font-weight: 600; border-bottom: 1px solid {border}; }}
  tr + tr td {{ border-top: 1px solid {border}55; }}
  table.defs td {{ border: none; padding: 1px 6px 1px 0; }}
  code, .mono {{ font-family: ui-monospace, "SF Mono", Menlo, Consolas, "DejaVu Sans Mono", monospace; }}
  .muted {{ color: {muted}; }}
  .small {{ font-size: 0.88em; }}
  .katex {{ font-size: 1.08em; }}
  .katex-error {{ color: {error} !important; }}
  ul {{ padding-left: 1.3em; margin: 0.3em 0; }}
  li {{ margin: 0.15em 0; }}
  .chips {{ display: flex; flex-wrap: wrap; gap: 6px; margin: 0.2em 0 0.6em 0; }}
  .chip {{ border: 1px solid {border}; border-radius: 14px; padding: 2px 10px; color: {muted}; font-size: 0.92em; }}
  .chip b {{ color: {text}; font-weight: 600; }}
  p.desc, details.desc {{ color: {muted}; margin: 0 0 0.6em 0; }}
  details.desc summary {{ cursor: pointer; color: {accent}; font-weight: 600; }}
  .verdict {{ border: 1px solid {border}; border-left: 5px solid {accent}; border-radius: 6px;
              padding: 6px 12px; margin: 0.2em 0 0.6em 0; }}
  .verdict .big {{ font-size: 1.35em; margin: 0.1em 0 0.2em 0; }}
  .mark {{ font-weight: 600; margin-left: 0.6em; }}
  .mark.ok {{ color: {accent}; }}
  .mark.no {{ color: {muted}; }}
  .tiles {{ display: flex; flex-wrap: wrap; align-items: center; gap: 8px; margin: 0.4em 0 0.8em 0; }}
  a.tile {{ display: flex; flex-direction: column; gap: 2px; min-width: 120px; padding: 10px 14px;
            border: 1px solid {border}; border-radius: 8px; color: {text}; font-weight: 400; }}
  a.tile:hover {{ border-color: {accent}; background: {accent}14; text-decoration: none; }}
  a.tile b {{ color: {accent}; }}
  a.tile .sub {{ color: {muted}; font-size: 0.9em; }}
  a.tile.small {{ min-width: 100px; padding: 6px 12px; }}
  .arrow {{ color: {muted}; }}
  details.step {{ margin: 0.15em 0; }}
  details.step > summary {{ cursor: pointer; }}
  details.step > summary::marker {{ color: {accent}; }}
  ul.tree {{ list-style: none; border-left: 2px solid {border}; padding-left: 0.9em; margin: 0.2em 0 0.2em 0.35em; }}
  details.step table {{ margin-left: 0.2em; }}
</style></head>
<body>{body}
<script>
renderMathInElement(document.body, {{
  delimiters: [{{left: "$$", right: "$$", display: true}}, {{left: "\\\\[", right: "\\\\]", display: true}},
               {{left: "$", right: "$", display: false}}, {{left: "\\\\(", right: "\\\\)", display: false}}],
  macros: {macros}, throwOnError: false, strict: "ignore", trust: false
}});
</script></body></html>"""


class _Page(QWebEnginePage):
    def __init__(self, view: "MathView"):
        super().__init__(view)
        self.view = view

    def acceptNavigationRequest(self, url, nav_type, is_main_frame):  # noqa: N802 (Qt API)
        if nav_type == QWebEnginePage.NavigationType.NavigationTypeLinkClicked:
            self.view.link_activated.emit(url.toString())
            return False
        return super().acceptNavigationRequest(url, nav_type, is_main_frame)


class MathView(QWebEngineView):
    """Read-only rich-text view that typesets LaTeX. `set_html` takes the body of a page."""

    link_activated = pyqtSignal(str)
    colors = {"bg": "#ffffff", "text": "#1f2328", "muted": "#57606a", "accent": "#0a5fc2",
              "border": "#c3c8d0", "error": "#b42318"}
    font_size = 10

    def __init__(self, parent=None, padding: str = "8px 10px", placeholder: str = ""):
        super().__init__(parent)
        self.setPage(_Page(self))
        self.padding = padding
        self.placeholder = placeholder
        self._body = ""
        self.setContextMenuPolicy(self.contextMenuPolicy())
        self.set_html("")

    @classmethod
    def set_theme(cls, palette: dict, font_size: int) -> None:
        """Called by the theme service; views pick it up on their next `set_html` (see `refresh`)."""
        cls.colors = {"bg": palette["surface"], "text": palette["text"], "muted": palette["muted"],
                      "accent": palette["accent"], "border": palette["border"], "error": palette["error"]}
        cls.font_size = font_size

    def set_html(self, body: str) -> None:
        self._body = body
        shown = body if body.strip() else (f"<p class='muted'>{html_lib.escape(self.placeholder)}</p>"
                                           if self.placeholder else "")
        page = TEMPLATE.format(body=shown, macros=json.dumps(MACROS), size=self.font_size,
                               padding=self.padding, **self.colors)
        self.setHtml(page, QUrl.fromLocalFile(KATEX_DIR + os.sep))

    def refresh(self) -> None:
        self.set_html(self._body)

    def body_html(self) -> str:
        return self._body

    def plain_text(self) -> str:
        """The page text without tags (LaTeX left as source); used by tests and 'Copy results'."""
        text = re.sub(r"<br\s*/?>|</p>|</tr>|</li>|</h\d>", "\n", self._body)
        text = re.sub(r"</t[dh]>", "\t", text)
        return html_lib.unescape(re.sub(r"<[^>]+>", "", text)).strip()


def tex_escape_text(s: str) -> str:
    """Escapes text for use inside \\text{} or \\mathrm{} in KaTeX/LaTeX."""
    repl = {"\\": r"\textbackslash{}", "{": r"\{", "}": r"\}", "$": r"\$", "&": r"\&", "#": r"\#",
            "%": r"\%", "_": r"\_", "^": r"\^{}", "~": r"\~{}"}
    return "".join(repl.get(ch, ch) for ch in s)
