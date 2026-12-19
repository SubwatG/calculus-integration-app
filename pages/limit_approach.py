"""pages/limit_approach.py : บทเรียน interactive: ลิมิตเข้าใกล้จุด (Limit at a Point)

โครงสร้างตาม blueprint: pages/riemann.py

ลำดับการนำเสนอ:
  1) ทฤษฎีบทและหลักการสำคัญแบบย่อ (รายละเอียดเพิ่มเติมอยู่ใน expander ที่ตั้งชื่อชัดเจน)
  2) ทดลองเปลี่ยนค่าที่จุด
  3) คำนวณโจทย์อิสระและเปิดดูวิธีทำ
"""

import streamlit as st
import sympy as sp

from utils.lesson_flow import render_callout, render_lesson_nav
from utils.decision_cases import render_practice
from utils.keypad import render_math_keypad
from utils.limit_solver import compute_limit_near, format_limit_case_feedback
from utils.math_render import (
    preview_math_expr,
    render_latex,
    render_steps,
    render_syntax_guide,
)
from utils.plotter import plot_limit_near, plot_limit_plotly, render_plotly_or_static
from utils.theme import render_hero

render_hero("ลิมิตเข้าใกล้จุด", "สำรวจค่าลิมิตสองด้านและการลู่เข้าเมื่อ x เข้าใกล้จุด a")

if "limit_expr" not in st.session_state:
    st.session_state["limit_expr"] = "(x**2 - 4)/(x - 2)"
if "limit_a_str" not in st.session_state:
    st.session_state["limit_a_str"] = "2"


def _set_target_point(val: str) -> None:
    st.session_state["limit_a_str"] = val


def _set_limit_preset(expr_val: str, a_val: str) -> None:
    st.session_state["limit_expr"] = expr_val
    st.session_state["limit_a_str"] = a_val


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
# 1) Key theorems and principles (displayed openly)
# ---------------------------------------------------------------------------
render_lesson_nav()
st.header("01 · เข้าใจแนวคิด", anchor="concept")
st.markdown("เมื่อ $x$ เข้าใกล้ $a$ จากทั้งสองด้าน ค่าของ $f(x)$ เข้าใกล้จำนวนเดียวกันหรือไม่")
st.latex(r"\lim_{x \to a} f(x) = L \iff \lim_{x \to a^-} f(x) = \lim_{x \to a^+} f(x) = L")

col_lim_hi1, col_lim_hi2 = st.columns(2)
with col_lim_hi1:
    render_callout(
        "concept",
        "ดูค่าใกล้จุด ไม่ใช่ค่าที่จุด",
        "ลิมิตพิจารณาแนวโน้มของ $f(x)$ เมื่อ $x$ เข้าใกล้ $a$ จากทั้งสองฝั่ง แม้ $f(a)$ จะไม่นิยามหรือถูกกำหนดค่าต่างออกไป ลิมิตก็ยังอาจมีค่าได้",
    )
with col_lim_hi2:
    render_callout(
        "caution",
        "อย่ารีบสรุปเมื่อได้รูป 0/0",
        "รูปแบบยังไม่กำหนด $\\frac{0}{0}$ ยังไม่ได้แปลว่าลิมิตหาค่าไม่ได้ ต้องจัดรูปก่อน แต่หากลิมิตซ้ายไม่เท่ากับลิมิตขวา หรือฟังก์ชันแกว่งกวัด ลิมิตสองด้านจึงจะหาค่าไม่ได้",
    )

with st.container(border=True):
    st.markdown("#### ลำดับการพิจารณาหาลิมิต 3 ขั้น")
    st.markdown(
        """
| ขั้นตอน | รูปแบบฟังก์ชัน | แนวทางการพิจารณาและคำนวณ |
| :---: | :--- | :--- |
| 1. ลองแทนค่าตรง | พหุนาม / ฟังก์ชันต่อเนื่อง ณ จุดนั้น | แทน $x = a$ ถ้าได้ค่าจริง $f(a) = L$ สรุปค่าลิมิตได้ทันที (เช่น พหุนาม, $\\sin x$, $\\cos x$ ซึ่งต่อเนื่องบน $\\mathbb{R}$) |
| 2. จัดรูปพีชคณิต | รูปแบบยังไม่กำหนด $\\frac{0}{0}$ | แยกตัวประกอบ, คูณสังยุค หรือใช้เอกลักษณ์ $\\lim_{x \\to 0} \\frac{\\sin x}{x} = 1$ |
| 3. แยกพิจารณาสองด้าน | ค่าสัมบูรณ์ / ตัวส่วนลู่เข้าศูนย์ | คำนวณลิมิตซ้าย ($x \\to a^-$) และลิมิตขวา ($x \\to a^+$) เพื่อดูเครื่องหมาย |
        """
    )
