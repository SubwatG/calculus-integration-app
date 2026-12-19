import re
from typing import Any
import sympy as sp
from utils.limit_analysis import analyze_finite_limit, real_odd_root_branch, to_sympy_point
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

TRIG_FUNCTION_ALIASES = {
    "arcsin": sp.asin,
    "arccos": sp.acos,
    "arctan": sp.atan,
    "arcsec": sp.asec,
    "arccsc": sp.acsc,
    "arccot": sp.acot,
}

LOCAL_MATH_DICT = {
    "e": sp.E,
    "E": sp.E,
    "pi": sp.pi,
    "ln": sp.log,
    **TRIG_FUNCTION_ALIASES,
}

PREFERRED_INDEPENDENT_VARS = ["x", "t", "y", "u", "z", "s", "r", "v", "w", "theta"]
PARAM_CONSTANTS = {"a", "b", "c", "k", "m", "n", "p", "q", "d", "A", "B", "C", "K", "M", "N"}


def _to_latex(sym_obj) -> str:
    lat = sp.latex(sym_obj, inv_trig_style="full")
    lat = lat.replace(r"\log", r"\ln")
    lat = re.sub(r"\\operatorname\{a(sin|cos|tan)\}", r"\\arc\1", lat)
    lat = re.sub(r"\\operatorname\{arc(cot|sec|csc)\}", r"\\arc\1", lat)
    lat = re.sub(r"(?<![a-zA-Z\\])a(sin|cos|tan)(?=\s*[\(\{\[_0-9]|\b)", r"\\arc\1", lat)
    return lat


def _clean_calculus_input(expr_str: str) -> tuple[str, str | None]:
    """Sanitize expression string and extract differential variable (e.g. '3t^2 dt' -> '3t^2', 't')."""
    clean = (expr_str or "").strip()
    if not clean:
        return "", None

    # Remove leading integral symbol e.g. \int, int, \int_{0}^{1}
    clean = re.sub(
        r"^(?:\\int|int)(?:_\{[^}]*\}\^\{[^}]*\}|_[^\s^]+\^[^\s]+)?\s*",
        "",
        clean,
    ).strip()

    # Handle standalone differential like 'dt' or 'dx'
    exact_m = re.match(r"^d([a-zA-Z]+|\\[a-zA-Z]+)$", clean)
    if exact_m:
        var_name = exact_m.group(1).lstrip("\\")
        if var_name.lower() in ("x", "t", "y", "u", "z", "s", "r", "v", "w", "theta", "phi", "a", "b", "c", "k"):
            return "1", var_name

    # Detect trailing product e.g. '3t^2 dt', '3t^2*dt', '3t^2\,dt'
    diff_pattern = r"(?:\\,|[\s*])d([a-zA-Z]+|\\[a-zA-Z]+)\s*$"
    m = re.search(diff_pattern, clean)
    detected_diff_var = None
    if m:
        var_name = m.group(1).lstrip("\\")
        if var_name.lower() in ("x", "t", "y", "u", "z", "s", "r", "v", "w", "theta", "phi", "a", "b", "c", "k"):
            detected_diff_var = var_name
            clean = clean[:m.start()].strip()
            if not clean:
                clean = "1"

    return clean, detected_diff_var


_SUPERSCRIPT_MAP = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹", "0123456789")
_TRIG_POWER_RE = re.compile(
    r"\b(sin|cos|tan|sec|csc|cot|sinh|cosh|tanh)\s*(?:\*\*|\^)\s*(\d+)\s*\("
)


def _rewrite_trig_powers(text: str) -> str:
    """Rewrite standard trig power notation like sin^2(x) to (sin(x))**2."""
    pos = 0
    out: list[str] = []
    while True:
        match = _TRIG_POWER_RE.search(text, pos)
        if not match:
            out.append(text[pos:])
            break
        func_name, exp_digits = match.group(1), match.group(2)
        open_idx = match.end() - 1
        depth = 0
        close_idx = -1
        for i in range(open_idx, len(text)):
            ch = text[i]
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
                if depth == 0:
                    close_idx = i
                    break
        if close_idx == -1:
            out.append(text[pos:])
            break
        out.append(text[pos : match.start()])
        inner = _rewrite_trig_powers(text[open_idx + 1 : close_idx])
        out.append(f"({func_name}({inner}))**{exp_digits}")
        pos = close_idx + 1
    return "".join(out)


def normalize_math_notation(expr_str: str) -> str:
    """Normalize common human-typed math notation into SymPy-compatible syntax."""
    text = expr_str.replace("\u2212", "-").replace("\u2013", "-")
    text = text.replace("\u00d7", "*").replace("\u00b7", "*").replace("\u00f7", "/")
    text = re.sub(
        r"([⁰¹²³⁴⁵⁶⁷⁸⁹]+)",
        lambda m: "**" + m.group(1).translate(_SUPERSCRIPT_MAP),
        text,
    )
    text = _rewrite_trig_powers(text)
    if "|" in text and "||" not in text and text.count("|") % 2 == 0:
        text = re.sub(r"\|([^|]+)\|", r"Abs(\1)", text)
    return text


def sanitize_math_input(expr_str: str, max_length: int = 500) -> str:
    """Validate mathematical input string to protect against RCE and Denial-of-Service."""
    clean = (expr_str or "").strip()
    if not clean:
        raise ValueError("Empty input string")
    if len(clean) > max_length:
        raise ValueError(f"ข้อความสูตรยาวเกินกำหนด (สูงสุด {max_length} ตัวอักษร)")

    # Mathematical expressions must not contain quotes, backticks, or semicolons
    if any(c in clean for c in ('"', "'", '`', ';')):
        raise ValueError("ไม่อนุญาตให้ใส่เครื่องหมายคำพูด (quotes) หรือเซมิโคลอนในสูตรคณิตศาสตร์")

    # Filter dangerous keywords at substring level
    dangerous_substrings = (
        "__", "import", "exec", "eval", "open", "print", "system", "builtins",
        "globals", "locals", "subprocess", "shutil", "lambda", "compile",
        "getattr", "setattr", "delattr", "socket", "requests", "urllib", "pty", "breakpoint"
    )
    for sub in dangerous_substrings:
        if sub in clean:
            raise ValueError(f"ตรวจพบคีย์เวิร์ดที่ไม่ได้รับอนุญาต: '{sub}'")

    # Filter specific modules/short commands using word boundaries to avoid false positives (e.g. cos, sinh)
    for word in ("os", "sys", "io", "re", "sh"):
        if re.search(r"\b" + word + r"\b", clean):
            raise ValueError(f"ตรวจพบตัวระบุที่ไม่ได้รับอนุญาต: '{word}'")

    return normalize_math_notation(clean)


def _parse_input(expr_str: str) -> sp.Expr:
    clean_str = sanitize_math_input(expr_str)
    return parse_expr(clean_str, transformations=TRANSFORMATIONS, local_dict=LOCAL_MATH_DICT)


def original_domain(text, expr, var, point):
    """Recover real-domain restrictions erased by simplification."""
    if not any(t in text for t in ('/', 'log', 'ln', 'sqrt', '**', '^')):
        return True, True, True
    raw = parse_expr(sanitize_math_input(text), transformations=TRANSFORMATIONS,
                     local_dict=LOCAL_MATH_DICT, evaluate=False)
    if raw.has(sp.Piecewise):
        return True, True, True
    defined = left = right = True
    for node in sp.preorder_traversal(raw):
        # Leave constraints still present in the evaluated expression to the solver.
        if not (node.func == sp.log or node.is_Pow) or not node.has(var):
            continue
        if expr.has(node.doit()):
            continue
        if node.func == sp.log:
            arg, strict = node.args[0], True
        elif node.is_Pow:
            exponent = node.exp.doit() if node.exp.is_number else node.exp
            if exponent.is_negative and node.base.subs(var, point).is_zero:
                defined = False
            if not (exponent.is_Rational and exponent.q % 2 == 0):
                continue
            arg, strict = node.base, exponent.is_negative
        else:
            continue
        if arg.free_symbols - {var}:
            continue
        value = arg.subs(var, point).doit()
        if value.is_negative or (strict and value.is_zero):
            defined = False
        if value.is_negative:
            left = right = False
        elif value.is_zero:
            h = sp.Dummy('h', positive=True)
            for side in (-1, 1):
                lead = arg.subs(var, point + side*h).as_leading_term(h, cdir=1)
                if lead.is_negative or (strict and lead.is_zero):
                    if side < 0:
                        left = False
                    else:
                        right = False
    return defined, left, right


