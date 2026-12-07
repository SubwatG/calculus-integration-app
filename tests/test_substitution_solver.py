"""Test สำหรับ test_substitution_solver.py

TODO: นักศึกษา implement solver ให้ test นี้ผ่าน
ค่าคาดหวังอ้างอิงจาก docs/interactive-lessons-plan.md
"""

import pytest
import sympy as sp

from utils.substitution_solver import solve_substitution


class TestSolveSubstitution:
    def test_solve_substitution_basic(self):
        res = solve_substitution('2*x*exp(x**2)')
        assert res["ok"] is True
        assert res["status"] == "elementary"
        assert res["u_candidate"] is not None
        assert res["result"] is not None
        assert len(res["steps"]) >= 3

    def test_solve_substitution_detects_u_candidate(self):
        res = solve_substitution('(2*x + 1)*(x**2 + x)**5')
        assert res["ok"] is True
        assert res["status"] == "elementary"
        assert str(res["u_candidate"]) == "x**2 + x"
        assert str(res["du_candidate"]) == "2*x + 1"

    def test_solve_substitution_non_elementary_gaussian(self):
        res = solve_substitution('exp(-x**2)')
        assert res["ok"] is True
        assert res["status"] == "non_elementary"
        assert res["warning"] is not None
        assert "erf" in str(res["result"])
        assert "Non-Elementary" in res["steps"][1]

    def test_solve_substitution_non_elementary_sinc(self):
        res = solve_substitution('sin(x)/x')
        assert res["ok"] is True
        assert res["status"] == "non_elementary"
        assert "Si" in str(res["result"])

    def test_solve_substitution_invalid_input(self):
        res = solve_substitution('')
        assert res["ok"] is False
        assert res["status"] == "error"
        assert res["error"]

    def test_solve_substitution_has_latex_result(self):
        res = solve_substitution('2*x*exp(x**2)')
        assert res["ok"] is True
        assert res["latex"]

    def test_solve_substitution_variable_t(self):
        res = solve_substitution('2*t*exp(t**2)')
        assert res["ok"] is True
        assert res["variable"] == "t"
        assert str(res["u_candidate"]) == "t**2"
        assert "dt" in res["latex"]

    def test_solve_substitution_u_sub_detailed_steps(self):
        res = solve_substitution("2*x*cos(x**2)")
        assert res["ok"] is True
        assert res["status"] == "elementary"
        x = sp.Symbol("x")
        assert sp.simplify(res["result"] - sp.sin(x**2)) == 0
        steps_text = " ".join(res["steps"])
        assert "การเปลี่ยนตัวแปร" in steps_text or "u-Substitution" in steps_text
        assert "u = x^{2}" in steps_text or "x^{2}" in str(res["u_candidate"])
        assert "du = 2 x" in steps_text or "2 x" in steps_text
        assert "แทนค่ากลับ" in steps_text or "u = x^{2}" in steps_text
        assert "+ C" in res["latex"]
        assert "+ C" in steps_text

    def test_solve_substitution_by_parts_x_ln_x(self):
        res = solve_substitution("x*ln(x)")
        assert res["ok"] is True
        assert res["status"] == "elementary"
        x = sp.Symbol("x")
        expected = (x**2 * sp.log(x)) / 2 - (x**2) / 4
        assert sp.simplify(res["result"] - expected) == 0
        steps_text = " ".join(res["steps"])
        assert "การอินทิเกรตทีละส่วน" in steps_text or "By Parts" in steps_text
        assert "u = \\ln(x)" in steps_text or "u = \\log(x)" in steps_text or "\\ln" in steps_text
        assert "dv = x" in steps_text
        assert "du = \\frac{1}{x}" in steps_text or "1/x" in steps_text
        assert "v = " in steps_text and "\\frac{x^{2}}{2}" in steps_text
        assert "uv - \\int" in steps_text or "uv - \\int v \\, du" in steps_text
        assert "x > 0" in steps_text or "โดเมน" in steps_text
        assert "+ C" in res["latex"]
        assert "+ C" in steps_text

    def test_solve_substitution_by_parts_ln_x(self):
        res = solve_substitution("ln(x)")
        assert res["ok"] is True
        assert res["status"] == "elementary"
        x = sp.Symbol("x")
        expected = x * sp.log(x) - x
        assert sp.simplify(res["result"] - expected) == 0
        steps_text = " ".join(res["steps"])
        assert "dv = 1" in steps_text or "dv = dx" in steps_text or "dv = 1 \\, dx" in steps_text
        assert "x > 0" in steps_text or "โดเมน" in steps_text

    def test_solve_substitution_by_parts_x_exp_x(self):
        res = solve_substitution("x*exp(x)")
        assert res["ok"] is True
        assert res["status"] == "elementary"
        x = sp.Symbol("x")
        expected = (x - 1) * sp.exp(x)
        assert sp.simplify(res["result"] - expected) == 0
        steps_text = " ".join(res["steps"])
        assert "u = x" in steps_text
        assert "e^{x}" in steps_text or "exp(x)" in steps_text

    def test_solve_substitution_non_elementary_exp_x2(self):
        res = solve_substitution("exp(x**2)")
        assert res["ok"] is True
        assert res["status"] == "non_elementary"
        assert res["result"].has(sp.erfi)
        steps_text = " ".join(res["steps"])
        assert "Non-Elementary" in steps_text

    def test_verify_user_u_direct_success(self):
        from utils.substitution_solver import verify_user_u_substitution
        res = verify_user_u_substitution("2*x*sqrt(x**2 + 1)", "x**2 + 1")
        assert res["ok"] is True
        assert res["status"] == "direct"
        assert res["result"] is not None
        assert len(res["steps"]) >= 4
        steps_text = " ".join(res["steps"])
        assert "u = x^{2} + 1" in steps_text or "x^{2} + 1" in steps_text

    def test_verify_user_u_algebraic_adjustment(self):
        from utils.substitution_solver import verify_user_u_substitution
        res = verify_user_u_substitution("x*sqrt(x + 1)", "x + 1")
        assert res["ok"] is True
        assert res["status"] == "algebraic_adjustment"
        assert res["result"] is not None
        steps_text = " ".join(res["steps"])
        assert "จัดรูปพีชคณิตเสริม" in steps_text
        assert "แก้สมการ" in steps_text

    def test_verify_user_u_incompatible(self):
        from utils.substitution_solver import verify_user_u_substitution
        res = verify_user_u_substitution("2*x*sqrt(x**2 + 1)", "2*x")
        assert res["ok"] is False
        assert res["status"] == "incompatible"
        assert "ทางตัน" in res["message"] or "ยังเหลือตัวแปร" in res["message"]

    def test_verify_user_u_trivial(self):
        from utils.substitution_solver import verify_user_u_substitution
        res = verify_user_u_substitution("2*x*sqrt(x**2 + 1)", "x")
        assert res["ok"] is True
        assert res["status"] == "trivial"
        assert "เปลี่ยนชื่อตัวอักษร" in res["message"]

    def test_verify_user_u_unsuitable_warns_by_parts(self):
        from utils.substitution_solver import verify_user_u_substitution
        res = verify_user_u_substitution("x*exp(x)", "exp(x)")
        assert res["ok"] is False
        assert res["status"] in ("unsuitable_for_substitution", "incompatible")
        if res["status"] == "unsuitable_for_substitution":
            assert "By Parts" in res["message"] or "การอินทิเกรตทีละส่วน" in res["message"]

    def test_get_suggested_u_candidates(self):
        from utils.substitution_solver import get_suggested_u_candidates
        cands = get_suggested_u_candidates("2*x*sqrt(x**2 + 1)")
        assert "x**2 + 1" in cands or any("x**2" in c for c in cands)

    def test_solve_substitution_log_absolute_values(self):
        """MATH-08: ปฏิยานุพันธ์ของ 1/u, tan(x), 1/(ax+b) ต้องมีค่าสัมบูรณ์ในพจน์ log"""
        x = sp.Symbol("x")
        # 1/x -> ln|x| + C
        res = solve_substitution("1/x")
        assert res["ok"] is True
        assert res["result"] == sp.log(sp.Abs(x))
        assert r"\ln" in res["latex"]
        assert "|" in res["latex"]

        # tan(x) -> -ln|cos(x)| + C
        res_tan = solve_substitution("tan(x)")
        assert res_tan["ok"] is True
        assert res_tan["result"] == -sp.log(sp.Abs(sp.cos(x)))
        assert "|" in res_tan["latex"]

        # 1/(2x+1) -> 1/2 ln|2x+1| + C
        res_lin = solve_substitution("1/(2*x+1)")
        assert res_lin["ok"] is True
        assert res_lin["result"] == sp.log(sp.Abs(2 * x + 1)) / 2

        # 1/(x*log(x)) -> ln|ln(x)| + C
        res_loglog = solve_substitution("1/(x*log(x))")
        assert res_loglog["ok"] is True
        assert res_loglog["result"] == sp.log(sp.Abs(sp.log(x)))

    def test_solve_substitution_sec2_over_tan(self):
        """MATH-09: sec(x)**2/tan(x) ต้องรวมเป็น ln|tan(x)| + C"""
        x = sp.Symbol("x")
        res = solve_substitution("sec(x)**2/tan(x)")
        assert res["ok"] is True
        assert res["result"] == sp.log(sp.Abs(sp.tan(x)))
        assert "tan" in str(res["result"])

    def test_verify_user_u_log_absolute_values(self):
        """MATH-08 (UI): verify_user_u_substitution ต้องมีค่าสัมบูรณ์ในพจน์ log"""
        from utils.substitution_solver import verify_user_u_substitution
        # sec^2(x)/tan(x) with u = tan(x)
        res_sec = verify_user_u_substitution("sec(x)**2/tan(x)", "tan(x)")
        assert res_sec["ok"] is True
        assert "|" in res_sec["latex"]
        assert "tan" in str(res_sec["result"])

        # 1/(x*ln(x)) with u = ln(x)
        res_loglog = verify_user_u_substitution("1/(x*log(x))", "log(x)")
        assert res_loglog["ok"] is True
        assert "|" in res_loglog["latex"]

        # tan(x) with u = cos(x)
        res_tan = verify_user_u_substitution("tan(x)", "cos(x)")
        assert res_tan["ok"] is True
        assert "|" in res_tan["latex"]

        # 1/(2*x+1) with u = 2*x+1
        res_lin = verify_user_u_substitution("1/(2*x+1)", "2*x+1")
        assert res_lin["ok"] is True
        assert "|" in res_lin["latex"]

    def test_get_suggested_u_candidates_sanitized(self):
        """ตัวเลือก u ไม่ควรมีพจน์ส่วนกลับที่ผิดวิสัย เช่น 1/x, 1/(2x+1), 1/tan(x)"""
        from utils.substitution_solver import get_suggested_u_candidates
        cands_1_x = get_suggested_u_candidates("1/x")
        assert "1/x" not in cands_1_x

        cands_lin = get_suggested_u_candidates("1/(2*x+1)")
        assert "1/(2*x + 1)" not in cands_lin
        assert "1/x" not in cands_lin
        assert "2*x + 1" in cands_lin

        cands_loglog = get_suggested_u_candidates("1/(x*log(x))")
        assert "1/x" not in cands_loglog
        assert "1/log(x)" not in cands_loglog
        assert "log(x)" in cands_loglog

        cands_tan = get_suggested_u_candidates("tan(x)")
        assert "cos(x)" in cands_tan
        assert cands_tan[0] == "cos(x)"

    def test_verify_user_u_rejects_spurious_reciprocal(self):
        """การใส่ u = 1/x กับโจทย์ที่ไม่เข้าพวกต้องถูกปฏิเสธเป็น incompatible"""
        from utils.substitution_solver import verify_user_u_substitution
        res_lin = verify_user_u_substitution("1/(2*x+1)", "1/x")
        assert res_lin["ok"] is False
        assert res_lin["status"] == "incompatible"

        res_loglog = verify_user_u_substitution("1/(x*log(x))", "1/x")
        assert res_loglog["ok"] is False
        assert res_loglog["status"] == "incompatible"

        res_basic = verify_user_u_substitution("1/x", "1/x")
        assert res_basic["ok"] is False

    def test_step_titles_do_not_duplicate_prefix(self):
        """ข้อความขั้นตอนต้องไม่มี 'ขั้นที่ 1:' นำหน้าซ้ำซ้อน"""
        from utils.substitution_solver import verify_user_u_substitution
        res = verify_user_u_substitution("2*x*sqrt(x**2 + 1)", "x**2 + 1")
        for s in res["steps"]:
            assert not s.startswith("ขั้นที่ 1:")
            assert not s.startswith("ขั้นที่ 2:")

    def test_verify_user_u_1_over_x_with_u_x_squared(self):
        """P0-05 / R5: 1/x กับ u = x**2 ต้องยอมรับเป็น algebraic_adjustment และได้ ln|x|"""
        from utils.substitution_solver import verify_user_u_substitution
        res = verify_user_u_substitution("1/x", "x**2")
        assert res["ok"] is True
        assert res["status"] == "algebraic_adjustment"
        assert r"\ln" in res["latex"]
        assert "|" in res["latex"]
        assert res["result"] == sp.log(sp.Abs(sp.Symbol("x")))

    def test_verify_user_u_2x_cos_groups_differential(self):
        """P0-05: 2*x*cos(x**2) กับ u = x**2 ต้องจับกลุ่ม 2x dx = du ไม่สอนให้หารด้วยศูนย์"""
        from utils.substitution_solver import verify_user_u_substitution
        res = verify_user_u_substitution("2*x*cos(x**2)", "x**2")
        assert res["ok"] is True
        assert res["status"] == "direct"
        steps_text = " ".join(res["steps"])
        assert "2 x" in steps_text
        assert "dx = \\frac{du}{2 x}" not in steps_text
        assert "dx = \\frac{du}{2*x}" not in steps_text

    def test_verify_user_u_accepts_shifted_and_scaled_powers(self):
        from utils.substitution_solver import verify_user_u_substitution

        for u_text, expected in (("x**2+1", sp.cos(sp.Symbol("u") - 1)), ("x**2/2", 2 * sp.cos(2 * sp.Symbol("u")))):
            res = verify_user_u_substitution("2*x*cos(x**2)", u_text)
            assert res["ok"] is True
            assert sp.simplify(res["integrand_u"] - expected) == 0
            x = next(iter(res["result"].free_symbols))
            assert sp.simplify(sp.diff(res["result"], x) - 2*x*sp.cos(x**2)) == 0

        res = verify_user_u_substitution("1/x", "x**2+1")
        assert res["ok"] is True
        offset = sp.simplify(res["result"] - sp.log(sp.Abs(sp.Symbol("x"))))
        assert not offset.free_symbols and offset.is_real is True
        assert "แก้สมการย้อนกลับ" not in " ".join(res["steps"])

    def test_verify_user_u_affine_argument_is_accepted(self):
        """u = 2x+2 for 2*sin(4x+4) must be accepted (du = 2 dx leaves sin(2u))."""
        from utils.substitution_solver import verify_user_u_substitution

        res = verify_user_u_substitution("2*sin(4*x+4)", "2*x+2")
        assert res["ok"] is True
        assert res["status"] in ("direct", "algebraic_adjustment")
        u = sp.Symbol("u")
        assert sp.simplify(res["integrand_u"] - sp.sin(2 * u)) == 0
        x = sp.Symbol("x")
        assert sp.simplify(sp.diff(res["result"], x) - 2 * sp.sin(4 * x + 4)) == 0

    def test_solve_substitution_exp_rational_uses_real_arctangent(self):
        """exp(x)/(1+exp(2*x)) must return atan(exp(x)), not a RootSum/complex-log form."""
        x = sp.Symbol("x")
        res = solve_substitution("exp(x)/(1+exp(2*x))")
        assert res["ok"] is True
        assert res["method"] == "substitution"
        assert str(res["u_candidate"]) == "exp(x)"
        assert sp.simplify(res["result"] - sp.atan(sp.exp(x))) == 0
        assert sp.simplify(sp.diff(res["result"], x) - sp.exp(x) / (1 + sp.exp(2 * x))) == 0

    def test_solve_substitution_inverse_trig_alias(self):
        """arcsin must not be parsed as a product of letters."""
        x = sp.Symbol("x")
        res = solve_substitution("arcsin(x)")
        assert res["ok"] is True
        assert res["result"].free_symbols <= {x}
        assert sp.simplify(sp.diff(res["result"], x) - sp.asin(x)) == 0

    @pytest.mark.parametrize(
        "expr_str,expected_u",
        [
            ("x*sqrt(x+1)", "x + 1"),
            ("x*sqrt(2*x+1)", "2*x + 1"),
            ("x/(x+1)", "x + 1"),
            ("x*(x+3)**4", "x + 3"),
        ],
    )
    def test_solve_substitution_algebraic_adjustment_cases(self, expr_str, expected_u):
        """Auto-solver must use substitution with algebraic adjustment instead of standard fallback."""
        res = solve_substitution(expr_str)
        assert res["ok"] is True, expr_str
        assert res["method"] == "substitution", expr_str
        assert str(res["u_candidate"]) == expected_u, expr_str
        steps_text = "\n".join(res["steps"])
        assert "จัดรูปพีชคณิตเสริม" in steps_text
        assert "สูตรพื้นฐานของแคลคูลัส" not in steps_text
        assert r"\frac{du}{1}" not in steps_text
        # Verify derivative recovers integrand on a positive real sample point
        x = sp.Symbol("x", real=True)
        antideriv = res["result"].subs(sp.Symbol("x"), x)
        orig = sp.sympify(expr_str).subs(sp.Symbol("x"), x)
        diff_val = float(sp.diff(antideriv, x).subs(x, 2.0).evalf())
        orig_val = float(orig.subs(x, 2.0).evalf())
        assert diff_val == pytest.approx(orig_val, abs=1e-9)

    @pytest.mark.parametrize("expr_str", ["2^x*cos(x)", "x*2^x"])
    def test_solve_substitution_general_base_exponential_routes_to_by_parts(self, expr_str):
        """General base exponentials (a^x) multiplied by trig/poly must recommend by_parts."""
        res = solve_substitution(expr_str)
        assert res["ok"] is True, expr_str
        assert res["method"] == "by_parts", expr_str
        assert res["u_candidate"] is None
        x = sp.Symbol("x")
        orig = sp.sympify(expr_str.replace("^", "**"))
        assert sp.simplify(sp.diff(res["result"], x) - orig) == 0


def test_substitution_page_apptest_render():
    from pathlib import Path
    from streamlit.testing.v1 import AppTest

    page_path = Path(__file__).resolve().parent.parent / "pages" / "substitution.py"
    at = AppTest.from_file(str(page_path))
    at.run()
    assert not at.exception
    btn = [b for b in at.button if b.key == "btn_substitution_calc"][0]
    at.session_state["substitution_expr"] = "x*ln(x)"
    btn.click().run()
    assert not at.exception
    all_text = " ".join([m.value for m in at.markdown] + [info.value for info in at.info])
    assert "By Parts" in all_text or "การอินทิเกรตทีละส่วน" in all_text
