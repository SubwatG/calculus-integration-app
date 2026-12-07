"""tests/test_pages_apptest.py

Automated sanity checks for all Streamlit pages using Streamlit AppTest.
Ensures every page can mount and execute its default run without raising uncaught exceptions.
"""

from pathlib import Path
import pytest
from streamlit.testing.v1 import AppTest

PAGES_DIR = Path(__file__).resolve().parent.parent / "pages"
PAGE_FILES = sorted([str(p) for p in PAGES_DIR.glob("*.py") if p.is_file()])


@pytest.mark.parametrize("page_path", PAGE_FILES, ids=lambda p: Path(p).name)
def test_page_renders_without_exception(page_path: str):
    at = AppTest.from_file(page_path)
    at.run(timeout=5)
    assert not at.exception, f"Page {Path(page_path).name} raised exception: {at.exception}"


def test_quiz_reshuffle_button():
    quiz_page = PAGES_DIR / "quiz.py"
    at = AppTest.from_file(str(quiz_page))
    at.run(timeout=5)
    assert not at.exception

    # Test clicking reshuffle button
    btn_reshuffle = at.button(key="btn_reshuffle_now")
    assert btn_reshuffle is not None
    btn_reshuffle.click().run(timeout=5)
    assert not at.exception
    assert at.session_state.quiz_q_index == 0
    assert at.session_state.quiz_round >= 1


def test_riemann_preset_zero_integral_handles_none_error_pct():
    """Preset 2 (x^3 - 2x on [0, 2]) has exact integral = 0 (error_pct is None), should not crash st.metric."""
    riemann_page = PAGES_DIR / "riemann.py"
    at = AppTest.from_file(str(riemann_page))
    at.run(timeout=5)
    assert not at.exception

    # Click preset 2: x^3 - 2x
    btn_p2 = at.button(key="btn_pre_2")
    assert btn_p2 is not None
    btn_p2.click().run(timeout=5)
    assert not at.exception
    assert len(at.metric) >= 3


def test_solver_preset_variable_detection_clean():
    """Clicking preset in solver page updates solver_custom_var cleanly without widget conflict."""
    solver_page = PAGES_DIR / "solver.py"
    at = AppTest.from_file(str(solver_page))
    at.run(timeout=5)
    assert not at.exception
    assert at.session_state.solver_custom_var == "x"

    # Click first preset button
    btn_p = at.button(key="preset_int_0")
    if btn_p:
        btn_p.click().run(timeout=5)
        assert not at.exception
        assert at.session_state.solver_custom_var == "x"


def test_solver_limit_m7_outside_domain_vs_isolated_point():
    """Solver page distinguishes undefined-at-point (sqrt(x) at -1) from isolated point (sqrt(-x**2) at 0)."""
    solver_page = str(PAGES_DIR / "solver.py")

    at = AppTest.from_file(solver_page, default_timeout=30)
    at.session_state["solver_op"] = "ลิมิต"
    at.session_state["solver_expr"] = "sqrt(x)"
    at.session_state["limit_point"] = -1.0
    at.run(timeout=15)
    assert not at.exception
    md_text = "\n".join(m.value for m in at.markdown)
    assert "ไม่มีจุดอื่นในโดเมนจริง" not in md_text
    assert "ไม่นิยามบนระบบจำนวนจริงทั้งที่จุดเป้าหมาย" in md_text

    at2 = AppTest.from_file(solver_page, default_timeout=30)
    at2.session_state["solver_op"] = "ลิมิต"
    at2.session_state["solver_expr"] = "sqrt(-x**2)"
    at2.session_state["limit_point"] = 0.0
    at2.run(timeout=15)
    assert not at2.exception
    md_text2 = "\n".join(m.value for m in at2.markdown)
    assert "เฉพาะที่จุดเป้าหมายเท่านั้น" in md_text2


