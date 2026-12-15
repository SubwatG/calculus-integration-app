"""utils/substitution_solver.py: Integration by substitution and integration techniques.

Supports symbolic u-substitution, integration by parts detection,
and non-elementary integral classification under the Universal Step Contract.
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
    LOCAL_MATH_DICT,
    _clean_calculus_input,
    _get_variable,
    _integrate_prefer_real,
    sanitize_math_input,
)

X = sp.Symbol("x")

SPECIAL_FUNCS = (
    sp.erf,
    sp.erfc,
    sp.erfi,
    sp.Si,
    sp.Ci,
    sp.Shi,
    sp.Chi,
    sp.li,
    sp.Ei,
    sp.fresnels,
    sp.fresnelc,
    sp.elliptic_k,
    sp.elliptic_e,
    sp.elliptic_f,
)


def _to_latex(sym_obj) -> str:
    """Convert SymPy object to LaTeX string, standardizing log as ln and inverse trig notation."""
    lat = sp.latex(sym_obj, inv_trig_style="full")
    lat = lat.replace(r"\log", r"\ln")
    lat = re.sub(r"\\operatorname\{a(sin|cos|tan)\}", r"\\arc\1", lat)
    lat = re.sub(r"\\operatorname\{arc(cot|sec|csc)\}", r"\\arc\1", lat)
    lat = re.sub(r"(?<![a-zA-Z\\])a(sin|cos|tan)(?=\s*[\(\{\[_0-9]|\b)", r"\\arc\1", lat)
    lat = re.sub(r"\\ln\{\\left\(\\left\|(.*?)\\right\| \\right\)\}", r"\\ln{\\left|\1\\right|}", lat)
    return lat


def _wrap_new_logs(antideriv: sp.Expr, orig_expr: sp.Expr) -> sp.Expr:
    r"""Wrap arguments of new logarithm terms in absolute values (e.g. \int 1/u du = \ln|u|)."""
    if antideriv is None:
        return None
    orig_logs = orig_expr.atoms(sp.log) if orig_expr is not None else set()

    def repl(node):
        if not isinstance(node, sp.log):
            return node
        arg = node.args[0]
        if getattr(arg, "func", None) is sp.Abs:
            return node
        if node in orig_logs:
            return node
        return sp.log(sp.Abs(arg))

    return antideriv.replace(sp.log, lambda a: repl(sp.log(a)))


def _derivative_matches(candidate: sp.Expr, expr: sp.Expr, var: sp.Symbol) -> bool:
    """True when candidate'(var) reproduces expr symbolically (exact check, no sampling)."""
    if candidate is None or expr is None:
        return False
    try:
        diff = sp.simplify(sp.expand(sp.diff(candidate, var)) - sp.expand(expr))
        return diff == 0
    except Exception:
        return False


def _radical_u_integrand(
    expr: sp.Expr,
    u_expr: sp.Expr,
    var: sp.Symbol,
    u_sym: sp.Symbol,
) -> tuple[sp.Expr, sp.Expr] | None:
    r"""Return (F(u), g) such that f(x) = F(u(x)) u'(x) for u = sqrt(g(x)).

    Uses the algebraic relation u^2 = g(x) and reduces f/u' modulo g in `var`, so no inverse
    branch x(u) = +-sqrt(...) has to be chosen. The caller must still confirm the derivative
    identity and the real-domain condition g(x) >= 0.
    """
    if not (isinstance(u_expr, sp.Pow) and u_expr.exp == sp.Rational(1, 2)):
        return None
    g = u_expr.base
    if not g.has(var) or g == var:
        return None
    try:
        poly_g = sp.Poly(g, var)
        if poly_g.is_quadratic:
            a_c, b_c, c_c = poly_g.all_coeffs()
            if a_c < 0 and (b_c**2 - 4 * a_c * c_c) < 0:
                return None  # g < 0 everywhere, so sqrt(g) is never real
        dg = sp.simplify(sp.diff(g, var))
        if dg == 0 or dg.has(u_expr):
            return None
        ratio = sp.cancel(sp.simplify(2 * u_expr * expr / dg))
        numer, denom = sp.fraction(ratio)
        q_n, r_n = sp.div(sp.Poly(numer, var), poly_g)
        q_d, r_d = sp.div(sp.Poly(denom, var), poly_g)
    except Exception:
        return None
    q_n, r_n = q_n.as_expr(), r_n.as_expr()
    q_d, r_d = q_d.as_expr(), r_d.as_expr()
    if q_n.has(var) or q_d.has(var):
        # An affine g has the single branch x = (u^2 - b)/a, so reducing g -> u^2 is exact.
        if poly_g.degree() != 1:
            return None
        try:
            x_in_u = sp.solve(sp.Eq(g, u_sym**2), var)[0]
        except Exception:
            return None
        q_n, r_n = q_n.subs(var, x_in_u), r_n.subs(var, x_in_u)
        q_d, r_d = q_d.subs(var, x_in_u), r_d.subs(var, x_in_u)
    try:
        reduced = sp.simplify(
            (q_n * u_sym**2 + r_n.subs(u_expr, u_sym))
            / (q_d * u_sym**2 + r_d.subs(u_expr, u_sym))
        )
    except Exception:
        return None
    if reduced.has(var) or reduced.free_symbols - {u_sym}:
        return None
    return reduced, g


def _parse_input(expr_str: str) -> sp.Expr:
    clean = (expr_str or "").strip()
    if not clean:
        raise ValueError("กรุณาระบุนิพจน์ที่ต้องการคำนวณ")
    clean = sanitize_math_input(clean)
    try:
        parsed = parse_expr(clean, transformations=TRANSFORMATIONS, local_dict=LOCAL_MATH_DICT)
    except Exception as exc:
        raise ValueError(
            "รูปแบบสมการไม่ถูกต้อง กรุณาตรวจสอบวงเล็บ เครื่องหมายคูณ หรือชื่อฟังก์ชัน (เช่น 2x*sqrt(x^2+1), ln(x)/x)"
        ) from exc
    if not isinstance(parsed, sp.Basic):
        raise ValueError("รูปแบบสมการไม่ถูกต้อง กรุณาตรวจสอบนิพจน์อีกครั้ง")
    return parsed


def _detect_u_candidate(expr: sp.Expr, var: sp.Symbol = X) -> tuple[sp.Expr | None, sp.Expr | None]:
    """Extract candidate u = g(var) and du = g'(var)d(var) that successfully eliminates the variable."""
    candidates = []
    # 1. Base of power expression
    for node in expr.atoms(sp.Pow):
        if node.base != var and node.base.has(var) and not node.base.is_number:
            candidates.append(node.base)
    # 2. Inner function of exp, sin, cos, tan, cot
    for node in expr.atoms(sp.exp):
        if node.args[0] != var and node.args[0].has(var):
            candidates.append(node.args[0])
    for cls in (sp.sin, sp.cos, sp.tan, sp.cot):
        for node in expr.atoms(cls):
            if node.args[0] != var and node.args[0].has(var):
                candidates.append(node.args[0])
    for node in expr.atoms(sp.tan):
        arg = node.args[0]
        if arg.has(var):
            candidates.append(sp.cos(arg))
    for node in expr.atoms(sp.cot):
        arg = node.args[0]
        if arg.has(var):
            candidates.append(sp.sin(arg))
    # 3. Logarithmic function
    for node in expr.atoms(sp.log):
        if node.has(var):
            candidates.append(node)
            if node.args[0] != var and node.args[0].has(var):
                candidates.append(node.args[0])

    # 4. Denominator of fraction
    numer, denom = expr.as_numer_denom()
    if denom != 1 and denom.has(var) and denom != var:
        candidates.append(denom)

    # Test which candidate cancels original variable when divided by du
    u_sym = sp.Symbol("_u_temp")
    for c in candidates:
        du = sp.diff(c, var)
        if du == 0:
            continue
        ratio = sp.simplify(expr / du)
        if not ratio.has(var):
            return c, du
        expr_u = expr.subs(c, u_sym)
        ratio_sub = sp.simplify(expr_u / du)
        if not ratio_sub.has(var):
            return c, du
        ratio_sub2 = sp.simplify(ratio.subs(c, u_sym))
        if not ratio_sub2.has(var):
            return c, du

    return None, None


