"""Where LaTeX exports are saved: Documents/PLTS Toolkit/LaTeX (see config.latex_dir).

    LaTeX/
      Algebra/      lattices, prime filters, twist structures, twist filters
      Signatures/   signatures, signature morphisms, saved formulas
      Structures/   frames, PLTS models, filtered models
      Morphisms/    frame and model morphisms
      Results/      satisfaction results, filter comparisons and formula-library checks

Every export gets a folder of its own, named after the object and the time of the export, e.g.
`LaTeX/Algebra/Lattice_Goedel_2026-12-02_14-03-22/Lattice_Goedel.tex`; pdflatex writes the PDF next to it.
Nothing is ever overwritten.
"""

from __future__ import annotations

import os
import re
import unicodedata
from datetime import datetime
from typing import Optional

from plts_toolkit.config import latex_dir

RESULTS = "Results"
GROUP_OF_KIND = {
    "lattice": "Algebra", "lattice_filter": "Algebra", "twist_structure": "Algebra", "twist_filter": "Algebra",
    "signature": "Signatures", "signature_morphism": "Signatures", "formula": "Signatures",
    "frame": "Structures", "model": "Structures", "filtered_model": "Structures",
    "frame_morphism": "Morphisms", "model_morphism": "Morphisms",
}
GROUPS = ["Algebra", "Signatures", "Structures", "Morphisms", RESULTS]
_GERMAN = str.maketrans({"ö": "oe", "ä": "ae", "ü": "ue", "Ö": "Oe", "Ä": "Ae", "Ü": "Ue", "ß": "ss"})


def slug(text: str, limit: int = 60) -> str:
    """A file name every TeX distribution accepts: ASCII letters, digits, '-' and '_' only."""
    text = unicodedata.normalize("NFKD", text.translate(_GERMAN)).encode("ascii", "ignore").decode()
    text = re.sub(r"[^A-Za-z0-9-]+", "_", text).strip("_")
    return text[:limit].rstrip("_") or "export"


def ensure_root(root: Optional[str] = None) -> str:
    root = root or latex_dir()
    for group in GROUPS:
        os.makedirs(os.path.join(root, group), exist_ok=True)
    return root


def new_export_folder(group: str, stem: str, root: Optional[str] = None, now: Optional[datetime] = None) -> str:
    """Creates and returns a new, empty folder `root/group/<stem>_<date>_<time>` (with -2, -3, … if taken)."""
    stamp = (now or datetime.now()).strftime("%Y-%m-%d_%H-%M-%S")
    base = os.path.join(ensure_root(root), group, f"{stem}_{stamp}")
    path, n = base, 1
    while True:
        try:
            os.makedirs(path)
            return path
        except FileExistsError:
            n += 1
            path = f"{base}-{n}"
