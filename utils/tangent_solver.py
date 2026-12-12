"""utils/tangent_solver.py: Tangent lines and derivatives solver.

Computes tangent line equation y = f'(a)(x - a) + f(a) and slope f'(a),
returning structured steps under the Universal Step Contract:
  {
      "ok": bool,
      "result": float | None,
      "latex": str,
      "steps": list[str],
      "expr": sympy.Expr,
      "error": str | None,
  }
"""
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

from utils.sympy_solver import (
    original_domain,
    LOCAL_MATH_DICT,
    _clean_calculus_input,
    _get_variable,
    sanitize_math_input,
)

X = sp.Symbol("x")


def _to_latex(sym_obj) -> str:
    lat = sp.latex(sym_obj, inv_trig_style="full")
    lat = lat.replace(r"\log", r"\ln")
    lat = re.sub(r"\\operatorname\{a(sin|cos|tan)\}", r"\\arc\1", lat)
    lat = re.sub(r"\\operatorname\{arc(cot|sec|csc)\}", r"\\arc\1", lat)
    lat = re.sub(r"(?<![a-zA-Z\\])a(sin|cos|tan)(?=\s*[\(\{\[_0-9]|\b)", r"\\arc\1", lat)
    return lat


H = sp.Symbol("h", real=True)


def _parse_input(expr_str: str) -> sp.Expr:
    clean = (expr_str or "").strip()
    if not clean:
        raise ValueError("กรุณาระบุฟังก์ชันที่ต้องการหาเส้นสัมผัส")
    clean = sanitize_math_input(clean)
    try:
        parsed = parse_expr(clean, transformations=TRANSFORMATIONS, local_dict=LOCAL_MATH_DICT)
    except Exception as exc:
        raise ValueError(
            "รูปแบบสมการไม่ถูกต้อง กรุณาตรวจสอบวงเล็บ เครื่องหมายคูณ หรือชื่อฟังก์ชัน (เช่น x**2, sin(x), sqrt(x))"
        ) from exc
    if not isinstance(parsed, sp.Basic):
        raise ValueError("รูปแบบสมการไม่ถูกต้อง กรุณาตรวจสอบนิพจน์อีกครั้ง")
    return parsed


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


def _real_odd_root_branch(expr: sp.Expr) -> sp.Expr:
    """Rewrite rational powers with an odd denominator to their real-valued branch.

    SymPy uses the principal complex branch, so ``(-1)**(2/3)`` becomes
    ``exp(2*pi*I/3)`` even though the graph students draw is the real one. For an odd
    denominator ``q``, the real value of ``base**(p/q)`` is
    ``|base|**(p/q)`` when ``p`` is even and ``sign(base)*|base|**(p/q)`` when ``p`` is
    odd. Only expressions used for one-sided probes go through this rewrite, so the
    existing finite-derivative path and its exact sympy results are untouched.
    """
    if not isinstance(expr, sp.Basic):
        return expr
    if getattr(expr, "is_Pow", False):
        base, exp = expr.as_base_exp()
        base = _real_odd_root_branch(base)
        exp = _real_odd_root_branch(exp)
        if exp.is_Rational and exp.q > 1 and exp.q % 2 == 1:
            p, q = int(exp.p), int(exp.q)
            magnitude = sp.Abs(base) ** sp.Rational(p, q)
            return sp.sign(base) * magnitude if p % 2 else magnitude
        return sp.Pow(base, exp)
    if not expr.args:
        return expr
    return expr.func(*[_real_odd_root_branch(arg) for arg in expr.args])


def _side_value_is_real(value) -> bool:
    """Whether a one-sided probe value lies on the real graph (no I, zoo or nan)."""
    if value is None or not isinstance(value, sp.Basic):
        return False
    if value.has(sp.I, sp.zoo, sp.nan, sp.oo, -sp.oo):
        return False
    try:
        return value.is_real is not False
    except Exception:
        return False


def _side_limit(expr_real: sp.Expr, var_sym: sp.Symbol, a_sym: sp.Expr, h_sym: sp.Symbol, direction: int):
    """Limit of the function as x -> a from one side, using h > 0 and direction -1 or +1.

    Returns None when the probe is not real, which means that side has no graph point.
    """
    probe = expr_real.subs(var_sym, a_sym + direction * h_sym)
    if not _side_value_is_real(probe):
        return None
    try:
        return _to_real_roots(sp.limit(probe, h_sym, 0, "+"))
    except Exception:
        return None


def _side_slope_limit(
    expr_real: sp.Expr,
    var_sym: sp.Symbol,
    a_sym: sp.Expr,
    h_sym: sp.Symbol,
    direction: int,
    fa_sym: sp.Expr,
):
    """One-sided limit of the difference quotient, or None when that side is absent."""
    try:
        quotient = (expr_real.subs(var_sym, a_sym + direction * h_sym) - fa_sym) / (direction * h_sym)
        return _to_real_roots(sp.limit(quotient, h_sym, 0, "+"))
    except Exception:
        return None


