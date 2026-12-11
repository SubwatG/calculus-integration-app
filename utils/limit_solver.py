"""utils/limit_solver.py: Limit evaluation and approach solver.

Computes limits of single-variable calculus functions at finite points or infinity,
returning pedagogical steps under the Universal Step Contract:
  {
      "ok": bool,
      "result": float | None,
      "latex": str,
      "steps": list[str],
      "expr": sympy.Expr,
      "error": str | None,
  }
"""
import math
import re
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
from utils.limit_analysis import analyze_finite_limit, real_odd_root_branch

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


def _parse_input(expr_str: str) -> sp.Expr:
    clean = (expr_str or "").strip()
    if not clean:
        raise ValueError("กรุณาระบุฟังก์ชันที่ต้องการหาลิมิต")
    clean = sanitize_math_input(clean)
    try:
        parsed = parse_expr(clean, transformations=TRANSFORMATIONS, local_dict=LOCAL_MATH_DICT)
    except Exception as exc:
        raise ValueError(
            "รูปแบบสมการไม่ถูกต้อง กรุณาตรวจสอบวงเล็บ เครื่องหมายคูณ หรือชื่อฟังก์ชัน (เช่น (x**2-4)/(x-2), sin(x)/x)"
        ) from exc
    if not isinstance(parsed, sp.Basic):
        raise ValueError("รูปแบบสมการไม่ถูกต้อง กรุณาตรวจสอบนิพจน์อีกครั้ง")
    return parsed


def _parse_target_a(a_val: float | int | str | sp.Expr) -> sp.Expr:
    """Parse input point a into SymPy Expression (supports numbers, pi, e, and inf, -inf)."""
    if isinstance(a_val, (int, float)):
        return sp.Rational(str(a_val))
    if isinstance(a_val, sp.Expr):
        return a_val
    s = str(a_val).strip()
    if not s:
        return sp.Integer(0)
    s_clean = s.lower().replace(" ", "")
    if s_clean in ("inf", "+inf", "oo", "+oo", "infinity", "+infinity"):
        return sp.oo
    if s_clean in ("-inf", "-oo", "-infinity"):
        return -sp.oo
    s = sanitize_math_input(s)
    return parse_expr(s, transformations=TRANSFORMATIONS, local_dict=LOCAL_MATH_DICT)


def _format_point_str(a_sp: sp.Expr) -> str:
    r"""Format target point a_sp as concise string or LaTeX, e.g. 2, \pi/2, \infty."""
    if a_sp == sp.oo:
        return "\\infty"
    if a_sp == -sp.oo:
        return "-\\infty"
    try:
        f = float(a_sp.evalf())
        if abs(f - round(f)) < 1e-6:
            return str(int(round(f)))
    except Exception:
        pass
    return _to_latex(a_sp)


def _format_samples(a_sp: sp.Expr) -> tuple[str, str]:
    """Generate example values of x approaching a from left (x < a) and right (x > a)."""
    if a_sp == sp.oo:
        return "10, 50, 100", "N/A"
    if a_sp == -sp.oo:
        return "N/A", "-10, -50, -100"
    try:
        a_num = float(a_sp.evalf())
        if abs(a_num - round(a_num)) < 1e-6:
            a_int = int(round(a_num))
            s_left = f"{a_int - 0.1:g}, {a_int - 0.01:g}, {a_int - 0.001:g}"
            s_right = f"{a_int + 0.1:g}, {a_int + 0.01:g}, {a_int + 0.001:g}"
        else:
            s_left = f"{a_num - 0.1:.3g}, {a_num - 0.01:.3g}, {a_num - 0.001:.3g}"
            s_right = f"{a_num + 0.1:.3g}, {a_num + 0.01:.3g}, {a_num + 0.001:.3g}"
        return s_left, s_right
    except Exception:
        return "a - 0.1, a - 0.01", "a + 0.1, a + 0.01"



# ---------------------------------------------------------------------------
# Pedagogical Decision Hierarchy for limit approach
#   Level 1: Direct Substitution        (continuous function at that point)
#   Level 2: Indeterminate 0/0          factorization and cancellation
#   Level 3: Special Trig Limit         lim sin(g)/g = 1 (Fundamental Trig Limit)
#   Level 4: Infinite Limit c/0         two-sided denominator sign analysis -> ±∞
#   Level 5: Absolute Value / Piecewise explicit left/right limit evaluation
#   Level 6: Oscillating                no limit exists due to oscillation
#   Level 7: End Behavior (±∞)          horizontal asymptote (branch a -> ±∞)
# ---------------------------------------------------------------------------


def _safe_simplify(e: sp.Expr) -> sp.Expr:
    """Simplify expression without raising exception, returning original if failed."""
    try:
        return sp.simplify(e)
    except Exception:
        return e


def _is_zero_expr(e) -> bool:
    """Check if expression evaluates to zero."""
    if e is None:
        return False
    try:
        return bool(_safe_simplify(e) == 0)
    except Exception:
        return False


def _as_finite_float(e) -> float | None:
    r"""Return float if e is a finite real number, otherwise None."""
    if e is None:
        return None
    try:
        if not getattr(e, "is_number", False):
            return None
    except Exception:
        return None
    if getattr(e, "is_finite", None) is not True:
        return None
    try:
        f = float(e.evalf())
    except Exception:
        return None
    return f if math.isfinite(f) else None


def _detect_special_trig_limit(expr: sp.Expr, var_sym: sp.Symbol, a_sp: sp.Expr):
    r"""Detect fundamental trigonometric limit form lim sin(g)/g = 1.

    Returns (g, L) when expr = L · sin(g)/g with g -> 0 as var -> a, else None.
    """
    try:
        sin_atoms = expr.atoms(sp.sin)
    except Exception:
        return None
    for sin_atom in sin_atoms:
        if not getattr(sin_atom, "args", None):
            continue
        g = sin_atom.args[0]
        if g == 0:
            continue
        try:
            if not _is_zero_expr(g.subs(var_sym, a_sp)):
                continue
            ratio = _safe_simplify(expr / (sp.sin(g) / g))
        except Exception:
            continue
        try:
            if ratio.free_symbols:
                continue
        except Exception:
            continue
        if getattr(ratio, "is_finite", None) is not True:
            continue
        return g, ratio
    return None


