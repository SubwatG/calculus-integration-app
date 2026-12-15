"""utils/by_parts_solver.py: Integration by Parts solver.

Dedicated module for solving and explaining Integration by Parts problems using the LIATE rule,
separated cleanly from u-substitution.
"""

import sympy as sp
from sympy.parsing.sympy_parser import (
    convert_xor,
    implicit_multiplication_application,
    parse_expr,
    standard_transformations,
)

from utils.special_functions import has_special_function
from utils.substitution_solver import (
    SPECIAL_FUNCS,
    _detect_u_candidate,
    _derivative_matches,
    _get_domain_note,
    _to_latex,
    _wrap_new_logs,
    check_standard_form,
)
from utils.sympy_solver import (
    LOCAL_MATH_DICT,
    _clean_calculus_input,
    _get_variable,
    sanitize_math_input,
)

TRANSFORMATIONS = standard_transformations + (
    implicit_multiplication_application,
    convert_xor,
)

X = sp.Symbol("x")


def _parse_input(expr_str: str) -> sp.Expr:
    clean = (expr_str or "").strip()
    if not clean:
        raise ValueError("กรุณาระบุฟังก์ชันที่ต้องการคำนวณ")
    clean = sanitize_math_input(clean)
    try:
        parsed = parse_expr(clean, transformations=TRANSFORMATIONS, local_dict=LOCAL_MATH_DICT)
    except Exception as exc:
        raise ValueError(
            "รูปแบบสมการไม่ถูกต้อง กรุณาตรวจสอบวงเล็บ เครื่องหมายคูณ หรือชื่อฟังก์ชัน (เช่น x*exp(x), x*sin(x), ln(x))"
        ) from exc
    if not isinstance(parsed, sp.Basic):
        raise ValueError("รูปแบบสมการไม่ถูกต้อง กรุณาตรวจสอบนิพจน์อีกครั้ง")
    return parsed


def _is_exponential(f: sp.Expr, var: sp.Symbol) -> bool:
    if f.has(sp.exp):
        return True
    if f.is_Pow and f.exp.has(var) and not f.base.has(var):
        return True
    return False


def _is_trigonometric(f: sp.Expr) -> bool:
    return any(f.has(cls) for cls in (sp.sin, sp.cos, sp.tan, sp.sec, sp.csc, sp.cot))


def _is_hyperbolic(f: sp.Expr) -> bool:
    return any(f.has(cls) for cls in (sp.sinh, sp.cosh, sp.tanh, sp.sech, sp.csch, sp.coth))


def _clean_trig(e: sp.Expr) -> sp.Expr:
    if e is None:
        return None
    res = sp.trigsimp(e)
    res = res.replace(
        lambda a: a.is_Pow and getattr(a.base, "func", None) is sp.tan and a.exp == -1,
        lambda a: sp.cot(a.base.args[0]),
    )
    return res


def _integrate_factor(dv: sp.Expr, var: sp.Symbol) -> sp.Expr:
    """Integrate dv factor, handling sec^2(ax+b), csc^2(ax+b), and rewriting when SymPy returns unevaluated Integral."""
    if dv.is_Pow and dv.exp == 2:
        base = dv.base
        if isinstance(base, sp.sec):
            arg = base.args[0]
            if arg.is_polynomial(var) and sp.degree(arg, var) == 1:
                a = sp.diff(arg, var)
                return sp.tan(arg) / a
        elif isinstance(base, sp.csc):
            arg = base.args[0]
            if arg.is_polynomial(var) and sp.degree(arg, var) == 1:
                a = sp.diff(arg, var)
                return -sp.cot(arg) / a

    v = sp.integrate(dv, var)
    if v.has(sp.Integral):
        for rw in (sp.cos, sp.sin):
            try:
                v_rw = sp.integrate(dv.rewrite(rw), var)
                if not v_rw.has(sp.Integral):
                    return _clean_trig(v_rw)
            except Exception:
                pass
    return _clean_trig(v)