def _explain_diff_rule(expr: sp.Expr, var: sp.Symbol) -> str:
    """Explain differentiation rule applied to expression in clear mathematical notation."""
    v_str = str(var.name)
    elementary = (sp.sin, sp.cos, sp.tan, sp.exp, sp.log)
    if expr.func in elementary and expr.args[0] != var:
        inner = expr.args[0]
        inner_derivative = sp.diff(inner, var)
        inner_lat = _to_latex(inner)
        inner_derivative_lat = _to_latex(inner_derivative)
        if expr.func is sp.sin:
            outer_derivative = rf"\cos\left({inner_lat}\right)"
        elif expr.func is sp.cos:
            outer_derivative = rf"-\sin\left({inner_lat}\right)"
        elif expr.func is sp.tan:
            outer_derivative = rf"\sec^2\left({inner_lat}\right)"
        elif expr.func is sp.exp:
            outer_derivative = rf"e^{{{inner_lat}}}"
        else:
            outer_derivative = rf"\frac{{1}}{{{inner_lat}}}"
        domain_note = f" (เมื่อ ${inner_lat} > 0$)" if expr.func is sp.log else ""
        return (
            f"ใช้กฎลูกโซ่ โดยกำหนด $u = {inner_lat}$ และ $\\frac{{du}}{{d{v_str}}} = {inner_derivative_lat}$; "
            f"อนุพันธ์ฟังก์ชันชั้นนอกคือ ${outer_derivative}${domain_note}; "
            f"คูณอนุพันธ์ชั้นนอกกับอนุพันธ์ชั้นใน:\n"
            f"\\frac{{d}}{{d{v_str}}}\\left[{_to_latex(expr)}\\right] = {outer_derivative} \\cdot \\left({inner_derivative_lat}\\right)"
        )
    if isinstance(expr, sp.sin):
        return f"สูตรอนุพันธ์ไซน์: $\\frac{{d}}{{d{v_str}}}[\\sin({v_str})] = \\cos({v_str})$"
    if isinstance(expr, sp.cos):
        return f"สูตรอนุพันธ์โคไซน์: $\\frac{{d}}{{d{v_str}}}[\\cos({v_str})] = -\\sin({v_str})$"
    if isinstance(expr, sp.tan):
        return f"สูตรอนุพันธ์แทนเจนต์: $\\frac{{d}}{{d{v_str}}}[\\tan({v_str})] = \\sec^2({v_str})$"
    if isinstance(expr, sp.exp):
        return f"สูตรอนุพันธ์เอกซ์โพเนนเชียล: $\\frac{{d}}{{d{v_str}}}[e^{{{v_str}}}] = e^{{{v_str}}}$"
    if isinstance(expr, sp.log):
        return f"สูตรอนุพันธ์ลอการิทึม: $\\frac{{d}}{{d{v_str}}}[\\ln({v_str})] = \\frac{{1}}{{{v_str}}}$ (สำหรับ ${v_str} > 0$)"
    if expr.is_polynomial(var):
        deg = sp.degree(expr, var)
        if deg == 1:
            return f"สูตรอนุพันธ์เชิงเส้น: $\\frac{{d}}{{d{v_str}}}[c\\,{v_str}] = c$ และ $\\frac{{d}}{{d{v_str}}}[c] = 0$"
        return f"กฎยกกำลัง: $\\frac{{d}}{{d{v_str}}}[{v_str}^n] = n {v_str}^{{n-1}}$"
    if expr.has(sp.Pow):
        for p in expr.atoms(sp.Pow):
            base, _ = p.as_base_exp()
            if base != var and base.has(var):
                return f"กฎลูกโซ่: $\\frac{{d}}{{d{v_str}}}[u^n] = n u^{{n-1}} \\frac{{du}}{{d{v_str}}}$"
        return f"กฎยกกำลัง: $\\frac{{d}}{{d{v_str}}}[{v_str}^n] = n {v_str}^{{n-1}}$"
    numer, denom = expr.as_numer_denom()
    if denom != 1 and denom.has(var):
        return (
            f"กฎผลหาร (Quotient Rule): $\\frac{{d}}{{d{v_str}}}\\left[\\frac{{u}}{{v}}\\right] = "
            f"\\frac{{v \\frac{{du}}{{d{v_str}}} - u \\frac{{dv}}{{d{v_str}}}}}{{v^2}}$"
        )
    if expr.is_Mul:
        var_factors = [f for f in expr.args if f.has(var)]
        if len(var_factors) > 1:
            return f"กฎผลคูณ (Product Rule): $\\frac{{d}}{{d{v_str}}}[u \\cdot v] = u \\frac{{dv}}{{d{v_str}}} + v \\frac{{du}}{{d{v_str}}}$"
    if any(expr.has(cls) for cls in (sp.sin, sp.cos, sp.tan)):
        return f"กฎอนุพันธ์ฟังก์ชันตรีโกณมิติร่วมกับกฎลูกโซ่"
    return f"กฎการหาอนุพันธ์พื้นฐานร่วมกับกฎลูกโซ่"