def _steps_direct_substitution(expr: sp.Expr, a_str: str, v_lat: str, f_a: sp.Expr):
    r"""Level 1: Direct Substitution Property."""
    expr_tex = _to_latex(expr)
    f_a_tex = _to_latex(f_a)
    steps = [
        f"ตรวจสอบการแทนค่าโดยตรง: ฟังก์ชัน $f({v_lat}) = {expr_tex}$ เป็นฟังก์ชันต่อเนื่อง ณ จุด ${v_lat} = {a_str}$ และการแทนค่าตรงไม่เกิดรูปแบบยังไม่กำหนด จึงใช้สมบัติการแทนค่าโดยตรงได้ทันที",
        f"แทนค่า ${v_lat} = {a_str}$ ลงในฟังก์ชัน: $f({a_str}) = {f_a_tex}$",
        f"สรุปผลค่าลิมิต (ลิมิตของฟังก์ชันต่อเนื่องเท่ากับค่าฟังก์ชันที่จุดนั้น): \\lim_{{{v_lat} \\to {a_str}}} \\left({expr_tex}\\right) = f({a_str}) = {f_a_tex}",
    ]
    latex_str = f"\\lim_{{{v_lat} \\to {a_str}}} {expr_tex} = {f_a_tex}"
    return steps, _as_finite_float(f_a), latex_str


def _steps_indeterminate_factoring(expr: sp.Expr, var_sym: sp.Symbol, a_sp: sp.Expr,
                                   a_str: str, v_lat: str, lim_val: sp.Expr):
    r"""Level 2: Indeterminate form 0/0 (factorization and cancellation)."""
    expr_tex = _to_latex(expr)
    try:
        num_e, den_e = sp.fraction(sp.together(expr))
    except Exception:
        num_e, den_e = expr, sp.Integer(1)
    num_f = sp.factor(num_e)
    den_f = sp.factor(den_e)
    num_tex = _to_latex(num_f)
    den_tex = _to_latex(den_f)
    did_factor = (num_f != num_e) or (den_f != den_e)

    try:
        reduced = sp.cancel(expr)
    except Exception:
        reduced = expr
    if reduced == expr:
        reduced = _safe_simplify(expr)
    reduce_changed = (reduced != expr)
    reduced_tex = _to_latex(reduced)

    sub_val = None
    try:
        sub_val = _safe_simplify(reduced.subs(var_sym, a_sp))
    except Exception:
        sub_val = None
    val_float = _as_finite_float(sub_val)
    if val_float is None:
        sub_val = _safe_simplify(lim_val)
        val_float = _as_finite_float(sub_val)
    val_tex = _to_latex(sub_val)

    steps = [
        f"ตรวจสอบการแทนค่าเบื้องต้น: แทน ${v_lat} = {a_str}$ ตรง ๆ ทั้งเศษและส่วนได้รูป $\\frac{{0}}{{0}}$ ซึ่งเป็นรูปแบบยังไม่กำหนด จึงยังสรุปค่าลิมิตไม่ได้ ต้องจัดรูปพีชคณิตก่อน",
    ]

    if did_factor:
        steps.append(
            f"การจัดรูปพีชคณิต (แยกตัวประกอบ): แยกตัวประกอบของทั้งตัวเศษและตัวส่วน\n${expr_tex} = \\frac{{{num_tex}}}{{{den_tex}}}$"
        )
    else:
        steps.append(
            f"การจัดรูปพีชคณิต (แยกตัวประกอบ): ตรวจสอบตัวประกอบของตัวเศษและตัวส่วนแล้ว ยังไม่พบตัวร่วมที่ตัดกันได้โดยตรง จึงต้องจัดรูปด้วยเทคนิคอื่นต่อไป\n$f({v_lat}) = {expr_tex}$"
        )

    if reduce_changed:
        steps.append(
            f"การตัดทอนตัวร่วม: เพราะการหา $\\lim_{{{v_lat} \\to {a_str}}}$ หมายถึง ${v_lat} \\neq {a_str}$ (ค่าไม่เท่ากับ {a_str} พอดี) ตัวร่วมจึงไม่เป็นศูนย์และตัดทอนได้อย่างถูกต้อง เหลือรูปอย่างง่าย\n"
            f"${expr_tex} = {reduced_tex}$\n"
            f"(เมื่อ ${v_lat} \\neq {a_str}$)"
        )
        steps.append(
            f"แทนค่าลงในรูปที่จัดแล้ว:\n"
            f"\\lim_{{{v_lat} \\to {a_str}}} \\left({reduced_tex}\\right) = {val_tex}"
        )
    else:
        steps.append(
            f"การจัดรูปต่อ (คูณด้วยสังยุค / เอกลักษณ์ตรีโกณมิติ): เพราะตัดทอนตัวร่วมตรง ๆ ไม่ได้ ต้องใช้เทคนิคอื่นกำจัดรูป $\\frac{{0}}{{0}}$ โดยอาศัยหลักการเดิมว่า ${v_lat} \\neq {a_str}$ ตลอดเวลาในการเข้าใกล้"
        )
        steps.append(
            f"สรุปค่าลิมิตจากรูปที่จัดแล้ว: $\\lim_{{{v_lat} \\to {a_str}}} \\left({reduced_tex}\\right) = {val_tex}$"
        )

    steps.append(
        f"สรุปผลค่าลิมิต: \\lim_{{{v_lat} \\to {a_str}}} \\left({expr_tex}\\right) = {val_tex}"
    )
    latex_str = f"\\lim_{{{v_lat} \\to {a_str}}} {expr_tex} = {val_tex}"
    return steps, val_float, latex_str


def _steps_special_trig(expr: sp.Expr, a_str: str, v_lat: str, g: sp.Expr, L: sp.Expr):
    r"""Level 3: Fundamental Trigonometric Limit."""
    expr_tex = _to_latex(expr)
    g_tex = _to_latex(g)
    l_tex = _to_latex(L)
    steps = [
        f"ตรวจสอบการแทนค่าเบื้องต้น: แทน ${v_lat} = {a_str}$ ตรง ๆ ได้ $\\frac{{0}}{{0}}$ (รูปแบบยังไม่กำหนด) แต่โจทย์นี้อยู่ในรูปของลิมิตตรีโกณมิติพื้นฐานที่ทราบค่าได้จากทฤษฎีบท",
        f"ทฤษฎีบทลิมิตตรีโกณมิติพื้นฐาน: $\\lim_{{{g_tex} \\to 0}} \\frac{{\\sin({g_tex})}}{{{g_tex}}} = 1$ (พิสูจน์ได้ด้วยทฤษฎีบทบีบ) และขณะที่ ${v_lat} \\to {a_str}$ จะได้ ${g_tex} \\to 0$",
        f"จัดรูปโจทย์ให้ตรงกับทฤษฎีบท: ${expr_tex} = {l_tex} \\cdot \\frac{{\\sin({g_tex})}}{{{g_tex}}}$",
        f"สรุปผลค่าลิมิต: \\lim_{{{v_lat} \\to {a_str}}} \\left({expr_tex}\\right) = {l_tex} \\cdot 1 = {l_tex}",
    ]
    latex_str = f"\\lim_{{{v_lat} \\to {a_str}}} {expr_tex} = {l_tex}"
    return steps, _as_finite_float(L), latex_str


