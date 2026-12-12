"""Test สำหรับ test_limit_solver.py

ตรวจสอบสองด้าน:
  (1) Backward compatibility — โครงสร้าง dictionary และพฤติกรรมเดิมของ compute_limit_near
  (2) Pedagogical Hierarchy — ขั้นตอนการเฉลยจำแนกตามธรรมชาติของการสอนแคลคูลัส
      Level 1 Direct Substitution        (แทนค่าโดยตรง / ฟังก์ชันต่อเนื่อง)
      Level 2 Indeterminate 0/0          (แยกตัวประกอบ -> ตัดทอน -> แทนค่า)
      Level 3 Special Trig Limit         (lim sin(g)/g = 1)
      Level 4 Infinite Limit c/0         (เส้นกำกับแนวดิ่ง วิเคราะห์เครื่องหมายสองฝั่ง)
      Level 5 Absolute Value / Piecewise (แยกพิจารณาลิมิตซ้าย/ขวา)
      Level 6 Oscillating                (แกว่งกวัด ไม่มีลิมิต)
      Level 7 End Behavior (±∞)          (เส้นกำกับแนวนอน)
"""

import pytest
import sympy as sp

from utils.limit_solver import compute_limit_near
from utils.plotter import plot_limit_near


REQUIRED_KEYS = (
    "ok",
    "result",
    "latex",
    "steps",
    "expr",
    "error",
    "status",
    "variable",
    "left_limit",
    "right_limit",
    "is_oscillating",
    "a_sp",
)


def _steps_text(res: dict) -> str:
    """รวมข้อความทุกขั้นตอนไว้ด้วยกันเพื่อค้นหาคำสำคัญ"""
    return "\n".join(res["steps"])


class TestComputeLimitNear:
    """ชุดทดสอบเดิม (backward compatibility)"""

    def test_compute_limit_near_basic(self):
        res = compute_limit_near("(x**2-4)/(x-2)", 2)
        assert res["ok"] is True
        assert res["result"] == 4.0
        assert res["status"] == "finite"
        assert len(res["steps"]) >= 4

    def test_compute_limit_sin_x_over_x(self):
        res = compute_limit_near("sin(x)/x", 0)
        assert res["ok"] is True
        assert pytest.approx(res["result"]) == 1.0
        assert res["status"] == "finite"

    def test_compute_limit_near_invalid_input(self):
        res = compute_limit_near("", 2)
        assert res["ok"] is False
        assert res["status"] == "error"
        assert res["error"]

    def test_compute_limit_near_has_latex_result(self):
        res = compute_limit_near("(x**2-4)/(x-2)", 2)
        assert res["ok"] is True
        assert "4" in res["latex"]

    def test_plot_limit_near_figure(self):
        expr = sp.sympify("(x**2-4)/(x-2)")
        fig, ax = plot_limit_near(expr, 2.0, delta=0.2)
        assert fig is not None
        assert ax is not None

    def test_two_sided_limit_dne(self):
        res = compute_limit_near("1/x", 0)
        assert res["ok"] is True
        assert res["status"] == "dne"
        assert res["result"] is None
        assert res["left_limit"] == -sp.oo
        assert res["right_limit"] == sp.oo
        assert "\\neq" in res["steps"][-1]
        assert "หาค่าไม่ได้" in res["steps"][-1]

    def test_one_sided_domain_boundary_sqrt(self):
        res = compute_limit_near("sqrt(x)", 0)
        assert res["ok"] is True
        assert res["status"] == "right_only"
        assert res["result"] == 0.0
        assert "ลิมิตทางขวา" in res["steps"][1]

    def test_one_sided_domain_boundary_log(self):
        res = compute_limit_near("log(x)", 0)
        assert res["ok"] is True
        assert res["status"] == "right_only"
        assert res["result"] is None
        assert res["right_limit"] == -sp.oo

    def test_oscillating_singularity_sin_one_over_x(self):
        res = compute_limit_near("sin(1/x)", 0)
        assert res["ok"] is True
        assert res["status"] == "dne"
        assert res["is_oscillating"] is True
        assert any("แกว่งกวัด" in step for step in res["steps"])

    def test_equal_infinite_sides(self):
        res = compute_limit_near("1/x**2", 0)
        assert res["ok"] is True
        assert res["status"] == "infinite"
        assert res["result"] is None
        assert res["left_limit"] == res["right_limit"] == sp.oo

    def test_compute_limit_near_variable_t(self):
        res = compute_limit_near("sin(t)/t", 0)
        assert res["ok"] is True
        assert res["variable"] == "t"
        assert res["result"] == 1.0
        assert "\\lim_{t \\to 0}" in res["latex"]

    def test_return_keys_backward_compatible(self):
        res = compute_limit_near("(x**2-4)/(x-2)", 2)
        for key in REQUIRED_KEYS:
            assert key in res, f"missing key: {key}"
        assert res["a_str"] == "2"
        assert res["a_dir_left"] and res["a_dir_right"]
        assert res["is_infinite"] is False
        assert res["expr"] is not None


