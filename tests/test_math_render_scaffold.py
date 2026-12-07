"""tests/test_math_render_scaffold.py

Unit tests for render_steps and active scaffolding accordion functionality in utils/math_render.py.
Ensures compliance with Learning Scaffold pedagogy and AGENTS.md rules.
"""

from unittest.mock import MagicMock, patch
import pytest
from utils.math_render import preview_math_expr, render_steps


def test_render_steps_empty():
    """Empty steps list should not call any Streamlit renderers."""
    with patch("streamlit.markdown") as mock_md, patch("streamlit.expander") as mock_exp:
        render_steps([])
        mock_md.assert_not_called()
        mock_exp.assert_not_called()


def test_render_steps_single_step():
    """Single step should render directly without an accordion expander."""
    steps = ["กำหนดโจทย์: $f(x) = x^2$"]
    with patch("streamlit.markdown") as mock_md, patch("streamlit.expander") as mock_exp:
        render_steps(steps, title="### วิธีทำทีละขั้นตอน")
        # Markdown title and step should be rendered
        assert mock_md.call_count >= 2
        mock_exp.assert_not_called()


def test_render_steps_renders_all_directly_without_expander():
    """All steps should render directly to markdown/latex without an expander dropdown."""
    steps = [
        "ขั้นที่ 1: กำหนดตัวแปร $u = x^2 + 1$",
        "ขั้นที่ 2: แทนค่าและตัดทอน $du = 2x dx$",
        "ขั้นที่ 3: สรุปผลลัพธ์ $\\int 2x\\sqrt{x^2+1} dx = \\frac{2}{3}(x^2+1)^{3/2} + C$",
    ]
    with patch("streamlit.markdown") as mock_md, patch("streamlit.expander") as mock_exp:
        render_steps(steps, title="### วิธีทำทีละขั้นตอน")
        # Ensure all steps are rendered directly
        assert mock_md.call_count >= 3
        # Ensure no expander or dropdown is used
        mock_exp.assert_not_called()


def test_preview_math_expr_supports_inverse_trig_and_variable_detection():
    """preview_math_expr should parse arctan(x) properly and show the detected variable."""
    with patch("streamlit.caption"), patch("streamlit.latex") as mock_latex:
        assert preview_math_expr("arctan(x)") is True
        rendered = mock_latex.call_args[0][0]
        assert r"\arctan" in rendered
        assert "a^{2}" not in rendered

    with patch("streamlit.caption"), patch("streamlit.latex") as mock_latex:
        assert preview_math_expr("t^2 + 1") is True
        rendered = mock_latex.call_args[0][0]
        assert rendered.startswith("f(t) =")


def test_preview_math_expr_blocks_unsafe_payload():
    """preview_math_expr must sanitize input before calling parse_expr."""
    with patch("streamlit.caption"), patch("streamlit.latex") as mock_latex:
        assert preview_math_expr("__import__('os').system('id')") is False
        mock_latex.assert_not_called()