def _steps_infinite_asymptote(expr: sp.Expr, a_str: str, v_lat: str,
                              lim_left: sp.Expr, lim_right: sp.Expr,
                              a_dir_left: str, a_dir_right: str,
                              s_left_ex: str, s_right_ex: str):
    r"""Level 4: Infinite limits (c/0 with c != 0) and vertical asymptotes.

    Analyzes denominator sign behavior from left and right explicitly.
    """
    expr_tex = _to_latex(expr)
    left_tex = _to_latex(lim_left)
    right_tex = _to_latex(lim_right)

    def _side_note(val) -> str:
        if val == sp.oo:
            return f"ค่าของ $f({v_lat})$ เป็นบวกและมีขนาดเพิ่มขึ้นอย่างไม่มีขอบเขต พุ่งขึ้นสู่อนันต์ ($+\\infty$)"
        if val == -sp.oo:
            return f"ค่าของ $f({v_lat})$ ติดลบและมีขนาดเพิ่มขึ้นอย่างไม่มีขอบเขต พุ่งลงสู่ลบอนันต์ ($-\\infty$)"
        return f"ค่าของ $f({v_lat})$ มีแนวโน้มลู่เข้าหาค่าคงที่ {_to_latex(val)}"

    steps = [
        f"ตรวจสอบการแทนค่า: ขณะที่ ${v_lat} \\to {a_str}$ ตัวเศษลู่เข้าหาค่าคงที่ที่ไม่ใช่ศูนย์ ($c \\neq 0$) แต่ตัวส่วนลู่เข้าสู่ $0$ (รูป $\\frac{{c}}{{0}}$) ค่าฟังก์ชันจึงไม่มีขอบเขต ต้องวิเคราะห์เครื่องหมายจากทั้งสองฝั่งของ ${v_lat} = {a_str}$ (เส้นกำกับแนวดิ่ง / Vertical Asymptote)",
        f"พิจารณาลิมิตทางซ้าย (Left-hand limit, ${v_lat} \\to {a_dir_left}$): ลองแทนค่า ${v_lat} = {s_left_ex} \\dots$ เพื่อดูเครื่องหมาย\n{_side_note(lim_left)}\n\\lim_{{{v_lat} \\to {a_dir_left}}} \\left({expr_tex}\\right) = {left_tex}",
        f"พิจารณาลิมิตทางขวา (Right-hand limit, ${v_lat} \\to {a_dir_right}$): ลองแทนค่า ${v_lat} = {s_right_ex} \\dots$ เพื่อดูเครื่องหมาย\n{_side_note(lim_right)}\n\\lim_{{{v_lat} \\to {a_dir_right}}} \\left({expr_tex}\\right) = {right_tex}",
    ]

    if lim_left == lim_right and left_tex == right_tex:
        steps.append(
            f"สรุปผล: เครื่องหมายของตัวส่วนจากทั้งสองฝั่งเหมือนกัน ทำให้ $\\lim_{{{v_lat} \\to {a_dir_left}}} f({v_lat}) = \\lim_{{{v_lat} \\to {a_dir_right}}} f({v_lat}) = {left_tex}$ ลิมิตลู่ออกสู่อนันต์ (Diverges) และเส้นตรง ${v_lat} = {a_str}$ เป็นเส้นกำกับแนวดิ่ง\n\\lim_{{{v_lat} \\to {a_str}}} \\left({expr_tex}\\right) = {left_tex}"
        )
    else:
        steps.append(
            f"สรุปผล: เครื่องหมายของตัวส่วนจากสองฝั่งต่างกัน จึงได้ $\\lim_{{{v_lat} \\to {a_dir_left}}} f({v_lat}) = {left_tex} \\neq \\lim_{{{v_lat} \\to {a_dir_right}}} f({v_lat}) = {right_tex}$ เส้นกราฟแยกออกจากกันคนละทิศทาง จึงสรุปว่าไม่มีลิมิต\n\\lim_{{{v_lat} \\to {a_str}}} \\left({expr_tex}\\right) \\quad \\text{{(does not exist)}}"
        )

    if lim_left == lim_right and left_tex == right_tex:
        latex_str = f"\\lim_{{{v_lat} \\to {a_str}}} {expr_tex} = {left_tex}"
    else:
        latex_str = f"\\lim_{{{v_lat} \\to {a_str}}} {expr_tex} \\quad \\text{{(does not exist)}}"
    return steps, None, latex_str


def _detect_exponential_limit(expr: sp.Expr, var: sp.Symbol, a_sp: sp.Expr):
    """Detect if expression contains exponential b**(u(x)) where u(x) has a pole at a."""
    for p in expr.atoms(sp.Pow):
        b, exp = p.as_base_exp()
        if b.is_number and b.is_real and b > 0 and b != 1 and exp.has(var):
            try:
                pos_h = sp.Symbol("h_exp_chk", positive=True)
                exp_lim = sp.limit(exp.subs(var, a_sp + pos_h), pos_h, 0)
                if exp_lim in (sp.oo, -sp.oo):
                    return True, b, exp, p
            except Exception:
                pass
    return False, None, None, None


