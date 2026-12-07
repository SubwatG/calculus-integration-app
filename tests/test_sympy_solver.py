"""ตัวอย่าง test สำหรับ utils.sympy_solver

ครอบ logic บริสุทธิ์ (ไม่ต้องเปิด Streamlit)
เพิ่ม test ใหม่ในไฟล์นี้หรือสร้างไฟล์ test_*.py เพิ่มได้

หมายเหตุ: utils.sympy_solver เก็บ `result` เป็น sympy.Expr ไม่ใช่ string
จึงเปรียบเทียบกับ sympy expression (sp.sympify / sp.Rational) เสมอ
"""

import sympy as sp
import pytest

from utils.sympy_solver import compute_limit, detect_variable, differentiate, integrate


def expr_eq(result, expected: str) -> bool:
    """เปรียบเทียบ sympy.Expr กับ string โดยไม่สนใจรูปการจัดเรียง"""
    return sp.simplify(result - sp.sympify(expected)) == 0


class TestIntegrate:
    def test_power_rule(self):
        res = integrate("x**4")
        assert res["ok"] is True
        assert expr_eq(res["result"], "x**5/5")

    def test_constant(self):
        res = integrate("5")
        assert res["ok"] is True
        assert expr_eq(res["result"], "5*x")

    def test_sum_rule(self):
        res = integrate("3*x**2 - 4*x + 5")
        assert res["ok"] is True
        # x^3 - 2x^2 + 5x
        assert expr_eq(res["result"], "x**3 - 2*x**2 + 5*x")

    def test_reciprocal_is_log(self):
        res = integrate("1/x")
        assert res["ok"] is True
        x = sp.Symbol("x", real=True)
        primitive = res["result"].subs(next(iter(res["result"].free_symbols)), x)
        for a in (-2, 2):
            assert primitive.subs(x, a).is_real is True
            assert sp.diff(primitive, x).subs(x, a) == sp.Rational(1, a)

    @pytest.mark.parametrize("name, sign, denominator", [
        ("arcsin", 1, "sqrt(1-x**2)"),
        ("arccos", -1, "sqrt(1-x**2)"),
        ("arctan", 1, "1+x**2"),
    ])
    def test_inverse_trig_derivative_alias(self, name, sign, denominator):
        res = differentiate(f"{name}(x)")
        assert res["ok"] is True
        assert expr_eq(res["result"], f"{sign}/({denominator})")

    def test_trig_simplification_before_integration(self):
        # tan(x+1)*cos(x+1) = sin(x+1) -> -cos(x+1)
        res = integrate("tan(x+1)*cos(x+1)")
        assert res["ok"] is True
        assert not res["result"].has(sp.Integral)
        assert expr_eq(res["result"], "-cos(x+1)")

    def test_invalid_input_returns_error(self):
        res = integrate("")
        assert res["ok"] is False
        assert res["error"]

    def test_non_elementary_unevaluated_integral_rejected(self):
        res = integrate("x*tan(x)")
        assert res["ok"] is False
        assert res.get("status") == "non_elementary"
        assert res["result"] is None
        assert res["error"]


class TestDifferentiate:
    def test_power_rule(self):
        res = differentiate("x**4")
        assert res["ok"] is True
        assert expr_eq(res["result"], "4*x**3")

    def test_invalid_input(self):
        res = differentiate("")
        assert res["ok"] is False

    def test_chain_rule(self):
        res = differentiate("sin(x**2)")
        assert res["ok"] is True
        assert expr_eq(res["result"], "2*x*cos(x**2)")
        steps_text = " ".join(res["steps"])
        assert "กฎลูกโซ่" in steps_text or "Chain Rule" in steps_text
        assert "2 x" in steps_text or "2*x" in steps_text
        assert "\\cos" in steps_text

    def test_quotient_rule(self):
        res = differentiate("x/(x + 1)")
        assert res["ok"] is True
        steps_text = " ".join(res["steps"])
        assert "กฎผลหาร" in steps_text or "Quotient Rule" in steps_text