def limit_with_domain(text, expr, var, point):
    data = analyze_finite_limit(expr, var, point)
    defined, left, right = original_domain(text, expr, var, point)
    if not defined:
        data['defined_at_point'] = False
    if not left or not right:
        data['has_real_approach'] = left or right
        data['status'] = 'left_only' if left else 'right_only' if right else 'dne'
        if not left:
            data['left_limit'] = None
        if not right:
            data['right_limit'] = None
    if not (defined and left and right):
        data['restriction'] = 'ใช้รูปที่จัดแล้วเฉพาะในโดเมนของนิพจน์เดิม' + ('' if defined else ' ที่จุดนี้ฟังก์ชันเดิมไม่กำหนด')
    return data


def _get_variable(expr: sp.Expr, default: str = "x") -> sp.Symbol:
    """Auto-detect independent variable in expression:
    - If constant (e.g. 5), returns default (Symbol('x'))
    - If single symbol, returns that variable (e.g. Symbol('t'))
    - If multiple symbols, prefers default ('x') for backward compatibility
    - Prioritizes standard variables (x, t, y, u, z, theta, s, r, v, w) over parameters
    - Otherwise returns the first non-parameter variable alphabetically
    """
    free = expr.free_symbols
    if not free:
        return sp.Symbol(default)
    if len(free) == 1:
        return list(free)[0]

    names = {s.name: s for s in free}
    if default in names:
        return names[default]

    for pref in PREFERRED_INDEPENDENT_VARS:
        if pref in names:
            return names[pref]

    non_params = [s for s in free if s.name not in PARAM_CONSTANTS]
    if non_params:
        return sorted(non_params, key=lambda s: s.name)[0]

    sorted_syms = sorted(free, key=lambda s: s.name)
    return sorted_syms[0]


def detect_variable(expr_str: str, default: str = "x") -> str:
    """Detect independent variable name in expression string, e.g. '3t^2 + 2t' -> 't'."""
    try:
        clean_str, diff_var = _clean_calculus_input(expr_str)
        if diff_var:
            return diff_var
        expr = _parse_input(clean_str)
        return str(_get_variable(expr, default=default).name)
    except Exception:
        return default


def _simplify_trig_for_integration(expr: sp.Expr) -> sp.Expr:
    """Simplify trigonometric functions (tan, cot, sec, csc) to aid integration."""
    try:
        trig_rep = expr.replace(sp.tan, lambda a: sp.sin(a) / sp.cos(a))
        trig_rep = trig_rep.replace(sp.cot, lambda a: sp.cos(a) / sp.sin(a))
        trig_rep = trig_rep.replace(sp.sec, lambda a: 1 / sp.cos(a))
        trig_rep = trig_rep.replace(sp.csc, lambda a: 1 / sp.sin(a))
        simplified = sp.cancel(trig_rep)
        if simplified != expr:
            return simplified
    except Exception:
        pass
    try:
        ts = sp.trigsimp(expr)
        if ts != expr:
            return ts
    except Exception:
        pass
    return expr


def _integrate_via_exp_substitution(expr: sp.Expr, var: sp.Symbol) -> sp.Expr | None:
    """Integrate expressions that are rational in exp(var) by substituting z = exp(var).

    SymPy can return RootSum/complex-log forms for such integrands; z-substitution recovers the
    real elementary antiderivative (e.g. exp(x)/(1+exp(2*x)) -> atan(exp(x))).
    """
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
        antideriv_z = sp.integrate(sp.simplify(as_z / z), z)
        if antideriv_z.has(sp.Integral) or antideriv_z.has(sp.RootSum):
            return None
        candidate = antideriv_z.subs(z, sp.exp(var))
        if sp.simplify(sp.diff(candidate, var) - expr) == 0:
            return candidate
    except Exception:
        return None
    return None


def _diff_real(expr: sp.Expr, var: sp.Symbol) -> sp.Expr:
    """Differentiate with a real assumption when Abs is present to avoid complex re()/im() forms."""
    if expr.has(sp.Abs):
        var_real = sp.Symbol(var.name, real=True)
        return sp.diff(expr.subs(var, var_real), var_real).subs(var_real, var)
    return sp.diff(expr, var)


def _integrate_real_abs(expr: sp.Expr, var: sp.Symbol) -> sp.Expr | None:
    """Integrate real-valued expressions containing Abs on R."""
    if not expr.has(sp.Abs):
        return None
    if expr == sp.Abs(var):
        return var * sp.Abs(var) / sp.Integer(2)
    var_real = sp.Symbol(var.name, real=True)
    try:
        res_real = sp.integrate(expr.subs(var, var_real), var_real)
        if not res_real.has(sp.Integral):
            return res_real.subs(var_real, var)
    except Exception:
        return None
    return None


def _integrate_prefer_real(expr: sp.Expr, var: sp.Symbol) -> tuple[sp.Expr, sp.Expr]:
    """Integrate, retrying real Abs or exponential substitution when SymPy returns RootSum/unevaluated forms.

    Returns (antiderivative, expression actually integrated). A fallback is accepted only when its
    derivative recovers the original integrand exactly.
    """
    if expr == sp.Abs(var):
        return var * sp.Abs(var) / sp.Integer(2), expr
    result = sp.integrate(expr, var)
    if result.has(sp.Integral) and expr.has(sp.Abs):
        abs_candidate = _integrate_real_abs(expr, var)
        if abs_candidate is not None:
            return abs_candidate, expr
    if result.has(sp.RootSum) or result.has(sp.Integral):
        candidate = _integrate_via_exp_substitution(expr, var)
        if candidate is not None:
            return candidate, expr
    return result, expr


def _wrap_new_logs(expr: sp.Expr, source: sp.Expr | None) -> sp.Expr:
    r"""Wrap arguments of newly introduced logarithm terms in absolute values (real-domain form).

    Logarithm terms that already appear in the source integrand are preserved verbatim, and
    provably non-real arguments are left untouched.
    """
    if expr is None or expr.has(sp.RootSum):
        return expr
    orig_logs = source.atoms(sp.log) if source is not None else set()

    def _repl(node):
        arg = node.args[0]
        if arg.func is sp.Abs or node in orig_logs:
            return node
        if arg.is_real is False:
            return node
        return sp.log(sp.Abs(arg))

    try:
        return expr.replace(lambda node: isinstance(node, sp.log), _repl)
    except Exception:
        return expr


def _is_clean_substitution(expr: sp.Expr, u_cand: sp.Expr, du: sp.Expr, var: sp.Symbol) -> bool:
    """True when expr/du becomes a function of u alone (so u-substitution actually applies)."""
    try:
        if du == 0:
            return False
        ratio = sp.simplify(expr / du)
        if not ratio.has(var):
            return True
        u_tmp = sp.Symbol("_u_check")
        return not sp.simplify(ratio.subs(u_cand, u_tmp)).has(var)
    except Exception:
        return False


