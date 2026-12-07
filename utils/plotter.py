"""
utils/plotter.py: Plotting functions for interactive calculus lessons.

Uses matplotlib (Agg) returning (fig, ax) for st.pyplot.
Uses Plotly for interactive figures when available.
"""

import sys
from typing import Any, Callable
import matplotlib

matplotlib.use("Agg")
from matplotlib.figure import Figure
from matplotlib.patches import Rectangle
import numpy as np
import sympy as sp

try:
    import plotly.graph_objects as go
    HAS_PLOTLY = True
except ImportError:
    go = None  # type: ignore
    HAS_PLOTLY = False

from utils.sympy_solver import _get_variable

# Playful Bauhaus Pop Palette (Geometric, Vibrant & Crisp)
CURVE = "#E11D48"      # Bauhaus Vibrant Rose / Magenta
FILL = "#FCE7F3"       # Soft Pastel Pink Shading
RECT = "#FDE047"       # Bauhaus Sunny Yellow for Riemann blocks
RECT_EDGE = "#18181B"  # Crisp Black Geometric Edge
GRID = "#E2E8F0"       # Subtle structural grid
TEXT = "#18181B"       # Stark Charcoal Black


def _require_plotly() -> None:
    """Ensure Plotly is installed and imported, or raise ImportError to trigger UI fallback."""
    if not HAS_PLOTLY or go is None:
        raise ImportError("Plotly is required for interactive plots but is not available.")


def render_plotly_or_static(
    plotly_builder: Callable[[], Any],
    fallback_builder: Callable[[], tuple[Any, Any]],
) -> None:
    """Render an interactive Plotly chart in Streamlit with automatic static Matplotlib fallback."""
    import streamlit as st

    try:
        fig_plotly = plotly_builder()
        st.plotly_chart(
            fig_plotly,
            use_container_width=True,
            config={"scrollZoom": True, "displayModeBar": True},
        )
    except Exception as exc:
        print(f"[plotter] Interactive Plotly failed: {type(exc).__name__}: {exc}", file=sys.stderr)
        st.warning("แสดงผลกราฟ interactive ขัดข้อง กำลังสลับไปใช้กราฟสำรอง")
        try:
            fig, _ = fallback_builder()
            st.pyplot(fig)
        except Exception as exc2:
            print(f"[plotter] Static fallback failed: {type(exc2).__name__}: {exc2}", file=sys.stderr)
            st.warning("ไม่สามารถวาดกราฟได้สำหรับฟังก์ชันหรือช่วงที่กำหนด")


def _apply_default_layout(
    fig: Any,
    title: str,
    xaxis_title: str = "x",
    yaxis_title: str = "y",
    height: int | None = None,
    **kwargs: Any,
) -> Any:
    """Apply unified clean layout configuration to Plotly figure."""
    layout_params: dict[str, Any] = {
        "title": title,
        "xaxis_title": xaxis_title,
        "yaxis_title": yaxis_title,
        "template": "plotly_white",
        "hovermode": "closest",
        "margin": dict(l=40, r=40, t=50, b=40),
        "legend": dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    }
    if height is not None:
        layout_params["height"] = height
    layout_params.update(kwargs)
    fig.update_layout(**layout_params)
    return fig


def _create_figure(figsize: tuple[float, float] = (8, 4.5)) -> tuple[Figure, Any]:
    """Create Figure and Axes in Object-Oriented style to prevent memory leaks."""
    fig = Figure(figsize=figsize)
    ax = fig.add_subplot(111)
    return fig, ax


def _as_curve(values, xs: np.ndarray) -> np.ndarray:
    """Broadcast scalar or array output to xs shape; keep nonfinite as nan for masked fills."""
    arr = np.asarray(values)
    if np.iscomplexobj(arr):
        arr = np.where(np.imag(arr) == 0, np.real(arr), np.nan)
    arr = np.asarray(arr, dtype=float)
    if arr.ndim == 0:
        arr = np.full(xs.shape, float(arr), dtype=float)
    elif arr.shape != xs.shape:
        arr = np.full(xs.shape, float(arr.flat[0]) if arr.size == 1 else np.nan, dtype=float)
    return np.where(np.isfinite(arr), arr, np.nan)


def _get_plot_var(*exprs) -> sp.Symbol:
    free = set()
    for e in exprs:
        if e is not None and hasattr(e, "free_symbols"):
            free |= e.free_symbols
    if not free:
        return sp.Symbol("x")
    dummy_expr = sum(free)
    return _get_variable(dummy_expr)


def _to_real_odd_roots(expr: sp.Expr) -> sp.Expr:
    """Rewrite odd-denominator rational powers to real-branch expressions for NumPy evaluation."""
    if not isinstance(expr, sp.Basic):
        return expr

    def _is_odd_root_pow(node) -> bool:
        return (
            isinstance(node, sp.Pow)
            and isinstance(node.exp, sp.Rational)
            and node.exp.q > 1
            and node.exp.q % 2 == 1
        )

    def _replace(node):
        p = int(node.exp.p)
        abs_pow = sp.Abs(node.base) ** node.exp
        if abs(p) % 2 == 1:
            return sp.sign(node.base) * abs_pow
        return abs_pow

    return expr.replace(_is_odd_root_pow, _replace)


def _lambdify_real(var: sp.Symbol, expr: sp.Expr):
    """Lambdify a SymPy expression for NumPy using real branches for odd-denominator roots."""
    real_expr = _to_real_odd_roots(expr)
    module_map = [
        {"real_root": lambda base, n: np.sign(base) * (np.abs(base) ** (1.0 / n))},
        "numpy",
    ]
    return sp.lambdify(var, real_expr, modules=module_map)


def _improper_y_bounds(finite_ys: np.ndarray) -> tuple[float, float, bool]:
    """Compute bounded (ymin, ymax, was_clipped) range supporting positive and negative curves."""
    raw_ymin = float(np.percentile(finite_ys, 2)) - 1.0
    raw_ymax = float(np.percentile(finite_ys, 98)) + 1.0
    ymin = max(-100.0, min(-0.5, raw_ymin))
    ymax = min(100.0, max(0.5, raw_ymax))
    if float(np.max(finite_ys)) > 0:
        ymax = max(5.0, ymax)
    if float(np.min(finite_ys)) < 0:
        ymin = min(-1.5, ymin)
    if ymax - ymin < 2.0:
        ymin = min(ymin, -1.0)
        ymax = max(ymax, 1.0)
    was_clipped = raw_ymax > 100.0 or raw_ymin < -100.0
    return ymin, ymax, was_clipped


def plot_riemann(
    expr: sp.Expr,
    a: float,
    b: float,
    n: int,
    method: str = "left",
    exact: float | None = None,
) -> tuple:
    """Plot f(x) or f(var) with Riemann sum rectangles.

    expr: SymPy expression (already parsed).
    a, b: Interval bounds.
    n: Number of subintervals.
    method: 'left' | 'right' | 'midpoint'.
    exact: Exact integral value (if available) for the title.

    Returns:
        tuple: (fig, ax)
    """
    var = _get_plot_var(expr)
    var_name = var.name
    f = sp.lambdify(var, expr, modules=["numpy"])
    dx = (b - a) / n
    pad = (b - a) * 0.05

    xs_smooth = np.linspace(a - pad, b + pad, 400)
    with np.errstate(all="ignore"):
        ys_smooth = _as_curve(f(xs_smooth), xs_smooth)

    # Sample points according to method
    if method == "left":
        xs_rect = np.array([a + i * dx for i in range(n)])
    elif method == "right":
        xs_rect = np.array([a + (i + 1) * dx for i in range(n)])
    else:  # midpoint
        xs_rect = np.array([a + (i + 0.5) * dx for i in range(n)])

    with np.errstate(all="ignore"):
        ys_rect = _as_curve(f(xs_rect), xs_rect)

    fig, ax = _create_figure()
    ax.plot(xs_smooth, ys_smooth, color=CURVE, lw=2, label=f"y = f({var_name})")
    ax.axhline(0, color="#999", lw=0.8)

    # Rectangles: use rectangle x as base
    for i in range(n):
        if method == "left":
            x0 = a + i * dx
        elif method == "right":
            x0 = a + i * dx  # Right Riemann uses right height, but box starts at x0
        else:
            x0 = a + i * dx
        y = ys_rect[i]
        rect = Rectangle(
            (x0, 0),
            dx,
            y,
            linewidth=1,
            edgecolor=RECT_EDGE,
            facecolor=RECT,
            alpha=0.35,
        )
        ax.add_patch(rect)

    # Shade area under actual curve (to compare with exact)
    xs_area = np.linspace(a, b, 300)
    with np.errstate(all="ignore"):
        ys_area = _as_curve(f(xs_area), xs_area)
    ax.fill_between(
        xs_area,
        ys_area,
        0,
        color=FILL,
        alpha=0.55,
        label=f"Exact area ∫f({var_name})d{var_name}",
    )

    ax.set_xlabel(var_name)
    ax.set_ylabel("y")
    method_label = {"left": "Left", "right": "Right", "midpoint": "Midpoint"}[method]
    title = f"Riemann Sum ({method_label}, n={n}, Δ{var_name}={dx:.4f})"
    if exact is not None:
        title += f"   | exact={exact:.6f}"
    ax.set_title(title)
    ax.grid(True, color=GRID, lw=0.5)
    ax.legend(loc="upper right", fontsize=9)
    fig.tight_layout()
    return fig, ax