class TestPedagogicalHierarchy:
    """ชุดทดสอบใหม่: ขั้นตอนการเฉลยตามลำดับการสอน"""

    # ---------------- Level 1: Direct Substitution ----------------
    def test_level1_direct_substitution_polynomial(self):
        res = compute_limit_near("3*x+1", 2)
        assert res["ok"] is True
        assert res["status"] == "finite"
        assert res["result"] == 7.0
        text = _steps_text(res)
        assert "การแทนค่าโดยตรง" in text
        assert "f(2)" in text          # Displays computation of f(a)
        # Must not use rigid two-sided boilerplate text
        assert "พิจารณาลิมิตทางซ้าย" not in text
        assert "พิจารณาลิมิตทางขวา" not in text

    def test_level1_direct_substitution_continuous_function(self):
        res = compute_limit_near("cos(x)", 0)
        assert res["status"] == "finite"
        assert res["result"] == 1.0
        text = _steps_text(res)
        assert "การแทนค่าโดยตรง" in text
        assert "f(0)" in text
        assert "พิจารณาลิมิตทางซ้าย" not in text

    # ---------------- Level 2: Indeterminate 0/0 ----------------
    def test_level2_indeterminate_shows_preliminary_00(self):
        res = compute_limit_near("(x**2-9)/(x-3)", 3)
        assert res["status"] == "finite"
        assert res["result"] == 6.0
        text = _steps_text(res)
        assert "ยังไม่กำหนด" in text                     # Identifies Indeterminate Form
        assert "\\frac{0}{0}" in text                    # Shows initial evaluation = 0/0

    def test_level2_indeterminate_factoring_and_cancelling(self):
        res = compute_limit_near("(x**2-9)/(x-3)", 3)
        text = _steps_text(res)
        assert "แยกตัวประกอบ" in text
        assert "ตัดทอน" in text
        assert "x - 3" in text                           # Shows cancelled common factor
        assert "x - 3" in text and "x + 3" in text       # Factors of numerator and denominator
        # Do not use rigid two-sided boilerplate for factorable 0/0 problems
        assert "พิจารณาลิมิตทางซ้าย" not in text
        assert "พิจารณาลิมิตทางขวา" not in text

    def test_level2_cancel_justification_x_neq_a(self):
        res = compute_limit_near("(x**2-4)/(x-2)", 2)
        assert res["result"] == 4.0
        text = _steps_text(res)
        assert "x \\neq 2" in text                       # Justification that cancellation holds because x != 2
        assert "\\lim_{x \\to 2}" in text
        assert res["latex"].endswith("= 4")

    def test_level2_substitutes_into_reduced_form(self):
        res = compute_limit_near("(x**3-8)/(x-2)", 2)
        assert res["status"] == "finite"
        assert pytest.approx(res["result"]) == 12.0
        text = _steps_text(res)
        assert "แยกตัวประกอบ" in text
        assert "ตัดทอน" in text

    # ---------------- Level 3: Special Trig Limit ----------------
    def test_level3_special_trig_limit(self):
        res = compute_limit_near("sin(x)/x", 0)
        assert res["status"] == "finite"
        assert pytest.approx(res["result"]) == 1.0
        text = _steps_text(res)
        assert "ตรีโกณมิติ" in text
        assert "Squeeze" in text or "ทฤษฎีบทบีบ" in text
        assert "แยกตัวประกอบ" not in text                # Not a factorable 0/0 route

    def test_level3_special_trig_limit_with_coefficient(self):
        res = compute_limit_near("sin(3*x)/x", 0)
        assert res["status"] == "finite"
        assert pytest.approx(res["result"]) == 3.0
        assert "ตรีโกณมิติ" in _steps_text(res)

    # ---------------- Level 4: Infinite Limit / Asymptote ----------------
    def test_level4_infinite_asymptote_opposite_signs_dne(self):
        res = compute_limit_near("1/x", 0)
        assert res["status"] == "dne"
        assert res["result"] is None
        text = _steps_text(res)
        assert "เส้นกำกับแนวดิ่ง" in text
        assert "พิจารณาลิมิตทางซ้าย" in text
        assert "พิจารณาลิมิตทางขวา" in text
        assert "หาค่าไม่ได้" in res["steps"][-1]
        assert "\\neq" in res["steps"][-1]

    def test_level4_infinite_asymptote_same_sign(self):
        res = compute_limit_near("1/x**2", 0)
        assert res["status"] == "infinite"
        assert res["result"] is None
        text = _steps_text(res)
        assert "เส้นกำกับแนวดิ่ง" in text
        assert "ลู่ออกสู่อนันต์" in text or "Diverges" in text
        assert "พิจารณาลิมิตทางซ้าย" in text and "พิจารณาลิมิตทางขวา" in text

    # ---------------- Level 5: Absolute Value / Piecewise ----------------
    def test_level5_absolute_value_dne(self):
        res = compute_limit_near("abs(x)/x", 0)
        assert res["status"] == "dne"
        assert res["result"] is None
        text = _steps_text(res)
        assert "ค่าสัมบูรณ์" in text
        assert "พิจารณาลิมิตทางซ้าย" in text
        assert "พิจารณาลิมิตทางขวา" in text
        assert "หาค่าไม่ได้" in res["steps"][-1]

    def test_level5_absolute_value_shifted_dne(self):
        res = compute_limit_near("abs(x-2)/(x-2)", 2)
        assert res["status"] == "dne"
        assert res["result"] is None
        text = _steps_text(res)
        assert "ค่าสัมบูรณ์" in text
        assert "หาค่าไม่ได้" in res["steps"][-1]

    def test_level5_absolute_value_continuous_point(self):
        res = compute_limit_near("abs(x)", 0)
        assert res["status"] == "finite"
        assert res["result"] == 0.0
        assert "ค่าสัมบูรณ์" in _steps_text(res)

    # ---------------- Level 6 & 7: Preserved ----------------
    def test_level6_oscillating_intact(self):
        res = compute_limit_near("sin(1/x)", 0)
        assert res["is_oscillating"] is True
        assert res["status"] == "dne"
        text = _steps_text(res)
        assert "แกว่งกวัด" in text
        assert "-1, 1" in text

    def test_level6_oscillating_reports_actual_bounds_not_hardcoded(self):
        res_scaled = compute_limit_near("5*sin(1/x)", 0)
        assert res_scaled["is_oscillating"] is True
        assert res_scaled["status"] == "dne"
        text_scaled = _steps_text(res_scaled)
        assert "-5, 5" in text_scaled
        assert "-1, 1" not in text_scaled

        res_shifted = compute_limit_near("cos(1/x) + 3", 0)
        assert res_shifted["is_oscillating"] is True
        assert res_shifted["status"] == "dne"
        text_shifted = _steps_text(res_shifted)
        assert "2, 4" in text_shifted
        assert "-1, 1" not in text_shifted

        res_one_sided = compute_limit_near("(1 + sign(x))*sin(1/x)", 0)
        assert res_one_sided["is_oscillating"] is True
        assert res_one_sided["status"] == "dne"
        text_one_sided = _steps_text(res_one_sided)
        assert "ทางขวา" in text_one_sided
        assert "-2, 2" in text_one_sided

        res_inf = compute_limit_near("5*sin(x)", "inf")
        assert res_inf["is_oscillating"] is True
        assert res_inf["status"] == "dne"
        assert "-5, 5" in _steps_text(res_inf)

    def test_level7_end_behavior_intact(self):
        res = compute_limit_near("1/x", "inf")
        assert res["status"] == "finite"
        assert res["result"] == 0.0
        text = _steps_text(res)
        assert "End Behavior" in text
        assert "เส้นกำกับแนวนอน" in text

    def test_level7_end_behavior_negative_inf(self):
        res = compute_limit_near("1/x", "-inf")
        assert res["status"] == "finite"
        assert res["result"] == 0.0
        assert "End Behavior" in _steps_text(res)

    # ---------------- LaTeX Step Integrity ----------------
    def test_steps_latex_delimiters_balanced(self):
        cases = [
            ("(x**2-4)/(x-2)", 2),
            ("sin(x)/x", 0),
            ("sin(t)/t", 0),
            ("3*x+1", 2),
            ("1/x", 0),
            ("1/x**2", 0),
            ("abs(x)/x", 0),
            ("sqrt(x)", 0),
            ("log(x)", 0),
            ("sin(1/x)", 0),
            ("1/x", "inf"),
        ]
        for expr, a in cases:
            res = compute_limit_near(expr, a)
            assert res["ok"] is True, (expr, res.get("error"))
            assert res["steps"], expr
            for step in res["steps"]:
                assert step.count("$") % 2 == 0, (expr, step)

    def test_every_case_has_header_step(self):
        for expr, a in [("(x**2-4)/(x-2)", 2), ("1/x", 0), ("sin(1/x)", 0), ("sqrt(x)", 0)]:
            res = compute_limit_near(expr, a)
            assert "กำหนดโจทย์ลิมิต" in res["steps"][0]

    def test_p0_03_two_to_the_one_over_x_at_zero(self):
        """P0-03: 2**(1/x) at 0 has left limit 0, right limit oo, overall limit dne."""
        res = compute_limit_near("2**(1/x)", 0)
        assert res["ok"] is True
        assert res["status"] == "dne"
        assert res["left_limit"] == 0
        assert res["right_limit"] == sp.oo
        assert res["result"] is None
        assert "does not exist" in res["latex"]


