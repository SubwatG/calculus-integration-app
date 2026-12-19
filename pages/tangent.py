"""pages/tangent.py : บทเรียน interactive: เส้นสัมผัสและอนุพันธ์ (Tangent Line and Derivative)

โครงสร้างตาม blueprint: pages/riemann.py

ลำดับการนำเสนอ (ปรับใหม่):
  1) แนวคิดหลักและทฤษฎีแบบย่อ (สูตรหลักแสดง openly รายละเอียดใน expander)
  2) กิจกรรมลองคิดและทดลอง (เส้นสัมผัสแนวนอน)
  3) คำนวณและตรวจคำตอบ: ใส่ฟังก์ชัน จุดสัมผัส a แล้วเห็นความชัน สมการเส้นสัมผัส กราฟ
     และวิธีทำทีละขั้นตอน

หมายเหตุขอบเขต: หน้านี้ยังไม่มีตัวควบคุม h และยังไม่มีการวาดเส้นตัด (secant) การแสดง
เส้นตัดที่เลื่อนเข้าหาเส้นสัมผัสตามค่า h เป็นงานพัฒนาต่อในอนาคต ไม่ได้อยู่ในรอบนี้
"""

import streamlit as st

from utils.decision_cases import render_practice
from utils.keypad import render_math_keypad
from utils.lesson_flow import render_callout, render_lesson_nav
from utils.math_render import (
    preview_math_expr,
    render_latex,
    render_steps,
    render_syntax_guide,
)
from utils.plotter import plot_tangent, plot_tangent_plotly, render_plotly_or_static
from utils.tangent_solver import (
    compute_tangent,
    format_tangent_case_feedback,
    format_tangent_slope,
)
from utils.theme import render_hero

render_hero("เส้นสัมผัสและอนุพันธ์", "สำรวจความชันเส้นสัมผัสและอนุพันธ์แบบโต้ตอบ")

if "tangent_expr" not in st.session_state:
    st.session_state["tangent_expr"] = "x^2"
if "tangent_a" not in st.session_state:
    st.session_state["tangent_a"] = 1.0


def _set_tangent_preset(expr_val: str, a_val: float) -> None:
    st.session_state["tangent_expr"] = expr_val
    st.session_state["tangent_a"] = a_val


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
# 1) Key concepts and theory (core formula visible, long table on demand)
# ---------------------------------------------------------------------------
render_lesson_nav()
st.header("01 · เข้าใจแนวคิด", anchor="concept")
st.markdown("### แนวคิดหลักและทฤษฎี")

with st.container(border=True):
    col_badge, col_concept = st.columns([1, 4])
    with col_badge:
        st.markdown(
            """<span style="
                background-color: #FEF08A;
                border: 1.5px solid #18181B;
                border-radius: 8px;
                padding: 4px 10px;
                font-family: 'Fredoka', 'Mali', sans-serif;
                font-size: 13px;
                font-weight: 700;
                color: #18181B;
                display: inline-block;
            ">แนวคิดหลัก</span>""",
            unsafe_allow_html=True,
        )
    with col_concept:
        st.markdown("#### ความชันของเส้นสัมผัสและอนุพันธ์")

    st.latex(r"m = f'(a) = \lim_{h \to 0} \frac{f(a+h) - f(a)}{h} \implies y - f(a) = f'(a)(x - a)")

col_tan_hi1, col_tan_hi2 = st.columns(2)
with col_tan_hi1:
    render_callout(
        "concept",
        "อนุพันธ์คือความชัน ณ จุดสัมผัส",
        "ค่าของ $f'(a)$ บอกความชันของเส้นตรงที่แนบสนิทกับเส้นโค้งที่ $x = a$ โดยพิจารณาจากลิมิตของความชันเส้นตัดเมื่อ $h \\to 0$ และ $h \\neq 0$",
    )