# ---------------------------------------------------------------------------
# Plotter stubs for interactive lessons
# TODO: Implement actual plotting logic for each function (refer to plot_riemann above)
# Note: plot labels must be English only (matplotlib lacks Thai fonts)
# ---------------------------------------------------------------------------

def _stub_figure(title: str) -> tuple:
    """Create a placeholder figure with a TODO note to prevent UI errors."""
    fig, ax = _create_figure()
    ax.text(
        0.5, 0.5,
        f"{title}\n(TODO: ยังไม่ implement กราฟนี้)",
        ha="center", va="center", fontsize=12, color="#9ca3af",
        transform=ax.transAxes,
    )
    ax.axis("off")
    fig.tight_layout()
    return fig, ax


def plot_tangent(
    expr: sp.Expr,
    a: float,
    span: float = 3.0,
    slope: float | None = None,
    status: str = "finite",
) -> tuple:
    """Plot f(x) or f(var) and its tangent line at point a.

    expr: SymPy expression.
    a: Tangent evaluation point.
    span: Range width around point a.
    slope: Tangent line slope (if finite).
    status: Tangent line status ('finite', 'vertical', 'non_differentiable', 'undefined_point').
    """
    var = _get_plot_var(expr)
    var_name = var.name
    f = sp.lambdify(var, expr, modules=["numpy"])

    try:
        a_num = float(a)
        if not np.isfinite(a_num):
            raise ValueError(f"จุด a ต้องเป็นจำนวนจริงจำกัด (ได้รับ {a})")
    except Exception as e:
        raise ValueError(f"ไม่สามารถแปลงจุดสัมผัส '{a}' เป็นค่าจำนวนจริงได้: {e}") from e

    fa_sym = expr.subs(var, a_num)
    try:
        fa_eval = complex(fa_sym.evalf())
        if abs(fa_eval.imag) > 1e-9 or not np.isfinite(fa_eval.real):
            raise ValueError(f"ค่า f({a_num}) ไม่อยู่ในโดเมนจำนวนจริง ({fa_sym})")
        fa = float(fa_eval.real)
    except Exception as e:
        raise ValueError(f"ไม่สามารถคำนวณพิกัด f({a_num}) ที่จุดสัมผัสได้: {e}") from e

    if slope is None and status == "finite":
        df = sp.diff(expr, var)
        slope_sym = df.subs(var, a_num)
        try:
            slope_eval = complex(slope_sym.evalf())
            if abs(slope_eval.imag) > 1e-9 or not np.isfinite(slope_eval.real):
                raise ValueError(f"ความชันที่จุด {var_name} = {a_num} ไม่อยู่ในโดเมนจำนวนจริงจำกัด")
            slope = float(slope_eval.real)
        except Exception as e:
            raise ValueError(f"ไม่สามารถคำนวณความชันที่จุด {var_name} = {a_num} ได้: {e}") from e

    x_min = a_num - span
    x_max = a_num + span
    xs = np.linspace(x_min, x_max, 400)

    with np.errstate(all="ignore"):
        ys = _as_curve(f(xs), xs)
        ys = np.where(np.abs(ys) > 1e4, np.nan, ys)

    fig, ax = _create_figure()
    ax.plot(xs, ys, color=CURVE, lw=2.5, label=f"y = f({var_name})")

    if status == "vertical":
        ax.axvline(
            a_num,
            color="#D96B27",
            lw=2,
            linestyle="--",
            label=f"Vertical Tangent at {var_name}={a_num:.2f}",
        )
        title_str = f"Vertical Tangent at {var_name} = {a_num:.2f}  |  Slope m = ∞"
    elif status == "non_differentiable":
        title_str = f"Non-Differentiable at {var_name} = {a_num:.2f}"
    elif status == "finite" and slope is not None:
        ys_tangent = slope * (xs - a_num) + fa
        ax.plot(
            xs,
            ys_tangent,
            color="#D96B27",
            lw=2,
            linestyle="--",
            label=f"Tangent at {var_name}={a_num:.2f} (m={slope:.2f})",
        )
        title_str = f"Tangent Line at {var_name} = {a_num:.2f}  |  Slope m = {slope:.4f}"
    else:
        title_str = f"Point at {var_name} = {a_num:.2f}"

    point_label = f"Point ({a_num:.2f}, {fa:.2f})"
    if status == "non_differentiable":
        point_label += " (Non-diff)"
    ax.scatter(
        [a_num],
        [fa],
        color="#C0392B",
        s=65,
        zorder=5,
        label=point_label,
    )

    ax.axhline(0, color="#999", lw=0.8, linestyle=":")
    ax.axvline(0, color="#999", lw=0.8, linestyle=":")

    y_valid = ys[np.isfinite(ys)]
    if len(y_valid) > 0:
        y_low = min(fa - span, float(np.percentile(y_valid, 5)))
        y_high = max(fa + span, float(np.percentile(y_valid, 95)))
        pad = max(1.0, (y_high - y_low) * 0.15)
        ax.set_ylim(y_low - pad, y_high + pad)

    ax.set_xlabel(var_name)
    ax.set_ylabel("y")
    ax.set_title(title_str)
    ax.grid(True, color=GRID, lw=0.5)
    ax.legend(loc="best", fontsize=9)
    fig.tight_layout()
    return fig, ax


