"""Small algebras and models shared by the tests."""

from plts_toolkit.core.algebra import FiniteLattice as Lattice, LatticeFilter, TwistFilter, TwistStructure
from plts_toolkit.core.institution import Frame, Model, Signature, World


def chain3() -> Lattice:
    # 0 < h < 1, given only by covering pairs
    return Lattice("Three", ["0", "h", "1"], [("0", "h"), ("h", "1")])


def boolean4() -> Lattice:
    return Lattice("B4", ["0", "a", "b", "1"], [("0", "a"), ("0", "b"), ("a", "1"), ("b", "1")])


def nine() -> TwistStructure:
    return TwistStructure("Nine", chain3())


def sample_model(T: TwistStructure = None) -> Model:
    T = T or nine()
    sig = Signature("S2", {"p", "q", "r"}, {"a", "b"})
    w0, w1, w2 = World("w0"), World("w1"), World("w2")
    frame = Frame("F", sig, T, [w0, w1, w2], "w0", [
        ("a", "w0", "w1", ("1", "0")),
        ("a", "w0", "w2", ("h", "h")),
        ("a", "w1", "w1", ("h", "0")),
        ("b", "w1", "w2", ("1", "h")),
        ("b", "w2", "w0", ("1", "1")),
    ])
    return Model("M", frame, {
        "w0": {"p": ("1", "0"), "q": ("h", "1")},
        "w1": {"p": ("h", "h"), "r": ("1", "1")},
        "w2": {"q": ("1", "0"), "r": ("0", "h")},
    })


def top_filter(T: TwistStructure) -> TwistFilter:
    return TwistFilter("top", T, LatticeFilter("top", T.lattice, {T.lattice.top}))