class TestDomainAwareOneSidedLimits:
    """Real domain near the point, not a single sample, decides the sides."""

    def test_exponential_pole_has_distinct_sides(self):
        res = compute_limit_near("2**(1/x)", 0)
        assert res["status"] == "dne"
        assert res["result"] is None
        assert res["left_limit"] == 0
        assert res["right_limit"] == sp.oo

    def test_domain_gap_only_near_point_leaves_right_side_out(self):
        res = compute_limit_near("sqrt(x**2-x/1000)", 0)
        assert res["status"] == "left_only"
        assert res["result"] == 0.0
        assert res["left_limit"] == 0
        assert res["right_limit"] is None

    def test_no_punctured_real_domain_is_not_direct_substitution(self):
        res = compute_limit_near("sqrt(-x**2)", 0)
        assert res["status"] == "dne"
        assert res["result"] is None
        assert res["left_limit"] is None and res["right_limit"] is None
        assert res["has_real_approach"] is False
        assert res["defined_at_point"] is True
        assert any("ไม่มีจุดอื่นในโดเมนจริง" in step for step in res["steps"])
        assert any("เฉพาะที่จุด" in step for step in res["steps"])
        assert not any("แทนค่าโดยตรง" in step for step in res["steps"])

    @pytest.mark.parametrize("expr,a", [("sqrt(x)", -1), ("ln(x)", -2)])
    def test_m7_outside_real_domain_does_not_claim_defined_at_point(self, expr, a):
        from utils.sympy_solver import compute_limit
        for solve in (compute_limit_near, compute_limit):
            res = solve(expr, a)
            assert res["status"] == "dne"
            assert res["result"] is None
            assert res["has_real_approach"] is False
            assert res["defined_at_point"] is False
            text = "\n".join(res["steps"])
            assert "ยกเว้นที่จุดนั้นเอง" not in text
            assert "เฉพาะที่จุด" not in text
            assert "ไม่นิยามบนระบบจำนวนจริงทั้งที่จุด" in text

    def test_exponential_step_keeps_subterm_and_whole_expression_apart(self):
        res = compute_limit_near("1/(1+2**(1/x))", 0)
        assert (res["left_limit"], res["right_limit"]) == (1, 0)
        left_step = res["steps"][2]
        assert r"2^{\frac{1}{x}} \to 0" in left_step
        assert "ลิมิตทางซ้ายเป็น $1$" in left_step  # whole expression, not the power subterm
        assert res["status"] == "dne"

    def test_domain_is_decided_arbitrarily_close_to_the_point(self):
        from utils.sympy_solver import compute_limit

        for solve in (compute_limit_near, compute_limit):
            narrow = solve("sqrt(x*(x-1/10**12))", 0)
            assert (narrow["status"], narrow["left_limit"], narrow["right_limit"]) == ("left_only", 0, None)
            distant = solve("sqrt((x-1/10000)*(x-1/100000))", 0)
            assert distant["status"] == "finite"
            assert distant["left_limit"] == distant["right_limit"] == sp.sqrt(10)/100000

    def test_value_at_point_is_not_mistaken_for_the_limit(self):
        from utils.sympy_solver import compute_limit

        for solve in (compute_limit_near, compute_limit):
            res = solve("sign(x)**2", 0)
            assert res["status"] == "finite" and res["result"] == 1
            assert not any("ฟังก์ชันต่อเนื่องที่จุดนี้" in step for step in res["steps"])


