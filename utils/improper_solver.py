"""utils/improper_solver.py: Improper Integrals solver.

Computes improper integrals via limits, checking convergence/divergence.
Supports infinite intervals [a, oo), (-oo, b], (-oo, oo) and singularities at endpoints and interior points
following the Universal Step Contract.
"""
import math
import re
import sys
import sympy as sp
from sympy.calculus.accumulationbounds import AccumulationBounds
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

from utils.sympy_solver import (
    TRIG_FUNCTION_ALIASES,
    _clean_calculus_input,
    _get_variable,
    sanitize_math_input,
)

LOCAL_MATH_DICT = {
    "e": sp.E,
    "E": sp.E,
    "pi": sp.pi,
    "ln": sp.log,
    "inf": sp.oo,
    "infinity": sp.oo,
    "oo": sp.oo,
    **TRIG_FUNCTION_ALIASES,
}

X = sp.Symbol("x")


def _to_latex(sym_obj) -> str:
    lat = sp.latex(sym_obj, inv_trig_style="full")
    lat = lat.replace(r"\log", r"\ln")
    lat = re.sub(r"\\operatorname\{a(sin|cos|tan)\}", r"\\arc\1", lat)
    lat = re.sub(r"\\operatorname\{arc(cot|sec|csc)\}", r"\\arc\1", lat)
    lat = re.sub(r"(?<![a-zA-Z\\])a(sin|cos|tan)(?=\s*[\(\{\[_0-9]|\b)", r"\\arc\1", lat)
    return lat


def _to_real_roots(e: sp.Expr) -> sp.Expr:
    """Convert odd-degree roots of negative numbers to real values (e.g. (-1)**(1/3) -> -1)."""
    if e is None or not isinstance(e, sp.Basic):
        return e

    def repl(node):
        if node.is_Pow and node.exp.is_Rational and node.exp.q % 2 == 1:
            base = node.base
            exp = node.exp
            if base.is_number and base.is_negative:
                return (-1) ** exp.p * sp.Pow(-base, exp)
        return node

    return e.replace(lambda a: a.is_Pow, repl)


def _parse_input(expr_str: str) -> sp.Expr:
    clean = (expr_str or "").strip()
    if not clean:
        raise ValueError("กรุณาระบุฟังก์ชันที่ต้องการคำนวณ")
    clean = sanitize_math_input(clean)
    try:
        parsed = parse_expr(clean, transformations=TRANSFORMATIONS, local_dict=LOCAL_MATH_DICT)
    except Exception as exc:
        raise ValueError(
            "รูปแบบสมการไม่ถูกต้อง กรุณาตรวจสอบวงเล็บ เครื่องหมายคูณ หรือชื่อฟังก์ชัน (เช่น 1/x**2, 1/sqrt(x), exp(-x))"
        ) from exc
    if not isinstance(parsed, sp.Basic):
        raise ValueError("รูปแบบสมการไม่ถูกต้อง กรุณาตรวจสอบนิพจน์อีกครั้ง")
    try:
        parsed = sp.nsimplify(parsed, rational=True)
    except Exception:
        pass
    return parsed


def _classify_improper(res_val: sp.Expr) -> str:
    """Improper-integral status: finite, divergent, unsupported, error."""
    if res_val is None or res_val.has(sp.Integral):
        return "unsupported"
    if res_val is sp.nan or res_val.has(sp.zoo, sp.nan):
        return "divergent"
    if isinstance(res_val, AccumulationBounds):
        return "divergent"
    if res_val.has(sp.oo, -sp.oo):
        return "divergent"
    res_real = _to_real_roots(res_val)
    if getattr(res_real, "is_finite", False) is True and getattr(res_real, "is_real", False) is True:
        return "finite"
    # Special values such as Si(1) carry no is_finite flag, but a finite real
    # numeric value still proves convergence.
    if _safe_float(res_real) is not None:
        return "finite"
    return "unsupported"


def _safe_float(value: sp.Expr):
    """Real float value of a SymPy expression, or None when it is not finite/real."""
    if value is None:
        return None
    try:
        real_val = _to_real_roots(value)
        numeric = complex(real_val.evalf(15))
    except Exception:
        return None
    if abs(numeric.imag) > 1e-12 or not math.isfinite(numeric.real):
        return None
    return float(numeric.real)


def _get_antiderivative(expr: sp.Expr, var: sp.Symbol) -> sp.Expr | None:
    """Find elementary antiderivative without Piecewise or Meijer G using manualintegrate first."""
    try:
        from sympy.integrals.manualintegrate import manualintegrate
        anti = manualintegrate(expr, var)
        if anti is not None and not anti.has(sp.Integral) and not anti.has(sp.meijerg) and not anti.has(sp.Piecewise):
            return _abs_logs(_to_real_roots(anti))
    except Exception:
        pass
    try:
        anti = sp.integrate(expr, var)
        if anti is not None and anti.has(sp.Piecewise):
            try:
                pos_sym = sp.Symbol("_pos_x", positive=True)
                anti_pos = sp.integrate(expr.subs(var, pos_sym), pos_sym).subs(pos_sym, var)
                if anti_pos is not None and not anti_pos.has(sp.Piecewise):
                    anti = anti_pos
            except Exception:
                pass
        if anti is not None and not anti.has(sp.Integral) and not anti.has(sp.meijerg) and not anti.has(sp.Piecewise):
            return _abs_logs(_to_real_roots(anti))
    except Exception:
        pass
    return None


def _format_approx_eq(val_tex: str, num_val: float | None, val_expr: sp.Expr | None = None) -> str:
    """Format exact value and optional approx float string without redundant approximations like 1 approx 1."""
    if num_val is None:
        return val_tex
    num_str = f"{num_val:.6g}"
    if val_expr is not None:
        from utils.special_functions import special_functions_in
        if special_functions_in(val_expr):
            return f"\\approx {num_str}"
    if val_tex == num_str or (val_tex.isdigit() and str(int(num_val)) == val_tex):
        return val_tex
    try:
        if abs(float(val_tex) - num_val) < 1e-12:
            return val_tex
    except Exception:
        pass
    return f"{val_tex} \\approx {num_str}"


def _format_part_outcome(status: str, part_val) -> str:
    """Format step explanation for a single-sided improper branch in proper Thai math terminology."""
    if status == "finite":
        val_tex = _to_latex(part_val)
        return f"ลู่เข้าสู่ค่าจริงจำกัด เท่ากับ ${val_tex}$"
    elif status == "divergent":
        if part_val == sp.oo:
            return r"ลู่ออก (Diverges สู่ $+\infty$)"
        if part_val == -sp.oo:
            return r"ลู่ออก (Diverges สู่ $-\infty$)"
        if isinstance(part_val, AccumulationBounds):
            return "ลู่ออก (Diverges แบบแกว่งกวัด)"
        return "ลู่ออก (Diverges)"
    return "ไม่สามารถสรุปค่าได้"


def _resolve_divergent_limit(
    res_val,
    diff_t: sp.Expr | None,
    t_sym: sp.Symbol,
    target: sp.Expr,
    direction: str | None = None,
):
    """Determine the signed infinite limit (oo, -oo, AccumulationBounds, etc.) for a divergent branch."""
    if res_val in (sp.oo, -sp.oo) or isinstance(res_val, AccumulationBounds):
        return res_val
    if diff_t is not None and not diff_t.has(sp.Integral):
        try:
            lim_val = (
                sp.limit(diff_t, t_sym, target, direction)
                if direction is not None
                else sp.limit(diff_t, t_sym, target)
            )
            if lim_val in (sp.oo, -sp.oo) or isinstance(lim_val, AccumulationBounds):
                return lim_val
        except Exception:
            pass
    return res_val


def _format_divergent_limit_rhs(lim_val) -> str:
    """Format the right-hand side of a divergent limit equation accurately."""
    if lim_val == sp.oo:
        return r"+\infty"
    if lim_val == -sp.oo:
        return r"-\infty"
    if isinstance(lim_val, AccumulationBounds):
        return r"\text{ลิมิตหาค่าไม่ได้ (แกว่งกวัด)}"
    return r"\text{ไม่ลู่เข้าสู่ค่าจำกัด}"


def _simplify_improper_value(val: sp.Expr) -> sp.Expr:
    """Simplify finite exact improper-integral results into clean real textbook form."""
    if val is None or not isinstance(val, sp.Basic):
        return val
    res = _to_real_roots(val)

    def _clean_neg_log(node):
        if node.is_Mul and node.args[0] == -1 and len(node.args) == 2 and isinstance(node.args[1], sp.log):
            arg = node.args[1].args[0]
            try:
                f_arg = float(arg.evalf())
                if 0 < f_arg < 1:
                    inv = sp.radsimp(sp.Integer(1) / arg)
                    if not inv.is_Pow or inv.exp != -1:
                        return sp.log(inv)
            except Exception:
                pass
        return node

    def _log_to_acosh(node):
        if isinstance(node, sp.log):
            arg = sp.simplify(node.args[0])
            # Recognize log(a + sqrt(a^2 - 1)) = acosh(a) for rational a > 1
            if arg.is_Add and len(arg.args) == 2:
                a_part, b_part = arg.args
                if b_part.is_Rational and not a_part.is_Rational:
                    a_part, b_part = b_part, a_part
                if a_part.is_Rational and a_part > 1:
                    try:
                        if sp.simplify(b_part**2 - (a_part**2 - 1)) == 0 and float(b_part.evalf()) > 0:
                            return sp.acosh(a_part)
                    except Exception:
                        pass
        return node

    try:
        res = res.replace(lambda n: n.is_Mul, _clean_neg_log)
        res = sp.simplify(res)
        res = res.replace(lambda n: isinstance(n, sp.log), _log_to_acosh)
        res = sp.simplify(res)
    except Exception:
        pass
    return res


