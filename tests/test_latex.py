import os
import shutil
import subprocess
import tempfile
import unittest

from plts_toolkit.core.algebra import LatticeFilter, RealInterval, ThresholdFilter, TwistFilter, TwistStructure
from plts_toolkit.core.institution import (FilteredModel, Frame, Model, ModelMorphism, Signature, SignatureMorphism, World,
                              model_reduct)
from plts_toolkit.core.latex import tex_element, tex_name, tex_pair, tex_text
from plts_toolkit.core.logic.translation import satisfaction_condition
from plts_toolkit.core.logic import NamedFormula, evaluate_all, evaluate_formulas, parse
from plts_toolkit.export.latex_export import (condition_tex, document, export_object, library_tex, results_tex,
                                             tex_description)
from tests.fixtures import boolean4, chain3, nine, sample_model, top_filter


class LatexTextTest(unittest.TestCase):
    def test_formulas(self):
        cases = {
            "~p & q | r": r"\neg p \wedge q \vee r",
            "p -> q -> r": r"p \limp q \limp r",
            "(p -> q) -> r": r"(p \limp q) \limp r",
            "[heads](Win1 & Win2)": r"[\mathrm{heads}]\,(\mathrm{Win1} \wedge \mathrm{Win2})",
            "<a>~(p | q) <-> 1": r"\langle a\rangle \neg (p \vee q) \liff \top",
            "p & (q & r)": r"p \wedge (q \wedge r)",
        }
        for text, tex in cases.items():
            self.assertEqual(parse(text).to_latex(), tex)

    def test_elements_and_names(self):
        self.assertEqual(tex_element("1/2"), r"\nicefrac{1}{2}")
        self.assertEqual(tex_element("-3/4"), r"-\nicefrac{3}{4}")
        self.assertEqual(tex_element("0.25"), "0.25")
        self.assertEqual(tex_element("h"), "h")
        self.assertEqual(tex_name("s_H_OTM"), r"\mathrm{s\_H\_OTM}")
        self.assertEqual(tex_pair(("1", "1/2")), r"(1,\,\nicefrac{1}{2})")
        self.assertEqual(tex_name("σ"), r"\sigma")
        self.assertEqual(tex_name("σ_1'"), r"\mathrm{{\sigma}\_1'}")
        self.assertEqual(tex_text("Σ & σ"), r"\ensuremath{\Sigma} \& \ensuremath{\sigma}")
        self.assertEqual(tex_text("σ", greek=False), "σ")

    def test_descriptions_keep_math_and_escape_text(self):
        self.assertEqual(tex_description(r"cost 5% & $x \tmeet y$ a_b"), r"cost 5\% \& $x \tmeet y$ a\_b")


def _all_objects():
    """One instance of every kind, finite and infinite."""
    M = sample_model()
    T = M.twist_structure
    S1 = Signature("Σ_small", {"x"}, {"go"})                  # Greek names compile too
    sigma = SignatureMorphism("σ", S1, M.signature, {"x": "p"}, {"go": "a"})
    U = RealInterval("Unit", 0, 1)
    TU = TwistStructure("Square", U)
    half = ThresholdFilter("Half", U, "1/2")
    sigU = Signature("SU", {"p"}, {"a"})
    FU = Frame("FU", sigU, TU, [World("w0"), World("w1")], "w0",
               [("a", "w0", "w1", ("0.75", "1/4")), ("a", "w1", "w1", ("1/3", "0"))],
               description=r"Weights in $[0,1]^2$, e.g. $(\tfrac34,\tfrac14)$; 100% & more_text.")
    MU = Model("MU", FU, {"w1": {"p": ("1", "1/2")}}, description="A model over the square.")
    return [
        ("lattice", chain3()), ("lattice", boolean4()), ("lattice", U), ("lattice", RealInterval("I", "-1/2", "3")),
        ("twist_structure", T), ("twist_structure", TwistStructure("B4twist", boolean4())), ("twist_structure", TU),
        ("lattice_filter", LatticeFilter("LF", T.lattice, {"h", "1"})), ("lattice_filter", half),
        ("lattice_filter", ThresholdFilter("Above", U, "1/3", strict=True)), ("twist_filter", top_filter(T)),
        ("signature", M.signature), ("signature_morphism", sigma), ("frame", M.frame), ("model", M),
        ("model", model_reduct(M, sigma, "R")), ("frame", FU), ("model", MU),
        ("filtered_model", FilteredModel("FM", M, top_filter(T))),
        ("model_morphism", ModelMorphism("id", M, M, {w: w for w in M.worlds})),
        ("formula", NamedFormula("Safe_1", M.signature, "[a](p -> <b>q)", r"Safety, 100% $\tmeet$ & more")),
    ]


