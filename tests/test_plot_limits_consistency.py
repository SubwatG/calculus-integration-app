"""Regression tests: limit/tangent plot traces must agree with solver verdicts.

Covers the P1/P2/P3 audit failures: invented targets for DNE limits, traces
bridging poles/jumps, and removable holes not broken or marked.
"""

from pathlib import Path

import numpy as np
import pytest
import sympy as sp
from matplotlib.colors import to_rgba

from utils.limit_solver import compute_limit_near
from utils.plotter import (
    plot_limit_near,
    plot_limit_plotly,
    plot_tangent,
    plot_tangent_plotly,
)


def _verdict_kwargs(res: dict) -> dict:
    return {
        "status": res.get("status"),
        "result": res.get("result"),
        "left_limit": res.get("left_limit"),
        "right_limit": res.get("right_limit"),
        "defined_at_point": res.get("defined_at_point"),
    }


DNE_CASES = [
    ("abs(x)/x", "0"),
    ("x/abs(x)", "0"),
    ("sign(x)", "0"),
    ("floor(x)", "0"),
    ("1/(1+2**(1/x))", "0"),
]


@pytest.mark.parametrize("expr_str,a_str", DNE_CASES)
def test_dne_limit_draws_no_target(expr_str, a_str):
    res = compute_limit_near(expr_str, a_str)
    assert res["status"] == "dne"
    assert res["result"] is None
    kwargs = _verdict_kwargs(res)

    fig = plot_limit_plotly(res["expr"], res["a_sp"], **kwargs)
    fig_m, ax = plot_limit_near(res["expr"], res["a_sp"], **kwargs)

    # No target trace/marker anywhere.
    for trace in fig.data:
        name = trace.name or ""
        assert "เป้าหมาย" not in name
        assert "ลิมิตด้าน" not in name
        assert "L =" not in name
    assert not any(line.get_label().startswith("Target") for line in ax.lines)
    assert not any(line.get_label().startswith("Right-hand limit") for line in ax.lines)
    assert not any(line.get_label().startswith("Left-hand limit") for line in ax.lines)

    # Title must not claim L = ...
    assert "L =" not in (fig.layout.title.text or "")
    assert "L =" not in ax.get_title()
    assert "DNE" in ax.get_title()


def test_right_only_limit_is_labelled_explicitly():
    res = compute_limit_near("sqrt(x)", "0")
    assert res["status"] == "right_only"
    kwargs = _verdict_kwargs(res)

    fig = plot_limit_plotly(res["expr"], res["a_sp"], **kwargs)
    _, ax = plot_limit_near(res["expr"], res["a_sp"], **kwargs)

    assert "ด้านขวา" in fig.layout.title.text
    assert "ด้านขวา" in ax.get_title()
    right_traces = [t for t in fig.data if t.mode == "markers" and "ลิมิตด้านขวา" in (t.name or "")]
    assert len(right_traces) == 1
    assert np.allclose(right_traces[0].x, [0.0])
    assert np.allclose(right_traces[0].y, [0.0])


BREAK_CASES = [
    ("1/x", "0"),
    ("tan(x)", "pi/2"),
    ("abs(x)/x", "0"),
    ("sign(x)", "0"),
    ("floor(x)", "0"),
]


@pytest.mark.parametrize("expr_str,a_str", BREAK_CASES)
def test_poles_and_jumps_have_nan_break(expr_str, a_str):
    res = compute_limit_near(expr_str, a_str)
    kwargs = _verdict_kwargs(res)
    fig = plot_limit_plotly(res["expr"], res["a_sp"], **kwargs)
    _, ax = plot_limit_near(res["expr"], res["a_sp"], **kwargs)

    assert np.isnan(fig.data[0].y).any()
    assert np.isnan(np.asarray(ax.lines[0].get_ydata(), dtype=float)).any()

    # Explicit y-range so poles cannot dictate the axes.
    y_range = fig.layout.yaxis.range
    assert y_range is not None
    assert max(abs(v) for v in y_range) < 26.0
    mpl_ylim = ax.get_ylim()
    assert max(abs(v) for v in mpl_ylim) < 26.0