def _resolve_abs_on_interval(expr: sp.Expr, var: sp.Symbol, left: sp.Expr, right: sp.Expr) -> sp.Expr:
    """Replace Abs(arg) with +arg or -arg on open interval (left, right) when arg has constant sign there."""
    if not expr.has(sp.Abs):
        return expr
    try:
        mid = (left + right) / 2
        left_f = float(left.evalf())
        right_f = float(right.evalf())
    except Exception:
        return expr

    def _repl_abs(node):
        arg = node.args[0]
        try:
            # Ensure arg has no real root strictly inside (left, right)
            sols = sp.solve(arg, var)
            for s in sols:
                if getattr(s, "is_real", False):
                    sf = float(s.evalf())
                    if left_f + 1e-12 < sf < right_f - 1e-12:
                        return node
            mid_val = float(arg.subs(var, mid).evalf())
            if mid_val > 0:
                return arg
            if mid_val < 0:
                return -arg
        except Exception:
            pass
        return node

    try:
        return expr.replace(lambda n: isinstance(n, sp.Abs), _repl_abs)
    except Exception:
        return expr


def _evaluate_one_sided_piece(
    expr: sp.Expr,
    var_sym: sp.Symbol,
    left: sp.Expr,
    right: sp.Expr,
    singular_side: str | None,
    shared_antideriv: sp.Expr | None = None,
) -> tuple[str, sp.Expr | None]:
    """Evaluate an atomic subinterval [left, right] with at most one endpoint singularity."""
    piece_expr = _resolve_abs_on_interval(expr, var_sym, left, right)
    antideriv = shared_antideriv if (piece_expr == expr and shared_antideriv is not None) else _get_antiderivative(piece_expr, var_sym)
    if antideriv is None:
        try:
            cand = _abs_logs(sp.integrate(piece_expr, var_sym))
            if cand is not None and not cand.has(sp.Integral, sp.Piecewise, sp.meijerg):
                antideriv = cand
        except Exception:
            antideriv = None

    part_val = None
    part_status = "unsupported"

    if antideriv is not None and not antideriv.has(sp.Integral, sp.Piecewise, sp.meijerg):
        try:
            if singular_side == "right":
                t_sym = sp.Symbol("t", real=True)
                f_left = _to_real_roots(antideriv.subs(var_sym, left))
                f_t = antideriv.subs(var_sym, t_sym)
                cand = _to_real_roots(sp.limit(f_t - f_left, t_sym, right, "-"))
            elif singular_side == "left":
                s_sym = sp.Symbol("s", real=True)
                f_right = _to_real_roots(antideriv.subs(var_sym, right))
                f_s = antideriv.subs(var_sym, s_sym)
                cand = _to_real_roots(sp.limit(f_right - f_s, s_sym, left, "+"))
            else:
                f_right = _to_real_roots(antideriv.subs(var_sym, right))
                f_left = _to_real_roots(antideriv.subs(var_sym, left))
                cand = _to_real_roots(f_right - f_left)
            st = _classify_improper(cand)
            if st != "unsupported":
                part_val = _simplify_improper_value(cand) if st == "finite" else cand
                part_status = st
        except Exception:
            part_status = "unsupported"

    if part_status == "unsupported":
        try:
            cand = _to_real_roots(sp.integrate(piece_expr, (var_sym, left, right)))
            st = _classify_improper(cand)
            part_status = st
            part_val = _simplify_improper_value(cand) if st == "finite" else cand
        except Exception:
            part_status = "unsupported"
            part_val = None

    return part_status, part_val


def _parse_bound(val: float | int | str | sp.Expr | None, is_upper: bool = False) -> sp.Expr:
    if val is None:
        return sp.oo if is_upper else -sp.oo
    if isinstance(val, (int, float)):
        if not math.isfinite(float(val)):
            return sp.oo if float(val) > 0 else -sp.oo
        return sp.Rational(str(val))
    if isinstance(val, sp.Expr):
        parsed = val
    else:
        s = str(val).strip()
        if not s:
            raise ValueError("กรุณากรอกขอบเขตการหาปริพันธ์ให้ครบถ้วน (เช่น ตัวเลข, pi หรือ -inf / inf)")
        s_low = s.replace("\u2212", "-").replace("\u2013", "-").lower().replace(" ", "")
        if s_low in ("inf", "+inf", "oo", "+oo", "infinity", "+infinity", "∞", "+∞"):
            return sp.oo
        if s_low in ("-inf", "-oo", "-infinity", "-∞"):
            return -sp.oo
        s = sanitize_math_input(s)
        try:
            parsed = parse_expr(s, transformations=TRANSFORMATIONS, local_dict=LOCAL_MATH_DICT)
        except Exception as exc:
            raise ValueError(
                f"รูปแบบขอบเขต '{s}' ไม่ถูกต้อง กรุณากรอกตัวเลข สัญลักษณ์ (เช่น pi, e) หรือ -inf / inf"
            ) from exc
    if parsed in (sp.oo, -sp.oo):
        return parsed
    if not isinstance(parsed, sp.Basic) or getattr(parsed, "free_symbols", set()):
        raise ValueError(
            f"รูปแบบขอบเขต '{val}' ไม่ถูกต้อง กรุณากรอกตัวเลข สัญลักษณ์ (เช่น pi, e) หรือ -inf / inf"
        )
    try:
        c = complex(parsed.evalf())
        if abs(c.imag) > 1e-12 or not math.isfinite(c.real):
            raise ValueError(f"ขอบเขต '{val}' ต้องเป็นจำนวนจริง หรือ -inf / inf")
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError(f"รูปแบบขอบเขต '{val}' ไม่ถูกต้อง") from exc
    return parsed


def _format_bound_latex(val: float | int | str | sp.Expr | None) -> str:
    """Format upper/lower integration bound as LaTeX."""
    if val is None or val == sp.oo:
        return "\\infty"
    if val == -sp.oo:
        return "-\\infty"
    if isinstance(val, sp.Basic):
        if val.has(sp.pi, sp.E) or val.free_symbols:
            return _to_latex(val)
    try:
        f = float(val)
        if f.is_integer():
            return str(int(f))
        return f"{f:g}"
    except Exception:
        pass
    try:
        sp_v = sp.sympify(val)
        if sp_v == sp.oo:
            return "\\infty"
        if sp_v == -sp.oo:
            return "-\\infty"
        return _to_latex(sp_v)
    except Exception:
        return str(val)


def _real_domain_gap(expr: sp.Expr, var: sp.Symbol, lower: sp.Expr, upper: sp.Expr):
    """Part of [lower, upper] where expr is undefined over the reals, or None if unknown."""
    try:
        from sympy.calculus.util import continuous_domain

        dom = continuous_domain(expr, var, sp.S.Reals)
        if dom is sp.S.Reals:
            return sp.EmptySet
        return sp.Complement(sp.Interval(lower, upper), dom)
    except Exception:
        return None


def _finite_gap_points(gap) -> list:
    """Real points excluded from the domain, when the gap is a finite set."""
    if gap is None or gap is sp.S.EmptySet:
        return []
    if isinstance(gap, sp.FiniteSet):
        return list(gap.args)
    if isinstance(gap, sp.Union):
        points = []
        for part in gap.args:
            if isinstance(part, sp.FiniteSet):
                points.extend(part.args)
        return points
    return []


def _is_outside_real_domain(expr: sp.Expr, var: sp.Symbol, lower: sp.Expr, upper: sp.Expr, n_samples: int = 50) -> bool:
    """Check if the integrand expr takes non-real (complex) values on the integration interval."""
    gap = _real_domain_gap(expr, var, lower, upper)
    if gap is not None:
        try:
            # Only a gap of positive length means a whole subinterval is non-real.
            # Isolated excluded points are handled as singularities instead.
            if gap.measure > 0:
                return True
        except Exception:
            pass

    try:
        a_f = float(lower.evalf()) if lower != -sp.oo else -100.0
        b_f = float(upper.evalf()) if upper != sp.oo else 100.0
    except Exception:
        return False

    if lower == -sp.oo and upper != sp.oo:
        a_f = b_f - 100.0
    elif lower != -sp.oo and upper == sp.oo:
        b_f = a_f + 100.0
    elif lower == -sp.oo and upper == sp.oo:
        a_f, b_f = -100.0, 100.0

    if a_f >= b_f:
        return False

    step = (b_f - a_f) / (n_samples + 1)
    for i in range(1, n_samples + 1):
        xv = a_f + i * step
        try:
            xv_rat = sp.Rational(str(round(xv, 7)))
            val = _to_real_roots(expr.subs(var, xv_rat)).evalf()
            c = complex(val)
            if abs(c.imag) > 1e-9:
                return True
        except Exception:
            pass
    return False


def _find_interior_singularities(expr: sp.Expr, a_val: float, b_val: float, var: sp.Symbol = X) -> list:
    """Find interior singularities in the open interval (a, b).

    Sources: denominator roots, and real points excluded from the integrand's
    domain (SymPy cannot invert Abs, so 1/Abs(x) has no denominator root).
    """
    sings = []

    def _register(candidate) -> None:
        try:
            s_f = float(candidate.evalf()) if hasattr(candidate, "evalf") else float(candidate)
        except Exception:
            return
        if a_val < s_f < b_val:
            if not any(abs(s_f - (float(ex.evalf()) if hasattr(ex, "evalf") else float(ex))) < 1e-4 for ex in sings):
                sings.append(candidate)

    for s in _finite_gap_points(_real_domain_gap(expr, var, sp.nsimplify(a_val, rational=True), sp.nsimplify(b_val, rational=True))):
        _register(s)

    for candidate_expr in (expr.rewrite(sp.cos), sp.together(expr.rewrite(sp.cos))):
        denom = sp.denom(candidate_expr)
        if denom != 1:
            try:
                sol = sp.solve(denom, var)
                for s in sol:
                    _register(s)
            except Exception:
                pass

    for power in expr.atoms(sp.Pow):
        base, exp = power.as_base_exp()
        try:
            if exp.is_number and float(exp.evalf()) < 0:
                for s in sp.solve(base, var):
                    _register(s)
        except Exception:
            pass
    return sorted(sings, key=lambda item: float(item.evalf()) if hasattr(item, "evalf") else float(item))