def plot_limit_near(
    expr: sp.Expr,
    a: float | int | str | sp.Expr = 0.0,
    delta: float = 0.5,
    span: float = 3.0,
) -> tuple:
    """Plot curve and approaching points toward a from both sides (or limits at infinity).

    expr: SymPy expression.
    a: Target limit point (supports numbers, symbols like pi/2, e, and inf/-inf).
    delta: Neighborhood step distance from left and right.
    span: Range width around point a.
    """
    var = _get_plot_var(expr)
    var_name = var.name
    s_a = str(a).lower().replace(" ", "")
    is_pos_inf = (s_a in ("inf", "+inf", "oo", "+oo") or a == sp.oo)
    is_neg_inf = (s_a in ("-inf", "-oo", "-infinity") or a == -sp.oo)

    if is_pos_inf or is_neg_inf:
        f = sp.lambdify(var, expr, modules=["numpy"])
        target_inf = sp.oo if is_pos_inf else -sp.oo
        try:
            lim_sym = sp.limit(expr, var, target_inf)
            lim_val = float(lim_sym.evalf()) if getattr(lim_sym, "is_finite", False) else None
        except Exception:
            lim_sym = None
            lim_val = None

        xs = np.linspace(0.5, 40.0, 400) if is_pos_inf else np.linspace(-40.0, -0.5, 400)
        with np.errstate(all="ignore"):
            ys = _as_curve(f(xs), xs)
            ys = np.where(np.abs(ys) > 1e4, np.nan, ys)

        fig, ax = _create_figure()
        ax.plot(xs, ys, color=CURVE, lw=2.5, label=f"y = f({var_name})")
        ax.axhline(0, color="#999", lw=0.8, linestyle=":")

        title_dir = "+oo" if is_pos_inf else "-oo"
        if lim_val is not None and np.isfinite(lim_val):
            ax.axhline(lim_val, color="#E74C3C", lw=1.6, linestyle="--", label=f"Horizontal Asymptote y = {lim_val:.4f}")

        # Adjust y-scale to keep asymptotes and curve visible, preventing squashing from singularities
        finite_ys = ys[np.isfinite(ys)]
        if len(finite_ys) > 0:
            if lim_val is not None and np.isfinite(lim_val):
                tail_start = int(len(xs) * 0.3)
                tail_ys = ys[tail_start:]
                tail_finite = tail_ys[np.isfinite(tail_ys)]
                if len(tail_finite) > 0:
                    q_low = float(np.percentile(tail_finite, 2))
                    q_high = float(np.percentile(tail_finite, 98))
                else:
                    q_low, q_high = lim_val - 2.0, lim_val + 2.0
                y_min = min(q_low, lim_val, 0.0)
                y_max = max(q_high, lim_val, 0.0)
                pad = max(0.5, (y_max - y_min) * 0.15)
                ax.set_ylim(y_min - pad, y_max + pad)
            else:
                p_low = float(np.percentile(finite_ys, 2))
                p_high = float(np.percentile(finite_ys, 95))
                if p_low < p_high:
                    pad = max(1.0, (p_high - p_low) * 0.1)
                    ax.set_ylim(p_low - pad, min(p_high + pad, 100.0))

        ax.set_xlabel(var_name)
        ax.set_ylabel("y")
        l_str = f"{lim_val:.4f}" if lim_val is not None else str(lim_sym)
        ax.set_title(f"End Behavior as {var_name} -> {title_dir}  |  L = {l_str}")
        ax.grid(True, color=GRID, lw=0.5)
        ax.legend(loc="best", fontsize=9)
        fig.tight_layout()
        return fig, ax

    # Finite point (number or symbolic expression like pi/2)
    try:
        if isinstance(a, (int, float)):
            a_num = float(a)
            a_disp = f"{a_num:.2f}"
            a_target = sp.Rational(str(a))
        else:
            from utils.limit_solver import _parse_target_a
            a_target = _parse_target_a(a)
            a_num = float(a_target.evalf())
            a_disp = f"${sp.latex(a_target)}$"
        if not np.isfinite(a_num):
            raise ValueError(f"จุดเข้าใกล้ a ต้องเป็นจำนวนจริงจำกัด (ได้รับ {a})")
    except Exception as e:
        raise ValueError(f"ไม่สามารถแปลงจุดเข้าใกล้ '{a}' เป็นค่าจำนวนจริงได้: {e}") from e

    f = sp.lambdify(var, expr, modules=["numpy"])
    try:
        lim_sym = sp.limit(expr, var, a_target)
        lim_val = float(lim_sym.evalf()) if getattr(lim_sym, "is_finite", False) else None
        lim_finite = lim_val is not None and np.isfinite(lim_val)
    except Exception:
        lim_sym = None
        lim_val = None
        lim_finite = False

    x_min = a_num - span
    x_max = a_num + span
    # Slightly avoid point a to prevent numerical division by zero
    xs_left = np.linspace(x_min, a_num - 1e-4, 200)
    xs_right = np.linspace(a_num + 1e-4, x_max, 200)
    xs = np.concatenate([xs_left, xs_right])

    with np.errstate(all="ignore"):
        ys = _as_curve(f(xs), xs)
        ys = np.where(np.abs(ys) > 1e4, np.nan, ys)

    fig, ax = _create_figure()
    ax.plot(xs, ys, color=CURVE, lw=2.5, label=f"y = f({var_name})")

    # Vertical line at var = a
    ax.axvline(a_num, color="#9ca3af", lw=1.2, linestyle="--", label=f"{var_name} = {a_disp}")
    ax.axhline(0, color="#999", lw=0.8, linestyle=":")

    # Target limit point at var = a
    if lim_finite and lim_val is not None:
        ax.plot(
            [a_num],
            [lim_val],
            marker="o",
            markersize=8,
            markerfacecolor="white",
            markeredgecolor="#C0392B",
            markeredgewidth=2,
            zorder=5,
            label=f"Target L = {lim_val:.4f}",
        )
        ax.axhline(lim_val, color="#E5E7EB", lw=1, linestyle=":")

    # Approaching points: left x_L = a - delta, right x_R = a + delta (distance d)
    x_l = a_num - delta
    x_r = a_num + delta

    try:
        y_l = float(expr.subs(var, x_l))
    except (TypeError, ValueError):
        y_l = None

    try:
        y_r = float(expr.subs(var, x_r))
    except (TypeError, ValueError):
        y_r = None

    if y_l is not None and np.isfinite(y_l):
        ax.scatter([x_l], [y_l], color="#2980B9", s=60, zorder=6, label=f"Left: {var_name}={x_l:.2f}")
        if lim_finite and lim_val is not None:
            ax.annotate(
                "",
                xy=(a_num - 0.05 * delta, lim_val),
                xytext=(x_l, y_l),
                arrowprops=dict(arrowstyle="->", color="#2980B9", lw=1.5),
            )

    if y_r is not None and np.isfinite(y_r):
        ax.scatter([x_r], [y_r], color="#E67E22", s=60, zorder=6, label=f"Right: {var_name}={x_r:.2f}")
        if lim_finite and lim_val is not None:
            ax.annotate(
                "",
                xy=(a_num + 0.05 * delta, lim_val),
                xytext=(x_r, y_r),
                arrowprops=dict(arrowstyle="->", color="#E67E22", lw=1.5),
            )

    # Control y-axis limits to prevent infinite spikes from squashing the curve and test points
    finite_ys = ys[np.isfinite(ys)]
    if len(finite_ys) > 0:
        focus_pts = [0.0]
        if lim_finite and lim_val is not None:
            focus_pts.append(lim_val)
        if y_l is not None and np.isfinite(y_l):
            focus_pts.append(y_l)
        if y_r is not None and np.isfinite(y_r):
            focus_pts.append(y_r)

        mask_away = np.abs(xs - a_num) >= min(0.15, span * 0.08)
        away_ys = ys[mask_away & np.isfinite(ys)]
        if len(away_ys) == 0:
            away_ys = finite_ys

        p_low = float(np.percentile(away_ys, 2))
        p_high = float(np.percentile(away_ys, 98))

        y_min = min(min(focus_pts), p_low)
        y_max = max(max(focus_pts), p_high)

        if lim_finite and lim_val is not None:
            max_dev = max(8.0, span * 3.0)
            y_min = max(y_min, min(focus_pts) - 2.0, lim_val - max_dev)
            y_max = min(y_max, max(focus_pts) + 2.0, lim_val + max_dev)
        else:
            focus_min = min(focus_pts)
            focus_max = max(focus_pts)
            margin = max(4.0, (focus_max - focus_min) * 0.8)
            y_min = max(y_min, focus_min - margin, -25.0)
            y_max = min(y_max, focus_max + margin, 25.0)

        if y_max - y_min < 2.0:
            mid = (y_max + y_min) / 2.0
            y_min, y_max = mid - 1.5, mid + 1.5

        pad = (y_max - y_min) * 0.1
        ax.set_ylim(y_min - pad, y_max + pad)

    ax.set_xlabel(var_name)
    ax.set_ylabel("y")
    l_str = f"{lim_val:.4f}" if (lim_finite and lim_val is not None) else str(lim_sym)
    ax.set_title(f"Limit as {var_name} -> {a_disp}  |  L = {l_str} (delta = {delta:.2f})")
    ax.grid(True, color=GRID, lw=0.5)
    ax.legend(loc="best", fontsize=9)
    fig.tight_layout()
    return fig, ax


def plot_substitution(expr) -> tuple:
    """Plot f and F (if needed) for substitution (placeholder)."""
    return _stub_figure("Integration by Substitution")