def _simplify_tan_logs(expr: sp.Expr) -> sp.Expr:
    """Simplify logs of tan(ax+b)**2 + 1 to -2*log(Abs(cos(ax+b))) and cot logs to log(Abs(sin(ax+b)))."""
    def _rep(node):
        if isinstance(node, sp.log):
            arg = node.args[0]
            if arg.is_Add:
                for term in arg.args:
                    if term.is_Pow and term.exp == 2 and isinstance(term.base, sp.tan):
                        inner = term.base.args[0]
                        if sp.simplify(arg - (term + 1)) == 0:
                            return -2 * sp.log(sp.Abs(sp.cos(inner)))
            if isinstance(arg, sp.tan):
                inner = arg.args[0]
                return sp.log(sp.Abs(sp.sin(inner))) - sp.log(sp.Abs(sp.cos(inner)))
        return node

    try:
        res = expr.replace(lambda n: isinstance(n, sp.log), _rep)
        return sp.simplify(res)
    except Exception:
        return expr


def _match_sec2_linear_parts(expr: sp.Expr, var: sp.Symbol):
    """Match coef*var*sec(a*var+b)**2 with a real, nonzero constant slope.

    Returns (coef, arg, slope) for arg = slope*var + offset, or None.
    The equivalent coef*var/cos(a*var+b)**2 form is accepted too.
    """
    if not expr.is_Mul:
        return None

    coef = sp.Integer(1)
    core = []
    for factor in expr.as_ordered_factors():
        if factor.is_number:
            coef *= factor
        else:
            core.append(factor)
    if len(core) != 2:
        return None

    if core[0] == var:
        sec_factor = core[1]
    elif core[1] == var:
        sec_factor = core[0]
    else:
        return None

    arg = None
    if sec_factor.is_Pow and sec_factor.exp == 2 and isinstance(sec_factor.base, sp.sec):
        arg = sec_factor.base.args[0]
    elif (
        sec_factor.is_Pow
        and sec_factor.exp == -2
        and getattr(sec_factor.base, "func", None) is sp.cos
    ):
        arg = sec_factor.base.args[0]
    if arg is None or coef.is_zero or coef.is_real is not True:
        return None

    try:
        poly = sp.Poly(arg, var)
        if poly.degree() != 1:
            return None
        slope = poly.coeff_monomial(var)
        offset = poly.coeff_monomial(1)
    except Exception:
        return None

    if slope.is_zero is not False or slope.is_real is not True or offset.is_real is not True:
        return None
    return coef, arg, slope