class TestPinnedRealDomainCorpus:
    """Pinned cases from the frozen focus corpus (pr3-wide-battery).

    The real side domain is decided symbolically: an even root or logarithm
    whose leading term is negative near the point removes that whole side, even
    when SymPy's complex limit returns a number.
    """

    @pytest.mark.parametrize(
        "expr,a,expected",
        [
            ("tan(x)/x", 0, sp.Integer(1)),
            ("tan(3*x)/(2*x)", 0, sp.Rational(3, 2)),
            ("sin(5*x)/sin(2*x)", 0, sp.Rational(5, 2)),
        ],
    )
    def test_trig_ratio_is_finite_from_both_sides(self, expr, a, expected):
        res = compute_limit_near(expr, a)
        assert res["ok"] is True
        assert res["status"] == "finite"
        assert res["left_limit"] == expected
        assert res["right_limit"] == expected
        assert res["result"] == pytest.approx(float(expected))
        text = _steps_text(res)
        assert "ตรีโกณมิติ" in text or "จัดรูป" in text

    def test_sin_over_sqrt_has_no_real_left_side(self):
        # The complex limit is 0, but x < 0 has no real square root: only the
        # right-hand limit exists. Pinned so the complex value never wins.
        x = sp.Symbol("x")
        assert sp.limit(sp.sin(x) / sp.sqrt(x), x, 0) == 0
        res = compute_limit_near("sin(x)/sqrt(x)", 0)
        assert res["status"] == "right_only"
        assert res["left_limit"] is None
        assert res["right_limit"] == 0
        assert res["result"] == 0.0
        text = _steps_text(res)
        assert "พิจารณาลิมิตทางขวา" in text
        assert "พิจารณาลิมิตทางซ้าย" not in text

    def test_tan_at_pi_over_two_has_opposite_infinite_sides(self):
        res = compute_limit_near("tan(x)", sp.pi / 2)
        assert res["ok"] is True
        assert res["status"] == "dne"
        assert res["left_limit"] == sp.oo
        assert res["right_limit"] == -sp.oo
        assert res["result"] is None
        assert "-\\infty" in res["steps"][-1] and "\\infty" in res["steps"][-1]

    @pytest.mark.parametrize("gap", ["1/1000", "1/10**9", "1/10**12"])
    def test_narrow_domain_gap_is_decided_symbolically(self, gap):
        left_missing = compute_limit_near(f"sqrt(x**2-({gap})*x)", 0)
        assert (left_missing["status"], left_missing["left_limit"], left_missing["right_limit"]) == (
            "left_only", 0, None,
        )
        right_missing = compute_limit_near(f"sqrt(x**2+({gap})*x)", 0)
        assert (right_missing["status"], right_missing["left_limit"], right_missing["right_limit"]) == (
            "right_only", None, 0,
        )

    def test_distant_radical_is_finite_from_both_sides(self):
        res = compute_limit_near("sqrt((x-1/10000)*(x-1/100000))", 0)
        assert res["status"] == "finite"
        assert res["left_limit"] == res["right_limit"] == sp.sqrt(10) / 100000

    def test_sides_do_not_regress(self):
        for expr, a, left, right in (
            ("1/x", 0, -sp.oo, sp.oo),
            ("1/x**2", 0, sp.oo, sp.oo),
            ("sqrt(x)", 0, None, 0),
            ("log(x)", 0, None, -sp.oo),
            ("abs(x)/x", 0, -1, 1),
            ("2**(1/x)", 0, 0, sp.oo),
            ("sqrt(x**2-x/1000)", 0, 0, None),
        ):
            res = compute_limit_near(expr, a)
            assert (res["left_limit"], res["right_limit"]) == (left, right), expr