with st.expander("อ่านรายละเอียดทฤษฎี ข้อสังเกต และหัวใจสำคัญของการมีลิมิตสองด้าน", expanded=False):
    st.markdown(
        """
1. **ลองแทนค่าตรงก่อน:** แทน $x = a$ ใน $f(x)$ ถ้าได้ค่าจริง $f(a) = L$ สรุป $\\lim_{x \\to a} f(x) = L$ ทันที (ใช้ได้กับพหุนามและฟังก์ชันต่อเนื่อง ณ จุดนั้น)
2. **ถ้าแทนค่าแล้วติดรูปแบบยังไม่กำหนด $\\frac{0}{0}$:** ยังสรุปค่าไม่ได้ ต้องจัดรูปพีชคณิตก่อนแล้วแทนค่าใหม่ (ไม่ได้หมายความว่าค่าฟังก์ชันหาค่าไม่ได้เสมอไป) เช่น แยกตัวประกอบแล้วตัดทอน คูณสังยุค หรือใช้ $\\lim_{x \\to 0} \\frac{\\sin x}{x} = 1$
3. **เมื่อพฤติกรรมสองฝั่งของจุด a ทำงานต่างกัน:** จึงค่อยแยกพิจารณาลิมิตซ้าย ($x \\to a^-$) และขวา ($x \\to a^+$) เช่น กรณีค่าสัมบูรณ์ ฟังก์ชันแบ่งช่วง หรือกรณีตัวส่วนลู่เข้าศูนย์ (รูป $\\frac{c}{0}$ เมื่อ $c \\neq 0$) เพื่อดูเครื่องหมาย
        """
    )
    st.markdown("#### หัวใจสำคัญของการมีลิมิตสองด้าน")
    st.markdown(
        """
- **นิยามการมีลิมิต:** $\\lim_{x \\to a} f(x) = L$ มีค่าได้ ก็ต่อเมื่อ ลิมิตซ้ายเท่ากับลิมิตขวา
- **พฤติกรรมรอบจุด ไม่ใช่ที่จุด:** ลิมิตพิจารณาค่าที่ฟังก์ชัน **เข้าใกล้** เมื่อ $x$ เข้าใกล้ $a$ ไม่ได้ขึ้นกับว่าที่จุด $x = a$ ฟังก์ชันมีค่าหรือไม่ (ตรงจุดนั้นฟังก์ชันอาจไม่นิยาม แต่ลิมิตอาจหาค่าได้)
- **ลิมิตที่อนันต์ ($x \\to \\pm\\infty$):** ศึกษาแนวโน้มเมื่อ $x$ เพิ่มขึ้นหรือลดลงโดยไม่มีขอบเขต หากลู่เข้าหาค่าคงที่ $L$ เส้นตรง $y = L$ จะเป็นเส้นกำกับแนวนอน
        """
    )

st.divider()
# ---------------------------------------------------------------------------
st.header("02 · ลองคิดและทดลอง", anchor="practice")
render_practice("limit_approach")

st.divider()
st.header("03 · คำนวณและตรวจคำตอบ", anchor="calculate")
st.caption("เลือกตัวอย่างหรือกรอกโจทย์ของคุณเองได้ โดยไม่ต้องตอบกิจกรรมด้านบน")
st.caption("ตัวอย่างโจทย์")
col_pre1, col_pre2, col_pre3, col_pre4, col_pre5, col_pre6 = st.columns(6)
with col_pre1:
    st.button(
        "3x + 1 (x -> 2)",
        key="btn_lim_1",
        width="stretch",
        on_click=_set_limit_preset,
        args=("3*x + 1", "2"),
    )
with col_pre2:
    st.button(
        "(x² - 4)/(x - 2) (x -> 2)",
        key="btn_lim_2",
        width="stretch",
        on_click=_set_limit_preset,
        args=("(x**2 - 4)/(x - 2)", "2"),
    )
with col_pre3:
    st.button(
        "sin(x)/x (x -> 0)",
        key="btn_lim_3",
        width="stretch",
        on_click=_set_limit_preset,
        args=("sin(x)/x", "0"),
    )
with col_pre4:
    st.button(
        "1/x (x -> 0)",
        key="btn_lim_4",
        width="stretch",
        on_click=_set_limit_preset,
        args=("1/x", "0"),
    )
with col_pre5:
    st.button(
        "|x|/x (x -> 0)",
        key="btn_lim_5",
        width="stretch",
        on_click=_set_limit_preset,
        args=("abs(x)/x", "0"),
    )
with col_pre6:
    st.button(
        "(2x² + 1)/(3x² - 5) (x -> ∞)",
        key="btn_lim_6",
        width="stretch",
        on_click=_set_limit_preset,
        args=("(2*x**2 + 1)/(3*x**2 - 5)", "inf"),
    )

col_f, col_a = st.columns([2.4, 1.6])
with col_f:
    expr_input = st.text_input(
        "ฟังก์ชัน f(x)",
        placeholder="เช่น 3*x+1, (x**2-4)/(x-2), sin(x)/x, 1/x, abs(x)/x",
        key="limit_expr",
    )
    preview_math_expr(expr_input)
    render_syntax_guide()

