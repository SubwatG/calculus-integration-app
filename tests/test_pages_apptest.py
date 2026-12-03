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


