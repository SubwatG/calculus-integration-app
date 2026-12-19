"""pages/area_between.py : บทเรียน interactive: พื้นที่ระหว่างเส้นโค้ง (Area Between Curves)

คำนวณพื้นที่ปิดล้อมระหว่างสองฟังก์ชัน f(x) และ g(x) พร้อมวิเคราะห์จุดตัด แรเงากราฟแบบตอบสนอง และแสดงขั้นตอนวิธีทำ
"""

import streamlit as st

from utils.decision_cases import render_practice
from utils.lesson_flow import render_callout, render_lesson_nav
from utils.area_solver import compute_area_between, find_curve_intersections
from utils.keypad import render_math_keypad
from utils.math_render import preview_math_expr, render_latex, render_syntax_guide, render_steps
from utils.plotter import plot_area_between, plot_area_between_plotly, render_plotly_or_static
from utils.theme import inject_css, render_hero

inject_css()
render_hero("พื้นที่ระหว่างเส้นโค้ง", "วิเคราะห์จุดตัดและคำนวณพื้นที่ระหว่างเส้นโค้งสองเส้น")

if "area_f" not in st.session_state:
    st.session_state["area_f"] = "x"
if "area_g" not in st.session_state:
    st.session_state["area_g"] = "x**2"
if "area_a" not in st.session_state:
    st.session_state["area_a"] = 0.0
if "area_b" not in st.session_state:
    st.session_state["area_b"] = 1.0

# ---------------------------------------------------------------------------
# Concept Anchor & What to Observe
# ---------------------------------------------------------------------------
render_lesson_nav()
st.header("01 · เข้าใจแนวคิด", anchor="concept")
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
            ">หลักการสำคัญ</span>""",
            unsafe_allow_html=True,
        )
    with col_concept:
        st.markdown("#### พื้นที่ระหว่างเส้นโค้งสองเส้น")

    st.latex(r"A = \int_a^b [f(x) - g(x)]\,dx \quad \left(\text{โดยที่ } f(x) \ge g(x) \text{ บนช่วง } [a, b]\right)")

    st.markdown(
        r"""
| ขั้นตอน | การดำเนินการ | สิ่งที่ต้องสังเกต |
| :---: | :--- | :--- |
| 1. หาจุดตัด | แก้สมการ $f(x) = g(x)$ | เป็นขอบเขตธรรมชาติ หากสลับบนล่างต้องแบ่งช่วงย่อย |
| 2. เส้นบน ลบ เส้นล่าง | ตรวจสอบ $f(x) \ge g(x)$ | ความสูงของแถบเท่ากับค่าฟังก์ชันบนลบค่าฟังก์ชันล่าง จึงไม่ติดลบ |
| 3. คำนวณปริพันธ์ | หา $\int_a^b [f(x) - g(x)]\,dx$ | ได้ขนาดพื้นที่จริงที่ปิดล้อมระหว่างสองเส้นโค้ง |
        """
    )

col_area_hi1, col_area_hi2 = st.columns(2)
with col_area_hi1:
    render_callout(
        "tip",
        "เช็กตำแหน่งเส้นบนและเส้นล่างก่อนตั้งสูตร",
        r"ลองแทนจุดทดสอบภายในแต่ละช่วงย่อยเพื่อยืนยันว่าเส้นใดอยู่ด้านบน ความสูงของแถบแนวตั้งเท่ากับค่าฟังก์ชันเส้นบนลบค่าฟังก์ชันเส้นล่าง ($f(x) - g(x) \ge 0$) จึงไม่ติดลบเสมอ",
    )
with col_area_hi2:
    render_callout(
        "caution",
        "ระวังกราฟตัดกันกลางช่วง",
        r"หากเส้นโค้งทั้งสองตัดกันภายในช่วง $[a, b]$ และสลับตำแหน่งบน-ล่าง ต้องแบ่งช่วงการหาปริพันธ์ที่จุดตัด มิฉะนั้นพื้นที่บวกและลบจะหักล้างกัน",
    )

st.divider()
st.header("02 · ลองคิดและทดลอง", anchor="practice")
render_practice("area_between")

st.divider()
st.header("03 · คำนวณและตรวจคำตอบ", anchor="calculate")

