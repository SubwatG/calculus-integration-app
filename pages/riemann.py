"""
pages/riemann.py : บทเรียน interactive: พื้นที่ภายใต้เส้นโค้ง (Riemann Sum)

ตัวอย่างบทเรียน interactive สำหรับนักศึกษา project
โครงสร้างตาม blueprint จาก stat-distribution-solver:
  - Theory panel (ซ่อน/แสดงได้)
  - Widget ให้ผู้เรียนปรับค่า
  - Solver ทีละขั้น (LaTeX)
  - กราฟแสดงสี่เหลี่ยมรีมันน์
"""

import sympy as sp
import streamlit as st

from utils.math_render import preview_math_expr, render_latex, render_steps, render_syntax_guide
from utils.plotter import plot_riemann, plot_riemann_plotly
from utils.riemann_solver import METHODS, X, compute_riemann
from utils.theme import render_hero
from utils.theory import THEORY_CONTENT

render_hero("พื้นที่ภายใต้เส้นโค้ง", "สำรวจแนวคิดผลรวมรีมันน์ (Riemann Sum) แบบโต้ตอบ")

theory = THEORY_CONTENT["riemann_sum"]

# ---------------------------------------------------------------------------
# Concept Anchor & What to Observe
# ---------------------------------------------------------------------------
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
        st.markdown("**การประมาณพื้นที่ใต้กราฟสู่ค่าปริพันธ์จำกัดเขต**")

    st.latex(r"A = \lim_{n \to \infty} \sum_{i=1}^{n} f(x_i^*) \Delta x = \int_a^b f(x)\,dx \quad \left(\text{โดยที่ } \Delta x = \frac{b-a}{n}\right)")

    st.markdown(
        """
| หัวข้อสังเกต | พฤติกรรมทางคณิตศาสตร์ | ผลลัพธ์บนกราฟ |
| :---: | :--- | :--- |
| การลู่เข้า ($n \\to \\infty$) | เพิ่มจำนวนแท่งสี่เหลี่ยม $n$ | ช่องว่างส่วนเกิน/ส่วนขาดเล็กลงจนเข้าใกล้ค่าจริง |
| ทิศทางการประมาณ | ฟังก์ชันเพิ่ม ($f' > 0$) | ผลรวมซ้าย ($L_n$) ต่ำกว่าจริง, ผลรวมขวา ($R_n$) สูงกว่าจริง |
        """
    )

with st.expander("รายละเอียดทฤษฎี ข้อควรระวัง และการประยุกต์ใช้เพิ่มเติม", expanded=False):
    col_t1, col_t2 = st.columns(2)
    with col_t1:
        st.markdown("**เงื่อนไขการใช้งาน**")
        for item in theory["conditions"]:
            st.markdown(f"- {item}")
        st.markdown("**สมบัติสำคัญ**")
        for item in theory["properties"]:
            st.markdown(f"- {item}")
    with col_t2:
        st.markdown("**ข้อควรระวัง**")
        with st.container(border=True):
            for caution in theory["cautions"]:
                st.markdown(f"- {caution}")
        st.markdown("**การประยุกต์ใช้**")
        for item in theory["applications"]:
            st.markdown(f"- {item}")

st.divider()

# ---------------------------------------------------------------------------
# Input widgets
# ---------------------------------------------------------------------------
st.markdown("### ลองเล่นกับผลรวมรีมันน์")

if "riemann_expr" not in st.session_state:
    st.session_state["riemann_expr"] = "x^2"


def _set_riemann_preset(expr_val: str) -> None:
    st.session_state["riemann_expr"] = expr_val

st.caption("ตัวอย่างโจทย์ยอดนิยม:")
col_pre1, col_pre2, col_pre3, col_pre4 = st.columns(4)
with col_pre1:
    st.button("x^2", key="btn_pre_1", use_container_width=True, on_click=_set_riemann_preset, args=("x^2",))
with col_pre2:
    st.button("x^3 - 2x", key="btn_pre_2", use_container_width=True, on_click=_set_riemann_preset, args=("x^3 - 2x",))
with col_pre3:
    st.button("sin(x)", key="btn_pre_3", use_container_width=True, on_click=_set_riemann_preset, args=("sin(x)",))