def _steps_exponential_pole(expr: sp.Expr, a_str: str, v_lat: str,
                            base_val: sp.Expr, exp_expr: sp.Expr, pow_expr: sp.Expr,
                            lim_left: sp.Expr, lim_right: sp.Expr,
                            a_dir_left: str, a_dir_right: str,
                            a_sp: sp.Expr | None = None):
    r"""Level 4b: Exponential limit with pole in exponent, e.g. b**(1/x) as x -> 0.

    The limit of the whole expression and the limit of the power subterm are
    reported separately so the text never presents the value of the whole
    expression as the value of ``b**u`` (they differ for e.g. 1/(1+2**(1/x))).
    """
    expr_tex = _to_latex(expr)
    left_tex = _to_latex(lim_left)
    right_tex = _to_latex(lim_right)
    b_lat = _to_latex(base_val)
    exp_lat = _to_latex(exp_expr)
    pow_lat = _to_latex(pow_expr)

    pos_h = sp.Symbol("h_exp_step", positive=True)
    var_sym = _get_variable(expr)
    if a_sp is not None:
        try:
            u_left = sp.limit(exp_expr.subs(var_sym, a_sp - pos_h), pos_h, 0)
            u_right = sp.limit(exp_expr.subs(var_sym, a_sp + pos_h), pos_h, 0)
            p_left = base_val ** u_left if u_left in (sp.oo, -sp.oo) else sp.limit(pow_expr.subs(var_sym, a_sp - pos_h), pos_h, 0)
            p_right = base_val ** u_right if u_right in (sp.oo, -sp.oo) else sp.limit(pow_expr.subs(var_sym, a_sp + pos_h), pos_h, 0)
        except Exception:
            u_left = u_right = p_left = p_right = None
    else:
        u_left = u_right = p_left = p_right = None

    u_left_lat = _to_latex(u_left) if u_left is not None else "-\\infty"
    u_right_lat = _to_latex(u_right) if u_right is not None else "\\infty"
    p_left_lat = _to_latex(p_left) if p_left is not None else "?"
    p_right_lat = _to_latex(p_right) if p_right is not None else "?"

    left_explanation = (
        f"เลขชี้กำลัง ${exp_lat} \\to {u_left_lat}$ ส่งผลให้พจน์ ${pow_lat} \\to {p_left_lat}$ "
        f"และค่าของฟังก์ชันทั้งก้อนลู่เข้าสู่ {left_tex}"
    )
    right_explanation = (
        f"เลขชี้กำลัง ${exp_lat} \\to {u_right_lat}$ ส่งผลให้พจน์ ${pow_lat} \\to {p_right_lat}$ "
        f"และค่าของฟังก์ชันทั้งก้อนลู่เข้าสู่ {right_tex}"
    )

    steps = [
        f"ตรวจสอบพฤติกรรมเลขชี้กำลัง: เมื่อ ${v_lat} \\to {a_str}$ พจน์เลขชี้กำลัง ${exp_lat}$ มีค่าพุ่งสู่อนันต์ จึงต้องวิเคราะห์พฤติกรรมแยกฝั่งซ้ายและขวาอย่างชัดเจน",
        f"พิจารณาลิมิตทางซ้าย (Left-hand limit, ${v_lat} \\to {a_dir_left}$): {left_explanation}\n\\lim_{{{v_lat} \\to {a_dir_left}}} \\left({expr_tex}\\right) = {left_tex}",
        f"พิจารณาลิมิตทางขวา (Right-hand limit, ${v_lat} \\to {a_dir_right}$): {right_explanation}\n\\lim_{{{v_lat} \\to {a_dir_right}}} \\left({expr_tex}\\right) = {right_tex}",
    ]

    if lim_left == lim_right:
        steps.append(
            f"สรุปผล: ลิมิตทั้งสองฝั่งเท่ากัน ($\\lim_{{{v_lat} \\to {a_dir_left}}} f({v_lat}) = \\lim_{{{v_lat} \\to {a_dir_right}}} f({v_lat}) = {left_tex}$)\n"
            f"\\lim_{{{v_lat} \\to {a_str}}} \\left({expr_tex}\\right) = {left_tex}"
        )
        latex_str = f"\\lim_{{{v_lat} \\to {a_str}}} {expr_tex} = {left_tex}"
    else:
        steps.append(
            f"สรุปผล: ลิมิตทางซ้ายและขวาไม่เท่ากัน ($\\lim_{{{v_lat} \\to {a_dir_left}}} f({v_lat}) = {left_tex} \\neq {right_tex} = \\lim_{{{v_lat} \\to {a_dir_right}}} f({v_lat})$) จึงสรุปว่าไม่มีลิมิตสองด้าน\n"
            f"\\lim_{{{v_lat} \\to {a_str}}} \\left({expr_tex}\\right) \\quad \\text{{(does not exist)}}"
        )
        latex_str = f"\\lim_{{{v_lat} \\to {a_str}}} {expr_tex} \\quad \\text{{(does not exist)}}"

    return steps, None, latex_str


def _steps_abs_piecewise(expr: sp.Expr, a_str: str, v_lat: str,
                         lim_left: sp.Expr, lim_right: sp.Expr,
                         a_dir_left: str, a_dir_right: str,
                         s_left_ex: str, s_right_ex: str, has_abs: bool):
    r"""Level 5: Absolute value and piecewise limits evaluated from both sides."""
    expr_tex = _to_latex(expr)
    left_tex = _to_latex(lim_left)
    right_tex = _to_latex(lim_right)

    if has_abs:
        why = f"โจทย์มีพจน์ค่าสัมบูรณ์ (Absolute Value) ซึ่งมีนิยามไม่เหมือนกันสองฝั่งของจุด ${v_lat} = {a_str}$ จึงต้องพิจารณาลิมิตทีละฝั่งอย่างชัดเจน"
        left_unwrap = f"เมื่อ ${v_lat} < {a_str}$ นิพจน์ภายในค่าสัมบูรณ์เป็นลบ จึงปลดค่าสัมบูรณ์เป็น $-({v_lat} - {a_str}) = {a_str} - {v_lat}$"
        right_unwrap = f"เมื่อ ${v_lat} > {a_str}$ นิพจน์ภายในค่าสัมบูรณ์เป็นบวก จึงปลดค่าสัมบูรณ์ได้ตรง ๆ เป็น ${v_lat} - {a_str}$"
    else:
        why = f"โจทย์เป็นฟังก์ชันแบ่งช่วง (Piecewise) ที่มีสูตรนิยามไม่เหมือนกันสองฝั่งของจุด ${v_lat} = {a_str}$ จึงต้องพิจารณาลิมิตทีละฝั่ง"
        left_unwrap = f"เลือกใช้สูตรของฟังก์ชันเมื่อ ${v_lat} < {a_str}$"
        right_unwrap = f"เลือกใช้สูตรของฟังก์ชันเมื่อ ${v_lat} > {a_str}$"

    steps = [
        f"ข้อสังเกตสำคัญ: {why}",
        f"พิจารณาลิมิตทางซ้าย (Left-hand limit, ${v_lat} \\to {a_dir_left}$): {left_unwrap} แล้วแทนค่าตัวอย่าง ${v_lat} = {s_left_ex} \\dots$\n\\lim_{{{v_lat} \\to {a_dir_left}}} \\left({expr_tex}\\right) = {left_tex}",
        f"พิจารณาลิมิตทางขวา (Right-hand limit, ${v_lat} \\to {a_dir_right}$): {right_unwrap} แล้วแทนค่าตัวอย่าง ${v_lat} = {s_right_ex} \\dots$\n\\lim_{{{v_lat} \\to {a_dir_right}}} \\left({expr_tex}\\right) = {right_tex}",
    ]

    if lim_left == lim_right and _as_finite_float(lim_left) is not None:
        result = float(lim_left)
        steps.append(
            f"สรุปผล: ลิมิตจากสองฝั่งให้ค่าเดียวกัน ({left_tex} = {right_tex}) กล่าวคือ $\\lim_{{{v_lat} \\to {a_dir_left}}} f({v_lat}) = \\lim_{{{v_lat} \\to {a_dir_right}}} f({v_lat}) = {left_tex}$ จึงสรุปได้ว่าลิมิตสองด้านมีค่าเท่ากับ {left_tex}\n\\lim_{{{v_lat} \\to {a_str}}} \\left({expr_tex}\\right) = {left_tex}"
        )
        latex_str = f"\\lim_{{{v_lat} \\to {a_str}}} {expr_tex} = {left_tex}"
    else:
        result = None
        steps.append(
            f"สรุปผล: ลิมิตจากสองฝั่งให้ค่าไม่เท่ากัน ($\\lim_{{{v_lat} \\to {a_dir_left}}} f({v_lat}) = {left_tex} \\neq \\lim_{{{v_lat} \\to {a_dir_right}}} f({v_lat}) = {right_tex}$) กราฟเกิดรอยกระโดด (Jump Discontinuity) จึงสรุปว่าไม่มีลิมิต\n\\lim_{{{v_lat} \\to {a_str}}} \\left({expr_tex}\\right) \\quad \\text{{(does not exist)}}"
        )
        latex_str = f"\\lim_{{{v_lat} \\to {a_str}}} {expr_tex} \\quad \\text{{(does not exist)}}"
    return steps, result, latex_str