def _detect_exp_rational_u(expr: sp.Expr, var: sp.Symbol) -> tuple[sp.Expr, sp.Expr] | None:
    """Detect u = exp(var) when expr is rational in exp(var) (any real integer/rational powers).

    Returns (u_candidate, integrand expressed only in the u symbol) or None.
    """
    if not expr.has(sp.exp):
        return None
    if not any(
        isinstance(node, sp.exp)
        and node.args[0].has(var)
        and sp.simplify(node.args[0] / var) != 1
        for node in expr.atoms(sp.exp)
    ):
        return None
    z = sp.Dummy("z", positive=True)

    def _repl(node):
        coeff = sp.simplify(node.args[0] / var)
        if coeff.is_number and coeff.is_real:
            return z**coeff
        return node

    try:
        as_z = expr.replace(
            lambda node: isinstance(node, sp.exp) and node.args[0].has(var),
            _repl,
        )
        if as_z.has(var):
            return None
        ratio_z = sp.simplify(as_z / z)  # dx = dz / exp(var)
        u_sym = sp.Symbol("u", real=True)
        integrand_u = sp.simplify(ratio_z.subs(z, u_sym))
        if integrand_u.has(z) or integrand_u.has(var):
            return None
        return sp.exp(var), integrand_u
    except Exception:
        return None


def _format_dx_from_du(du_expr: sp.Expr, var_sym: sp.Symbol) -> str:
    """Format dx in terms of du, avoiding compound fractions like du/(1/x) or du/1."""
    try:
        if du_expr == 1 or du_expr == sp.Integer(1):
            return "du"
        if du_expr == -1 or du_expr == sp.Integer(-1):
            return "-du"
        numer, denom = du_expr.as_numer_denom()
        if denom != 1 and denom != sp.Integer(1):
            inv_du = sp.cancel(1 / du_expr)
            if inv_du == 1 or inv_du == sp.Integer(1):
                return "du"
            return f"{_to_latex(inv_du)} \\, du"
        return f"\\frac{{du}}{{{_to_latex(du_expr)}}}"
    except Exception:
        return f"\\frac{{du}}{{{_to_latex(du_expr)}}}"


def _du_factor_info(expr: sp.Expr, du: sp.Expr, var_sym: sp.Symbol) -> tuple[str, sp.Expr | None]:
    """Classify how du appears in expr: literal factor, constant multiple, or neither."""
    try:
        if du == 0:
            return "none", None
        numer, denom = sp.fraction(sp.cancel(expr / du))
        if denom.has(var_sym):
            return "none", None
        if denom == 1:
            return "literal", sp.Integer(1)
        if denom.is_number and du.has(var_sym):
            return "constant", denom
        return "none", None
    except Exception:
        return "none", None


def _detect_algebraic_u_candidate(
    expr: sp.Expr,
    var: sp.Symbol = X,
) -> tuple[sp.Expr, sp.Expr, sp.Expr, sp.Expr] | None:
    """Detect affine u = a*var + b requiring algebraic back-substitution (e.g. x*sqrt(x+1)).

    Returns (u_candidate, du_candidate, var_in_terms_of_u, expanded_integrand_u) or None.
    Only accepts candidates whose transformed integrand expands into standard integrable terms.
    """
    candidates: list[sp.Expr] = []
    for node in expr.atoms(sp.Pow):
        base = node.base
        if (
            base != var
            and base.has(var)
            and not base.is_number
            and _is_affine_in(base, var)
            and (not node.exp.is_Integer or abs(int(node.exp)) >= 2)
        ):
            candidates.append(base)

    numer, denom = expr.as_numer_denom()
    if denom != 1 and denom != var and denom.has(var) and _is_affine_in(denom, var):
        candidates.append(denom)

    u_sym = sp.Symbol("u", real=True)
    seen: set[sp.Expr] = set()
    for c in candidates:
        if c in seen:
            continue
        seen.add(c)
        du = sp.diff(c, var)
        if du == 0 or du.has(var):
            continue
        try:
            sols = sp.solve(sp.Eq(u_sym, c), var)
            if len(sols) != 1:
                continue
            x_sol = sols[0]
            subbed = sp.expand(sp.simplify((expr / du).subs(var, x_sol)))
            if not (subbed.free_symbols <= {u_sym}):
                continue
            if sp.simplify(du * subbed.subs(u_sym, c) - expr) != 0:
                continue
            if not check_standard_form(subbed, u_sym):
                continue
            int_u = sp.integrate(subbed, u_sym)
            if int_u.has(sp.Integral) or any(int_u.has(f) for f in SPECIAL_FUNCS):
                continue
            return c, du, x_sol, subbed
        except Exception:
            continue
    return None


def _is_exp_factor(factor: sp.Expr, var: sp.Symbol) -> bool:
    """True when factor contains e^(...) or a^g(var) with numeric base a."""
    if factor.has(sp.exp):
        return True
    return any(node.base.is_number and node.exp.has(var) for node in factor.atoms(sp.Pow))


def _detect_parts_candidate(expr: sp.Expr, var: sp.Symbol = X) -> tuple[sp.Expr, sp.Expr, str] | None:
    """Identify decomposition expr = u * v' for integration by parts using LIATE rule.

    Returns (u, dv_factor, reason) or None.
    """
    # 1. Single function: ln(x), arctan(x), arcsin(x)
    if isinstance(expr, sp.log) or expr.func in (sp.atan, sp.asin, sp.acos):
        return expr, sp.Integer(1), "ฟังก์ชันลอการิทึมหรือตรีโกณมิติผกผันเดี่ยว (กำหนด dv = dx)"

    # 2. Product forms
    factors = list(expr.as_ordered_factors()) if expr.is_Mul else [expr]
    log_factors = [f for f in factors if f.has(sp.log)]
    inv_trig_factors = [f for f in factors if any(f.has(cls) for cls in (sp.atan, sp.asin, sp.acos))]
    poly_factors = [f for f in factors if f.is_polynomial(var)]
    exp_factors = [f for f in factors if _is_exp_factor(f, var)]
    trig_factors = [f for f in factors if any(f.has(cls) for cls in (sp.sin, sp.cos, sp.tan))]

    # LIATE Rule:
    # L / I before A
    if log_factors:
        u_cand = sp.Mul(*log_factors)
        dv_cand = sp.Mul(*[f for f in factors if f not in log_factors])
        return u_cand, dv_cand, "ตามแนวทาง LIATE: เลือกฟังก์ชันลอการิทึม (L) เป็น u และฟังก์ชันพีชคณิต (A) เป็น dv"
    if inv_trig_factors:
        u_cand = sp.Mul(*inv_trig_factors)
        dv_cand = sp.Mul(*[f for f in factors if f not in inv_trig_factors])
        return u_cand, dv_cand, "ตามแนวทาง LIATE: เลือกฟังก์ชันตรีโกณมิติผกผัน (I) เป็น u"

    # A before T / E
    if poly_factors and (exp_factors or trig_factors):
        u_cand = sp.Mul(*poly_factors)
        other_factors = [f for f in factors if f not in poly_factors]
        dv_cand = sp.Mul(*other_factors)
        return u_cand, dv_cand, "ตามแนวทาง LIATE: เลือกฟังก์ชันพีชคณิต (A) เป็น u เพื่อลดทอนดีกรีผ่านการหาอนุพันธ์"

    # Cyclic E * T
    if exp_factors and trig_factors:
        u_cand = sp.Mul(*exp_factors)
        dv_cand = sp.Mul(*trig_factors)
        return u_cand, dv_cand, "ฟังก์ชันเอกซ์โพเนนเชียลคูณกับฟังก์ชันตรีโกณมิติ (Cyclic Integration)"

    return None