def two_filters(T):
    return [top_filter(T), TwistFilter("half", T, LatticeFilter("LF", T.lattice, {"h", "1"}))]


class ExportTest(unittest.TestCase):
    def build_document(self) -> str:
        bodies = [export_object(k, o, standalone=False) for k, o in _all_objects()]
        M = sample_model()
        phi = parse("[a](p -> <b>q) | ~r")
        bodies.append(results_tex(phi, M, evaluate_all(phi, M), top_filter(M.twist_structure)))
        filters = two_filters(M.twist_structure)
        bodies.append(results_tex(phi, M, evaluate_all(phi, M), filters))                 # filters compared
        local = evaluate_formulas([phi], M, world="w1")[0]
        bodies.append(results_tex(phi, M, local.values, filters, local.world))            # one state
        evs = evaluate_formulas([phi, parse("p & q"), parse("<a>1")], M, ["F_one", "Two & two", "3"])
        bodies.append(library_tex(evs, filters, M.world("w0")))
        bodies.append(library_tex(evs, None))
        sigma = next(o for k, o in _all_objects() if k == "signature_morphism")
        bodies.append(condition_tex(satisfaction_condition(parse("[go]x | <go>~x"), sigma, M)))
        return document("\n".join(bodies), "PLTS toolkit export test")

    def test_every_kind_exports(self):
        doc = self.build_document()
        self.assertIn(r"\begin{document}", doc)
        self.assertIn(r"\node[state, initial]", doc)        # initial state marked in the diagram
        self.assertIn(r"(M\pmodels\varphi)", doc)
        self.assertIn(r"\{x : x \geq 0.5\}", doc)             # the bound 1/2 is stored canonically as 0.5
        self.assertIn("Twist filters side by side", doc)
        self.assertIn("Formula library check", doc)
        self.assertIn(r"Two \& two", doc)                      # formula names are escaped
        self.assertIn("Satisfaction condition", doc)
        self.assertIn(r"\ensuremath{\sigma}", doc)

    @unittest.skipUnless(shutil.which("pdflatex"), "pdflatex is not installed")
    def test_document_compiles(self):
        doc = self.build_document()
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, "export.tex"), "w", encoding="utf-8") as f:
                f.write(doc)
            r = subprocess.run(["pdflatex", "-interaction=nonstopmode", "-halt-on-error", "export.tex"],
                               cwd=d, capture_output=True, text=True, encoding="utf-8", errors="replace",
                               timeout=300)
            errors = [line for line in r.stdout.splitlines() if line.startswith("!")]
            self.assertEqual((r.returncode, errors), (0, []), r.stdout[-3000:])
            self.assertTrue(os.path.exists(os.path.join(d, "export.pdf")))


if __name__ == "__main__":
    unittest.main()


class ExportFolderTest(unittest.TestCase):
    def test_every_export_gets_a_new_folder(self):
        from datetime import datetime
        from plts_toolkit.export.folders import GROUP_OF_KIND, GROUPS, new_export_folder, slug
        from plts_toolkit.persistence import KINDS
        self.assertEqual({k.key for k in KINDS}, set(GROUP_OF_KIND))
        self.assertEqual(slug("Lattice Gödel's [0,1]"), "Lattice_Goedel_s_0_1")
        self.assertEqual(slug("⩎⩏"), "export")
        with tempfile.TemporaryDirectory() as root:
            now = datetime(2026, 12, 2, 14, 3, 22)
            a = new_export_folder("Algebra", "Lattice_Three", root, now)
            b = new_export_folder("Algebra", "Lattice_Three", root, now)
            self.assertEqual(os.path.basename(a), "Lattice_Three_2026-12-02_14-03-22")
            self.assertEqual(os.path.basename(b), "Lattice_Three_2026-12-02_14-03-22-2")
            self.assertEqual(sorted(os.listdir(root)), sorted(GROUPS))

    def test_relation_notation(self):
        """Transitions are written R(w, a, v) everywhere, never with the action as an index."""
        M = sample_model()
        tex = export_object("model", M, diagram=False, tables=True, standalone=False)
        self.assertIn("R(w,a,v)", tex)
        self.assertNotIn("R_a", tex)
