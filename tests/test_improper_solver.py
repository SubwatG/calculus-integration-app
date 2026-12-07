"""Test สำหรับ test_improper_solver.py

TODO: นักศึกษา implement solver ให้ test นี้ผ่าน
ค่าคาดหวังอ้างอิงจาก docs/interactive-lessons-plan.md
"""

import pytest

from utils.improper_solver import compute_improper


class TestComputeImproper:
    def test_compute_improper_basic(self):
        res = compute_improper('1/x**2', 1, None)
        assert res["ok"] is True
        assert res["result"] == pytest.approx(1.0)
        assert res["status"] == "finite"
        assert len(res["steps"]) >= 3

    def test_finite_bounds_use_actual_upper_latex(self):
        res = compute_improper('1/x**2', 1, 2)
        assert res["ok"] is True
        assert res["status"] == "finite"
        assert res["result"] == pytest.approx(0.5)
        assert "\\infty" not in res["latex"]
        assert "2" in res["latex"]

    def test_infinite_upper_convergent(self):
        res = compute_improper('1/x**2', 1, None)
        assert res["status"] == "finite"
        assert res["result"] == pytest.approx(1.0)
        assert "\\infty" in res["latex"]

    def test_harmonic_on_infinite_interval_diverges(self):
        res = compute_improper('1/x', 1, None)
        assert res["ok"] is True
        assert res["status"] == "divergent"
        assert res["result"] is None

    def test_singular_endpoint_finite_range_diverges(self):
        res = compute_improper('1/x**2', 0, 1)
        assert res["ok"] is True
        assert res["status"] == "divergent"
        assert res["result"] is None

    def test_singular_endpoint_convergent(self):
        res = compute_improper('1/sqrt(x)', 0, 1)
        assert res["status"] == "finite"
        assert res["result"] == pytest.approx(2.0)
        steps_text = " ".join(res["steps"])
        assert "t \\to 0" in steps_text or "\\lim_{t \\to 0^{+}}" in steps_text or "\\lim_{t \\to 0^+}" in steps_text
        assert "\\lim_{t \\to 1}" not in steps_text

    def test_singular_upper_endpoint_convergent(self):
        res = compute_improper('1/sqrt(1-x)', 0, 1)
        assert res["status"] == "finite"
        assert res["result"] == pytest.approx(2.0)
        steps_text = " ".join(res["steps"])
        assert "t \\to 1" in steps_text or "\\lim_{t \\to 1^{-}}" in steps_text or "\\lim_{t \\to 1^-}" in steps_text

    def test_proper_integral_no_infinity(self):
        res = compute_improper('x', 0, 2)
        assert res["ok"] is True
        assert res["status"] == "finite"
        assert res["result"] == pytest.approx(2.0)
        assert "\\infty" not in res["latex"]
        assert "2" in res["latex"]

    def test_interior_singularity_is_not_finite_principal_value(self):
        res = compute_improper('1/x', -1, 1)
        assert res["status"] == "divergent"
        assert res["result"] is None
        assert len(res["interior_singularities"]) >= 1
        assert any("จุดไม่ต่อเนื่องภายในช่วง" in step for step in res["steps"])

    def test_interior_singularity_shifted(self):
        res = compute_improper('1/(x-1)**2', 0, 2)
        assert res["status"] == "divergent"
        assert res["result"] is None
        assert len(res["interior_singularities"]) >= 1

    def test_compute_improper_invalid_input(self):
        res = compute_improper('', 1, None)
        assert res["ok"] is False
        assert res["status"] == "error"
        assert res["error"]

    def test_compute_improper_has_latex_result(self):
        res = compute_improper('1/x**2', 1, None)
        assert res["ok"] is True
        assert res["latex"]

    def test_plot_improper_figure(self):
        import sympy as sp
        from utils.plotter import plot_improper
        expr = sp.sympify("1/x**2")
        fig, ax = plot_improper(expr, 1.0, None)
        assert fig is not None
        assert ax is not None

    def test_improper_both_infinite_convergent(self):
        res = compute_improper('1/(1+x**2)', '-inf', 'inf')
        assert res["ok"] is True
        assert res["status"] == "finite"
        assert res["result"] == pytest.approx(3.14159265)

    def test_improper_lower_infinite_convergent(self):
        res = compute_improper('exp(x)', '-inf', 0)
        assert res["ok"] is True
        assert res["status"] == "finite"
        assert res["result"] == pytest.approx(1.0)

    def test_improper_step_by_step_limit_substitution(self):
        res = compute_improper('1/x**2', 1, None)
        steps_text = " ".join(res["steps"])
        assert "\\lim_{t \\to \\infty}" in steps_text
        assert "- \\frac{1}{x}" in steps_text
        assert "\\lim_{t \\to \\infty}" in res["steps"][3]
        assert "ลู่เข้า (Converges)" in res["steps"][4]

    def test_improper_math_11_cases(self):
        # 1. ln(x)/sqrt(x) on [0, 1] -> -4
        res1 = compute_improper('ln(x)/sqrt(x)', 0, 1)
        assert res1["ok"] is True
        assert res1["status"] == "finite"
        assert res1["result"] == pytest.approx(-4.0)

        # 2. sqrt(x)*ln(x) on [0, 1] -> -4/9
        res2 = compute_improper('sqrt(x)*ln(x)', 0, 1)
        assert res2["ok"] is True
        assert res2["status"] == "finite"
        assert res2["result"] == pytest.approx(-4 / 9)

        # 3. 1/(x-1)**(2/3) on [0, 2] -> 6
        res3 = compute_improper('1/(x-1)**(2/3)', 0, 2)
        assert res3["ok"] is True
        assert res3["status"] == "finite"
        assert res3["result"] == pytest.approx(6.0)

        # 4. 1/x**0.5 on [1, inf] -> divergent
        res4 = compute_improper('1/x**0.5', 1, 'inf')
        assert res4["ok"] is True
        assert res4["status"] == "divergent"
        assert res4["result"] is None

    def test_p0_01_sin_x_over_x_on_symmetric_intervals(self):
        # sin(x)/x on [-1, 1] must be positive and ~1.892166
        res1 = compute_improper('sin(x)/x', -1, 1)
        assert res1["ok"] is True
        assert res1["status"] == "finite"
        assert res1["result"] == pytest.approx(1.8921661407, abs=1e-6)
        assert "0" not in res1["latex"].split("=")[-1]
        steps_text = " ".join(res1["steps"])
        assert "ลู่เข้าสู่ค่าจริงจำกัด" in steps_text

        # sin(x)/x on [-2, 2] must be positive and ~3.210826
        res2 = compute_improper('sin(x)/x', -2, 2)
        assert res2["ok"] is True
        assert res2["status"] == "finite"
        assert res2["result"] == pytest.approx(3.2108259536, abs=1e-6)

    def test_p0_01_one_over_x_diverges_not_cancelled(self):
        res = compute_improper('1/x', -1, 1)
        assert res["ok"] is True
        assert res["status"] == "divergent"
        assert res["result"] is None
        assert "0" not in res["latex"].split("=")[-1]

    def test_p0_01_real_domain_guard_sqrt_complex(self):
        # sqrt(x - 1/2) on [0, 1] is non-real on [0, 0.5)
        res_outside = compute_improper('sqrt(x - 1/2)', 0, 1)
        assert res_outside["ok"] is True
        assert res_outside["status"] in ("outside_domain", "unsupported")
        assert res_outside["result"] is None
        rhs = res_outside["latex"].split("=")[-1].strip()
        assert "\\sqrt{2} i" not in rhs
        assert " i" not in rhs and "+ i" not in rhs
        steps_text = " ".join(res_outside["steps"])
        assert "\\sqrt{2} i" not in steps_text
        assert "ไม่อยู่ในโดเมน" in steps_text or "นอกโดเมน" in steps_text

        # sqrt(x - 1/2) on [0.5, 1] is real and valid: sqrt(2)/6 ~ 0.235702
        res_valid = compute_improper('sqrt(x - 1/2)', 0.5, 1)
        assert res_valid["ok"] is True
        assert res_valid["status"] == "finite"
        assert res_valid["result"] == pytest.approx(0.23570226, abs=1e-6)

    def test_report_findings_divergent_status(self):
        """Case: 1/x on [1, inf) must return status 'divergent' with clear divergence step."""
        res = compute_improper('1/x', 1, 'inf')
        assert res["ok"] is True
        assert res["status"] == "divergent"
        assert res["result"] is None
        steps_text = " ".join(res["steps"])
        assert "ลู่ออก" in steps_text

    def test_report_findings_outside_domain_status(self):
        """Case: 1/sqrt(x*(1-x)) on [2, 3] is non-real; must return status 'outside_domain'."""
        res = compute_improper('1/sqrt(x*(1-x))', 2, 3)
        assert res["ok"] is True
        assert res["status"] == "outside_domain"
        assert res["result"] is None
        steps_text = " ".join(res["steps"])
        assert "ไม่เป็นจำนวนจริง" in steps_text or "นอกโดเมน" in steps_text

    def test_report_findings_unsupported_not_marked_as_divergent(self):
        """Case: x/(exp(x)-1) on [0, inf) cannot be evaluated in closed form.
        Must return status 'unsupported' and NOT 'divergent'."""
        res = compute_improper('x/(exp(x)-1)', 0, 'inf')
        assert res["ok"] is True
        assert res["status"] == "unsupported"
        assert res["result"] is None
        steps_text = " ".join(res["steps"])
        assert "ระบบยังไม่สามารถ" in steps_text or "ข้อจำกัด" in steps_text
        # CRITICAL: Must not claim it diverges!
        assert "ลู่ออก" not in steps_text

    def test_report_findings_convergent_exp_neg_x_sin_x(self):
        """Case: exp(-x)*sin(x)/x on [0, inf) converges to pi/4.
        Must evaluate correctly or not misclassify."""
        import sympy as sp
        res = compute_improper('exp(-x)*sin(x)/x', 0, 'inf')
        assert res["ok"] is True
        assert res["status"] == "finite"
        assert res["result"] == pytest.approx(float(sp.pi / 4), abs=1e-5)

    def test_two_endpoint_singularity_shows_antiderivative_and_endpoint_limits(self):
        """MATH-12: 1/sqrt(1-x**2) on [-1, 1] must show arcsin antiderivative
        and one-sided limits approaching -1^+ and 1^-, never V = or limits to 0."""
        import math
        res = compute_improper('1/sqrt(1-x**2)', -1, 1)
        assert res["ok"] is True
        assert res["status"] == "finite"
        assert res["result"] == pytest.approx(math.pi, abs=1e-6)
        steps_text = " ".join(res["steps"])
        assert r"\arcsin" in steps_text
        assert r"t \to -1^+" in steps_text
        assert r"s \to 1^-" in steps_text
        assert r"t \to 0^-" not in steps_text
        assert "V =" not in steps_text

    def test_abs_denominator_on_symmetric_interval_diverges(self):
        # 1/Abs(x) has no denominator root for SymPy to solve, so the singular
        # point must come from the real domain. Both halves diverge.
        res = compute_improper('1/Abs(x)', -1, 1)
        assert res["ok"] is True
        assert res["status"] == "divergent"
        assert res["result"] is None
        assert 0 in [float(s) for s in res["interior_singularities"]]
        steps_text = " ".join(res["steps"])
        assert "จุดไม่ต่อเนื่องภายในช่วง" in steps_text
        assert "ต่อเนื่องตลอดช่วงปิด" not in steps_text
        assert "\\text{outside domain}" not in res["latex"]

    def test_abs_denominator_shifted_interval_diverges(self):
        res = compute_improper('1/Abs(x-1)', 0, 2)
        assert res["ok"] is True
        assert res["status"] == "divergent"
        assert res["result"] is None
        assert 1 in [float(s) for s in res["interior_singularities"]]
        assert "\\text{outside domain}" not in res["latex"]

    def test_abs_denominator_integrable_case_stays_finite(self):
        # Guard the split path: the antiderivative carries Piecewise/meijerg, so
        # the solver must fall back to per-piece definite integrals, not error.
        res = compute_improper('1/sqrt(Abs(x-1))', 0, 2)
        assert res["ok"] is True
        assert res["status"] == "finite"
        assert res["result"] == pytest.approx(4.0)

    def test_narrow_nonreal_band_is_outside_domain(self):
        # Domain gap of width 1/1000 is too thin for 50-point sampling.
        res = compute_improper('sqrt(x-1/1000)', 0, 1)
        assert res["ok"] is True
        assert res["status"] == "outside_domain"
        assert res["result"] is None
        steps_text = " ".join(res["steps"])
        assert "บางส่วนของช่วง" in steps_text
        assert " i" not in res["latex"]

    def test_infinite_upper_bound_leaving_real_domain(self):
        # sqrt(200-x) is non-real on (200, inf); reporting "divergent" would be wrong.
        res = compute_improper('sqrt(200-x)', 0, 'inf')
        assert res["ok"] is True
        assert res["status"] == "outside_domain"
        assert res["result"] is None
        assert "\\text{diverges}" not in res["latex"]

    def test_m1_multiple_interior_singularities_divergent(self):
        # 1/(x-1)**(2/3) is integrable at x=1, but 1/(x-2)**2 diverges at x=2.
        res = compute_improper('1/(x-1)**(2/3)+1/(x-2)**2', 0, 3)
        assert res["ok"] is True
        assert res["status"] == "divergent"
        assert res["result"] is None
        assert "\\text{diverges}" in res["latex"]
        assert "5.27976" not in res["latex"]
        sings = [float(s) for s in res["interior_singularities"]]
        assert 1.0 in sings and 2.0 in sings
        steps_text = " ".join(res["steps"])
        assert "x = 1" in steps_text and "x = 2" in steps_text
        assert "ลู่ออก" in steps_text

    def test_m1_multiple_interior_singularities_convergent_arcosh(self):
        import math
        res = compute_improper('1/sqrt(Abs(x**2-1))', -2, 2)
        assert res["ok"] is True
        assert res["status"] == "finite"
        assert res["result"] == pytest.approx(math.pi + 2.0 * math.acosh(2.0), abs=1e-9)
        sings = [float(s) for s in res["interior_singularities"]]
        assert -1.0 in sings and 1.0 in sings
        steps_text = " ".join(res["steps"])
        assert "x = -1" in steps_text and "x = 1" in steps_text
        assert r"\operatorname{arcosh}" in res["latex"]
        assert r"\pi" in res["latex"]

    def test_m2_divergent_limit_sign_positive_and_negative(self):
        pos = compute_improper('1/x', 1, 'inf')
        assert pos["ok"] is True
        assert pos["status"] == "divergent"
        assert pos["result"] is None
        pos_steps = "\n".join(pos["steps"])
        assert r"= +\infty" in pos_steps
        assert r"= -\infty" not in pos_steps

        neg = compute_improper('-1/x', 1, 'inf')
        assert neg["ok"] is True
        assert neg["status"] == "divergent"
        assert neg["result"] is None
        neg_steps = "\n".join(neg["steps"])
        assert r"= -\infty" in neg_steps
        assert r"= \infty" not in neg_steps
        assert r"= +\infty" not in neg_steps

        neg_endpoint = compute_improper('-1/x**2', 0, 1)
        assert neg_endpoint["ok"] is True
        assert neg_endpoint["status"] == "divergent"
        assert r"= -\infty" in "\n".join(neg_endpoint["steps"])