def integrate(expr_str: str, var: str | sp.Symbol | None = None) -> dict[str, Any]:
    try:
        clean_str, diff_var = _clean_calculus_input(expr_str)
        expr = _parse_input(clean_str)
        if var is None:
            if diff_var is not None:
                var_sym = sp.Symbol(diff_var)
            else:
                var_sym = _get_variable(expr)
        elif isinstance(var, str):
            var_sym = sp.Symbol(var)
        else:
            var_sym = var

        result, integration_expr = _integrate_prefer_real(expr, var_sym)
        result = _wrap_new_logs(result, expr)
        v_lat = _to_latex(var_sym)

        steps: list[str] = [
            f"กำหนดโจทย์ปริพันธ์ไม่จำกัดเขต: "
            f"หาปฏิยานุพันธ์ของฟังก์ชันเทียบกับตัวแปร ${v_lat}$:\n"
            f"\\int \\left({_to_latex(expr)}\\right) \\, d{v_lat}"
        ]

        if result.has(sp.Integral):
            simp_expr = _simplify_trig_for_integration(expr)
            if simp_expr != expr:
                res_simp = sp.integrate(simp_expr, var_sym)
                if not res_simp.has(sp.Integral):
                    steps.append(
                        f"จัดรูปฟังก์ชันตรีโกณมิติก่อนหาปริพันธ์: "
                        f"แปลงรูปฟังก์ชันเพื่อให้หาปฏิยานุพันธ์ได้:\n"
                        f"{_to_latex(expr)} = {_to_latex(simp_expr)}"
                    )
                    expr = simp_expr
                    result = _wrap_new_logs(res_simp, expr)

        if result.has(sp.Integral):
            steps.append(
                "ข้อจำกัดการหาปฏิยานุพันธ์: "
                "ฟังก์ชันนี้ไม่มีปฏิยานุพันธ์ในรูปฟังก์ชันมูลฐาน หรือระบบสัญลักษณ์ยังไม่สามารถหาคำตอบในรูปปิดได้"
            )
            return {
                "ok": False,
                "status": "non_elementary",
                "result": None,
                "latex": "",
                "steps": steps,
                "error": "ฟังก์ชันนี้ไม่มีปฏิยานุพันธ์ในรูปฟังก์ชันมูลฐาน หรือระบบสัญลักษณ์ยังไม่สามารถหาคำตอบในรูปปิดได้",
                "variable": str(var_sym.name),
            }

        if not expr.has(var_sym):
            steps.append(
                f"ดึงค่าคงที่ออกจากเครื่องหมายปริพันธ์: "
                f"ตามสมบัติ $\\int c \\, d{v_lat} = c \\int 1 \\, d{v_lat}$:\n"
                f"\\int {_to_latex(expr)} \\, d{v_lat} = {_to_latex(expr)} \\int 1 \\, d{v_lat}"
            )
            steps.append(
                f"คำนวณปริพันธ์ของ 1: "
                f"ปฏิยานุพันธ์ของ 1 เทียบกับ ${v_lat}$ คือ ${v_lat}$:\n"
                f"\\int 1 \\, d{v_lat} = {v_lat} + C"
            )
            steps.append(
                f"สรุปผลลัพธ์ปริพันธ์: "
                f"นำค่าคงที่คูณกลับและใส่ค่าคงที่ของการหาปริพันธ์ $C$:\n"
                f"\\int {_to_latex(expr)} \\, d{v_lat} = {_to_latex(result)} + C"
            )
            steps.append(
                f"ตรวจสอบความถูกต้องโดยการหาอนุพันธ์กลับ: "
                f"อนุพันธ์ของคำตอบต้องเท่ากับฟังก์ชันที่โจทย์กำหนด:\n"
                f"\\frac{{d}}{{d{v_lat}}}\\left[{_to_latex(result)} + C\\right] = {_to_latex(expr)}"
            )
        elif expr == var_sym:
            steps.append(
                f"ใช้กฎยกกำลัง: "
                f"สำหรับพจน์ยกกำลังหนึ่ง $n = 1$:\n"
                f"\\int {v_lat}^n \\, d{v_lat} = \\frac{{{v_lat}^{{n+1}}}}{{n+1}} + C \\quad (n \\neq -1)"
            )
            steps.append(
                f"แทนค่าเลขชี้กำลัง n = 1: "
                f"เพิ่มเลขชี้กำลังขึ้น 1 และหารด้วยเลขชี้กำลังใหม่:\n"
                f"\\int {v_lat} \\, d{v_lat} = \\frac{{{v_lat}^{{1+1}}}}{{1+1}} + C = \\frac{{{v_lat}^2}}{{2}} + C"
            )
            steps.append(
                f"ตรวจสอบความถูกต้องโดยการหาอนุพันธ์กลับ: "
                f"หาอนุพันธ์คำตอบกลับเพื่อยืนยันความถูกต้อง:\n"
                f"\\frac{{d}}{{d{v_lat}}}\\left[\\frac{{{v_lat}^2}}{{2}} + C\\right] = \\frac{{2{v_lat}}}{{2}} = {v_lat}"
            )
        elif isinstance(expr, sp.Pow) and expr.args[0] == var_sym and expr.args[1].is_number:
            n = expr.args[1]
            if n == -1:
                steps.append(
                    f"ใช้กฎปริพันธ์ฟังก์ชันส่วนกลับ: "
                    f"เมื่อ $n = -1$ สูตร $\\frac{{{v_lat}^{{n+1}}}}{{n+1}}$ ส่วนจะเป็นศูนย์ จึงใช้นิยามลอการิทึมธรรมชาติ:\n"
                    f"\\int \\frac{{1}}{{{v_lat}}} \\, d{v_lat} = \\ln|{v_lat}| + C \\quad ({v_lat} \\neq 0)"
                )
                steps.append(
                    f"ตรวจสอบความถูกต้องโดยการหาอนุพันธ์กลับ: "
                    f"อนุพันธ์ของ $\\ln|{v_lat}|$ คือ $\\frac{{1}}{{{v_lat}}}$:\n"
                    f"\\frac{{d}}{{d{v_lat}}}[\\ln|{v_lat}| + C] = \\frac{{1}}{{{v_lat}}}"
                )
            else:
                steps.append(
                    f"ใช้กฎยกกำลัง: "
                    f"สูตรการหาปริพันธ์ฟังก์ชันพหุนามและเลขยกกำลัง:\n"
                    f"\\int {v_lat}^n \\, d{v_lat} = \\frac{{{v_lat}^{{n+1}}}}{{n+1}} + C \\quad (n \\neq -1)"
                )
                steps.append(
                    f"แทนค่าเลขชี้กำลัง $n = {_to_latex(n)}$: "
                    f"คำนวณเลขชี้กำลังใหม่ $n + 1 = {_to_latex(n+1)}$:\n"
                    f"\\int {v_lat}^{{{_to_latex(n)}}} \\, d{v_lat} = \\frac{{{v_lat}^{{{_to_latex(n+1)}}}}}{{{_to_latex(n+1)}}} + C"
                )
                steps.append(
                    f"จัดรูปผลสำเร็จและใส่ค่าคงที่ C: "
                    f"สมการปริพันธ์ในรูปชัดแจ้ง:\n"
                    f"\\int {v_lat}^{{{_to_latex(n)}}} \\, d{v_lat} = {_to_latex(result)} + C"
                )
                steps.append(
                    f"ตรวจสอบความถูกต้องโดยการหาอนุพันธ์กลับ:\n"
                    f"\\frac{{d}}{{d{v_lat}}}\\left[{_to_latex(result)} + C\\right] = {_to_latex(expr)}"
                )
        elif isinstance(expr, sp.Add):
            terms = expr.as_ordered_terms()
            terms_integrals = " + ".join(f"\\int \\left({_to_latex(term)}\\right) \\, d{v_lat}" for term in terms)
            steps.append(
                f"ใช้สมบัติเชิงเส้นของการหาปริพันธ์: "
                f"แยกหาปริพันธ์ทีละพจน์โดยคงเครื่องหมายเดิม:\n"
                f"\\int \\left({_to_latex(expr)}\\right) \\, d{v_lat} = {terms_integrals}"
            )
            sub_results = []
            for term in terms:
                sub_res, _ = _integrate_prefer_real(term, var_sym)
                sub_res = _wrap_new_logs(sub_res, term)
                sub_results.append(f"\\int \\left({_to_latex(term)}\\right) \\, d{v_lat} = {_to_latex(sub_res)}")
            steps.append(
                f"หาปริพันธ์ทีละพจน์: "
                f"หาปฏิยานุพันธ์ของแต่ละส่วนประกอบย่อย:\n"
                + "\n".join(sub_results)
            )
            steps.append(
                f"รวมผลลัพธ์ทุกพจน์และบวกค่าคงที่ C: "
                f"รวมผลการหาปริพันธ์ทั้งหมดเข้าด้วยกัน:\n"
                f"\\int \\left({_to_latex(expr)}\\right) \\, d{v_lat} = {_to_latex(result)} + C"
            )
            steps.append(
                f"ตรวจสอบความถูกต้องโดยการหาอนุพันธ์กลับ: "
                f"หาอนุพันธ์ของผลรวมกลับคืน:\n"
                f"\\frac{{d}}{{d{v_lat}}}\\left[{_to_latex(result)} + C\\right] = {_to_latex(expr)}"
            )
        elif isinstance(expr, sp.sin) and expr.args[0] == var_sym:
            steps.append(
                f"ใช้สูตรปริพันธ์ฟังก์ชันไซน์: "
                f"เนื่องจาก $\\frac{{d}}{{d{v_lat}}}[\\cos({v_lat})] = -\\sin({v_lat})$:\n"
                f"\\int \\sin({v_lat}) \\, d{v_lat} = -\\cos({v_lat}) + C"
            )
            steps.append(
                f"ตรวจสอบความถูกต้องโดยการหาอนุพันธ์กลับ: "
                f"\\frac{{d}}{{d{v_lat}}}[-\\cos({v_lat}) + C] = -(-\\sin({v_lat})) = \\sin({v_lat})"
            )
        elif isinstance(expr, sp.cos) and expr.args[0] == var_sym:
            steps.append(
                f"ใช้สูตรปริพันธ์ฟังก์ชันโคไซน์: "
                f"เนื่องจาก $\\frac{{d}}{{d{v_lat}}}[\\sin({v_lat})] = \\cos({v_lat})$:\n"
                f"\\int \\cos({v_lat}) \\, d{v_lat} = \\sin({v_lat}) + C"
            )
            steps.append(
                f"ตรวจสอบความถูกต้องโดยการหาอนุพันธ์กลับ: "
                f"\\frac{{d}}{{d{v_lat}}}[\\sin({v_lat}) + C] = \\cos({v_lat})"
            )
        elif isinstance(expr, sp.exp) and expr.args[0] == var_sym:
            steps.append(
                f"ใช้สูตรปริพันธ์ฟังก์ชันเอกซ์โพเนนเชียลธรรมชาติ: "
                f"ฟังก์ชัน $e^{{{v_lat}}}$ มีอัตราการเปลี่ยนแปลงเท่ากับตัวเองเสมอ:\n"
                f"\\int e^{{{v_lat}}} \\, d{v_lat} = e^{{{v_lat}}} + C"
            )
            steps.append(
                f"ตรวจสอบความถูกต้องโดยการหาอนุพันธ์กลับ: "
                f"\\frac{{d}}{{d{v_lat}}}[e^{{{v_lat}}} + C] = e^{{{v_lat}}}"
            )
        elif expr == 1 / var_sym:
            steps.append(
                f"ใช้กฎปริพันธ์ฟังก์ชันส่วนกลับ: "
                f"\\int \\frac{{1}}{{{v_lat}}} \\, d{v_lat} = \\ln|{v_lat}| + C \\quad ({v_lat} \\neq 0)"
            )
            steps.append(
                f"ตรวจสอบความถูกต้องโดยการหาอนุพันธ์กลับ: "
                f"\\frac{{d}}{{d{v_lat}}}[\\ln|{v_lat}| + C] = \\frac{{1}}{{{v_lat}}}"
            )
        elif expr == sp.Abs(var_sym):
            steps.append(
                f"แยกพิจารณานิยามค่าสัมบูรณ์บนจำนวนจริง: "
                f"เมื่อ ${v_lat} \\ge 0$ จะได้ $|{v_lat}| = {v_lat}$ มีปฏิยานุพันธ์ $\\frac{{{v_lat}^2}}{{2}}$ "
                f"และเมื่อ ${v_lat} < 0$ จะได้ $|{v_lat}| = -{v_lat}$ มีปฏิยานุพันธ์ $-\\frac{{{v_lat}^2}}{{2}}$"
            )
            steps.append(
                f"รวมคำตอบในรูปปิดเดียว: "
                f"ทั้งสองกรณีรวมเขียนเป็นนิพจน์เดียวได้ว่า:\n"
                f"\\int |{v_lat}| \\, d{v_lat} = \\frac{{{v_lat}|{v_lat}|}}{{2}} + C"
            )
            steps.append(
                f"ตรวจสอบความถูกต้องโดยการหาอนุพันธ์กลับ: "
                f"\\frac{{d}}{{d{v_lat}}}\\left[\\frac{{{v_lat}|{v_lat}|}}{{2}} + C\\right] = |{v_lat}|"
            )
        else:
            u_cand = None
            for node in integration_expr.atoms(sp.Pow):
                if node.base != var_sym and node.base.has(var_sym) and not node.base.is_number:
                    u_cand = node.base
                    break
            if u_cand is None:
                for node in integration_expr.atoms(sp.exp):
                    if node.args[0] != var_sym and node.args[0].has(var_sym):
                        u_cand = node.args[0]
                        break

            du = sp.diff(u_cand, var_sym) if u_cand is not None else None
            if u_cand is not None and _is_clean_substitution(integration_expr, u_cand, du, var_sym):
                sub_var_name = "w" if var_sym.name == "u" else "u"
                steps.append(
                    f"การเปลี่ยนตัวแปร ${sub_var_name}$: "
                    f"กำหนดฟังก์ชันก้อนใน:\n"
                    f"{sub_var_name} = {_to_latex(u_cand)}"
                )
                steps.append(
                    f"หาผลต่างสืบเนื่อง $d{sub_var_name}$:\n"
                    f"\\frac{{d{sub_var_name}}}{{d{v_lat}}} = {_to_latex(du)} \\implies d{sub_var_name} = {_to_latex(du)} \\, d{v_lat}"
                )
                steps.append(
                    f"คำนวณปริพันธ์และแทนค่ากลับ: "
                    f"แทนค่า ${sub_var_name}$ กลับคืน:\n"
                    f"\\int \\left({_to_latex(expr)}\\right) \\, d{v_lat} = {_to_latex(result)} + C"
                )
                steps.append(
                    f"ตรวจสอบความถูกต้องโดยการหาอนุพันธ์กลับ:\n"
                    f"\\frac{{d}}{{d{v_lat}}}\\left[{_to_latex(result)} + C\\right] = {_to_latex(expr)}"
                )
            else:
                steps.append(
                    f"คำนวณปริพันธ์:\n"
                    f"\\int \\left({_to_latex(expr)}\\right) \\, d{v_lat} = {_to_latex(result)} + C"
                )
                steps.append(
                    f"ตรวจสอบความถูกต้องโดยการหาอนุพันธ์กลับ:\n"
                    f"\\frac{{d}}{{d{v_lat}}}\\left[{_to_latex(result)} + C\\right] = {_to_latex(expr)}"
                )

        latex_str = f"\\int \\left({_to_latex(expr)}\\right) \\, d{v_lat} = {_to_latex(result)} + C"
        return {
            "ok": True,
            "result": result,
            "integrand_latex": _to_latex(expr),
            "result_latex": _to_latex(result),
            "latex": latex_str,
            "steps": steps,
            "error": None,
            "variable": str(var_sym.name),
        }
    except Exception:
        return {
            "ok": False,
            "result": None,
            "latex": "",
            "steps": [],
            "error": "ไม่สามารถอ่านนิพจน์ได้ กรุณาตรวจสอบรูปแบบ เช่น x**2, sin(x), (x**2-4)/(x-2)",
            "variable": "x",
        }