def _get_domain_note(expr: sp.Expr, var: sp.Symbol = X) -> str:
    """Generate domain condition note under the Universal Step Contract."""
    notes = []
    has_pos_x = False
    positive_args = set()
    if expr.has(sp.log):
        for node in expr.atoms(sp.log):
            notes.append(f"${_to_latex(node.args[0])} > 0$")
            positive_args.add(node.args[0])
            if node.args[0] == var:
                has_pos_x = True
    numer, denom = expr.as_numer_denom()
    if denom != 1 and denom.has(var):
        if not (has_pos_x and denom == var):
            notes.append(f"${_to_latex(denom)} \\neq 0$")
    for node in expr.atoms(sp.Pow):
        if node.exp.is_Rational and node.exp.q % 2 == 0:
            if node.base in positive_args:
                continue
            try:
                poly = sp.Poly(node.base, var)
                if poly.is_quadratic:
                    a_c, b_c, c_c = poly.all_coeffs()
                    if a_c > 0 and (b_c**2 - 4 * a_c * c_c) < 0:
                        continue
            except Exception:
                pass
            notes.append(f"${_to_latex(node.base)} \\geq 0$")

    if expr.has(sp.sec, sp.tan):
        for node in expr.atoms(sp.sec, sp.tan):
            arg = node.args[0]
            cond = f"$\\cos({_to_latex(arg)}) \\neq 0$"
            if cond not in notes:
                notes.append(cond)
    if expr.has(sp.csc, sp.cot):
        for node in expr.atoms(sp.csc, sp.cot):
            arg = node.args[0]
            cond = f"$\\sin({_to_latex(arg)}) \\neq 0$"
            if cond not in notes:
                notes.append(cond)

    if notes:
        return f"เงื่อนไขโดเมน: ขั้นตอนนี้ถูกต้องบนช่วงที่ " + " และ ".join(notes)
    return "เงื่อนไขโดเมน: ฟังก์ชันหาปริพันธ์ได้บนทุกช่วงที่ฟังก์ชันมีความต่อเนื่อง ($x \\in \\mathbb{R}$)"