def _steps_generic_finite(expr: sp.Expr, a_str: str, v_lat: str, lim_val: sp.Expr):
    r"""Fallback for finite real limits requiring algebraic transformation."""
    expr_tex = _to_latex(expr)
    val_tex = _to_latex(_safe_simplify(lim_val))
    steps = [
        "การจัดรูปเชิงพีชคณิต: โจทย์นี้ไม่อยู่ในรูปแบบการแทนค่าตรง รูปแบบ 0/0 แบบตรีโกณมิติพื้นฐาน หรือแบบค่าสัมบูรณ์ จึงจัดรูปนิพจน์และใช้ทฤษฎีบทที่เกี่ยวข้อง (เช่น ทฤษฎีบทบีบ / การจัดรูปเศษส่วน) ก่อนแทนค่า",
        f"พิจารณาค่าลิมิต: \\lim_{{{v_lat} \\to {a_str}}} \\left({expr_tex}\\right) = {val_tex}",
        f"สรุปผลค่าลิมิต: \\lim_{{{v_lat} \\to {a_str}}} \\left({expr_tex}\\right) = {val_tex}",
    ]
    latex_str = f"\\lim_{{{v_lat} \\to {a_str}}} {expr_tex} = {val_tex}"
    return steps, _as_finite_float(_safe_simplify(lim_val)), latex_str


