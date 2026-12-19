"""
utils/plotter.py: Plotting functions for interactive calculus lessons.

Uses matplotlib (Agg) returning (fig, ax) for st.pyplot.
Uses Plotly for interactive figures when available.
"""

import re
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
            width="stretch",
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
    title: str | dict[str, Any],
    xaxis_title: str = "x",
    yaxis_title: str = "y",
    height: int | None = None,
    **kwargs: Any,
) -> Any:
    """Apply unified clean layout configuration to Plotly figure."""
    if isinstance(title, str):
        title_cfg: dict[str, Any] = dict(
            text=title,
            x=0.02,
            xanchor="left",
            y=1.0,
            yref="paper",
            yanchor="bottom",
            pad=dict(b=12),
            font=dict(size=14),
        )
    else:
        title_cfg = dict(title)
        title_cfg.setdefault("font", dict(size=14))

    has_multiline_title = "<br>" in str(title_cfg.get("text", ""))
    top_margin = 92 if has_multiline_title else 76

    layout_params: dict[str, Any] = {
        "title": title_cfg,
        "xaxis_title": xaxis_title,
        "yaxis_title": yaxis_title,
        "template": "plotly_white",
        "hovermode": "closest",
        "margin": dict(l=40, r=20, t=top_margin, b=110),
        "legend": dict(
            orientation="h",
            yanchor="top",
            y=-0.22,
            xanchor="center",
            x=0.5,
            font=dict(size=12),
        ),
    }
    if height is not None:
        layout_params["height"] = height
    layout_params.update(kwargs)
    fig.update_layout(**layout_params)
    return fig


def _format_point_label(target: Any) -> str:
    """Format a SymPy limit target point into clean display text."""
    text = str(target)
    text = re.sub(r"\bE\b", "e", text)
    text = re.sub(r"\bpi\b", "π", text)
    return text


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


def _eval_real_point(expr: sp.Expr, var: sp.Symbol, a_num: float, *, label: str | None = None) -> float:
    """Evaluate expr at a real scalar point using real branches for odd-denominator roots."""
    real_expr = _to_real_odd_roots(expr)
    val_sym = real_expr.subs(var, a_num)
    val_eval = complex(val_sym.evalf())
    if abs(val_eval.imag) > 1e-9 or not np.isfinite(val_eval.real):
        target_label = label or f"ค่า f({a_num})"
        raise ValueError(f"{target_label} ไม่อยู่ในโดเมนจำนวนจริง ({val_sym})")
    return float(val_eval.real)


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
    f = _lambdify_real(var, expr)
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
    f = _lambdify_real(var, expr)

    try:
        a_num = float(a)
        if not np.isfinite(a_num):
            raise ValueError(f"จุด a ต้องเป็นจำนวนจริงจำกัด (ได้รับ {a})")
    except Exception as e:
        raise ValueError(f"ไม่สามารถแปลงจุดสัมผัส '{a}' เป็นค่าจำนวนจริงได้: {e}") from e

    try:
        fa = _eval_real_point(expr, var, a_num, label=f"ค่า f({a_num})")
    except Exception as e:
        raise ValueError(f"ไม่สามารถคำนวณพิกัด f({a_num}) ที่จุดสัมผัสได้: {e}") from e

    if slope is None and status == "finite":
        df = sp.diff(expr, var)
        try:
            slope = _eval_real_point(df, var, a_num, label=f"ความชันที่จุด {var_name} = {a_num}")
        except Exception as e:
            raise ValueError(f"ไม่สามารถคำนวณความชันที่จุด {var_name} = {a_num} ได้: {e}") from e

    x_min = a_num - span
    x_max = a_num + span
    xs = np.linspace(x_min, x_max, 400)
    _, roots_float = _denominator_roots_in_window(expr, var, x_min, x_max)
    holes = _detect_holes(expr, var, x_min, x_max)

    with np.errstate(all="ignore"):
        ys = _as_curve(f(xs), xs)
        ys = np.where(np.abs(ys) >= 1e4, np.nan, ys)
    xs_curve, ys = _insert_nan_breaks(xs, ys, roots_float)

    fig, ax = _create_figure()
    ax.plot(xs_curve, ys, color=CURVE, lw=2.5, label=f"y = f({var_name})")
    for hx, hy in holes:
        ax.plot(
            [hx], [hy], marker="o", markersize=9,
            markerfacecolor="white", markeredgecolor=CURVE, markeredgewidth=2,
            linestyle="none", zorder=6, label="จุดที่ฟังก์ชันไม่นิยาม (Hole)",
        )

    if status == "vertical":
        ax.axvline(
            a_num,
            color="#D96B27",
            lw=2,
            linestyle="--",
            label=f"Vertical Tangent at {var_name}={a_num:.2f}",
        )
        title_str = f"Vertical Tangent at {var_name} = {a_num:.2f}  |  Tangent line {var_name} = {a_num:.2f}"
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
    ax.legend(loc="best", prop={"family": ["DejaVu Sans", "Noto Sans Thai"], "size": 9})
    fig.tight_layout()
    return fig, ax