def _solve_sec2_linear_parts(
    expr: sp.Expr, var: sp.Symbol, v_lat: str, domain_note: str
) -> dict | None:
    """Fast elementary solution for coef*var*sec(a*var+b)**2, with real Abs log steps."""
    matched = _match_sec2_linear_parts(expr, var)
    if matched is None:
        return None

    coef, arg, slope = matched
    u_p = var
    dv_p = sp.sec(arg) ** 2
    du_p = sp.Integer(1)
    v_p = sp.tan(arg) / slope
    remainder = v_p * du_p
    # int tan(arg)/slope dx = -(1/slope**2) ln|cos(arg)|, valid on each interval with cos(arg) != 0.
    rem_integral = -sp.log(sp.Abs(sp.cos(arg))) / slope**2
    result = coef * (u_p * v_p - rem_integral)

    expr_lat = _to_latex(expr)
    u_lat = _to_latex(u_p)
    dv_lat = _to_latex(dv_p)
    du_lat = _to_latex(du_p)
    v_expr_lat = _to_latex(v_p)
    rem_lat = _to_latex(remainder)
    rem_integral_lat = _to_latex(rem_integral)
    arg_lat = _to_latex(arg)
    slope_lat = _to_latex(slope)
    result_lat = _to_latex(result)

    steps = [
        f"กำหนดโจทย์ปริพันธ์: $\\int {expr_lat} \\, d{v_lat}$",
        "เลือกวิธี: การหาปริพันธ์ทีละส่วน (By Parts) ตามสูตร $\\int u \\, dv = uv - \\int v \\, du$",
        (
            "วิเคราะห์รูปแบบ: เลือกตัวแปรที่ยกกำลังหนึ่งเป็น $u$ "
            "เพื่อให้ดีกรีลดลงเมื่อหาอนุพันธ์ และเลือกกำลังสองของฟังก์ชันซีแคนต์ (T) เป็น $dv$ "
            f"ใช้สูตรบนช่วงที่ $\\cos({arg_lat}) \\neq 0$"
        ),
        (
            "กำหนดตัวแปรและหาอนุพันธ์:\n"
            f"- กำหนด $u = {u_lat} \\implies du = {du_lat} \\, d{v_lat}$\n"
            f"- กำหนด $dv = {dv_lat} \\, d{v_lat} \\implies v = \\int {dv_lat} \\, d{v_lat} = {v_expr_lat}$\n"
            f"โดยใช้ $\\dfrac{{d}}{{d{v_lat}}}\\tan({arg_lat}) = {slope_lat}\\,\\sec^{{2}}({arg_lat})$"
        ),
        (
            "แทนค่าลงในสูตร By Parts:\n"
            f"$$\\int u \\, dv = uv - \\int v \\, du$$\n"
            f"$$= \\left({u_lat}\\right)\\left({v_expr_lat}\\right) - \\int \\left({v_expr_lat}\\right)\\left({du_lat}\\right) \\, d{v_lat}$$"
        ),
        (
            f"คำนวณปริพันธ์ที่เหลือ: $\\int {rem_lat} \\, d{v_lat} = {rem_integral_lat}$\n"
            f"เขียน $\\ln\\left|\\cos({arg_lat})\\right|$ ด้วยค่าสัมบูรณ์ เพราะ $\\cos({arg_lat})$ "
            "เป็นได้ทั้งบวกและลบ และสูตรนี้ใช้ได้ทุกช่วงที่ $\\cos(" + arg_lat + ") \\neq 0$"
        ),
        f"สรุปผลลัพธ์: $\\int {expr_lat} \\, d{v_lat} = {result_lat} + C$",
        domain_note,
    ]

    if coef != 1:
        steps.insert(1, f"แยกตัวคูณคงตัว: นำ ${_to_latex(coef)}$ ออกนอกปริพันธ์ แล้วคูณกลับในขั้นสรุป")

    return {
        "ok": True,
        "result": result,
        "latex": f"\\int {expr_lat} \\, d{v_lat} = {result_lat} + C",
        "steps": steps,
        "status": "elementary",
        "warning": None,
        "error": None,
        "variable": str(var.name),
        "parts_info": {
            "u": u_p,
            "dv": dv_p,
            "du": du_p,
            "v": v_p,
            "remainder": remainder,
        },
    }


def detect_parts_candidate(expr: sp.Expr, var: sp.Symbol = X) -> tuple[sp.Expr, sp.Expr, str, bool] | None:
    """Identify decomposition expr = u * v' for integration by parts using LIATE rule.

    Returns (u, dv_factor, reason, is_cyclic) or None.
    """
    # 1. Single function: ln(x), arctan(x), arcsin(x)
    if isinstance(expr, sp.log) or expr.func in (sp.atan, sp.asin, sp.acos):
        return expr, sp.Integer(1), "ฟังก์ชันลอการิทึมหรือตรีโกณมิติผกผันเดี่ยว (กำหนด dv = dx)", False

    # 2. Product forms
    factors = list(expr.as_ordered_factors()) if expr.is_Mul else [expr]
    log_factors = [f for f in factors if f.has(sp.log)]
    inv_trig_factors = [f for f in factors if any(f.has(cls) for cls in (sp.atan, sp.asin, sp.acos))]
    poly_factors = [f for f in factors if f.is_polynomial(var)]
    exp_factors = [f for f in factors if _is_exponential(f, var)]
    trig_factors = [f for f in factors if _is_trigonometric(f)]
    hyp_factors = [f for f in factors if _is_hyperbolic(f)]

    # LIATE Rule:
    # L / I before A
    if log_factors:
        u_cand = sp.Mul(*log_factors)
        dv_cand = sp.Mul(*[f for f in factors if f not in log_factors])
        return u_cand, dv_cand, "ตามกฎ LIATE: เลือกฟังก์ชันลอการิทึม (L) เป็น u และส่วนที่เหลือเป็น dv", False
    if inv_trig_factors:
        u_cand = sp.Mul(*inv_trig_factors)
        dv_cand = sp.Mul(*[f for f in factors if f not in inv_trig_factors])
        return u_cand, dv_cand, "ตามกฎ LIATE: เลือกฟังก์ชันตรีโกณมิติผกผัน (I) เป็น u และส่วนที่เหลือเป็น dv", False

    # A before T / H / E
    if poly_factors and (exp_factors or trig_factors or hyp_factors):
        u_cand = sp.Mul(*poly_factors)
        other_factors = [f for f in factors if f not in poly_factors]
        dv_cand = sp.Mul(*other_factors)
        return u_cand, dv_cand, "ตามกฎ LIATE: เลือกฟังก์ชันพีชคณิต (A) เป็น u เพื่อให้ดีกรีลดลงเมื่อหาอนุพันธ์", False

    # Cyclic E * T
    if exp_factors and trig_factors and not any(f in trig_factors for f in exp_factors):
        u_cand = sp.Mul(*exp_factors)
        dv_cand = sp.Mul(*trig_factors)
        if u_cand * dv_cand == expr:
            return u_cand, dv_cand, "ฟังก์ชันเอกซ์โพเนนเชียลคูณกับตรีโกณมิติ (Cyclic: เมื่อหาปริพันธ์ทีละส่วนซ้ำจะได้ปริพันธ์เดิมกลับมา จึงย้ายข้างแก้สมการ)", True

    return None


