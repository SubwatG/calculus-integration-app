import matplotlib.pyplot as plt
import pytest
import sympy as sp
from utils.plotter import (
    plot_area_between,
    plot_riemann,
    plot_improper,
    plot_volume,
)


@pytest.mark.parametrize("f,g", [("x", "0"), ("5", "0"), ("3", "1")])
def test_constant_curves_have_matching_shapes(f, g):
    fig, ax = plot_area_between(sp.sympify(f), sp.sympify(g), -1.0, 1.0)
    try:
        for line in ax.lines[:2]:
            assert len(line.get_xdata()) == len(line.get_ydata())
            assert len(line.get_xdata()) > 1
        assert ax.collections
    finally:
        plt.close(fig)


def test_plot_riemann_constant():
    fig, ax = plot_riemann(sp.sympify("3"), 0.0, 2.0, n=4, method="left")
    try:
        assert fig is not None and ax is not None
    finally:
        plt.close(fig)


def test_plot_improper_constant():
    fig, ax = plot_improper(sp.sympify("1"), 1.0, 2.0)
    try:
        assert fig is not None and ax is not None
    finally:
        plt.close(fig)


def test_plot_volume_constant():
    fig, ax = plot_volume(sp.sympify("2"), 0.0, 3.0, method="disk")
    try:
        assert fig is not None and ax is not None
    finally:
        plt.close(fig)


def test_plot_volume_washer():
    fig, ax = plot_volume(
        sp.sympify("sqrt(x)"),
        0.0,
        1.0,
        method="washer",
        inner_expr=sp.sympify("x**2"),
    )
    try:
        assert fig is not None and ax is not None
        assert len(ax.lines) >= 4
    finally:
        plt.close(fig)


def test_plotter_supports_arbitrary_variables():
    from utils.plotter import plot_tangent, plot_limit_near
    t = sp.Symbol("t")
    y = sp.Symbol("y")
    u = sp.Symbol("u")

    fig1, ax1 = plot_riemann(t**2, 0.0, 2.0, n=4)
    assert ax1.get_xlabel() == "t"
    plt.close(fig1)

    fig2, ax2 = plot_area_between(t, t**2, 0.0, 1.0)
    assert ax2.get_xlabel() == "t"
    plt.close(fig2)

    fig3, ax3 = plot_tangent(y**3, 1.0)
    assert ax3.get_xlabel() == "y"
    plt.close(fig3)

    fig4, ax4 = plot_limit_near(sp.sin(u) / u, 0.0)
    assert ax4.get_xlabel() == "u"
    plt.close(fig4)

    fig5, ax5 = plot_volume(y, 0.0, 2.0, method="disk")
    assert ax5.get_xlabel() == "y"
    plt.close(fig5)


def test_interactive_plotly_functions():
    from utils.plotter import (
        plot_riemann_plotly,
        plot_tangent_plotly,
        plot_limit_plotly,
        plot_volume_plotly,
        plot_improper_plotly,
        plot_area_between_plotly,
    )
    x = sp.Symbol("x")

    fig_riemann = plot_riemann_plotly(x**2, 0.0, 2.0, n=5, method="midpoint", exact=8/3)
    assert fig_riemann is not None
    assert len(fig_riemann.data) >= 2

    fig_tangent = plot_tangent_plotly(x**2, 1.0, slope=2.0)
    assert fig_tangent is not None
    assert len(fig_tangent.data) >= 2

    fig_limit = plot_limit_plotly((x**2 - 1)/(x - 1), 1.0, delta=0.2)
    assert fig_limit is not None
    assert len(fig_limit.data) >= 2

    fig_vol = plot_volume_plotly(sp.sqrt(x), 0.0, 1.0, method="washer", inner_expr=x**2)
    assert fig_vol is not None
    assert len(fig_vol.data) >= 4

    fig_improper = plot_improper_plotly(1/x**2, 1.0, "oo")
    assert fig_improper is not None
    assert len(fig_improper.data) >= 2

    fig_area = plot_area_between_plotly(x, x**2, 0.0, 1.0, crossings=[0.0, 1.0])
    assert fig_area is not None
    assert len(fig_area.data) >= 3