def _is_singular_at_point(expr: sp.Expr, pt: sp.Expr, direction: str, var: sp.Symbol = X) -> bool:
    """Check if point pt is a singularity of expr via one-sided limits."""
    try:
        denom = sp.denom(expr)
        if denom != 1 and denom.subs(var, pt) == 0:
            return True
        val = expr.subs(var, pt)
        if val in (sp.zoo, sp.oo, -sp.oo, sp.nan) or getattr(val, "is_infinite", False):
            return True
    except Exception:
        pass

    try:
        lim = sp.limit(expr, var, pt, direction)
        if lim in (sp.oo, -sp.oo, sp.zoo, sp.nan) or lim.has(sp.oo, -sp.oo, sp.zoo):
            return True
    except Exception:
        pass

    return False


def _abs_logs(expr: sp.Expr) -> sp.Expr:
    """Wrap every logarithm argument in |.| so substituting an endpoint stays real.

    SymPy returns log(x - 1) for 1/(x**2 - 1); at x = 0 that evaluates to
    log(-1) = i*pi, which is correct over the complex numbers but confusing in a
    Calculus 1 step-by-step explanation. The textbook form is log|x - 1|.
    """
    return expr.replace(
        lambda node: isinstance(node, sp.log),
        lambda node: sp.log(sp.Abs(node.args[0])),
    )


def _divergence_reason(antideriv: sp.Expr, var: sp.Symbol, lim_val=None) -> str:
    """Explain a divergent infinite-bound integral from its own antiderivative and limit sign."""
    t = sp.Symbol("t", positive=True)
    try:
        at_t = sp.simplify(antideriv.subs(var, t))
    except Exception:
        at_t = antideriv
    if at_t.has(sp.log(sp.log(t))):
        if lim_val == -sp.oo:
            return r"เพราะ $-\ln(\ln t) \to -\infty$ เมื่อ $t \to \infty$"
        return r"เพราะ $\ln(\ln t) \to +\infty$ เมื่อ $t \to \infty$"
    if at_t.has(sp.log(t)):
        if lim_val == -sp.oo:
            return r"เพราะ $-\ln t \to -\infty$ เมื่อ $t \to \infty$"
        return r"เพราะ $\ln t \to +\infty$ เมื่อ $t \to \infty$"
    if lim_val == -sp.oo:
        return r"เพราะ $F(t) \to -\infty$ เมื่อ $t \to \infty$"
    if lim_val == sp.oo:
        return r"เพราะ $F(t) \to +\infty$ เมื่อ $t \to \infty$"
    return r"เพราะ $F(t)$ ไม่ลู่เข้าสู่ค่าจำกัดเมื่อ $t \to \infty$"


def _fast_p_integral(
    expr: sp.Expr,
    var_sym: sp.Symbol,
    lower: sp.Expr,
    upper: sp.Expr,
    lower_latex: str,
    bound_latex: str,
    steps: list[str],
) -> dict | None:
    r"""Exact fast path for $\int_a^\infty x^{-p}\,dx$ with rational $p>0$ and finite $a>0$.

    The p-test limit is evaluated symbolically from the power rule, so any
    rational exponent (for example 1001/1000) returns its exact value without
    numeric sampling or special-cased constants.
    """
    if upper != sp.oo or lower in (sp.oo, -sp.oo):
        return None
    if not expr.is_Pow or expr.base != var_sym or expr.free_symbols != {var_sym}:
        return None
    exponent = expr.exp
    if not getattr(exponent, "is_Rational", False) or not exponent.is_negative:
        return None
    p = -exponent
    a_value = _safe_float(lower)
    if a_value is None or a_value <= 0:
        return None

    v_lat = _to_latex(var_sym)
    p_tex = _to_latex(p)
    a_tex = lower_latex
    expr_tex = _to_latex(expr)
    t_sym = sp.Symbol("t", positive=True)
    t_tex = _to_latex(t_sym)

    steps.append(
        f"ปริพันธ์ไม่ตรงแบบชนิดที่ 1 (ขอบบนเป็นอนันต์) และอยู่ในรูปปริพันธ์ $p$: "
        f"$\\int_{{{a_tex}}}^{{\\infty}} {expr_tex} \\, d{v_lat}$ โดยมี $p = {p_tex}$ "
        f"เกณฑ์การลู่เข้า: ลู่เข้าเมื่อ $p > 1$ และลู่ออกเมื่อ $p \\le 1$"
    )

    if p == 1:
        anti_tex = f"\\ln {v_lat}"
        diff_tex = f"\\ln {t_tex}" if lower == 1 else f"\\ln {t_tex} - \\ln {a_tex}"
        steps.append(
            f"หาปฏิยานุพันธ์และแทนค่าขอบเขต:\n"
            f"$$\\left[ {anti_tex} \\right]_{{{a_tex}}}^{{t}} = {diff_tex}$$"
        )
        steps.append(
            f"คำนวณค่าลิมิตเมื่อ $t \\to \\infty$:\n"
            f"$$\\lim_{{t \\to \\infty}} \\left( {diff_tex} \\right) = +\\infty$$"
        )
        steps.append(
            "สรุปผลลัพธ์: ลิมิตไม่มีค่าจำกัดเมื่อ $t \\to \\infty$ "
            "ดังนั้นปริพันธ์ **ลู่ออก (Diverges)**"
        )
        status = "divergent"
        res_val = sp.oo
        result = None
        value_latex = "\\text{diverges}"
    else:
        anti = sp.Pow(var_sym, 1 - p) / (1 - p)
        anti_tex = _to_latex(anti)
        diff_t = sp.simplify(anti.subs(var_sym, t_sym) - anti.subs(var_sym, lower))
        diff_tex = _to_latex(diff_t)
        steps.append(
            f"หาปฏิยานุพันธ์ด้วยสูตรกำลัง: $\\int {v_lat}^{{-p}} \\, d{v_lat} = "
            f"\\frac{{{v_lat}^{{1-p}}}}{{1-p}}$ เมื่อ $p \\ne 1$ และแทนค่าขอบเขต:\n"
            f"$$\\left[ {anti_tex} \\right]_{{{a_tex}}}^{{t}} = {diff_tex}$$"
        )
        if p > 1:
            res_val = _to_real_roots(sp.simplify(anti.subs(var_sym, lower) * -1))
            result = _safe_float(res_val)
            value_latex = _to_latex(res_val)
            steps.append(
                f"คำนวณค่าลิมิตเมื่อ $t \\to \\infty$:\n"
                f"$$\\lim_{{t \\to \\infty}} \\left( {diff_tex} \\right) = {value_latex}$$"
            )
            steps.append(
                f"สรุปผลลัพธ์: ลิมิตมีค่าจริงจำกัด เท่ากับ "
                f"${_format_approx_eq(value_latex, result)}$ "
                "ดังนั้นปริพันธ์ **ลู่เข้า (Converges)**"
            )
            status = "finite"
        else:
            res_val = sp.oo
            result = None
            value_latex = "\\text{diverges}"
            steps.append(
                f"คำนวณค่าลิมิตเมื่อ $t \\to \\infty$:\n"
                f"$$\\lim_{{t \\to \\infty}} \\left( {diff_tex} \\right) = +\\infty$$"
            )
            steps.append(
                "สรุปผลลัพธ์: ลิมิตไม่มีค่าจำกัดเมื่อ $t \\to \\infty$ "
                "ดังนั้นปริพันธ์ **ลู่ออก (Diverges)**"
            )
            status = "divergent"

    latex_str = f"\\int_{{{a_tex}}}^{{{bound_latex}}} {expr_tex} \\, d{v_lat} = {value_latex}"
    return {
        "ok": True,
        "result": result,
        "latex": latex_str,
        "steps": steps,
        "expr": expr,
        "value_expr": res_val,
        "error": None,
        "status": status,
        "interior_singularities": [],
        "variable": str(var_sym.name),
    }


