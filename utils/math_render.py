"""
Math rendering helpers for Streamlit (native KaTeX).

Streamlit rules:
- st.latex(expr): display math; expr must be pure LaTeX (no $...$, no Thai)
- st.markdown(text with $...$ or $$...$$): KaTeX via built-in engine
- unsafe_allow_html=True: KaTeX does not execute in raw HTML
- widget labels / selectbox options: do not support KaTeX; use Unicode instead

Pattern referenced from stat-distribution-solver/modules/math_render.py
"""

from __future__ import annotations

import html
import re
from typing import Optional

import streamlit as st

STEP_BADGE_PALETTE: tuple[tuple[str, str, str, str], ...] = (
    ("#FDA4AF", "#881337", "#FB7185", "#FFF1F2"),  # Coral Pink
    ("#7DD3FC", "#0C4A6E", "#0284C7", "#F0F9FF"),  # Electric Sky
    ("#FDE047", "#713F12", "#CA8A04", "#FEFCE8"),  # Sunny Gold
    ("#D8B4FE", "#581C87", "#9333EA", "#FAF5FF"),  # Vivid Lavender
    ("#FDBA74", "#7C2D12", "#EA580C", "#FFF7ED"),  # Tangerine Peach
)
STEP_SUMMARY_STYLE: tuple[str, str, str, str] = (
    "#6EE7B7", "#064E3B", "#059669", "#ECFDF5",  # Vibrant Emerald for final/summary step
)

_THAI_RE = re.compile(r"[\u0e00-\u0e7f]")
_WRAPPED_DISPLAY = re.compile(r"^\s*\$\$(.*)\$\$\s*$", re.DOTALL)
_WRAPPED_INLINE = re.compile(r"^\s*\$(.*)\$\s*$", re.DOTALL)


def format_inverse_trig(text: str) -> str:
    """Format inverse trigonometric functions and natural logarithm (\\log -> \\ln) to standard textbook notation."""
    if not text:
        return text
    # 0. Convert \log to \ln for natural logarithm
    s = re.sub(r"\\log(?![a-zA-Z0-9_])", r"\\ln", text)
    # 1. Handle \operatorname{asin}, \operatorname{acos}, \operatorname{atan}
    s = re.sub(r"\\operatorname\{a(sin|cos|tan)\}", r"\\arc\1", s)
    s = re.sub(r"\\operatorname\{arc(cot|sec|csc)\}", r"\\arc\1", s)
    # 2. Handle commands without leading backslash followed by parentheses e.g. asin(...) or asin{...}
    s = re.sub(r"(?<![a-zA-Z\\])a(sin|cos|tan)(?=\s*[\(\{\[_0-9]|\b)", r"\\arc\1", s)
    return s

_MATH_MACROS = [
    r"\\pi", r"\\infty", r"\\pm", r"\\mp", r"\\alpha", r"\\beta", r"\\gamma", 
    r"\\theta", r"\\lambda", r"\\mu", r"\\sigma", r"\\tau", r"\\phi", r"\\omega",
    r"\\Delta"
]
_MACROS_PATTERN = "|".join(_MATH_MACROS)

_BARE_LATEX_RE = re.compile(
    r"(\$\$.*?\$\$|\$.*?\$|"
    r"\\frac\{[^{}]*\}\{[^{}]*\}(?:\^[\w+-]+)?|"
    r"\\sqrt\{[^{}]*\}(?:\^[\w+-]+)?|"
    rf"(?:{_MACROS_PATTERN})(?![a-zA-Z])(?:\^[\w+-]+)?)"
)


def auto_wrap_bare_latex(text: str) -> str:
    """Wrap bare LaTeX commands or symbols not enclosed in $...$ so KaTeX can render them."""
    if not text or "\\" not in text:
        return text

    def replace_fn(match):
        token = match.group(0)
        if token.startswith("$"):
            return token
        return f"${token}$"

    return _BARE_LATEX_RE.sub(replace_fn, text)


def has_thai(text: str, *, ignore_latex_text: bool = False) -> bool:
    if not text:
        return False
    if ignore_latex_text:
        text = re.sub(r"\\text\{[^{}]*\}", "", text)
    return bool(_THAI_RE.search(text))


def strip_math_delimiters(expr: str) -> str:
    """Remove outer $...$ or $$...$$ if the whole string is wrapped."""
    s = format_inverse_trig((expr or "").strip())
    m = _WRAPPED_DISPLAY.match(s)
    if m:
        return m.group(1).strip()
    m = _WRAPPED_INLINE.match(s)
    if m and s.count("$") == 2:
        return m.group(1).strip()
    return s