def plot_volume(
    expr,
    a: float,
    b: float,
    method: str = "disk",
    inner_expr=None,
) -> tuple:
    """Plot cross-section and revolution volume using Disk/Washer method."""
    from matplotlib.patches import Ellipse

    is_washer = (method or "disk").lower() == "washer" and inner_expr is not None
    var = _get_plot_var(expr, inner_expr)
    var_name = var.name

    f = sp.lambdify(var, expr, modules=["numpy"])
    f_in = None
    if is_washer:
        f_in = sp.lambdify(var, inner_expr, modules=["numpy"])

    x_start = min(a, b)
    x_end = max(a, b)
    span = max(x_end - x_start, 1.0)
    x_min = x_start - 0.2 * span
    x_max = x_end + 0.2 * span

    xs_solid = np.linspace(x_start, x_end, 300)
    xs_ext = np.linspace(x_min, x_max, 400)

    ys_inner = np.zeros_like(xs_solid)
    with np.errstate(all="ignore"):
        ys_solid = _as_curve(f(xs_solid), xs_solid)
        ys_ext = _as_curve(f(xs_ext), xs_ext)
        if is_washer and f_in is not None:
            ys_inner = _as_curve(f_in(xs_solid), xs_solid)

    fig, ax = _create_figure()

    if is_washer:
        # Outer and inner boundary curves
        ax.plot(xs_solid, ys_solid, color=CURVE, lw=2.2, label=f"Outer Radius R({var_name})")
        ax.plot(xs_solid, -ys_solid, color=CURVE, lw=1.8, linestyle="--", label=f"Reflection -R({var_name})")
        ax.plot(xs_solid, ys_inner, color="#2563EB", lw=2.0, label=f"Inner Radius r({var_name})")
        ax.plot(xs_solid, -ys_inner, color="#2563EB", lw=1.6, linestyle=":", label=f"Reflection -r({var_name})")

        # Shade washer solid region
        ax.fill_between(xs_solid, ys_solid, ys_inner, where=(ys_solid >= ys_inner), color=CURVE, alpha=0.3, label="Solid Washer")
        ax.fill_between(xs_solid, -ys_inner, -ys_solid, where=(ys_solid >= ys_inner), color=CURVE, alpha=0.3)

        # Draw representative washer cross-section slice
        n_slices = 5
        sample_xs = np.linspace(x_start + 0.1 * span, x_end - 0.1 * span, n_slices)
        for sx in sample_xs:
            with np.errstate(all="ignore"):
                sy_out = float(f(sx))
                sy_in = float(f_in(sx)) if f_in is not None else 0.0
            if np.isfinite(sy_out) and abs(sy_out) > 1e-4:
                width = 0.08 * span
                outer_el = Ellipse((sx, 0), width, 2 * abs(sy_out), edgecolor="#D97706", facecolor="#FDE68A", alpha=0.35, lw=1.2)
                ax.add_patch(outer_el)
                if np.isfinite(sy_in) and abs(sy_in) > 1e-4:
                    inner_el = Ellipse((sx, 0), width, 2 * abs(sy_in), edgecolor="#2563EB", facecolor="white", alpha=0.9, lw=1.0)
                    ax.add_patch(inner_el)
    else:
        # Upper curve and lower reflected curve around axis (Disk)
        ax.plot(xs_solid, ys_solid, color=CURVE, lw=2.2, label=f"Radius R({var_name})")
        ax.plot(xs_solid, -ys_solid, color=CURVE, lw=1.8, linestyle="--", label=f"Reflection -R({var_name})")

        # Shade solid of revolution region
        ax.fill_between(xs_solid, ys_solid, -ys_solid, color=CURVE, alpha=0.25, label="Solid of Revolution")

        # Draw representative disk cross-section slices
        n_slices = 5
        sample_xs = np.linspace(x_start + 0.1 * span, x_end - 0.1 * span, n_slices)
        for sx in sample_xs:
            with np.errstate(all="ignore"):
                sy = float(f(sx))
            if np.isfinite(sy) and abs(sy) > 1e-4:
                ax.plot([sx, sx], [-sy, sy], color="#D97706", lw=2, alpha=0.8)
                width = 0.08 * span
                height = 2 * abs(sy)
                ellipse = Ellipse((sx, 0), width, height, edgecolor="#D97706", facecolor="#FDE68A", alpha=0.35, lw=1.2)
                ax.add_patch(ellipse)

    # Axis of revolution
    ax.axhline(0, color="#DC2626", lw=1.2, linestyle="-.", label="Axis of Revolution (y = 0)")
    ax.axvline(a, color="#9ca3af", lw=1, linestyle=":")
    ax.axvline(b, color="#9ca3af", lw=1, linestyle=":")

    ax.set_xlabel(var_name)
    ax.set_ylabel("y")
    method_title = "Washer Method" if is_washer else "Disk Method"
    ax.set_title(f"Volume of Solid of Revolution ({method_title} on [{a}, {b}])")
    ax.grid(True, color=GRID, lw=0.5)

    if is_washer:
        all_ys = np.concatenate([ys_solid[np.isfinite(ys_solid)], ys_inner[np.isfinite(ys_inner)]])
    else:
        all_ys = ys_solid[np.isfinite(ys_solid)]

    if len(all_ys) > 0:
        max_r = float(np.max(np.abs(all_ys))) * 1.35
        ax.set_ylim(-max_r, max_r)

    ax.legend(loc="upper right", fontsize=8.5, framealpha=0.9)
    fig.tight_layout()
    return fig, ax


def plot_area_between(f_expr, g_expr, a: float, b: float) -> tuple:
    """Plot two curves f(x) and g(x) and shade the enclosed area between them on [a, b]."""
    MODULE_MAP = [{"real_root": lambda b, n: np.sign(b) * (np.abs(b) ** (1.0 / n))}, "numpy"]
    var = _get_plot_var(f_expr, g_expr)
    var_name = var.name
    f = sp.lambdify(var, f_expr, modules=MODULE_MAP)
    g = sp.lambdify(var, g_expr, modules=MODULE_MAP)

    x_start = min(a, b)
    x_end = max(a, b)
    span = max(x_end - x_start, 1.0)
    x_min = x_start - 0.25 * span
    x_max = x_end + 0.25 * span

    xs_full = np.linspace(x_min, x_max, 400)
    xs_area = np.linspace(x_start, x_end, 300)

    with np.errstate(all="ignore"):
        ys_f_full = _as_curve(f(xs_full), xs_full)
        ys_g_full = _as_curve(g(xs_full), xs_full)
        ys_f_area = _as_curve(f(xs_area), xs_area)
        ys_g_area = _as_curve(g(xs_area), xs_area)

    fig, ax = _create_figure()
    # Solid line for both functions (no dashed lines)
    ax.plot(xs_full, ys_f_full, color=CURVE, lw=2.2, linestyle="-", label=f"y = f({var_name})")
    ax.plot(xs_full, ys_g_full, color="#2563EB", lw=2.2, linestyle="-", label=f"y = g({var_name})")

    # Shade area between f and g
    ax.fill_between(
        xs_area,
        ys_f_area,
        ys_g_area,
        where=(ys_f_area >= ys_g_area),
        interpolate=True,
        color=CURVE,
        alpha=0.35,
        label="Area (f >= g)",
    )
    ax.fill_between(
        xs_area,
        ys_f_area,
        ys_g_area,
        where=(ys_f_area < ys_g_area),
        interpolate=True,
        color="#DC2626",
        alpha=0.25,
        label="Area (g > f)",
    )

    ax.axvline(a, color="#9ca3af", linestyle=":", lw=1.2, label=f"{var_name} = {a}")
    ax.axvline(b, color="#9ca3af", linestyle=":", lw=1.2, label=f"{var_name} = {b}")
    ax.axhline(0, color="#9ca3af", lw=0.8, linestyle=":")

    ax.set_xlabel(var_name)
    ax.set_ylabel("y")
    ax.set_title(f"Area Between Curves on [{a}, {b}]")
    ax.grid(True, color=GRID, lw=0.5)

    finite_ys = np.concatenate([ys_f_area[np.isfinite(ys_f_area)], ys_g_area[np.isfinite(ys_g_area)]])
    if len(finite_ys) > 0:
        ymin = float(np.percentile(finite_ys, 1))
        ymax = float(np.percentile(finite_ys, 99))
        if ymin == ymax:
            ymin -= 1.0
            ymax += 1.0
        pad = max(0.4, 0.15 * (ymax - ymin))
        ax.set_ylim(ymin - pad, ymax + pad)

    ax.legend(loc="upper right", fontsize=8.5, framealpha=0.9)
    fig.tight_layout()
    return fig, ax


