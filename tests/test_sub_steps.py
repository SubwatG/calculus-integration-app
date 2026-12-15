"""Regression tests for substitution step wording (audit P1-1, P1-2)."""

import pytest
import sympy as sp

from utils.substitution_solver import solve_substitution, verify_user_u_substitution


class TestSubstitutionExactFactorWording:
    def test_exp_2x_does_not_claim_existing_factor_2(self):
        res = solve_substitution("exp(2*x)")
        text = "\n".join(res["steps"])
        assert "จับกลุ่มทั้งก้อน $2 \\, dx = du$" not in text
        assert "ไม่ต้องหารด้วย $2$" not in text
        assert "dx = \\frac{du}{2}" in text
        assert "\\int \\frac{e^{u}}{2} \\, du" in text

    def test_x2_exp_x3_reports_constant_factor_1_over_3(self):
        res = solve_substitution("x**2*exp(x**3)")
        text = "\n".join(res["steps"])
        assert "จับกลุ่มทั้งก้อน $3 x^{2} \\, dx = du$" not in text
        assert "ไม่ต้องหารด้วย $3 x^{2}$" not in text
        assert "\\frac{1}{3}" in text
        assert "\\int \\frac{e^{u}}{3} \\, du" in text

    def test_literal_factor_still_groups_2x_dx(self):
        res = solve_substitution("2*x*cos(x**2)")
        text = "\n".join(res["steps"])
        assert "จับกลุ่มทั้งก้อน $2 x \\, dx = du$" in text
        assert "\\int \\cos{\\left(u \\right)} \\, du" in text

    def test_constant_multiple_factor_adjusts_constant(self):
        res = solve_substitution("x*exp(x**2)")
        text = "\n".join(res["steps"])
        assert "\\frac{1}{2}" in text
        assert "จับกลุ่มทั้งก้อน $2 x \\, dx = du$" not in text
        assert "\\int \\frac{e^{u}}{2} \\, du" in text

    def test_verify_user_u_x3_with_u_x2_does_not_claim_2x_factor(self):
        res = verify_user_u_substitution("x**3", "x**2")
        assert res["status"] == "direct"
        text = "\n".join(res["steps"])
        assert "จับกลุ่มพจน์ $2 x \\, dx = du$ โดยตรง" not in text
        assert "\\frac{1}{2}" in text
        assert "\\int \\frac{u}{2} \\, du" in text

    def test_verify_user_u_x2_exp_x3_with_u_x3_adjusts_constant(self):
        res = verify_user_u_substitution("x**2*exp(x**3)", "x**3")
        assert res["status"] == "direct"
        text = "\n".join(res["steps"])
        assert "จับกลุ่มพจน์ $3 x^{2} \\, dx = du$ โดยตรง" not in text
        assert "\\frac{1}{3}" in text

    def test_final_antiderivatives_still_correct(self):
        x = sp.Symbol("x")
        for expr_str, orig in (
            ("exp(2*x)", sp.exp(2 * x)),
            ("x**2*exp(x**3)", x**2 * sp.exp(x**3)),
        ):
            res = solve_substitution(expr_str)
            assert sp.simplify(sp.diff(res["result"], x) - orig) == 0


class TestAlgebraicAdjustmentWording:
    def test_x_sqrt_x_plus_1_requires_substituting_x(self):
        res = solve_substitution("x*sqrt(x+1)")
        text = "\n".join(res["steps"])
        assert "x = u - 1" in text
        assert "ไม่ต้องเขียน $x$ เป็นฟังก์ชันของ $u$" not in text
        assert "ไม่ต้องหารด้วย $1$" not in text
        assert "\\int \\left(u^{\\frac{3}{2}} - \\sqrt{u}\\right) \\, du" in text

    def test_x2_sqrt_x_plus_1_requires_substituting_x(self):
        res = solve_substitution("x**2*sqrt(x+1)")
        text = "\n".join(res["steps"])
        assert "x = u - 1" in text
        assert "ไม่ต้องเขียน $x$ เป็นฟังก์ชันของ $u$" not in text
        assert "ไม่ต้องหารด้วย $1$" not in text
        assert "\\int \\left(u^{\\frac{5}{2}} - 2 u^{\\frac{3}{2}} + \\sqrt{u}\\right) \\, du" in text

    def test_algebraic_adjustment_steps_match_result(self):
        x = sp.Symbol("x")
        for expr_str in ("x*sqrt(x+1)", "x**2*sqrt(x+1)"):
            res = solve_substitution(expr_str)
            orig = sp.sympify(expr_str)
            assert sp.simplify(sp.diff(res["result"], x) - orig) == 0