def test_solver_non_elementary_integral_shows_warning():
    """Solver page warns instead of printing unevaluated Integral(...) + C for x*tan(x)."""
    solver_page = str(PAGES_DIR / "solver.py")
    at = AppTest.from_file(solver_page, default_timeout=30)
    at.session_state["solver_op"] = "อินทิเกรต"
    at.session_state["solver_expr"] = "x*tan(x)"
    at.run(timeout=15)
    assert not at.exception
    assert any("ไม่มีปฏิยานุพันธ์ในรูปฟังก์ชันมูลฐาน" in w.value for w in at.warning)


def test_solver_log_abs_derivative_check_has_no_complex_re_im():
    """Solver explanation for 1/x must not leak re(x)/im(x) derivatives of Abs(x)."""
    solver_page = str(PAGES_DIR / "solver.py")
    at = AppTest.from_file(solver_page, default_timeout=30)
    at.session_state["solver_op"] = "อินทิเกรต"
    at.session_state["solver_expr"] = "1/x"
    at.run(timeout=15)
    assert not at.exception
    md_text = "\n".join(m.value for m in at.markdown)
    assert r"\operatorname{re}" not in md_text
    assert r"\operatorname{im}" not in md_text
    assert r"\frac{1}{x}" in md_text


def test_tangent_page_odd_root_negative_a_renders_without_plot_fallback():
    """Tangent page renders x**(1/3) at a=-1 cleanly without triggering plot fallback warning."""
    tangent_page = str(PAGES_DIR / "tangent.py")
    at = AppTest.from_file(tangent_page, default_timeout=30)
    at.session_state["tangent_expr"] = "x**(1/3)"
    at.session_state["tangent_a"] = -1.0
    at.run(timeout=15)
    assert not at.exception
    warn_text = "\n".join(w.value for w in at.warning)
    assert "แสดงผลกราฟ interactive ขัดข้อง" not in warn_text
    assert "ไม่สามารถวาดกราฟได้" not in warn_text


def test_area_between_shortcut_buttons_wrap_latex_roots():
    """Area shortcut buttons wrap LaTeX intersection bounds in $...$ so pi fractions render via KaTeX."""
    area_page = str(PAGES_DIR / "area_between.py")
    at = AppTest.from_file(area_page, default_timeout=30)
    at.session_state["area_f"] = "sin(x)"
    at.session_state["area_g"] = "cos(x)"
    at.session_state["area_a"] = 0.0
    at.session_state["area_b"] = 3.14
    at.run(timeout=15)
    assert not at.exception

    btn_all = at.button(key="btn_apply_all_intersections")
    assert btn_all is not None
    assert "$[" in btn_all.label and "]$" in btn_all.label
    assert r"\pi" in btn_all.label

    btn_sub = at.button(key="btn_apply_sub_loop_1")
    assert btn_sub is not None
    assert "$[" in btn_sub.label and "]$" in btn_sub.label


def test_solver_keypad_omits_infinity_button():
    """Solver expression keypad should not include an infinity button that injects into f(x)."""
    solver_page = str(PAGES_DIR / "solver.py")
    at = AppTest.from_file(solver_page, default_timeout=30)
    at.run(timeout=15)
    assert not at.exception
    button_labels = [b.label for b in at.button]
    assert "∞" not in button_labels


def test_home_balloons_trigger_once_per_perfect_score(monkeypatch):
    """Home page triggers balloons at most once per perfect score, not on every search rerun."""
    import streamlit as st

    balloon_calls: list[int] = []
    monkeypatch.setattr(st, "balloons", lambda: balloon_calls.append(1))

    home_page = str(PAGES_DIR / "home.py")
    at = AppTest.from_file(home_page, default_timeout=30)
    at.session_state["quiz_scores"] = {"limits": {"score": 10, "total": 10}}
    at.run(timeout=10)
    assert not at.exception
    assert len(balloon_calls) == 1

    # Typing into search triggers a rerun, which must not fire balloons again
    at.text_input(key="home_search").set_value("ลิมิต").run(timeout=10)
    assert not at.exception
    assert len(balloon_calls) == 1



