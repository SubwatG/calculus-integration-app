"""utils/area_solver.py: Area between curves solver.

Computes geometric area A = ∫_a^b |f(x) - g(x)| dx on bounded real interval [a, b],
providing step-by-step intersection finding, subinterval splitting, and sign analysis
under the Universal Step Contract.
"""
import math
import re
import sympy as sp
from sympy.parsing.sympy_parser import (
    convert_xor,
    implicit_multiplication_application,
    parse_expr,
    standard_transformations,
)

TRANSFORMATIONS = standard_transformations + (
    implicit_multiplication_application,
    convert_xor,
)

from utils.sympy_solver import TRIG_FUNCTION_ALIASES, sanitize_math_input

LOCAL_MATH_DICT = {
    "x": sp.Symbol("x", real=True),
    "e": sp.E,
    "E": sp.E,
    "pi": sp.pi,
    "ln": sp.log,
    **TRIG_FUNCTION_ALIASES,
}

X = sp.Symbol("x", real=True)


def _to_latex(sym_obj, order: str = "none") -> str:
    try:
        lat = sp.latex(sym_obj, inv_trig_style="full", order=order, ln_notation=True)
    except Exception:
        lat = sp.latex(sym_obj, inv_trig_style="full", ln_notation=True)
    lat = lat.replace(r"\log", r"\ln")
    lat = re.sub(r"\\operatorname\{a(sin|cos|tan)\}", r"\\arc\1", lat)
    lat = re.sub(r"\\operatorname\{arc(cot|sec|csc)\}", r"\\arc\1", lat)
    lat = re.sub(r"(?<![a-zA-Z\\])a(sin|cos|tan)(?=\s*[\(\{\[_0-9]|\b)", r"\\arc\1", lat)
    lat = re.sub(r'\\sqrt\[(\d+)\]\{\\left\|\{?([a-zA-Z0-9_]+)\}?\\right\|\}[\s~]*\\operatorname\{sign\}\{\\left\(\2\s*\\right\)\}', r'\\sqrt[\1]{\2}', lat)
    lat = re.sub(r'\\sqrt\[(\d+)\]\{\|([a-zA-Z0-9_]+)\|\}[\s~]*\\operatorname\{sign\}\(\2\)', r'\\sqrt[\1]{\2}', lat)
    lat = re.sub(r'\\sqrt\{\\left\|\{?([a-zA-Z0-9_]+)\}?\\right\|\}[\s~]*\\operatorname\{sign\}\{\\left\(\1\s*\\right\)\}', r'\\sqrt{\1}', lat)
    return lat


def _format_evaluated_value(val_sym, val_float: float) -> str:
    """Format evaluated value concisely as exact fraction or short decimal."""
    try:
        f = float(val_float)
        if abs(f) < 1e-15:
            return "0"
        if abs(f) >= 1.0 and abs(f - round(f)) < 1e-6:
            return str(int(round(f)))
    except Exception:
        pass
    try:
        if isinstance(val_sym, sp.Integer) or (isinstance(val_sym, sp.Rational) and val_sym.q < 5000):
            return _to_latex(val_sym)
        if hasattr(val_sym, "is_rational") and val_sym.is_rational:
            rat = sp.Rational(val_sym)
            if rat.q < 5000:
                return _to_latex(rat)
    except Exception:
        pass
    try:
        lat = _to_latex(val_sym)
        has_huge_digits = any(len(d) > 5 for d in re.findall(r"\d+", lat))
        if not has_huge_digits and lat.count("/") <= 1:
            return lat
    except Exception:
        pass
    if 0.0 < abs(val_float) < 1e-4:
        # Format small numbers in clean scientific notation, e.g. 4 \times 10^{-13}
        sci = f"{val_float:.4e}"
        base, exp = sci.split("e")
        base_clean = base.rstrip("0").rstrip(".")
        exp_int = int(exp)
        return f"{base_clean} \\times 10^{{{exp_int}}}"
    s = f"{val_float:.4f}"
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return s


def _parse_input(expr_str: str) -> sp.Expr:
    clean = (expr_str or "").strip()
    if not clean:
        raise ValueError("กรุณาระบุฟังก์ชัน (ข้อความเป็นค่าว่าง)")
    clean = sanitize_math_input(clean)
    try:
        parsed = parse_expr(clean, transformations=TRANSFORMATIONS, local_dict=LOCAL_MATH_DICT)
    except Exception as exc:
        raise ValueError(
            "รูปแบบสมการไม่ถูกต้อง กรุณาตรวจสอบวงเล็บ เครื่องหมายคูณ หรือชื่อฟังก์ชัน (เช่น x**2, cos(x), sqrt(x))"
        ) from exc
    if not isinstance(parsed, sp.Basic):
        raise ValueError("รูปแบบสมการไม่ถูกต้อง กรุณาตรวจสอบนิพจน์อีกครั้ง")
    return parsed


def _convert_real_roots(expr: sp.Expr) -> sp.Expr:
    """Convert odd-denominator fractional powers (e.g. x**(1/3)) to real_root for real branch."""
    def _replace(node):
        if isinstance(node, sp.Pow) and isinstance(node.exp, sp.Rational):
            p, q = node.exp.p, node.exp.q
            if q % 2 == 1:
                return sp.real_root(node.base, q) ** p
        return node

    return expr.replace(
        lambda n: isinstance(n, sp.Pow) and isinstance(n.exp, sp.Rational) and n.exp.q % 2 == 1,
        _replace,
    )


def _simplify_piecewise_on_interval(expr: sp.Expr, var: sp.Symbol, left: float, right: float) -> sp.Expr:
    """Select the Piecewise branch that covers the subinterval [left, right]."""
    if expr is None or not isinstance(expr, sp.Basic):
        return expr
    if not expr.has(sp.Piecewise):
        return expr
    mid = (float(left) + float(right)) / 2.0

    def _replace_pw(node):
        if isinstance(node, sp.Piecewise):
            for branch_expr, cond in node.args:
                if cond == True or cond == sp.true:
                    return branch_expr
                try:
                    c_val = cond.subs(var, mid)
                    if c_val == True or c_val == sp.true:
                        return branch_expr
                except Exception:
                    pass
            if node.args:
                return node.args[0][0]
        return node

    try:
        return expr.replace(lambda n: isinstance(n, sp.Piecewise), _replace_pw)
    except Exception:
        return expr


