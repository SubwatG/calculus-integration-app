from pathlib import Path
from streamlit.testing.v1 import AppTest

PAGES_DIR = Path(__file__).resolve().parent.parent / "pages"
SUB_PAGE = str(PAGES_DIR / "substitution.py")


def test_substitution_page_initial_render():
    at = AppTest.from_file(SUB_PAGE)
    at.run(timeout=5)
    assert not at.exception
    assert len(at.title) >= 1 or len(at.markdown) >= 1


def test_substitution_preset_click_and_compute():
    at = AppTest.from_file(SUB_PAGE)
    at.run(timeout=5)
    assert not at.exception

    # Click first preset button
    btn_preset = at.button(key="pre_sub_1")
    assert btn_preset is not None
    btn_preset.click().run(timeout=5)
    assert not at.exception
    assert at.session_state.substitution_expr == "2x*sqrt(x^2+1)"

    # Click calculate button
    btn_calc = at.button(key="btn_substitution_calc")
    assert btn_calc is not None
    btn_calc.click().run(timeout=5)
    assert not at.exception


def test_substitution_decision_gate_radio():
    at = AppTest.from_file(SUB_PAGE)
    at.run(timeout=5)
    assert not at.exception
    # Initially no choice selected -> no success alert before selection
    assert len(at.success) == 0

    # Interact with radio for case 1 u-choice if present
    if at.radio(key="radio_u_case1"):
        r = at.radio(key="radio_u_case1")
        # Change selection to correct choice
        r.set_value(r.options[0]).run(timeout=5)
        assert not at.exception
        assert len(at.success) >= 1
        assert "ถูกต้องตามหลักการ" in at.success[0].value


def test_substitution_flags_special_functions_outside_the_syllabus():
    at = AppTest.from_file(SUB_PAGE, default_timeout=120)
    at.run()
    at.text_input(key="substitution_expr").set_value("exp(-x^2)")
    at.run()
    at.button(key="btn_substitution_calc").click()
    at.run()
    assert not at.exception
    messages = [info.value for info in at.info]
    assert any("ฟังก์ชันความคลาดเคลื่อน" in m and "นอกหลักสูตร" in m for m in messages)


def test_u3_user_u_input_starts_empty_and_resets_on_preset():
    at = AppTest.from_file(SUB_PAGE, default_timeout=30)
    at.run()
    assert not at.exception
    # U3: u input must start blank and check button disabled until user answers
    assert at.session_state["user_u_input"] == ""
    assert at.button(key="btn_check_u").disabled is True

    # Typing an answer enables the check button
    at.text_input(key="user_u_input").set_value("x^2+1").run()
    assert not at.exception
    assert at.button(key="btn_check_u").disabled is False

    # Switching to another preset must clear u input (never auto-fill the answer)
    at.button(key="pre_sub_2").click().run()
    assert not at.exception
    assert at.session_state["substitution_expr"] == "ln(x)/x"
    assert at.session_state["user_u_input"] == ""
    assert at.button(key="btn_check_u").disabled is True