def solve_substitution(expr_str: str, var: str | sp.Symbol | None = None) -> dict:
    """Solve integral using u-substitution or integration by parts under Universal Step Contract."""
    clean = (expr_str or "").strip()
    if not clean:
        return {
            "ok": False,
            "result": None,
            "latex": "",
            "steps": [],
            "expr": None,
            "u_candidate": None,
            "du_candidate": None,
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

        antideriv, integration_expr = _integrate_prefer_real(expr, var_sym)
        v_lat = _to_latex(var_sym)
        domain_note = _get_domain_note(expr, var_sym)

        orig_expr = expr
        expr = integration_expr
        simplified_step = None
        if antideriv.has(sp.Integral):
            try:
                trig_rep = expr.replace(sp.tan, lambda a: sp.sin(a) / sp.cos(a))
                trig_rep = trig_rep.replace(sp.cot, lambda a: sp.cos(a) / sp.sin(a))
                trig_rep = trig_rep.replace(sp.sec, lambda a: 1 / sp.cos(a))
                trig_rep = trig_rep.replace(sp.csc, lambda a: 1 / sp.sin(a))
                simp_expr = sp.cancel(trig_rep)
                if simp_expr != expr:
                    res_simp = sp.integrate(simp_expr, var_sym)
                    if not res_simp.has(sp.Integral):
                        expr = simp_expr
                        antideriv = res_simp
                        simplified_step = (
                            f"จัดรูปฟังก์ชันตรีโกณมิติก่อนหาปริพันธ์: "
                            f"แปลงรูปฟังก์ชันเพื่อให้หาปฏิยานุพันธ์ได้:\n"
                            f"{_to_latex(orig_expr)} = {_to_latex(simp_expr)}"
                        )
            except Exception:
                pass

        if antideriv.has(sp.Integral):
            return {
                "ok": False,
                "result": None,
                "latex": "",
                "steps": [
                    f"กำหนดโจทย์ปริพันธ์: $\\int {_to_latex(expr)} \\, d{v_lat}$",
                    "ระบบไม่สามารถหาปฏิยานุพันธ์ของฟังก์ชันนี้ได้ในรูปแบบปิด (Unevaluated Integral)",
                ],
                "expr": expr,
                "u_candidate": None,
                "du_candidate": None,
                "status": "unsupported",
                "warning": "ไม่สามารถหาปฏิยานุพันธ์ในรูปปิดได้",
                "error": "ไม่สามารถหาปฏิยานุพันธ์ของฟังก์ชันนี้ได้ในรูปแบบปิด",
                "variable": str(var_sym.name),
            }

        has_special = any(antideriv.has(f) for f in SPECIAL_FUNCS)

        steps = [
            f"กำหนดโจทย์ปริพันธ์: $\\int {_to_latex(orig_expr)} \\, d{v_lat}$",
        ]
        if simplified_step:
            steps.append(simplified_step)

        if has_special:
            status = "non_elementary"
            warning = "ฟังก์ชันนี้ไม่มีปฏิยานุพันธ์ในรูปฟังก์ชันมูลฐาน (Non-Elementary Antiderivative)"
            steps.append(
                "ข้อสังเกตเชิงแนวคิด: ฟังก์ชันนี้ไม่มีปฏิยานุพันธ์ในรูปฟังก์ชันมูลฐาน (Non-Elementary Antiderivative) ตามทฤษฎีบทของ Liouville จึงไม่สามารถหาผลลัพธ์ด้วยเทคนิคการเปลี่ยนตัวแปรหรือ By Parts ปกติได้"
            )
            steps.append(
                f"ผลลัพธ์อยู่ในรูปฟังก์ชันพิเศษระดับสูง: $\\int {_to_latex(expr)} \\, d{v_lat} = {_to_latex(antideriv)} + C$"
            )
            steps.append(domain_note)
            return {
                "ok": True,
                "result": antideriv,
                "latex": f"\\int {_to_latex(expr)} \\, d{v_lat} = {_to_latex(antideriv)} + C",
                "steps": steps,
                "expr": expr,
                "u_candidate": None,
                "du_candidate": None,
                "status": status,
                "warning": warning,
                "error": None,
                "variable": str(var_sym.name),
                "method": "non_elementary",
            }

        # -------------------------------------------------------------
        # Determine whether to solve with u-Substitution or By Parts
        # -------------------------------------------------------------
        u_cand, du_cand = _detect_u_candidate(expr, var_sym)
        integrand_u_override = None
        if u_cand is None:
            exp_u = _detect_exp_rational_u(expr, var_sym)
            if exp_u is not None:
                u_cand, integrand_u_override = exp_u
                du_cand = sp.exp(var_sym)
        is_clean_usub = False
        if u_cand is not None and du_cand is not None:
            ratio = sp.simplify(expr / du_cand)
            if not ratio.has(var_sym):
                is_clean_usub = True
            else:
                u_temp = sp.Symbol("_u_temp")
                ratio_sub = sp.simplify(ratio.subs(u_cand, u_temp))
                if not ratio_sub.has(var_sym):
                    is_clean_usub = True

        parts_cand = None
        if not is_clean_usub:
            parts_cand = _detect_parts_candidate(expr, var_sym)

        algebraic_x_sol = None
        if u_cand is None and parts_cand is None:
            alg_u = _detect_algebraic_u_candidate(expr, var_sym)
            if alg_u is not None:
                u_cand, du_cand, algebraic_x_sol, integrand_u_override = alg_u

        # Route B: Integration by Parts
        if parts_cand is not None:
            u_p, dv_p, parts_reason = parts_cand
            du_p = sp.diff(u_p, var_sym)
            v_p = sp.integrate(dv_p, var_sym)
            v_du = sp.simplify(v_p * du_p)
            rem_integral = sp.integrate(v_du, var_sym)
            if not rem_integral.has(sp.Integral):
                constructed = sp.simplify(u_p * v_p - rem_integral)
                if _derivative_matches(constructed, expr, var_sym):
                    antideriv = constructed
            antideriv = _wrap_new_logs(antideriv, orig_expr)
            rem_integral_disp = _wrap_new_logs(rem_integral, v_du)

            steps.append(
                f"เลือกวิธี: การหาปริพันธ์ทีละส่วน (By Parts) ตามสูตร $\\int u \\, dv = uv - \\int v \\, du$ ({parts_reason})"
            )
            steps.append(
                f"กำหนดตัวแปร: กำหนดตัวแปรและหาอนุพันธ์กับปฏิยานุพันธ์:\n"
                f"- กำหนด $u = {_to_latex(u_p)} \\implies du = {_to_latex(du_p)} \\, d{v_lat}$\n"
                f"- กำหนด $dv = {_to_latex(dv_p)} \\, d{v_lat} \\implies v = \\int {_to_latex(dv_p)} \\, d{v_lat} = {_to_latex(v_p)}$"
            )
            steps.append(
                f"แทนค่าลงในสูตร By Parts: $\\int u \\, dv = uv - \\int v \\, du = \\left({_to_latex(u_p)}\\right)\\left({_to_latex(v_p)}\\right) - \\int \\left({_to_latex(v_p)}\\right)\\left({_to_latex(du_p)}\\right) \\, d{v_lat}$"
            )
            steps.append(
                f"คำนวณปริพันธ์ที่เหลือ: จัดรูปและหาค่า $\\int v \\, du = \\int {_to_latex(v_du)} \\, d{v_lat} = {_to_latex(rem_integral_disp)}$"
            )
            steps.append(domain_note)
            steps.append(
                f"สรุปผลลัพธ์: $\\int {_to_latex(expr)} \\, d{v_lat} = {_to_latex(antideriv)} + C$"
            )

            return {
                "ok": True,
                "result": antideriv,
                "latex": f"\\int {_to_latex(expr)} \\, d{v_lat} = {_to_latex(antideriv)} + C",
                "steps": steps,
                "expr": expr,
                "u_candidate": None,
                "du_candidate": None,
                "status": "elementary",
                "warning": None,
                "error": None,
                "variable": str(var_sym.name),
                "method": "by_parts",
                "parts_info": {
                    "u": u_p,
                    "dv": dv_p,
                    "du": du_p,
                    "v": v_p,
                    "remainder": v_du,
                },
            }

        # Route A: u-Substitution
        if u_cand is not None and du_cand is not None:
            u_sym = sp.Symbol("u", real=True)
            if integrand_u_override is not None:
                integrand_u = integrand_u_override
            else:
                expr_u = expr.subs(u_cand, u_sym)
                ratio = sp.simplify(expr_u / du_cand)
                integrand_u = ratio if not ratio.has(var_sym) else sp.simplify(sp.simplify(expr / du_cand).subs(u_cand, u_sym))
            integral_u = sp.integrate(integrand_u, u_sym)
            if not integral_u.has(sp.Integral):
                subbed_antideriv = _wrap_new_logs(integral_u.subs(u_sym, u_cand), orig_expr)
                # EXPL-04: Prefer clean factored substitution result over expanded polynomial/radical products
                antideriv = subbed_antideriv

            antideriv = _wrap_new_logs(antideriv, orig_expr)
            integral_u_disp = _wrap_new_logs(integral_u, integrand_u)

            steps.append(
                "เลือกวิธี: การเปลี่ยนตัวแปรพร้อมการจัดรูปพีชคณิตเสริม (Integration by Substitution)"
                if algebraic_x_sol is not None
                else "เลือกวิธี: การเปลี่ยนตัวแปร (Integration by Substitution) โดยเลือกฟังก์ชันก้อนในที่มีอนุพันธ์คูณร่วมอยู่"
            )
            dx_lat = _format_dx_from_du(du_cand, var_sym)
            factor_kind, factor_const = ("none", None) if algebraic_x_sol is not None else _du_factor_info(expr, du_cand, var_sym)
            is_exact_factor = factor_kind == "literal"
            is_const_factor = factor_kind == "constant"
            if du_cand == 1 or du_cand == sp.Integer(1):
                du_step = f"กำหนดตัวแปร: กำหนดตัวแปร $u = {_to_latex(u_cand)}$ จะได้ $du = d{v_lat}$"
            elif is_exact_factor:
                du_step = (
                    f"กำหนดตัวแปร: กำหนดตัวแปร $u = {_to_latex(u_cand)}$ จะได้ $du = {_to_latex(du_cand)} \\, d{v_lat}$ "
                    f"โดยจับกลุ่มทั้งก้อน ${_to_latex(du_cand)} \\, d{v_lat} = du$ จากตัวประกอบที่มีอยู่แล้วในโจทย์"
                )
            else:
                du_step = f"กำหนดตัวแปร: กำหนดตัวแปร $u = {_to_latex(u_cand)}$ จะได้ $du = {_to_latex(du_cand)} \\, d{v_lat}$ หรือ $d{v_lat} = {dx_lat}$"
            steps.append(du_step)
            if algebraic_x_sol is not None:
                steps.append(
                    f"จัดรูปพีชคณิตเสริม: จาก $u = {_to_latex(u_cand)}$ แก้สมการหา ${v_lat}$ ในรูปของ $u$ ได้เป็น "
                    f"${v_lat} = {_to_latex(algebraic_x_sol)}$ เพื่อนำไปแทนตัวแปร ${v_lat}$ ที่ยังเหลืออยู่"
                )
            integrand_u_tex = (
                f"\\left({_to_latex(integrand_u)}\\right)"
                if isinstance(integrand_u, sp.Add)
                else _to_latex(integrand_u)
            )
            if algebraic_x_sol is not None:
                subst_lead = (
                    f"เปลี่ยนรูปปริพันธ์: แทนค่า ${v_lat} = {_to_latex(algebraic_x_sol)}$ "
                    f"และ $u = {_to_latex(u_cand)}$ ในโจทย์ (รวมถึง $d{v_lat} = {dx_lat}$) "
                    f"แล้วคูณกระจายเพื่อให้เหลือเฉพาะตัวแปร $u$"
                )
            elif is_exact_factor:
                subst_lead = (
                    f"เปลี่ยนรูปปริพันธ์: จับกลุ่มพจน์ ${_to_latex(du_cand)} \\, d{v_lat} = du$ ที่มีอยู่แล้วในโจทย์ "
                    f"แล้วแทนค่า $u$ โดยไม่ต้องเขียน ${v_lat}$ เป็นฟังก์ชันของ $u$ และไม่ต้องหารด้วย ${_to_latex(du_cand)}$"
                )
            elif is_const_factor:
                subst_lead = (
                    f"เปลี่ยนรูปปริพันธ์: ดึงค่าคงที่ $\\frac{{1}}{{{_to_latex(factor_const)}}}$ ออกมา แล้วจับกลุ่มตัวประกอบของ "
                    f"$du = {_to_latex(du_cand)} \\, d{v_lat}$ เพื่อแทนค่า $u$ ทำให้เหลือเฉพาะตัวแปร $u$"
                )
            else:
                subst_lead = f"เปลี่ยนรูปปริพันธ์: แทนค่า $u$ และ $d{v_lat} = {dx_lat}$ ในโจทย์ ทำให้เหลือเฉพาะตัวแปร $u$"
            steps.append(
                f"{subst_lead}:\n$\\int {_to_latex(expr)} \\, d{v_lat} = \\int {integrand_u_tex} \\, du$"
            )
            steps.append(
                f"คำนวณปริพันธ์เทียบกับตัวแปร u: $\\int {integrand_u_tex} \\, du = {_to_latex(integral_u_disp)} + C$"
            )
            steps.append(
                f"แทนค่ากลับ: แทนค่า $u = {_to_latex(u_cand)}$ กลับคืน:\n${_to_latex(antideriv)} + C$"
            )
            steps.append(domain_note)
            steps.append(
                f"สรุปผลลัพธ์: $\\int {_to_latex(expr)} \\, d{v_lat} = {_to_latex(antideriv)} + C$"
            )

            return {
                "ok": True,
                "result": antideriv,
                "latex": f"\\int {_to_latex(expr)} \\, d{v_lat} = {_to_latex(antideriv)} + C",
                "steps": steps,
                "expr": expr,
                "u_candidate": u_cand,
                "du_candidate": du_cand,
                "status": "elementary",
                "warning": None,
                "error": None,
                "variable": str(var_sym.name),
                "method": "substitution",
            }

        # Standard rules route
        antideriv = _wrap_new_logs(antideriv, orig_expr)
        steps.append(
            "คำนวณปริพันธ์โดยใช้สูตรพื้นฐานของแคลคูลัส"
        )
        steps.append(domain_note)
        steps.append(
            f"สรุปผลลัพธ์: $\\int {_to_latex(expr)} \\, d{v_lat} = {_to_latex(antideriv)} + C$"
        )

        return {
            "ok": True,
            "result": antideriv,
            "latex": f"\\int {_to_latex(expr)} \\, d{v_lat} = {_to_latex(antideriv)} + C",
            "steps": steps,
            "expr": expr,
            "u_candidate": None,
            "du_candidate": None,
            "status": "elementary",
            "warning": None,
            "error": None,
            "variable": str(var_sym.name),
            "method": "standard",
        }

    except Exception as e:
        return {
            "ok": False,
            "result": None,
            "latex": "",
            "steps": [],
            "expr": None,
            "u_candidate": None,
            "du_candidate": None,
            "status": "error",
            "warning": None,
            "error": f"ไม่สามารถคำนวณได้: {e}",
        }


def _is_affine_in(expr: sp.Expr, var: sp.Symbol) -> bool:
    """True when expr is a non-constant polynomial of degree at most 1 in var."""
    try:
        poly = sp.Poly(expr, var)
    except Exception:
        return False
    return poly.degree() == 1


def check_standard_form(h: sp.Expr, var: sp.Symbol) -> bool:
    """Check if expression h(var) is in standard form of elementary functions integrable directly."""
    try:
        expanded = sp.expand(h)
        terms = sp.Add.make_args(expanded)
        for t in terms:
            c, r = t.as_coeff_Mul()
            if r == 1 or r == var:
                continue
            if isinstance(r, sp.Pow) and r.base == var:
                continue
            if r == sp.exp(var):
                continue
            if r in (sp.sin(var), sp.cos(var), sp.sec(var)**2, sp.csc(var)**2):
                continue
            if r == 1 / (var**2 + 1):
                continue
            if isinstance(r, (sp.sin, sp.cos, sp.tan, sp.cot, sp.sec, sp.csc, sp.exp, sp.sinh, sp.cosh)) and _is_affine_in(r.args[0], var):
                continue
            if (
                isinstance(r, sp.Pow)
                and r.exp == 2
                and isinstance(r.base, (sp.sec, sp.csc))
                and _is_affine_in(r.base.args[0], var)
            ):
                continue
            return False
        return True
    except Exception:
        return False


def get_suggested_u_candidates(expr_str: str, var: str | sp.Symbol | None = None) -> list[str]:
    """Generate list of suggested candidate u functions for student practice."""
    try:
        clean_expr, diff_var = _clean_calculus_input(expr_str)
        expr = _parse_input(clean_expr)
        if var is None:
            var_sym = sp.Symbol(diff_var) if diff_var is not None else _get_variable(expr)
        elif isinstance(var, str):
            var_sym = sp.Symbol(var)
        else:
            var_sym = var

        cands = []
        best_u, _ = _detect_u_candidate(expr, var_sym)
        if best_u is not None:
            cands.append(best_u)

        for node in expr.atoms(sp.Pow):
            if node.base != var_sym and node.base.has(var_sym) and not node.base.is_number:
                cands.append(node.base)
            if node.exp.is_Rational and not node.exp.is_Integer and node.has(var_sym):
                cands.append(node)

        for cls in (sp.sin, sp.cos, sp.tan, sp.sec, sp.csc, sp.cot):
            for node in expr.atoms(cls):
                if node.args[0] != var_sym and node.args[0].has(var_sym):
                    cands.append(node.args[0])
                cands.append(node)

        for node in expr.atoms(sp.tan):
            arg = node.args[0]
            if arg.has(var_sym):
                cands.append(sp.cos(arg))
                cands.append(sp.sin(arg))
        for node in expr.atoms(sp.cot):
            arg = node.args[0]
            if arg.has(var_sym):
                cands.append(sp.sin(arg))
                cands.append(sp.cos(arg))

        for node in expr.atoms(sp.exp):
            if node.args[0] != var_sym and node.args[0].has(var_sym):
                cands.append(node.args[0])
            cands.append(node)

        for node in expr.atoms(sp.log):
            if node.has(var_sym):
                cands.append(node)
                if node.args[0] != var_sym and node.args[0].has(var_sym):
                    cands.append(node.args[0])

        numer, denom = expr.as_numer_denom()
        if denom != 1 and denom.has(var_sym) and denom != var_sym:
            cands.append(denom)

        if expr.is_Mul:
            for f in expr.args:
                if f.has(var_sym) and f != var_sym:
                    if f.is_Pow and (f.exp.is_negative or f.exp.is_Integer):
                        continue
                    cands.append(f)

        seen = set()
        result = []
        for c in cands:
            s_code = str(c)
            if s_code not in seen and c != var_sym:
                seen.add(s_code)
                result.append(s_code)

        return result[:6]
    except Exception:
        return []


def verify_user_u_substitution(
    expr_str: str,
    u_str: str,
    var: str | sp.Symbol | None = None,
) -> dict:
    """Verify student choice of u: whether it succeeds directly, requires algebra, or fails."""
    clean_expr_str = (expr_str or "").strip()
    clean_u_str = (u_str or "").strip()

    if not clean_expr_str or not clean_u_str:
        return {
            "ok": False,
            "status": "error",
            "status_th": "ข้อมูลไม่ครบถ้วน",
            "message": "กรุณาระบุทั้งโจทย์ปริพันธ์และฟังก์ชัน u ที่ต้องการทดสอบ",
            "steps": [],
            "latex": "",
            "result": None,
            "variable": "x",
        }

    try:
        clean_expr, diff_var = _clean_calculus_input(clean_expr_str)
        expr = _parse_input(clean_expr)
        u_expr = _parse_input(clean_u_str)

        if var is None:
            var_sym = sp.Symbol(diff_var) if diff_var is not None else _get_variable(expr)
        elif isinstance(var, str):
            var_sym = sp.Symbol(var)
        else:
            var_sym = var

        v_lat = _to_latex(var_sym)
        domain_note = _get_domain_note(expr, var_sym)

        # Check if u contains variable x
        if not u_expr.has(var_sym):
            return {
                "ok": False,
                "status": "invalid",
                "status_th": "ตัวแปร u ไม่ถูกต้อง",
                "message": f"ตัวแปร $u$ ต้องขึ้นอยู่กับตัวแปร ${v_lat}$ ไม่สามารถเป็นค่าคงที่ได้",
                "steps": [
                    f"โจทย์ปริพันธ์: $\\int {_to_latex(expr)} \\, d{v_lat}$",
                    f"ค่าที่เลือก: $u = {_to_latex(u_expr)}$ เป็นค่าคงที่ ไม่มีตัวแปร ${v_lat}$ จึงมี $du = 0$ และใช้แทนตัวแปรไม่ได้",
                ],
                "latex": "",
                "result": None,
                "variable": str(var_sym.name),
            }

        # Check trivial case u = x
        if u_expr == var_sym:
            return {
                "ok": True,
                "status": "trivial",
                "status_th": "ไม่มีการลดทอนความซับซ้อน",
                "message": f"การกำหนด $u = {v_lat}$ เป็นเพียงการเปลี่ยนชื่อตัวอักษร ไม่ได้ช่วยให้หาปริพันธ์ง่ายขึ้น",
                "steps": [
                    f"โจทย์ปริพันธ์: $\\int {_to_latex(expr)} \\, d{v_lat}$",
                    f"กำหนด $u = {v_lat} \\implies du = d{v_lat}$",
                    f"แทนค่าแล้วได้: $\\int {_to_latex(expr.subs(var_sym, sp.Symbol('u')))} \\, du$ ซึ่งมีความซับซ้อนเท่ากับโจทย์เดิมทุกประการ",
                ],
                "latex": "",
                "result": None,
                "variable": str(var_sym.name),
            }

        # Reject u built from symbols other than the integration variable (e.g. u = x + y)
        extra_symbols = u_expr.free_symbols - {var_sym}
        if extra_symbols:
            names = ", ".join(sorted(s.name for s in extra_symbols))
            return {
                "ok": False,
                "status": "invalid",
                "status_th": "ตัวแปร u ไม่ถูกต้อง",
                "message": f"โปรแกรมรับนิพจน์ที่ใช้เฉพาะตัวแปร ${v_lat}$ สำหรับปริพันธ์นี้ แต่ค่าที่ใส่มีตัวแปรอื่นปนอยู่ ({names}) กรุณาตรวจตัวแปรที่ป้อน",
                "steps": [
                    f"โจทย์ปริพันธ์: ${_to_latex(sp.Integral(expr, var_sym))}$",
                    f"ค่าที่เลือก: $u = {_to_latex(u_expr)}$ มีตัวแปรอื่นที่ไม่ใช่ ${v_lat}$ โปรแกรมจึงตรวจวิธีแทนตัวแปรต่อไม่ได้",
                ],
                "latex": "",
                "result": None,
                "variable": str(var_sym.name),
            }

        du = sp.diff(u_expr, var_sym)
        ratio = sp.simplify(expr / du)
        u_sym = sp.Symbol("u")
        power_relation = None

        # A reciprocal of an affine term can turn f dx into c du/u.
        ratio_u = ratio.replace(u_expr, u_sym)
        reciprocal = False
        numerator, denominator = u_expr.as_numer_denom()
        if (numerator.is_real and numerator.is_nonzero and denominator.is_polynomial(var_sym)
                and sp.degree(denominator, var_sym) == 1):
            scale = sp.cancel(ratio * u_expr)
            if scale.is_number and scale.is_real and scale.is_nonzero:
                reciprocal = True
                ratio_u = scale / u_sym
                power_relation = (denominator, numerator / u_sym)
                domain_note = f"เงื่อนไข: ใช้บนแต่ละช่วงที่ ${_to_latex(denominator)} \\ne 0$ และ $u \\ne 0$ ภายในโดเมนเดิม"
        if ratio_u.has(var_sym) and not u_expr.is_Pow and u_expr != 1 / var_sym:
            cand_ratio_u = sp.simplify(ratio.subs(u_expr, u_sym))
            if not cand_ratio_u.has(var_sym):
                ratio_u = cand_ratio_u

        if ratio_u.has(var_sym) and u_expr.is_polynomial(var_sym):
            terms = sp.Poly(u_expr, var_sym).terms()
            nonconstant = [(degree, coeff) for (degree,), coeff in terms if degree]
            if len(nonconstant) == 1 and nonconstant[0][0] > 1:
                degree, coeff = nonconstant[0]
                power = var_sym**degree
                transformed = (u_sym - u_expr.subs(var_sym, 0)) / coeff
                candidate = sp.simplify(ratio.subs(power, transformed))
                if candidate.free_symbols <= {u_sym}:
                    ratio_u = candidate
                    power_relation = (power, transformed)

        # -------------------------------------------------------------
        # 0. Radical substitution u = sqrt(g): use u^2 = g(x), not an inverse branch
        # -------------------------------------------------------------
        if ratio_u.has(var_sym):
            radical_res = _radical_u_integrand(expr, u_expr, var_sym, u_sym)
            if radical_res is not None and sp.simplify(
                du * radical_res[0].subs(u_sym, u_expr) - expr
            ) == 0:
                integrand_u_rad, g_base = radical_res
                integral_u_rad = sp.integrate(integrand_u_rad, u_sym)
                antideriv_rad = sp.simplify(integral_u_rad.subs(u_sym, u_expr))
                if (
                    not integral_u_rad.has(sp.Integral)
                    and not any(integral_u_rad.has(f) for f in SPECIAL_FUNCS)
                    and _derivative_matches(antideriv_rad, expr, var_sym)
                ):
                    integral_u_rad_disp = _wrap_new_logs(integral_u_rad, integrand_u_rad)
                    antideriv_rad_disp = _wrap_new_logs(antideriv_rad, expr)
                    dg_base = sp.simplify(sp.diff(g_base, var_sym))
                    steps = [
                        f"กำหนดโจทย์ปริพันธ์: ${_to_latex(sp.Integral(expr, var_sym))}$",
                        (
                            f"ให้ $u = {_to_latex(u_expr)}$ เมื่อ ${_to_latex(g_base)} > 0$ "
                            f"จะได้ $u^2 = {_to_latex(g_base)}$ และ "
                            f"$2u\\,du = {_to_latex(dg_base)} \\, d{v_lat}$"
                        ),
                        f"จัดรูปด้วยความสัมพันธ์ข้างต้น: ${_to_latex(sp.Integral(expr, var_sym))} = {_to_latex(sp.Integral(integrand_u_rad, u_sym))}$",
                        f"หาปริพันธ์เทียบกับ $u$: ${_to_latex(sp.Integral(integrand_u_rad, u_sym))} = {_to_latex(integral_u_rad_disp)} + C$",
                        f"แทนค่ากลับ: แทนค่า $u = {_to_latex(u_expr)}$ ได้เป็น ${_to_latex(antideriv_rad_disp)} + C$",
                        domain_note,
                    ]
                    return {
                        "ok": True,
                        "status": "radical",
                        "status_th": "ทำได้โดยใช้ความสัมพันธ์ระหว่าง $u$ กับรากที่สอง",
                        "message": (
                            f"ถูกต้อง: เลือก $u = {_to_latex(u_expr)}$ และใช้ $u^2 = {_to_latex(g_base)}$ "
                            f"จัดรูปได้โดยไม่ต้องแก้สมการย้อนกลับซึ่งมีสองกิ่ง"
                        ),
                        "steps": steps,
                        "latex": f"\\int {_to_latex(expr)} \\, d{v_lat} = {_to_latex(antideriv_rad_disp)} + C",
                        "result": antideriv_rad_disp,
                        "u_expr": u_expr,
                        "du_expr": du,
                        "integrand_u": integrand_u_rad,
                        "variable": str(var_sym.name),
                    }

        # -------------------------------------------------------------
        # 1. Direct Substitution case
        # -------------------------------------------------------------
        if ratio_u.free_symbols <= {u_sym} and sp.simplify(du * ratio_u.subs(u_sym, u_expr) - expr) == 0:
            antideriv_u = sp.integrate(ratio_u, u_sym)
            if not antideriv_u.has(sp.Integral) and not any(antideriv_u.has(f) for f in SPECIAL_FUNCS):
                antideriv_u_disp = _wrap_new_logs(antideriv_u, ratio_u)
                if reciprocal:
                    # Keep the real primitive; expanding log of a negative scale adds i*pi.
                    antideriv_x = sp.simplify(antideriv_u_disp.subs(u_sym, u_expr))
                else:
                    antideriv_x = sp.simplify(antideriv_u.subs(u_sym, u_expr))
                    antideriv_x = sp.expand_log(antideriv_x, force=True)
                    antideriv_x = sp.simplify(antideriv_x)
                    antideriv_x = _wrap_new_logs(antideriv_x, expr)
                dx_lat = _format_dx_from_du(du, var_sym)
                factor_kind, factor_const = _du_factor_info(expr, du, var_sym)
                is_exact_factor = factor_kind == "literal"
                is_const_factor = factor_kind == "constant"
                if power_relation is not None:
                    power, transformed = power_relation
                    diff_step = f"กำหนดตัวแปรและคำนวณอนุพันธ์: $u = {_to_latex(u_expr)} \\implies du = {_to_latex(du)} \\, d{v_lat}$"
                    sub_step = (
                        f"จัดรูปพีชคณิตเสริม: จาก $u = {_to_latex(u_expr)}$ ได้ ${_to_latex(power)} = {_to_latex(transformed)}$ "
                        f"และตรวจสอบว่า $f({v_lat}) = \\left({_to_latex(ratio_u.subs(u_sym, u_expr))}\\right)\\left({_to_latex(du)}\\right)$ บนโดเมนของโจทย์\n"
                        f"$$\\int {_to_latex(expr)} \\, d{v_lat} = \\int {_to_latex(ratio_u)} \\, du$$"
                    )
                elif is_exact_factor:
                    diff_step = f"กำหนดตัวแปรและคำนวณอนุพันธ์: $u = {_to_latex(u_expr)} \\implies du = {_to_latex(du)} \\, d{v_lat}$"
                    sub_step = (
                        f"แทนค่าลงในปริพันธ์โดยจับกลุ่มตัวประกอบร่วม: $\\int {_to_latex(expr)} \\, d{v_lat} = \\int {_to_latex(ratio_u)} \\, du$\n"
                        f"(จับกลุ่มพจน์ ${_to_latex(du)} \\, d{v_lat} = du$ โดยตรง)"
                    )
                elif is_const_factor:
                    diff_step = f"กำหนดตัวแปรและคำนวณอนุพันธ์: $u = {_to_latex(u_expr)} \\implies du = {_to_latex(du)} \\, d{v_lat}$"
                    sub_step = (
                        f"แทนค่าลงในปริพันธ์โดยดึงค่าคงที่ $\\frac{{1}}{{{_to_latex(factor_const)}}}$ ออกมา: $\\int {_to_latex(expr)} \\, d{v_lat} = \\int {_to_latex(ratio_u)} \\, du$\n"
                        f"(จาก $du = {_to_latex(du)} \\, d{v_lat}$ จับกลุ่มตัวประกอบของ $du$ แล้วแทนค่า $u$)"
                    )
                else:
                    diff_step = f"กำหนดตัวแปรและคำนวณอนุพันธ์: $u = {_to_latex(u_expr)} \\implies du = {_to_latex(du)} \\, d{v_lat} \\implies d{v_lat} = {dx_lat}$"
                    sub_step = (
                        f"แทนค่าลงในปริพันธ์และสังเกตการตัดทอน: $\\int {_to_latex(expr)} \\, d{v_lat} = \\int {_to_latex(expr)} \\cdot \\frac{{du}}{{{_to_latex(du)}}} = \\int {_to_latex(ratio_u)} \\, du$\n"
                        f"ตัวแปร ${v_lat}$ ถูกตัดทอนหมด เหลือเพียงฟังก์ชันของตัวแปร $u$"
                    )

                steps = [
                    f"กำหนดโจทย์ปริพันธ์: $\\int {_to_latex(expr)} \\, d{v_lat}$",
                    diff_step,
                    sub_step,
                    f"คำนวณปริพันธ์เทียบกับตัวแปร u: $\\int {_to_latex(ratio_u)} \\, du = {_to_latex(antideriv_u_disp)} + C$",
                    f"แทนค่าตัวแปรกลับในผลลัพธ์: แทนค่า $u = {_to_latex(u_expr)}$ ได้เป็น ${_to_latex(antideriv_x)} + C$",
                    domain_note,
                ]
                return {
                    "ok": True,
                    "status": "algebraic_adjustment" if power_relation is not None else "direct",
                    "status_th": "ทำได้โดยจัดรูปพีชคณิต" if power_relation is not None else "ทำได้โดยตรง (สำเร็จ)",
                    "message": f"ถูกต้องตามหลักการ: การเลือก $u = {_to_latex(u_expr)}$ ทำให้อนุพันธ์ตัดทอนตัวแปรเดิมได้หมด",
                    "steps": steps,
                    "latex": f"\\int {_to_latex(expr)} \\, d{v_lat} = {_to_latex(antideriv_x)} + C",
                    "result": antideriv_x,
                    "u_expr": u_expr,
                    "du_expr": du,
                    "integrand_u": ratio_u,
                    "variable": str(var_sym.name),
                }

        # -------------------------------------------------------------
        # 2. Algebraic Adjustment case
        # -------------------------------------------------------------
        if u_expr != 1 / var_sym:
            sols = sp.solve(sp.Eq(u_sym, u_expr), var_sym)
            if len(sols) == 1:
                for x_sol in sols:
                    subbed = sp.simplify(ratio.subs(var_sym, x_sol))
                    if subbed.free_symbols <= {u_sym} and sp.simplify(du * subbed.subs(u_sym, u_expr) - expr) == 0:
                        int_u = sp.integrate(subbed, u_sym)
                        if not int_u.has(sp.Integral) and not any(int_u.has(f) for f in SPECIAL_FUNCS):
                            if check_standard_form(subbed, u_sym):
                                int_u_disp = _wrap_new_logs(int_u, subbed)
                                antideriv_x = sp.simplify(int_u.subs(u_sym, u_expr))
                                antideriv_x = sp.expand_log(antideriv_x, force=True)
                                antideriv_x = sp.simplify(antideriv_x)
                                antideriv_x = _wrap_new_logs(antideriv_x, expr)
                                dx_lat = _format_dx_from_du(du, var_sym)
                                steps = [
                                    f"กำหนดโจทย์ปริพันธ์: $\\int {_to_latex(expr)} \\, d{v_lat}$",
                                    f"กำหนดตัวแปรและหาอนุพันธ์: $u = {_to_latex(u_expr)} \\implies du = {_to_latex(du)} \\, d{v_lat} \\implies d{v_lat} = {dx_lat}$",
                                    f"แทนค่าลงในปริพันธ์ (พบตัวแปรตกค้าง): $\\int {_to_latex(expr)} \\, d{v_lat} = \\int \\left({_to_latex(ratio)}\\right) du$\nสังเกตว่ายังมีตัวแปร ${v_lat}$ เหลืออยู่",
                                    f"จัดรูปพีชคณิตเสริมโดยแก้สมการย้อนกลับ: จาก $u = {_to_latex(u_expr)}$ แก้สมการหาค่า ${v_lat}$ ในรูปของ $u$ ได้เป็น $${v_lat} = {_to_latex(x_sol)}$$\nนำค่า ${v_lat}$ ไปแทนที่ในปริพันธ์ แล้วคูณกระจาย จะได้ฟังก์ชันของ $u$ ล้วน:\n$$\\int {_to_latex(subbed)} \\, du$$",
                                    f"คำนวณปริพันธ์เทียบกับตัวแปร u: $\\int {_to_latex(subbed)} \\, du = {_to_latex(int_u_disp)} + C$",
                                    f"แทนค่าตัวแปรกลับในผลลัพธ์: แทนค่า $u = {_to_latex(u_expr)}$ ได้เป็น ${_to_latex(antideriv_x)} + C$",
                                    domain_note,
                                ]
                                return {
                                    "ok": True,
                                    "status": "algebraic_adjustment",
                                    "status_th": "ทำได้โดยต้องจัดรูปพีชคณิตเสริมก่อน",
                                    "message": f"ทำได้สำเร็จ: เมื่อแทนค่าแล้วยังเหลือตัวแปร ${v_lat}$ ต้องจัดรูปแก้สมการกลับ ${v_lat} = {_to_latex(x_sol)}$ แทนลงไปเพื่อคูณกระจาย",
                                    "steps": steps,
                                    "latex": f"\\int {_to_latex(expr)} \\, d{v_lat} = {_to_latex(antideriv_x)} + C",
                                    "result": antideriv_x,
                                    "u_expr": u_expr,
                                    "du_expr": du,
                                    "x_sol": x_sol,
                                    "integrand_u": subbed,
                                    "variable": str(var_sym.name),
                                }

        # -------------------------------------------------------------
        # 3. Incompatible case (cannot solve with this u) or requires By Parts
        # -------------------------------------------------------------
        from utils.by_parts_solver import detect_parts_candidate
        parts_c = detect_parts_candidate(expr, var_sym)
        best_u, _ = _detect_u_candidate(expr, var_sym)

        if parts_c is not None and best_u is None:
            return {
                "ok": False,
                "status": "unsuitable_for_substitution",
                "status_th": "ไม่เหมาะกับการแทนตัวแปร u",
                "message": "ระบบยังตรวจวิธีแทนตัวแปรนี้ไม่ได้ แนะนำให้ลองการหาปริพันธ์ทีละส่วน (By Parts)",
                "steps": [
                    f"กำหนดโจทย์ปริพันธ์: $\\int {_to_latex(expr)} \\, d{v_lat}$",
                    f"ข้อสังเกต: โจทย์ข้อนี้อยู่ในรูปแบบผลคูณของสองฟังก์ชันที่แตกต่างกันอย่างสิ้นเชิง ซึ่งสอดคล้องกับกฎ LIATE แนะนำให้เปิดหน้า \"4. การหาปริพันธ์ทีละส่วน\"",
                ],
                "latex": "",
                "result": None,
                "variable": str(var_sym.name),
            }

        return {
            "ok": False,
            "status": "incompatible",
            "status_th": "ระบบยังตรวจวิธีนี้ไม่ได้",
            "message": f"ระบบยังไม่พบวิธีจัดรูป $u = {_to_latex(u_expr)}$ เพื่อกำจัดตัวแปร ${v_lat}$ ได้ทั้งหมด (ยังเหลือตัวแปร ${v_lat}$)",
            "steps": [
                f"กำหนดโจทย์ปริพันธ์: $\\int {_to_latex(expr)} \\, d{v_lat}$",
                f"กำหนดตัวแปรและหาอนุพันธ์: $u = {_to_latex(u_expr)} \\implies du = {_to_latex(du)} \\, d{v_lat}$",
                f"ข้อสังเกต: ระบบยังเขียนพจน์ที่เหลือให้เป็นฟังก์ชันของ $u$ อย่างเดียวไม่ได้ ข้อนี้ไม่ใช่ข้อสรุปว่าวิธีที่เลือกใช้ไม่ได้",
            ],
            "latex": "",
            "result": None,
            "variable": str(var_sym.name),
        }
    except Exception as e:
        return {
            "ok": False,
            "status": "error",
            "status_th": "เกิดข้อผิดพลาด",
            "message": f"ไม่สามารถคำนวณการแทนค่าได้: {e}",
            "steps": [],
            "latex": "",
            "result": None,
            "variable": "x",
        }