def _to_rational_bound(val: float | int | str) -> sp.Rational:
    try:
        fval = float(val)
    except (TypeError, ValueError):
        raise ValueError(f"ขอบเขตต้องเป็นตัวเลขจริง (เช่น 0 ถึง 3.14) ระบบอ่านค่า '{val}' ไม่ได้")
    if not math.isfinite(fval):
        raise ValueError(f"ขอบเขตต้องเป็นจำนวนจริงจำกัด (ได้รับ '{val}')")
    try:
        return sp.Rational(str(val))
    except Exception:
        return sp.Rational(str(fval))


def _format_bound_latex(val: float | int | sp.Rational | sp.Expr) -> str:
    """Format upper/lower integration bound as concise LaTeX, recognizing rational multiples of pi."""
    try:
        if isinstance(val, sp.Expr) and val.has(sp.pi):
            return _to_latex(val)
        f = float(val)
        if abs(f) < 1e-12:
            return "0"
        if f.is_integer():
            return str(int(f))
        ratio = f / math.pi
        for d in [1, 2, 3, 4, 6, 8, 12]:
            n = round(ratio * d)
            if abs(ratio - n / d) < 1e-4:
                if d == 1:
                    if n == 1:
                        return r"\pi"
                    elif n == -1:
                        return r"-\pi"
                    else:
                        return rf"{n}\pi"
                else:
                    sign = "-" if n < 0 else ""
                    abs_n = abs(n)
                    if abs_n == 1:
                        return rf"{sign}\frac{{\pi}}{{{d}}}"
                    else:
                        return rf"{sign}\frac{{{abs_n}\pi}}{{{d}}}"
        return f"{f:g}"
    except Exception:
        return _to_latex(val)


def _check_domain_validity(expr: sp.Expr, var: sp.Symbol, a_val: float, b_val: float, n_samples: int = 401) -> bool:
    """Check that function values are real and finite across the closed interval [a, b]."""
    # 1. Check poles and denominator roots
    denom = sp.denom(expr.rewrite(sp.cos))
    if denom != 1:
        try:
            for r in sp.solve(denom, var):
                if getattr(r, "is_real", False) and a_val <= float(r) <= b_val:
                    return False
        except Exception:
            pass

    # 2. Check all Pow nodes with even roots or negative powers symbolically
    for p in expr.atoms(sp.Pow):
        exp = p.exp
        base = p.base
        # Negative powers: base cannot be zero on [a, b]
        try:
            exp_val = float(exp)
            if exp_val < 0:
                for r in sp.solve(base, var):
                    if getattr(r, "is_real", False) and a_val <= float(r) <= b_val:
                        return False
        except Exception:
            pass

        # Even root check: base must be >= 0 everywhere on [a, b]
        is_even_root = False
        if isinstance(exp, sp.Rational) and exp.q % 2 == 0:
            is_even_root = True
        elif isinstance(exp, (sp.Float, float)):
            try:
                rat = sp.nsimplify(exp)
                if isinstance(rat, sp.Rational) and rat.q % 2 == 0:
                    is_even_root = True
            except Exception:
                pass

        if is_even_root:
            test_pts = [a_val, b_val]
            try:
                for r in sp.solve(base, var):
                    if getattr(r, "is_real", False):
                        rf = float(r)
                        if a_val <= rf <= b_val:
                            test_pts.append(rf)
            except Exception:
                pass

            try:
                db = sp.diff(base, var)
                for r in sp.solve(db, var):
                    if getattr(r, "is_real", False):
                        rf = float(r)
                        if a_val <= rf <= b_val:
                            test_pts.append(rf)
            except Exception:
                pass

            test_pts = sorted(set(test_pts))
            for i in range(len(test_pts)):
                pt = test_pts[i]
                try:
                    bv = float(base.subs(var, pt).evalf())
                    if bv < -1e-12:
                        return False
                except Exception:
                    return False
                if i < len(test_pts) - 1:
                    mid = (test_pts[i] + test_pts[i + 1]) / 2.0
                    try:
                        bv_mid = float(base.subs(var, mid).evalf())
                        if bv_mid < -1e-12:
                            return False
                    except Exception:
                        return False

    # 3. Check logarithms: argument must be strictly positive on [a, b]
    for lg in expr.atoms(sp.log):
        arg = lg.args[0]
        test_pts = [a_val, b_val]
        try:
            for r in sp.solve(arg, var):
                if getattr(r, "is_real", False):
                    rf = float(r)
                    if a_val <= rf <= b_val:
                        return False
        except Exception:
            pass

        try:
            da = sp.diff(arg, var)
            for r in sp.solve(da, var):
                if getattr(r, "is_real", False):
                    rf = float(r)
                    if a_val <= rf <= b_val:
                        test_pts.append(rf)
        except Exception:
            pass

        test_pts = sorted(set(test_pts))
        for i in range(len(test_pts)):
            pt = test_pts[i]
            try:
                av = float(arg.subs(var, pt).evalf())
                if av <= 1e-15:
                    return False
            except Exception:
                return False
            if i < len(test_pts) - 1:
                mid = (test_pts[i] + test_pts[i + 1]) / 2.0
                try:
                    av_mid = float(arg.subs(var, mid).evalf())
                    if av_mid <= 1e-15:
                        return False
                except Exception:
                    return False

    # 4. Vectorized check using numpy lambdify
    try:
        import numpy as np
        import warnings
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            fn = sp.lambdify(var, expr, modules=["numpy", {"real_root": np.cbrt}])
            xs = np.linspace(a_val, b_val, n_samples)
            ys = fn(xs)
            if np.iscomplexobj(ys):
                if np.any(np.abs(np.imag(ys)) > 1e-9):
                    return False
            if not np.all(np.isfinite(ys)) or np.any(np.isnan(ys)):
                return False
            return True
    except Exception:
        pass

    # 5. Pointwise fallback check
    for i in range(n_samples + 1):
        xv = a_val + (b_val - a_val) * i / n_samples
        try:
            val = expr.subs(var, xv).evalf()
            if getattr(val, "is_infinite", False) or val in (sp.zoo, sp.oo, -sp.oo, sp.nan):
                return False
            c = complex(val)
            if abs(c.imag) > 1e-9 or not math.isfinite(c.real) or abs(c.real) > 1e12:
                return False
        except Exception:
            return False
    return True