with col_tan_hi2:
    render_callout(
        "caution",
        "ความชันเป็นศูนย์และจุดหักมุม",
        "ที่จุดนิ่งซึ่ง $f'(a) = 0$ เส้นสัมผัสเป็นแนวนอน แต่ต้องตรวจค่าฟังก์ชันสองข้างของ $a$ เพิ่มเสมอ ส่วนจุดหักมุมอย่าง $|x|$ ที่ $x = 0$ หาอนุพันธ์ไม่ได้",
    )

with st.container(border=True):
    st.markdown("#### ตารางสรุปลักษณะเส้นสัมผัสตามเครื่องหมายของความชัน")
    st.markdown(
        """
| ความชัน $f'(a)$ | ลักษณะเส้นสัมผัส | พฤติกรรมกราฟ ณ จุดสัมผัส |
| :---: | :--- | :--- |
| $f'(a) > 0$ | เส้นตรงเฉียงขึ้น (ทำมุมแหลมกับแกน X) | เส้นสัมผัสที่จุดนี้มีความชันเป็นบวก |
| $f'(a) < 0$ | เส้นตรงเฉียงลง (ทำมุมป้านกับแกน X) | เส้นสัมผัสที่จุดนี้มีความชันเป็นลบ |
| $f'(a) = 0$ | เส้นตรงแนวนอนขนานแกน X | จุดนิ่ง (Stationary Point) ความชันเป็นศูนย์ |
        """
    )

with st.expander("อ่านรายละเอียดทฤษฎี จุดที่ควรสังเกต และกรณีพิเศษ", expanded=False):
    st.markdown("**จุดที่ควรสังเกตขณะทดลอง:**")
    st.markdown(
        """
- **ความชันเส้นสัมผัส:** ณ จุด $x = a$ คือลิมิตของความชันเส้นตัด เมื่อจุดทั้งสองเคลื่อนเข้าหากันโดยที่ $h \\neq 0$ และให้ $h \\to 0$ (ไม่ใช่การแทนค่า $h = 0$ ซึ่งจะทำให้ตัวส่วนเป็นศูนย์และนิพจน์ไม่นิยาม)
- **จุดนิ่ง:** $f'(a) = 0$ เส้นสัมผัสเป็นแนวนอน โดยจุดนิ่งไม่จำเป็นต้องเป็นจุดวกกลับหรือจุดสูงสุด/ต่ำสุดเสมอไป เช่น $f(x) = x^3$ ที่ $x = 0$
- **การประมาณค่าเชิงเส้นเฉพาะที่:** ใกล้จุดสัมผัส เส้นตรงจะแนบสนิทไปกับเส้นโค้ง
- **จุดหักมุม:** กราฟ $f(x) = |x|$ ที่ $x = 0$ ไม่มีเส้นสัมผัสร่วม เพราะเส้นตัดจากสองด้านเข้าใกล้เส้นตรงคนละเส้น
- **เส้นสัมผัสแนวดิ่ง:** หากเส้นตัดเข้าใกล้เส้นตรงแนวดิ่ง จะได้เส้นสัมผัสที่มีสมการ $x = a$ ซึ่งไม่สามารถระบุความชันเป็นจำนวนจริงได้ และไม่อาจเขียนในรูป $y = mx + b$ เช่น กราฟ $f(x) = \\sqrt{x}$ ที่ $x = 0$ เมื่อพิจารณาจากด้านขวา
        """
    )

st.divider()

# ---------------------------------------------------------------------------
# 2) Practice activity before the calculator
# ---------------------------------------------------------------------------
st.header("02 · ลองคิดและทดลอง", anchor="practice")
render_practice("tangent")

st.divider()
# ---------------------------------------------------------------------------
# 3) Free calculation and checked answer
# ---------------------------------------------------------------------------
st.header("03 · คำนวณและตรวจคำตอบ", anchor="calculate")
st.caption("เลือกตัวอย่างหรือกรอกโจทย์ของคุณเองได้ โดยไม่ต้องตอบกิจกรรมด้านบน")
st.markdown("### ลองสำรวจเส้นสัมผัส")
st.caption("ตัวอย่างโจทย์:")
col_pre1, col_pre2, col_pre3, col_pre4 = st.columns(4)
with col_pre1:
    st.button("x^2", key="btn_tan_1", width="stretch", on_click=_set_tangent_preset, args=("x^2", 1.0))
