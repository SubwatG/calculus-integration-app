"""Test สำหรับ utils.riemann_solver (ผลรวมรีมันน์)

ครอบ logic บริสุทธิ์ ไม่ต้องเปิด Streamlit
ค่าอ้างอิงคำนวณด้วยมือสำหรับกรณีง่ายๆ
"""

import pytest

from utils.riemann_solver import METHODS, compute_riemann


class TestRiemannLeft:
    def test_x_squared_0_to_2_n2(self):
        # f(x)=x^2, [0,2], n=2, left
        # dx=1, points 0, 1 -> f(0)=0, f(1)=1 -> sum=1
        res = compute_riemann("x**2", 0, 2, 2, "left")
        assert res["ok"] is True
        assert abs(res["result"] - 1.0) < 1e-9
        assert len(res["steps"]) >= 4

    def test_constant_function(self):
        # f(x)=5, [0,4], n=4, left -> each box 5*1 -> total 20
        res = compute_riemann("5", 0, 4, 4, "left")
        assert res["ok"] is True
        assert abs(res["result"] - 20.0) < 1e-9


class TestRiemannRight:
    def test_x_squared_0_to_2_n2(self):
        # dx=1, points 1, 2 -> f(1)=1, f(2)=4 -> sum=5
        res = compute_riemann("x**2", 0, 2, 2, "right")
        assert res["ok"] is True
        assert abs(res["result"] - 5.0) < 1e-9


class TestRiemannMidpoint:
    def test_x_squared_0_to_2_n2(self):
        # dx=1, points 0.5, 1.5 -> f=0.25, 2.25 -> sum=2.5
        res = compute_riemann("x**2", 0, 2, 2, "midpoint")
        assert res["ok"] is True
        assert abs(res["result"] - 2.5) < 1e-9

    def test_midpoint_more_accurate(self):
        # n=50 midpoint should be close to exact value 8/3 ~ 2.6667
        res = compute_riemann("x**2", 0, 2, 50, "midpoint")
        assert res["ok"] is True
        assert abs(res["result"] - 8 / 3) < 0.01


class TestRiemannErrors:
    def test_invalid_expr(self):
        res = compute_riemann("", 0, 1, 4, "left")
        assert res["ok"] is False
        assert res["error"]

    def test_invalid_method(self):
        res = compute_riemann("x", 0, 1, 4, "nope")
        assert res["ok"] is False

    def test_bad_bounds(self):
        res = compute_riemann("x", 2, 1, 4, "left")
        assert res["ok"] is False

    def test_n_zero(self):
        res = compute_riemann("x", 0, 1, 0, "left")
        assert res["ok"] is False

    def test_n_non_integer(self):
        res = compute_riemann("x", 0, 1, 2.5, "left")
        assert res["ok"] is False

    def test_singular_sample_point_detected(self):
        # 1/x with left Riemann sum starting at 0 hits x=0
        res = compute_riemann("1/x", 0, 2, 4, "left")
        assert res["ok"] is False
        assert "ไม่ต่อเนื่อง" in res["error"] or "หารด้วยศูนย์" in res["error"]

    def test_analytic_interior_pole_detected(self):
        # 1/(x - sqrt(2)/2) has interior discontinuity at ~0.7071
        res = compute_riemann("1/(x - sqrt(2)/2)", 0, 1, 10, "left")
        assert res["ok"] is False
        assert "ไม่ต่อเนื่อง" in res["error"] or "หารด้วยศูนย์" in res["error"]

    def test_zero_exact_integral_error_pct_is_none(self):
        # x on [-1, 1] has exact integral = 0, error_pct should be None (undefined)
        res = compute_riemann("x", -1, 1, 2, "left")
        assert res["ok"] is True
        assert res["error_pct"] is None


class TestMethodsCatalog:
    def test_has_three_methods(self):
        assert set(METHODS.keys()) == {"left", "right", "midpoint"}
        for k, v in METHODS.items():
            assert len(v) == 2  # (Thai display name, latex subscript)

    def test_riemann_supports_variable_t(self):
        res = compute_riemann("t**2", 0, 2, 2, "left")
        assert res["ok"] is True
        assert res["variable"] == "t"
        assert "\\Delta t" in res["steps"][0]
        assert abs(res["result"] - 1.0) < 1e-9


class TestRiemannConceptualObservation:
    def test_left_step6_has_subscript_ln(self):
        res = compute_riemann("x**2", 0, 2, 2, "left")
        assert res["ok"] is True
        obs_step = [s for s in res["steps"] if "ข้อสังเกตเชิงแนวคิด" in s][0]
        assert "$L_n$" in obs_step

    def test_right_step6_has_subscript_rn(self):
        res = compute_riemann("x**2", 0, 2, 2, "right")
        assert res["ok"] is True
        obs_step = [s for s in res["steps"] if "ข้อสังเกตเชิงแนวคิด" in s][0]
        assert "$R_n$" in obs_step

    def test_midpoint_step6_has_subscript_mn(self):
        res = compute_riemann("x**2", 0, 2, 2, "midpoint")
        assert res["ok"] is True
        obs_step = [s for s in res["steps"] if "ข้อสังเกตเชิงแนวคิด" in s][0]
        assert "$M_n$" in obs_step