with col_a:
    a_input = st.text_input(
        "จุดที่ x เข้าใกล้ a",
        placeholder="เช่น 2, 0, pi/2, e, inf, -inf",
        key="limit_a_str",
    )
    st.caption("จุดยอดนิยม:")
    r1_cols = st.columns(4)
    row1 = [("0", "0"), ("1", "1"), ("2", "2"), ("π", "pi")]
    for idx, (p_lbl, p_val) in enumerate(row1):
        with r1_cols[idx]:
            st.button(
                p_lbl,
                key=f"chip_a1_{idx}",
                width="stretch",
                on_click=_set_target_point,
                args=(p_val,),
            )

    r2_cols = st.columns(4)
    row2 = [("π/2", "pi/2"), ("e", "e"), ("∞", "inf"), ("-∞", "-inf")]
    for idx, (p_lbl, p_val) in enumerate(row2):
        with r2_cols[idx]:
            st.button(
                p_lbl,
                key=f"chip_a2_{idx}",
                width="stretch",
                on_click=_set_target_point,
                args=(p_val,),
            )

delta_val = 0.4

# Math Keypad Reusable Component
render_math_keypad(target_key="limit_expr", key_prefix="lim_kp", expanded=False)

if not expr_input.strip():
    st.info("กรุณาระบุฟังก์ชัน f(x) หรือคลิกเลือกตัวอย่างด้านบน")
else:
    res = compute_limit_near(expr_input, a_input)
    if res["ok"]:
        st.markdown("### ผลลัพธ์ลิมิต")
        col_m1, col_m2 = st.columns([1, 2])
        with col_m1:
            status = res.get("status")
            if status == "finite" and res["result"] is not None:
                l_str = f"{res['result']:.4f}"
            elif status == "infinite":
                inf_val = res.get("right_limit") if res.get("right_limit") in (sp.oo, -sp.oo) else res.get("left_limit")
                l_str = "-∞ (ลบอนันต์)" if inf_val == -sp.oo else "∞ (อนันต์)"
            elif status == "right_only":
                r_val = res.get("right_limit")
                if r_val == sp.oo:
                    l_str = "+∞ (ด้านขวา)"
                elif r_val == -sp.oo:
                    l_str = "-∞ (ด้านขวา)"
                elif res["result"] is not None:
                    l_str = f"{res['result']:.4f}"
                else:
                    l_str = "หาค่าไม่ได้"
            elif status == "left_only":
                l_val = res.get("left_limit")
                if l_val == sp.oo:
                    l_str = "+∞ (ด้านซ้าย)"
                elif l_val == -sp.oo:
                    l_str = "-∞ (ด้านซ้าย)"
                elif res["result"] is not None:
                    l_str = f"{res['result']:.4f}"
                else:
                    l_str = "หาค่าไม่ได้"
            elif status == "dne":
                l_str = "ลิมิตหาค่าไม่ได้"
            elif status == "unsupported":
                l_str = "ระบบยังตัดสินไม่ได้"
            else:
                lim_val = res["result"]
                l_str = f"{lim_val:.4f}" if lim_val is not None else "หาค่าไม่ได้"
            st.metric(label="ค่าลิมิต L", value=l_str)
        with col_m2:
            render_latex(res["latex"])

        # Concise summary per case (with limit value) placed near result
        feedback_kind, feedback_text = format_limit_case_feedback(res)
        if feedback_kind == "success":
            st.success(feedback_text)
        elif feedback_kind == "warning":
            st.warning(feedback_text)
        else:
            st.info(feedback_text)

        # Plot of limit approach
        st.markdown("### กราฟการเข้าใกล้ลิมิต")
        if res.get("restriction"):
            st.info("งดแสดงกราฟ เพราะรูปที่จัดแล้วอาจแสดงจุดที่อยู่นอกโดเมนเดิม")
        else:
            window = None
            if res.get("is_infinite"):
                positive = res["a_sp"] == sp.oo
                ranges = [(5, 50), (50, 200), (200, 500)]
                window = st.radio(
                    "ช่วงที่แสดงบนแกน $x$", ranges, horizontal=True,
                    format_func=lambda pair: f"${pair[0]}$ ถึง ${pair[1]}$" if positive
                    else f"$-{pair[1]}$ ถึง $-{pair[0]}$",
                    key="limit_tail_window",
                )
                direction = r"ขวาเมื่อ $x\to+\infty$" if positive else r"ซ้ายเมื่อ $x\to-\infty$"
                st.caption(f"อ่านกราฟไปทาง{direction} ลูกศรบอกทิศของ $x$ ไม่ใช่การเพิ่มหรือลดของ $f(x)$")
            verdict_kwargs = {
                "status": res.get("status"),
                "result": res.get("result"),
                "left_limit": res.get("left_limit"),
                "right_limit": res.get("right_limit"),
                "defined_at_point": res.get("defined_at_point"),
            }
            render_plotly_or_static(
                lambda: plot_limit_plotly(res["expr"], res["a_sp"], delta=delta_val, window=window, **verdict_kwargs),
                lambda: plot_limit_near(res["expr"], res["a_sp"], delta=delta_val, window=window, **verdict_kwargs),
            )

        # -------------------------------------------------------------
        # Worked solution: displayed openly
        # -------------------------------------------------------------
        with st.container(border=True):
            render_steps(res["steps"])
    else:
        st.error(res["error"])