def plot_area_between_plotly(
    f_expr,
    g_expr,
    a: float,
    b: float,
    crossings: list[float] | None = None,
):
    """Create an interactive Plotly graph for area between curves on [a, b] with intersection markers."""
    _require_plotly()

    MODULE_MAP = [{"real_root": lambda base, n: np.sign(base) * (np.abs(base) ** (1.0 / n))}, "numpy"]
    var = _get_plot_var(f_expr, g_expr)
    var_name = var.name
    f = sp.lambdify(var, f_expr, modules=MODULE_MAP)
    g = sp.lambdify(var, g_expr, modules=MODULE_MAP)

    x_start = min(a, b)
    x_end = max(a, b)
    span = max(x_end - x_start, 1.0)
    x_min = x_start - 0.25 * span
    x_max = x_end + 0.25 * span

    xs_full = np.linspace(x_min, x_max, 400)
    with np.errstate(all="ignore"):
        ys_f_full = _as_curve(f(xs_full), xs_full)
        ys_g_full = _as_curve(g(xs_full), xs_full)

    fig = go.Figure()

    # Subdivide interval by intersection points to correctly shade each region
    cuts = [x_start]
    if crossings:
        for c in crossings:
            if x_start < c < x_end:
                cuts.append(c)
    cuts.append(x_end)
    cuts = sorted(set(cuts))

    for i in range(len(cuts) - 1):
        c1, c2 = cuts[i], cuts[i + 1]
        xs_sub = np.linspace(c1, c2, 100)
        with np.errstate(all="ignore"):
            yf_sub = _as_curve(f(xs_sub), xs_sub)
            yg_sub = _as_curve(g(xs_sub), xs_sub)
        y_low = np.minimum(yf_sub, yg_sub)
        y_high = np.maximum(yf_sub, yg_sub)
        mid_x = (c1 + c2) / 2.0
        try:
            f_is_top = float(f(mid_x)) >= float(g(mid_x))
        except Exception:
            f_is_top = True

        color = "rgba(225, 29, 72, 0.28)" if f_is_top else "rgba(37, 99, 235, 0.28)"
        label_area = f"พื้นที่ [{c1:g}, {c2:g}] (f ≥ g)" if f_is_top else f"พื้นที่ [{c1:g}, {c2:g}] (g ≥ f)"

        fig.add_trace(go.Scatter(
            x=xs_sub,
            y=y_low,
            mode="lines",
            line=dict(width=0),
            showlegend=False,
            hoverinfo="skip",
        ))
        fig.add_trace(go.Scatter(
            x=xs_sub,
            y=y_high,
            mode="lines",
            line=dict(width=0),
            fill="tonexty",
            fillcolor=color,
            name=label_area,
            hovertemplate=f"{label_area}<br>{var_name}: %{{x:.3f}}<extra></extra>",
        ))

    # Main curves f(x) and g(x) are both solid lines (no dashed lines)
    fig.add_trace(go.Scatter(
        x=xs_full,
        y=ys_f_full,
        mode="lines",
        name=f"y = f({var_name})",
        line=dict(color=CURVE, width=2.8, dash="solid"),
        hovertemplate=f"f(%{{x:.3f}}) = %{{y:.3f}}<extra></extra>",
    ))
    fig.add_trace(go.Scatter(
        x=xs_full,
        y=ys_g_full,
        mode="lines",
        name=f"y = g({var_name})",
        line=dict(color="#2563EB", width=2.8, dash="solid"),
        hovertemplate=f"g(%{{x:.3f}}) = %{{y:.3f}}<extra></extra>",
    ))

    # Intersection markers of the curves
    if crossings:
        pts_x = [c for c in crossings if (x_min - 0.1 * span) <= c <= (x_max + 0.1 * span)]
        if pts_x:
            with np.errstate(all="ignore"):
                pts_y = [_as_curve(f(c), np.array([c]))[0] for c in pts_x]
            fig.add_trace(go.Scatter(
                x=pts_x,
                y=pts_y,
                mode="markers",
                marker=dict(symbol="circle", color="#F59E0B", size=9, line=dict(color="#18181B", width=1.5)),
                name="จุดตัดเส้นโค้ง",
                hovertemplate=f"จุดตัด: ({var_name}=%{{x:.4g}}, y=%{{y:.4g}})<extra></extra>",
            ))

    # Vertical boundary lines x = a and x = b
    fig.add_vline(
        x=a,
        line=dict(color="#64748B", width=1.5, dash="solid"),
        annotation_text=f"{var_name} = {a:g}",
        annotation_position="top left",
    )
    fig.add_vline(
        x=b,
        line=dict(color="#64748B", width=1.5, dash="solid"),
        annotation_text=f"{var_name} = {b:g}",
        annotation_position="top right",
    )

    # Bound initial y-axis range reasonably within [a, b]
    xs_int = np.linspace(x_start, x_end, 200)
    with np.errstate(all="ignore"):
        ys_int = np.concatenate([_as_curve(f(xs_int), xs_int), _as_curve(g(xs_int), xs_int)])
    finite_ys = ys_int[np.isfinite(ys_int)]
    if len(finite_ys) > 0:
        y_low = float(np.percentile(finite_ys, 1))
        y_high = float(np.percentile(finite_ys, 99))
        if y_low == y_high:
            y_low -= 1.0
            y_high += 1.0
        pad = max(0.4, 0.15 * (y_high - y_low))
        fig.update_yaxes(range=[y_low - pad, y_high + pad])

    return _apply_default_layout(
        fig,
        title=f"พื้นที่ระหว่างเส้นโค้งบนช่วง [{a:g}, {b:g}]",
        xaxis_title=var_name,
        yaxis_title="y",
        margin=dict(l=40, r=20, t=56, b=110),
        legend=dict(
            orientation="h",
            yanchor="top",
            y=-0.22,
            xanchor="center",
            x=0.5,
        ),
    )


def plot_improper(expr, a: float | int | str | sp.Expr = 0.0, b: float | int | str | sp.Expr | None = None) -> tuple:
    """Plot curve and area under the curve for improper integrals (finite, semi-infinite, doubly-infinite)."""
    var = _get_plot_var(expr)
    var_name = var.name
    f = _lambdify_real(var, expr)

    s_a = str(a).lower().replace(" ", "")
    is_inf_lower = (s_a in ("-inf", "-oo", "-infinity") or a == -sp.oo)

    s_b = str(b).lower().replace(" ", "") if b is not None else "inf"
    is_inf_upper = (b is None or s_b in ("inf", "+inf", "oo", "+oo", "infinity") or b == sp.oo)

    if is_inf_lower and is_inf_upper:
        x_start, x_end = -8.0, 8.0
        t_l, t_r = -5.0, 5.0
        shade_start, shade_end = t_l, t_r
        shade_label = "Area over (-∞, ∞)"
    elif is_inf_lower:
        b_num = float(sp.sympify(b).evalf()) if b is not None else 0.0
        x_start, x_end = b_num - 8.0, b_num + 1.0
        t_l = b_num - 5.0
        shade_start, shade_end = t_l, b_num
        shade_label = f"Area over (-∞, {b_num:g}]"
    elif is_inf_upper:
        a_num = float(sp.sympify(a).evalf()) if a is not None else 0.0
        x_start, x_end = a_num - 1.0, a_num + 8.0
        t_r = a_num + 5.0
        shade_start, shade_end = a_num, t_r
        shade_label = f"Area over [{a_num:g}, ∞)"
    else:
        a_num = float(sp.sympify(a).evalf())
        b_num = float(sp.sympify(b).evalf())
        x_start = min(a_num, b_num) - 1.0
        x_end = max(a_num, b_num) + 1.0
        shade_start, shade_end = min(a_num, b_num), max(a_num, b_num)
        shade_label = f"Area over [{a_num:g}, {b_num:g}]"

    xs = np.linspace(x_start, x_end, 500)
    xs = xs[np.abs(xs) > 1e-4]

    with np.errstate(all="ignore"):
        ys = _as_curve(f(xs), xs)

    fig, ax = _create_figure()
    ax.plot(xs, ys, color=CURVE, lw=2.2, label=f"y = f({var_name})")

    xs_shade = np.linspace(shade_start, shade_end, 300)
    xs_shade = xs_shade[np.abs(xs_shade) > 1e-4]
    with np.errstate(all="ignore"):
        ys_shade = _as_curve(f(xs_shade), xs_shade)

    ax.fill_between(
        xs_shade,
        ys_shade,
        0,
        color=CURVE,
        alpha=0.35,
        label=shade_label,
    )

    if not is_inf_lower and not is_inf_upper:
        ax.axvline(shade_start, color="#9ca3af", lw=1.2, linestyle="--", label=f"a = {shade_start:g}")
        ax.axvline(shade_end, color="#DC2626", lw=1.2, linestyle="--", label=f"b = {shade_end:g}")
    elif is_inf_upper and not is_inf_lower:
        ax.axvline(shade_start, color="#9ca3af", lw=1.2, linestyle="--", label=f"a = {shade_start:g}")
    elif is_inf_lower and not is_inf_upper:
        ax.axvline(shade_end, color="#DC2626", lw=1.2, linestyle="--", label=f"b = {shade_end:g}")

    ax.axhline(0, color="#9ca3af", lw=0.8, linestyle=":")
    ax.set_xlabel(var_name)
    ax.set_ylabel("y")
    ax.set_title(f"Improper Integral Visualization ({shade_label})")
    ax.grid(True, color=GRID, lw=0.5)

    finite_ys = ys_shade[np.isfinite(ys_shade)]
    if len(finite_ys) > 0:
        ymin, ymax, was_clipped = _improper_y_bounds(finite_ys)
        if ymin < ymax:
            ax.set_ylim(ymin, ymax)
        if was_clipped:
            ax.text(
                0.02, 0.95,
                "Note: y-axis range adjusted for visualization",
                transform=ax.transAxes, fontsize=8, color="#64748B",
                bbox=dict(boxstyle="round,pad=0.2", facecolor="#F8FAFC", edgecolor="#CBD5E1", alpha=0.8),
            )

    ax.legend(loc="upper right", fontsize=8.5, framealpha=0.9)
    fig.tight_layout()
    return fig, ax


