"""pages/by_parts.py : การหาปริพันธ์ทีละส่วน (Integration by Parts)

ออกแบบเพื่อสร้างแนวคิดการตัดสินใจเลือก u และ dv ตามแนวทาง LIATE
ครอบคลุมทั้งรูปแบบพหุนามคูณเอกซ์โพเนนเชียล ลอการิทึม การทำซ้ำหลายชั้น และการวนซ้ำ
"""

import streamlit as st
import sympy as sp

from utils.lesson_flow import render_callout, render_lesson_nav
from utils.decision_cases import BY_PARTS_CASES, PRACTICE_DROPDOWN_LABEL, render_decision_case
from utils.by_parts_solver import solve_by_parts
from utils.keypad import render_math_keypad
from utils.math_render import format_inverse_trig, preview_math_expr, render_latex, render_steps, render_syntax_guide
from utils.special_functions import describe_special_functions, special_functions_in
from utils.theme import render_hero

render_hero(
    "การหาปริพันธ์ทีละส่วน (Integration by Parts)",
    "หลักการเลือก u และ dv ตามแนวทาง LIATE พร้อมกรณีที่ปริพันธ์กลับมาอยู่ในรูปเดิม",
)
# Responsive table protection for mobile
st.markdown(
    r"""
    <style>
    /* Responsive Table Styling: Prevent horizontal squishing on mobile */
    div[data-testid="stMarkdownContainer"]:has(table) {
        overflow-x: auto !important;
        -webkit-overflow-scrolling: touch !important;
        padding-bottom: 6px !important;
    }
    div[data-testid="stMarkdownContainer"] table {
        width: 100% !important;
        min-width: 520px !important;
        border-collapse: separate !important;
        border-spacing: 0 !important;
        border: 2px solid #18181B !important;
        border-radius: 12px !important;
        box-shadow: 3px 3px 0px #18181B !important;
        background-color: #FFFFFF !important;
        margin: 10px 0 16px 0 !important;
    }
    div[data-testid="stMarkdownContainer"] table th {
        background-color: #FEF08A !important;
        color: #18181B !important;
        font-weight: 700 !important;
        border-bottom: 2px solid #18181B !important;
        padding: 10px 14px !important;
        text-align: left !important;
    }
    div[data-testid="stMarkdownContainer"] table td {
        padding: 10px 14px !important;
        border-bottom: 1px solid #E4E4E7 !important;
        color: #18181B !important;
        vertical-align: middle !important;
    }
    div[data-testid="stMarkdownContainer"] table tr:last-child td {
        border-bottom: none !important;
    }
    div[data-testid="stMarkdownContainer"] table tr:hover {
        background-color: #FEF9C3 !important;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


# =============================================================================
# 1. General principles for choosing u and dv (LIATE rule)
# =============================================================================
render_lesson_nav()
st.header("01 · เข้าใจแนวคิด", anchor="concept")
with st.container(border=True):
    col_badge, col_title = st.columns([1, 4])
    with col_badge:
        st.markdown(
            r"""<span style="
                background-color: #FEF08A;
                border: 1.5px solid #18181B;
                border-radius: 8px;
                padding: 4px 10px;
                font-family: 'Fredoka', 'Mali', sans-serif;
                font-size: 13px;
                font-weight: 700;
                color: #18181B;
                display: inline-block;
            ">By Parts</span>""",
            unsafe_allow_html=True,
        )
    with col_title:
        st.markdown("#### สูตรและหลักการเลือกตัวแปร $u$ และ $dv$")

    st.latex(r"\int u \, dv = uv - \int v \, du")

    st.markdown(
        r"""
| ลำดับ LIATE | ประเภทฟังก์ชัน | บทบาทที่แนะนำ | เหตุผลทางคณิตศาสตร์ |
| :---: | :--- | :---: | :--- |
| L, I | ฟังก์ชันลอการิทึม / ฟังก์ชันตรีโกณมิติผกผัน | มักลองเลือกเป็น $u$ แล้วตรวจว่าหาปริพันธ์ของ $dv$ ได้และปริพันธ์ที่เหลือง่ายขึ้นหรือไม่ | ในหลายกรณี อนุพันธ์อยู่ในรูปพีชคณิตที่จัดรูปต่อได้ง่ายกว่า |
| A | ฟังก์ชันพีชคณิต เช่น พหุนาม | มักเลือกเป็น $u$ เมื่อคูณกับ $T$ หรือ $E$ | ถ้าเป็นพหุนาม การหาอนุพันธ์ซ้ำจะลดดีกรีจนได้ค่าคงที่ ส่วนฟังก์ชันพีชคณิตอื่น เช่น $\sqrt{x}$ ไม่ได้ลดจนเป็นค่าคงที่ |
| T, E | ฟังก์ชันตรีโกณมิติ / ฟังก์ชันเอกซ์โพเนนเชียล | มักเลือกเป็น $dv$ | หาปริพันธ์ได้ง่ายและอาจกลับมาอยู่ในรูปเดิม |
        """
    )