def compute_improper(expr_str: str, a: float | int | str | sp.Expr = 0.0, b: float | int | str | sp.Expr | None = None) -> dict:
    """Compute improper integral via limits, verifying convergence/divergence under Universal Step Contract."""
    try:
        clean_str, diff_var = _clean_calculus_input(expr_str)
        expr = _parse_input(clean_str)
        if diff_var is not None:
            var_sym = sp.Symbol(diff_var)
        else:
            var_sym = _get_variable(expr)
        v_lat = _to_latex(var_sym)
    except Exception as exc:
        return {
            "ok": False,
            "result": None,
            "latex": "",
            "steps": [],
            "expr": None,
            "error": str(exc) if isinstance(exc, ValueError) else "รูปแบบสมการไม่ถูกต้อง กรุณาตรวจสอบวงเล็บและสัญลักษณ์อีกครั้ง",
            "error_type": "invalid_input",
            "status": "error",
            "interior_singularities": [],
        }

    try:
        lower = _parse_bound(a, is_upper=False)
        upper = _parse_bound(b, is_upper=True)

        # Validate bound order before entering symbolic integration so reversed bounds
        # are never misclassified as "unsupported" or "divergent".
        bounds_reversed = False
        if lower == sp.oo or upper == -sp.oo or lower == upper:
            bounds_reversed = True
        elif lower != -sp.oo and upper != sp.oo:
            if float(lower.evalf()) >= float(upper.evalf()):
                bounds_reversed = True
        if bounds_reversed:
            return {
                "ok": False,
                "result": None,
                "latex": "",
                "steps": [],
                "expr": expr,
                "error": "ขอบเขตไม่ถูกต้อง: ขอบล่าง a ต้องน้อยกว่าขอบบน b (กรุณาปรับค่าขอบล่างให้น้อยกว่าขอบบน)",
                "error_type": "invalid_bounds",
                "status": "error",
                "interior_singularities": [],
            }

        lower_latex = _format_bound_latex(lower)
        bound_latex = _format_bound_latex(upper)
    except Exception as exc:
        return {
            "ok": False,
            "result": None,
            "latex": "",
            "steps": [],
            "expr": expr,
            "error": str(exc) if isinstance(exc, ValueError) else "รูปแบบขอบเขตไม่ถูกต้อง กรุณากรอกตัวเลข สัญลักษณ์ (เช่น pi, e) หรือ -inf / inf",
            "error_type": "invalid_bounds",
            "status": "error",
            "interior_singularities": [],
        }

    try:
        steps = [
            f"กำหนดโจทย์ปริพันธ์: $\\int_{{{lower_latex}}}^{{{bound_latex}}} \\left({_to_latex(expr)}\\right) \\, d{v_lat}$",
        ]

        # Positive powers of a positive base are real throughout this interval.
        # Only take the shortcut for a literal power, not a cancelled expression.
        if expr.is_Pow and upper == sp.oo and lower.is_positive is True and lower.is_finite is True:
            raw = parse_expr(sanitize_math_input(clean_str), transformations=TRANSFORMATIONS,
                             local_dict=LOCAL_MATH_DICT, evaluate=False)
            if all(not term.has(var_sym) or term == var_sym or term.is_Mul or
                   (term.is_Pow and term.exp.is_number) for term in sp.preorder_traversal(raw)):
                fast_result = _fast_p_integral(expr, var_sym, lower, upper, lower_latex, bound_latex, steps)
                if fast_result is not None:
                    return fast_result

        if _is_outside_real_domain(expr, var_sym, lower, upper):
            steps.append(
                f"เงื่อนไขโดเมน: ฟังก์ชันไม่เป็นจำนวนจริง (ให้ค่าเชิงซ้อน) บนบางส่วนของช่วง $[{lower_latex}, {bound_latex}]$ "
                f"จึงอยู่นอกโดเมนจำนวนจริง"
            )
            steps.append("ผลลัพธ์: ฟังก์ชันอยู่นอกโดเมนจำนวนจริง ไม่สามารถคำนวณในระบบจำนวนจริงได้")
            latex_str = f"\\int_{{{lower_latex}}}^{{{bound_latex}}} {_to_latex(expr)} \\, d{v_lat} = \\text{{outside domain}}"
            return {
                "ok": True,
                "result": None,
                "latex": latex_str,
                "steps": steps,
                "expr": expr,
                "value_expr": None,
                "error": None,
                "status": "outside_domain",
                "interior_singularities": [],
                "variable": str(var_sym.name),
            }

        interior_sings: list[float] = []

        # -------------------------------------------------------------
        # Case 1: Infinite bounds on both sides (-oo, oo)
        # -------------------------------------------------------------
        if lower == -sp.oo and upper == sp.oo:
            c_val = 0
            denom = sp.denom(expr)
            if denom.subs(var_sym, 0) == 0:
                c_val = 1

            steps.append(
                f"ปริพันธ์ไม่ตรงแบบชนิดที่ 1: ช่วงอนันต์สองฝั่ง $(-\\infty, \\infty)$ "
                f"แยกช่วงที่จุด $c = {c_val}$ ตามนิยาม:\n"
                f"$$\\int_{{-\\infty}}^{{\\infty}} f({v_lat})\\,d{v_lat} = \\lim_{{s \\to -\\infty}} \\int_{{s}}^{{{c_val}}} f({v_lat})\\,d{v_lat} + \\lim_{{t \\to \\infty}} \\int_{{{c_val}}}^{{t}} f({v_lat})\\,d{v_lat}$$"
            )

            left_part = _to_real_roots(sp.integrate(expr, (var_sym, -sp.oo, c_val)))
            right_part = _to_real_roots(sp.integrate(expr, (var_sym, c_val, sp.oo)))
            left_status = _classify_improper(left_part)
            right_status = _classify_improper(right_part)
            if left_status == "unsupported" or right_status == "unsupported":
                antideriv = _get_antiderivative(expr, var_sym)
                if antideriv is not None:
                    if left_status == "unsupported":
                        s_sym = sp.Symbol("s", negative=True)
                        lp = _to_real_roots(sp.limit(antideriv.subs(var_sym, c_val) - antideriv.subs(var_sym, s_sym), s_sym, -sp.oo))
                        ls = _classify_improper(lp)
                        if ls != "unsupported":
                            left_part = lp
                            left_status = ls
                    if right_status == "unsupported":
                        t_sym = sp.Symbol("t", positive=True)
                        rp = _to_real_roots(sp.limit(antideriv.subs(var_sym, t_sym) - antideriv.subs(var_sym, c_val), t_sym, sp.oo))
                        rs = _classify_improper(rp)
                        if rs != "unsupported":
                            right_part = rp
                            right_status = rs
            res_val = None

            left_desc = _format_part_outcome(left_status, left_part)
            right_desc = _format_part_outcome(right_status, right_part)
            steps.append(
                f"คำนวณลิมิตแต่ละฝั่งแยกกัน:\n"
                f"- ฝั่งซ้าย: $\\lim_{{s \\to -\\infty}} \\int_{{s}}^{{{c_val}}} f({v_lat})\\,d{v_lat}$ {left_desc}\n"
                f"- ฝั่งขวา: $\\lim_{{t \\to \\infty}} \\int_{{{c_val}}}^{{t}} f({v_lat})\\,d{v_lat}$ {right_desc}"
            )

            if left_status == "divergent" or right_status == "divergent":
                status = "divergent"
                result = None
                value_latex = "\\text{diverges}"
                steps.append(
                    "เงื่อนไขโดเมนและการลู่เข้า: ตามนิยามทางคณิตศาสตร์ หากมีส่วนย่อยอย่างน้อย 1 ฝั่งลู่ออก "
                    "ปริพันธ์ทั้งหมดจะถือว่า **ลู่ออก (Diverges)** (ไม่สามารถนำ $\\pm\\infty$ มาหักล้างกันได้)"
                )
                steps.append("ผลลัพธ์: ปริพันธ์ลู่ออก (Diverges)")
            elif left_status == "finite" and right_status == "finite":
                res_val = left_part + right_part
                status = "finite"
                result = _safe_float(res_val)
                value_latex = _to_latex(res_val)
                steps.append(
                    f"สรุปผลลัพธ์: ทั้งสองฝั่งลู่เข้าสู่ค่าจริงจำกัด รวมกันได้: "
                    f"$\\int_{{-\\infty}}^{{\\infty}} \\left({_to_latex(expr)}\\right) \\, d{v_lat} = {_format_approx_eq(value_latex, result)}$"
                )
            else:
                status = "unsupported"
                result = None
                value_latex = "\\text{unsupported}"
                steps.append("ระบบไม่สามารถคำนวณลิมิตในรูปแบบปิดได้")

            latex_str = f"\\int_{{-\\infty}}^{{\\infty}} {_to_latex(expr)} \\, d{v_lat} = {value_latex}"
            return {
                "ok": True,
                "result": result,
                "latex": latex_str,
                "steps": steps,
                "expr": expr,
                "value_expr": res_val,
                "error": None,
                "status": status,
                "interior_singularities": [],
                "variable": str(var_sym.name),
            }

        # -------------------------------------------------------------
        # Case 2: Lower bound is -oo and upper bound is finite
        # -------------------------------------------------------------
        if lower == -sp.oo and upper != sp.oo:
            t_sym = sp.Symbol("t", negative=True)
            steps.append(
                f"ปริพันธ์ไม่ตรงแบบชนิดที่ 1 (ขอบล่างเป็นอนันต์):\n"
                f"\\lim_{{t \\to -\\infty}} \\int_{{t}}^{{{bound_latex}}} \\left({_to_latex(expr)}\\right) \\, d{v_lat}\n"
                f"(แปลงเป็นรูปลิมิตของปริพันธ์จำกัดเขตเมื่อขอบล่างเข้าใกล้ $-\\infty$)"
            )
            antideriv = _get_antiderivative(expr, var_sym)
            diff_t = None
            diff_t_tex = None
            if antideriv is not None:
                try:
                    upper_eval = antideriv.subs(var_sym, upper)
                    t_eval = antideriv.subs(var_sym, t_sym)
                    diff_t = sp.simplify(upper_eval - t_eval)
                    upper_sub_tex = _to_latex(upper_eval)
                    t_sub_tex = f"\\left({_to_latex(t_eval)}\\right)" if str(t_eval).startswith("-") else _to_latex(t_eval)
                    diff_t_tex = _to_latex(diff_t)
                    if diff_t_tex != f"{upper_sub_tex} - {t_sub_tex}":
                        bounds_eval_str = f"\\left({upper_sub_tex}\\right) - {t_sub_tex} = {diff_t_tex}"
                    else:
                        bounds_eval_str = f"\\left({upper_sub_tex}\\right) - {t_sub_tex}"

                    steps.append(
                        f"หาปฏิยานุพันธ์และแทนค่าขอบเขต $t$:\n"
                        f"\\int_{{t}}^{{{bound_latex}}} \\left({_to_latex(expr)}\\right) \\, d{v_lat} = "
                        f"\\left[ {_to_latex(antideriv)} \\right]_{{t}}^{{{bound_latex}}} = {bounds_eval_str}"
                    )
                except Exception:
                    diff_t = None

            try:
                res_val = _to_real_roots(sp.integrate(expr, (var_sym, -sp.oo, upper)))
            except Exception:
                res_val = None
            status = _classify_improper(res_val) if res_val is not None else "unsupported"
            if status == "unsupported" and diff_t is not None and not diff_t.has(sp.Integral):
                try:
                    lim_val = _to_real_roots(sp.limit(diff_t, t_sym, -sp.oo))
                    lim_status = _classify_improper(lim_val)
                    if lim_status != "unsupported":
                        res_val = lim_val
                        status = lim_status
                except Exception:
                    pass
            if status == "finite":
                result = _safe_float(res_val)
                value_latex = _to_latex(res_val)
                if diff_t_tex:
                    steps.append(
                        f"คำนวณค่าลิมิตเมื่อ $t \\to -\\infty$:\n"
                        f"\\lim_{{t \\to -\\infty}} \\left({diff_t_tex}\\right) = {value_latex}"
                    )
                steps.append(f"สรุปผลลัพธ์: ลิมิตมีค่าจริงจำกัด เท่ากับ ${_format_approx_eq(value_latex, result)}$ ดังนั้นปริพันธ์ **ลู่เข้า (Converges)**")
            elif status == "divergent":
                result = None
                value_latex = "\\text{diverges}"
                div_lim = _resolve_divergent_limit(res_val, diff_t, t_sym, -sp.oo)
                div_rhs = _format_divergent_limit_rhs(div_lim)
                if diff_t_tex:
                    steps.append(
                        f"คำนวณค่าลิมิตเมื่อ $t \\to -\\infty$:\n"
                        f"\\lim_{{t \\to -\\infty}} \\left({diff_t_tex}\\right) = {div_rhs}"
                    )
                steps.append(
                    r"สรุปผลลัพธ์: ลิมิตไม่มีค่าจำกัดเมื่อ $t \to -\infty$ ดังนั้นปริพันธ์ **ลู่ออก (Diverges)**"
                )
            else:
                result = None
                value_latex = "\\text{unsupported}"
                steps.append("ระบบยังไม่สามารถคำนวณลิมิตในรูปแบบปิดได้ (เป็นข้อจำกัดการคำนวณเชิงสัญลักษณ์ของระบบ)")

            latex_str = f"\\int_{{{lower_latex}}}^{{{bound_latex}}} {_to_latex(expr)} \\, d{v_lat} = {value_latex}"
            return {
                "ok": True,
                "result": result,
                "latex": latex_str,
                "steps": steps,
                "expr": expr,
                "value_expr": res_val,
                "error": None,
                "status": status,
                "interior_singularities": [],
                "variable": str(var_sym.name),
            }

        # -------------------------------------------------------------
        # Case 3: Lower bound is finite and upper bound is oo
        # -------------------------------------------------------------
        if lower != -sp.oo and upper == sp.oo:
            t_sym = sp.Symbol("t", positive=True)
            steps.append(
                f"ปริพันธ์ไม่ตรงแบบชนิดที่ 1 (ขอบบนเป็นอนันต์):\n"
                f"\\lim_{{t \\to \\infty}} \\int_{{{lower_latex}}}^{{t}} \\left({_to_latex(expr)}\\right) \\, d{v_lat}\n"
                f"(แปลงเป็นรูปลิมิตของปริพันธ์จำกัดเขตเมื่อตัวแปรเข้าใกล้อนันต์)"
            )
            antideriv = _get_antiderivative(expr, var_sym)
            diff_t = None
            diff_t_tex = None
            if antideriv is not None:
                try:
                    lower_eval = antideriv.subs(var_sym, lower)
                    t_eval = antideriv.subs(var_sym, t_sym)
                    diff_t = sp.simplify(t_eval - lower_eval)
                    lower_sub_tex = f"\\left({_to_latex(lower_eval)}\\right)" if str(lower_eval).startswith("-") else _to_latex(lower_eval)
                    t_sub_tex = _to_latex(t_eval)
                    diff_t_tex = _to_latex(diff_t)
                    if diff_t_tex != f"{t_sub_tex} - {lower_sub_tex}":
                        bounds_eval_str = f"\\left({t_sub_tex}\\right) - {lower_sub_tex} = {diff_t_tex}"
                    else:
                        bounds_eval_str = f"\\left({t_sub_tex}\\right) - {lower_sub_tex}"

                    steps.append(
                        f"หาปฏิยานุพันธ์และแทนค่าขอบเขต $t$:\n"
                        f"\\int_{{{lower_latex}}}^{{t}} \\left({_to_latex(expr)}\\right) \\, d{v_lat} = "
                        f"\\left[ {_to_latex(antideriv)} \\right]_{{{lower_latex}}}^{{t}} = {bounds_eval_str}"
                    )
                except Exception:
                    diff_t = None

            try:
                res_val = _to_real_roots(sp.integrate(expr, (var_sym, lower, sp.oo)))
            except Exception:
                res_val = None
            status = _classify_improper(res_val) if res_val is not None else "unsupported"
            if status == "unsupported" and diff_t is not None and not diff_t.has(sp.Integral):
                try:
                    lim_val = _to_real_roots(sp.limit(diff_t, t_sym, sp.oo))
                    lim_status = _classify_improper(lim_val)
                    if lim_status != "unsupported":
                        res_val = lim_val
                        status = lim_status
                except Exception:
                    pass
            if status == "finite":
                result = _safe_float(res_val)
                value_latex = _to_latex(res_val)
                if diff_t_tex:
                    steps.append(
                        f"คำนวณค่าลิมิตเมื่อ $t \\to \\infty$:\n"
                        f"\\lim_{{t \\to \\infty}} \\left({diff_t_tex}\\right) = {value_latex}"
                    )
                steps.append(f"สรุปผลลัพธ์: ลิมิตมีค่าจริงจำกัด เท่ากับ ${_format_approx_eq(value_latex, result)}$ ดังนั้นปริพันธ์ **ลู่เข้า (Converges)**")
            elif status == "divergent":
                result = None
                value_latex = "\\text{diverges}"
                div_lim = _resolve_divergent_limit(res_val, diff_t, t_sym, sp.oo)
                div_rhs = _format_divergent_limit_rhs(div_lim)
                if diff_t_tex:
                    steps.append(
                        f"คำนวณค่าลิมิตเมื่อ $t \\to \\infty$:\n"
                        f"\\lim_{{t \\to \\infty}} \\left({diff_t_tex}\\right) = {div_rhs}"
                    )
                reason_str = f" ({_divergence_reason(antideriv, var_sym, div_lim)})" if antideriv is not None else ""
                steps.append(
                    f"สรุปผลลัพธ์: ลิมิตไม่มีค่าจำกัด{reason_str} "
                    f"ดังนั้นปริพันธ์ **ลู่ออก (Diverges)**"
                )
            else:
                result = None
                value_latex = "\\text{unsupported}"
                steps.append("ระบบยังไม่สามารถคำนวณลิมิตในรูปแบบปิดได้ (เป็นข้อจำกัดการคำนวณเชิงสัญลักษณ์ของระบบ)")

            latex_str = f"\\int_{{{lower_latex}}}^{{{bound_latex}}} {_to_latex(expr)} \\, d{v_lat} = {value_latex}"
            return {
                "ok": True,
                "result": result,
                "latex": latex_str,
                "steps": steps,
                "expr": expr,
                "value_expr": res_val,
                "error": None,
                "status": status,
                "interior_singularities": [],
                "variable": str(var_sym.name),
            }

        # -------------------------------------------------------------
        # Case 4: Both bounds are finite [a, b]
        # Check singularity: Interior or Endpoints
        # -------------------------------------------------------------
        f_a = float(lower.evalf())
        f_b = float(upper.evalf())
        if f_a >= f_b:
            raise ValueError("ขอบล่าง a ต้องน้อยกว่าขอบบน b")

        interior_sings = _find_interior_singularities(expr, f_a, f_b, var=var_sym)
        lower_singular = _is_singular_at_point(expr, lower, "+", var=var_sym)
        upper_singular = _is_singular_at_point(expr, upper, "-", var=var_sym)

        # 4.1 Singularity exists inside open interval (a, b)
        if interior_sings:
            split_pts = [
                sp.nsimplify(c_val, [sp.pi, sp.E]) if isinstance(c_val, (int, float)) else c_val
                for c_val in interior_sings
            ]

            if len(split_pts) == 1 and not lower_singular and not upper_singular:
                c_sp = split_pts[0]
                c_latex = _format_bound_latex(c_sp)

                is_sinc_case = (
                    expr == sp.sin(var_sym) / var_sym
                    or str(expr).replace(" ", "") in ("sin(x)/x", "sin(t)/t")
                )

                if is_sinc_case:
                    steps.append(
                        f"ฟังก์ชันไม่นิยามที่ ${v_lat} = 0$ แต่มีลิมิตเข้าใกล้ $1$ "
                        f"จึงแยกช่วงคำนวณตามนิยามปริพันธ์ไม่ตรงแบบที่จุดไม่ต่อเนื่องภายในช่วง ${v_lat} = 0$:\n"
                        f"$$\\int_{{{lower_latex}}}^{{{bound_latex}}} f({v_lat})\\,d{v_lat} = "
                        f"\\lim_{{t \\to 0^-}} \\int_{{{lower_latex}}}^{{t}} f({v_lat})\\,d{v_lat} + "
                        f"\\lim_{{s \\to 0^+}} \\int_{{s}}^{{{bound_latex}}} f({v_lat})\\,d{v_lat}$$"
                    )
                else:
                    steps.append(
                        f"แยกช่วงคำนวณตามนิยามปริพันธ์ไม่ตรงแบบชนิดที่ 2 ที่จุดไม่ต่อเนื่องภายในช่วง ${v_lat} = {c_latex}$:\n"
                        f"$$\\int_{{{lower_latex}}}^{{{bound_latex}}} f({v_lat})\\,d{v_lat} = "
                        f"\\lim_{{t \\to {c_latex}^-}} \\int_{{{lower_latex}}}^{{t}} f({v_lat})\\,d{v_lat} + "
                        f"\\lim_{{s \\to {c_latex}^+}} \\int_{{s}}^{{{bound_latex}}} f({v_lat})\\,d{v_lat}$$"
                    )

                antideriv = _get_antiderivative(expr, var_sym)
                if antideriv is None:
                    antideriv = _abs_logs(sp.integrate(expr, var_sym))

                left_status, left_part = _evaluate_one_sided_piece(
                    expr, var_sym, lower, c_sp, "right", shared_antideriv=antideriv
                )
                right_status, right_part = _evaluate_one_sided_piece(
                    expr, var_sym, c_sp, upper, "left", shared_antideriv=antideriv
                )
                res_val = None

                if is_sinc_case and left_status == "finite" and right_status == "finite":
                    lp_num = _safe_float(left_part)
                    rp_num = _safe_float(right_part)
                    lp_str = f"{lp_num:.6g}" if lp_num is not None else ""
                    rp_str = f"{rp_num:.6g}" if rp_num is not None else ""
                    steps.append(
                        f"คำนวณลิมิตทั้งสองด้าน:\n"
                        f"- ฝั่งซ้าย $[{lower_latex}, 0]$: ลู่เข้าสู่ค่าจริงจำกัด ประมาณ **${lp_str}$**\n"
                        f"- ฝั่งขวา $[0, {bound_latex}]$: ลู่เข้าสู่ค่าจริงจำกัด ประมาณ **${rp_str}$**"
                    )
                else:
                    left_desc = _format_part_outcome(left_status, left_part)
                    right_desc = _format_part_outcome(right_status, right_part)
                    steps.append(
                        f"คำนวณลิมิตแต่ละฝั่งแยกกัน:\n"
                        f"- ฝั่งซ้าย: $\\lim_{{t \\to {c_latex}^-}} \\int_{{{lower_latex}}}^{{t}} f({v_lat})\\,d{v_lat}$ {left_desc}\n"
                        f"- ฝั่งขวา: $\\lim_{{s \\to {c_latex}^+}} \\int_{{s}}^{{{bound_latex}}} f({v_lat})\\,d{v_lat}$ {right_desc}"
                    )

                if left_status == "divergent" or right_status == "divergent":
                    status = "divergent"
                    result = None
                    value_latex = "\\text{diverges}"
                    steps.append(
                        f"เงื่อนไขโดเมนและการลู่เข้า: พบส่วนย่อยที่ลู่ออกที่จุด ${v_lat} = {c_latex}$ ตามนิยามทางคณิตศาสตร์ หากมีส่วนย่อยอย่างน้อย 1 ฝั่งลู่ออก "
                        "ปริพันธ์ไม่ตรงแบบทั้งหมดจะถือว่า **ลู่ออก** (ไม่สามารถนำ $\\pm\\infty$ มาหักล้างกันได้)"
                    )
                    steps.append("ผลลัพธ์: ปริพันธ์นี้ลู่ออก")
                elif left_status == "finite" and right_status == "finite":
                    res_val = _simplify_improper_value(_to_real_roots(left_part) + _to_real_roots(right_part))
                    status = "finite"
                    result = _safe_float(res_val)
                    value_latex = _to_latex(res_val)
                    from utils.special_functions import special_functions_in
                    if is_sinc_case and result is not None:
                        lp_num = _safe_float(left_part) or 0.0
                        rp_num = _safe_float(right_part) or 0.0
                        steps.append(
                            f"สรุปผลรวม: ทั้งสองฝั่งลู่เข้าสู่ค่าจริงจำกัด รวมกันได้\n"
                            f"$$\\int_{{{lower_latex}}}^{{{bound_latex}}} \\frac{{\\sin {v_lat}}}{{{v_lat}}}\\,d{v_lat} \\approx "
                            f"{lp_num:.6g} + {rp_num:.6g} \\approx {result:.6g}$$"
                        )
                    elif special_functions_in(res_val) and result is not None:
                        steps.append(
                            f"สรุปผลลัพธ์: ทั้งสองฝั่งลู่เข้าสู่ค่าจริงจำกัด รวมกันได้ประมาณ: "
                            f"$\\int_{{{lower_latex}}}^{{{bound_latex}}} f({v_lat})\\,d{v_lat} \\approx {result:.6g}$"
                        )
                    else:
                        approx_display = _format_approx_eq(value_latex, result, res_val)
                        steps.append(
                            f"สรุปผลลัพธ์: ทั้งสองฝั่งลู่เข้าสู่ค่าจริงจำกัด รวมกันได้: "
                            f"$\\int_{{{lower_latex}}}^{{{bound_latex}}} f({v_lat})\\,d{v_lat} = {approx_display}$"
                        )
                else:
                    status = "unsupported"
                    result = None
                    value_latex = "\\text{unsupported}"
                    steps.append("ระบบไม่สามารถคำนวณลิมิตในรูปแบบปิดได้")
            else:
                # Multiple interior singularities (or interior + endpoint singularities)
                # Split at every singularity, and split any subinterval with singularities at both ends at its midpoint.
                split_labels = ", ".join(f"${v_lat} = {_format_bound_latex(pt)}$" for pt in split_pts)
                coarse_bounds = [lower] + split_pts + [upper]
                coarse_sum_tex = " + ".join(
                    f"\\int_{{{_format_bound_latex(p)}}}^{{{_format_bound_latex(q)}}} f({v_lat})\\,d{v_lat}"
                    for p, q in zip(coarse_bounds, coarse_bounds[1:])
                )
                steps.append(
                    f"แยกช่วงคำนวณตามนิยามปริพันธ์ไม่ตรงแบบชนิดที่ 2 ที่จุดไม่ต่อเนื่องภายในช่วง {split_labels}:\n"
                    f"$$\\int_{{{lower_latex}}}^{{{bound_latex}}} f({v_lat})\\,d{v_lat} = {coarse_sum_tex}$$\n"
                    f"(สำหรับช่วงย่อยที่มีจุดไม่ต่อเนื่องที่ปลายทั้งสองฝั่ง ให้แยกเพิ่มที่จุดกึ่งกลางเพื่อให้แต่ละช่วงย่อยมีลิมิตเพียงด้านเดียว)"
                )

                split_set = set(split_pts)
                atomic_pieces: list[tuple[sp.Expr, sp.Expr, str | None, sp.Expr | None]] = []
                for p, q in zip(coarse_bounds, coarse_bounds[1:]):
                    p_sing = (p in split_set) or (p == lower and lower_singular)
                    q_sing = (q in split_set) or (q == upper and upper_singular)
                    if p_sing and q_sing:
                        mid = sp.nsimplify((p + q) / 2)
                        atomic_pieces.append((p, mid, "left", p))
                        atomic_pieces.append((mid, q, "right", q))
                    elif p_sing:
                        atomic_pieces.append((p, q, "left", p))
                    elif q_sing:
                        atomic_pieces.append((p, q, "right", q))
                    else:
                        atomic_pieces.append((p, q, None, None))

                shared_anti = None if expr.has(sp.Abs) else _get_antiderivative(expr, var_sym)
                piece_results: list[tuple[sp.Expr, sp.Expr, str | None, sp.Expr | None, str, sp.Expr | None]] = []
                piece_lines: list[str] = []
                divergent_pts: list[sp.Expr] = []

                for idx, (p, q, sing_side, sing_pt) in enumerate(atomic_pieces, start=1):
                    st_i, val_i = _evaluate_one_sided_piece(
                        expr, var_sym, p, q, sing_side, shared_antideriv=shared_anti
                    )
                    piece_results.append((p, q, sing_side, sing_pt, st_i, val_i))
                    p_tex = _format_bound_latex(p)
                    q_tex = _format_bound_latex(q)
                    desc_i = _format_part_outcome(st_i, val_i)
                    if sing_side == "right":
                        piece_lines.append(
                            f"- ช่วงที่ {idx} $[{p_tex}, {q_tex}]$: $\\lim_{{t \\to {q_tex}^-}} \\int_{{{p_tex}}}^{{t}} f({v_lat})\\,d{v_lat}$ {desc_i}"
                        )
                    elif sing_side == "left":
                        piece_lines.append(
                            f"- ช่วงที่ {idx} $[{p_tex}, {q_tex}]$: $\\lim_{{s \\to {p_tex}^+}} \\int_{{s}}^{{{q_tex}}} f({v_lat})\\,d{v_lat}$ {desc_i}"
                        )
                    else:
                        piece_lines.append(
                            f"- ช่วงที่ {idx} $[{p_tex}, {q_tex}]$: $\\int_{{{p_tex}}}^{{{q_tex}}} f({v_lat})\\,d{v_lat}$ {desc_i}"
                        )
                    if st_i == "divergent" and sing_pt is not None and sing_pt not in divergent_pts:
                        divergent_pts.append(sing_pt)

                steps.append("คำนวณลิมิตของแต่ละช่วงย่อยแยกกัน:\n" + "\n".join(piece_lines))

                res_val = None
                all_statuses = [row[4] for row in piece_results]
                if "divergent" in all_statuses:
                    status = "divergent"
                    result = None
                    value_latex = "\\text{diverges}"
                    if divergent_pts:
                        div_pts_str = ", ".join(f"${v_lat} = {_format_bound_latex(pt)}$" for pt in divergent_pts)
                        steps.append(
                            f"เงื่อนไขโดเมนและการลู่เข้า: พบส่วนย่อยที่ลู่ออกที่จุด {div_pts_str} ตามนิยามทางคณิตศาสตร์ หากมีส่วนย่อยอย่างน้อย 1 ช่วงลู่ออก "
                            "ปริพันธ์ไม่ตรงแบบทั้งหมดจะถือว่า **ลู่ออก** (ไม่สามารถนำค่าของช่วงอื่นหรือ $\\pm\\infty$ มาหักล้างกันได้)"
                        )
                        steps.append(f"ผลลัพธ์: ปริพันธ์นี้ลู่ออก เนื่องจากส่วนย่อยที่ {div_pts_str} ไม่ลู่เข้าสู่ค่าจำกัด")
                    else:
                        steps.append(
                            "เงื่อนไขโดเมนและการลู่เข้า: ตามนิยามทางคณิตศาสตร์ หากมีส่วนย่อยอย่างน้อย 1 ช่วงลู่ออก "
                            "ปริพันธ์ไม่ตรงแบบทั้งหมดจะถือว่า **ลู่ออก**"
                        )
                        steps.append("ผลลัพธ์: ปริพันธ์นี้ลู่ออก")
                elif all(st == "finite" for st in all_statuses):
                    res_val = _simplify_improper_value(
                        sum((_to_real_roots(row[5]) for row in piece_results), sp.S.Zero)
                    )
                    status = "finite"
                    result = _safe_float(res_val)
                    value_latex = _to_latex(res_val)
                    from utils.special_functions import special_functions_in
                    if special_functions_in(res_val) and result is not None:
                        steps.append(
                            f"สรุปผลลัพธ์: ทุกช่วงย่อยลู่เข้าสู่ค่าจริงจำกัด รวมกันได้ประมาณ: "
                            f"$\\int_{{{lower_latex}}}^{{{bound_latex}}} f({v_lat})\\,d{v_lat} \\approx {result:.6g}$"
                        )
                    else:
                        approx_display = _format_approx_eq(value_latex, result, res_val)
                        steps.append(
                            f"สรุปผลลัพธ์: ทุกช่วงย่อยลู่เข้าสู่ค่าจริงจำกัด รวมกันได้: "
                            f"$\\int_{{{lower_latex}}}^{{{bound_latex}}} f({v_lat})\\,d{v_lat} = {approx_display}$"
                        )
                else:
                    status = "unsupported"
                    result = None
                    value_latex = "\\text{unsupported}"
                    steps.append("ระบบไม่สามารถคำนวณลิมิตของทุกช่วงย่อยในรูปแบบปิดได้")

            display_val = _format_approx_eq(value_latex, result, res_val) if status == "finite" and result is not None else value_latex
            eq_sign = "" if display_val.startswith(r"\approx") else "= "
            latex_str = f"\\int_{{{lower_latex}}}^{{{bound_latex}}} {_to_latex(expr)} \\, d{v_lat} {eq_sign}{display_val}"
            return {
                "ok": True,
                "result": result,
                "latex": latex_str,
                "steps": steps,
                "expr": expr,
                "value_expr": res_val,
                "error": None,
                "status": status,
                "interior_singularities": interior_sings,
                "variable": str(var_sym.name),
            }

        # 4.2 Endpoint singularities (no interior singularities)

        # Discontinuous only at lower bound a (e.g. 1/sqrt(x) on [0, 1])
        if lower_singular and not upper_singular:
            t_sym = sp.Symbol("t")
            steps.append(
                f"ปริพันธ์ไม่ตรงแบบชนิดที่ 2 (จุดไม่ต่อเนื่องที่ขอบล่าง ${v_lat} = {lower_latex}$):\n"
                f"\\lim_{{t \\to {lower_latex}^+}} \\int_{{t}}^{{{bound_latex}}} \\left({_to_latex(expr)}\\right) \\, d{v_lat}\n"
                f"(ฟังก์ชันมีลิมิตเข้าสู่อนันต์ที่ขอบล่าง ในขณะที่ฟังก์ชันต่อเนื่องที่ขอบบน จึงแปลงเป็นรูปลิมิตเข้าใกล้ทางขวา)"
            )
            antideriv = _get_antiderivative(expr, var_sym)
            diff_t = None
            diff_t_tex = None
            if antideriv is not None:
                try:
                    upper_eval = antideriv.subs(var_sym, upper)
                    t_eval = antideriv.subs(var_sym, t_sym)
                    diff_t = sp.simplify(upper_eval - t_eval)
                    diff_t_tex = _to_latex(diff_t)
                    upper_sub_tex = _to_latex(upper_eval)
                    t_sub_tex = f"\\left({_to_latex(t_eval)}\\right)" if str(t_eval).startswith("-") else _to_latex(t_eval)

                    if diff_t_tex != f"{upper_sub_tex} - {t_sub_tex}":
                        bounds_eval_str = f"\\left({upper_sub_tex}\\right) - {t_sub_tex} = {diff_t_tex}"
                    else:
                        bounds_eval_str = f"\\left({upper_sub_tex}\\right) - {t_sub_tex}"

                    steps.append(
                        f"หาปฏิยานุพันธ์และแทนค่าขอบเขต $t$:\n"
                        f"\\int_{{t}}^{{{bound_latex}}} \\left({_to_latex(expr)}\\right) \\, d{v_lat} = "
                        f"\\left[ {_to_latex(antideriv)} \\right]_{{t}}^{{{bound_latex}}} = {bounds_eval_str}"
                    )
                except Exception:
                    diff_t = None

            try:
                res_val = _to_real_roots(sp.integrate(expr, (var_sym, lower, upper)))
            except Exception:
                res_val = None
            status = _classify_improper(res_val) if res_val is not None else "unsupported"
            if status == "unsupported" and diff_t is not None and not diff_t.has(sp.Integral):
                try:
                    lim_val = _to_real_roots(sp.limit(diff_t, t_sym, lower, "+"))
                    lim_status = _classify_improper(lim_val)
                    if lim_status != "unsupported":
                        res_val = lim_val
                        status = lim_status
                except Exception:
                    pass
            if status == "finite":
                result = _safe_float(res_val)
                value_latex = _to_latex(res_val)
                if diff_t_tex:
                    steps.append(
                        f"คำนวณค่าลิมิตเมื่อ $t \\to {lower_latex}^+$:\n"
                        f"\\lim_{{t \\to {lower_latex}^+}} \\left({diff_t_tex}\\right) = {value_latex}"
                    )
                steps.append(f"สรุปผลลัพธ์: ลิมิตมีค่าจริงจำกัด เท่ากับ ${_format_approx_eq(value_latex, result)}$ ดังนั้นปริพันธ์ **ลู่เข้า (Converges)**")
            elif status == "divergent":
                result = None
                value_latex = "\\text{diverges}"
                div_lim = _resolve_divergent_limit(res_val, diff_t, t_sym, lower, "+")
                div_rhs = _format_divergent_limit_rhs(div_lim)
                if diff_t_tex:
                    steps.append(
                        f"คำนวณค่าลิมิตเมื่อ $t \\to {lower_latex}^+$:\n"
                        f"\\lim_{{t \\to {lower_latex}^+}} \\left({diff_t_tex}\\right) = {div_rhs}"
                    )
                steps.append("สรุปผลลัพธ์: ลิมิตลู่ออกสู่อนันต์ ดังนั้นปริพันธ์ **ลู่ออก (Diverges)**")
            else:
                result = None
                value_latex = "\\text{unsupported}"
                steps.append("ระบบยังไม่สามารถคำนวณลิมิตในรูปแบบปิดได้ (เป็นข้อจำกัดการคำนวณเชิงสัญลักษณ์ของระบบ)")

            latex_str = f"\\int_{{{lower_latex}}}^{{{bound_latex}}} {_to_latex(expr)} \\, d{v_lat} = {value_latex}"
            return {
                "ok": True,
                "result": result,
                "latex": latex_str,
                "steps": steps,
                "expr": expr,
                "value_expr": res_val,
                "error": None,
                "status": status,
                "interior_singularities": [],
                "variable": str(var_sym.name),
            }

        # Discontinuous only at upper bound b (e.g. 1/sqrt(1-x) on [0, 1])
        if upper_singular and not lower_singular:
            t_sym = sp.Symbol("t")
            steps.append(
                f"ปริพันธ์ไม่ตรงแบบชนิดที่ 2 (จุดไม่ต่อเนื่องที่ขอบบน ${v_lat} = {bound_latex}$):\n"
                f"\\lim_{{t \\to {bound_latex}^-}} \\int_{{{lower_latex}}}^{{t}} \\left({_to_latex(expr)}\\right) \\, d{v_lat}\n"
                f"(ฟังก์ชันมีลิมิตเข้าสู่อนันต์ที่ขอบบน ในขณะที่ฟังก์ชันต่อเนื่องที่ขอบล่าง จึงแปลงเป็นรูปลิมิตเข้าใกล้ทางซ้าย)"
            )
            antideriv = _get_antiderivative(expr, var_sym)
            diff_t = None
            diff_t_tex = None
            if antideriv is not None:
                try:
                    t_eval = antideriv.subs(var_sym, t_sym)
                    lower_eval = antideriv.subs(var_sym, lower)
                    diff_t = sp.simplify(t_eval - lower_eval)
                    diff_t_tex = _to_latex(diff_t)
                    lower_sub_tex = f"\\left({_to_latex(lower_eval)}\\right)" if str(lower_eval).startswith("-") else _to_latex(lower_eval)
                    t_sub_tex = _to_latex(t_eval)

                    if diff_t_tex != f"{t_sub_tex} - {lower_sub_tex}":
                        bounds_eval_str = f"\\left({t_sub_tex}\\right) - {lower_sub_tex} = {diff_t_tex}"
                    else:
                        bounds_eval_str = f"\\left({t_sub_tex}\\right) - {lower_sub_tex}"

                    steps.append(
                        f"หาปฏิยานุพันธ์และแทนค่าขอบเขต $t$:\n"
                        f"\\int_{{{lower_latex}}}^{{t}} \\left({_to_latex(expr)}\\right) \\, d{v_lat} = "
                        f"\\left[ {_to_latex(antideriv)} \\right]_{{{lower_latex}}}^{{t}} = {bounds_eval_str}"
                    )
                except Exception:
                    diff_t = None

            try:
                res_val = _to_real_roots(sp.integrate(expr, (var_sym, lower, upper)))
            except Exception:
                res_val = None
            status = _classify_improper(res_val) if res_val is not None else "unsupported"
            if status == "unsupported" and diff_t is not None and not diff_t.has(sp.Integral):
                try:
                    lim_val = _to_real_roots(sp.limit(diff_t, t_sym, upper, "-"))
                    lim_status = _classify_improper(lim_val)
                    if lim_status != "unsupported":
                        res_val = lim_val
                        status = lim_status
                except Exception:
                    pass
            if status == "finite":
                result = _safe_float(res_val)
                value_latex = _to_latex(res_val)
                if diff_t_tex:
                    steps.append(
                        f"คำนวณค่าลิมิตเมื่อ $t \\to {bound_latex}^-$:\n"
                        f"\\lim_{{t \\to {bound_latex}^-}} \\left({diff_t_tex}\\right) = {value_latex}"
                    )
                steps.append(f"สรุปผลลัพธ์: ลิมิตมีค่าจริงจำกัด เท่ากับ ${_format_approx_eq(value_latex, result)}$ ดังนั้นปริพันธ์ **ลู่เข้า (Converges)**")
            elif status == "divergent":
                result = None
                value_latex = "\\text{diverges}"
                div_lim = _resolve_divergent_limit(res_val, diff_t, t_sym, upper, "-")
                div_rhs = _format_divergent_limit_rhs(div_lim)
                if diff_t_tex:
                    steps.append(
                        f"คำนวณค่าลิมิตเมื่อ $t \\to {bound_latex}^-$:\n"
                        f"\\lim_{{t \\to {bound_latex}^-}} \\left({diff_t_tex}\\right) = {div_rhs}"
                    )
                steps.append("สรุปผลลัพธ์: ลิมิตลู่ออกสู่อนันต์ ดังนั้นปริพันธ์ **ลู่ออก (Diverges)**")
            else:
                result = None
                value_latex = "\\text{unsupported}"
                steps.append("ระบบยังไม่สามารถคำนวณลิมิตในรูปแบบปิดได้ (เป็นข้อจำกัดการคำนวณเชิงสัญลักษณ์ของระบบ)")

            latex_str = f"\\int_{{{lower_latex}}}^{{{bound_latex}}} {_to_latex(expr)} \\, d{v_lat} = {value_latex}"
            return {
                "ok": True,
                "result": result,
                "latex": latex_str,
                "steps": steps,
                "expr": expr,
                "value_expr": res_val,
                "error": None,
                "status": status,
                "interior_singularities": [],
                "variable": str(var_sym.name),
            }

        # 4.2b Discontinuous at both bounds (e.g. 1/sqrt(1-x**2) on [-1, 1], 1/sqrt(x*(1-x)) on [0, 1])
        if lower_singular and upper_singular:
            mid = sp.nsimplify((lower + upper) / 2)
            mid_latex = _to_latex(mid)
            steps.append(
                f"ปริพันธ์ไม่ตรงแบบชนิดที่ 2: พบจุดที่ฟังก์ชันไม่ต่อเนื่องที่ขอบทั้งสอง "
                f"${v_lat} = {lower_latex}$ และ ${v_lat} = {bound_latex}$ "
                f"จึงแยกช่วงที่จุดกึ่งกลาง ${v_lat} = {mid_latex}$ แล้วรวมสองลิมิต:\n"
                f"$$\\lim_{{t \\to {lower_latex}^+}} \\int_{{t}}^{{{mid_latex}}} f({v_lat})\\,d{v_lat}"
                f" + \\lim_{{s \\to {bound_latex}^-}} \\int_{{{mid_latex}}}^{{s}} f({v_lat})\\,d{v_lat}$$"
            )

            antideriv = _get_antiderivative(expr, var_sym)
            lp = rp = None
            ls = rs = "unsupported"
            if antideriv is not None and not antideriv.has(sp.Integral):
                steps.append(
                    f"หาปฏิยานุพันธ์:\n"
                    f"$$\\int \\left({_to_latex(expr)}\\right) \\, d{v_lat} = {_to_latex(antideriv)}$$"
                )
                try:
                    t_sym = sp.Symbol("t", real=True)
                    s_sym = sp.Symbol("s", real=True)
                    f_mid = antideriv.subs(var_sym, mid)
                    left_diff = sp.simplify(f_mid - antideriv.subs(var_sym, t_sym))
                    right_diff = sp.simplify(antideriv.subs(var_sym, s_sym) - f_mid)
                    lp = _to_real_roots(sp.limit(left_diff, t_sym, lower, "+"))
                    rp = _to_real_roots(sp.limit(right_diff, s_sym, upper, "-"))
                    ls = _classify_improper(lp)
                    rs = _classify_improper(rp)
                    left_outcome = f" = {_to_latex(lp)}$" if ls == "finite" else f"$ {_format_part_outcome(ls, lp)}"
                    right_outcome = f" = {_to_latex(rp)}$" if rs == "finite" else f"$ {_format_part_outcome(rs, rp)}"
                    steps.append(
                        f"แทนค่าขอบเขตและคำนวณลิมิตที่ปลายทั้งสอง:\n"
                        f"- ช่วงซ้าย ($t \\to {lower_latex}^+$): "
                        f"$\\lim_{{t \\to {lower_latex}^+}} \\left[ {_to_latex(antideriv)} \\right]_{{t}}^{{{mid_latex}}} = "
                        f"\\lim_{{t \\to {lower_latex}^+}} \\left({_to_latex(left_diff)}\\right){left_outcome}\n"
                        f"- ช่วงขวา ($s \\to {bound_latex}^-$): "
                        f"$\\lim_{{s \\to {bound_latex}^-}} \\left[ {_to_latex(antideriv)} \\right]_{{{mid_latex}}}^{{s}} = "
                        f"\\lim_{{s \\to {bound_latex}^-}} \\left({_to_latex(right_diff)}\\right){right_outcome}"
                    )
                except Exception:
                    ls = rs = "unsupported"

            res_val = None
            unreliable = True
            if ls == "finite" and rs == "finite":
                res_val = sp.simplify(lp + rp)
                status = "finite"
                unreliable = False
            elif ls == "divergent" or rs == "divergent":
                res_val = sp.oo
                status = "divergent"
                unreliable = False
            else:
                res_val = _to_real_roots(sp.integrate(expr, (var_sym, lower, upper)))
                # A Piecewise antiderivative can leave an unevaluated Integral, a zoo or
                # an imaginary constant; that is not evidence of divergence, so refuse
                # to classify it instead of guessing.
                unreliable = (
                    res_val.has(sp.Integral) or res_val.has(sp.zoo)
                    or res_val.has(sp.I) or res_val.has(sp.oo, -sp.oo)
                )

            if unreliable:
                status = "unsupported"
                result = None
                value_latex = "\\text{unsupported}"
                steps.append("ระบบไม่สามารถหาค่าลิมิตของสองช่วงในรูปแบบปิดได้")
            else:
                status = _classify_improper(res_val)
                if status == "finite":
                    result = _safe_float(res_val)
                    value_latex = _to_latex(res_val)
                    steps.append(
                        f"สรุปผลลัพธ์: สองลิมิตลู่เข้าสู่ค่าจำกัด รวมได้ $\\int_{{{lower_latex}}}^{{{bound_latex}}} {_to_latex(expr)} \\, d{v_lat} = {_format_approx_eq(value_latex, result)}$"
                    )
                elif status == "divergent":
                    result = None
                    value_latex = "\\text{diverges}"
                    steps.append("ผลลัพธ์: มีอย่างน้อยหนึ่งช่วงที่ลู่ออก จึงสรุปว่า **ปริพันธ์ลู่ออก (Diverges)**")
                else:
                    result = None
                    value_latex = "\\text{unsupported}"

            latex_str = f"\\int_{{{lower_latex}}}^{{{bound_latex}}} {_to_latex(expr)} \\, d{v_lat} = {value_latex}"
            return {
                "ok": True,
                "result": result,
                "latex": latex_str,
                "steps": steps,
                "expr": expr,
                "value_expr": res_val,
                "error": None,
                "status": status,
                "interior_singularities": [],
                "variable": str(var_sym.name),
            }

        # 4.3 No singularities on [a, b] (standard definite integral)
        steps.append(
            f"ข้อสังเกต: ฟังก์ชันมีความต่อเนื่องตลอดช่วงปิด $[{lower_latex}, {bound_latex}]$ "
            f"จึงจัดเป็นปริพันธ์จำกัดเขตปกติ (Proper Definite Integral)"
        )
        antideriv = sp.integrate(expr, var_sym)
        steps.append(
            f"หาปฏิยานุพันธ์ $F({v_lat}) = {_to_latex(antideriv)}$ "
            f"และแทนค่าขอบเขต: $[F({v_lat})]_{{{lower_latex}}}^{{{bound_latex}}} = {_to_latex(antideriv.subs(var_sym, upper))} - {_to_latex(antideriv.subs(var_sym, lower))}$"
        )
        res_val = _to_real_roots(sp.integrate(expr, (var_sym, lower, upper)))
        if res_val.has(sp.I):
            steps.append("เงื่อนไขโดเมน: ผลการคำนวณให้ค่าเป็นจำนวนเชิงซ้อน จึงไม่อยู่ในโดเมนของปริพันธ์ในระบบจำนวนจริง")
            steps.append("ผลลัพธ์: ฟังก์ชันอยู่นอกโดเมนจำนวนจริง ไม่สามารถคำนวณในระบบจำนวนจริงได้")
            return {
                "ok": True,
                "result": None,
                "latex": f"\\int_{{{lower_latex}}}^{{{bound_latex}}} {_to_latex(expr)} \\, d{v_lat} = \\text{{outside domain}}",
                "steps": steps,
                "expr": expr,
                "value_expr": None,
                "error": None,
                "status": "outside_domain",
                "interior_singularities": [],
                "variable": str(var_sym.name),
            }

        status = _classify_improper(res_val)
        result = _safe_float(res_val)
        value_latex = _to_latex(res_val)

        if status == "divergent":
            result = None
            value_latex = "\\text{diverges}"
            steps.append("ผลลัพธ์: ลิมิตลู่ออกสู่อนันต์ จึงสรุปว่า **ปริพันธ์ลู่ออก (Diverges)**")
        elif status == "finite" and result is not None:
            steps.append(
                f"สรุปผลลัพธ์: $\\int_{{{lower_latex}}}^{{{bound_latex}}} \\left({_to_latex(expr)}\\right) \\, d{v_lat} = {_format_approx_eq(value_latex, result)}$"
            )
        else:
            steps.append(
                f"สรุปผลลัพธ์: $\\int_{{{lower_latex}}}^{{{bound_latex}}} \\left({_to_latex(expr)}\\right) \\, d{v_lat} = {value_latex}$"
            )

        latex_str = f"\\int_{{{lower_latex}}}^{{{bound_latex}}} {_to_latex(expr)} \\, d{v_lat} = {value_latex}"
        return {
            "ok": True,
            "result": result,
            "latex": latex_str,
            "steps": steps,
            "expr": expr,
            "value_expr": res_val,
            "error": None,
            "status": status,
            "interior_singularities": [],
            "variable": str(var_sym.name),
        }

    except Exception as exc:
        # Keep SymPy internals in the server log; students get a plain Thai message.
        print(f"[improper_solver] {type(exc).__name__}: {exc}", file=sys.stderr)
        v_name = str(var_sym.name) if "var_sym" in locals() and var_sym is not None else "x"
        expr_tex = _to_latex(expr) if "expr" in locals() and expr is not None else str(expr_str)
        low_tex = lower_latex if "lower_latex" in locals() else _format_bound_latex(a)
        up_tex = bound_latex if "bound_latex" in locals() else _format_bound_latex(b)
        return {
            "ok": True,
            "result": None,
            "latex": f"\\int_{{{low_tex}}}^{{{up_tex}}} {expr_tex} \\, d{v_name} = \\text{{unsupported}}",
            "steps": (steps if "steps" in locals() else []) + [
                "ข้อจำกัดของระบบ: ระบบยังไม่สามารถคำนวณปริพันธ์นี้ในรูปแบบปิดได้ (เกินขอบเขตการคำนวณเชิงสัญลักษณ์ของระบบ)"
            ],
            "expr": expr if "expr" in locals() else None,
            "value_expr": None,
            "error": None,
            "status": "unsupported",
            "interior_singularities": [],
            "variable": v_name,
        }