class TestComputeLimit:
    @pytest.mark.parametrize("expr, expected", [
        ("tan(x)/x", sp.S.One),
        ("tan(3*x)/(2*x)", sp.Rational(3, 2)),
        ("sin(5*x)/sin(2*x)", sp.Rational(5, 2)),
    ])
    def test_two_sided_trigonometric_ratios(self, expr, expected):
        res = compute_limit(expr, 0)
        assert res["ok"] and res["status"] == "finite"
        assert res["left_limit"] == res["right_limit"] == res["result"] == expected

    def test_nonreal_side_with_real_complex_extension_limit(self):
        res = compute_limit("sin(x)/sqrt(x)", 0)
        assert res["ok"] and res["status"] == "right_only"
        assert res["left_limit"] is None
        assert res["right_limit"] == 0

    def test_trigonometric_pole_has_opposite_limits(self):
        res = compute_limit("tan(x)", sp.pi / 2)
        assert res["ok"] and res["status"] == "dne"
        assert res["left_limit"] == sp.oo
        assert res["right_limit"] == -sp.oo
        assert r"\frac{\pi}{2}" in res["latex"]

    def test_inactive_piecewise_branch_does_not_restrict_real_domain(self):
        res = compute_limit("Piecewise((sqrt(x-10), x>10), (x, True))", 0)
        assert res["ok"] and res["status"] == "finite"
        assert res["left_limit"] == res["right_limit"] == 0

    def test_log_of_locally_positive_argument(self):
        res = compute_limit("log(1+x)/x", 0)
        assert res["ok"] and res["status"] == "finite"
        assert res["left_limit"] == res["right_limit"] == 1

    def test_basic_limit(self):
        res = compute_limit("x**2", 3)
        assert res["ok"] is True
        assert expr_eq(res["result"], "9")
        assert res["status"] == "finite"

    def test_limit_to_zero_dne(self):
        res = compute_limit("1/x", 0)
        assert res["ok"] is True
        assert res["status"] == "dne"
        assert res["result"] is None
        assert res["left_limit"] == -sp.oo
        assert res["right_limit"] == sp.oo

    def test_limit_equal_infinite(self):
        res = compute_limit("1/x**2", 0)
        assert res["ok"] is True
        assert res["status"] == "infinite"
        assert res["left_limit"] == res["right_limit"] == sp.oo

    def test_invalid_input(self):
        res = compute_limit("", 0)
        assert res["ok"] is False
        assert res["status"] == "error"


class TestAutoDetectVariable:
    def test_detect_variable_single(self):
        assert detect_variable("3*t**2 + 2*t") == "t"
        assert detect_variable("sin(u)") == "u"
        assert detect_variable("y**3 - 4*y") == "y"
        assert detect_variable("theta**2") == "theta"

    def test_detect_variable_default_constant(self):
        assert detect_variable("5") == "x"
        assert detect_variable("pi") == "x"
        assert detect_variable("") == "x"

    def test_integrate_auto_detect_t(self):
        res = integrate("3*t**2 + 2*t")
        assert res["ok"] is True
        assert res["variable"] == "t"
        assert expr_eq(res["result"], "t**3 + t**2")
        assert "dt" in res["latex"]
        assert "dt" in res["steps"][0]

    def test_integrate_auto_detect_u(self):
        res = integrate("sin(u)")
        assert res["ok"] is True
        assert res["variable"] == "u"
        assert expr_eq(res["result"], "-cos(u)")
        assert "du" in res["latex"]

    def test_differentiate_auto_detect_t(self):
        res = differentiate("3*t**2 + 2*t")
        assert res["ok"] is True
        assert res["variable"] == "t"
        assert expr_eq(res["result"], "6*t + 2")
        assert "\\frac{d}{dt}" in res["latex"]

    def test_compute_limit_auto_detect_t(self):
        res = compute_limit("t**2", 3)
        assert res["ok"] is True
        assert res["variable"] == "t"
        assert expr_eq(res["result"], "9")
        assert "\\lim_{t \\to 3}" in res["latex"]

    def test_differential_stripping_and_detection(self):
        res = integrate("3*t**2 dt")
        assert res["ok"] is True
        assert res["variable"] == "t"
        assert expr_eq(res["result"], "t**3")
        assert "dt" in res["latex"]

    def test_single_dt_integration(self):
        res = integrate("dt")
        assert res["ok"] is True
        assert res["variable"] == "t"
        assert expr_eq(res["result"], "t")

    def test_parameter_constant_priority(self):
        # In k*t, t should be detected as the independent variable over constant k
        res = integrate("k*t")
        assert res["ok"] is True
        assert res["variable"] == "t"
        assert expr_eq(res["result"], "k*t**2 / 2")

        # In c*t, t should be preferred over c
        res2 = integrate("c*t")
        assert res2["ok"] is True
        assert res2["variable"] == "t"
        assert expr_eq(res2["result"], "c*t**2 / 2")