with col_pre4:
    st.button("1/(x+1)", key="btn_pre_4", use_container_width=True, on_click=_set_riemann_preset, args=("1/(x+1)",))

col_f, col_m = st.columns([2, 1])
with col_f:
    expr_input = st.text_input(
        "ฟังก์ชัน f(x)",
        placeholder="เช่น x^2, sin(x), x^3 - 2x",
        key="riemann_expr",
    )
    preview_math_expr(expr_input)
    render_syntax_guide()
with col_m:
    method_label = st.selectbox(
        "วิธีคำนวณ",
        list(METHODS.keys()),
        format_func=lambda k: METHODS[k][0],
        key="riemann_method",
    )

from utils.keypad import render_math_keypad
render_math_keypad(target_key="riemann_expr", key_prefix="rie_kp", expanded=False)

col_a, col_b, col_n = st.columns(3)
with col_a:
    a_val = st.number_input("ขอบล่าง a", value=0.0, key="riemann_a")
with col_b:
    b_val = st.number_input("ขอบบน b", value=2.0, key="riemann_b")
with col_n:
    n_val = st.slider("จำนวนช่วง n", min_value=1, max_value=50, value=8, key="riemann_n")

# ---------------------------------------------------------------------------
# Real-time interactive calculation and display
# ---------------------------------------------------------------------------
if not expr_input.strip():
    st.info("กรุณาระบุฟังก์ชัน f(x) หรือคลิกเลือกตัวอย่างด้านบน")
else:
    res = compute_riemann(expr_input, a_val, b_val, n_val, method_label)

    if res["ok"]:
        v_name = res.get("variable", "x")
        if v_name != "x":
            st.info(f"ตรวจพบตัวแปร **${v_name}$**: ระบบคำนวณและวาดกราฟเทียบกับตัวแปร ${v_name}$ อัตโนมัติ")

        if res.get("has_negative_region") and res.get("negative_warning"):
            st.warning(f"พื้นที่คิดเครื่องหมาย: {res['negative_warning']}")

        comp = res.get("methods_comparison")
        if comp:
            st.markdown("#### การเปรียบเทียบ 3 วิธีกับค่าจริง")
            c1, c2, c3 = st.columns(3)
            with c1:
                left_d = comp.get("left", {})
                err_pct = left_d.get("error_pct")
                delta_str = f"{err_pct:+.2f}%" if err_pct is not None else None
                st.metric("จุดปลายขอบซ้าย", f"{left_d.get('val', 0):.4f}", delta_str)
            with c2:
                mid_d = comp.get("midpoint", {})
                err_pct = mid_d.get("error_pct")
                delta_str = f"{err_pct:+.2f}%" if err_pct is not None else None
                st.metric("จุดกึ่งกลาง", f"{mid_d.get('val', 0):.4f}", delta_str)
            with c3:
                right_d = comp.get("right", {})
                err_pct = right_d.get("error_pct")
                delta_str = f"{err_pct:+.2f}%" if err_pct is not None else None
                st.metric("จุดปลายขอบขวา", f"{right_d.get('val', 0):.4f}", delta_str)

        st.markdown("### ผลลัพธ์การประมาณค่า")
        render_latex(res["latex"])
        st.divider()

        # Plot (use parsed expr from solver to prevent undefined symbols)
        st.markdown("### กราฟผลบวกรีมันน์")
        try:
            expr = res["expr"]
            var_sym = sp.Symbol(v_name)
            exact = sp.integrate(expr, (var_sym, a_val, b_val))
            exact_val = float(exact) if getattr(exact, "is_number", False) and getattr(exact, "is_real", False) else None
            fig_plotly = plot_riemann_plotly(expr, a_val, b_val, n_val, method_label, exact_val)
            st.plotly_chart(fig_plotly, use_container_width=True, config={"scrollZoom": True, "displayModeBar": True})
        except Exception as e:
            st.warning("แสดงผลกราฟ interactive ขัดข้อง กำลังสลับไปใช้กราฟสำรอง")
            try:
                fig, _ = plot_riemann(expr, a_val, b_val, n_val, method_label, exact_val)
                st.pyplot(fig)
            except Exception as e2:
                st.warning(f"ไม่สามารถวาดกราฟได้: {e2}")

        st.divider()
        render_steps(res["steps"])
    else:
        st.error(res["error"])
