"""utils/volume_solver.py: Solids of revolution volume solver.

Computes the volume of solids of revolution about the x-axis using Disk or Washer Method,
identifying axis of rotation, inner/outer radii, sweep direction, and exact answers in k*pi form
under the Universal Step Contract.
"""
import math
import re
import numpy as np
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

LOCAL_MATH_DICT = {
    "e": sp.E,
    "E": sp.E,
    "pi": sp.pi,
    "ln": sp.log,
}

X = sp.Symbol("x")
from utils.sympy_solver import _get_variable


def _validate_washer_radii(
    R_expr: sp.Expr,
    r_expr: sp.Expr,
    var_sym: sp.Symbol,
    a_f: float,
    b_f: float,
) -> None:
    """Verify that R(x) and r(x) are finite real numbers satisfying R(x) >= r(x) >= 0 on [a, b]."""
    xs = np.linspace(a_f, b_f, 401)
    R_fn = sp.lambdify(var_sym, R_expr, modules=["numpy"])
    r_fn = sp.lambdify(var_sym, r_expr, modules=["numpy"])
    with np.errstate(all="ignore"):
        R_raw = np.asarray(R_fn(xs))
        r_raw = np.asarray(r_fn(xs))

    if R_raw.ndim == 0:
        R_raw = np.full(xs.shape, R_raw)
    if r_raw.ndim == 0:
        r_raw = np.full(xs.shape, r_raw)

    if np.iscomplexobj(R_raw) and np.any(np.abs(np.imag(R_raw)) > 1e-9):
        raise ValueError("รัศมีนอก R(x) ไม่เป็นจำนวนจริงบนช่วงที่กำหนด")
    if np.iscomplexobj(r_raw) and np.any(np.abs(np.imag(r_raw)) > 1e-9):
        raise ValueError("รัศมีใน r(x) ไม่เป็นจำนวนจริงบนช่วงที่กำหนด")

    R_vals = np.asarray(np.real(R_raw), dtype=float)
    r_vals = np.asarray(np.real(r_raw), dtype=float)

    if not (np.all(np.isfinite(R_vals)) and np.all(np.isfinite(r_vals))):
        raise ValueError("ฟังก์ชันรัศมีมีค่าไม่จำกัดหรือไม่อยู่ในโดเมนจำนวนจริงบนช่วงที่กำหนด")

    tol = 1e-7
    if np.any(r_vals < -tol) or np.any(R_vals < -tol):
        raise ValueError("รัศมีต้องไม่ติดลบตลอดช่วงที่กำหนด (ต้องเป็นไปตามเงื่อนไข R(x) >= r(x) >= 0)")
    if np.any(R_vals + tol < r_vals):
        raise ValueError("รัศมีนอก R(x) ต้องมากกว่าหรือเท่ากับรัศมีใน r(x) ตลอดช่วงที่กำหนด (R(x) >= r(x) >= 0) กรุณาตรวจสอบลำดับฟังก์ชัน")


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
        raise ValueError("Empty input string")
    return parse_expr(clean, transformations=TRANSFORMATIONS, local_dict=LOCAL_MATH_DICT)