def is_pure_latex(expr: str) -> bool:
    """True if string looks like pure LaTeX (safe for st.latex)."""
    s = (expr or "").strip()
    if not s or has_thai(s, ignore_latex_text=True):
        return False
    if "$" in s:
        return False
    return ("\\" in s) or any(ch in s for ch in "=^_{}()[]")


def format_math_spacing(text: str) -> str:
    """Format spacing before and after math equations ($...$ or $$...$$) when adjacent to Thai text and wrap bare symbols."""
    if not text:
        return text
    # 0. Convert inverse trig functions and wrap bare LaTeX symbols
    text = format_inverse_trig(text)
    text = auto_wrap_bare_latex(text)
    if not has_thai(text):
        return text
    # 1. Thai character adjacent to opening $ (insert space)
    s = re.sub(r"([\u0e00-\u0e7f])(\$+)", r"\1 \2", text)
    # 2. Closing $ adjacent to Thai character (insert space)
    s = re.sub(r"(\$+)([\u0e00-\u0e7f])", r"\1 \2", s)
    return s


_MATH_SCROLL_CSS = """
<style>
[data-testid="stVerticalBlock"],
[data-testid="stVerticalBlockBorderWrapper"],
[data-testid="stElementContainer"],
[data-testid="stMarkdownContainer"] {
    min-width: 0 !important;
    max-width: 100% !important;
}
[data-testid="stMarkdownContainer"]:has(table) {
    overflow-x: auto !important;
    -webkit-overflow-scrolling: touch !important;
}
[data-testid="stLatex"],
.stLatex {
    width: 100% !important;
    max-width: 100% !important;
    min-width: 0 !important;
    overflow-x: auto !important;
    overflow-y: visible !important;
    -webkit-overflow-scrolling: touch !important;
}
.katex-display {
    display: block !important;
    width: 100% !important;
    max-width: 100% !important;
    min-width: 0 !important;
    margin: 0.45rem 0 !important;
    padding: 0.75rem 0.2rem 0.5rem 0.2rem !important;
    box-sizing: border-box !important;
    overflow-x: auto !important;
    overflow-y: visible !important;
    -webkit-overflow-scrolling: touch !important;
    scrollbar-width: thin !important;
    scrollbar-color: #71717A transparent !important;
    background-color: transparent !important;
    background-image: none !important;
    border: none !important;
    border-radius: 0 !important;
    box-shadow: none !important;
}
.katex-display > .katex {
    display: inline-block !important;
    min-width: 100% !important;
    text-align: center !important;
    white-space: nowrap !important;
}
.katex-display::-webkit-scrollbar {
    height: 6px !important;
}
.katex-display::-webkit-scrollbar-track {
    background: #F4F4F5 !important;
    border-radius: 999px !important;
}
.katex-display::-webkit-scrollbar-thumb {
    background: #71717A !important;
    border-radius: 999px !important;
}
.math-scroll-cue {
    display: none;
    font-size: 0.78rem;
    color: #52525B;
    text-align: left;
    margin-top: -0.2rem;
    margin-bottom: 0.4rem;
}
@media (max-width: 768px) {
    .math-scroll-cue {
        display: block;
    }
}
[data-testid="stVerticalBlockBorderWrapper"]:has(.worked-solution-banner),
[data-testid="stVerticalBlock"] [data-testid="stVerticalBlock"]:has(> [data-testid="stElementContainer"] .worked-solution-banner) {
    background-color: #FFFFFF !important;
    border: 2.5px solid #18181B !important;
    border-top: 8px solid #06B6D4 !important;
    border-radius: 16px !important;
    box-shadow: 5px 5px 0px #18181B !important;
    padding: 1.25rem !important;
}
</style>
"""


def _ensure_math_scroll_css() -> None:
    """Inject responsive scrollable math-frame CSS once per Streamlit script run."""
    st.markdown(_MATH_SCROLL_CSS, unsafe_allow_html=True)


def _render_display_latex(core: str) -> None:
    """Render a display LaTeX block inside a scrollable frame with a narrow-screen scroll cue when long."""
    try:
        st.latex(core)
    except Exception:
        st.markdown(f"$${core}$$")
    if len(core) >= 55:
        st.markdown(
            '<div class="math-scroll-cue">เลื่อนซ้าย-ขวาภายในกรอบสมการเพื่ออ่านให้ครบ</div>',
            unsafe_allow_html=True,
        )


def render_latex(expr: str, *, label: Optional[str] = None) -> None:
    """Render pure LaTeX with st.latex; fall back to markdown if mixed."""
    if expr is None:
        return
    s = str(expr).strip()
    if not s:
        return
    _ensure_math_scroll_css()
    if label:
        st.markdown(f"**{label}**")

    if "$" in s:
        st.markdown(format_math_spacing(s))
        return

    if has_thai(s, ignore_latex_text=True):
        st.markdown(format_math_spacing(s))
        return

    core = strip_math_delimiters(s)
    _render_display_latex(core)