def _format_tangent_algebra(v_lat: str, a_sym: sp.Expr, fa_sym: sp.Expr, slope_sym: sp.Expr, tangent_eq: sp.Expr) -> list[str]:
    lines = []
    m_lat = _to_latex(slope_sym)
    fa_lat = _to_latex(fa_sym)
    a_lat = _to_latex(a_sym)
    a_disp = f"({a_lat})" if (getattr(a_sym, "is_negative", False) or (a_sym.is_number and a_sym < 0)) else a_lat
    fa_sub_disp = f"({fa_lat})" if (getattr(fa_sym, "is_negative", False) or (fa_sym.is_number and fa_sym < 0)) else fa_lat
    simp_lat = _to_latex(sp.simplify(tangent_eq))

    if slope_sym == 0:
        lines.append(f"y - {fa_sub_disp} = 0")
        lines.append(f"y = {fa_lat}")
        return lines

    lines.append(f"y - {fa_sub_disp} = {m_lat}\\left({v_lat} - {a_disp}\\right)")

    if a_sym == 0:
        if fa_sym == 0:
            lines.append(f"y = {simp_lat}")
        else:
            lines.append(f"y - {fa_sub_disp} = {m_lat}{v_lat}")
            if getattr(fa_sym, "is_negative", False) or (fa_sym.is_number and fa_sym < 0):
                lines.append(f"y = {m_lat}{v_lat} + ({fa_lat})")
            else:
                lines.append(f"y = {m_lat}{v_lat} + {fa_lat}")
            if simp_lat != f"{m_lat}{v_lat} + {fa_lat}" and simp_lat != f"{m_lat}{v_lat} + ({fa_lat})":
                lines.append(f"y = {simp_lat}")
    else:
        ma_sym = sp.simplify(slope_sym * a_sym)
        ma_lat = _to_latex(ma_sym)
        ma_sub_disp = f"({ma_lat})" if (getattr(ma_sym, "is_negative", False) or (ma_sym.is_number and ma_sym < 0)) else ma_lat
        lines.append(f"y - {fa_sub_disp} = {m_lat}{v_lat} - {ma_sub_disp}")
        if fa_sym == 0:
            lines.append(f"y = {simp_lat}")
        else:
            fa_add = f"({fa_lat})" if (getattr(fa_sym, "is_negative", False) or (fa_sym.is_number and fa_sym < 0)) else fa_lat
            lines.append(f"y = {m_lat}{v_lat} - {ma_sub_disp} + {fa_add}")
            lines.append(f"y = {simp_lat}")

    return lines


def _format_substitution(expr: sp.Expr, var_sym: sp.Symbol, a_sym: sp.Expr) -> str:
    """Format evaluation step showing explicit substitution before computed value, e.g. f(0) = 0 + 2 = 2."""
    try:
        val = _to_real_roots(expr.subs(var_sym, a_sym))
        val_lat = _to_latex(val)
        sub_expr = expr.subs(var_sym, sp.UnevaluatedExpr(a_sym))
        sub_lat = _to_latex(sub_expr)
        if sub_lat != val_lat:
            return f"{sub_lat} = {val_lat}"
        return val_lat
    except Exception:
        return _to_latex(_to_real_roots(expr.subs(var_sym, a_sym)))