def plot_riemann_plotly(
    expr: sp.Expr,
    a: float,
    b: float,
    n: int,
    method: str = "left",
    exact: float | None = None,
):
    """Create an interactive Plotly graph for Riemann sums with zoom/pan and rectangle bars."""
    _require_plotly()

    var = _get_plot_var(expr)
    var_name = var.name
    f = sp.lambdify(var, expr, modules=["numpy"])
    dx = (b - a) / n
    pad = (b - a) * 0.05

    xs_smooth = np.linspace(a - pad, b + pad, 400)
    with np.errstate(all="ignore"):
        ys_smooth = _as_curve(f(xs_smooth), xs_smooth)

    if method == "left":
        xs_rect = np.array([a + i * dx for i in range(n)])
    elif method == "right":
        xs_rect = np.array([a + (i + 1) * dx for i in range(n)])
    else:
        xs_rect = np.array([a + (i + 0.5) * dx for i in range(n)])

    with np.errstate(all="ignore"):
        ys_rect = _as_curve(f(xs_rect), xs_rect)

    fig = go.Figure()

    # Draw Riemann rectangle bars
    for i in range(n):
        x0 = a + i * dx
        x1 = x0 + dx
        h = float(ys_rect[i])
        y0 = 0.0
        y1 = h
        fig.add_shape(
            type="rect",
            x0=x0,
            y0=min(y0, y1),
            x1=x1,
            y1=max(y0, y1),
            line=dict(color="#BE123C", width=1.2),
            fillcolor="rgba(225, 29, 72, 0.25)",
        )

    # Representative sample points f(x*) on top of bars
    fig.add_trace(go.Scatter(
        x=xs_rect,
        y=ys_rect,
        mode="markers",
        marker=dict(color="#BE123C", size=6),
        name="จุดตัวแทน f(x*)",
        hovertemplate=f"จุดตัวแทน: ({var_name}=%{{x:.4f}}, y=%{{y:.4f}})<extra></extra>",
    ))

    # Curve f(var)
    fig.add_trace(go.Scatter(
        x=xs_smooth,
        y=ys_smooth,
        mode="lines",
        line=dict(color=CURVE, width=2.8),
        name=f"y = f({var_name})",
        hovertemplate=f"f(%{{x:.4f}}) = %{{y:.4f}}<extra></extra>",
    ))

    # Shade area under actual curve for comparison
    xs_area = np.linspace(a, b, 200)
    with np.errstate(all="ignore"):
        ys_area = _as_curve(f(xs_area), xs_area)
    fig.add_trace(go.Scatter(
        x=xs_area,
        y=ys_area,
        mode="lines",
        line=dict(width=0),
        fill="tozeroy",
        fillcolor="rgba(59, 130, 246, 0.12)",
        name="พื้นที่จริงใต้กราฟ",
        hoverinfo="skip",
    ))

    method_label = {"left": "ซ้าย (Left)", "right": "ขวา (Right)", "midpoint": "กึ่งกลาง (Midpoint)"}.get(method, method)
    title_str = f"ผลบวกรีมันน์ ({method_label}, n={n}, Δ{var_name}={dx:.4f})"
    if exact is not None:
        title_str += f" | ค่าจริง = {exact:.4f}"

    return _apply_default_layout(
        fig,
        title=f"{title_str} (Interactive)",
        xaxis_title=var_name,
        yaxis_title="y",
    )


def plot_tangent_plotly(
    expr: sp.Expr,
    a: float,
    span: float = 3.0,
    slope: float | None = None,
    status: str = "finite",
):
    """Create an interactive Plotly graph for tangent lines with point of tangency and tangent line."""
    _require_plotly()

    var = _get_plot_var(expr)
    var_name = var.name
    f = sp.lambdify(var, expr, modules=["numpy"])

    try:
        a_num = float(a)
        if not np.isfinite(a_num):
            raise ValueError(f"จุด a ต้องเป็นจำนวนจริงจำกัด (ได้รับ {a})")
    except Exception as e:
        raise ValueError(f"ไม่สามารถแปลงจุดสัมผัส '{a}' เป็นค่าจำนวนจริงได้: {e}") from e

    fa_sym = expr.subs(var, a_num)
    try:
        fa_eval = complex(fa_sym.evalf())
        if abs(fa_eval.imag) > 1e-9 or not np.isfinite(fa_eval.real):
            raise ValueError(f"ค่า f({a_num}) ไม่อยู่ในโดเมนจำนวนจริง ({fa_sym})")
        fa = float(fa_eval.real)
    except Exception as e:
        raise ValueError(f"ไม่สามารถคำนวณพิกัด f({a_num}) ที่จุดสัมผัสได้: {e}") from e

    if slope is None and status == "finite":
        df = sp.diff(expr, var)
        slope_sym = df.subs(var, a_num)
        try:
            slope_eval = complex(slope_sym.evalf())
            if abs(slope_eval.imag) > 1e-9 or not np.isfinite(slope_eval.real):
                raise ValueError(f"ความชันที่จุด {var_name} = {a_num} ไม่อยู่ในโดเมนจำนวนจริงจำกัด")
            slope = float(slope_eval.real)
        except Exception as e:
            raise ValueError(f"ไม่สามารถคำนวณความชันที่จุด {var_name} = {a_num} ได้: {e}") from e

    x_min = a_num - span
    x_max = a_num + span
    xs = np.linspace(x_min, x_max, 400)

    with np.errstate(all="ignore"):
        ys = _as_curve(f(xs), xs)
        ys = np.where(np.abs(ys) > 1e4, np.nan, ys)

    fig = go.Figure()

    # Curve f(var)
    fig.add_trace(go.Scatter(
        x=xs,
        y=ys,
        mode="lines",
        line=dict(color=CURVE, width=2.8),
        name=f"y = f({var_name})",
        hovertemplate=f"f(%{{x:.4f}}) = %{{y:.4f}}<extra></extra>",
    ))

    # Tangent line
    if status == "vertical":
        fig.add_vline(
            x=a_num,
            line=dict(color="#D96B27", width=2.2, dash="dash"),
            annotation_text=f"เส้นสัมผัสแนวดิ่ง {var_name}={a_num:.2f}",
        )
        title_str = f"เส้นสัมผัสแนวดิ่งที่ {var_name} = {a_num:.2f} (ความชัน m = ∞)"
    elif status == "non_differentiable":
        title_str = f"หาอนุพันธ์ไม่ได้ที่ {var_name} = {a_num:.2f} (จุดหักมุม)"
    elif status == "finite" and slope is not None:
        ys_tangent = slope * (xs - a_num) + fa
        fig.add_trace(go.Scatter(
            x=xs,
            y=ys_tangent,
            mode="lines",
            line=dict(color="#D96B27", width=2.2, dash="dash"),
            name=f"เส้นสัมผัส (m={slope:.2f})",
            hovertemplate=f"เส้นสัมผัส: y = %{{y:.4f}}<extra></extra>",
        ))
        title_str = f"เส้นสัมผัสที่ {var_name} = {a_num:.2f} (ความชัน m = {slope:.4f})"
    else:
        title_str = f"จุดบนเส้นโค้งที่ {var_name} = {a_num:.2f}"

    # Tangency point (a, f(a))
    if np.isfinite(fa):
        fig.add_trace(go.Scatter(
            x=[a_num],
            y=[fa],
            mode="markers",
            marker=dict(color="#1E3A8A", size=10, line=dict(color="white", width=2)),
            name=f"จุดสัมผัส ({a_num:.2f}, {fa:.2f})",
            hovertemplate=f"จุดสัมผัส: ({var_name}={a_num:.2f}, y={fa:.2f})<extra></extra>",
        ))

    return _apply_default_layout(
        fig,
        title=f"{title_str} (Interactive)",
        xaxis_title=var_name,
        yaxis_title="y",
    )


