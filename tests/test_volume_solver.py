"""Test สำหรับ test_volume_solver.py

TODO: นักศึกษา implement solver ให้ test นี้ผ่าน
ค่าคาดหวังอ้างอิงจาก docs/interactive-lessons-plan.md
"""

import pytest

from utils.volume_solver import compute_volume


class TestComputeVolume:
    def test_compute_volume_basic(self):
        res = compute_volume('x', 0, 2, 'disk')
        assert res["ok"] is True
        # TODO: Validate result per topic
        assert res["result"] is not None
        assert len(res["steps"]) >= 3

    def test_compute_volume_invalid_input(self):
        res = compute_volume('', 0, 2, 'disk')
        assert res["ok"] is False
        assert res["error"]

    def test_compute_volume_invalid_bounds(self):
        res = compute_volume('x', 2, 0, 'disk')
        assert res["ok"] is False
        assert res["error"]

    def test_compute_volume_unsupported_method(self):
        res = compute_volume('x', 0, 2, 'washer')
        assert res["ok"] is False
        assert res["error"]

    def test_compute_volume_washer_success(self):
        res = compute_volume('sqrt(x)', 0, 1, 'washer', inner_expr_str='x**2')
        assert res["ok"] is True
        assert res["result"] == pytest.approx(3 * 3.141592653589793 / 10)
        assert res["method"] == "washer"
        assert res["inner_expr"] is not None

    def test_compute_volume_washer_swapped_radii_rejected(self):
        # MATH-13: Swapped outer/inner radii (R < r) must be rejected, not masked with abs()
        res = compute_volume('x**2', 0, 1, 'washer', inner_expr_str='sqrt(x)')
        assert res["ok"] is False
        assert res["result"] is None
        assert "R(x)" in res["error"] and "r(x)" in res["error"]

    def test_compute_volume_washer_negative_radius_rejected(self):
        # MATH-13: Negative radii violate R(x) >= r(x) >= 0
        res = compute_volume('1', 0, 1, 'washer', inner_expr_str='-1')
        assert res["ok"] is False
        assert res["result"] is None
        assert res["error"]

    def test_compute_volume_washer_steps_have_no_abs_bars(self):
        # MATH-13: Washer steps must not wrap the integral in absolute value bars
        res = compute_volume('sqrt(x)', 0, 1, 'washer', inner_expr_str='x**2')
        assert res["ok"] is True
        steps_text = " ".join(res["steps"])
        assert r"\left|" not in steps_text
        assert r"\right|" not in steps_text

    def test_compute_volume_unknown_method(self):
        res = compute_volume('x', 0, 2, 'shell')
        assert res["ok"] is False
        assert res["error"]

    def test_compute_volume_has_latex_result(self):
        res = compute_volume('x', 0, 2, 'disk')
        assert res["ok"] is True
        assert res["latex"]

    def test_plot_volume_figure(self):
        import sympy as sp
        from utils.plotter import plot_volume
        expr = sp.sympify("x")
        fig, ax = plot_volume(expr, 0.0, 2.0, "disk")
        assert fig is not None
        assert ax is not None

    def test_compute_volume_variable_t(self):
        res = compute_volume('t', 0, 2, 'disk')
        assert res["ok"] is True
        assert res["variable"] == "t"
        assert "\\, dt" in res["latex"]
        assert res["result"] == pytest.approx(8 * 3.141592653589793 / 3)

    def test_compute_volume_disk_detailed_steps(self):
        import math
        res = compute_volume('x', 0, 2, 'disk')
        assert res["ok"] is True
        assert res["result"] == pytest.approx(8 * math.pi / 3)
        steps_text = " ".join(res["steps"])
        assert "แกน" in steps_text
        assert "R(x) = x" in steps_text or "R(x)" in steps_text
        assert "dx" in steps_text
        assert "8" in res["latex"] and "\\pi" in res["latex"]

    def test_compute_volume_washer_detailed_steps(self):
        res = compute_volume('x', 0, 2, 'washer', inner_expr_str='0')
        assert res["ok"] is True
        steps_text = " ".join(res["steps"])
        assert "รัศมีนอก" in steps_text
        assert "รัศมีใน" in steps_text
        assert "แกน" in steps_text

    def test_compute_volume_bogus_method(self):
        res = compute_volume('x', 0, 2, 'bogus')
        assert res["ok"] is False
        assert res["error"]
        assert "bogus" in res["error"] or "ไม่รองรับ" in res["error"]