def _check_extreme_frequency(expr: sp.Expr, var: sp.Symbol, a_val: float, b_val: float) -> bool:
    """Detect if expression oscillates faster than numerical sampling resolution on [a, b]."""
    trig_funcs = (sp.sin, sp.cos, sp.tan, sp.cot, sp.sec, sp.csc)
    atoms = [node for node in expr.atoms(*trig_funcs)]
    for node in atoms:
        arg = node.args[0]
        try:
            d_arg = sp.diff(arg, var)
            test_pts = [a_val, b_val, (a_val + b_val) / 2.0]
            max_d = max(abs(float(d_arg.subs(var, pt).evalf())) for pt in test_pts)
            cycles = max_d / (2.0 * math.pi) * abs(b_val - a_val)
            if cycles > 500.0:
                return True
        except Exception:
            pass
    return False


def _rationalize_floats(expr: sp.Expr) -> sp.Expr:
    """Replace sp.Float atoms with exact sp.Rational values for lossless symbolic integration."""
    if expr is None or not isinstance(expr, sp.Basic) or not expr.has(sp.Float):
        return expr

    def _repl(node):
        try:
            return sp.Rational(str(node))
        except Exception:
            return node

    return expr.replace(lambda n: isinstance(n, sp.Float), _repl)


def _is_approx_root(diff: sp.Expr, var: sp.Symbol, pt: sp.Expr | float, tol: float = 1e-9) -> bool:
    """Return True when diff(pt) is genuinely zero (within numerical tolerance)."""
    try:
        val = diff.subs(var, pt).evalf(30)
        c = complex(val)
        return abs(c.imag) <= 1e-12 and math.isfinite(c.real) and abs(c.real) <= tol
    except Exception:
        return False


def _find_crossings(diff: sp.Expr, a_val: float, b_val: float, var: sp.Symbol = X) -> list[float]:
    """Find intersection points f(x) - g(x) = 0 on open interval (a, b)."""
    roots = []
    # 1. Check polynomial real roots
    try:
        diff_rat = _rationalize_floats(diff)
        if diff_rat.has(sp.Float):
            diff_rat = sp.nsimplify(diff_rat, rational=True)
        poly = sp.Poly(diff_rat, var)
        if poly.is_univariate and poly.degree() >= 1:
            poly_q = poly.set_domain(sp.QQ)
            for r in poly_q.real_roots():
                rf = float(r)
                if a_val < rf < b_val and not any(abs(rf - ex) < 1e-7 for ex in roots):
                    roots.append(rf)
            if roots:
                return sorted(roots)
    except Exception:
        pass

    # 2. Check verified kink/cusp points (origin and zeros of Abs / odd-root arguments)
    if diff.has(sp.real_root) or diff.has(sp.sign) or diff.has(sp.Abs):
        kink_candidates: list[sp.Expr] = [sp.Integer(0)]
        for abs_atom in diff.atoms(sp.Abs):
            try:
                for sol in sp.solve(abs_atom.args[0], var):
                    if getattr(sol, "is_real", False):
                        kink_candidates.append(sol)
            except Exception:
                pass
        for cand in kink_candidates:
            try:
                cf = float(cand.evalf())
            except Exception:
                continue
            if a_val < cf < b_val and not any(abs(cf - ex) < 1e-7 for ex in roots):
                if _is_approx_root(diff, var, cand):
                    roots.append(cf)

    # 3. Dense sign-change scan (supports high-frequency functions and scaled amplitudes)
    n_samples = 2401
    try:
        import numpy as np
        import warnings
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            fn = sp.lambdify(var, diff, modules=["numpy", {"real_root": np.cbrt}])
            xs_np = np.linspace(a_val, b_val, n_samples)
            ys_np = fn(xs_np)
            if np.iscomplexobj(ys_np):
                ys_np = np.real_if_close(ys_np)

            finite_ys = [abs(float(y)) for y in ys_np if math.isfinite(y)]
            y_scale = max(finite_ys) if finite_ys else 0.0

            if y_scale > 0.0:
                for i in range(n_samples - 1):
                    y1 = float(ys_np[i])
                    y2 = float(ys_np[i + 1])
                    x1 = float(xs_np[i])
                    x2 = float(xs_np[i + 1])
                    if not math.isfinite(y1) or not math.isfinite(y2):
                        continue
                    if y1 * y2 < 0.0:
                        xl, xr = x1, x2
                        yl, yr = y1, y2
                        xm = (xl + xr) / 2.0
                        for _ in range(40):
                            xm = (xl + xr) / 2.0
                            try:
                                ym = float(fn(xm))
                            except Exception:
                                break
                            if abs(ym) < 1e-12 * y_scale or (xr - xl) < 1e-9:
                                break
                            if yl * ym <= 0.0:
                                xr, yr = xm, ym
                            else:
                                xl, yl = xm, ym
                        if a_val < xm < b_val and not any(abs(xm - r) < 1e-7 for r in roots):
                            roots.append(xm)
                    elif abs(y1) == 0.0:
                        if a_val < x1 < b_val and not any(abs(x1 - r) < 1e-7 for r in roots):
                            roots.append(x1)
            if roots:
                return sorted(roots)
    except Exception:
        pass

    # Fallback 1,001-point scan with scale-aware bisection
    xs = [a_val + (b_val - a_val) * i / 1000.0 for i in range(1001)]
    ys = []
    for xi in xs:
        try:
            val_y = float(diff.subs(var, xi).evalf())
            ys.append(val_y)
        except Exception:
            ys.append(float("nan"))

    finite_ys_fb = [abs(y) for y in ys if math.isfinite(y)]
    y_scale_fb = max(finite_ys_fb) if finite_ys_fb else 1.0

    for i in range(len(xs) - 1):
        y1, y2 = ys[i], ys[i + 1]
        if math.isnan(y1) or math.isnan(y2):
            continue
        if abs(y1) == 0.0:
            if a_val < xs[i] < b_val and not any(abs(xs[i] - r) < 1e-7 for r in roots):
                roots.append(float(xs[i]))
        elif y1 * y2 < 0.0:
            xl, xr = float(xs[i]), float(xs[i + 1])
            yl, yr = y1, y2
            xm = (xl + xr) / 2.0
            for _ in range(40):
                xm = (xl + xr) / 2.0
                try:
                    ym = float(diff.subs(var, xm).evalf())
                except Exception:
                    break
                if abs(ym) < 1e-12 * y_scale_fb or (xr - xl) < 1e-9:
                    break
                if yl * ym <= 0.0:
                    xr, yr = xm, ym
                else:
                    xl, yl = xm, ym
            if a_val < xm < b_val and not any(abs(xm - r) < 1e-7 for r in roots):
                roots.append(xm)

    return sorted(roots)


