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


def _assert_no_raw_latex_in_markdown_calls(steps):
    """Render steps via render_steps and verify no markdown call leaks bare LaTeX commands."""
    import re

    md_texts = []
    latex_texts = []

    def _capture_md(text, **kwargs):
        if not kwargs.get("unsafe_allow_html"):
            md_texts.append(str(text))

    with patch("streamlit.markdown", side_effect=_capture_md), patch(
        "streamlit.latex", side_effect=lambda expr: latex_texts.append(str(expr))
    ):
        render_steps(steps)

    for text in md_texts:
        stripped = re.sub(r"\$\$.*?\$\$", "", text, flags=re.S)
        stripped = re.sub(r"\$.*?\$", "", stripped, flags=re.S)
        bare = re.findall(r"\\[a-zA-Z]+", stripped)
        assert not bare, f"Raw LaTeX leaked into markdown: {bare} in {text!r}"

    for expr in latex_texts:
        assert r"\\text{" not in expr, f"Double-escaped \\\\text found in st.latex: {expr!r}"


def test_limit_m7_and_oscillating_steps_render_without_raw_latex():
    """M7 domain-isolated/outside-domain and oscillating limit steps must not leak raw LaTeX."""
    from utils.limit_solver import compute_limit_near
    from utils.sympy_solver import compute_limit

    for expr, pt in [("sqrt(x)", "-1"), ("ln(x)", "-2"), ("sqrt(-x**2)", "0"), ("sin(1/x)", "0")]:
        res_near = compute_limit_near(expr, pt)
        assert res_near["ok"]
        _assert_no_raw_latex_in_markdown_calls(res_near["steps"])

    for expr, pt in [("sqrt(x)", -1), ("ln(x)", -2), ("sqrt(-x**2)", 0), ("sin(1/x)", 0), ("(2**x - 1)/x", 0)]:
        res_sym = compute_limit(expr, pt)
        assert res_sym["ok"]
        _assert_no_raw_latex_in_markdown_calls(res_sym["steps"])


def test_discontinuous_tangent_steps_render_without_raw_latex():
    """Piecewise/sign discontinuity steps from compute_tangent must delimit LaTeX cleanly."""
    from utils.tangent_solver import compute_tangent

    res = compute_tangent("sign(x)", 0.0)
    assert res["ok"]
    assert res["status"] == "non_differentiable"
    _assert_no_raw_latex_in_markdown_calls(res["steps"])


def test_extracted_case_feedback_helpers_in_utils():
    """Extracted limit and tangent case feedback helpers in utils/ behave consistently."""
    from utils.limit_solver import compute_limit_near, format_limit_case_feedback
    from utils.tangent_solver import (
        compute_tangent,
        format_tangent_case_feedback,
        format_tangent_slope,
    )

    level, text = format_limit_case_feedback(compute_limit_near("sqrt(x)", "-1"))
    assert level == "info"
    assert "ไม่นิยามบนระบบจำนวนจริง" in text

    assert format_tangent_slope(1e-6) == "1e-06"
    t_level, t_text = format_tangent_case_feedback(compute_tangent("x^2", 0.0))
    assert t_level == "info"
    assert "จุดนิ่ง" in t_text