col_bp_hi1, col_bp_hi2 = st.columns(2)
with col_bp_hi1:
    render_callout(
        "concept",
        "หลักการแยก u และ dv",
        r"เลือก $u$ ที่หาอนุพันธ์แล้วรูปง่ายลงหรือดีกรีลดลง และเลือก $dv$ ที่หาปริพันธ์เป็น $v$ ได้โดยไม่ซับซ้อนขึ้น เพื่อให้ง่ายกว่าปริพันธ์เดิม",
    )
with col_bp_hi2:
    render_callout(
        "tip",
        "กรณีทำซ้ำแล้ววนกลับรูปเดิม",
        r"ถ้าปริพันธ์ใหม่ยังติดผลคูณของ $e^x$ กับ $\sin x$ หรือ $\cos x$ ให้ทำทีละส่วนซ้ำอีกรอบแล้วย้ายพจน์ปริพันธ์เดิมไปรวมอีกข้างของสมการ",
    )

with st.expander("อ่านหลักการตัดสินใจและเทคนิคการหาปริพันธ์ทีละส่วน", expanded=False):
    st.markdown(
        r"""
- **หลักการเลือก $u$:** ฟังก์ชันที่ **หาอนุพันธ์แล้วได้รูปที่ง่ายขึ้นหรือดีกรีลดลง**
- **หลักการเลือก $dv$:** ฟังก์ชันที่ **หาปริพันธ์กลับเป็น $v$ ได้ง่ายโดยรูปไม่ซับซ้อนขึ้น**
- **แนวทางตามแนวทาง LIATE (มักเลือก $u$ จากซ้ายไปขวา):** $L$ (Log), $I$ (Inv Trig), $A$ (Algebra), $T$ (Trig), $E$ (Exp)
- **เทคนิคการวนซ้ำ:** กรณีฟังก์ชันตรีโกณมิติกับเอกซ์โพเนนเชียล เช่น $\int e^x \sin x\,dx$ หรือ $\int 2^x \cos x\,dx$ หลังทำ By Parts สองรอบจะได้รูปเดิม ให้ย้ายข้างสมการทางพีชคณิตเพื่อหาคำตอบ
        """
    )

st.divider()

# =============================================================================
# 2. Decision practice cases (Active Scaffolding)
# =============================================================================
st.header("02 · ลองคิดและทดลอง", anchor="practice")

case_options = [c["selector_title"] for c in BY_PARTS_CASES]
def _reset_case():
    st.session_state.pop("parts_requested", None)
    for case in BY_PARTS_CASES:
        key = case["radio_key"]
        for suffix in ("", "_show", "_level"):
            st.session_state.pop(key + suffix, None)


case_parts = st.selectbox(
    PRACTICE_DROPDOWN_LABEL,
    on_change=_reset_case,
    options=case_options,
    index=0,
)
selected_case = next(c for c in BY_PARTS_CASES if c["selector_title"] == case_parts)
render_decision_case(selected_case)


st.divider()

# =============================================================================
# 3. By Parts calculator using SymPy
# =============================================================================
st.header("03 · คำนวณและตรวจคำตอบ", anchor="calculate")

