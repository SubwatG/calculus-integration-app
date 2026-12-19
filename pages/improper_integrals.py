"""pages/improper_integrals.py : บทเรียน interactive: ปริพันธ์ไม่ตรงแบบ (Improper Integrals)

สำรวจการลู่เข้าหรือลู่ออกของปริพันธ์บนช่วงอนันต์ พร้อมกราฟแรเงาและขั้นตอนการคำนวณลิมิต
"""

import streamlit as st

from utils.decision_cases import render_practice
from utils.improper_solver import compute_improper
from utils.keypad import render_math_keypad
from utils.lesson_flow import render_callout, render_lesson_nav
from utils.math_render import preview_math_expr, render_latex, render_syntax_guide, render_steps
from utils.plotter import plot_improper, plot_improper_plotly, render_plotly_or_static
from utils.special_functions import special_functions_in
from utils.theme import render_hero

render_hero("ปริพันธ์ไม่ตรงแบบ", "สำรวจการลู่เข้าหรือลู่ออกของปริพันธ์บนช่วงอนันต์และจุดที่ฟังก์ชันไม่มีขอบเขต")

# Responsive Table Styling Protection for Mobile
st.markdown(
    """
    <style>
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

# ---------------------------------------------------------------------------
# 1) Key concept (core formula visible; long table on demand)
# ---------------------------------------------------------------------------
render_lesson_nav()
st.header("01 · เข้าใจแนวคิด", anchor="concept")
st.latex(r"\int_a^\infty f(x)\,dx = \lim_{t \to \infty} \int_a^t f(x)\,dx \quad \left(\text{ถ้าลิมิตมีค่าจริง } \implies \text{ลู่เข้า}\right)")

col_imp_hi1, col_imp_hi2 = st.columns(2)
with col_imp_hi1:
    render_callout(
        "concept",
        "เปลี่ยนขอบไม่ปกติเป็นลิมิตก่อนเสมอ",
        r"แทนขอบเขตที่เป็นอนันต์หรือจุดที่ฟังก์ชันไม่มีขอบเขตด้วยตัวแปร $t$ คำนวณปริพันธ์จำกัดเขตให้เรียบร้อย แล้วจึงหาลิมิตเพื่อตัดสินการลู่เข้า",
    )
with col_imp_hi2:
    render_callout(
        "caution",
        "กราฟเข้าใกล้ศูนย์ไม่ได้แปลว่าลู่เข้าเสมอ",
        r"แม้ $\lim_{x \to \infty} f(x) = 0$ พื้นที่สะสมอาจเพิ่มโดยไม่มีขอบเขตได้ เช่น $\int_1^\infty \frac{1}{x}\,dx$ ลู่ออก แต่ $\int_1^\infty \frac{1}{x^2}\,dx$ ลู่เข้า",
    )

with st.container(border=True):
    st.markdown("#### ตารางสรุปหลักเกณฑ์การลู่เข้า")
    st.markdown(
        """
| ประเภทการพิจารณา | เงื่อนไขทางคณิตศาสตร์ | พฤติกรรมการลู่เข้า / ลู่ออก |
| :---: | :--- | :--- |
| ค่าของลิมิต | $\\lim_{t \\to \\infty} \\int_a^t f(x)\\,dx = L$ | ลิมิตมีค่าจำกัด = ลู่เข้า (Converges) / ลิมิตเป็นอนันต์หรือไม่ลู่เข้าค่าเดียว = ลู่ออก (Diverges) |
| การทดสอบด้วยปริพันธ์พี (p-Integral Test) | $\\int_1^\\infty \\frac{1}{x^p}\\,dx$ บนช่วง $[1, \\infty)$ | ลู่เข้าเมื่อ $p > 1$ และ ลู่ออกเมื่อ $p \\le 1$ |
        """
    )

st.divider()

# ---------------------------------------------------------------------------
# 2) Practice activity before the calculator
# ---------------------------------------------------------------------------
st.header("02 · ลองคิดและทดลอง", anchor="practice")
render_practice("improper_integrals")

st.divider()
# ---------------------------------------------------------------------------
# 3) Free calculation and checked answer
# ---------------------------------------------------------------------------
st.header("03 · คำนวณและตรวจคำตอบ", anchor="calculate")
st.caption("เลือกตัวอย่างหรือกรอกโจทย์ของคุณเองได้ โดยไม่ต้องตอบกิจกรรมด้านบน")

if "improper_expr" not in st.session_state:
    st.session_state["improper_expr"] = "1/x**2"
if "improper_a_str" not in st.session_state:
    st.session_state["improper_a_str"] = "1"
if "improper_b_str" not in st.session_state:
    st.session_state["improper_b_str"] = "inf"

def _set_improper_preset(expr_val: str, a_val: str, b_val: str) -> None:
    st.session_state["improper_expr"] = expr_val
    st.session_state["improper_a_str"] = a_val
    st.session_state["improper_b_str"] = b_val

st.markdown("**ตัวอย่างปริพันธ์ไม่ตรงแบบ:**")
p_cols = st.columns(4)
with p_cols[0]:
    st.button("ลู่เข้า: $\\frac{1}{x^2}$ บน $[1, \\infty)$", key="pre_imp_1", width="stretch", on_click=_set_improper_preset, args=("1/x**2", "1", "inf"))
with p_cols[1]:
    st.button("ลู่ออก: $\\frac{1}{x}$ บน $[1, \\infty)$", key="pre_imp_2", width="stretch", on_click=_set_improper_preset, args=("1/x", "1", "inf"))
with p_cols[2]:
    st.button("นอกโดเมน: $\\frac{1}{\\sqrt{x(1-x)}}$ บน $[2, 3]$", key="pre_imp_3", width="stretch", on_click=_set_improper_preset, args=("1/sqrt(x*(1-x))", "2", "3"))
with p_cols[3]:
    st.button("ฟังก์ชันแกว่งกวัด: $\\frac{\\sin(6x+6)}{(x+1)^2}$ บน $[0, \\infty)$", key="pre_imp_4", width="stretch", on_click=_set_improper_preset, args=("sin(6*x + 6)/(x + 1)**2", "0", "inf"))

expr_input = st.text_input(
    "ฟังก์ชัน f(x)",
    placeholder="เช่น 1/x**2, 1/x, 1/(1+x**2), exp(-x)",
    key="improper_expr",
)
preview_math_expr(expr_input)
render_syntax_guide()

render_math_keypad(target_key="improper_expr", key_prefix="imp_kp", expanded=False)

col_a, col_b = st.columns(2)
with col_a:
    a_input = st.text_input(
        "ขอบล่าง a (ใส่ตัวเลข, สัญลักษณ์ หรือ -inf)",
        key="improper_a_str",
    )
with col_b:
    b_input = st.text_input(
        "ขอบบน b (ใส่ตัวเลข, สัญลักษณ์ หรือ inf)",
        key="improper_b_str",
    )

st.caption("[คำแนะนำ] รองรับช่วงกึ่งอนันต์ [a, ∞), ช่วงสองฝั่ง (-∞, ∞), และช่วงจำกัด [a, b] ที่มีจุดที่ฟังก์ชันไม่มีขอบเขตภายในช่วง")

if not expr_input.strip():
    st.info("กรุณาระบุฟังก์ชัน f(x) หรือคลิกเลือกตัวอย่างด้านบน")
else:
    res = compute_improper(expr_input, a_input, b_input)
    if res["ok"]:
        v_name = res.get("variable", "x")
        if v_name != "x":
            st.info(f"ตรวจพบตัวแปร **${v_name}$**: ระบบคำนวณและวาดกราฟเทียบกับตัวแปร ${v_name}$ อัตโนมัติ")

        st.markdown("### ผลลัพธ์")
        render_latex(res["latex"])
        special_names = special_functions_in(res.get("value_expr"))
        if special_names:
            st.info("**หมายเหตุ:** ไม่มีสูตรการหาปริพันธ์พื้นฐาน จึงแสดงผลลัพธ์เป็นค่าประมาณ")

        status = res.get("status")
        if status == "divergent":
            st.error("**ปริพันธ์ลู่ออก** (ลิมิตไม่มีค่าจำกัดเป็นจำนวนจริงตามนิยามทางคณิตศาสตร์)")
        elif status == "outside_domain":
            st.warning("**ฟังก์ชันไม่เป็นจำนวนจริงในช่วงที่กำหนด** (เกิดค่าเชิงซ้อนบนบางส่วนของช่วง จึงอยู่นอกโดเมนจำนวนจริง)")
        elif status == "unsupported":
            st.info("**ระบบยังคำนวณไม่ได้** (เป็นข้อจำกัดเชิงสัญลักษณ์ของระบบ โดยไม่ได้แปลว่าปริพันธ์ลู่ออก ปริพันธ์อาจลู่เข้าหรือลู่ออกก็ได้)")
        elif status == "finite":
            st.success("**ปริพันธ์ลู่เข้า** (ลิมิตมีค่าจริงจำกัด)")

        st.divider()

        if status != "outside_domain":
            st.markdown("### กราฟการลู่เข้าและพื้นที่ใต้กราฟ")
            render_plotly_or_static(
                lambda: plot_improper_plotly(res["expr"], a_input, b_input),
                lambda: plot_improper(res["expr"], a_input, b_input),
            )
        else:
            st.info("ไม่สามารถแสดงพื้นที่ใต้กราฟได้ เนื่องจากฟังก์ชันไม่เป็นจำนวนจริงบนช่วงที่กำหนด")

        with st.container(border=True):
            render_steps(res["steps"])
    else:
        err_msg = res.get("error") or "รูปแบบข้อมูลนำเข้าไม่ถูกต้อง กรุณาตรวจสอบสมการและขอบเขตอีกครั้ง"
        if res.get("error_type") == "invalid_bounds":
            st.warning(err_msg)
        else:
            st.error(err_msg)