def test_plot_tangent_invalid_inputs_raise_value_error():
    from utils.plotter import plot_tangent, plot_tangent_plotly
    x = sp.Symbol("x")

    # Invalid non-numeric point a
    with pytest.raises(ValueError, match="ไม่สามารถแปลงจุดสัมผัส"):
        plot_tangent(x**2, "invalid_point")
    with pytest.raises(ValueError, match="ไม่สามารถแปลงจุดสัมผัส"):
        plot_tangent_plotly(x**2, "invalid_point")

    # Point not in real domain of f(a)
    with pytest.raises(ValueError, match="ไม่สามารถคำนวณพิกัด f"):
        plot_tangent(1 / x, 0.0)
    with pytest.raises(ValueError, match="ไม่สามารถคำนวณพิกัด f"):
        plot_tangent_plotly(1 / x, 0.0)


def test_plot_limit_invalid_inputs_raise_value_error():
    from utils.plotter import plot_limit_near, plot_limit_plotly
    x = sp.Symbol("x")

    # Invalid unparseable point a
    with pytest.raises(ValueError, match="ไม่สามารถแปลงจุดเข้าใกล้"):
        plot_limit_near(x**2, "not_a_number")
    with pytest.raises(ValueError, match="ไม่สามารถแปลงจุดเข้าใกล้"):
        plot_limit_plotly(x**2, "not_a_number")


def test_apply_default_layout_and_require_plotly():
    import plotly.graph_objects as go
    from utils.plotter import _apply_default_layout, _require_plotly
    import utils.plotter as plotter_mod

    # Verify default layout application
    fig = go.Figure()
    _apply_default_layout(fig, title="Test Plot", xaxis_title="u", yaxis_title="v", height=450)
    assert fig.layout.title.text == "Test Plot"
    assert fig.layout.xaxis.title.text == "u"
    assert fig.layout.yaxis.title.text == "v"
    assert fig.layout.template is not None
    assert fig.layout.height == 450
    assert fig.layout.margin.l == 40
    assert fig.layout.legend.orientation == "h"

    # Verify _require_plotly succeeds when available
    _require_plotly()

    # Verify _require_plotly raises ImportError when unavailable
    orig_has = plotter_mod.HAS_PLOTLY
    orig_go = plotter_mod.go
    try:
        plotter_mod.HAS_PLOTLY = False
        plotter_mod.go = None
        with pytest.raises(ImportError, match="Plotly is required"):
            _require_plotly()
    finally:
        plotter_mod.HAS_PLOTLY = orig_has
        plotter_mod.go = orig_go


def test_plotly_boundary_lines_are_solid_and_intersections_have_marker_symbol():
    """DOC-02 & TEST-05: Boundary vertical lines use solid style and crossings have explicit marker symbol."""
    from utils.plotter import (
        plot_area_between_plotly,
        plot_improper_plotly,
        plot_volume_plotly,
    )

    x = sp.Symbol("x")
    fig_area = plot_area_between_plotly(x, x**2, 0.0, 1.0, crossings=[0.0, 1.0])
    vline_shapes = [s for s in fig_area.layout.shapes if getattr(s, "type", None) == "line"]
    assert len(vline_shapes) >= 2
    assert all(s.line.dash == "solid" for s in vline_shapes)

    marker_traces = [t for t in fig_area.data if getattr(t, "name", "") == "จุดตัดเส้นโค้ง"]
    assert len(marker_traces) == 1
    assert marker_traces[0].marker.symbol == "circle"

    fig_vol = plot_volume_plotly(x, 0.0, 2.0, method="disk")
    vol_vlines = [s for s in fig_vol.layout.shapes if s.x0 == s.x1]
    assert len(vol_vlines) >= 2
    assert all(s.line.dash == "solid" for s in vol_vlines)

    fig_imp = plot_improper_plotly(1 / x**2, 1.0, 2.0)
    imp_vlines = [s for s in fig_imp.layout.shapes if s.x0 == s.x1]
    assert len(imp_vlines) >= 2
    assert all(s.line.dash == "solid" for s in imp_vlines)