def _unevaluated_by_parts(variable: sp.Symbol) -> dict:
    message = "ระบบยังหาปฏิยานุพันธ์สำหรับกรณีนี้ไม่ได้"
    return {
        "ok": False, "result": None, "latex": "", "steps": [message],
        "status": "unsupported", "warning": message, "error": message,
        "variable": str(variable.name), "parts_info": None,
    }


def solve_by_parts(expr_str: str, var: str | sp.Symbol | None = None) -> dict:
    """Solve and step-by-step explain Integration by Parts problem."""
    clean = (expr_str or "").strip()
    if not clean:
        return {
            "ok": False,
            "result": None,
            "latex": "",
            "steps": [],
            "status": "error",
            "warning": None,
            "error": "กรุณาระบุนิพจน์ปริพันธ์ที่ต้องการคำนวณ",
            "variable": "x",
        }

    try:
        clean_expr, diff_var = _clean_calculus_input(clean)
        expr = _parse_input(clean_expr)
        if var is None:
            if diff_var is not None:
                var_sym = sp.Symbol(diff_var)
            else:
                var_sym = _get_variable(expr)
        elif isinstance(var, str):
            var_sym = sp.Symbol(var)
        else:
            var_sym = var

        v_lat = _to_latex(var_sym)
        domain_note = _get_domain_note(expr, var_sym)

        fast_sec2 = _solve_sec2_linear_parts(expr, var_sym, v_lat, domain_note)
        if fast_sec2 is not None:
            return fast_sec2

        antideriv = sp.integrate(expr, var_sym)

        has_special = (
            not antideriv.has(sp.Integral)
            and (has_special_function(antideriv) or any(antideriv.has(f) for f in SPECIAL_FUNCS))
        )
        if has_special:
            antideriv = _wrap_new_logs(antideriv, expr)
            warning = "ฟังก์ชันนี้ไม่มีปฏิยานุพันธ์ในรูปฟังก์ชันมูลฐาน (Non-Elementary Antiderivative)"
            return {
                "ok": True,
                "result": antideriv,
                "latex": f"\\int {_to_latex(expr)} \\, d{v_lat} = {_to_latex(antideriv)} + C",
                "steps": [
                    f"กำหนดโจทย์ปริพันธ์: $\\int {_to_latex(expr)} \\, d{v_lat}$",
                    "ข้อสังเกตเชิงแนวคิด: ฟังก์ชันนี้ไม่มีปฏิยานุพันธ์ในรูปฟังก์ชันมูลฐาน (Non-Elementary Antiderivative) ตามทฤษฎีบทของ Liouville จึงไม่สามารถหาคำตอบในรูปมูลฐานด้วยวิธีหาปริพันธ์ทีละส่วนหรือสูตรพื้นฐานได้",
                    f"ผลลัพธ์อยู่ในรูปฟังก์ชันพิเศษระดับสูง: $\\int {_to_latex(expr)} \\, d{v_lat} = {_to_latex(antideriv)} + C$",
                    domain_note,
                ],
                "status": "non_elementary",
                "warning": warning,
                "error": None,
                "variable": str(var_sym.name),
                "parts_info": None,
            }

        # Check whether the problem clearly fits u-substitution first
        u_cand, du_cand = _detect_u_candidate(expr, var_sym)
        if u_cand is not None and du_cand is not None:
            ratio = sp.simplify(expr / du_cand)
            u_temp = sp.Symbol("_u_temp")
            ratio_u = ratio.subs(u_cand, u_temp)
            if (
                not antideriv.has(sp.Integral)
                and check_standard_form(ratio_u, u_temp)
                and (not ratio.has(var_sym) or not ratio_u.has(var_sym))
            ):
                antideriv = _wrap_new_logs(antideriv, expr)
                return {
                    "ok": True,
                    "result": antideriv,
                    "latex": f"\\int {_to_latex(expr)} \\, d{v_lat} = {_to_latex(antideriv)} + C",
                    "steps": [
                        f"กำหนดโจทย์ปริพันธ์: $\\int {_to_latex(expr)} \\, d{v_lat}$",
                        f"ข้อสังเกต: โจทย์ข้อนี้มีพจน์อนุพันธ์ร่วม และเหมาะกับการใช้การแทนตัวแปร u (u-Substitution) มากกว่า โดยเลือก $u = {_to_latex(u_cand)}$",
                        f"ผลลัพธ์การคำนวณ: $\\int {_to_latex(expr)} \\, d{v_lat} = {_to_latex(antideriv)} + C$",
                        domain_note,
                    ],
                    "status": "better_suited_for_substitution",
                    "warning": "โจทย์ข้อนี้เหมาะสมกับการใช้การแทนตัวแปร u มากกว่าการหาปริพันธ์ทีละส่วน",
                    "error": None,
                    "variable": str(var_sym.name),
                    "parts_info": None,
                }

        parts_cand = detect_parts_candidate(expr, var_sym)
        if parts_cand is None:
            if antideriv.has(sp.Integral):
                return _unevaluated_by_parts(var_sym)
            # Does not fit standard By Parts pattern
            antideriv = _wrap_new_logs(antideriv, expr)
            return {
                "ok": True,
                "result": antideriv,
                "latex": f"\\int {_to_latex(expr)} \\, d{v_lat} = {_to_latex(antideriv)} + C",
                "steps": [
                    f"กำหนดโจทย์ปริพันธ์: $\\int {_to_latex(expr)} \\, d{v_lat}$",
                    "ข้อสังเกต: ระบบไม่พบรูปแบบมาตรฐานของวิธี By Parts ที่ตรงกับโจทย์ข้อนี้ จึงคำนวณปฏิยานุพันธ์ด้วยการหาปริพันธ์โดยตรง",
                    f"สรุปผลลัพธ์: $\\int {_to_latex(expr)} \\, d{v_lat} = {_to_latex(antideriv)} + C$",
                    domain_note,
                ],
                "status": "standard",
                "warning": None,
                "error": None,
                "variable": str(var_sym.name),
                "parts_info": None,
            }

        u_p, dv_p, parts_reason, is_cyclic = parts_cand
        du_p = sp.diff(u_p, var_sym)
        v_p = _integrate_factor(dv_p, var_sym)
        if v_p.has(sp.Integral):
            return _unevaluated_by_parts(var_sym)
        v_du = _clean_trig(sp.simplify(v_p * du_p))

        if is_cyclic:
            if antideriv.has(sp.Integral):
                return _unevaluated_by_parts(var_sym)
            expr_lat = _to_latex(expr)
            u1_lat = _to_latex(u_p)
            v1_lat = _to_latex(v_p)
            du1_lat = _to_latex(du_p)

            # du1 = k * u1 * dx with k constant, so the remainder of round 1 is
            # int v1 du1 dx = k * int u1 v1 dx = k * [u1 v2 - int v2 du1 dx].
            # Dropping k is only correct when k = 1 (e.g. u1 = exp(x)).
            scale = sp.simplify(du_p / u_p)
            if scale.has(var_sym) or scale.is_zero:
                return _unevaluated_by_parts(var_sym)
            scale_lat = _to_latex(scale)
            if scale == 1:
                before_bracket = ""
                scale_note = ""
            else:
                if bool(scale.is_negative):
                    scale_lat = f"\\left({scale_lat}\\right)"
                before_bracket = f"{scale_lat}"
                scale_note = (
                    f"เนื่องจาก $du_1 = {scale_lat} u_1 \\, d{v_lat}$ โดย {scale_lat} เป็นค่าคงตัว "
                    f"จึงได้ $\\int ({v1_lat})({du1_lat}) \\, d{v_lat} = {scale_lat} \\int ({u1_lat})({v1_lat}) \\, d{v_lat}$\n"
                )

            u2 = u_p
            du2 = du_p
            dv2 = v_p
            v2 = _clean_trig(sp.integrate(dv2, var_sym))
            if v2.has(sp.Integral):
                return _unevaluated_by_parts(var_sym)
            u2_lat = _to_latex(u2)
            v2_lat = _to_latex(v2)
            du2_lat = _to_latex(du2)

            antideriv = _clean_trig(antideriv)
            antideriv = _wrap_new_logs(antideriv, expr)

            steps = [
                f"กำหนดโจทย์ปริพันธ์: $\\int {expr_lat} \\, d{v_lat}$",
                f"วิเคราะห์การเลือกตัวแปร: {parts_reason}",
                (
                    f"การหาปริพันธ์ทีละส่วนรอบที่ 1 (First Integration by Parts):\n"
                    f"กำหนด $I = \\int {expr_lat} \\, d{v_lat}$\n"
                    f"- ให้ $u = {u1_lat} \\implies du = {du1_lat} \\, d{v_lat}$\n"
                    f"- ให้ $dv = {_to_latex(dv_p)} \\, d{v_lat} \\implies v = {v1_lat}$\n"
                    f"แทนค่าลงในสูตร $I = uv - \\int v \\, du$:\n"
                    f"$$I = ({u1_lat})({v1_lat}) - \\int ({v1_lat})({du1_lat}) \\, d{v_lat}$$"
                ),
                (
                    f"การหาปริพันธ์ทีละส่วนรอบที่ 2 (Second Integration by Parts):\n"
                    f"ทำ By Parts ซ้ำกับก้อนปริพันธ์ $\\int ({v1_lat})({du1_lat}) \\, d{v_lat}$ โดยคงบทบาทตัวแปรเดิม:\n"
                    f"{scale_note}"
                    f"- ให้ $u = {u2_lat} \\implies du = {du2_lat} \\, d{v_lat}$\n"
                    f"- ให้ $dv = {_to_latex(dv2)} \\, d{v_lat} \\implies v = {v2_lat}$\n"
                    f"เมื่อแทนค่าและจัดรูป จะพบว่าปริพันธ์วนกลับมาเป็นพจน์ $I$ ตั้งต้น:\n"
                    f"$$I = ({u1_lat})({v1_lat}) - {before_bracket}\\left[ ({u2_lat})({v2_lat}) - \\int ({v2_lat})({du2_lat}) \\, d{v_lat} \\right]$$"
                ),
                (
                    f"แก้สมการเชิงพีชคณิตหาค่า I (Solve for I):\n"
                    f"ย้ายข้างสมการโดยรวมพจน์ $I$ ทั้งหมดไว้ทางซ้ายมือ และหารด้วยสัมประสิทธิ์:\n"
                    f"$$\\int {expr_lat} \\, d{v_lat} = {_to_latex(antideriv)} + C$$"
                ),
                f"สรุปผลลัพธ์: $\\int {_to_latex(expr)} \\, d{v_lat} = {_to_latex(antideriv)} + C$",
                domain_note,
            ]
        else:
            rem_integral = sp.integrate(v_du, var_sym)
            if rem_integral.has(sp.Integral):
                for rw in (sp.sin, sp.cos):
                    try:
                        rem_rw = sp.integrate(v_du.rewrite(rw), var_sym)
                        if not rem_rw.has(sp.Integral):
                            rem_integral = rem_rw
                            break
                    except Exception:
                        pass
            rem_integral = _simplify_tan_logs(rem_integral)

            constructed = _clean_trig(sp.simplify(u_p * v_p - rem_integral))
            if not rem_integral.has(sp.Integral) and _derivative_matches(constructed, expr, var_sym):
                # Prefer the answer built by the displayed By Parts steps when it is verified;
                # sp.integrate may return a Piecewise/Meijer G form that does not match them.
                antideriv = constructed
            elif rem_integral.has(sp.Integral) or antideriv.has(sp.Integral):
                if not rem_integral.has(sp.Integral):
                    antideriv = _clean_trig(u_p * v_p - rem_integral)
                else:
                    return {
                        "ok": False,
                        "result": None,
                        "latex": "",
                        "steps": [
                            f"กำหนดโจทย์ปริพันธ์: $\\int {_to_latex(expr)} \\, d{v_lat}$",
                            f"วิเคราะห์การเลือกตัวแปร: {parts_reason}",
                            f"เมื่อแทนค่าลงในสูตร By Parts ระบบยังหาปฏิยานุพันธ์ของ $\\int {_to_latex(v_du)} \\, d{v_lat}$ ไม่ได้",
                        ],
                        "status": "unsupported",
                        "warning": "ระบบยังหาปฏิยานุพันธ์สำหรับกรณีนี้ไม่ได้",
                        "error": "ระบบยังหาปฏิยานุพันธ์สำหรับกรณีนี้ไม่ได้",
                        "variable": str(var_sym.name),
                        "parts_info": {
                            "u": u_p,
                            "dv": dv_p,
                            "du": du_p,
                            "v": v_p,
                            "remainder": v_du,
                        },
                    }
            else:
                antideriv = _clean_trig(antideriv)
            antideriv = _clean_trig(antideriv)
            antideriv = _wrap_new_logs(antideriv, expr)
            rem_integral_disp = _wrap_new_logs(_clean_trig(rem_integral), v_du)
            steps = [
                f"กำหนดโจทย์ปริพันธ์: $\\int {_to_latex(expr)} \\, d{v_lat}$",
                f"เลือกวิธี: การหาปริพันธ์ทีละส่วน (By Parts) ตามสูตร $\\int u \\, dv = uv - \\int v \\, du$",
                f"วิเคราะห์การเลือกตัวแปร: {parts_reason}",
                f"กำหนดตัวแปรและหาอนุพันธ์:\n"
                f"- กำหนด $u = {_to_latex(u_p)} \\implies du = {_to_latex(du_p)} \\, d{v_lat}$\n"
                f"- กำหนด $dv = {_to_latex(dv_p)} \\, d{v_lat} \\implies v = \\int {_to_latex(dv_p)} \\, d{v_lat} = {_to_latex(v_p)}$",
                f"แทนค่าลงในสูตร By Parts:\n"
                f"$$\\int u \\, dv = uv - \\int v \\, du$$\n"
                f"$$= \\left({_to_latex(u_p)}\\right)\\left({_to_latex(v_p)}\\right) - \\int \\left({_to_latex(v_p)}\\right)\\left({_to_latex(du_p)}\\right) \\, d{v_lat}$$",
                f"คำนวณปริพันธ์ที่เหลือ: $\\int {_to_latex(v_du)} \\, d{v_lat} = {_to_latex(rem_integral_disp)}$",
                f"สรุปผลลัพธ์: $\\int {_to_latex(expr)} \\, d{v_lat} = {_to_latex(antideriv)} + C$",
                domain_note,
            ]

        return {
            "ok": True,
            "result": antideriv,
            "latex": f"\\int {_to_latex(expr)} \\, d{v_lat} = {_to_latex(antideriv)} + C",
            "steps": steps,
            "status": "elementary",
            "warning": None,
            "error": None,
            "variable": str(var_sym.name),
            "parts_info": {
                "u": u_p,
                "dv": dv_p,
                "du": du_p,
                "v": v_p,
                "remainder": v_du,
            },
        }

    except Exception as e:
        return {
            "ok": False,
            "result": None,
            "latex": "",
            "steps": [],
            "status": "error",
            "warning": None,
            "error": f"ไม่สามารถคำนวณได้: {e}",
            "variable": "x",
        }
