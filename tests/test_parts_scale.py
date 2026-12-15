"""tests/test_parts_scale.py — cyclic By Parts round-2 scale factor (P0-1)
and hyperbolic products in the LIATE detector (P1-6).
"""

import pytest
import sympy as sp

from utils.by_parts_solver import (
    _parse_input,
    _to_latex,
    detect_parts_candidate,
    solve_by_parts,
)

x = sp.Symbol("x")

CYCLIC_CASES = [
    "exp(x)*cos(x)",
    "exp(2*x)*sin(x)",
    "2**x*cos(x)",
    "5**x*cos(2*x)",
    "exp(3*x)*cos(-3*x+2)",
    "exp(-2*x)*sin(3*x)",
]


def _round_two_step(res):
    for step in res["steps"]:
        if "รอบที่ 2" in step:
            return step
    raise AssertionError("round-2 step missing")


def _printed_scale(k):
    if bool(k.is_negative):
        return f"\\left({_to_latex(k)}\\right)"
    return _to_latex(k)


@pytest.mark.parametrize("expr_str", CYCLIC_CASES)
def test_cyclic_round_two_keeps_scale_factor(expr_str):
    """The printed round-2 equation I = u1*v1 - k*[u1*v2 - int v2*du1 dx] must be valid.

    k = du1/u1 is 1 for exp(x) but equals the exponent coefficient (or ln a) for
    scaled exponentials, so dropping it makes the displayed equation wrong.
    """
    res = solve_by_parts(expr_str)
    assert res["ok"] is True
    assert res["status"] == "elementary"

    info = res["parts_info"]
    assert info is not None
    integrand = _parse_input(expr_str)
    u, du, v = info["u"], info["du"], info["v"]

    k = sp.simplify(du / u)
    assert not k.has(x)
    assert k != 0

    v2 = sp.integrate(v, x)
    bracket = u * v2 - sp.integrate(v2 * du, x)
    printed_rhs = u * v - k * bracket

    # What round 2 prints must differentiate back to the integrand.
    assert sp.simplify(sp.diff(printed_rhs, x) - integrand) == 0
    assert sp.simplify(sp.diff(res["result"], x) - integrand) == 0

    step2 = _round_two_step(res)
    if k == 1:
        assert "- \\left[" in step2
        assert "ค่าคงตัว" not in step2
    else:
        assert f"- {_printed_scale(k)}\\left[" in step2
        # Without the scale factor the bracket is the P0-1 wrong equation.
        unscaled_rhs = u * v - bracket
        assert sp.simplify(sp.diff(unscaled_rhs, x) - integrand) != 0


@pytest.mark.parametrize(
    "expr_str, u_str, dv_str",
    [
        ("x*sinh(x)", "x", "sinh(x)"),
        ("x*cosh(x)", "x", "cosh(x)"),
        ("x*sinh(2*x)", "x", "sinh(2*x)"),
        ("x*cosh(3*x+1)", "x", "cosh(3*x+1)"),
        ("(x-1)*sinh(x)", "x - 1", "sinh(x)"),
        ("x**2*cosh(x)", "x**2", "cosh(x)"),
    ],
)
def test_hyperbolic_products_use_by_parts(expr_str, u_str, dv_str):
    """Polynomial times hyperbolic function must go through By Parts, not the fallback note."""
    res = solve_by_parts(expr_str)
    assert res["ok"] is True
    assert res["status"] == "elementary"

    info = res["parts_info"]
    assert info is not None
    assert sp.simplify(info["u"] - _parse_input(u_str)) == 0
    assert sp.simplify(info["dv"] - _parse_input(dv_str)) == 0

    integrand = _parse_input(expr_str)
    assert sp.simplify(sp.diff(res["result"], x) - integrand) == 0

    steps_text = "\n".join(res["steps"])
    assert "ไม่ได้อยู่ในรูปผลคูณ" not in steps_text
    assert "สูตรพื้นฐานได้" not in steps_text


@pytest.mark.parametrize("expr_str", ["x*sinh(x)", "x*cosh(x)", "x*tanh(x)", "x*sinh(2*x)"])
def test_detect_parts_candidate_recognises_hyperbolic(expr_str):
    expr = _parse_input(expr_str)
    cand = detect_parts_candidate(expr, x)
    assert cand is not None
    u_cand, dv_cand, _reason, is_cyclic = cand
    assert str(u_cand) == "x"
    assert dv_cand.has(sp.sinh) or dv_cand.has(sp.cosh) or dv_cand.has(sp.tanh)
    assert is_cyclic is False


def test_non_product_fallback_message_is_honest():
    res = solve_by_parts("sinh(x)")
    assert res["ok"] is True
    assert res["status"] == "standard"
    integrand = _parse_input("sinh(x)")
    assert sp.simplify(sp.diff(res["result"], x) - integrand) == 0
    steps_text = "\n".join(res["steps"])
    assert "ไม่ได้อยู่ในรูปผลคูณ" not in steps_text