def _finite_real_number(value) -> float | None:
    """Return a Python float for a finite real value, else None (rejects DNE/oscillation)."""
    if value is None:
        return None
    if isinstance(value, (int, float, np.integer, np.floating)):
        num = float(value)
        return num if np.isfinite(num) else None
    try:
        if getattr(value, "is_finite", None) is not True:
            return None
        if getattr(value, "is_real", None) is False:
            return None
        val = complex(value.evalf())
    except Exception:
        return None
    if abs(val.imag) > 1e-9 or not np.isfinite(val.real):
        return None
    return float(val.real)


def _one_sided_limit(expr: sp.Expr, var: sp.Symbol, target, direction: str):
    """Evaluate one-sided limit of the real-branch expression; None on failure."""
    try:
        return sp.limit(_to_real_odd_roots(expr), var, target, dir=direction)
    except Exception:
        return None


def _side_is_missing(value) -> bool:
    if value is None:
        return True
    try:
        if isinstance(value, sp.Basic) and value.has(sp.nan, sp.zoo):
            return True
    except Exception:
        return False
    return False


def _infer_limit_verdict(expr: sp.Expr, var: sp.Symbol, a_target) -> dict:
    """Infer the same status taxonomy as limit_solver when no verdict is passed."""
    left = _one_sided_limit(expr, var, a_target, "-")
    right = _one_sided_limit(expr, var, a_target, "+")
    lf = _finite_real_number(left)
    rf = _finite_real_number(right)
    if lf is not None and rf is not None:
        same = abs(lf - rf) <= 1e-9 * max(1.0, abs(lf), abs(rf))
        if not same:
            try:
                same = bool(sp.simplify(left - right) == 0)
            except Exception:
                same = False
        return {
            "status": "finite" if same else "dne",
            "result": lf if same else None,
            "left_limit": left,
            "right_limit": right,
        }
    if lf is not None and _side_is_missing(right):
        return {"status": "right_only", "result": lf, "left_limit": left, "right_limit": right}
    if rf is not None and _side_is_missing(left):
        return {"status": "left_only", "result": rf, "left_limit": left, "right_limit": right}
    if left in (sp.oo, -sp.oo) and right in (sp.oo, -sp.oo) and left == right:
        return {"status": "infinite", "result": None, "left_limit": left, "right_limit": right}
    if left in (sp.oo, -sp.oo) or right in (sp.oo, -sp.oo):
        return {"status": "dne", "result": None, "left_limit": left, "right_limit": right}
    if left is not None and right is not None:
        return {"status": "dne", "result": None, "left_limit": left, "right_limit": right}
    return {"status": "unsupported", "result": None, "left_limit": left, "right_limit": right}


def _normalize_limit_verdict(
    expr: sp.Expr,
    var: sp.Symbol,
    a_target,
    *,
    status: str | None,
    result,
    left_limit,
    right_limit,
) -> dict:
    if status is None:
        verdict = _infer_limit_verdict(expr, var, a_target)
    else:
        verdict = {
            "status": str(status),
            "result": result,
            "left_limit": left_limit,
            "right_limit": right_limit,
        }
    st = verdict["status"]
    if _finite_real_number(verdict.get("result")) is None:
        if st == "finite":
            lf = _finite_real_number(verdict.get("left_limit"))
            rf = _finite_real_number(verdict.get("right_limit"))
            if lf is not None and (rf is None or abs(lf - rf) <= 1e-9 * max(1.0, abs(lf), abs(rf))):
                verdict["result"] = lf
            elif rf is not None:
                verdict["result"] = rf
            elif lf is not None:
                verdict["result"] = lf
        elif st == "right_only":
            verdict["result"] = _finite_real_number(verdict.get("right_limit"))
        elif st == "left_only":
            verdict["result"] = _finite_real_number(verdict.get("left_limit"))
    return verdict


def _limit_target_value(verdict: dict) -> tuple[str | None, float | None]:
    """Return (kind, value) and only a proved finite target; DNE/infinite yield None."""
    status = verdict.get("status")
    if status == "finite":
        value = _finite_real_number(verdict.get("result"))
        return ("two-sided", value) if value is not None else (None, None)
    if status == "right_only":
        value = _finite_real_number(verdict.get("result"))
        if value is None:
            value = _finite_real_number(verdict.get("right_limit"))
        return ("right", value) if value is not None else (None, None)
    if status == "left_only":
        value = _finite_real_number(verdict.get("result"))
        if value is None:
            value = _finite_real_number(verdict.get("left_limit"))
        return ("left", value) if value is not None else (None, None)
    return (None, None)


def _rewrite_trig_quotients(expr: sp.Expr) -> sp.Expr:
    work = expr
    try:
        work = work.replace(sp.tan, lambda z: sp.sin(z) / sp.cos(z))
        work = work.replace(sp.cot, lambda z: sp.cos(z) / sp.sin(z))
        work = work.replace(sp.sec, lambda z: 1 / sp.cos(z))
        work = work.replace(sp.csc, lambda z: 1 / sp.sin(z))
    except Exception:
        return expr
    return work