def _eval_interval_sign(diff_expr: sp.Expr, var_sym: sp.Symbol, left: sp.Rational, right: sp.Rational) -> int:
    """Evaluate sign of diff_expr on open interval (left, right).

    Returns 1 if strictly positive, -1 if strictly negative, or falls back to testing offsets.
    """
    for fraction in (0.5, 0.25, 0.75, 0.1, 0.9, 0.33, 0.67):
        pt = left + (right - left) * sp.Rational(str(fraction))
        try:
            val_eval = diff_expr.subs(var_sym, pt).evalf(30)
            if val_eval > 0:
                return 1
            elif val_eval < 0:
                return -1
        except Exception:
            pass
    return 1


def _classify_interior_roots(
    diff_expr: sp.Expr,
    var_sym: sp.Symbol,
    a_sp: sp.Rational,
    b_sp: sp.Rational,
    interior_roots: list[sp.Rational],
) -> tuple[list[sp.Rational], list[sp.Rational]]:
    """Classify interior roots into true crossings (sign change) and tangency points (no sign change)."""
    sorted_roots = sorted(set(interior_roots))
    if not sorted_roots:
        return [], []

    z_points = [a_sp] + sorted_roots + [b_sp]
    interval_signs = [
        _eval_interval_sign(diff_expr, var_sym, z_points[i], z_points[i + 1])
        for i in range(len(z_points) - 1)
    ]

    true_crossings = []
    tangent_points = []
    for i, r in enumerate(sorted_roots):
        s_left = interval_signs[i]
        s_right = interval_signs[i + 1]
        if s_left * s_right < 0:
            true_crossings.append(r)
        elif _is_approx_root(diff_expr, var_sym, r, tol=1e-6):
            tangent_points.append(r)

    return true_crossings, tangent_points


def find_curve_intersections(
    f_str: str,
    g_str: str,
    span: tuple[float, float] = (-15.0, 15.0),
    bounds: tuple[float, float] | None = None,
) -> dict:
    """Find all curve intersection points f(x) = g(x) to assist user in selecting bounds.

    Analyzes whether the two curves enclose a naturally bounded region. When valid
    bounds ``(a, b)`` with ``a < b`` are already provided, the message acknowledges
    those bounds instead of asking the user to enter them again.
    """
    try:
        f_raw = _parse_input(f_str)
        g_raw = _parse_input(g_str)
        f_expr = _convert_real_roots(f_raw)
        g_expr = _convert_real_roots(g_raw)
        all_free = f_expr.free_symbols | g_expr.free_symbols
        var_sym = list(all_free)[0] if all_free else X
        v_name = var_sym.name
        diff_expr = sp.expand(f_expr - g_expr)

        # Check if functions are identically equal (e.g. sin(x)^2 and 1-cos(x)^2)
        diff_simplified = None
        try:
            if diff_expr.has(sp.sin, sp.cos, sp.tan, sp.cot, sp.sec, sp.csc):
                diff_simplified = sp.trigsimp(diff_expr)
            else:
                diff_simplified = sp.simplify(diff_expr)
        except Exception:
            diff_simplified = diff_expr

        is_identically_zero = (
            diff_expr.is_zero
            or diff_expr == 0
            or (diff_simplified is not None and (diff_simplified.is_zero or diff_simplified == 0))
        )

        if is_identically_zero:
            return {
                "ok": True,
                "count": -1,
                "roots": [],
                "roots_latex": [],
                "can_enclose_area": False,
                "natural_bounds": None,
                "sub_intervals": [],
                "message": "เส้นโค้งทั้งสองทับกันพอดีทุกจุด (ไม่มีพื้นที่ปิดล้อมระหว่างเส้นโค้ง)",
                "variable": v_name,
                "f_expr": f_expr,
                "g_expr": g_expr,
                "error": None,
            }

        if _check_extreme_frequency(diff_expr, var_sym, span[0], span[1]):
            return {
                "ok": False,
                "count": 0,
                "roots": [],
                "roots_latex": [],
                "can_enclose_area": False,
                "natural_bounds": None,
                "sub_intervals": [],
                "message": "ความถี่ของการแกว่งกวัดสูงเกินขีดจำกัดความละเอียดเชิงตัวเลขของระบบ ไม่สามารถวิเคราะห์จุดตัดได้อย่างแม่นยำ",
                "variable": v_name,
                "f_expr": f_expr,
                "g_expr": g_expr,
                "error": "ความถี่ของการแกว่งกวัดสูงเกินขีดจำกัดความละเอียดเชิงตัวเลขของระบบ ไม่สามารถวิเคราะห์จุดตัดได้อย่างแม่นยำ",
            }

        roots = []
        is_poly = False
        try:
            diff_rat = sp.nsimplify(diff_expr, rational=True)
            poly = sp.Poly(diff_rat, var_sym)
            if poly.is_univariate and poly.degree() >= 1:
                is_poly = True
                poly_q = poly.set_domain(sp.QQ)
                for r in poly_q.real_roots():
                    rf = float(r)
                    if span[0] <= rf <= span[1] and not any(abs(rf - ex) < 1e-7 for ex in roots):
                        roots.append(rf)
        except Exception:
            is_poly = False

        if not is_poly or len(roots) < 2 or diff_expr.has(sp.real_root):
            extra = _find_crossings(diff_expr, span[0], span[1], var=var_sym)
            for r in extra:
                if not any(abs(r - ex) < 1e-7 for ex in roots):
                    roots.append(r)

        roots = sorted(roots)
        roots_latex = [_format_bound_latex(r) for r in roots]
        count = len(roots)

        # Classify detected roots into crossings and tangencies
        roots_sym = [_to_rational_bound(r) for r in roots]
        true_crossings, tangent_pts = _classify_interior_roots(
            diff_expr, var_sym, _to_rational_bound(span[0] - 1.0), _to_rational_bound(span[1] + 1.0), roots_sym
        )
        crossings_count = len(true_crossings)
        tangent_count = len(tangent_pts)
        can_enclose = (crossings_count >= 2)
        natural_bounds = (float(true_crossings[0]), float(true_crossings[-1])) if can_enclose else None
        sub_intervals = [(float(true_crossings[i]), float(true_crossings[i + 1])) for i in range(crossings_count - 1)] if can_enclose else []

        has_valid_bounds = (
            bounds is not None
            and len(bounds) == 2
            and isinstance(bounds[0], (int, float))
            and isinstance(bounds[1], (int, float))
            and math.isfinite(float(bounds[0]))
            and math.isfinite(float(bounds[1]))
            and float(bounds[0]) < float(bounds[1])
        )
        bounds_note = (
            f"ระบบจึงใช้ช่วงที่กำหนด $[{_format_bound_latex(bounds[0])}, {_format_bound_latex(bounds[1])}]$ ในการคำนวณพื้นที่"
            if has_valid_bounds
            else "จำเป็นต้องกำหนดขอบเขต $a$ และ $b$ เพื่อคำนวณพื้นที่ในช่วงที่สนใจ"
        )

        if crossings_count >= 2:
            r_str = ", ".join(f"${v_name} = {_format_bound_latex(rl)}$" for rl in true_crossings)
            msg = f"พบจุดตัด {crossings_count} จุดที่ {r_str} เส้นโค้งทั้งสองตัดกันและปิดล้อมพื้นที่จำกัดได้เอง"
            if tangent_count > 0:
                t_str = ", ".join(f"${v_name} = {_format_bound_latex(tl)}$" for tl in tangent_pts)
                msg += f" (และพบจุดสัมผัสที่ไม่ตัดสลับฝั่งที่ {t_str})"
        elif crossings_count == 1:
            msg = f"พบจุดตัด 1 จุดที่ ${v_name} = {_format_bound_latex(true_crossings[0])}$ เส้นโค้งไม่ได้ปิดล้อมพื้นที่จำกัดด้วยตัวเอง {bounds_note}"
            if tangent_count > 0:
                t_str = ", ".join(f"${v_name} = {_format_bound_latex(tl)}$" for tl in tangent_pts)
                msg += f" (และพบจุดสัมผัสที่ไม่ตัดสลับฝั่งที่ {t_str})"
        elif tangent_count > 0:
            t_str = ", ".join(f"${v_name} = {_format_bound_latex(tl)}$" for tl in tangent_pts)
            msg = f"พบจุดสัมผัส {tangent_count} จุดที่ {t_str} (เส้นโค้งสัมผัสกันแต่ไม่ตัดสลับฝั่ง) จึงไม่เกิดพื้นที่ปิดล้อมด้วยตัวเอง {bounds_note}"
        else:
            msg = f"ไม่พบจุดตัดระหว่างเส้นโค้งทั้งสอง (กราฟไม่ตัดกัน) จึงไม่เกิดพื้นที่ปิดล้อมด้วยตัวเอง {bounds_note}"

        return {
            "ok": True,
            "count": count,
            "roots": roots,
            "roots_latex": roots_latex,
            "can_enclose_area": can_enclose,
            "natural_bounds": natural_bounds,
            "sub_intervals": sub_intervals,
            "message": msg,
            "variable": v_name,
            "f_expr": f_expr,
            "g_expr": g_expr,
            "error": None,
        }
    except Exception as e:
        return {
            "ok": False,
            "count": 0,
            "roots": [],
            "roots_latex": [],
            "can_enclose_area": False,
            "natural_bounds": None,
            "sub_intervals": [],
            "message": f"ไม่สามารถวิเคราะห์จุดตัดได้: {e}",
            "variable": "x",
            "f_expr": None,
            "g_expr": None,
            "error": str(e),
        }