def compute_volume(
    expr_str: str,
    a: float,
    b: float,
    method: str = "disk",
    inner_expr_str: str | None = None,
) -> dict:
    """Compute volume of solid of revolution about x-axis using Disk or Washer Method under Universal Step Contract."""
    clean_outer = (expr_str or "").strip()
    if not clean_outer:
        return {
            "ok": False,
            "result": None,
            "latex": "",
            "steps": [],
            "expr": None,
            "inner_expr": None,
            "method": method,
            "error": "กรุณาระบุฟังก์ชันรัศมี R(x)",
        }

    try:
        a_f, b_f = float(a), float(b)
        if not (math.isfinite(a_f) and math.isfinite(b_f)):
            raise ValueError("ขอบล่าง a และขอบบน b ต้องเป็นจำนวนจริงจำกัด")
        if b_f <= a_f:
            raise ValueError("ขอบล่าง a ต้องน้อยกว่าขอบบน b (ขอบเขตกลับด้านหรือไม่ถูกต้อง)")

        m = (method or "disk").strip().lower()
        if m not in ("disk", "washer"):
            raise ValueError(f"วิธี '{method}' ยังไม่รองรับในระบบ (รองรับเฉพาะ 'disk' และ 'washer')")

        R_expr = _parse_input(clean_outer)
        r_expr = None
        if m == "washer":
            clean_inner = (inner_expr_str or "").strip()
            if not clean_inner:
                raise ValueError(
                    "สำหรับวิธีวงแหวน (Washer Method) ต้องระบุฟังก์ชันรัศมีวงใน r(x) ด้วย (หากไม่มีรัศมีใน ให้เลือกวิธี 'disk')"
                )
            r_expr = _parse_input(clean_inner)

        all_free = R_expr.free_symbols | (r_expr.free_symbols if r_expr is not None else set())
        if not all_free:
            var_sym = X
        elif len(all_free) == 1:
            var_sym = list(all_free)[0]
        else:
            dummy_expr = sum(all_free)
            var_sym = _get_variable(dummy_expr)
        v_lat = _to_latex(var_sym)

        a_sp = sp.Rational(str(a)) if not isinstance(a, sp.Rational) else a
        b_sp = sp.Rational(str(b)) if not isinstance(b, sp.Rational) else b

        def _fmt_bound(v):
            try:
                fv = float(v)
                return str(int(fv)) if fv.is_integer() else f"{fv:g}"
            except Exception:
                return _to_latex(v)

        a_disp = _fmt_bound(a)
        b_disp = _fmt_bound(b)

        if m == "disk":
            integrand = sp.simplify(R_expr**2)
            primitive = sp.integrate(integrand, var_sym)
            int_val = sp.integrate(integrand, (var_sym, a_sp, b_sp))
            vol_val = int_val * sp.pi

            if vol_val.has(sp.Integral) or not (
                getattr(vol_val, "is_real", False) and getattr(vol_val, "is_finite", False)
            ):
                raise ValueError("ไม่สามารถคำนวณปริมาตรจำกัดได้บนช่วงที่กำหนด (อาจมีจุดไม่ต่อเนื่องแบบอนันต์)")

            res_float = float(vol_val.evalf())

            steps = [
                f"กำหนดฟังก์ชันและช่วง: รัศมี $R({v_lat}) = {_to_latex(R_expr)}$ บนช่วง $[{a_disp}, {b_disp}]$",
                f"ตั้งสูตรคำนวณปริมาตรโดยวิธีจาน: "
                f"$V = \\pi \\int_{{{a_disp}}}^{{{b_disp}}} [R({v_lat})]^2 \\, d{v_lat}$ "
                f"(เนื่องจากพื้นที่ระนาบแนบชิดกับแกนหมุน ไม่มีช่องว่างตรงกลาง)",
                f"ระบุแกนหมุนและรัศมี: แกนหมุนคือแกน ${v_lat}$ "
                f"โดยมีรัศมี $R({v_lat}) = {_to_latex(R_expr)}$ เป็นระยะตั้งฉากจากแกนหมุนถึงเส้นโค้ง "
                f"บนช่วง ${v_lat} = {a_disp}$ ถึง ${v_lat} = {b_disp}$",
                f"คำนวณพื้นที่หน้าตัดและหาปฏิยานุพันธ์: พื้นที่หน้าตัด $A({v_lat}) = \\pi [R({v_lat})]^2 = \\pi [{_to_latex(R_expr)}]^2 = \\pi \\left({_to_latex(integrand)}\\right)$ "
                f"และหาปฏิยานุพันธ์ $\\int [{_to_latex(R_expr)}]^2 \\, d{v_lat} = {_to_latex(primitive)}$",
                f"แทนค่าขอบเขต: $V = \\pi \\left[ {_to_latex(primitive)} \\right]_{{{a_disp}}}^{{{b_disp}}} = \\pi \\left( {_to_latex(int_val)} \\right) = {_to_latex(vol_val)}$",
                f"เงื่อนไขความต่อเนื่อง: รัศมี $R({v_lat})$ เป็นฟังก์ชันต่อเนื่องบนช่วงปิด $[{a_disp}, {b_disp}]$",
                f"สรุปผลลัพธ์: ปริมาตรทรงตัน $V = {_to_latex(vol_val)} \\approx {res_float:.6g}$ ลูกบาศก์หน่วย",
            ]

            return {
                "ok": True,
                "result": res_float,
                "latex": f"V = \\pi \\int_{{{a_disp}}}^{{{b_disp}}} [{_to_latex(R_expr)}]^2 \\, d{v_lat} = {_to_latex(vol_val)}",
                "steps": steps,
                "expr": R_expr,
                "inner_expr": None,
                "method": "disk",
                "error": None,
                "variable": str(var_sym.name),
            }

        else:  # washer
            _validate_washer_radii(R_expr, r_expr, var_sym, a_f, b_f)

            diff_sq = sp.simplify(R_expr**2 - r_expr**2)
            primitive = sp.integrate(diff_sq, var_sym)
            int_val = sp.integrate(diff_sq, (var_sym, a_sp, b_sp))
            vol_val = int_val * sp.pi

            if vol_val.has(sp.Integral) or not (
                getattr(vol_val, "is_real", False) and getattr(vol_val, "is_finite", False)
            ):
                raise ValueError("ไม่สามารถคำนวณปริมาตรจำกัดได้บนช่วงที่กำหนด (อาจมีจุดไม่ต่อเนื่องแบบอนันต์ หรือไม่อยู่ในโดเมนจำนวนจริง)")

            res_float = float(vol_val.evalf())
            if res_float < -1e-9:
                raise ValueError("รัศมีนอก R(x) ต้องมากกว่าหรือเท่ากับรัศมีใน r(x) ตลอดช่วงที่กำหนด (R(x) >= r(x) >= 0)")

            steps = [
                f"กำหนดฟังก์ชันและช่วง: รัศมีนอก $R({v_lat}) = {_to_latex(R_expr)}$, รัศมีใน $r({v_lat}) = {_to_latex(r_expr)}$ บนช่วง $[{a_disp}, {b_disp}]$",
                f"ตั้งสูตรคำนวณปริมาตรโดยวิธีวงแหวน: "
                f"$V = \\pi \\int_{{{a_disp}}}^{{{b_disp}}} \\left( [R({v_lat})]^2 - [r({v_lat})]^2 \\right) \\, d{v_lat}$ "
                f"(เนื่องจากมีช่องว่างตรงกลางระหว่างเส้นโค้งกับแกนหมุน)",
                f"ระบุแกนหมุนและรัศมี: แกนหมุนคือแกน ${v_lat}$ โดยมีรัศมีสองส่วน:\n"
                f"- รัศมีนอก: $R({v_lat}) = {_to_latex(R_expr)}$ (ระยะจากแกนหมุนถึงขอบนอก)\n"
                f"- รัศมีใน: $r({v_lat}) = {_to_latex(r_expr)}$ (ระยะจากแกนหมุนถึงขอบใน)\n"
                f"บนช่วง ${v_lat} = {a_disp}$ ถึง ${v_lat} = {b_disp}$",
                f"คำนวณพื้นที่หน้าตัดและหาปฏิยานุพันธ์: พื้นที่หน้าตัดรูปวงแหวน $A({v_lat}) = \\pi \\left( [R({v_lat})]^2 - [r({v_lat})]^2 \\right) = \\pi \\left( {_to_latex(diff_sq)} \\right)$ "
                f"และหาปฏิยานุพันธ์ $\\int \\left( [R({v_lat})]^2 - [r({v_lat})]^2 \\right) \\, d{v_lat} = {_to_latex(primitive)}$",
                f"แทนค่าขอบเขต: $V = \\pi \\left[ {_to_latex(primitive)} \\right]_{{{a_disp}}}^{{{b_disp}}} = \\pi \\left( {_to_latex(int_val)} \\right) = {_to_latex(vol_val)}$",
                f"เงื่อนไขความต่อเนื่อง: ฟังก์ชันรัศมีมีความต่อเนื่องบนช่วงปิด $[{a_disp}, {b_disp}]$ โดยมีเงื่อนไข $R({v_lat}) \\geq r({v_lat}) \\geq 0$",
                f"สรุปผลลัพธ์: ปริมาตรทรงตัน $V = {_to_latex(vol_val)} \\approx {res_float:.6g}$ ลูกบาศก์หน่วย",
            ]

            return {
                "ok": True,
                "result": res_float,
                "latex": f"V = \\pi \\int_{{{a_disp}}}^{{{b_disp}}} \\left([{_to_latex(R_expr)}]^2 - [{_to_latex(r_expr)}]^2\\right) \\, d{v_lat} = {_to_latex(vol_val)}",
                "steps": steps,
                "expr": R_expr,
                "inner_expr": r_expr,
                "method": "washer",
                "error": None,
                "variable": str(var_sym.name),
            }

    except Exception as e:
        return {
            "ok": False,
            "result": None,
            "latex": "",
            "steps": [],
            "expr": None,
            "inner_expr": None,
            "method": method,
            "error": f"ไม่สามารถคำนวณได้: {e}",
        }