def _denominator_roots_in_window(expr: sp.Expr, var: sp.Symbol, left: float, right: float):
    """Return (exact_roots, float_roots) for real denominator zeros inside [left, right]."""
    if not (np.isfinite(left) and np.isfinite(right)) or right <= left:
        return [], []
    try:
        den = sp.denom(sp.together(expr))
    except Exception:
        den = sp.Integer(1)
    candidates = [den]
    try:
        has_quotient_trig = any(expr.atoms(fn) for fn in (sp.tan, sp.cot, sp.sec, sp.csc))
    except Exception:
        has_quotient_trig = False
    if has_quotient_trig:
        try:
            den2 = sp.denom(sp.together(_rewrite_trig_quotients(expr)))
        except Exception:
            den2 = sp.Integer(1)
        if den2 != den:
            candidates.append(den2)

    exact_roots: list = []
    float_roots: list[float] = []

    def _add(root, root_float):
        if root_float is None or not np.isfinite(root_float):
            return
        if root_float < left - 1e-8 or root_float > right + 1e-8:
            return
        if any(abs(root_float - seen) <= 1e-7 for seen in float_roots):
            return
        exact_roots.append(root)
        float_roots.append(root_float)

    interval = sp.Interval(left, right)
    for d in candidates:
        if d == 0 or d == 1 or not getattr(d, "has", lambda *_a: False)(var):
            continue
        sol = None
        try:
            sol = sp.solveset(d, var, interval)
        except Exception:
            sol = None
        if isinstance(sol, sp.FiniteSet):
            for root in sol:
                if getattr(root, "is_real", None) is False:
                    continue
                _add(root, _finite_real_number(root))
            continue
        # Non-polynomial / non-finite-set fallback: scan for sign changes.
        try:
            df = sp.lambdify(var, d, modules="numpy")
            grid = np.linspace(left, right, 801)
            with np.errstate(all="ignore"):
                vals = np.asarray(df(grid), dtype=float)
            for i in range(1, len(grid)):
                v0, v1 = float(vals[i - 1]), float(vals[i])
                if not (np.isfinite(v0) and np.isfinite(v1)):
                    continue
                if abs(v0) <= 1e-10:
                    _add(sp.Float(grid[i - 1]), float(grid[i - 1]))
                elif v0 * v1 < 0:
                    lo, hi, f_lo = float(grid[i - 1]), float(grid[i]), v0
                    for _ in range(60):
                        mid = 0.5 * (lo + hi)
                        with np.errstate(all="ignore"):
                            f_mid = float(df(mid))
                        if not np.isfinite(f_mid):
                            break
                        if f_lo * f_mid <= 0:
                            hi = mid
                        else:
                            lo, f_lo = mid, f_mid
                    _add(sp.Float(0.5 * (lo + hi)), 0.5 * (lo + hi))
        except Exception:
            continue
    return exact_roots, float_roots


def _point_is_defined(expr: sp.Expr, var: sp.Symbol, x_value) -> bool:
    """True only when the original expression evaluates to a finite real number at x."""
    try:
        val = expr.subs(var, x_value)
        if val.has(sp.nan, sp.zoo, sp.oo, -sp.oo):
            return False
        num = complex(val.evalf())
        return abs(num.imag) <= 1e-9 and np.isfinite(num.real)
    except Exception:
        return False


def _detect_holes(
    expr: sp.Expr,
    var: sp.Symbol,
    left: float,
    right: float,
    *,
    a_exact=None,
    a_num: float | None = None,
    defined_at_point: bool | None = None,
) -> list[tuple[float, float]]:
    """Return removable-hole coordinates (x, L) inside the plotted window."""
    if not (np.isfinite(left) and np.isfinite(right)) or right <= left:
        return []
    roots_exact, roots_float = _denominator_roots_in_window(expr, var, left, right)
    candidates = list(zip(roots_exact, roots_float))
    if a_exact is not None and a_num is not None and left <= a_num <= right:
        if not any(abs(float(a_num) - xf) <= 1e-7 for _, xf in candidates):
            candidates.append((a_exact, float(a_num)))
    holes: list[tuple[float, float]] = []
    for x_exact, x_float in candidates:
        is_a = a_num is not None and abs(x_float - float(a_num)) <= 1e-7
        if is_a and defined_at_point is False:
            defined = False
        elif is_a and defined_at_point is True:
            defined = True
        else:
            defined = _point_is_defined(expr, var, x_exact)
        if defined:
            continue
        left_val = _one_sided_limit(expr, var, x_exact, "-")
        right_val = _one_sided_limit(expr, var, x_exact, "+")
        lf = _finite_real_number(left_val)
        rf = _finite_real_number(right_val)
        if lf is not None and rf is not None and abs(lf - rf) <= 1e-7 * max(1.0, abs(lf), abs(rf)):
            holes.append((x_float, 0.5 * (lf + rf)))
    return holes


def _insert_nan_breaks(xs: np.ndarray, ys: np.ndarray, breaks) -> tuple[np.ndarray, np.ndarray]:
    xs = np.asarray(xs, dtype=float).copy()
    ys = np.asarray(ys, dtype=float).copy()
    cleaned: list[float] = []
    for value in breaks:
        if value is None or not np.isfinite(value):
            continue
        fval = float(value)
        if any(abs(fval - seen) <= 1e-9 for seen in cleaned):
            continue
        cleaned.append(fval)
    for b in sorted(cleaned):
        idx = int(np.searchsorted(xs, b))
        if idx < len(xs) and abs(xs[idx] - b) <= 1e-9:
            ys[idx] = np.nan
        else:
            xs = np.insert(xs, idx, b)
            ys = np.insert(ys, idx, np.nan)
    return xs, ys