def differentiate(expr_str: str, var: str | sp.Symbol | None = None) -> dict[str, Any]:
    try:
        clean_str, diff_var = _clean_calculus_input(expr_str)
        expr = _parse_input(clean_str)
        if var is None:
            if diff_var is not None:
                var_sym = sp.Symbol(diff_var)
            else:
                var_sym = _get_variable(expr)
        elif isinstance(var, str):
            var_sym = sp.Symbol(var)
        else:
            var_sym = var

        result = _diff_real(expr, var_sym)
        v_lat = _to_latex(var_sym)

        steps: list[str] = [
            f"กำหนดฟังก์ชันที่ต้องการหาอนุพันธ์: "
            f"คำนวณอัตราการเปลี่ยนแปลงของฟังก์ชันเทียบกับตัวแปร ${v_lat}$:\n"
            f"f({v_lat}) = {_to_latex(expr)}"
        ]

        if not expr.has(var_sym):
            steps.append(
                f"ใช้กฎอนุพันธ์ของค่าคงที่: "
                f"ค่าคงที่ไม่ขึ้นกับตัวแปร ${v_lat}$ จึงไม่มีการเปลี่ยนแปลง:\n"
                f"\\frac{{d}}{{d{v_lat}}}[c] = 0 \\implies \\frac{{d}}{{d{v_lat}}}\\left[{_to_latex(expr)}\\right] = 0"
            )
            steps.append(
                f"ความหมายทางเรขาคณิต: "
                f"กราฟของฟังก์ชันคงที่เป็นเส้นตรงแนวนอนขนานแกน ${v_lat}$ จึงมีความชัน $m = 0$ ทุกจุด"
            )
        elif expr == var_sym:
            steps.append(
                f"ใช้กฎอนุพันธ์ของตัวแปรอิสระ: "
                f"อัตราการเปลี่ยนแปลงของตัวแปรเทียบกับตัวเองมีค่าเท่ากับ 1 เสมอ:\n"
                f"\\frac{{d}}{{d{v_lat}}}[{v_lat}] = 1"
            )
            steps.append(
                f"ความหมายทางเรขาคณิต: "
                f"กราฟเป็นเส้นตรง $y = {v_lat}$ มีความชัน $m = 1$ คงที่สม่ำเสมอ"
            )
        elif isinstance(expr, sp.Pow) and expr.args[0] == var_sym and expr.args[1].is_number:
            n = expr.args[1]
            steps.append(
                f"ใช้กฎยกกำลัง: "
                f"นำเลขชี้กำลังมาคูณข้างหน้าแล้วลดเลขชี้กำลังลง 1:\n"
                f"\\frac{{d}}{{d{v_lat}}}[{v_lat}^n] = n {v_lat}^{{n-1}}"
            )
            steps.append(
                f"แทนค่าเลขชี้กำลัง $n = {_to_latex(n)}$: "
                f"คำนวณ $n - 1 = {_to_latex(n-1)}$:\n"
                f"\\frac{{d}}{{d{v_lat}}}\\left[{_to_latex(expr)}\\right] = {_to_latex(n)} {v_lat}^{{{_to_latex(n-1)}}} = {_to_latex(result)}"
            )
            steps.append(
                f"ความหมายทางเรขาคณิต: "
                f"ความชันของเส้นสัมผัสที่จุดใดๆ บนกราฟคือ $m = {_to_latex(result)}$"
            )
        elif isinstance(expr, sp.Add):
            terms = expr.as_ordered_terms()
            diff_terms_str = " + ".join(f"\\frac{{d}}{{d{v_lat}}}\\left[{_to_latex(term)}\\right]" for term in terms)
            steps.append(
                f"ใช้กฎผลบวกและผลต่างของอนุพันธ์: "
                f"สามารถแยกหาอนุพันธ์ของแต่ละพจน์ได้:\n"
                f"\\frac{{d}}{{d{v_lat}}}\\left[{_to_latex(expr)}\\right] = {diff_terms_str}"
            )
            sub_results = []
            for term in terms:
                sub_res = _diff_real(term, var_sym)
                sub_results.append(f"\\frac{{d}}{{d{v_lat}}}\\left[{_to_latex(term)}\\right] = {_to_latex(sub_res)}")
            steps.append(
                f"หาอนุพันธ์ของแต่ละพจน์: "
                f"คำนวณอนุพันธ์ย่อยทีละส่วนประกอบ:\n"
                + "\n".join(sub_results)
            )
            steps.append(
                f"รวมผลลัพธ์ทุกพจน์: "
                f"นำผลอนุพันธ์ของแต่ละพจน์มารวมกัน:\n"
                f"\\frac{{d}}{{d{v_lat}}}\\left[{_to_latex(expr)}\\right] = {_to_latex(result)}"
            )
        numer, denom = expr.as_numer_denom()
        if denom != 1 and denom.has(var_sym) and numer.has(var_sym):
            du = _diff_real(numer, var_sym)
            dv = _diff_real(denom, var_sym)
            u_lat = _to_latex(numer)
            denom_lat = _to_latex(denom)
            du_lat = _to_latex(du)
            dv_lat = _to_latex(dv)
            expr_lat = _to_latex(expr)
            res_lat = _to_latex(result)
            steps.append(
                f"ใช้กฎผลหารของอนุพันธ์: "
                f"สูตรอนุพันธ์ของฟังก์ชันเศษส่วน:\n"
                f"\\frac{{d}}{{d{v_lat}}}\\left[\\frac{{u}}{{v}}\\right] = \\frac{{v \\frac{{du}}{{d{v_lat}}} - u \\frac{{dv}}{{d{v_lat}}}}}{{v^2}}"
            )
            steps.append(
                f"กำหนดตัวเศษ u และตัวส่วน v พร้อมหาอนุพันธ์: "
                f"ตัวเศษ $u = {u_lat} \\implies \\frac{{du}}{{d{v_lat}}} = {du_lat}$\n"
                f"ตัวส่วน $v = {denom_lat} \\implies \\frac{{dv}}{{d{v_lat}}} = {dv_lat}$"
            )
            steps.append(
                f"แทนค่าลงในสูตรผลหาร: "
                f"\\frac{{d}}{{d{v_lat}}}\\left[{expr_lat}\\right] = \\frac{{({denom_lat})({du_lat}) - ({u_lat})({dv_lat})}}{{({denom_lat})^2}}"
            )
            steps.append(
                f"จัดรูปผลสำเร็จ: "
                f"กระจายพจน์ตัวเศษและรวมพจน์ที่คล้ายกัน:\n"
                f"\\frac{{d}}{{d{v_lat}}}\\left[{expr_lat}\\right] = {res_lat}"
            )
        elif expr.func in (sp.sin, sp.cos, sp.tan, sp.exp, sp.log, sp.asin, sp.atan, sp.acos) and expr.args[0] != var_sym and expr.args[0].has(var_sym):
            g = expr.args[0]
            du = _diff_real(g, var_sym)
            u_sym = sp.Symbol("u")
            outer_f = expr.func(u_sym)
            df_du = sp.diff(outer_f, u_sym).subs(u_sym, g)
            g_lat = _to_latex(g)
            du_lat = _to_latex(du)
            df_du_lat = _to_latex(df_du)
            expr_lat = _to_latex(expr)
            res_lat = _to_latex(result)
            steps.append(
                f"ใช้กฎลูกโซ่: "
                f"สำหรับฟังก์ชันประกอบ $f(g({v_lat}))$:\n"
                f"\\frac{{d}}{{d{v_lat}}}[f(g({v_lat}))] = f'(g({v_lat})) \\cdot g'({v_lat})"
            )
            steps.append(
                f"กำหนดฟังก์ชันก้อนใน: "
                f"u = g({v_lat}) = {g_lat} \\implies \\frac{{du}}{{d{v_lat}}} = {du_lat}"
            )
            steps.append(
                f"หาอนุพันธ์ของฟังก์ชันภายนอก: "
                f"\\frac{{df}}{{du}} = {_to_latex(sp.diff(outer_f, u_sym))} \\implies f'(g({v_lat})) = {df_du_lat}"
            )
            steps.append(
                f"คูณตามกฎลูกโซ่และจัดรูป: "
                f"\\frac{{d}}{{d{v_lat}}}\\left[{expr_lat}\\right] = f'(g({v_lat})) \\cdot \\frac{{du}}{{d{v_lat}}} = \\left({df_du_lat}\\right) \\cdot \\left({du_lat}\\right) = {res_lat}"
            )
        elif isinstance(expr, sp.Pow) and expr.args[0] != var_sym and expr.args[0].has(var_sym) and expr.args[1].is_number:
            g = expr.args[0]
            n = expr.args[1]
            du = _diff_real(g, var_sym)
            g_lat = _to_latex(g)
            n_lat = _to_latex(n)
            nm1_lat = _to_latex(n - 1)
            du_lat = _to_latex(du)
            expr_lat = _to_latex(expr)
            res_lat = _to_latex(result)
            steps.append(
                f"ใช้กฎลูกโซ่ร่วมกับกฎยกกำลัง: "
                f"\\frac{{d}}{{d{v_lat}}}[u^n] = n u^{{n-1}} \\frac{{du}}{{d{v_lat}}}"
            )
            steps.append(
                f"กำหนดฟังก์ชันก้อนใน: "
                f"u = {g_lat} \\implies \\frac{{du}}{{d{v_lat}}} = {du_lat} \\quad (n = {n_lat})"
            )
            steps.append(
                f"แทนค่าและคูณอนุพันธ์ก้อนใน: "
                f"\\frac{{d}}{{d{v_lat}}}\\left[{expr_lat}\\right] = {n_lat} ({g_lat})^{{{nm1_lat}}} \\cdot \\left({du_lat}\\right) = {res_lat}"
            )
        elif isinstance(expr, sp.Mul):
            var_factors = [f for f in expr.args if f.has(var_sym)]
            if len(var_factors) == 2:
                u, v = var_factors[0], var_factors[1]
                steps.append(
                    f"ใช้กฎผลคูณของอนุพันธ์: "
                    f"\\frac{{d}}{{d{v_lat}}}[u \\cdot v] = u \\frac{{dv}}{{d{v_lat}}} + v \\frac{{du}}{{d{v_lat}}}"
                )
                steps.append(
                    f"กำหนดฟังก์ชันย่อย: "
                    f"u = {_to_latex(u)} \\implies \\frac{{du}}{{d{v_lat}}} = {_to_latex(_diff_real(u, var_sym))}\n"
                    f"v = {_to_latex(v)} \\implies \\frac{{dv}}{{d{v_lat}}} = {_to_latex(_diff_real(v, var_sym))}"
                )
                steps.append(
                    f"แทนค่าในสูตรผลคูณและจัดรูป: "
                    f"\\frac{{d}}{{d{v_lat}}}\\left[{_to_latex(expr)}\\right] = {_to_latex(result)}"
                )
            else:
                steps.append(
                    f"คำนวณอนุพันธ์: "
                    f"\\frac{{d}}{{d{v_lat}}}\\left[{_to_latex(expr)}\\right] = {_to_latex(result)}"
                )
        elif isinstance(expr, sp.sin) and expr.args[0] == var_sym:
            steps.append(
                f"ใช้สูตรอนุพันธ์ของฟังก์ชันไซน์: "
                f"\\frac{{d}}{{d{v_lat}}}[\\sin({v_lat})] = \\cos({v_lat})"
            )
        elif isinstance(expr, sp.cos) and expr.args[0] == var_sym:
            steps.append(
                f"ใช้สูตรอนุพันธ์ของฟังก์ชันโคไซน์: "
                f"\\frac{{d}}{{d{v_lat}}}[\\cos({v_lat})] = -\\sin({v_lat})"
            )
        elif isinstance(expr, sp.tan) and expr.args[0] == var_sym:
            steps.append(
                f"ใช้สูตรอนุพันธ์ของฟังก์ชันแทนเจนต์: "
                f"\\frac{{d}}{{d{v_lat}}}[\\tan({v_lat})] = \\sec^2({v_lat})"
            )
        elif isinstance(expr, sp.exp) and expr.args[0] == var_sym:
            steps.append(
                f"ใช้สูตรอนุพันธ์ของฟังก์ชันเอกซ์โพเนนเชียล: "
                f"\\frac{{d}}{{d{v_lat}}}[e^{{{v_lat}}}] = e^{{{v_lat}}}"
            )
        elif isinstance(expr, sp.log) and expr.args[0] == var_sym:
            steps.append(
                f"ใช้สูตรอนุพันธ์ของฟังก์ชันลอการิทึมธรรมชาติ: "
                f"\\frac{{d}}{{d{v_lat}}}[\\ln({v_lat})] = \\frac{{1}}{{{v_lat}}} \\quad ({v_lat} > 0)"
            )
        elif expr == sp.Abs(var_sym):
            steps.append(
                f"ใช้สูตรอนุพันธ์ของฟังก์ชันค่าสัมบูรณ์บนจำนวนจริง: "
                f"เมื่อ ${v_lat} > 0$ ได้ความชัน $+1$ และเมื่อ ${v_lat} < 0$ ได้ความชัน $-1$ (ไม่มีอนุพันธ์ที่ ${v_lat} = 0$ เพราะเป็นจุดหักมุม):\n"
                f"\\frac{{d}}{{d{v_lat}}}[|{v_lat}|] = \\operatorname{{sign}}({v_lat}) \\quad ({v_lat} \\neq 0)"
            )
        elif isinstance(expr, sp.Abs) and expr.args[0].has(var_sym):
            g = expr.args[0]
            du = _diff_real(g, var_sym)
            steps.append(
                f"ใช้กฎลูกโซ่สำหรับฟังก์ชันค่าสัมบูรณ์บนจำนวนจริง: "
                f"กำหนด $u = {_to_latex(g)}$ จะได้ $\\frac{{d}}{{d{v_lat}}}[|u|] = \\operatorname{{sign}}(u) \\cdot \\frac{{du}}{{d{v_lat}}}$ เมื่อ $u \\neq 0$:\n"
                f"\\frac{{d}}{{d{v_lat}}}\\left[{_to_latex(expr)}\\right] = \\operatorname{{sign}}\\left({_to_latex(g)}\\right) \\cdot \\left({_to_latex(du)}\\right) = {_to_latex(result)}"
            )
        else:
            steps.append(
                f"คำนวณอนุพันธ์เชิงสัญลักษณ์: "
                f"\\frac{{d}}{{d{v_lat}}}\\left[{_to_latex(expr)}\\right] = {_to_latex(result)}"
            )

        latex_str = f"\\frac{{d}}{{d{v_lat}}}\\left[{_to_latex(expr)}\\right] = {_to_latex(result)}"
        return {
            "ok": True,
            "result": result,
            "latex": latex_str,
            "steps": steps,
            "error": None,
            "variable": str(var_sym.name),
        }
    except Exception:
        return {
            "ok": False,
            "result": None,
            "latex": "",
            "steps": [],
            "error": "ไม่สามารถอ่านนิพจน์ได้ กรุณาตรวจสอบรูปแบบ เช่น x**2, sin(x), (x**2-4)/(x-2)",
            "variable": "x",
        }