class TestCalculatorSharesRealDomainAnalysis:
    """The calculator (utils.sympy_solver) must agree with the lesson solver."""

    def test_calculator_pinned_cases(self):
        from utils.sympy_solver import compute_limit

        for expr, a, expected in (
            ("tan(x)/x", 0, 1),
            ("tan(3*x)/(2*x)", 0, sp.Rational(3, 2)),
            ("sin(5*x)/sin(2*x)", 0, sp.Rational(5, 2)),
        ):
            res = compute_limit(expr, a)
            assert res["status"] == "finite", expr
            assert res["result"] == expected, expr

    def test_calculator_sin_over_sqrt_is_right_sided_only(self):
        from utils.sympy_solver import compute_limit

        res = compute_limit("sin(x)/sqrt(x)", 0)
        assert res["status"] == "right_only"
        assert res["left_limit"] is None
        assert res["right_limit"] == 0
        assert res["result"] == 0.0

    def test_calculator_domain_cases_agree(self):
        from utils.sympy_solver import compute_limit

        for expr, a, status, left, right in (
            ("2**(1/x)", 0, "dne", 0, sp.oo),
            ("sqrt(x**2-x/1000)", 0, "left_only", 0, None),
            ("sqrt(x**2+x/1000)", 0, "right_only", None, 0),
            ("1/x", 0, "dne", -sp.oo, sp.oo),
            ("sqrt(-x**2)", 0, "dne", None, None),
        ):
            res = compute_limit(expr, a)
            assert (res["status"], res["left_limit"], res["right_limit"]) == (status, left, right), expr


