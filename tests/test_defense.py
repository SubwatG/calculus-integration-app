"""Independent regression tests for the math fixes in the defense copy.

Scope: u-substitution verifier (radical u, invalid u), the automatic solver's differential
wording, and final-answer consistency for integration by parts. Only utils modules are used,
so the tests do not depend on Streamlit or on any question bank.
"""

import sympy as sp

from utils.by_parts_solver import solve_by_parts
from utils.limit_solver import compute_limit_near
from utils.substitution_solver import solve_substitution, verify_user_u_substitution

X = sp.Symbol("x")


def _is_antiderivative(candidate, integrand, var=X) -> bool:
    """True when candidate'(var) == integrand exactly."""
    return sp.simplify(sp.diff(candidate, var) - integrand) == 0


class TestRadicalSubstitution:
    """u = sqrt(g(x)) must be checked through u^2 = g(x), not through an inverse branch."""

    def test_radical_u_accepted_for_classic_example(self):
        res = verify_user_u_substitution("2*x*sqrt(x**2+1)", "sqrt(x**2+1)")
        assert res["ok"] is True
        assert res["status"] == "radical"
        assert sp.simplify(res["result"] - 2 * (X**2 + 1) ** sp.Rational(3, 2) / 3) == 0
        assert _is_antiderivative(res["result"], 2 * X * sp.sqrt(X**2 + 1))
        assert sp.simplify(res["integrand_u"] - 2 * sp.Symbol("u") ** 2) == 0
        steps = " ".join(res["steps"])
        assert "u^{2}" in steps
        assert r"= \frac{2 u^{3}}{3} + C" in res["steps"][3]
        assert all(step.count("$") % 2 == 0 and r"\n" not in step for step in res["steps"])
        assert "2u" in res["steps"][1] and "> 0" in res["steps"][1]

    def test_radical_u_variants(self):
        cases = (
            ("x*sqrt(x**2+1)", X * sp.sqrt(X**2 + 1)),
            ("x/sqrt(x**2+1)", X / sp.sqrt(X**2 + 1)),
            ("2*x*sqrt(x-1)", 2 * X * sp.sqrt(X - 1)),
        )
        for expr_str, integrand in cases:
            res = verify_user_u_substitution(expr_str, "sqrt(x**2+1)" if "x-1" not in expr_str else "sqrt(x-1)")
            assert res["ok"] is True, expr_str
            assert res["status"] in ("direct", "radical", "algebraic_adjustment"), expr_str
            assert _is_antiderivative(res["result"], integrand), expr_str
            assert "C" in res["latex"]

    def test_radical_domain_condition_is_reported(self):
        res = verify_user_u_substitution("2*x*sqrt(x-1)", "sqrt(x-1)")
        assert res["ok"] is True
        assert res["steps"][-1].startswith("เงื่อนไขโดเมน")
        assert "x - 1" in res["steps"][-1]
        assert "geq" in res["steps"][-1]

    def test_radical_does_not_claim_unsupported_choice(self):
        # f = sqrt(x^2+1) is not of the form F(u) u' with u = sqrt(x^2+1); no false success.
        res = verify_user_u_substitution("sqrt(x**2+1)", "sqrt(x**2+1)")
        assert res["ok"] is False
        assert res["result"] is None
        assert res["status"] == "incompatible"


class TestInvalidUInput:
    """Typed u values that cannot define a substitution must be refused with a clear status."""

    def test_constant_u_is_invalid(self):
        res = verify_user_u_substitution("2*x*sqrt(x**2+1)", "5")
        assert res["ok"] is False
        assert res["status"] == "invalid"

    def test_extra_symbol_is_invalid(self):
        for u_text in ("x + y", "x + t", "sin(x*t)"):
            res = verify_user_u_substitution("2*x*sqrt(x**2+1)", u_text)
            assert res["ok"] is False, u_text
            assert res["status"] == "invalid", u_text
            assert res["result"] is None

    def test_trivial_u_is_reported_without_claiming_success(self):
        res = verify_user_u_substitution("2*x*sqrt(x**2+1)", "x")
        assert res["status"] == "trivial"
        assert res["result"] is None

    def test_unparseable_u_returns_error_not_exception(self):
        res = verify_user_u_substitution("2*x*sqrt(x**2+1)", "sqrt(")
        assert res["ok"] is False
        assert res["status"] == "error"
        assert res["message"]