def test_tan_poles_inside_window_are_broken():
    x = sp.Symbol("x", real=True)
    fig = plot_limit_plotly(sp.tan(x), 0.0)
    xs = np.asarray(fig.data[0].x, dtype=float)
    ys = np.asarray(fig.data[0].y, dtype=float)
    for pole in (-np.pi / 2, np.pi / 2):
        near = np.abs(xs - pole) <= 1e-6
        assert near.any()
        assert np.isnan(ys[near]).any()

    fig_m, ax = plot_limit_near(sp.tan(x), 0.0)
    xs_m = np.asarray(ax.lines[0].get_xdata(), dtype=float)
    ys_m = np.asarray(ax.lines[0].get_ydata(), dtype=float)
    for pole in (-np.pi / 2, np.pi / 2):
        near = np.abs(xs_m - pole) <= 1e-6
        assert near.any()
        assert np.isnan(ys_m[near]).any()


HOLE_CASES = [
    ("(x**2-4)/(x-2)", "2", 2.0, 4.0),
    ("sin(x)/x", "0", 0.0, 1.0),
    ("(x**2-4)/(x-2)", "0", 2.0, 4.0),
]


@pytest.mark.parametrize("expr_str,a_str,hx,hy", HOLE_CASES)
def test_removable_hole_is_broken_and_marked(expr_str, a_str, hx, hy):
    res = compute_limit_near(expr_str, a_str)
    kwargs = _verdict_kwargs(res)
    fig = plot_limit_plotly(res["expr"], res["a_sp"], **kwargs)
    _, ax = plot_limit_near(res["expr"], res["a_sp"], **kwargs)

    xs = np.asarray(fig.data[0].x, dtype=float)
    ys = np.asarray(fig.data[0].y, dtype=float)
    near = np.abs(xs - hx) <= 1e-6
    assert near.any()
    assert np.isnan(ys[near]).any()

    xs_m = np.asarray(ax.lines[0].get_xdata(), dtype=float)
    ys_m = np.asarray(ax.lines[0].get_ydata(), dtype=float)
    near_m = np.abs(xs_m - hx) <= 1e-6
    assert near_m.any()
    assert np.isnan(ys_m[near_m]).any()

    # Plotly: explicit open-circle hole marker at (hx, hy).
    hole_traces = [
        t for t in fig.data
        if t.mode == "markers" and getattr(t.marker, "symbol", None) == "circle-open"
    ]
    assert any(
        np.allclose(t.x, [hx]) and np.allclose(t.y, [hy]) for t in hole_traces
    )

    # Matplotlib: white-filled open circle at (hx, hy).
    hole_lines = [
        line for line in ax.lines
        if line.get_marker() == "o"
        and np.allclose(line.get_xdata(), [hx])
        and np.allclose(line.get_ydata(), [hy])
        and np.allclose(to_rgba(line.get_markerfacecolor()), (1.0, 1.0, 1.0, 1.0))
    ]
    assert hole_lines


def test_tangent_curve_breaks_poles_and_marks_interior_hole():
    x = sp.Symbol("x", real=True)

    fig = plot_tangent_plotly(sp.tan(x), 0.0)
    assert np.isnan(np.asarray(fig.data[0].y, dtype=float)).any()
    assert fig.layout.yaxis.range is not None
    _, ax = plot_tangent(sp.tan(x), 0.0)
    assert np.isnan(np.asarray(ax.lines[0].get_ydata(), dtype=float)).any()

    holed = (x**2 - 4) / (x - 2)
    fig_h = plot_tangent_plotly(holed, 0.0)
    xs = np.asarray(fig_h.data[0].x, dtype=float)
    ys = np.asarray(fig_h.data[0].y, dtype=float)
    near = np.abs(xs - 2.0) <= 1e-6
    assert near.any() and np.isnan(ys[near]).any()
    hole_traces = [
        t for t in fig_h.data
        if t.mode == "markers" and getattr(t.marker, "symbol", None) == "circle-open"
    ]
    assert any(np.allclose(t.x, [2.0]) and np.allclose(t.y, [4.0]) for t in hole_traces)

    _, ax_h = plot_tangent(holed, 0.0)
    assert np.isnan(np.asarray(ax_h.lines[0].get_ydata(), dtype=float)).any()
    assert any(
        line.get_marker() == "o"
        and np.allclose(line.get_xdata(), [2.0])
        and np.allclose(line.get_ydata(), [4.0])
        for line in ax_h.lines
    )


def test_limit_page_passes_solver_verdict_and_keeps_controls():
    page = Path(__file__).resolve().parent.parent / "pages" / "limit_approach.py"
    src = page.read_text(encoding="utf-8")
    assert 'key="limit_tail_window"' in src
    assert 'key="limit_a_str"' in src
    assert src.count("**verdict_kwargs") == 2
    for key in ("status", "result", "left_limit", "right_limit", "defined_at_point"):
        assert f'"{key}": res.get("{key}")' in src