def _build_finite_tangent_steps(
    expr: sp.Expr,
    var_sym: sp.Symbol,
    a_sym: sp.Expr,
    fa_sym: sp.Expr,
    df: sp.Expr,
    slope_sym: sp.Expr,
    tangent_eq: sp.Expr,
) -> list[str]:
    v_lat = _to_latex(var_sym)
    a_lat = _to_latex(a_sym)
    a_disp = f"({a_lat})" if (getattr(a_sym, "is_negative", False) or (a_sym.is_number and a_sym < 0)) else a_lat
    fa_sub_disp = f"({_to_latex(fa_sym)})" if (getattr(fa_sym, "is_negative", False) or (fa_sym.is_number and fa_sym < 0)) else _to_latex(fa_sym)
    slope = float(slope_sym)

    # Step 1: Problem statement and objective
    step1 = (
        f"กำหนดโจทย์และเป้าหมาย: "
        f"กำหนดฟังก์ชันและจุดที่พิจารณา:\n"
        f"f({v_lat}) = {_to_latex(expr)}, \\quad a = {a_lat}\n"
        f"เป้าหมาย: หาสมการเส้นตรงสัมผัส $y - f(a) = f'(a)({v_lat} - a)$"
    )

    # Step 2: Tangency point (substitution into equation)
    sub_fa_lat = _format_substitution(expr, var_sym, a_sym)
    step2 = (
        f"คำนวณพิกัด y ของจุดสัมผัส: "
        f"แทนค่า ${v_lat} = {a_lat}$ ในฟังก์ชัน $f({v_lat})$:\n"
        f"f({a_lat}) = {sub_fa_lat}\n"
        f"ได้จุดสัมผัส $(a, f(a)) = ({a_lat}, {_to_latex(fa_sym)})$"
    )

    # Step 3: Find derivative function
    rule_desc = _explain_diff_rule(expr, var_sym)
    step3 = (
        f"หาอนุพันธ์ f'({v_lat}) เพื่อเป็นสูตรความชัน: "
        f"{rule_desc}\n"
        f"f'({v_lat}) = \\frac{{d}}{{d{v_lat}}}\\left[{_to_latex(expr)}\\right] = {_to_latex(df)}"
    )

    # Step 4: Evaluate point slope m = f'(a)
    sub_df_lat = _format_substitution(df, var_sym, a_sym)
    step4 = (
        f"แทนค่าจุดสัมผัสหาความชัน m = f'(a): "
        f"แทนค่า ${v_lat} = {a_lat}$ ในสูตรอนุพันธ์:\n"
        f"m = f'({a_lat}) = {sub_df_lat}"
    )

    # Step 5: Substitute into Point-Slope formula
    step5 = (
        f"แทนค่าในสมการรูปจุดและความชัน: "
        f"แทนจุด $({a_lat}, {_to_latex(fa_sym)})$ และความชัน $m = {_to_latex(slope_sym)}$ ลงในสูตร $y - f(a) = m({v_lat} - a)$:\n"
        f"y - {fa_sub_disp} = {_to_latex(slope_sym)}\\left({v_lat} - {a_disp}\\right)"
    )

    # Step 6: Rearrange into Slope-Intercept form y = mx + c
    algebra_lines = _format_tangent_algebra(v_lat, a_sym, fa_sym, slope_sym, tangent_eq)
    algebra_display = "\n".join(algebra_lines)
    c_val = sp.simplify(tangent_eq.subs(var_sym, 0))
    step6 = (
        f"จัดรูปสมการความชัน-จุดตัดแกน y = mx + c: "
        f"กระจายพจน์และย้ายข้างสมการ:\n"
        f"{algebra_display}\n"
        f"สมการเส้นสัมผัสคือ $y = {_to_latex(sp.simplify(tangent_eq))}$ (จุดตัดแกน $y$ คือ $(0, {_to_latex(c_val)})$)"
    )

    # Step 7: Additional concepts: Local Linear Approximation and Normal Line
    if slope_sym != 0:
        normal_m = -1 / slope_sym
        normal_eq = normal_m * (var_sym - a_sym) + fa_sym
        normal_simp = sp.simplify(normal_eq)
        normal_desc = (
            f"2. เส้นแนวฉาก: ความชันตั้งฉาก $m_{{\\perp}} = -\\frac{{1}}{{m}} = {_to_latex(normal_m)}$\n"
            f"y - {fa_sub_disp} = {_to_latex(normal_m)}\\left({v_lat} - {a_disp}\\right) \\implies y = {_to_latex(normal_simp)}"
        )
    else:
        normal_desc = (
            f"2. เส้นแนวฉาก: เส้นตรงแนวดิ่ง ${v_lat} = {a_lat}$"
        )

    step7 = (
        f"แนวคิดเพิ่มเติมและเส้นแนวฉาก: "
        f"1. การประมาณค่าเชิงเส้น: $L({v_lat}) = {_to_latex(sp.simplify(tangent_eq))}$ เมื่อ ${v_lat} \\approx {a_lat}$\n"
        f"{normal_desc}"
    )

    # Step 7 (additional concepts and normal line) temporarily hidden per requirements
    return [step1, step2, step3, step4, step5, step6]