def compute_limit_near(expr_str: str, a: float | int | str | sp.Expr = 0.0) -> dict:
    r"""Compute limit as var -> a (supports real numbers, pi, e, and inf, -inf).

    Pedagogical Decision Hierarchy:
      Level 1: Direct substitution
      Level 2: Indeterminate 0/0 (factorization and cancellation)
      Level 3: Fundamental trigonometric limit
      Level 4: Infinite limit & vertical asymptote
      Level 5: Absolute value & piecewise evaluation
      Level 6: Oscillating behavior
      Level 7: End behavior at infinity
    """
    try:
        clean_str, diff_var = _clean_calculus_input(expr_str)
        expr = _parse_input(clean_str)
        if diff_var is not None:
            var_sym = sp.Symbol(diff_var)
        else:
            var_sym = _get_variable(expr)
        v_lat = _to_latex(var_sym)
        a_sp = _parse_target_a(a)

        # ---------------------------------------------------------
        # Level 7: Limits at infinity var -> +oo or var -> -oo
        # ---------------------------------------------------------
        if a_sp in (sp.oo, -sp.oo):
            is_pos_inf = (a_sp == sp.oo)
            dir_tex = "\\infty" if is_pos_inf else "-\\infty"
            x_desc = (
                f"มีค่าเป็นบวกเพิ่มขึ้นอย่างมหาศาล (${v_lat} \\to +\\infty$)"
                if is_pos_inf
                else f"มีค่าเป็นลบลดลงอย่างมหาศาล (${v_lat} \\to -\\infty$)"
            )

            try:
                lim_val = sp.limit(real_odd_root_branch(expr), var_sym, a_sp)
            except Exception:
                lim_val = None

            is_oscillating = isinstance(lim_val, AccumulationBounds)
            if is_oscillating:
                status = "dne"
                result = None
                latex_str = f"\\lim_{{{v_lat} \\to {dir_tex}}} {_to_latex(expr)} \\quad \\text{{(does not exist)}}"
                steps = [
                    f"กำหนดโจทย์ลิมิตที่อนันต์ (End Behavior): เมื่อตัวแปร ${v_lat}$ {x_desc}\n\\lim_{{{v_lat} \\to {dir_tex}}} \\left({_to_latex(expr)}\\right)",
                    f"การวิเคราะห์พฤติกรรม: ฟังก์ชันมีการแกว่งกวัดขึ้นลงไม่สิ้นสุด (Oscillating) ในช่วง ${_to_latex(lim_val)}$ เมื่อ ${v_lat} \\to {dir_tex}$ จึงไม่ลู่เข้าหาค่าคงที่ใด",
                    f"สรุปผล (ไม่มีลิมิตเนื่องจากการแกว่งกวัด): \\lim_{{{v_lat} \\to {dir_tex}}} \\left({_to_latex(expr)}\\right) \\quad \\text{{(does not exist)}}",
                ]
            elif lim_val in (sp.oo, -sp.oo):
                status = "infinite"
                result = None
                latex_str = f"\\lim_{{{v_lat} \\to {dir_tex}}} {_to_latex(expr)} = {_to_latex(lim_val)}"
                steps = [
                    f"กำหนดโจทย์ลิมิตที่อนันต์ (End Behavior): เมื่อตัวแปร ${v_lat}$ {x_desc}\n\\lim_{{{v_lat} \\to {dir_tex}}} \\left({_to_latex(expr)}\\right)",
                    f"การวิเคราะห์พฤติกรรม: ค่าฟังก์ชันเพิ่มขึ้น/ลดลงอย่างไม่มีขอบเขต พุ่งไปสู่ ${_to_latex(lim_val)}$",
                    f"สรุปผล (ลิมิตลู่ออกสู่อนันต์): \\lim_{{{v_lat} \\to {dir_tex}}} \\left({_to_latex(expr)}\\right) = {_to_latex(lim_val)}",
                ]
            elif lim_val is not None and getattr(lim_val, "is_finite", False) and getattr(lim_val, "is_real", False):
                status = "finite"
                result = float(lim_val.evalf())
                latex_str = f"\\lim_{{{v_lat} \\to {dir_tex}}} {_to_latex(expr)} = {_to_latex(lim_val)}"
                steps = [
                    f"กำหนดโจทย์ลิมิตที่อนันต์ (End Behavior): เมื่อตัวแปร ${v_lat}$ {x_desc}\n\\lim_{{{v_lat} \\to {dir_tex}}} \\left({_to_latex(expr)}\\right)",
                    f"การวิเคราะห์พฤติกรรมและการจัดรูป: เมื่อ ${v_lat} \\to {dir_tex}$ พจน์ที่มีกำลังต่ำกว่าจะถูกครอบงำด้วยพจน์กำลังสูงสุด ส่งผลให้ค่าฟังก์ชันลู่เข้าสู่ค่าคงที่ ${_to_latex(lim_val)}$ เกิดเป็นเส้นกำกับแนวนอน $y = {_to_latex(lim_val)}$",
                    f"พิจารณาค่าลิมิต: \\lim_{{{v_lat} \\to {dir_tex}}} \\left({_to_latex(expr)}\\right) = {_to_latex(lim_val)}",
                    f"สรุปผลค่าลิมิตที่อนันต์ (เส้นกำกับแนวนอน): \\lim_{{{v_lat} \\to {dir_tex}}} \\left({_to_latex(expr)}\\right) = {_to_latex(lim_val)}",
                ]
            else:
                status = "unsupported"
                result = None
                latex_str = f"\\lim_{{{v_lat} \\to {dir_tex}}} {_to_latex(expr)} \\quad \\text{{(unsupported)}}"
                steps = [
                    f"กำหนดโจทย์ลิมิตที่อนันต์: \\lim_{{{v_lat} \\to {dir_tex}}} \\left({_to_latex(expr)}\\right)",
                    "ไม่สามารถสรุปค่าลิมิตที่อนันต์ได้จากข้อมูลการคำนวณในระบบ",
                ]

            return {
                "ok": True,
                "result": result,
                "latex": latex_str,
                "steps": steps,
                "expr": expr,
                "error": None,
                "status": status,
                "left_limit": lim_val if not is_pos_inf else None,
                "right_limit": lim_val if is_pos_inf else None,
                "is_oscillating": is_oscillating,
                "a_sp": a_sp,
                "is_infinite": True,
                "variable": str(var_sym.name),
            }

        # ---------------------------------------------------------
        # Finite point limit var -> a (finite number or symbol)
        # ---------------------------------------------------------
        a_num = float(a_sp.evalf())
        analysis = analyze_finite_limit(expr, var_sym, a_sp)
        lim_left = analysis["left_limit"]
        lim_right = analysis["right_limit"]
        status = analysis["status"]
        is_oscillating = analysis["is_oscillating"]

        a_str = _format_point_str(a_sp)
        a_dir_left = f"\\left({a_str}\\right)^-" if r"\frac" in a_str else f"{a_str}^-"
        a_dir_right = f"\\left({a_str}\\right)^+" if r"\frac" in a_str else f"{a_str}^+"
        s_left_ex, s_right_ex = _format_samples(a_sp)
        expr_tex = _to_latex(expr)

        steps = [
            f"กำหนดโจทย์ลิมิตที่ต้องการหา: ศึกษาพฤติกรรมของค่าฟังก์ชัน $f({v_lat})$ เมื่อค่าตัวแปร ${v_lat}$ ขยับเข้าใกล้จุด ${v_lat} = {a_str}$ (โดยที่ ${v_lat} \\neq {a_str}$)\n\\lim_{{{v_lat} \\to {a_str}}} \\left({expr_tex}\\right)",
        ]
        result = None
        latex_str = f"\\lim_{{{v_lat} \\to {a_str}}} {expr_tex} \\quad \\text{{(unsupported)}}"

        if status == "right_only":
            steps.append(
                f"ข้อสังเกตโดเมน: ฟังก์ชันไม่นิยามบนระบบจำนวนจริงทางซ้ายของ ${v_lat} = {a_str}$ (เช่น รากที่สองหรือลอการิทึม) จึงพิจารณาเฉพาะลิมิตทางขวาเท่านั้น"
            )
            steps.append(
                f"พิจารณาลิมิตทางขวา: สัญลักษณ์ ${v_lat} \\to {a_dir_right}$ หมายถึงให้ค่า ${v_lat}$ ค่อย ๆ ขยับเข้าใกล้ ${a_str}$ จากฝั่งขวาบนเส้นจำนวน (โดยที่ ${v_lat} > {a_str}$ เช่น ${v_lat} = {s_right_ex} \\dots$)\n\\lim_{{{v_lat} \\to {a_dir_right}}} \\left({expr_tex}\\right) = {_to_latex(lim_right)}"
            )
            if getattr(lim_right, "is_finite", False) and getattr(lim_right, "is_real", False):
                result = float(lim_right)
            latex_str = f"\\lim_{{{v_lat} \\to {a_dir_right}}} {expr_tex} = {_to_latex(lim_right)}"
        elif status == "left_only":
            steps.append(
                f"ข้อสังเกตโดเมน: ฟังก์ชันไม่นิยามบนระบบจำนวนจริงทางขวาของ ${v_lat} = {a_str}$ จึงพิจารณาเฉพาะลิมิตทางซ้ายเท่านั้น"
            )
            steps.append(
                f"พิจารณาลิมิตทางซ้าย: สัญลักษณ์ ${v_lat} \\to {a_dir_left}$ หมายถึงให้ค่า ${v_lat}$ ค่อย ๆ ขยับเข้าใกล้ ${a_str}$ จากฝั่งซ้ายบนเส้นจำนวน (โดยที่ ${v_lat} < {a_str}$ เช่น ${v_lat} = {s_left_ex} \\dots$)\n\\lim_{{{v_lat} \\to {a_dir_left}}} \\left({expr_tex}\\right) = {_to_latex(lim_left)}"
            )
            if getattr(lim_left, "is_finite", False) and getattr(lim_left, "is_real", False):
                result = float(lim_left)
            latex_str = f"\\lim_{{{v_lat} \\to {a_dir_left}}} {expr_tex} = {_to_latex(lim_left)}"
        elif not analysis["has_real_approach"]:
            if analysis.get("defined_at_point"):
                steps.append(
                    f"ข้อสังเกตโดเมน: ฟังก์ชันนิยามบนระบบจำนวนจริงเฉพาะที่จุด ${v_lat} = {a_str}$ เท่านั้น "
                    f"แต่ไม่นิยามในย่านใกล้เคียงรอบจุดนี้ จึงไม่มีจุดอื่นในโดเมนจริงให้ ${v_lat}$ เข้าใกล้ "
                    f"ลิมิต ณ จุดนี้จึงไม่นิยาม (ไม่ได้เท่ากับค่าฟังก์ชันที่จุด)"
                )
            else:
                steps.append(
                    f"ข้อสังเกตโดเมน: ฟังก์ชันไม่นิยามบนระบบจำนวนจริงทั้งที่จุด ${v_lat} = {a_str}$ "
                    f"และในย่านใกล้เคียงรอบจุดนี้ จึงไม่มีจุดในโดเมนจริงให้ ${v_lat}$ เข้าใกล้ "
                    f"ลิมิต ณ จุดนี้จึงไม่นิยามในระบบจำนวนจริง"
                )
            steps.append(
                f"สรุปผล: ไม่สามารถหาลิมิตได้\n\\lim_{{{v_lat} \\to {a_str}}} \\left({expr_tex}\\right) \\quad \\text{{(ไม่มีจุดในโดเมนจริงให้เข้าใกล้)}}"
            )
            result = None
            latex_str = f"\\lim_{{{v_lat} \\to {a_str}}} {expr_tex} \\quad \\text{{(ไม่มีจุดในโดเมนจริงให้เข้าใกล้)}}"
        elif is_oscillating:
            # Level 6: Oscillating behavior
            status = "dne"
            left_osc = isinstance(lim_left, AccumulationBounds)
            right_osc = isinstance(lim_right, AccumulationBounds)
            if left_osc and right_osc:
                if lim_left == lim_right:
                    obs_text = (
                        f"ข้อสังเกต: ฟังก์ชันมีการแกว่งกวัดไม่สิ้นสุดในช่วง ${_to_latex(lim_left)}$ "
                        f"เมื่อเข้าใกล้จุด ${v_lat} = {a_str}$ ค่าจึงไม่ลู่เข้าหาจำนวนจริงใดจำนวนหนึ่ง"
                    )
                else:
                    obs_text = (
                        f"ข้อสังเกต: ฟังก์ชันมีการแกว่งกวัดไม่สิ้นสุดทางซ้ายในช่วง ${_to_latex(lim_left)}$ "
                        f"และทางขวาในช่วง ${_to_latex(lim_right)}$ "
                        f"เมื่อเข้าใกล้จุด ${v_lat} = {a_str}$ ค่าจึงไม่ลู่เข้าหาจำนวนจริงใดจำนวนหนึ่ง"
                    )
            elif left_osc:
                obs_text = (
                    f"ข้อสังเกต: ฟังก์ชันมีการแกว่งกวัดไม่สิ้นสุดทางซ้ายในช่วง ${_to_latex(lim_left)}$ "
                    f"เมื่อเข้าใกล้จุด ${v_lat} = {a_str}$ ค่าจึงไม่ลู่เข้าหาจำนวนจริงใดจำนวนหนึ่ง"
                )
            elif right_osc:
                obs_text = (
                    f"ข้อสังเกต: ฟังก์ชันมีการแกว่งกวัดไม่สิ้นสุดทางขวาในช่วง ${_to_latex(lim_right)}$ "
                    f"เมื่อเข้าใกล้จุด ${v_lat} = {a_str}$ ค่าจึงไม่ลู่เข้าหาจำนวนจริงใดจำนวนหนึ่ง"
                )
            else:
                obs_text = (
                    f"ข้อสังเกต: ฟังก์ชันมีการแกว่งกวัดไม่สิ้นสุดเมื่อเข้าใกล้จุด ${v_lat} = {a_str}$ "
                    f"ค่าจึงไม่ลู่เข้าหาจำนวนจริงใดจำนวนหนึ่ง"
                )
            steps.append(obs_text)
            steps.append(
                f"สรุปผล (ไม่มีลิมิตเนื่องจากการแกว่งกวัด): \\lim_{{{v_lat} \\to {a_str}}} \\left({expr_tex}\\right) \\quad \\text{{(does not exist)}}"
            )
            result = None
            latex_str = f"\\lim_{{{v_lat} \\to {a_str}}} {expr_tex} \\quad \\text{{(does not exist)}}"
        else:
            # -----------------------------------------------------
            # Pedagogical Decision Hierarchy (Levels 1-5)
            # -----------------------------------------------------
            try:
                f_a = _safe_simplify(real_odd_root_branch(expr).subs(var_sym, a_sp))
            except Exception:
                f_a = None
            f_a_num = _as_finite_float(f_a)

            try:
                num_e, den_e = sp.fraction(sp.together(expr))
            except Exception:
                num_e, den_e = expr, sp.Integer(1)
            try:
                num_at = num_e.subs(var_sym, a_sp)
            except Exception:
                num_at = None
            try:
                den_at = den_e.subs(var_sym, a_sp)
            except Exception:
                den_at = None
            is_00 = _is_zero_expr(num_at) and _is_zero_expr(den_at)

            try:
                has_abs = bool(expr.atoms(sp.Abs))
            except Exception:
                has_abs = False
            try:
                has_piecewise = bool(expr.atoms(sp.Piecewise))
            except Exception:
                has_piecewise = False
            is_jump = has_abs or has_piecewise
            sides_infinite = (lim_left in (sp.oo, -sp.oo)) or (lim_right in (sp.oo, -sp.oo))

            is_exp, b_val, exp_expr, pow_expr = _detect_exponential_limit(expr, var_sym, a_sp)
            if is_exp:
                body_steps, result, latex_str = _steps_exponential_pole(
                    expr, a_str, v_lat, b_val, exp_expr, pow_expr, lim_left, lim_right,
                    a_dir_left, a_dir_right, a_sp,
                )
                steps += body_steps
            elif is_jump:
                # Level 5: Absolute Value / Piecewise
                body_steps, result, latex_str = _steps_abs_piecewise(
                    expr, a_str, v_lat, lim_left, lim_right,
                    a_dir_left, a_dir_right, s_left_ex, s_right_ex, has_abs,
                )
                steps += body_steps
            elif status == "finite" and f_a_num is not None and (f_a - lim_left).is_zero is True:
                # Level 1: Direct Substitution
                body_steps, result, latex_str = _steps_direct_substitution(expr, a_str, v_lat, f_a)
                steps += body_steps
            elif status == "finite":
                trig_pair = _detect_special_trig_limit(expr, var_sym, a_sp)
                if trig_pair is not None:
                    # Level 3: Fundamental Trigonometric Limit
                    g, L_val = trig_pair
                    body_steps, result, latex_str = _steps_special_trig(expr, a_str, v_lat, g, L_val)
                    steps += body_steps
                elif is_00:
                    # Level 2: Indeterminate Form 0/0 -> Factor and Cancel
                    body_steps, result, latex_str = _steps_indeterminate_factoring(
                        expr, var_sym, a_sp, a_str, v_lat, lim_left,
                    )
                    steps += body_steps
                else:
                    body_steps, result, latex_str = _steps_generic_finite(expr, a_str, v_lat, lim_left)
                    steps += body_steps
            elif status == "infinite" or (status == "dne" and sides_infinite):
                # Level 4: Infinite Limit / Vertical Asymptote
                body_steps, result, latex_str = _steps_infinite_asymptote(
                    expr, a_str, v_lat, lim_left, lim_right,
                    a_dir_left, a_dir_right, s_left_ex, s_right_ex,
                )
                steps += body_steps
            elif status == "dne":
                steps.append(
                    f"สรุปผล (ไม่มีลิมิตสองด้านเนื่องจากลิมิตซ้ายไม่เท่ากับลิมิตขวา): เส้นกราฟจากฝั่งซ้ายและฝั่งขวาแยกออกจากกันและไม่มาบรรจบกันที่จุดเดียวกัน\n\\lim_{{{v_lat} \\to {a_dir_left}}} f({v_lat}) = {_to_latex(lim_left)} \\neq \\lim_{{{v_lat} \\to {a_dir_right}}} f({v_lat}) = {_to_latex(lim_right)}\n\\lim_{{{v_lat} \\to {a_str}}} \\left({expr_tex}\\right) \\quad \\text{{(does not exist)}}"
                )
                result = None
                latex_str = f"\\lim_{{{v_lat} \\to {a_str}}} {expr_tex} \\quad \\text{{(does not exist)}}"
            else:
                steps.append("ไม่สามารถสรุปค่าลิมิตสองด้านได้จากข้อมูลการคำนวณในระบบ")
                result = None

        return {
            "ok": True,
            "result": result,
            "latex": latex_str,
            "steps": steps,
            "expr": expr,
            "error": None,
            "status": status,
            "left_limit": lim_left,
            "right_limit": lim_right,
            "has_real_approach": analysis["has_real_approach"],
            "defined_at_point": analysis.get("defined_at_point", False),
            "is_oscillating": is_oscillating,
            "a_sp": a_sp,
            "a_str": a_str,
            "a_dir_left": a_dir_left,
            "a_dir_right": a_dir_right,
            "is_infinite": False,
            "variable": str(var_sym.name),
        }
    except Exception as e:
        return {
            "ok": False,
            "result": None,
            "latex": "",
            "steps": [],
            "expr": None,
            "error": f"ไม่สามารถคำนวณได้: {e}",
            "status": "error",
            "left_limit": None,
            "right_limit": None,
        }