def test_render_plotly_or_static_fallback(monkeypatch):
    """PERF-03 & ERR-02: render_plotly_or_static renders Plotly or falls back cleanly without leaking raw exceptions."""
    import streamlit as st
    from utils.plotter import render_plotly_or_static

    calls = []
    monkeypatch.setattr(st, "plotly_chart", lambda fig, **kw: calls.append(("plotly", fig)))
    monkeypatch.setattr(st, "pyplot", lambda fig: calls.append(("pyplot", fig)))
    monkeypatch.setattr(st, "warning", lambda msg: calls.append(("warning", msg)))

    render_plotly_or_static(lambda: "fake_plotly_fig", lambda: ("fake_mpl_fig", None))
    assert calls == [("plotly", "fake_plotly_fig")]

    calls.clear()
    render_plotly_or_static(
        lambda: (_ for _ in ()).throw(RuntimeError("internal secret traceback")),
        lambda: ("fake_mpl_fig", None),
    )
    assert calls[0][0] == "warning"
    assert "internal secret traceback" not in calls[0][1]
    assert calls[1] == ("pyplot", "fake_mpl_fig")


def test_plot_improper_odd_root_negative_base_and_terminology():
    """M1 & T1: Odd-denominator roots evaluate on x < 1 and Plotly title uses ปริพันธ์ไม่ตรงแบบ."""
    import numpy as np
    from utils.plotter import plot_improper_plotly

    x = sp.Symbol("x")
    expr = (x - 1) ** sp.Rational(-2, 3) + (x - 2) ** (-2)

    fig_p = plot_improper_plotly(expr, 0.0, 3.0)
    xs_shade = np.asarray(fig_p.data[1].x, dtype=float)
    ys_shade = np.asarray(fig_p.data[1].y, dtype=float)
    left_finite = np.isfinite(ys_shade) & (xs_shade < 1.0)
    assert int(left_finite.sum()) > 50
    assert "ปริพันธ์ไม่ตรงแบบ" in fig_p.layout.title.text
    assert "อินทิกรัล" not in fig_p.layout.title.text

    fig_m, ax_m = plot_improper(expr, 0.0, 3.0)
    try:
        line_x = np.asarray(ax_m.lines[0].get_xdata(), dtype=float)
        line_y = np.asarray(ax_m.lines[0].get_ydata(), dtype=float)
        assert int((np.isfinite(line_y) & (line_x < 1.0)).sum()) > 50
    finally:
        plt.close(fig_m)


def test_plot_improper_negative_curve_preserves_negative_y_range():
    """M2 visual: Negative curves like -1/x on (0, 1] are not clipped at y = -1."""
    from utils.plotter import plot_improper_plotly

    x = sp.Symbol("x")
    fig_p = plot_improper_plotly(-1 / x, 0.0, 1.0)
    y_range = list(fig_p.layout.yaxis.range)
    assert y_range[0] < -2.0
    assert y_range[1] > 0.0