def compute_tangent(expr_str: str, a: float) -> dict:
    """Compute tangent line slope f'(a) and equation y = f'(a)(x - a) + f(a)."""
    try:
        clean_str, diff_var = _clean_calculus_input(expr_str)
        expr = _parse_input(clean_str)
        if diff_var is not None:
            var_sym = sp.Symbol(diff_var)
        else:
            var_sym = _get_variable(expr)
        v_lat = _to_latex(var_sym)
        a_f = float(a)
        if a_f.is_integer():
            a_sym = sp.Integer(int(a_f))
        else:
            a_sym = a if isinstance(a, sp.Expr) and not a.has(sp.Float) else sp.Rational(str(a_f))
        a_lat = _to_latex(a_sym)
        defined, left, right = original_domain(clean_str, expr, var_sym, a_sym)
        if not defined or not (left and right):
            if not defined:
                message = "นิพจน์เดิมไม่กำหนดที่จุดนี้ จึงไม่มีจุดบนกราฟให้หาเส้นสัมผัส"
            elif left or right:
                side = "ซ้าย" if left else "ขวา"
                message = f"โดเมนของนิพจน์เดิมมีเฉพาะด้าน{side}ใกล้จุดนี้ จึงหาอนุพันธ์สองด้านไม่ได้"
            else:
                message = "ไม่มีจุดอื่นในโดเมนใกล้จุดนี้ จึงหาอนุพันธ์ไม่ได้"
            return {"ok": False, "result": None, "latex": "", "steps": [message],
                    "expr": expr, "error": message, "variable": var_sym.name,
                    "status": "undefined_point" if not defined else "non_differentiable"}
        is_vertical = False
        is_cusp = False

        try:
            fa_sym = _to_real_roots(expr.subs(var_sym, a_sym))
        except Exception as e:
            return {
                "ok": False,
                "result": None,
                "latex": "",
                "steps": [],
                "expr": expr,
                "error": f"ไม่สามารถแทนค่า f({a_lat}) ได้: {e}",
                "status": "error",
                "variable": str(var_sym.name),
            }

        if not (getattr(fa_sym, "is_real", False) and getattr(fa_sym, "is_finite", False)):
            return {
                "ok": False,
                "result": None,
                "latex": "",
                "steps": [
                    f"พิจารณาจุดที่ต้องการหาสัมผัส: {v_lat} = {a_lat}\n"
                    f"กำหนดฟังก์ชัน $f({v_lat}) = {_to_latex(expr)}$ ที่ ${v_lat} = {a_lat}$",
                    f"ตรวจสอบโดเมนของฟังก์ชัน: "
                    f"แทนค่า ${v_lat} = {a_lat}$ พบว่า $f({a_lat})$ ไม่นิยาม หรือไม่อยู่ในโดเมนจำนวนจริง",
                    f"สรุปผล: "
                    f"เนื่องจากฟังก์ชัน $f({v_lat})$ ไม่นิยามที่จุด ${v_lat} = {a_lat}$ จึงไม่มีจุดบนกราฟและไม่มีเส้นสัมผัส",
                ],
                "expr": expr,
                "error": f"ฟังก์ชัน f({v_lat}) ไม่นิยามที่จุด {v_lat} = {a_lat} (หรือไม่อยู่ในโดเมนจำนวนจริง)",
                "status": "undefined_point",
                "variable": str(var_sym.name),
            }

        pos_h = sp.Symbol("h_tan_pos", positive=True)

        # Check continuity at x = a for piecewise and step/sign functions
        if expr.has(sp.Piecewise, sp.sign, sp.floor, sp.ceiling, sp.Heaviside):
            try:
                f_left = _to_real_roots(sp.limit(expr.subs(var_sym, a_sym - pos_h), pos_h, 0))
                f_right = _to_real_roots(sp.limit(expr.subs(var_sym, a_sym + pos_h), pos_h, 0))
            except Exception:
                f_left, f_right = fa_sym, fa_sym

            # Discontinuity check: if either side doesn't equal fa_sym
            if (f_left is not None and f_right is not None) and (f_left != fa_sym or f_right != fa_sym):
                f_left_lat = _to_latex(f_left)
                f_right_lat = _to_latex(f_right)
                fa_lat = _to_latex(fa_sym)
                if f_left != f_right:
                    disc_desc = (
                        f"ลิมิตทางซ้ายและทางขวาไม่เท่ากัน "
                        f"($\\lim_{{{v_lat} \\to {a_lat}^-}} f({v_lat}) = {f_left_lat} \\neq {f_right_lat} = \\lim_{{{v_lat} \\to {a_lat}^+}} f({v_lat})$)"
                    )
                else:
                    disc_desc = (
                        f"ลิมิตของฟังก์ชันไม่เท่ากับค่าของฟังก์ชันที่จุดนั้น "
                        f"($\\lim_{{{v_lat} \\to {a_lat}}} f({v_lat}) = {f_left_lat} \\neq {fa_lat} = f({a_lat})$)"
                    )
                return {
                    "ok": True,
                    "result": None,
                    "latex": r"\text{(does not exist)}",
                    "steps": [
                        f"กำหนดโจทย์และจุดที่พิจารณา: $f({v_lat}) = {_to_latex(expr)}, \\quad a = {a_lat}$",
                        f"คำนวณพิกัดจุดบนกราฟ: $f({a_lat}) = {fa_lat}$ ได้จุด $(a, f(a)) = ({a_lat}, {fa_lat})$",
                        f"ตรวจสอบความต่อเนื่องของฟังก์ชัน: {disc_desc} กราฟจึงมีรอยขาด (ไม่ต่อเนื่อง) ที่จุด ${v_lat} = {a_lat}$",
                        f"สรุปผลการวิเคราะห์: ตามนิยามทางคณิตศาสตร์ ฟังก์ชันที่ไม่ต่อเนื่องจะไม่สามารถหาอนุพันธ์ได้ จึงไม่มีเส้นสัมผัสที่จุดนี้",
                    ],
                    "expr": expr,
                    "error": None,
                    "status": "non_differentiable",
                    "is_vertical": False,
                    "variable": str(var_sym.name),
                }

        df = sp.diff(expr, var_sym)
        is_piecewise_or_symbolic_diff = (
            expr.has(sp.Piecewise, sp.sign, sp.Abs, sp.floor, sp.ceiling, sp.Heaviside)
            or df.has(sp.Derivative)
        )
        try:
            slope_sym = _to_real_roots(df.subs(var_sym, a_sym)) if not is_piecewise_or_symbolic_diff else sp.nan
        except Exception:
            slope_sym = sp.nan

        if slope_sym.is_real and slope_sym.is_finite:
            status = "finite"
            slope = float(slope_sym)
            tangent_eq = slope_sym * (var_sym - a_sym) + fa_sym
            latex_str = f"y = {_to_latex(sp.simplify(tangent_eq))}"
            steps = _build_finite_tangent_steps(expr, var_sym, a_sym, fa_sym, df, slope_sym, tangent_eq)
        else:
            expr_real = _real_odd_root_branch(expr)
            left_value = _side_limit(expr_real, var_sym, a_sym, pos_h, -1)
            right_value = _side_limit(expr_real, var_sym, a_sym, pos_h, +1)

            def _continuous_side(value) -> bool:
                """The side has real graph points whose values approach f(a)."""
                if value is None:
                    return False
                try:
                    return bool(
                        getattr(value, "is_real", False)
                        and getattr(value, "is_finite", False)
                        and sp.simplify(value - fa_sym) == 0
                    )
                except Exception:
                    return False

            left_ok = _continuous_side(left_value)
            right_ok = _continuous_side(right_value)
            left_m = _side_slope_limit(expr_real, var_sym, a_sym, pos_h, -1, fa_sym) if left_ok else None
            right_m = _side_slope_limit(expr_real, var_sym, a_sym, pos_h, +1, fa_sym) if right_ok else None

            def _slope_kind(value) -> str:
                if value is None:
                    return "absent"
                if value in (sp.oo, -sp.oo):
                    return "infinite"
                try:
                    if value.is_real and value.is_finite:
                        return "finite"
                except Exception:
                    pass
                return "absent"

            left_kind = _slope_kind(left_m)
            right_kind = _slope_kind(right_m)
            fa_lat = _to_latex(fa_sym)
            point_lat = f"({a_lat}, {fa_lat})"
            base_steps = [
                f"กำหนดโจทย์และจุดที่พิจารณา: $f({v_lat}) = {_to_latex(expr)}, \\quad a = {a_lat}$",
                f"คำนวณพิกัดจุดสัมผัส: $f({a_lat}) = {fa_lat}$ ได้จุด $(a, f(a)) = {point_lat}$",
            ]

            def _quotient_line(direction: int, value) -> str:
                side_th = "ซ้าย" if direction < 0 else "ขวา"
                h_dir = "-" if direction < 0 else "+"
                value_txt = _to_latex(value) if value is not None else r"\text{ไม่มีค่า}"
                return (
                    f"คำนวณอัตราส่วนผลต่างทาง{side_th}: "
                    f"\\lim_{{h \\to 0^{h_dir}}} \\frac{{f({a_lat}+h) - f({a_lat})}}{{h}} = {value_txt}"
                )

            if left_ok and right_ok:
                side_note = (
                    f"ตรวจสอบด้านของกราฟใกล้จุด: ฟังก์ชันมีจุดบนกราฟทั้งสองด้านของ $a = {a_lat}$ "
                    f"และค่าของฟังก์ชันลู่เข้าจุดเดียวกัน {point_lat}"
                )
                if left_kind == "infinite" and right_kind == "infinite" and left_m != right_m:
                    # Infinite slopes with opposite signs: the two branches share one vertical line.
                    status = "non_differentiable"
                    is_vertical = True
                    is_cusp = True
                    slope = None
                    latex_str = f"{v_lat} = {a_lat}"
                    steps = base_steps + [
                        side_note,
                        _quotient_line(-1, left_m),
                        _quotient_line(1, right_m),
                        f"วิเคราะห์รูปกราฟ: อัตราส่วนผลต่างทางซ้ายลู่สู่ ${_to_latex(left_m)}$ และทางขวาลู่สู่ ${_to_latex(right_m)}$ "
                        f"กราฟจึงมีจุดยอดแหลม (cusp) ที่ {point_lat} "
                        f"โดยเส้นสัมผัสแนวดิ่ง ${v_lat} = {a_lat}$ เป็นเส้นเดียวกันที่กราฟเข้าใกล้จากทั้งสองด้าน",
                        f"สรุปผลการวิเคราะห์: ที่จุดยอดแหลมนี้หาอนุพันธ์ไม่ได้ เพราะอัตราส่วนผลต่างไม่ลู่เข้าจำนวนจริง "
                        f"แต่กราฟมีเส้นสัมผัสแนวดิ่ง ${v_lat} = {a_lat}$",
                    ]
                elif left_kind == "infinite" and right_kind == "infinite":
                    status = "non_differentiable"
                    is_vertical = True
                    slope = None
                    latex_str = f"{v_lat} = {a_lat}"
                    steps = base_steps + [
                        side_note,
                        _quotient_line(-1, left_m),
                        _quotient_line(1, right_m),
                        f"วิเคราะห์รูปกราฟ: อัตราส่วนผลต่างทั้งสองด้านเพิ่มขึ้นโดยไม่มีขอบเขตด้วยเครื่องหมายเดียวกัน "
                        f"กราฟมีเส้นสัมผัสแนวดิ่ง ${v_lat} = {a_lat}$ ที่ {point_lat}",
                        f"สรุปผลการวิเคราะห์: หาอนุพันธ์ไม่ได้ เพราะอัตราส่วนผลต่างไม่ลู่เข้าจำนวนจริง "
                        f"แต่เส้นสัมผัสแนวดิ่งคือ ${v_lat} = {a_lat}$",
                    ]
                elif left_kind == "finite" and right_kind == "finite":
                    if sp.simplify(left_m - right_m) == 0:
                        status = "finite"
                        slope = float(left_m)
                        tangent_eq = left_m * (var_sym - a_sym) + fa_sym
                        latex_str = f"y = {_to_latex(sp.simplify(tangent_eq))}"
                        steps = _build_finite_tangent_steps(expr, var_sym, a_sym, fa_sym, df, left_m, tangent_eq)
                    else:
                        status = "non_differentiable"
                        slope = None
                        latex_str = r"\text{(does not exist)}"
                        steps = base_steps + [
                            f"ตรวจสอบเงื่อนไขอนุพันธ์: ฟังก์ชันหาอนุพันธ์ได้ก็ต่อเมื่ออนุพันธ์ทางซ้ายเท่ากับอนุพันธ์ทางขวา",
                            _quotient_line(-1, left_m),
                            _quotient_line(1, right_m),
                            f"สรุปผลการวิเคราะห์: เนื่องจาก $f'_-({a_lat}) = {_to_latex(left_m)} \\neq {_to_latex(right_m)} = f'_+({a_lat})$ "
                            f"ฟังก์ชันจึงหาอนุพันธ์ที่จุดนี้ไม่ได้ และไม่มีเส้นสัมผัสเส้นเดียวที่ใช้ได้ทั้งสองด้าน",
                        ]
                elif {left_kind, right_kind} == {"finite", "infinite"}:
                    status = "non_differentiable"
                    slope = None
                    latex_str = r"\text{(does not exist)}"
                    steps = base_steps + [
                        side_note,
                        _quotient_line(-1, left_m),
                        _quotient_line(1, right_m),
                        "วิเคราะห์รูปกราฟ: อัตราส่วนผลต่างด้านหนึ่งมีค่าจำกัดเป็นจำนวนจริง แต่อีกด้านเพิ่มขึ้นหรือลดลงโดยไม่มีขอบเขต "
                        "จึงไม่มีเส้นตรงเส้นเดียวที่ใช้เป็นเส้นสัมผัสได้ทั้งสองด้าน",
                        "สรุปผลการวิเคราะห์: ฟังก์ชันนี้หาอนุพันธ์ที่จุดดังกล่าวไม่ได้",
                    ]
                else:
                    status = "unsupported"
                    slope = None
                    latex_str = r"\text{(unsupported)}"
                    steps = ["ระบบไม่สามารถระบุเส้นสัมผัสได้อย่างแน่ชัด"]
            elif left_ok or right_ok:
                direction = -1 if left_ok else 1
                side_m = left_m if left_ok else right_m
                side_kind = _slope_kind(side_m)
                side_name = "ซ้าย" if direction < 0 else "ขวา"
                missing_name = "ขวา" if direction < 0 else "ซ้าย"
                domain_note = (
                    f"ตรวจสอบโดเมนใกล้จุด: ฟังก์ชันมีจุดบนกราฟเฉพาะด้าน{side_name}ของ $a = {a_lat}$ "
                    f"ส่วนด้าน{missing_name}ไม่อยู่ในโดเมนจำนวนจริง จึงมีกราฟเพียงด้านเดียวให้เข้าใกล้"
                )
                if side_kind == "infinite":
                    status = "non_differentiable"
                    is_vertical = True
                    slope = None
                    latex_str = f"{v_lat} = {a_lat}"
                    steps = base_steps + [
                        domain_note,
                        _quotient_line(direction, side_m),
                        f"วิเคราะห์รูปกราฟ: อัตราส่วนผลต่างจากด้าน{side_name}ไม่มีขอบเขต (ความชันของเส้นตัดไม่ลู่เข้าจำนวนจริงใด ๆ) "
                        f"กราฟมีเส้นสัมผัสแนวดิ่ง ${v_lat} = {a_lat}$ จากด้าน{side_name}",
                        f"สรุปผลการวิเคราะห์: ที่ปลายโดเมนนี้หาอนุพันธ์แบบสองข้างไม่ได้ "
                        f"แต่มีเส้นสัมผัสแนวดิ่ง ${v_lat} = {a_lat}$ จากด้าน{side_name}",
                    ]
                elif side_kind == "finite":
                    status = "finite"
                    slope = float(side_m)
                    tangent_eq = side_m * (var_sym - a_sym) + fa_sym
                    latex_str = f"y = {_to_latex(sp.simplify(tangent_eq))}"
                    steps = _build_finite_tangent_steps(expr, var_sym, a_sym, fa_sym, df, side_m, tangent_eq)
                else:
                    status = "unsupported"
                    slope = None
                    latex_str = r"\text{(unsupported)}"
                    steps = ["ระบบไม่สามารถระบุเส้นสัมผัสได้อย่างแน่ชัด"]
            else:
                status = "non_differentiable"
                slope = None
                latex_str = r"\text{(does not exist)}"
                steps = base_steps + [
                    f"ตรวจสอบโดเมนใกล้จุด: ไม่มีจุดอื่นในโดเมนจำนวนจริงของฟังก์ชันให้เข้าใกล้ $a = {a_lat}$ จากด้านใดเลย",
                    "สรุปผลการวิเคราะห์: แม้ $f(a)$ นิยาม แต่ไม่มีกราฟใกล้จุดให้พิจารณาความชัน จึงไม่มีเส้นสัมผัส",
                ]

        return {
            "ok": True,
            "result": slope,
            "latex": latex_str,
            "steps": steps,
            "expr": expr,
            "error": None,
            "status": status,
            "is_vertical": is_vertical,
            "is_cusp": is_cusp,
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
        }