def _step_badge_colors(step_index: int, total_steps: int, title_text: str) -> tuple[str, str, str, str]:
    """Return (pill_bg, pill_ink, bar_color, tint_bg) for a worked-solution step."""
    if total_steps > 1 and (step_index == total_steps or "สรุป" in title_text):
        return STEP_SUMMARY_STYLE
    return STEP_BADGE_PALETTE[(step_index - 1) % len(STEP_BADGE_PALETTE)]


def _render_steps_header(title: str) -> None:
    """Render a vibrant Bauhaus header ribbon for worked solutions."""
    clean_heading = re.sub(r"^#+\s*", "", title).strip() or "วิธีทำทีละขั้นตอน"
    safe_heading = html.escape(clean_heading)
    st.markdown(
        f"""
        <div class="worked-solution-banner" style="display:flex;align-items:center;gap:10px;flex-wrap:wrap;background:linear-gradient(90deg,#CFFAFE 0%,#ECFEFF 55%,#FFFFFF 100%);border:2px solid #18181B;border-left:8px solid #0891B2;border-radius:12px;padding:9px 14px;margin-bottom:14px;box-shadow:3px 3px 0px #18181B;">
            <span style="background-color:#22D3EE;color:#083344;border:1.5px solid #18181B;border-radius:8px;padding:2px 10px;font-size:12.5px;font-weight:800;box-shadow:1.5px 1.5px 0px #18181B;">วิธีทำ</span>
            <span style="font-size:18px;font-weight:800;color:#18181B;">{safe_heading}</span>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _render_step_heading(i: int, total_steps: int, title_text: str = "") -> None:
    """Render a vibrant color-coded Bauhaus pill header for an individual step."""
    pill_bg, pill_ink, bar_color, tint_bg = _step_badge_colors(i, total_steps, title_text)
    has_math_markup = "$" in title_text or "\\" in title_text
    if title_text and not has_math_markup:
        safe_title = html.escape(format_math_spacing(title_text))
        st.markdown(
            f"""
            <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap;background-color:{tint_bg};border-left:5px solid {bar_color};border-radius:0 10px 10px 0;padding:6px 12px;margin:12px 0 6px 0;">
                <span style="background-color:{pill_bg};color:{pill_ink};border:1.5px solid #18181B;border-radius:7px;padding:2px 9px;font-size:12.5px;font-weight:800;box-shadow:1.5px 1.5px 0px #18181B;">ขั้นที่ {i}</span>
                <span style="font-size:15.5px;font-weight:700;color:#18181B;">{safe_title}</span>
            </div>
            """,
            unsafe_allow_html=True,
        )
    else:
        st.markdown(
            f"""
            <div style="display:flex;align-items:center;gap:8px;background-color:{tint_bg};border-left:5px solid {bar_color};border-radius:0 10px 10px 0;padding:5px 12px;margin:12px 0 4px 0;">
                <span style="background-color:{pill_bg};color:{pill_ink};border:1.5px solid #18181B;border-radius:7px;padding:2px 9px;font-size:12.5px;font-weight:800;box-shadow:1.5px 1.5px 0px #18181B;">ขั้นที่ {i}</span>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if title_text:
            st.markdown(f"**{format_math_spacing(title_text)}**")


def _render_single_step(i: int, step, total_steps: int = 1) -> None:
    """Render an individual step item."""
    if isinstance(step, dict):
        raw_title = step.get("title", f"ขั้นตอนที่ {i}")
        clean_title = re.sub(r"^(?:ขั้น(?:ตอน)?ที่\s*\d+\s*[:.]?\s*)", "", raw_title).strip() or raw_title
        latex_expr = step.get("latex", "")
        desc = step.get("desc", "")
        _render_step_heading(i, total_steps, clean_title)
        if desc:
            st.markdown(format_math_spacing(desc))
        if latex_expr:
            core_lex = strip_math_delimiters(latex_expr)
            if is_pure_latex(core_lex):
                _render_display_latex(core_lex)
            else:
                st.markdown(format_math_spacing(latex_expr))
        return

    s = str(step).strip()
    if not s:
        return

    # Strip step prefix to avoid redundant numbering like "Step 2: Step 1"
    clean_s = re.sub(r"^(?:ขั้น(?:ตอน)?ที่\s*\d+\s*[:.]?\s*)", "", s).strip()

    # Check format "Thai description: LaTeX equation"
    if ":" in clean_s:
        parts = clean_s.split(":", 1)
        title_text = parts[0].strip()
        math_part = parts[1].strip()

        _render_step_heading(i, total_steps, title_text)

        # If multi-line, separate markdown explanations from LaTeX equations
        if "\n" in math_part:
            sub_lines = [line.strip() for line in math_part.split("\n") if line.strip()]
            for sub_line in sub_lines:
                core_sub = strip_math_delimiters(sub_line)
                if has_thai(core_sub, ignore_latex_text=True) or not is_pure_latex(core_sub):
                    st.markdown(format_math_spacing(sub_line))
                elif core_sub:
                    _render_display_latex(core_sub)
        else:
            core_math = strip_math_delimiters(math_part)

            # If containing Thai outside \text{} or not pure LaTeX, always render as markdown
            if has_thai(core_math, ignore_latex_text=True) or not is_pure_latex(core_math):
                st.markdown(format_math_spacing(math_part))
            elif core_math:
                _render_display_latex(core_math)
    else:
        # Case without colon (:)
        if "$" in clean_s:
            _render_step_heading(i, total_steps)
            st.markdown(format_math_spacing(clean_s))
        elif is_pure_latex(clean_s) or ("\\" in clean_s) or ("=" in clean_s):
            _render_step_heading(i, total_steps)
            _render_display_latex(strip_math_delimiters(clean_s))
        else:
            _render_step_heading(i, total_steps, clean_s)


def render_steps(steps, title: Optional[str] = "### วิธีทำทีละขั้นตอน") -> None:
    """Render step-by-step worked solutions cleanly using st.latex and KaTeX."""
    if not steps:
        return

    _ensure_math_scroll_css()
    if title:
        _render_steps_header(title)

    valid_steps = [s for s in steps if s]
    total_steps = len(valid_steps)
    for i, step in enumerate(valid_steps, 1):
        _render_single_step(i, step, total_steps=total_steps)


def preview_math_expr(expr_str: str, label: str = "สมการที่ระบบเข้าใจ", var_name: Optional[str] = None) -> bool:
    """Live preview of parsed LaTeX equation with syntax validation feedback."""
    clean = (expr_str or "").strip()
    if not clean:
        return False
    try:
        import sympy as sp
        from sympy.parsing.sympy_parser import (
            convert_xor,
            implicit_multiplication_application,
            parse_expr,
            standard_transformations,
        )
        from utils.sympy_solver import LOCAL_MATH_DICT, _get_variable, sanitize_math_input

        sanitized = sanitize_math_input(clean)
        transformations = standard_transformations + (
            implicit_multiplication_application,
            convert_xor,
        )
        parsed = parse_expr(sanitized, transformations=transformations, local_dict=LOCAL_MATH_DICT)
        if not isinstance(parsed, sp.Basic):
            raise ValueError("Invalid math expression")
        latex_str = format_inverse_trig(sp.latex(parsed, inv_trig_style="full", ln_notation=True))

        # Define function names e.g. f(x), g(x), R(x), r(x)
        if var_name is None:
            if "g(x)" in label:
                var_name = "g"
            elif "R(x)" in label:
                var_name = "R"
            elif "r(x)" in label:
                var_name = "r"
            else:
                var_name = "f"

        indep_var = _get_variable(parsed).name
        st.caption(f"{label}:")
        st.latex(f"{var_name}({indep_var}) = {latex_str}")
        return True
    except Exception:
        st.caption("[คำแนะนำ] ตรวจสอบวงเล็บและรูปแบบฟังก์ชัน เช่น x^2, 2x, sin(x), e^x, sqrt(x), ln(x), arctan(x)")
        return False


def render_syntax_guide() -> None:
    """Render beginner-friendly mathematical input syntax guidance expander."""
    with st.expander("คำแนะนำการป้อนสมการ (สำหรับผู้เริ่มต้น)", expanded=False):
        st.markdown(
            """
            * **ยกกำลัง:** พิมพ์ `x^2` หรือ `x**2` (เช่น `x^3 - 2x`)
            * **การคูณ:** พิมพ์ `2x` หรือ `2*x` (ระบบรองรับการละเครื่องหมายคูณ)
            * **เอกซ์โพเนนเชียล:** พิมพ์ `e^x` หรือ `exp(x)`
            * **ลอการิทึมธรรมชาติ:** พิมพ์ `ln(x)` หรือ `log(x)`
            * **สแควร์รูท:** พิมพ์ `sqrt(x)` (เช่น `sqrt(x^2 + 1)`)
            * **ฟังก์ชันตรีโกณมิติ:** พิมพ์ `sin(x)`, `cos(x)`, `tan(x)`
            * **ฟังก์ชันตรีโกณมิติผกผัน:** พิมพ์ `arcsin(x)` หรือ `asin(x)`, `arccos(x)` หรือ `acos(x)`, `arctan(x)` หรือ `atan(x)`
            * **เศษส่วน:** ให้ใส่วงเล็บกำกับ เช่น `1/(x+1)` หรือ `(x^2-4)/(x-2)`
            """
        )