class TestDomainAwareLimits:
    def test_exponential_pole_left_is_zero_not_infinity(self):
        res = compute_limit("2**(1/x)", 0)
        assert res["status"] == "dne"
        assert res["left_limit"] == 0
        assert res["right_limit"] == sp.oo

    def test_domain_gap_near_point_reports_left_only(self):
        res = compute_limit("sqrt(x**2-x/1000)", 0)
        assert res["status"] == "left_only"
        assert res["result"] == 0.0
        assert res["right_limit"] is None

    def test_single_point_domain_is_not_a_two_sided_limit(self):
        res = compute_limit("sqrt(-x**2)", 0)
        assert res["status"] == "dne"
        assert res["result"] is None
        assert res["left_limit"] is None and res["right_limit"] is None
        assert "ไม่มีจุดในโดเมนจริง" in res["latex"]

    def test_reciprocal_exponential_uses_each_side_value(self):
        res = compute_limit("1/(1+2**(1/x))", 0)
        assert res["status"] == "dne"
        assert res["left_limit"] == 1
        assert res["right_limit"] == 0


class TestIntegrandLatexMetadata:
    @pytest.mark.parametrize("expr_str", ["1/x", "tan(x)", "1/(2*x+1)", "arctan(x)"])
    def test_integrate_returns_clean_integrand_and_result_latex(self, expr_str):
        res = integrate(expr_str)
        assert res["ok"] is True
        assert res.get("integrand_latex")
        assert res.get("result_latex")
        for field in ("integrand_latex", "result_latex", "latex"):
            assert r"\operatorname{re}" not in res[field]
            assert r"\operatorname{im}" not in res[field]
            assert "Derivative" not in res[field]


class TestRealAbsoluteValueCalculus:
    @pytest.mark.parametrize(
        "expr_str,expected_str",
        [
            ("abs(x)", "sign(x)"),
            ("abs(2*x - 1)", "2*sign(2*x - 1)"),
            ("abs(x**2 - 1)", "2*x*sign(x**2 - 1)"),
            ("abs(x) + x**2", "2*x + sign(x)"),
        ],
    )
    def test_differentiate_abs_uses_real_sign_without_complex_parts(self, expr_str, expected_str):
        res = differentiate(expr_str)
        assert res["ok"] is True
        assert expr_eq(res["result"], expected_str)
        assert r"\operatorname{re}" not in res["latex"]
        assert r"\operatorname{im}" not in res["latex"]
        for step in res["steps"]:
            assert r"\operatorname{re}" not in step
            assert r"\operatorname{im}" not in step

    def test_integrate_abs_x_returns_closed_real_antiderivative(self):
        res = integrate("abs(x)")
        assert res["ok"] is True
        assert res.get("status") != "non_elementary"
        x = sp.Symbol("x", real=True)
        antideriv = res["result"].subs(sp.Symbol("x"), x)
        assert sp.simplify(antideriv - x * sp.Abs(x) / 2) == 0
        assert r"\int" in res["latex"]
        assert not any("ไม่มีปฏิยานุพันธ์" in s for s in res["steps"])

    @pytest.mark.parametrize("expr_str", ["abs(2*x - 1)", "x*abs(x)", "abs(x) + x**2"])
    def test_integrate_compound_abs_succeeds_on_reals(self, expr_str):
        res = integrate(expr_str)
        assert res["ok"] is True
        assert res["result"] is not None
        assert not res["result"].has(sp.Integral)
        # Verify derivative matches integrand at non-kink real sample points
        x_real = sp.Symbol("x", real=True)
        expr_real = sp.sympify(expr_str.replace("abs", "Abs")).subs(sp.Symbol("x"), x_real)
        antideriv_real = res["result"].subs(sp.Symbol("x"), x_real)
        for pt in (-2.3, 0.17, 1.7):
            diff_val = float(sp.diff(antideriv_real, x_real).subs(x_real, pt).evalf())
            orig_val = float(expr_real.subs(x_real, pt).evalf())
            assert diff_val == pytest.approx(orig_val, abs=1e-9)