def test_plot_tangent_and_limit_handle_odd_roots_on_negative_domain():
    """MATH-15 visual: Odd rational roots plot real negative branches for tangent and limit."""
    import numpy as np
    from utils.plotter import plot_limit_near, plot_limit_plotly, plot_tangent, plot_tangent_plotly

    x = sp.Symbol("x")
    cbrt = x ** sp.Rational(1, 3)
    two_thirds = x ** sp.Rational(2, 3)

    for expr in (cbrt, two_thirds):
        fig_tp = plot_tangent_plotly(expr, -1.0)
        xs_t = np.asarray(fig_tp.data[0].x, dtype=float)
        ys_t = np.asarray(fig_tp.data[0].y, dtype=float)
        assert int((np.isfinite(ys_t) & (xs_t < 0)).sum()) > 100

        fig_tm, ax_tm = plot_tangent(expr, -1.0)
        try:
            lx = np.asarray(ax_tm.lines[0].get_xdata(), dtype=float)
            ly = np.asarray(ax_tm.lines[0].get_ydata(), dtype=float)
            assert int((np.isfinite(ly) & (lx < 0)).sum()) > 100
        finally:
            plt.close(fig_tm)

    fig_lp = plot_limit_plotly(cbrt, "-1")
    xs_l = np.asarray(fig_lp.data[0].x, dtype=float)
    ys_l = np.asarray(fig_lp.data[0].y, dtype=float)
    assert int((np.isfinite(ys_l) & (xs_l < 0)).sum()) > 150
    assert len(fig_lp.data) >= 3

    fig_lm, ax_lm = plot_limit_near(cbrt, "-1")
    try:
        lx = np.asarray(ax_lm.lines[0].get_xdata(), dtype=float)
        ly = np.asarray(ax_lm.lines[0].get_ydata(), dtype=float)
        assert int((np.isfinite(ly) & (lx < 0)).sum()) > 150
    finally:
        plt.close(fig_lm)


def test_plot_area_and_improper_title_clears_mobile_modebar():
    """U1 visual: Area and improper Plotly titles sit below the top-right modebar and keep legend at bottom."""
    from utils.plotter import plot_area_between_plotly, plot_improper_plotly

    x = sp.Symbol("x")
    fig_area = plot_area_between_plotly(sp.cos(x), x, 0.0, 1.6, crossings=[0.739085])
    assert fig_area.layout.margin.t >= 70
    assert fig_area.layout.title.yref == "paper"
    assert fig_area.layout.title.yanchor == "bottom"
    assert fig_area.layout.legend.y < 0

    fig_imp = plot_improper_plotly(1 / x**2, 1.0, "inf")
    assert fig_imp.layout.margin.t >= 70
    assert fig_imp.layout.title.yref == "paper"
    assert fig_imp.layout.title.yanchor == "bottom"
    assert fig_imp.layout.legend.y < 0


def test_all_interactive_plotly_charts_clear_mobile_modebar_and_avoid_legend_overlap():
    """All Plotly charts place titles below the modebar, legends at bottom, and format e/pi cleanly."""
    from utils.plotter import (
        plot_limit_plotly,
        plot_riemann_plotly,
        plot_tangent_plotly,
        plot_volume_plotly,
    )

    x = sp.Symbol("x")
    figs_with_legend = [
        plot_limit_plotly(sp.exp(x), sp.E, delta=0.4),
        plot_riemann_plotly(x**2, 0.0, 2.0, n=5, method="midpoint", exact=8 / 3),
        plot_tangent_plotly(x**2, 1.0, slope=2.0),
        plot_volume_plotly(sp.sqrt(x), 0.0, 1.0, method="washer", inner_expr=x**2),
    ]
    for fig in figs_with_legend:
        assert fig.layout.margin.t >= 76
        assert fig.layout.title.yref == "paper"
        assert fig.layout.title.yanchor == "bottom"
        assert fig.layout.legend.y < 0
        assert "(Interactive)" not in (fig.layout.title.text or "")

    # Limit at e should display lowercase e rather than SymPy's internal E
    fig_e = figs_with_legend[0]
    assert "x -> e" in (fig_e.layout.title.text or "")
    assert "x -> E" not in (fig_e.layout.title.text or "")
    vline_texts = [ann.text for ann in (fig_e.layout.annotations or []) if getattr(ann, "text", None)]
    assert any("x = e" in t for t in vline_texts)

    # Limit at pi/2 should display π/2
    fig_pi = plot_limit_plotly(sp.sin(x), sp.pi / 2, delta=0.4)
    assert "π/2" in (fig_pi.layout.title.text or "")

    # Limit at infinity clears both top modebar and direction arrow
    fig_inf = plot_limit_plotly(1 / x, sp.oo)
    assert fig_inf.layout.margin.t >= 90
    assert fig_inf.layout.title.yref == "paper"
    assert fig_inf.layout.title.yanchor == "bottom"
    assert "→" not in (fig_inf.layout.title.text or "")