st.markdown("**ตัวอย่างโจทย์:**")


def _set_area_preset(f_val: str, g_val: str, a_val: float, b_val: float) -> None:
    st.session_state["area_f"] = f_val
    st.session_state["area_g"] = g_val
    st.session_state["area_a"] = a_val
    st.session_state["area_b"] = b_val


def _apply_bounds(a_target: float, b_target: float) -> None:
    st.session_state["area_a"] = float(a_target)
    st.session_state["area_b"] = float(b_target)


p_cols = st.columns(4)
with p_cols[0]:
    st.button("$x$ และ $x^2$", key="pre_area_1", width="stretch", on_click=_set_area_preset, args=("x", "x**2", 0.0, 1.0))
with p_cols[1]:
    st.button("$2 - x^2$ และ $x^2$", key="pre_area_2", width="stretch", on_click=_set_area_preset, args=("2 - x**2", "x**2", -1.0, 1.0))
with p_cols[2]:
    st.button(r"$\cos(x)$ และ $x$", key="pre_area_3", width="stretch", on_click=_set_area_preset, args=("cos(x)", "x", 0.0, 1.6))
with p_cols[3]:
    st.button("$x^{1/3}$ และ $x$", key="pre_area_4", width="stretch", on_click=_set_area_preset, args=("x**(1/3)", "x", -1.0, 1.0))

col_f, col_g = st.columns(2)
with col_f:
    f_input = st.text_input(
        "เส้นโค้ง f(x)",
        key="area_f",
        placeholder="เช่น x, x**2, sin(x), x**(1/3)",
    )
    preview_math_expr(f_input, label="พรีวิว f(x)")
with col_g:
    g_input = st.text_input(
        "เส้นโค้ง g(x)",
        key="area_g",
        placeholder="เช่น x**2, x - 1, 0",
    )
    preview_math_expr(g_input, label="พรีวิว g(x)")

render_syntax_guide()

kp_col1, kp_col2 = st.columns(2)
with kp_col1:
    render_math_keypad(
        target_key="area_f",
        key_prefix="area_f_kp",
        title="แผงปุ่มลัดสัญลักษณ์คณิตศาสตร์ (พิมพ์ลงใน f(x))",
        expanded=False,
    )
with kp_col2:
    render_math_keypad(
        target_key="area_g",
        key_prefix="area_g_kp",
        title="แผงปุ่มลัดสัญลักษณ์คณิตศาสตร์ (พิมพ์ลงใน g(x))",
        expanded=False,
    )