def _limit_y_bounds(xs, ys, a_num, span, target_val, y_l, y_r):
    """Compute a bounded y-range from finite curve data so poles cannot dictate the axis."""
    finite_ys = ys[np.isfinite(ys)]
    if len(finite_ys) == 0:
        return None
    focus_pts = [0.0]
    if target_val is not None:
        focus_pts.append(target_val)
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
    if target_val is not None:
        max_dev = max(8.0, span * 3.0)
        y_min = max(y_min, min(focus_pts) - 2.0, target_val - max_dev)
        y_max = min(y_max, max(focus_pts) + 2.0, target_val + max_dev)
    else:
        focus_min, focus_max = min(focus_pts), max(focus_pts)
        margin = max(4.0, (focus_max - focus_min) * 0.8)
        y_min = max(y_min, focus_min - margin, -25.0)
        y_max = min(y_max, focus_max + margin, 25.0)
    if y_max - y_min < 2.0:
        mid = (y_max + y_min) / 2.0
        y_min, y_max = mid - 1.5, mid + 1.5
    pad = (y_max - y_min) * 0.1
    return y_min - pad, y_max + pad


def _tangent_y_bounds(ys, fa, span):
    y_valid = ys[np.isfinite(ys)]
    if len(y_valid) == 0:
        return None
    y_low = min(fa - span, float(np.percentile(y_valid, 5)))
    y_high = max(fa + span, float(np.percentile(y_valid, 95)))
    pad = max(1.0, (y_high - y_low) * 0.15)
    return y_low - pad, y_high + pad


def _safe_eval(f, x: float) -> float | None:
    with np.errstate(all="ignore"):
        try:
            val = float(f(x))
        except Exception:
            return None
    return val if np.isfinite(val) else None


def _hole_marker_label(n_holes: int, coincides_target: bool) -> str:
    if n_holes <= 0:
        return ""
    return "_nolegend_" if coincides_target and n_holes == 1 else "จุดที่ฟังก์ชันไม่นิยาม (รูโหว่)"


def _tail_curve(expr, var, positive, window):
    lo, hi = window or (5, 50)
    if not 0 < lo < hi:
        raise ValueError("Expected positive increasing distances")
    left, right = (lo, hi) if positive else (-hi, -lo)
    xs = np.linspace(left, right, 1601)
    with np.errstate(all="ignore"):
        ys = _as_curve(_lambdify_real(var, expr)(xs), xs)
        ys = np.where(np.isfinite(ys), ys, np.nan)
    # Break the stroke at known poles, even between samples.
    _, root_floats = _denominator_roots_in_window(expr, var, left, right)
    xs, ys = _insert_nan_breaks(xs, ys, root_floats)
    return xs, ys