if "byparts_expr" not in st.session_state:
    st.session_state["byparts_expr"] = "x*exp(x)"


def _set_byparts_preset(val: str) -> None:
    st.session_state["byparts_expr"] = val

st.markdown("**ตัวอย่างโจทย์:**")
bp_cols = st.columns(4)
with bp_cols[0]:
    st.button("x e^x", key="pre_bp_1", width="stretch", on_click=_set_byparts_preset, args=("x*exp(x)",))
with bp_cols[1]:
    st.button("x ln(x)", key="pre_bp_2", width="stretch", on_click=_set_byparts_preset, args=("x*ln(x)",))
with bp_cols[2]:
    st.button("x² sin(x)", key="pre_bp_3", width="stretch", on_click=_set_byparts_preset, args=("x^2*sin(x)",))
with bp_cols[3]:
    st.button("e^x cos(x)", key="pre_bp_4", width="stretch", on_click=_set_byparts_preset, args=("exp(x)*cos(x)",))

bp_cols2 = st.columns(4)
with bp_cols2[0]:
    st.button("ln(x)", key="pre_bp_5", width="stretch", on_click=_set_byparts_preset, args=("ln(x)",))
with bp_cols2[1]:
    st.button("x cos(x)", key="pre_bp_6", width="stretch", on_click=_set_byparts_preset, args=("x*cos(x)",))
with bp_cols2[2]:
    st.button("arctan(x)", key="pre_bp_7", width="stretch", on_click=_set_byparts_preset, args=("atan(x)",))
with bp_cols2[3]:
    st.button("2^x cos(x)", key="pre_bp_8", width="stretch", on_click=_set_byparts_preset, args=("2^x*cos(x)",))

expr_input = st.text_input(
    "ใส่นิพจน์ปริพันธ์ที่ต้องการคำนวณ",
    placeholder="เช่น x*exp(x), x*ln(x), exp(x)*cos(x)",
    key="byparts_expr",
)
preview_math_expr(expr_input)
render_syntax_guide()

render_math_keypad(target_key="byparts_expr", key_prefix="byparts_kp", expanded=False)

if st.session_state.get("parts_requested") != expr_input:
    st.session_state.pop("parts_requested", None)
btn_calc = st.button("คำนวณผลลัพธ์", type="primary", key="btn_byparts_calc")
if btn_calc:
    st.session_state["parts_requested"] = expr_input
if st.session_state.get("parts_requested") == expr_input:
    if not expr_input.strip():
        st.error("กรุณาใส่นิพจน์ก่อน")
    else:
        res = solve_by_parts(expr_input)
        if res["ok"]:
            v_name = res.get("variable", "x")
            if v_name != "x":
                st.info(f"ตรวจพบตัวแปร **${v_name}$**: ระบบหาปริพันธ์เทียบกับ $d{v_name}$ อัตโนมัติ")

            st.markdown("#### ผลลัพธ์การคำนวณ")
            render_latex(res["latex"])

            special_names = special_functions_in(res.get("result"))
            if special_names:
                st.info(describe_special_functions(special_names))
            elif res.get("status") == "better_suited_for_substitution":
                st.warning(res.get("warning", "โจทย์ข้อนี้เหมาะสมกับการใช้การแทนตัวแปร u มากกว่าการหาปริพันธ์ทีละส่วน"))
            elif res.get("status") == "non_elementary":
                st.warning("ระบบยังหาปฏิยานุพันธ์ในรูปฟังก์ชันมูลฐานไม่ได้ ลองตรวจรูปโจทย์หรือเลือกตัวอย่าง")
            elif res.get("parts_info"):
                p = res["parts_info"]
                u_lat = format_inverse_trig(sp.latex(p["u"]))
                dv_lat = format_inverse_trig(sp.latex(p["dv"]))
                st.info(f"การหาปริพันธ์ทีละส่วน (By Parts): กำหนด $u = {u_lat}$ และ $dv = {dv_lat} \\, d{v_name}$")

            st.divider()
            with st.container(border=True):
                render_steps(res["steps"])
        else:
            st.error(res["error"])