class TestOddRootRealDomainLimits:
    """Odd rational powers are defined on all of R, including negative bases."""

    @pytest.mark.parametrize(
        "expr,a,expected",
        [
            ("x**(1/3)", 0, sp.Integer(0)),
            ("x**(1/3)", -1, sp.Integer(-1)),
            ("x**(2/3)", 0, sp.Integer(0)),
            ("(x-1)**(1/3)", 1, sp.Integer(0)),
            ("x**(1/5)", 0, sp.Integer(0)),
            ("(x**(1/3)+1)/(x+1)", -1, sp.Rational(1, 3)),
        ],
    )
    def test_odd_roots_have_two_sided_finite_limits(self, expr, a, expected):
        from utils.sympy_solver import compute_limit

        for solve in (compute_limit_near, compute_limit):
            res = solve(expr, a)
            assert res["ok"] is True, (solve.__name__, expr, a)
            assert res["status"] == "finite", (solve.__name__, expr, a, res)
            assert res["left_limit"] == expected, (solve.__name__, expr, a)
            assert res["right_limit"] == expected, (solve.__name__, expr, a)
            assert float(res["result"]) == pytest.approx(float(expected))

    def test_odd_root_poles_and_nested_even_root_domain(self):
        from utils.sympy_solver import compute_limit

        for solve in (compute_limit_near, compute_limit):
            r_odd_pole = solve("1/x**(1/3)", 0)
            assert (r_odd_pole["status"], r_odd_pole["left_limit"], r_odd_pole["right_limit"]) == ("dne", -sp.oo, sp.oo)

            r_even_num_pole = solve("1/x**(2/3)", 0)
            assert (r_even_num_pole["status"], r_even_num_pole["left_limit"], r_even_num_pole["right_limit"]) == ("infinite", sp.oo, sp.oo)

            r_shifted_pole = solve("1/(x**(1/3)+1)", -1)
            assert (r_shifted_pole["status"], r_shifted_pole["left_limit"], r_shifted_pole["right_limit"]) == ("dne", -sp.oo, sp.oo)

            r_sqrt_cbrt = solve("sqrt(x**(1/3))", 0)
            assert (r_sqrt_cbrt["status"], r_sqrt_cbrt["left_limit"], r_sqrt_cbrt["right_limit"]) == ("right_only", None, 0)

    def test_odd_root_at_negative_infinity(self):
        res = compute_limit_near("x**(1/3)", "-inf")
        assert res["ok"] is True
        assert res["status"] == "infinite"
        assert res["left_limit"] == -sp.oo