def compute_area_between(f_str: str, g_str: str, a: float, b: float) -> dict:
    """Compute geometric area between curves A = ∫_a^b |f(x) - g(x)| dx with detailed steps."""
    try:
        a_sp = _to_rational_bound(a)
        b_sp = _to_rational_bound(b)
        if a_sp >= b_sp:
            raise ValueError("ขอบล่าง a ต้องน้อยกว่าขอบบน b")

        a_disp = _format_bound_latex(a_sp)
        b_disp = _format_bound_latex(b_sp)

        f_raw = _parse_input(f_str)
        g_raw = _parse_input(g_str)

        f_expr = _convert_real_roots(f_raw)
        g_expr = _convert_real_roots(g_raw)

        all_free = f_expr.free_symbols | g_expr.free_symbols
        if not all_free:
            var_sym = X
        elif len(all_free) == 1:
            var_sym = list(all_free)[0]
        else:
            if any(s.name == "x" for s in all_free):
                var_sym = [s for s in all_free if s.name == "x"][0]
            else:
                var_sym = sorted(all_free, key=lambda s: s.name)[0]
            extra = all_free - {var_sym}
            if extra:
                raise ValueError(f"พบตัวแปรมากกว่า 1 ตัวแปรในสมการ: {all_free} (กรุณาใช้ตัวแปรเดียวกันสำหรับ f และ g)")

        v_lat = _to_latex(var_sym)
        # Expand difference expression without factoring for clear readability
        diff_expr = sp.expand(f_expr - g_expr)
        f_exact = _rationalize_floats(f_expr)
        g_exact = _rationalize_floats(g_expr)
        diff_exact = sp.expand(f_exact - g_exact)

        # Check if functions are identically equal (e.g. sin(x)^2 and 1-cos(x)^2)
        diff_simplified = None
        try:
            if diff_expr.has(sp.sin, sp.cos, sp.tan, sp.cot, sp.sec, sp.csc):
                diff_simplified = sp.trigsimp(diff_expr)
            else:
                diff_simplified = sp.simplify(diff_expr)
        except Exception:
            diff_simplified = diff_expr

        is_identically_zero = (
            diff_expr.is_zero
            or diff_expr == 0
            or (diff_simplified is not None and (diff_simplified.is_zero or diff_simplified == 0))
        )

        if is_identically_zero:
            return {
                "ok": True,
                "result": 0.0,
                "latex": f"A = \\int_{{{a_disp}}}^{{{b_disp}}} |{_to_latex(diff_expr, order='none')}| \\, d{v_lat} = 0",
                "steps": [
                    f"กำหนดฟังก์ชัน: $f({v_lat}) = {_to_latex(f_raw, order='none')}, \\quad g({v_lat}) = {_to_latex(g_raw, order='none')}$ บนช่วง $[{a_disp}, {b_disp}]$",
                    f"เส้นโค้งทั้งสองทับกันพอดีทั่วทั้งช่วง: $f({v_lat}) - g({v_lat}) = 0$",
                    "พื้นที่ระหว่างเส้นโค้ง: $A = 0$",
                ],
                "expr": diff_expr,
                "f_expr": f_expr,
                "g_expr": g_expr,
                "crossings": [],
                "error": None,
                "variable": str(var_sym.name),
            }

        # Validate domain on closed interval [a, b] (must be real and finite throughout)
        if not _check_domain_validity(f_expr, var_sym, float(a_sp), float(b_sp)) or \
           not _check_domain_validity(g_expr, var_sym, float(a_sp), float(b_sp)):
            raise ValueError("ไม่สามารถคำนวณพื้นที่ได้เนื่องจากฟังก์ชันไม่อยู่ในโดเมนของจำนวนจริง หรือมีจุดไม่ต่อเนื่องแบบอนันต์บนช่วงที่กำหนด")

        # Check extreme high-frequency oscillation (aliasing beyond numerical resolution)
        if _check_extreme_frequency(diff_expr, var_sym, float(a_sp), float(b_sp)):
            raise ValueError("ความถี่ของการแกว่งกวัดสูงเกินขีดจำกัดความละเอียดเชิงตัวเลขของระบบ ไม่สามารถคำนวณพื้นที่ได้อย่างแม่นยำ")

        # Check extremely small difference / numerical precision limit
        xs_check = [float(a_sp) + (float(b_sp) - float(a_sp)) * i / 100.0 for i in range(101)]
        finite_vals = []
        for x_c in xs_check:
            try:
                v = float(diff_expr.subs(var_sym, x_c).evalf())
                if math.isfinite(v):
                    finite_vals.append(abs(v))
            except Exception:
                pass
        max_diff_scale = max(finite_vals) if finite_vals else 0.0

        # -------------------------------------------------------------
        # Find all intersection points f(x) - g(x) = 0 on open interval (a, b)
        # -------------------------------------------------------------
        interior_roots_sym = []
        is_poly = False
        try:
            diff_rat = diff_exact
            if diff_rat.has(sp.Float):
                diff_rat = sp.nsimplify(diff_rat, rational=True)
            poly = sp.Poly(diff_rat, var_sym)
            if poly.is_univariate and poly.degree() >= 1:
                is_poly = True
                poly_q = poly.set_domain(sp.QQ)
                interior_roots_sym = [r for r in poly_q.real_roots() if a_sp < r < b_sp]
        except Exception:
            is_poly = False

        if 0.0 < max_diff_scale < 1e-15 and not is_poly:
            raise ValueError(
                "ข้อจำกัดของระบบ: ผลต่างระหว่างสองฟังก์ชันมีขนาดเล็กมากจนเข้าใกล้ระดับความคลาดเคลื่อนของการคำนวณทศนิยม "
                "(floating-point precision limit) ระบบไม่สามารถยืนยันตำแหน่งจุดตัดและการแบ่งช่วงย่อยได้อย่างแน่นอน"
            )

        if not is_poly or not interior_roots_sym or diff_expr.has(sp.real_root):
            float_roots = _find_crossings(diff_expr, float(a_sp), float(b_sp), var=var_sym)
            for r in float_roots:
                if not any(abs(float(ir) - r) < 1e-7 for ir in interior_roots_sym):
                    interior_roots_sym.append(_to_rational_bound(r))

        # Classify interior roots into true crossings (sign change) and tangency points (no sign change)
        true_crossings_sym, tangent_points_sym = _classify_interior_roots(
            diff_expr, var_sym, a_sp, b_sp, interior_roots_sym
        )

        if len(true_crossings_sym) > 500:
            raise ValueError("ความถี่ของการแกว่งกวัดสูงเกินขีดจำกัดความละเอียดเชิงตัวเลขของระบบ ไม่สามารถคำนวณพื้นที่ได้อย่างแม่นยำ")

        # Definite integral subintervals are split strictly at true crossings
        cuts = [a_sp] + sorted(set(true_crossings_sym)) + [b_sp]
        crossings_float = [float(r) for r in true_crossings_sym]
        tangent_points_float = [float(r) for r in tangent_points_sym]

        sub_steps = []
        total_area = sp.S.Zero
        piece_areas = []

        # Precompute antiderivative once using exact rational coefficients to prevent catastrophic cancellation
        antideriv_f_minus_g = None
        try:
            anti_cand = sp.integrate(diff_exact, var_sym)
            if not anti_cand.has(sp.Integral):
                antideriv_f_minus_g = anti_cand
        except Exception:
            antideriv_f_minus_g = None

        for i, (left, right) in enumerate(zip(cuts, cuts[1:]), start=1):
            left_disp = _format_bound_latex(left)
            right_disp = _format_bound_latex(right)
            sign_interval = _eval_interval_sign(diff_exact, var_sym, left, right)
            is_pos = (sign_interval >= 0)

            if is_pos:
                integrand = sp.expand(f_expr - g_expr)
                integrand_exact = diff_exact
                curve_order_desc = f"$f({v_lat}) \\geq g({v_lat})$ (เส้นโค้ง $f$ อยู่บน $g$)"
                antideriv = antideriv_f_minus_g
            else:
                integrand = sp.expand(g_expr - f_expr)
                integrand_exact = -diff_exact
                curve_order_desc = f"$g({v_lat}) \\geq f({v_lat})$ (เส้นโค้ง $g$ อยู่บน $f$ จึงใช้ $g - f$)"
                antideriv = -antideriv_f_minus_g if antideriv_f_minus_g is not None else None

            piece_integral = None
            if antideriv is not None:
                try:
                    piece_integral = antideriv.subs(var_sym, right) - antideriv.subs(var_sym, left)
                except Exception:
                    piece_integral = None

            if piece_integral is None or piece_integral.has(sp.Integral) or not (
                getattr(piece_integral, "is_real", False) and getattr(piece_integral, "is_finite", False)
            ):
                piece_integral = sp.integrate(integrand_exact, (var_sym, left, right))
                if piece_integral.has(sp.Integral) or not (
                    getattr(piece_integral, "is_real", False) and getattr(piece_integral, "is_finite", False)
                ):
                    piece_integral = sp.Integral(integrand_exact, (var_sym, left, right)).evalf(30)

            try:
                num_val = complex(piece_integral.evalf(30))
                if abs(num_val.imag) > 1e-9:
                    raise ValueError("ผลการหาปริพันธ์ไม่เป็นจำนวนจริง (ฟังก์ชันอยู่นอกโดเมนของจำนวนจริง)")
            except ValueError:
                raise
            except Exception:
                pass

            piece_area = abs(piece_integral)
            total_area += piece_area
            piece_areas.append(piece_area)

            if len(cuts) <= 9 or i <= 3 or i == len(cuts) - 1:
                piece_float = float(piece_area.evalf(30) if hasattr(piece_area, "evalf") else piece_area)
                piece_disp = _format_evaluated_value(piece_area, piece_float)
                if antideriv is None:
                    antideriv = sp.integrate(integrand, var_sym)
                if not antideriv.has(sp.Integral):
                    antideriv = _simplify_piecewise_on_interval(antideriv, var_sym, float(left), float(right))
                    anti_lat = _to_latex(antideriv, order="none")
                    sub_steps.append(
                        f"ช่วงย่อยที่ {i} $[{left_disp}, {right_disp}]$ ({curve_order_desc}):\n"
                        f"A_{i} = \\int_{{{left_disp}}}^{{{right_disp}}} \\left({_to_latex(integrand, order='none')}\\right) \\, d{v_lat} = \\left[ {anti_lat} \\right]_{{{left_disp}}}^{{{right_disp}}} = {piece_disp}"
                    )
                else:
                    sub_steps.append(
                        f"ช่วงย่อยที่ {i} $[{left_disp}, {right_disp}]$ ({curve_order_desc}):\n"
                        f"A_{i} = \\int_{{{left_disp}}}^{{{right_disp}}} \\left({_to_latex(integrand, order='none')}\\right) \\, d{v_lat} = {piece_disp}"
                    )
            elif i == 4 and len(cuts) > 9:
                sub_steps.append(f"... (คำนวณช่วงย่อยที่ 4 ถึง {len(cuts) - 2} ในลักษณะเดียวกัน) ...")

        res_float = float(total_area.evalf(30) if hasattr(total_area, "evalf") else total_area)
        total_disp = _format_evaluated_value(total_area, res_float)

        # -------------------------------------------------------------
        # Build steps according to Universal Step Contract
        # -------------------------------------------------------------
        if crossings_float:
            num_sub = len(cuts) - 1
            if num_sub <= 3:
                sub_sum_sym = " + ".join(
                    f"\\int_{{{_format_bound_latex(cuts[i])}}}^{{{_format_bound_latex(cuts[i+1])}}} (f_{{\\text{{บน}}}} - f_{{\\text{{ล่าง}}}}) \\, d{v_lat}"
                    for i in range(num_sub)
                )
            else:
                sub_sum_sym = f"\\sum_{{i=1}}^{{{num_sub}}} \\int_{{x_{{i}}}}^{{x_{{i+1}}}} (f_{{\\text{{บน}}}} - f_{{\\text{{ล่าง}}}}) \\, d{v_lat}"

            formula_step = (
                f"ตั้งสูตรหาพื้นที่:\n"
                f"A = {sub_sum_sym}\n"
                f"(เนื่องจากเส้นโค้งตัดกันภายในช่วง จึงแบ่งเป็น {num_sub} ช่วงย่อยและนำฟังก์ชันบนลบฟังก์ชันล่างในแต่ละช่วงย่อย)"
            )
            latex_ans = f"A = {sub_sum_sym} = {total_disp}"
        else:
            sign_interval = _eval_interval_sign(diff_expr, var_sym, a_sp, b_sp)
            is_top = (sign_interval >= 0)
            if is_top:
                reason = (
                    f"(เส้นโค้ง $f$ อยู่เหนือหรือสัมผัส $g$ ตลอดช่วง จึงคำนวณ $|f({v_lat}) - g({v_lat})| = f({v_lat}) - g({v_lat})$)"
                    if tangent_points_float
                    else f"(เส้นโค้ง $f$ อยู่เหนือ $g$ ตลอดช่วง จึงคำนวณ $|f({v_lat}) - g({v_lat})| = f({v_lat}) - g({v_lat})$)"
                )
                formula_step = (
                    f"ตั้งสูตรหาพื้นที่:\n"
                    f"A = \\int_{{{a_disp}}}^{{{b_disp}}} [f({v_lat}) - g({v_lat})] \\, d{v_lat}\n"
                    f"{reason}"
                )
                latex_ans = f"A = \\int_{{{a_disp}}}^{{{b_disp}}} \\left[{_to_latex(f_raw, order='none')} - ({_to_latex(g_raw, order='none')})\\right] \\, d{v_lat} = {total_disp}"
            else:
                reason = (
                    f"(เส้นโค้ง $g$ อยู่เหนือหรือสัมผัส $f$ ตลอดช่วง จึงคำนวณ $|f({v_lat}) - g({v_lat})| = g({v_lat}) - f({v_lat})$)"
                    if tangent_points_float
                    else f"(เส้นโค้ง $g$ อยู่เหนือ $f$ ตลอดช่วง จึงคำนวณ $|f({v_lat}) - g({v_lat})| = g({v_lat}) - f({v_lat})$)"
                )
                formula_step = (
                    f"ตั้งสูตรหาพื้นที่:\n"
                    f"A = \\int_{{{a_disp}}}^{{{b_disp}}} [g({v_lat}) - f({v_lat})] \\, d{v_lat}\n"
                    f"{reason}"
                )
                latex_ans = f"A = \\int_{{{a_disp}}}^{{{b_disp}}} \\left[{_to_latex(g_raw, order='none')} - ({_to_latex(f_raw, order='none')})\\right] \\, d{v_lat} = {total_disp}"

        steps = [
            f"กำหนดฟังก์ชันและช่วงที่พิจารณา: บนช่วง $[{a_disp}, {b_disp}]$\nf({v_lat}) = {_to_latex(f_raw, order='none')}, \\quad g({v_lat}) = {_to_latex(g_raw, order='none')}",
            formula_step,
            f"หาผลต่างของฟังก์ชัน:\nf({v_lat}) - g({v_lat}) = {_to_latex(diff_expr, order='none')}",
        ]

        if crossings_float:
            roots_str = ", ".join(f"${v_lat} = {_format_bound_latex(r)}$" for r in true_crossings_sym)
            if tangent_points_sym:
                tang_str = ", ".join(f"${v_lat} = {_format_bound_latex(r)}$" for r in tangent_points_sym)
                note_tang = f" (และพบจุดสัมผัสที่ไม่ตัดสลับฝั่งที่ {tang_str})"
            else:
                note_tang = ""
            steps.append(
                f"หาจุดตัดของเส้นโค้ง: แก้สมการ $f({v_lat}) - g({v_lat}) = 0$ พบจุดตัดสลับฝั่งภายในช่วงที่ {roots_str}{note_tang} "
                f"จึงแบ่งการคำนวณออกเป็น {len(cuts) - 1} ช่วงย่อยเพื่อนำฟังก์ชันบนลบฟังก์ชันล่างในแต่ละช่วง"
            )
            steps.extend(sub_steps)
            # Sum all sub-interval areas
            if len(cuts) <= 9:
                sum_str = " + ".join(f"A_{i}" for i in range(1, len(cuts)))
                pieces_val_str = " + ".join(f"{_format_evaluated_value(p, float(p.evalf()))}" for p in piece_areas)
                steps.append(
                    f"รวมพื้นที่ทุกช่วงย่อย:\nA = {sum_str} = {pieces_val_str} = {total_disp}"
                )
            else:
                sum_str = f"A_1 + A_2 + A_3 + \\dots + A_{{{len(cuts)-1}}}"
                first_vals = " + ".join(f"{_format_evaluated_value(piece_areas[k], float(piece_areas[k].evalf()))}" for k in range(3))
                last_val = f"{_format_evaluated_value(piece_areas[-1], float(piece_areas[-1].evalf()))}"
                steps.append(
                    f"รวมพื้นที่ทุกช่วงย่อย:\nA = {sum_str} = {first_vals} + \\dots + {last_val} = {total_disp}"
                )
        else:
            # No interior crossings
            sign_interval = _eval_interval_sign(diff_expr, var_sym, a_sp, b_sp)
            is_pos = (sign_interval >= 0)
            if is_pos:
                integrand = sp.expand(f_expr - g_expr)
                if tangent_points_float:
                    tang_str = ", ".join(f"${v_lat} = {_format_bound_latex(r)}$" for r in tangent_points_sym)
                    steps.append(
                        f"ตรวจสอบฟังก์ชันบน-ล่างและหาจุดตัด: แก้สมการ $f({v_lat}) - g({v_lat}) = 0$ พบจุดสัมผัสที่ {tang_str} "
                        f"โดยเส้นโค้งสัมผัสกันแต่ไม่ตัดสลับฝั่ง ทำให้ $f({v_lat}) \\geq g({v_lat})$ ตลอดช่วง "
                        f"จึงไม่ต้องแบ่งช่วงย่อย และคำนวณปริพันธ์เส้นบนลบเส้นล่าง: $f({v_lat}) - g({v_lat}) = {_to_latex(integrand, order='none')}$"
                    )
                else:
                    steps.append(
                        f"ตรวจสอบฟังก์ชันบน-ล่างและหาจุดตัด: แก้สมการ $f({v_lat}) - g({v_lat}) = 0$ ไม่พบจุดตัดภายในช่วงเปิด $({a_disp}, {b_disp})$ "
                        f"โดยบนช่วงนี้ $f({v_lat}) \\geq g({v_lat})$ (กราฟ $f$ อยู่เหนือ $g$ ตลอดช่วง) "
                        f"จึงคำนวณปริพันธ์เส้นบนลบเส้นล่าง: $f({v_lat}) - g({v_lat}) = {_to_latex(integrand, order='none')}$"
                    )
            else:
                integrand = sp.expand(g_expr - f_expr)
                if tangent_points_float:
                    tang_str = ", ".join(f"${v_lat} = {_format_bound_latex(r)}$" for r in tangent_points_sym)
                    steps.append(
                        f"ตรวจสอบฟังก์ชันบน-ล่างและหาจุดตัด: แก้สมการ $f({v_lat}) - g({v_lat}) = 0$ พบจุดสัมผัสที่ {tang_str} "
                        f"โดยเส้นโค้งสัมผัสกันแต่ไม่ตัดสลับฝั่ง ทำให้ $g({v_lat}) \\geq f({v_lat})$ ตลอดช่วง "
                        f"จึงไม่ต้องแบ่งช่วงย่อย และคำนวณปริพันธ์เส้นบนลบเส้นล่าง: $g({v_lat}) - f({v_lat}) = {_to_latex(integrand, order='none')}$"
                    )
                else:
                    steps.append(
                        f"ตรวจสอบฟังก์ชันบน-ล่างและหาจุดตัด: แก้สมการ $f({v_lat}) - g({v_lat}) = 0$ ไม่พบจุดตัดภายในช่วงเปิด $({a_disp}, {b_disp})$ "
                        f"โดยบนช่วงนี้ $g({v_lat}) \\geq f({v_lat})$ (เส้นโค้ง $g$ อยู่เหนือ $f$ ตลอดช่วง) "
                        f"จึงคำนวณปริพันธ์เส้นบนลบเส้นล่าง: $g({v_lat}) - f({v_lat}) = {_to_latex(integrand, order='none')}$"
                    )

            antideriv = sp.integrate(integrand, var_sym)
            if not antideriv.has(sp.Integral):
                antideriv = _simplify_piecewise_on_interval(antideriv, var_sym, float(a_sp), float(b_sp))
                anti_lat = _to_latex(antideriv, order="none")
                steps.append(
                    f"คำนวณปริพันธ์บนช่วง:\nA = \\int_{{{a_disp}}}^{{{b_disp}}} \\left({_to_latex(integrand, order='none')}\\right) \\, d{v_lat} = \\left[ {anti_lat} \\right]_{{{a_disp}}}^{{{b_disp}}} = {total_disp}"
                )
            else:
                steps.append(
                    f"คำนวณปริพันธ์บนช่วง:\nA = \\int_{{{a_disp}}}^{{{b_disp}}} \\left({_to_latex(integrand, order='none')}\\right) \\, d{v_lat} = {total_disp}"
                )

        if total_disp == f"{res_float:.6g}" or total_disp == str(int(round(res_float))):
            steps.append(
                f"สรุปผลลัพธ์: พื้นที่รวม $A = {total_disp}$ ตารางหน่วย"
            )
        else:
            steps.append(
                f"สรุปผลลัพธ์: พื้นที่รวม $A = {total_disp} \\approx {res_float:.6g}$ ตารางหน่วย"
            )

        return {
            "ok": True,
            "result": res_float,
            "latex": latex_ans,
            "steps": steps,
            "expr": diff_expr,
            "f_expr": f_expr,
            "g_expr": g_expr,
            "crossings": crossings_float,
            "touch_points": tangent_points_float,
            "error": None,
            "variable": str(var_sym.name),
        }
    except ValueError as e:
        return {
            "ok": False,
            "result": None,
            "latex": "",
            "steps": [],
            "expr": None,
            "f_expr": None,
            "g_expr": None,
            "crossings": [],
            "error": str(e),
        }
    except Exception as e:
        return {
            "ok": False,
            "result": None,
            "latex": "",
            "steps": [],
            "expr": None,
            "f_expr": None,
            "g_expr": None,
            "crossings": [],
            "error": f"ไม่สามารถคำนวณได้: {e}",
        }