with col_pre2:
    st.button("x^3 - 3x", key="btn_tan_2", width="stretch", on_click=_set_tangent_preset, args=("x^3 - 3*x", 0.0))
with col_pre3:
    st.button("sin(x)", key="btn_tan_3", width="stretch", on_click=_set_tangent_preset, args=("sin(x)", 0.0))
with col_pre4:
    st.button("sqrt(x+5)", key="btn_tan_4", width="stretch", on_click=_set_tangent_preset, args=("sqrt(x+5)", -1.0))

col_f, col_a = st.columns([2, 1])
with col_f:
    expr_input = st.text_input(
        "ฟังก์ชัน f(x)",
        placeholder="เช่น x^2, sin(x), x^3 - 3*x",
        key="tangent_expr",
    )
    preview_math_expr(expr_input)
    render_syntax_guide()

with col_a:
    st.caption("จุดสัมผัส a เลื่อนแล้วกราฟและความชันด้านล่างอัปเดตทันที")
    a_val = st.slider(
        "จุดสัมผัส a",
        min_value=-5.0,
        max_value=5.0,
        step=0.1,
        key="tangent_a",
    )

render_math_keypad(target_key="tangent_expr", key_prefix="tan_kp", expanded=False)

if not expr_input.strip():
    st.info("กรุณาระบุฟังก์ชัน f(x) หรือคลิกเลือกตัวอย่างด้านบน")
else:
    res = compute_tangent(expr_input, a_val)
    v_name = res.get("variable", "x")

    if res["ok"]:
        if v_name != "x":
            st.info(
                f"ตรวจพบตัวแปร **${v_name}$** "
                f"ระบบคำนวณและวาดกราฟเทียบกับตัวแปร ${v_name}$ อัตโนมัติ"
            )

        st.markdown("### ผลลัพธ์สมการเส้นสัมผัส")
        col_m1, col_m2 = st.columns([1, 2])
        with col_m1:
            status = res.get("status")
            metric_label = "ความชันเส้นสัมผัส m = f'(a)"
            if status == "finite" and res["result"] is not None:
                m_str = format_tangent_slope(res["result"])
            elif status == "vertical" or res.get("is_vertical"):
                metric_label = "เส้นสัมผัส"
                m_str = "เส้นสัมผัสแนวดิ่ง"
            elif status == "non_differentiable":
                m_str = "ไม่มีค่า (หาอนุพันธ์ไม่ได้)"
            else:
                m_val = res["result"]
                m_str = format_tangent_slope(m_val) if m_val is not None else "-"
            st.metric(label=metric_label, value=m_str)
        with col_m2:
            render_latex(res["latex"])

        # Concise summary per case (with slope value) placed near result
        feedback_kind, feedback_text = format_tangent_case_feedback(res)
        if feedback_kind == "success":
            st.success(feedback_text)
        elif feedback_kind == "warning":
            st.warning(feedback_text)
        else:
            st.info(feedback_text)

        # Plot placed next to controls for immediate feedback
        st.markdown("### กราฟเส้นโค้งและเส้นสัมผัส")
        plot_status = "vertical" if res.get("is_vertical") else res.get("status", "finite")
        render_plotly_or_static(
            lambda: plot_tangent_plotly(
                res["expr"],
                a_val,
                slope=res.get("result"),
                status=plot_status,
            ),
            lambda: plot_tangent(
                res["expr"],
                a_val,
                slope=res.get("result"),
                status=plot_status,
            ),
        )

        # Worked solution: displayed openly
        with st.container(border=True):
            render_steps(res["steps"])
    else:
        st.error(res["error"])
        feedback_kind, feedback_text = format_tangent_case_feedback(res)
        if feedback_kind == "warning":
            st.warning(feedback_text)
        else:
            st.info(feedback_text)