def plot_limit_plotly(
    expr: sp.Expr,
    a: float | int | str | sp.Expr,
    delta: float = 0.5,
    span: float = 2.0,
):
    """Create an interactive Plotly graph for limits with approaching points and target value L."""
    _require_plotly()

    var = _get_plot_var(expr)
    var_name = var.name

    s_a = str(a).lower().replace(" ", "")
    is_inf = s_a in ("inf", "+inf", "-inf", "oo", "+oo", "-oo", "infinity", "-infinity") or a in (sp.oo, -sp.oo)
    is_pos_inf = s_a in ("inf", "+inf", "oo", "+oo", "infinity") or a == sp.oo

    fig = go.Figure()

    if is_inf:
        f = sp.lambdify(var, expr, modules=["numpy"])
        target_a = sp.oo if is_pos_inf else -sp.oo
        try:
            lim_sym = sp.limit(expr, var, target_a)
            lim_val = float(lim_sym.evalf()) if getattr(lim_sym, "is_finite", False) else None
        except Exception:
            lim_sym = None
            lim_val = None

        if is_pos_inf:
            xs = np.linspace(0.1, 50.0, 500)
        else:
            xs = np.linspace(-50.0, -0.1, 500)

        with np.errstate(all="ignore"):
            ys = _as_curve(f(xs), xs)
            ys = np.where(np.abs(ys) > 1e4, np.nan, ys)

        fig.add_trace(go.Scatter(
            x=xs,
            y=ys,
            mode="lines",
            line=dict(color=CURVE, width=2.8),
            name=f"y = f({var_name})",
            hovertemplate=f"f(%{{x:.3f}}) = %{{y:.3f}}<extra></extra>",
        ))

        title_dir = "+∞" if is_pos_inf else "-∞"
        if lim_val is not None and np.isfinite(lim_val):
            fig.add_hline(
                y=lim_val,
                line=dict(color="#E74C3C", width=2, dash="dash"),
                annotation_text=f"เส้นกำกับแนวนอน y = {lim_val:.4f}",
            )

        l_str = f"{lim_val:.4f}" if lim_val is not None else str(lim_sym)
        return _apply_default_layout(
            fig,
            title=f"พฤติกรรมกราฟเมื่อ {var_name} เข้าสู่อนันต์ ({var_name} -> {title_dir}) | L = {l_str} (Interactive)",
            xaxis_title=var_name,
            yaxis_title="y",
        )

    # Finite point
    try:
        if isinstance(a, (int, float)):
            a_num = float(a)
            a_disp = f"{a_num:.2f}"
            a_target = sp.Rational(str(a))
        else:
            from utils.limit_solver import _parse_target_a
            a_target = _parse_target_a(a)
            a_num = float(a_target.evalf())
            a_disp = str(a_target)
        if not np.isfinite(a_num):
            raise ValueError(f"จุดเข้าใกล้ a ต้องเป็นจำนวนจริงจำกัด (ได้รับ {a})")
    except Exception as e:
        raise ValueError(f"ไม่สามารถแปลงจุดเข้าใกล้ '{a}' เป็นค่าจำนวนจริงได้: {e}") from e

    f = sp.lambdify(var, expr, modules=["numpy"])
    try:
        lim_sym = sp.limit(expr, var, a_target)
        lim_val = float(lim_sym.evalf()) if getattr(lim_sym, "is_finite", False) else None
        lim_finite = lim_val is not None and np.isfinite(lim_val)
    except Exception:
        lim_sym = None
        lim_val = None
        lim_finite = False

    x_min = a_num - span
    x_max = a_num + span
    xs_left = np.linspace(x_min, a_num - 1e-4, 200)
    xs_right = np.linspace(a_num + 1e-4, x_max, 200)
    xs = np.concatenate([xs_left, xs_right])

    with np.errstate(all="ignore"):
        ys = _as_curve(f(xs), xs)
        ys = np.where(np.abs(ys) > 1e4, np.nan, ys)

    fig.add_trace(go.Scatter(
        x=xs,
        y=ys,
        mode="lines",
        line=dict(color=CURVE, width=2.8),
        name=f"y = f({var_name})",
        hovertemplate=f"f(%{{x:.3f}}) = %{{y:.3f}}<extra></extra>",
    ))

    # Vertical line at var = a
    fig.add_vline(
        x=a_num,
        line=dict(color="#9CA3AF", width=1.5, dash="dash"),
        annotation_text=f"{var_name} = {a_disp}",
    )

    # Target point L
    if lim_finite and lim_val is not None:
        fig.add_trace(go.Scatter(
            x=[a_num],
            y=[lim_val],
            mode="markers",
            marker=dict(color="white", size=9, line=dict(color="#C0392B", width=2.5)),
            name=f"เป้าหมาย L = {lim_val:.4f}",
            hovertemplate=f"เป้าหมาย L: ({var_name}={a_disp}, y={lim_val:.4f})<extra></extra>",
        ))

    # Approaching points: left x_l and right x_r
    x_l = a_num - delta
    x_r = a_num + delta
    with np.errstate(all="ignore"):
        try:
            y_l = float(f(x_l))
            if np.isfinite(y_l):
                fig.add_trace(go.Scatter(
                    x=[x_l],
                    y=[y_l],
                    mode="markers",
                    marker=dict(color="#2563EB", size=8),
                    name=f"ซ้าย x = a - d ({x_l:.3f})",
                    hovertemplate=f"ซ้าย: ({var_name}={x_l:.3f}, y={y_l:.4f})<extra></extra>",
                ))
        except Exception:
            pass

        try:
            y_r = float(f(x_r))
            if np.isfinite(y_r):
                fig.add_trace(go.Scatter(
                    x=[x_r],
                    y=[y_r],
                    mode="markers",
                    marker=dict(color="#059669", size=8),
                    name=f"ขวา x = a + d ({x_r:.3f})",
                    hovertemplate=f"ขวา: ({var_name}={x_r:.3f}, y={y_r:.4f})<extra></extra>",
                ))
        except Exception:
            pass

    return _apply_default_layout(
        fig,
        title=f"การเข้าใกล้ลิมิตเมื่อ {var_name} -> {a_disp} (Interactive)",
        xaxis_title=var_name,
        yaxis_title="y",
    )