def plot_limit_near(
    expr: sp.Expr,
    a: float | int | str | sp.Expr = 0.0,
    delta: float = 0.5,
    span: float = 3.0,
    *, window=None,
    status: str | None = None,
    result=None,
    left_limit=None,
    right_limit=None,
    defined_at_point: bool | None = None,
) -> tuple:
    """Plot curve and approaching points toward a from both sides (or limits at infinity).

    expr: SymPy expression.
    a: Target limit point (supports numbers, symbols like pi/2, e, and inf/-inf).
    delta: Neighborhood step distance from left and right.
    span: Range width around point a.
    status/result/left_limit/right_limit/defined_at_point: solver verdict; when omitted
    the same status is inferred from one-sided limits.
    """
    var = _get_plot_var(expr)
    var_name = var.name
    s_a = str(a).lower().replace(" ", "")
    is_pos_inf = (s_a in ("inf", "+inf", "oo", "+oo", "infinity") or a == sp.oo)
    is_neg_inf = (s_a in ("-inf", "-oo", "-infinity") or a == -sp.oo)

    if is_pos_inf or is_neg_inf:
        target_inf = sp.oo if is_pos_inf else -sp.oo
        if status is None:
            try:
                lim_sym = sp.limit(_to_real_odd_roots(expr), var, target_inf)
            except Exception:
                lim_sym = None
            lim_val = _finite_real_number(lim_sym)
            inf_status = (
                "finite" if lim_val is not None
                else ("infinite" if lim_sym in (sp.oo, -sp.oo) else "dne")
            )
        else:
            lim_val = _finite_real_number(result)
            if lim_val is None:
                lim_val = _finite_real_number(right_limit)
            if lim_val is None:
                lim_val = _finite_real_number(left_limit)
            inf_status = str(status)

        xs, ys = _tail_curve(expr, var, is_pos_inf, window)
        fig, ax = _create_figure()
        ax.plot(xs, ys, color=CURVE, lw=2.5, label=f"y = f({var_name})")
        ax.axhline(0, color="#999", lw=0.8, linestyle=":")

        if lim_val is not None and inf_status == "finite":
            ax.axhline(lim_val, color="#E74C3C", lw=1.6, linestyle="--", label=f"Horizontal Asymptote y = {lim_val:.6g}")

        # Adjust y-scale to keep asymptotes and curve visible, preventing squashing from singularities
        ax.set_xlim(xs[0], xs[-1])
        ax.set_xlabel(var_name)
        ax.set_ylabel("y")
        title_tail = f"{var_name} → {'+∞' if is_pos_inf else '−∞'}"
        if inf_status == "dne":
            title_tail += "  |  ไม่มีลิมิต (DNE)"
        elif inf_status == "infinite":
            title_tail += "  |  ลู่ออกสู่อนันต์"
        elif inf_status not in ("finite",):
            title_tail += "  |  ระบบยังสรุปค่าไม่ได้"
        ax.set_title(title_tail, fontfamily=["DejaVu Sans", "Noto Sans Thai"])
        start, end = (0.65, 0.95) if is_pos_inf else (0.35, 0.05)
        ax.annotate('', (end, 1.04), (start, 1.04), xycoords='axes fraction',
                    arrowprops=dict(arrowstyle='-|>', color=CURVE, lw=2))
        ax.grid(True, color=GRID, lw=0.5)
        ax.legend(loc="best", prop={"family": ["DejaVu Sans", "Noto Sans Thai"], "size": 9})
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

    verdict = _normalize_limit_verdict(
        expr, var, a_target, status=status, result=result,
        left_limit=left_limit, right_limit=right_limit,
    )
    status_val = verdict["status"]
    target_kind, target_val = _limit_target_value(verdict)
    defined_here = (
        _point_is_defined(expr, var, a_target)
        if defined_at_point is None else bool(defined_at_point)
    )

    f = _lambdify_real(var, expr)
    x_min = a_num - span
    x_max = a_num + span
    _, roots_float = _denominator_roots_in_window(expr, var, x_min, x_max)
    holes = _detect_holes(
        expr, var, x_min, x_max, a_exact=a_target, a_num=a_num, defined_at_point=defined_here,
    )
    break_at_a = (
        status_val != "finite"
        or target_kind in ("right", "left")
        or not defined_here
        or any(abs(hx - a_num) <= 1e-7 for hx, _ in holes)
    )
    # Slightly avoid point a to prevent numerical division by zero
    xs_left = np.linspace(x_min, a_num - 1e-4, 200)
    xs_right = np.linspace(a_num + 1e-4, x_max, 200)
    xs = np.concatenate([xs_left, xs_right])
    with np.errstate(all="ignore"):
        ys = _as_curve(f(xs), xs)
        ys = np.where(np.abs(ys) >= 1e4, np.nan, ys)
    breaks = list(roots_float) + ([a_num] if break_at_a else [])
    xs, ys = _insert_nan_breaks(xs, ys, breaks)

    x_l = a_num - delta
    x_r = a_num + delta
    y_l = _safe_eval(f, x_l)
    y_r = _safe_eval(f, x_r)

    fig, ax = _create_figure()
    ax.plot(xs, ys, color=CURVE, lw=2.5, label=f"y = f({var_name})")

    # Vertical line at var = a
    ax.axvline(a_num, color="#9ca3af", lw=1.2, linestyle="--", label=f"{var_name} = {a_disp}")
    ax.axhline(0, color="#999", lw=0.8, linestyle=":")

    # Target limit point at var = a (only a proved finite limit)
    if target_val is not None:
        if target_kind == "two-sided":
            target_label = f"Target L = {target_val:.4f}"
        elif target_kind == "right":
            target_label = f"Right-hand limit L = {target_val:.4f}"
        else:
            target_label = f"Left-hand limit L = {target_val:.4f}"
        ax.plot(
            [a_num],
            [target_val],
            marker="o",
            markersize=8,
            markerfacecolor="white",
            markeredgecolor="#C0392B",
            markeredgewidth=2,
            zorder=5,
            label=target_label,
        )
        ax.axhline(target_val, color="#E5E7EB", lw=1, linestyle=":")

    # Open-circle markers at removable holes (never connect across them)
    for hx, hy in holes:
        coincides = (
            target_val is not None
            and abs(hx - a_num) <= 1e-7
            and abs(hy - target_val) <= 1e-6
        )
        ax.plot(
            [hx], [hy], marker="o", markersize=9,
            markerfacecolor="white", markeredgecolor=CURVE, markeredgewidth=2,
            linestyle="none", zorder=6,
            label="_nolegend_" if coincides else "จุดที่ฟังก์ชันไม่นิยาม (Hole)",
        )

    if y_l is not None:
        ax.scatter([x_l], [y_l], color="#2980B9", s=60, zorder=6, label=f"Left: {var_name}={x_l:.2f}")
        if target_val is not None:
            ax.annotate(
                "",
                xy=(a_num - 0.05 * delta, target_val),
                xytext=(x_l, y_l),
                arrowprops=dict(arrowstyle="->", color="#2980B9", lw=1.5),
            )

    if y_r is not None:
        ax.scatter([x_r], [y_r], color="#E67E22", s=60, zorder=6, label=f"Right: {var_name}={x_r:.2f}")
        if target_val is not None:
            ax.annotate(
                "",
                xy=(a_num + 0.05 * delta, target_val),
                xytext=(x_r, y_r),
                arrowprops=dict(arrowstyle="->", color="#E67E22", lw=1.5),
            )

    # Control y-axis limits to prevent infinite spikes from squashing the curve and test points
    bounds = _limit_y_bounds(xs, ys, a_num, span, target_val, y_l, y_r)
    if bounds is not None:
        ax.set_ylim(bounds[0], bounds[1])

    ax.set_xlabel(var_name)
    ax.set_ylabel("y")
    if target_val is not None:
        if target_kind == "two-sided":
            l_str = f"L = {target_val:.4f}"
        elif target_kind == "right":
            l_str = f"L (ด้านขวา) = {target_val:.4f}"
        else:
            l_str = f"L (ด้านซ้าย) = {target_val:.4f}"
    elif status_val == "dne":
        l_str = "ไม่มีลิมิต (DNE)"
    elif status_val == "infinite":
        l_str = "ลู่ออกสู่อนันต์ (ไม่มีค่าจำกัด)"
    else:
        l_str = "ระบบยังสรุปค่าไม่ได้"
    ax.set_title(f"Limit as {var_name} -> {a_disp}  |  {l_str} (delta = {delta:.2f})", fontfamily=["DejaVu Sans", "Noto Sans Thai"])
    ax.grid(True, color=GRID, lw=0.5)
    ax.legend(loc="best", prop={"family": ["DejaVu Sans", "Noto Sans Thai"], "size": 9})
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

    f = _lambdify_real(var, expr)
    f_in = None
    if is_washer:
        f_in = _lambdify_real(var, inner_expr)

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
    var = _get_plot_var(f_expr, g_expr)
    var_name = var.name
    f = _lambdify_real(var, f_expr)
    g = _lambdify_real(var, g_expr)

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

    var = _get_plot_var(f_expr, g_expr)
    var_name = var.name
    f = _lambdify_real(var, f_expr)
    g = _lambdify_real(var, g_expr)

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
        title=dict(
            text=f"พื้นที่ระหว่างเส้นโค้งบนช่วง [{a:g}, {b:g}]",
            x=0.02,
            xanchor="left",
            y=1.0,
            yref="paper",
            yanchor="bottom",
            pad=dict(b=12),
        ),
        xaxis_title=var_name,
        yaxis_title="y",
        margin=dict(l=40, r=20, t=76, b=110),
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
    f = _lambdify_real(var, expr)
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

    method_label = {"left": "ซ้าย", "right": "ขวา", "midpoint": "กึ่งกลาง"}.get(method, method)
    detail = f"Δ{var_name} = {dx:.4f}"
    if exact is not None:
        detail += f" | ค่าจริง = {exact:.4f}"
    title_str = f"ผลรวมรีมันน์ ({method_label}, n={n})<br>{detail}"

    return _apply_default_layout(
        fig,
        title=title_str,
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
    f = _lambdify_real(var, expr)

    try:
        a_num = float(a)
        if not np.isfinite(a_num):
            raise ValueError(f"จุด a ต้องเป็นจำนวนจริงจำกัด (ได้รับ {a})")
    except Exception as e:
        raise ValueError(f"ไม่สามารถแปลงจุดสัมผัส '{a}' เป็นค่าจำนวนจริงได้: {e}") from e

    try:
        fa = _eval_real_point(expr, var, a_num, label=f"ค่า f({a_num})")
    except Exception as e:
        raise ValueError(f"ไม่สามารถคำนวณพิกัด f({a_num}) ที่จุดสัมผัสได้: {e}") from e

    if slope is None and status == "finite":
        df = sp.diff(expr, var)
        try:
            slope = _eval_real_point(df, var, a_num, label=f"ความชันที่จุด {var_name} = {a_num}")
        except Exception as e:
            raise ValueError(f"ไม่สามารถคำนวณความชันที่จุด {var_name} = {a_num} ได้: {e}") from e

    x_min = a_num - span
    x_max = a_num + span
    xs = np.linspace(x_min, x_max, 400)
    _, roots_float = _denominator_roots_in_window(expr, var, x_min, x_max)
    holes = _detect_holes(expr, var, x_min, x_max)

    with np.errstate(all="ignore"):
        ys = _as_curve(f(xs), xs)
        ys = np.where(np.abs(ys) >= 1e4, np.nan, ys)
    xs_curve, ys = _insert_nan_breaks(xs, ys, roots_float)

    fig = go.Figure()

    # Curve f(var)
    fig.add_trace(go.Scatter(
        x=xs_curve,
        y=ys,
        mode="lines",
        line=dict(color=CURVE, width=2.8),
        name=f"y = f({var_name})",
        hovertemplate=f"f(%{{x:.4f}}) = %{{y:.4f}}<extra></extra>",
    ))

    for hx, hy in holes:
        fig.add_trace(go.Scatter(
            x=[hx],
            y=[hy],
            mode="markers",
            marker=dict(symbol="circle-open", size=11, color=CURVE, line=dict(color=CURVE, width=2.5)),
            name="จุดที่ฟังก์ชันไม่นิยาม (รูโหว่)",
            hovertemplate=f"จุดที่ไม่อยู่ในโดเมน: ({var_name}=%{{x:.4f}}, y=%{{y:.4f}})<extra></extra>",
        ))

    # Tangent line
    if status == "vertical":
        fig.add_vline(
            x=a_num,
            line=dict(color="#D96B27", width=2.2, dash="dash"),
            annotation_text=f"เส้นสัมผัสแนวดิ่ง {var_name}={a_num:.2f}",
        )
        title_str = f"เส้นสัมผัสแนวดิ่งที่ {var_name} = {a_num:.2f}"
    elif status == "non_differentiable":
        title_str = f"หาอนุพันธ์ไม่ได้ที่ {var_name} = {a_num:.2f}"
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
        title_str = f"เส้นสัมผัสที่ {var_name} = {a_num:.2f} | m = {slope:.4f}"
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

    bounds = _tangent_y_bounds(ys, fa, span)
    if bounds is not None:
        fig.update_yaxes(range=[bounds[0], bounds[1]])

    return _apply_default_layout(
        fig,
        title=title_str,
        xaxis_title=var_name,
        yaxis_title="y",
    )


def plot_limit_plotly(
    expr: sp.Expr,
    a: float | int | str | sp.Expr,
    delta: float = 0.5,
    span: float = 2.0,
    *, window=None,
    status: str | None = None,
    result=None,
    left_limit=None,
    right_limit=None,
    defined_at_point: bool | None = None,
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
        target_a = sp.oo if is_pos_inf else -sp.oo
        if status is None:
            try:
                lim_sym = sp.limit(_to_real_odd_roots(expr), var, target_a)
            except Exception:
                lim_sym = None
            lim_val = _finite_real_number(lim_sym)
            inf_status = (
                "finite" if lim_val is not None
                else ("infinite" if lim_sym in (sp.oo, -sp.oo) else "dne")
            )
        else:
            lim_val = _finite_real_number(result)
            if lim_val is None:
                lim_val = _finite_real_number(right_limit)
            if lim_val is None:
                lim_val = _finite_real_number(left_limit)
            inf_status = str(status)

        xs, ys = _tail_curve(expr, var, is_pos_inf, window)
        fig.add_trace(go.Scatter(
            x=xs,
            y=ys,
            mode="lines",
            line=dict(color=CURVE, width=2.8),
            name=f"y = f({var_name})",
            hovertemplate=f"f(%{{x:.3f}}) = %{{y:.3f}}<extra></extra>",
        ))

        title_dir = "+∞" if is_pos_inf else "-∞"
        if lim_val is not None and inf_status == "finite":
            fig.add_hline(
                y=lim_val,
                line=dict(color="#E74C3C", width=2, dash="dash"),
                annotation_text=f"เส้นกำกับแนวนอน y = {lim_val:.6g}",
            )

        title_tail = f"{var_name} -> {title_dir}"
        if inf_status == "dne":
            title_tail += " | ไม่มีลิมิต (DNE)"
        elif inf_status == "infinite":
            title_tail += " | ลู่ออกสู่อนันต์"
        elif inf_status not in ("finite",):
            title_tail += " | ระบบยังสรุปค่าไม่ได้"
        _apply_default_layout(
            fig,
            title=dict(
                text=title_tail,
                x=0.02,
                xanchor="left",
                y=1.0,
                yref="paper",
                yanchor="bottom",
                pad=dict(b=26),
                font=dict(size=14),
            ),
            xaxis_title=var_name,
            yaxis_title="y",
            showlegend=False,
            margin=dict(l=40, r=20, t=92, b=50),
        )
        fig.update_xaxes(range=[xs[0], xs[-1]])
        start, end = (0.67, 0.97) if is_pos_inf else (0.33, 0.03)
        fig.add_annotation(x=end, y=1.05, xref="paper", yref="paper",
                           ax=(start-end)*180, ay=0, text="", showarrow=True,
                           arrowhead=3, arrowwidth=2.5, arrowcolor=CURVE)
        return fig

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
            a_disp = _format_point_label(a_target)
        if not np.isfinite(a_num):
            raise ValueError(f"จุดเข้าใกล้ a ต้องเป็นจำนวนจริงจำกัด (ได้รับ {a})")
    except Exception as e:
        raise ValueError(f"ไม่สามารถแปลงจุดเข้าใกล้ '{a}' เป็นค่าจำนวนจริงได้: {e}") from e

    verdict = _normalize_limit_verdict(
        expr, var, a_target, status=status, result=result,
        left_limit=left_limit, right_limit=right_limit,
    )
    status_val = verdict["status"]
    target_kind, target_val = _limit_target_value(verdict)
    defined_here = (
        _point_is_defined(expr, var, a_target)
        if defined_at_point is None else bool(defined_at_point)
    )

    f = _lambdify_real(var, expr)
    x_min = a_num - span
    x_max = a_num + span
    _, roots_float = _denominator_roots_in_window(expr, var, x_min, x_max)
    holes = _detect_holes(
        expr, var, x_min, x_max, a_exact=a_target, a_num=a_num, defined_at_point=defined_here,
    )
    break_at_a = (
        status_val != "finite"
        or target_kind in ("right", "left")
        or not defined_here
        or any(abs(hx - a_num) <= 1e-7 for hx, _ in holes)
    )
    xs_left = np.linspace(x_min, a_num - 1e-4, 200)
    xs_right = np.linspace(a_num + 1e-4, x_max, 200)
    xs = np.concatenate([xs_left, xs_right])
    with np.errstate(all="ignore"):
        ys = _as_curve(f(xs), xs)
        ys = np.where(np.abs(ys) >= 1e4, np.nan, ys)
    breaks = list(roots_float) + ([a_num] if break_at_a else [])
    xs, ys = _insert_nan_breaks(xs, ys, breaks)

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

    # Target point L (only a proved finite limit)
    if target_val is not None:
        if target_kind == "two-sided":
            target_name = f"เป้าหมาย L = {target_val:.4f}"
        elif target_kind == "right":
            target_name = f"ลิมิตด้านขวา L = {target_val:.4f}"
        else:
            target_name = f"ลิมิตด้านซ้าย L = {target_val:.4f}"
        fig.add_trace(go.Scatter(
            x=[a_num],
            y=[target_val],
            mode="markers",
            marker=dict(color="white", size=9, line=dict(color="#C0392B", width=2.5)),
            name=target_name,
            hovertemplate=f"{target_name}: ({var_name}={a_disp}, y={target_val:.4f})<extra></extra>",
        ))

    # Open-circle markers at removable holes (never connect across them)
    if holes:
        hole_x = [hx for hx, _ in holes]
        hole_y = [hy for _, hy in holes]
        coincides_all = (
            target_val is not None
            and len(holes) == 1
            and abs(holes[0][0] - a_num) <= 1e-7
            and abs(holes[0][1] - target_val) <= 1e-6
        )
        fig.add_trace(go.Scatter(
            x=hole_x,
            y=hole_y,
            mode="markers",
            marker=dict(symbol="circle-open", size=11, color=CURVE, line=dict(color=CURVE, width=2.5)),
            name="จุดที่ฟังก์ชันไม่นิยาม (รูโหว่)",
            showlegend=not coincides_all,
            hovertemplate=f"จุดที่ไม่อยู่ในโดเมน: ({var_name}=%{{x:.4f}}, y=%{{y:.4f}})<extra></extra>",
        ))

    # Approaching points: left x_l and right x_r
    x_l = a_num - delta
    x_r = a_num + delta
    y_l = _safe_eval(f, x_l)
    y_r = _safe_eval(f, x_r)
    if y_l is not None:
        fig.add_trace(go.Scatter(
            x=[x_l],
            y=[y_l],
            mode="markers",
            marker=dict(color="#2563EB", size=8),
            name=f"ซ้าย {var_name} = {x_l:.3f}",
            hovertemplate=f"ซ้าย: ({var_name}={x_l:.3f}, y={y_l:.4f})<extra></extra>",
        ))
    if y_r is not None:
        fig.add_trace(go.Scatter(
            x=[x_r],
            y=[y_r],
            mode="markers",
            marker=dict(color="#059669", size=8),
            name=f"ขวา {var_name} = {x_r:.3f}",
            hovertemplate=f"ขวา: ({var_name}={x_r:.3f}, y={y_r:.4f})<extra></extra>",
        ))

    if target_val is not None:
        if target_kind == "two-sided":
            l_str = f"L = {target_val:.4f}"
        elif target_kind == "right":
            l_str = f"L (ด้านขวา) = {target_val:.4f}"
        else:
            l_str = f"L (ด้านซ้าย) = {target_val:.4f}"
    elif status_val == "dne":
        l_str = "ไม่มีลิมิต (DNE)"
    elif status_val == "infinite":
        l_str = "ลู่ออกสู่อนันต์"
    else:
        l_str = "ระบบยังสรุปค่าไม่ได้"

    _apply_default_layout(
        fig,
        title=f"ลิมิตเมื่อ {var_name} -> {a_disp} | {l_str}",
        xaxis_title=var_name,
        yaxis_title="y",
    )
    bounds = _limit_y_bounds(xs, ys, a_num, span, target_val, y_l, y_r)
    if bounds is not None:
        fig.update_yaxes(range=[bounds[0], bounds[1]])
    return fig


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

    f = _lambdify_real(var, expr)
    f_in = None
    if is_washer:
        f_in = _lambdify_real(var, inner_expr)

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
        title=f"ทรงตันจากการหมุน ({method_label})<br>ช่วง [{a:g}, {b:g}]",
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
        title=dict(
            text=f"ปริพันธ์ไม่ตรงแบบ ({shade_label})",
            x=0.02,
            xanchor="left",
            y=1.0,
            yref="paper",
            yanchor="bottom",
            pad=dict(b=12),
        ),
        xaxis_title=var_name,
        yaxis_title="y",
        margin=dict(l=40, r=20, t=76, b=95),
        legend=dict(
            orientation="h",
            yanchor="top",
            y=-0.22,
            xanchor="center",
            x=0.5,
        ),
    )