def _format_point_str(pt: float | int | sp.Expr) -> str:
    return _to_latex(pt) if isinstance(pt, sp.Expr) else f"{pt:g}"


def _format_samples(pt: float | int) -> tuple[str, str]:
    f_pt = float(pt)
    if abs(f_pt - round(f_pt)) < 1e-6:
        a_int = int(round(f_pt))
        s_left = f"{a_int - 0.1:g}, {a_int - 0.01:g}, {a_int - 0.001:g}"
        s_right = f"{a_int + 0.1:g}, {a_int + 0.01:g}, {a_int + 0.001:g}"
    else:
        s_left = f"{f_pt - 0.1:g}, {f_pt - 0.01:g}, {f_pt - 0.001:g}"
        s_right = f"{f_pt + 0.1:g}, {f_pt + 0.01:g}, {f_pt + 0.001:g}"
    return s_left, s_right


def compute_limit(expr_str: str, point: float | int | sp.Expr = 0, var: str | sp.Symbol | None = None) -> dict[str, Any]:
    try:
        clean_str, diff_var = _clean_calculus_input(expr_str)
        expr = _parse_input(clean_str)
        if var is None:
            if diff_var is not None:
                var_sym = sp.Symbol(diff_var)
            else:
                var_sym = _get_variable(expr)
        elif isinstance(var, str):
            var_sym = sp.Symbol(var)
        else:
            var_sym = var

        try:
            a_sp = to_sympy_point(point)
            analysis = limit_with_domain(clean_str, expr, var_sym, a_sp)
            left = analysis["left_limit"]
            right = analysis["right_limit"]
            status = analysis["status"]
            has_real_approach = analysis["has_real_approach"]
        except Exception:
            a_sp = None
            analysis = {}
            left, right = None, None
            status = "unsupported"
            has_real_approach = True

        pt_str = _format_point_str(point)
        s_left_ex, s_right_ex = _format_samples(point)
        v_lat = _to_latex(var_sym)

        steps = [
            f"กำหนดโจทย์ลิมิตที่ต้องการหา: ศึกษาพฤติกรรมของค่าฟังก์ชันเมื่อตัวแปร ${v_lat}$ ขยับเข้าใกล้จุด ${v_lat} = {pt_str}$ (โดยที่ ${v_lat} \\neq {pt_str}$)\n\\lim_{{{v_lat} \\to {pt_str}}} \\left({_to_latex(expr)}\\right)"
        ]

        if analysis.get("restriction"):
            steps.append(analysis["restriction"])
        if status == "right_only":
            result = float(right) if (getattr(right, "is_finite", False) and getattr(right, "is_real", False)) else None
            res_latex = _to_latex(right)
            pt_dir = f"\\left({pt_str}\\right)^+" if "frac" in pt_str else f"{pt_str}^+"
            latex_str = f"\\lim_{{{v_lat} \\to {pt_dir}}} \\left({_to_latex(expr)}\\right) = {res_latex}"
            steps.append(
                f"ข้อสังเกตโดเมน: ฟังก์ชันไม่นิยามบนจำนวนจริงทางซ้ายของจุด ${v_lat} = {pt_str}$ จึงพิจารณาเฉพาะลิมิตทางขวา"
            )
            steps.append(
                f"พิจารณาลิมิตทางขวา: {v_lat} เข้าใกล้ {pt_str} จากฝั่งขวา (${v_lat} > {pt_str}$ เช่น ${v_lat} = {s_right_ex} \\dots$)\n\\lim_{{{v_lat} \\to {pt_dir}}} \\left({_to_latex(expr)}\\right) = {res_latex}"
            )
        elif status == "left_only":
            result = float(left) if (getattr(left, "is_finite", False) and getattr(left, "is_real", False)) else None
            res_latex = _to_latex(left)
            pt_dir = f"\\left({pt_str}\\right)^-" if "frac" in pt_str else f"{pt_str}^-"
            latex_str = f"\\lim_{{{v_lat} \\to {pt_dir}}} \\left({_to_latex(expr)}\\right) = {res_latex}"
            steps.append(
                f"ข้อสังเกตโดเมน: ฟังก์ชันไม่นิยามบนจำนวนจริงทางขวาของจุด ${v_lat} = {pt_str}$ จึงพิจารณาเฉพาะลิมิตทางซ้าย"
            )
            steps.append(
                f"พิจารณาลิมิตทางซ้าย: {v_lat} เข้าใกล้ {pt_str} จากฝั่งซ้าย (${v_lat} < {pt_str}$ เช่น ${v_lat} = {s_left_ex} \\dots$)\n\\lim_{{{v_lat} \\to {pt_dir}}} \\left({_to_latex(expr)}\\right) = {res_latex}"
            )
        elif status == "dne" and not has_real_approach:
            result = None
            latex_str = f"\\lim_{{{v_lat} \\to {pt_str}}} \\left({_to_latex(expr)}\\right) \\quad \\text{{(ไม่มีจุดในโดเมนจริงให้เข้าใกล้)}}"
            if analysis.get("defined_at_point"):
                steps.append(
                    f"ข้อสังเกตโดเมน: ฟังก์ชันนิยามบนระบบจำนวนจริงเฉพาะที่จุด ${v_lat} = {pt_str}$ เท่านั้น "
                    f"แต่ไม่นิยามในย่านใกล้เคียงรอบจุดนี้ จึงไม่มีจุดอื่นในโดเมนจริงให้เข้าใกล้"
                )
            else:
                steps.append(
                    f"ข้อสังเกตโดเมน: ฟังก์ชันไม่นิยามบนระบบจำนวนจริงทั้งที่จุด ${v_lat} = {pt_str}$ "
                    f"และในย่านใกล้เคียงรอบจุดนี้ จึงไม่มีจุดในโดเมนจริงให้เข้าใกล้"
                )
            steps.append(
                f"สรุป: ลิมิต ณ จุดนี้ไม่นิยาม\n\\lim_{{{v_lat} \\to {pt_str}}} \\left({_to_latex(expr)}\\right) \\quad \\text{{(ไม่มีจุดในโดเมนจริงให้เข้าใกล้)}}"
            )
        elif status == "finite":
            result = left
            res_latex = _to_latex(result)
            latex_str = f"\\lim_{{{v_lat} \\to {pt_str}}} \\left({_to_latex(expr)}\\right) = {res_latex}"

            try:
                direct_val = real_odd_root_branch(expr).subs(var_sym, a_sp)
                if analysis.get("defined_at_point") and direct_val.is_number and direct_val.is_finite and (direct_val - result).is_zero is True:
                    steps.append(
                        f"ทดสอบการแทนค่าโดยตรง: ฟังก์ชันต่อเนื่องที่จุดนี้ สามารถแทนค่าได้ทันที\nf({pt_str}) = {_to_latex(direct_val)}"
                    )
                else:
                    steps.append(
                        f"พิจารณาลิมิตทางซ้าย: สัญลักษณ์ ${v_lat} \\to {pt_str}^-$ หมายถึงให้ค่า ${v_lat}$ ค่อย ๆ ขยับเข้าใกล้ {pt_str} จากฝั่งซ้ายของเส้นจำนวน (ค่าน้อยกว่า {pt_str} เสมอ หรือ ${v_lat} < {pt_str}$ เช่น ${v_lat} = {s_left_ex} \\dots$)\nเมื่อ ${v_lat}$ วิ่งเฉียดเข้าหา {pt_str} ทางซ้าย ค่าของฟังก์ชันมีแนวโน้มลู่เข้าหา ${_to_latex(left)}$\n\\lim_{{{v_lat} \\to {pt_str}^-}} \\left({_to_latex(expr)}\\right) = {_to_latex(left)}"
                    )
                    steps.append(
                        f"พิจารณาลิมิตทางขวา: สัญลักษณ์ ${v_lat} \\to {pt_str}^+$ หมายถึงให้ค่า ${v_lat}$ ค่อย ๆ ขยับเข้าใกล้ {pt_str} จากฝั่งขวาบนเส้นจำนวน (ค่ามากกว่า {pt_str} เสมอ หรือ ${v_lat} > {pt_str}$ เช่น ${v_lat} = {s_right_ex} \\dots$)\nเมื่อ ${v_lat}$ วิ่งเฉียดเข้าหา {pt_str} ทางขวา ค่าของฟังก์ชันมีแนวโน้มลู่เข้าหา ${_to_latex(right)}$\n\\lim_{{{v_lat} \\to {pt_str}^+}} \\left({_to_latex(expr)}\\right) = {_to_latex(right)}"
                    )
            except Exception:
                steps.append(
                    f"พิจารณาลิมิตทางซ้าย: สัญลักษณ์ ${v_lat} \\to {pt_str}^-$ หมายถึงให้ค่า ${v_lat}$ ค่อย ๆ ขยับเข้าใกล้ {pt_str} จากฝั่งซ้ายของเส้นจำนวน (ค่าน้อยกว่า {pt_str} เสมอ หรือ ${v_lat} < {pt_str}$ เช่น ${v_lat} = {s_left_ex} \\dots$)\n\\lim_{{{v_lat} \\to {pt_str}^-}} \\left({_to_latex(expr)}\\right) = {_to_latex(left)}"
                )
                steps.append(
                    f"พิจารณาลิมิตทางขวา: สัญลักษณ์ ${v_lat} \\to {pt_str}^+$ หมายถึงให้ค่า ${v_lat}$ ค่อย ๆ ขยับเข้าใกล้ {pt_str} จากฝั่งขวาบนเส้นจำนวน (ค่ามากกว่า {pt_str} เสมอ หรือ ${v_lat} > {pt_str}$ เช่น ${v_lat} = {s_right_ex} \\dots$)\n\\lim_{{{v_lat} \\to {pt_str}^+}} \\left({_to_latex(expr)}\\right) = {_to_latex(right)}"
                )

            steps.append(
                f"สรุปค่าลิมิตสองด้าน: กฎพื้นฐานคือ ลิมิตสองด้านจะมีค่าได้ก็ต่อเมื่อ ลิมิตซ้ายและขวาต้องมุ่งสู่จำนวนจริงเดียวกัน\nเนื่องจากเส้นกราฟจากทั้งสองฝั่งวิ่งมาบรรจบกันที่ระดับความสูงเดียวกัน (${res_latex}$)\n\\lim_{{{v_lat} \\to {pt_str}^-}} f({v_lat}) = \\lim_{{{v_lat} \\to {pt_str}^+}} f({v_lat}) = {res_latex} \\implies \\lim_{{{v_lat} \\to {pt_str}}} \\left({_to_latex(expr)}\\right) = {res_latex}"
            )

        elif status == "infinite":
            result = left
            res_latex = _to_latex(result)
            latex_str = f"\\lim_{{{v_lat} \\to {pt_str}}} \\left({_to_latex(expr)}\\right) = {res_latex}"
            steps.append(
                f"พิจารณาลิมิตทางซ้าย: สัญลักษณ์ ${v_lat} \\to {pt_str}^-$ หมายถึงให้ค่า ${v_lat}$ ขยับเข้าใกล้ {pt_str} จากฝั่งซ้าย (${v_lat} < {pt_str}$ เช่น ${v_lat} = {s_left_ex} \\dots$)\n\\lim_{{{v_lat} \\to {pt_str}^-}} \\left({_to_latex(expr)}\\right) = {_to_latex(left)}"
            )
            steps.append(
                f"พิจารณาลิมิตทางขวา: สัญลักษณ์ ${v_lat} \\to {pt_str}^+$ หมายถึงให้ค่า ${v_lat}$ ขยับเข้าใกล้ {pt_str} จากฝั่งขวา (${v_lat} > {pt_str}$ เช่น ${v_lat} = {s_right_ex} \\dots$)\n\\lim_{{{v_lat} \\to {pt_str}^+}} \\left({_to_latex(expr)}\\right) = {_to_latex(right)}"
            )
            steps.append(
                f"สรุปผล (ลิมิตทั้งสองข้างลู่ไปสู่อนันต์เดียวกัน): ทั้งสองฝั่งลู่ไปสู่ค่าเดียวกันคือ ${res_latex}$ แต่เนื่องจากอนันต์ไม่ใช่จำนวนจริงจำกัด จึงถือว่าลิมิตลู่ออก\n\\lim_{{{v_lat} \\to {pt_str}}} \\left({_to_latex(expr)}\\right) = {res_latex}"
            )

        elif status == "dne":
            result = None
            latex_str = f"\\lim_{{{v_lat} \\to {pt_str}}} \\left({_to_latex(expr)}\\right) \\quad \\text{{(หาค่าไม่ได้)}}"
            if isinstance(left, AccumulationBounds) or isinstance(right, AccumulationBounds):
                for side, direction, value in (("ซ้าย", "-", left), ("ขวา", "+", right)):
                    if isinstance(value, AccumulationBounds):
                        steps.append(
                            f"พิจารณาการแกว่งทาง{side}: ค่าฟังก์ชันไม่เข้าใกล้จำนวนเดียว "
                            f"โดยระบบคืนขอบเขตสะสม ${_to_latex(value)}$ ซึ่งไม่ใช่ค่าลิมิต "
                            f"ลิมิตทาง{side}ไม่มีอยู่เนื่องจากการแกว่ง"
                        )
                    else:
                        steps.append(
                            f"พิจารณาลิมิตทาง{side}: ด้านนี้มีค่าลิมิตที่คำนวณได้\n"
                            rf"\lim_{{{v_lat} \to {pt_str}^{direction}}} f({v_lat}) = {_to_latex(value)}"
                        )
                steps.append(
                    f"สรุป: ลิมิตสองด้านหาค่าไม่ได้ เพราะค่าฟังก์ชันแกว่งและไม่ลู่เข้าค่าเดียวอย่างน้อยหนึ่งด้าน\n"
                    rf"\lim_{{{v_lat} \to {pt_str}}} \left({_to_latex(expr)}\right) \quad \text{{(หาค่าไม่ได้)}}"
                )
            else:
                steps.append(
                    f"พิจารณาลิมิตทางซ้าย: สัญลักษณ์ ${v_lat} \\to {pt_str}^-$ หมายถึงให้ค่า ${v_lat}$ ขยับเข้าใกล้ {pt_str} จากฝั่งซ้าย (${v_lat} < {pt_str}$ เช่น ${v_lat} = {s_left_ex} \\dots$)\n\\lim_{{{v_lat} \\to {pt_str}^-}} \\left({_to_latex(expr)}\\right) = {_to_latex(left)}"
                )
                steps.append(
                    f"พิจารณาลิมิตทางขวา: สัญลักษณ์ ${v_lat} \\to {pt_str}^+$ หมายถึงให้ค่า ${v_lat}$ ขยับเข้าใกล้ {pt_str} จากฝั่งขวา (${v_lat} > {pt_str}$ เช่น ${v_lat} = {s_right_ex} \\dots$)\n\\lim_{{{v_lat} \\to {pt_str}^+}} \\left({_to_latex(expr)}\\right) = {_to_latex(right)}"
                )
                steps.append(
                    f"สรุปผล (ลิมิตสองด้านหาค่าไม่ได้): ลิมิตทางซ้ายและทางขวาไม่เท่ากัน\n\\lim_{{{v_lat} \\to {pt_str}^-}} f({v_lat}) = {_to_latex(left)} \\neq \\lim_{{{v_lat} \\to {pt_str}^+}} f({v_lat}) = {_to_latex(right)}\n\\lim_{{{v_lat} \\to {pt_str}}} \\left({_to_latex(expr)}\\right) \\quad \\text{{(หาค่าไม่ได้)}}"
                )

        else:
            result = None
            latex_str = f"\\lim_{{{v_lat} \\to {point}}} \\left({_to_latex(expr)}\\right) \\quad \\text{{(unsupported)}}"
            steps.append(
                f"ระบบไม่สามารถตัดสินหรือระบุค่าลิมิตได้: \\lim_{{{v_lat} \\to {point}}} \\left({_to_latex(expr)}\\right) \\quad \\text{{(unsupported)}}"
            )

        return {
            "ok": True,
            "result": result,
            "latex": latex_str,
            "steps": steps,
            "error": None,
            "status": status,
            "left_limit": left,
            "right_limit": right,
            "has_real_approach": has_real_approach,
            "defined_at_point": analysis.get("defined_at_point", False),
            "is_oscillating": analysis.get("is_oscillating", False),
            "variable": str(var_sym.name),
        }
    except Exception:
        return {
            "ok": False,
            "result": None,
            "latex": "",
            "steps": [],
            "error": "ไม่สามารถอ่านนิพจน์ได้ กรุณาตรวจสอบรูปแบบ เช่น x**2, sin(x), (x**2-4)/(x-2)",
            "status": "error",
            "left_limit": None,
            "right_limit": None,
            "variable": "x",
        }