def plot_volume_plotly(
    expr,
    a: float,
    b: float,
    method: str = "disk",
    inner_expr=None,
):
    """Create an interactive Plotly graph for solids of revolution with cross-sections and 360-degree rotation."""
    _require_plotly()

    is_washer = (method or "disk").lower() == "washer" and inner_expr is not None
    var = _get_plot_var(expr, inner_expr)
    var_name = var.name

    f = sp.lambdify(var, expr, modules=["numpy"])
    f_in = None
    if is_washer:
        f_in = sp.lambdify(var, inner_expr, modules=["numpy"])

    x_start = min(a, b)
    x_end = max(a, b)
    span = max(x_end - x_start, 1.0)
    x_min = x_start - 0.2 * span
    x_max = x_end + 0.2 * span

    xs_solid = np.linspace(x_start, x_end, 300)
    xs_ext = np.linspace(x_min, x_max, 400)

    with np.errstate(all="ignore"):
        ys_solid = _as_curve(f(xs_solid), xs_solid)
        ys_ext = _as_curve(f(xs_ext), xs_ext)
        if is_washer and f_in is not None:
            ys_inner = _as_curve(f_in(xs_solid), xs_solid)
        else:
            ys_inner = np.zeros_like(xs_solid)

    fig = go.Figure()

    if is_washer:
        # Shade upper solid region
        fig.add_trace(go.Scatter(
            x=xs_solid,
            y=ys_inner,
            mode="lines",
            line=dict(width=0),
            showlegend=False,
            hoverinfo="skip",
        ))
        fig.add_trace(go.Scatter(
            x=xs_solid,
            y=ys_solid,
            mode="lines",
            line=dict(width=0),
            fill="tonexty",
            fillcolor="rgba(225, 29, 72, 0.28)",
            name="พื้นที่หน้าตัดทรงตัน (R ≥ r)",
            hovertemplate=f"เนื้อทรงตัน<br>{var_name}: %{{x:.3f}}<extra></extra>",
        ))

        # Shade lower reflection region (-R to -r)
        fig.add_trace(go.Scatter(
            x=xs_solid,
            y=-ys_solid,
            mode="lines",
            line=dict(width=0),
            showlegend=False,
            hoverinfo="skip",
        ))
        fig.add_trace(go.Scatter(
            x=xs_solid,
            y=-ys_inner,
            mode="lines",
            line=dict(width=0),
            fill="tonexty",
            fillcolor="rgba(225, 29, 72, 0.28)",
            showlegend=False,
            hoverinfo="skip",
        ))

        # Outer boundary R and inner boundary r
        fig.add_trace(go.Scatter(
            x=xs_solid,
            y=ys_solid,
            mode="lines",
            line=dict(color=CURVE, width=2.8),
            name=f"รัศมีนอก R({var_name})",
            hovertemplate=f"R(%{{x:.3f}}) = %{{y:.3f}}<extra></extra>",
        ))
        fig.add_trace(go.Scatter(
            x=xs_solid,
            y=-ys_solid,
            mode="lines",
            line=dict(color=CURVE, width=1.8, dash="dash"),
            name=f"ภาพสะท้อน -R({var_name})",
            hoverinfo="skip",
        ))
        fig.add_trace(go.Scatter(
            x=xs_solid,
            y=ys_inner,
            mode="lines",
            line=dict(color="#2563EB", width=2.4),
            name=f"รัศมีใน r({var_name})",
            hovertemplate=f"r(%{{x:.3f}}) = %{{y:.3f}}<extra></extra>",
        ))
        fig.add_trace(go.Scatter(
            x=xs_solid,
            y=-ys_inner,
            mode="lines",
            line=dict(color="#2563EB", width=1.6, dash="dash"),
            name=f"ภาพสะท้อน -r({var_name})",
            hoverinfo="skip",
        ))
    else:
        # Disk method
        fig.add_trace(go.Scatter(
            x=xs_solid,
            y=np.zeros_like(xs_solid),
            mode="lines",
            line=dict(width=0),
            showlegend=False,
            hoverinfo="skip",
        ))
        fig.add_trace(go.Scatter(
            x=xs_solid,
            y=ys_solid,
            mode="lines",
            line=dict(width=0),
            fill="tonexty",
            fillcolor="rgba(225, 29, 72, 0.28)",
            name="พื้นที่หน้าตัดทรงตัน",
            hovertemplate=f"หน้าตัดทรงตัน<br>{var_name}: %{{x:.3f}}<extra></extra>",
        ))
        fig.add_trace(go.Scatter(
            x=xs_solid,
            y=-ys_solid,
            mode="lines",
            line=dict(width=0),
            fill="tozeroy",
            fillcolor="rgba(225, 29, 72, 0.28)",
            showlegend=False,
            hoverinfo="skip",
        ))

        fig.add_trace(go.Scatter(
            x=xs_solid,
            y=ys_solid,
            mode="lines",
            line=dict(color=CURVE, width=2.8),
            name=f"y = f({var_name})",
            hovertemplate=f"f(%{{x:.3f}}) = %{{y:.3f}}<extra></extra>",
        ))
        fig.add_trace(go.Scatter(
            x=xs_solid,
            y=-ys_solid,
            mode="lines",
            line=dict(color=CURVE, width=1.8, dash="dash"),
            name=f"ภาพสะท้อน -f({var_name})",
            hoverinfo="skip",
        ))

    fig.add_vline(x=a, line=dict(color="#64748B", width=1.5, dash="solid"), annotation_text=f"{var_name} = {a:g}")
    fig.add_vline(x=b, line=dict(color="#64748B", width=1.5, dash="solid"), annotation_text=f"{var_name} = {b:g}")
    fig.add_hline(y=0, line=dict(color="#475569", width=1.2, dash="dash"), annotation_text="แกนหมุน (y = 0)")

    method_label = "Washer Method" if is_washer else "Disk Method"
    return _apply_default_layout(
        fig,
        title=f"ภาพตัดขวางและการหมุนทรงตันรอบแกน ({method_label}) บนช่วง [{a:g}, {b:g}] (Interactive)",
        xaxis_title=var_name,
        yaxis_title="y",
    )


def plot_improper_plotly(
    expr,
    a: float | int | str | sp.Expr = 0.0,
    b: float | int | str | sp.Expr | None = None,
):
    """Create an interactive Plotly graph for improper integrals with shaded regions."""
    _require_plotly()

    var = _get_plot_var(expr)
    var_name = var.name
    f = _lambdify_real(var, expr)

    s_a = str(a).lower().replace(" ", "")
    is_inf_lower = (s_a in ("-inf", "-oo", "-infinity") or a == -sp.oo)

    s_b = str(b).lower().replace(" ", "") if b is not None else "inf"
    is_inf_upper = (b is None or s_b in ("inf", "+inf", "oo", "+oo", "infinity") or b == sp.oo)

    if is_inf_lower and is_inf_upper:
        x_start, x_end = -8.0, 8.0
        t_l, t_r = -5.0, 5.0
        shade_start, shade_end = t_l, t_r
        shade_label = "Area over (-∞, ∞)"
    elif is_inf_lower:
        b_num = float(sp.sympify(b).evalf()) if b is not None else 0.0
        x_start, x_end = b_num - 8.0, b_num + 1.0
        t_l = b_num - 5.0
        shade_start, shade_end = t_l, b_num
        shade_label = f"Area over (-∞, {b_num:g}]"
    elif is_inf_upper:
        a_num = float(sp.sympify(a).evalf()) if a is not None else 0.0
        x_start, x_end = a_num - 1.0, a_num + 8.0
        t_r = a_num + 5.0
        shade_start, shade_end = a_num, t_r
        shade_label = f"Area over [{a_num:g}, ∞)"
    else:
        a_num = float(sp.sympify(a).evalf())
        b_num = float(sp.sympify(b).evalf())
        x_start = min(a_num, b_num) - 1.0
        x_end = max(a_num, b_num) + 1.0
        shade_start, shade_end = min(a_num, b_num), max(a_num, b_num)
        shade_label = f"Area over [{a_num:g}, {b_num:g}]"

    xs = np.linspace(x_start, x_end, 500)
    xs = xs[np.abs(xs) > 1e-4]

    with np.errstate(all="ignore"):
        ys = _as_curve(f(xs), xs)
        ys = np.where(np.abs(ys) > 1e4, np.nan, ys)

    xs_shade = np.linspace(shade_start, shade_end, 300)
    xs_shade = xs_shade[np.abs(xs_shade) > 1e-4]
    with np.errstate(all="ignore"):
        ys_shade = _as_curve(f(xs_shade), xs_shade)
        ys_shade = np.where(np.abs(ys_shade) > 1e4, np.nan, ys_shade)

    fig = go.Figure()

    # Shade area
    fig.add_trace(go.Scatter(
        x=xs_shade,
        y=np.zeros_like(xs_shade),
        mode="lines",
        line=dict(width=0),
        showlegend=False,
        hoverinfo="skip",
    ))
    fig.add_trace(go.Scatter(
        x=xs_shade,
        y=ys_shade,
        mode="lines",
        line=dict(width=0),
        fill="tonexty",
        fillcolor="rgba(225, 29, 72, 0.28)",
        name=shade_label,
        hovertemplate=f"พื้นที่ {shade_label}<br>{var_name}: %{{x:.3f}}<extra></extra>",
    ))

    # Main curve f(var)
    fig.add_trace(go.Scatter(
        x=xs,
        y=ys,
        mode="lines",
        line=dict(color=CURVE, width=2.8),
        name=f"y = f({var_name})",
        hovertemplate=f"f(%{{x:.3f}}) = %{{y:.3f}}<extra></extra>",
    ))

    if not is_inf_lower and not is_inf_upper:
        fig.add_vline(x=shade_start, line=dict(color="#64748B", width=1.5, dash="solid"), annotation_text=f"a = {shade_start:g}")
        fig.add_vline(x=shade_end, line=dict(color="#DC2626", width=1.5, dash="solid"), annotation_text=f"b = {shade_end:g}")
    elif is_inf_upper and not is_inf_lower:
        fig.add_vline(x=shade_start, line=dict(color="#64748B", width=1.5, dash="solid"), annotation_text=f"a = {shade_start:g}")
    elif is_inf_lower and not is_inf_upper:
        fig.add_vline(x=shade_end, line=dict(color="#DC2626", width=1.5, dash="solid"), annotation_text=f"b = {shade_end:g}")

    finite_ys = ys_shade[np.isfinite(ys_shade)]
    if len(finite_ys) > 0:
        ymin, ymax, was_clipped = _improper_y_bounds(finite_ys)
        if ymin < ymax:
            fig.update_yaxes(range=[ymin, ymax])
        if was_clipped:
            fig.add_annotation(
                xref="paper",
                yref="paper",
                x=0.02,
                y=0.98,
                text="หมายเหตุ: กราฟปรับสเกลแกน y เพื่อความชัดเจนในการมองเห็น",
                showarrow=False,
                font=dict(size=10, color="#64748B"),
                bgcolor="rgba(248, 250, 252, 0.85)",
                bordercolor="#CBD5E1",
            )

    return _apply_default_layout(
        fig,
        title=f"ปริพันธ์ไม่ตรงแบบ ({shade_label})",
        xaxis_title=var_name,
        yaxis_title="y",
        margin=dict(l=40, r=20, t=56, b=95),
        legend=dict(
            orientation="h",
            yanchor="top",
            y=-0.22,
            xanchor="center",
            x=0.5,
        ),
    )