def format_tangent_slope(value: float) -> str:
    """Format a finite slope value without rounding tiny nonzero slopes to zero."""
    rounded = f"{value:.4f}"
    return f"{value:.6g}" if value != 0 and float(rounded) == 0 else rounded


def format_tangent_case_feedback(res: dict) -> tuple[str, str]:
    """Short per-case summary built only from fields the solver actually reports.

    The solver returns the exact derivative f'(a) computed with sympy.diff. This helper
    only describes the reported case; it never replaces the exact derivative with a
    finite difference and never claims the difference quotient is defined at h = 0.

    Returns (level, text) where level is one of success/info/warning.
    """
    status = res.get("status")
    result = res.get("result")

    if status == "finite" and result is not None:
        value = float(result)
        if value == 0:
            return "info", (
                "**สรุป:** ความชันที่จุด a เท่ากับ 0 เส้นสัมผัสเป็นแนวนอน "
                "(จุดนิ่ง) โดยจุดนิ่งไม่จำเป็นต้องเป็นจุดวกกลับ "
                "หรือจุดสูงสุด/ต่ำสุดเสมอไป"
            )
        if value > 0:
            return "success", (
                f"**สรุป:** ความชันที่จุด a แสดงเป็น {format_tangent_slope(value)} เป็นค่าบวก "
                "เส้นสัมผัสจึงเอียงขึ้นจากซ้ายไปขวา"
            )
        return "success", (
            f"**สรุป:** ความชันที่จุด a แสดงเป็น {format_tangent_slope(value)} เป็นค่าลบ "
            "เส้นสัมผัสที่จุดนี้จึงลาดลงจากซ้ายไปขวา"
        )

    if status == "vertical" or res.get("is_vertical"):
        return "warning", (
            "**สรุป:** เส้นสัมผัสเป็นแนวดิ่ง "
            "ความชันไม่มีค่าจำกัดเป็นจำนวนจริง ณ จุดนี้"
        )
    if status == "non_differentiable":
        if res.get("ok") is False:
            return "warning", "**สรุป:** หาอนุพันธ์สองด้านไม่ได้ จึงไม่แสดงเส้นสัมผัสจากรูปที่ลดทอนแล้ว"
        return "warning", (
            "**สรุป:** ฟังก์ชันนี้หาอนุพันธ์ที่จุดดังกล่าวไม่ได้ "
            "เปิดวิธีทำเพื่อดูพฤติกรรมของอัตราส่วนผลต่างจากแต่ละด้าน"
        )
    if status == "undefined_point":
        return "warning", (
            "**สรุป:** ฟังก์ชันไม่นิยามที่จุด a (หรือไม่อยู่ในโดเมนจำนวนจริง) "
            "จึงไม่มีเส้นสัมผัส ณ จุดนี้"
        )
    if status == "unsupported":
        return "info", "**สรุป:** ระบบยังระบุเส้นสัมผัสได้ไม่แน่ชัด"
    return "warning", "**สรุป:** ระบบยังคำนวณเส้นสัมผัสไม่ได้ โปรดดูรายละเอียดข้อผิดพลาดที่แสดง"