# ---------------------------------------------------------------------------
# Step 1: Analyze intersection points before choosing integration interval
# ---------------------------------------------------------------------------
if f_input.strip() and g_input.strip():
    cur_a = st.session_state.get("area_a")
    cur_b = st.session_state.get("area_b")
    has_valid_bounds = (
        isinstance(cur_a, (int, float))
        and isinstance(cur_b, (int, float))
        and float(cur_a) < float(cur_b)
    )
    inter_res = find_curve_intersections(
        f_input,
        g_input,
        bounds=(float(cur_a), float(cur_b)) if has_valid_bounds else None,
    )

    with st.container(border=True):
        st.markdown("#### การวิเคราะห์จุดตัดของเส้นโค้ง ($f(x) = g(x)$)")
        if inter_res["ok"]:
            v = inter_res.get("variable", "x")
            count = inter_res.get("count", 0)
            roots = inter_res.get("roots", [])
            roots_latex = inter_res.get("roots_latex", [])

            if count == -1:
                st.info(inter_res.get("message", "เส้นโค้งทั้งสองทับกันพอดีทุกจุด (ไม่มีพื้นที่ปิดล้อมระหว่างเส้นโค้ง)"))
            elif inter_res.get("can_enclose_area") and inter_res.get("natural_bounds"):
                st.success(inter_res.get("message", f"พบจุดตัด {count} จุด: เส้นโค้งตัดกันและปิดล้อมพื้นที่จำกัดได้เอง"))

                # Shortcut buttons to select integration interval based on detected intersections
                nat_a, nat_b = inter_res["natural_bounds"]
                btn_cols = st.columns(min(max(len(roots), 1), 3))
                with btn_cols[0]:
                    st.button(
                        f"ใช้จุดตัดขอบนอก $[{roots_latex[0]}, {roots_latex[-1]}]$ เป็นช่วงการหาปริพันธ์",
                        key="btn_apply_all_intersections",
                        width="stretch",
                        on_click=_apply_bounds,
                        args=(nat_a, nat_b),
                    )

                if count > 2:
                    sub_intervals = inter_res.get("sub_intervals", [])
                    for idx, (sub_l, sub_r) in enumerate(sub_intervals[:2], start=1):
                        if idx < len(btn_cols):
                            with btn_cols[idx]:
                                st.button(
                                    f"ใช้ช่วงย่อยที่ {idx} $[{roots_latex[idx-1]}, {roots_latex[idx]}]$",
                                    key=f"btn_apply_sub_loop_{idx}",
                                    width="stretch",
                                    on_click=_apply_bounds,
                                    args=(sub_l, sub_r),
                                )
            elif has_valid_bounds:
                st.info(inter_res.get("message", f"ใช้ช่วงที่กำหนด [{cur_a:g}, {cur_b:g}] ในการคำนวณพื้นที่"))
            elif count == 1:
                st.warning(
                    inter_res.get(
                        "message",
                        f"พบจุดตัด 1 จุดที่ ${v} = {roots_latex[0]}$ เส้นโค้งไม่ได้ปิดล้อมพื้นที่จำกัดด้วยตัวเอง "
                        "กรุณากำหนดขอบเขต $a$ และ $b$ ด้านล่าง เพื่อคำนวณพื้นที่ในช่วงที่ต้องการ",
                    )
                )
            else:
                st.info(
                    inter_res.get(
                        "message",
                        "ไม่พบจุดตัดระหว่างเส้นโค้งทั้งสอง (กราฟไม่ตัดกัน) จึงไม่เกิดพื้นที่ปิดล้อมด้วยตัวเอง "
                        "กรุณากำหนดขอบเขต $a$ และ $b$ ด้านล่าง เพื่อหาพื้นที่ในช่วงที่สนใจ",
                    )
                )
        else:
            st.error(inter_res.get("error", "รูปแบบสมการไม่ถูกต้อง กรุณาตรวจสอบวงเล็บและสัญลักษณ์อีกครั้ง"))

# ---------------------------------------------------------------------------
# Step 2: Select or specify integration interval [a, b]
# ---------------------------------------------------------------------------
st.markdown("#### เลือกช่วงที่จะหาพื้นที่ $[a, b]$")
col_a, col_b = st.columns(2)
with col_a:
    a_val = st.number_input("ขอบล่าง a", key="area_a")
with col_b:
    b_val = st.number_input("ขอบบน b", key="area_b")

if not f_input.strip() or not g_input.strip():
    st.info("กรุณาระบุฟังก์ชัน f(x) และ g(x) หรือคลิกเลือกตัวอย่างด้านบน")
elif a_val >= b_val:
    st.warning("ขอบล่าง a ต้องน้อยกว่าขอบบน b (กรุณาปรับค่าขอบเขต)")
else:
    res = compute_area_between(f_input, g_input, a_val, b_val)
    if res["ok"]:
        v_name = res.get("variable", "x")
        if v_name != "x":
            st.info(f"ตรวจพบตัวแปร **${v_name}$**: ระบบคำนวณและวาดกราฟเทียบกับตัวแปร ${v_name}$ อัตโนมัติ")

        st.markdown("### ผลลัพธ์")
        render_latex(res["latex"])
        st.divider()

        st.markdown("### กราฟพื้นที่ระหว่างเส้นโค้ง")

        render_plotly_or_static(
            lambda: plot_area_between_plotly(
                res["f_expr"],
                res["g_expr"],
                a_val,
                b_val,
                crossings=res.get("crossings"),
            ),
            lambda: plot_area_between(res["f_expr"], res["g_expr"], a_val, b_val),
        )

        with st.container(border=True):
            render_steps(res["steps"], title="### ขั้นตอนการคำนวณอย่างละเอียด")
    else:
        st.error(res["error"])