def is_function_undefined_at_point(res: dict) -> bool:
    """True only when f(a) is provably undefined (nan/zoo); never guessed.

    Used to label a removable discontinuity (a hole); it is not used to infer the
    solving method.
    """
    expr = res.get("expr")
    a_sp = res.get("a_sp")
    var_name = res.get("variable", "x")
    if expr is None or a_sp is None or a_sp in (sp.oo, -sp.oo):
        return False
    try:
        value = expr.subs(sp.Symbol(var_name), a_sp)
        return bool(value.has(sp.nan, sp.zoo))
    except Exception:
        return False


def format_one_sided_limit(value) -> str | None:
    """Short unicode label for a one-sided limit value, or None when unknown."""
    if value is None:
        return None
    if value == sp.oo:
        return "+∞"
    if value == -sp.oo:
        return "-∞"
    try:
        if getattr(value, "is_finite", None) is True and getattr(value, "is_real", None) is True:
            f = float(value)
            if f.is_integer():
                return str(int(f))
            return f"{f:.4f}"
    except Exception:
        return None
    return None


def format_limit_case_feedback(res: dict) -> tuple[str, str]:
    """Short per-case summary built only from fields the solver actually reports.

    Deliberately avoids inventing a method: a finite limit is not assumed to come
    from substitution/algebra (it may be an end-behaviour limit or a transcendental
    value); an "infinite" status is not assumed to come from a vanishing denominator;
    and a "dne" is not assumed to come from unequal one-sided values, because
    oscillation also yields "dne".

    Returns (level, text) where level is one of success/info/warning.
    """
    status = res.get("status")
    result = res.get("result")

    if status == "finite" and result is not None:
        if res.get("is_infinite"):
            return "success", (
                "**สรุป:** เมื่อตัวแปรมีขนาดใหญ่ขึ้นเรื่อย ๆ "
                f"ค่าฟังก์ชันลู่เข้าสู่ค่าคงที่ {result:.4f}"
            )
        if is_function_undefined_at_point(res):
            return "success", (
                f"**สรุป:** ค่าลิมิตเท่ากับ {result:.4f} "
                "แม้ฟังก์ชันไม่นิยามที่จุด a "
                "ลิมิตจึงไม่ขึ้นกับค่าของฟังก์ชันที่จุดนั้น"
            )
        return "success", f"**สรุป:** ค่าลิมิตเท่ากับ {result:.4f}"

    if status == "infinite":
        if res.get("is_infinite"):
            return "warning", (
                "**สรุป:** เมื่อตัวแปรมีขนาดใหญ่ขึ้นเรื่อย ๆ "
                "ค่าฟังก์ชันลู่ออกอย่างไม่มีขอบเขต จึงไม่มีค่าลิมิตเป็นจำนวนจริง"
            )
        return "warning", (
            "**สรุป:** ค่าฟังก์ชันลู่ออกสู่อนันต์ทั้งสองฝั่งเมื่อเข้าใกล้จุด a "
            "(เส้นกำกับแนวดิ่ง) ลิมิตจึงไม่เป็นจำนวนจริง"
        )

    if status == "dne":
        if res.get("has_real_approach") is False:
            if res.get("defined_at_point"):
                return "info", (
                    "**สรุป:** ฟังก์ชันนิยามบนระบบจำนวนจริงเฉพาะที่จุดนี้เท่านั้น "
                    "แต่ไม่มีจุดอื่นในโดเมนจริงรอบจุดให้เข้าใกล้ "
                    "ลิมิต ณ จุดนี้จึงไม่นิยาม"
                )
            return "info", (
                "**สรุป:** ฟังก์ชันไม่นิยามบนระบบจำนวนจริงทั้งที่จุดนี้และในย่านใกล้เคียง "
                "จึงไม่มีจุดในโดเมนจริงให้เข้าใกล้ ลิมิต ณ จุดนี้จึงไม่นิยาม"
            )
        if res.get("is_oscillating"):
            return "warning", (
                "**สรุป:** ค่าฟังก์ชันแกว่งกวัดไม่หยุดนิ่งเมื่อเข้าใกล้จุดนี้ "
                "จึงไม่ลู่เข้าหาค่าใดค่าหนึ่ง ลิมิตหาค่าไม่ได้"
            )
        left_s = format_one_sided_limit(res.get("left_limit"))
        right_s = format_one_sided_limit(res.get("right_limit"))
        if left_s is not None and right_s is not None:
            return "warning", (
                f"**สรุป:** ลิมิตทางซ้าย ({left_s}) "
                f"ไม่เท่ากับลิมิตทางขวา ({right_s}) ลิมิตสองด้านจึงหาค่าไม่ได้"
            )
        return "warning", "**สรุป:** ลิมิตสองด้านหาค่าไม่ได้"

    if status == "right_only":
        return "info", (
            "**สรุป:** ฟังก์ชันไม่นิยามทางซ้ายของจุดนี้ จึงพิจารณาเฉพาะลิมิตทางขวา"
        )
    if status == "left_only":
        return "info", (
            "**สรุป:** ฟังก์ชันไม่นิยามทางขวาของจุดนี้ จึงพิจารณาเฉพาะลิมิตทางซ้าย"
        )
    return "info", "**สรุป:** ระบบยังสรุปค่าไม่ได้ ต้องพิจารณาเพิ่มเติม"