class TestDifferentialGrouping:
    """When du is already a factor of the integrand, never teach dx = du / (du/dx)."""

    def test_auto_solver_groups_instead_of_dividing(self):
        res = solve_substitution("2*x*sqrt(x**2+1)")
        assert res["ok"] is True
        text = " ".join(res["steps"])
        assert "จับกลุ่ม" in text
        assert "dx = \\frac{du}{2 x}" not in text
        assert "dx = \\frac{du}{2*x}" not in text
        assert _is_antiderivative(res["result"], 2 * X * sp.sqrt(X**2 + 1))

    def test_auto_solver_grouping_variant(self):
        res = solve_substitution("x*exp(x**2)")
        assert res["ok"] is True
        text = " ".join(res["steps"])
        assert "จับกลุ่ม" in text
        assert "\\\\frac{du}{2 x}" not in text
        assert _is_antiderivative(res["result"], X * sp.exp(X**2))


class TestLimitExplanations:
    """Exponential poles must be explained by the exponent, not by a c/0 denominator."""

    def test_exp_pole_is_not_described_as_denominator(self):
        res = compute_limit_near("exp(1/x)", 0)
        assert res["status"] == "dne"
        assert res["result"] is None
        text = " ".join(res["steps"])
        assert "ตัวส่วน" not in text
        assert "เลขชี้กำลัง" in text
        assert str(res["left_limit"]) == "0"
        assert str(res["right_limit"]) == "oo"

    def test_exp_pole_same_side_value_is_reported(self):
        res = compute_limit_near("exp(-1/x^2)", 0)
        assert res["status"] == "finite"
        assert res["result"] == 0
        assert str(res["left_limit"]) == str(res["right_limit"]) == "0"

    def test_plain_power_pole_still_explained(self):
        res = compute_limit_near("2**(1/x)", 0)
        assert res["status"] == "dne"
        assert "เลขชี้กำลัง" in " ".join(res["steps"])


class TestByPartsSummaryConsistency:
    """The displayed By Parts answer must be the elementary result the steps produced."""

    def test_sqrt_x_log_x_uses_elementary_answer(self):
        res = solve_by_parts("sqrt(x)*log(x)")
        assert res["ok"] is True
        assert res["status"] == "elementary"
        assert not res["result"].has(sp.Piecewise)
        assert not res["result"].has(sp.meijerg)
        expected = 2 * X ** sp.Rational(3, 2) * sp.log(X) / 3 - 4 * X ** sp.Rational(3, 2) / 9
        assert sp.simplify(res["result"] - expected) == 0
        assert _is_antiderivative(res["result"], sp.sqrt(X) * sp.log(X))
        assert "cases" not in res["latex"]
        domain_step = res["steps"][-1]
        assert "x > 0" in domain_step
        assert "geq" not in domain_step

    def test_by_parts_variants_stay_consistent(self):
        cases = (
            ("x*log(x)", X * sp.log(X)),
            ("log(x)", sp.log(X)),
            ("x**2*exp(x)", X**2 * sp.exp(X)),
            ("x*sin(x)", X * sp.sin(X)),
        )
        for expr_str, integrand in cases:
            res = solve_by_parts(expr_str)
            assert res["ok"] is True, expr_str
            assert not res["result"].has(sp.Piecewise), expr_str
            assert _is_antiderivative(res["result"], integrand), expr_str

    def test_substitution_page_route_is_consistent_too(self):
        res = solve_substitution("sqrt(x)*log(x)")
        assert res["ok"] is True
        assert not res["result"].has(sp.Piecewise)
        assert _is_antiderivative(res["result"], sp.sqrt(X) * sp.log(X))
