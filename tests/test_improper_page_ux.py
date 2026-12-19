from pathlib import Path
import pytest
from streamlit.testing.v1 import AppTest

PAGE = str(Path(__file__).parent.parent / "pages" / "improper_integrals.py")


def test_improper_page_divergent_banner():
    at = AppTest.from_file(PAGE, default_timeout=30)
    at.run()
    # Click Divergent preset: 1/x on [1, inf)
    at.button(key="pre_imp_2").click().run()
    assert not at.exception
    errors_text = " ".join(e.value for e in at.error)
    assert "ปริพันธ์ลู่ออก" in errors_text
    assert "ฟังก์ชันไม่เป็นจำนวนจริง" not in errors_text
    assert "ระบบยังคำนวณไม่ได้" not in errors_text


def test_improper_page_outside_domain_banner():
    at = AppTest.from_file(PAGE, default_timeout=30)
    at.run()
    # Click Outside Domain preset: 1/sqrt(x*(1-x)) on [2, 3]
    at.button(key="pre_imp_3").click().run()
    assert not at.exception
    warnings_text = " ".join(w.value for w in at.warning)
    assert "ฟังก์ชันไม่เป็นจำนวนจริงในช่วงที่กำหนด" in warnings_text
    # Must not claim it diverges
    errors_text = " ".join(e.value for e in at.error)
    assert "ปริพันธ์ลู่ออก" not in errors_text


def test_improper_page_unsupported_banner():
    at = AppTest.from_file(PAGE, default_timeout=30)
    at.run()
    # Set expression to x/(exp(x)-1) on [0, inf)
    at.text_input(key="improper_expr").input("x/(exp(x)-1)")
    at.text_input(key="improper_a_str").input("0")
    at.text_input(key="improper_b_str").input("inf")
    at.run()
    assert not at.exception
    info_text = " ".join(i.value for i in at.info)
    assert "ระบบยังคำนวณไม่ได้" in info_text
    # Critical rule: Must not claim it diverges just because it's unsupported!
    errors_text = " ".join(e.value for e in at.error)
    assert "ปริพันธ์ลู่ออก" not in errors_text


def test_improper_page_convergent_banner():
    at = AppTest.from_file(PAGE, default_timeout=30)
    at.run()
    # Default is 1/x**2 on [1, inf)
    assert not at.exception
    success_text = " ".join(s.value for s in at.success)
    assert "ปริพันธ์ลู่เข้า" in success_text
    md_text = " ".join(m.value for m in at.markdown)
    assert "(จากรายงาน)" not in md_text
    expander_labels = {e.label for e in at.expander}
    assert "ตารางสรุปหลักเกณฑ์การลู่เข้า" in md_text
    assert "ตารางสรุปหลักเกณฑ์การลู่เข้า" not in expander_labels
    assert "วิธีทำทีละขั้นตอน" in md_text
    assert "ดูวิธีทำทีละขั้นตอน" not in expander_labels


def test_u4_improper_page_reversed_bounds_not_unsupported_or_divergent():
    at = AppTest.from_file(PAGE, default_timeout=30)
    at.run()
    at.text_input(key="improper_expr").input("1/x**2")
    at.text_input(key="improper_a_str").input("3")
    at.text_input(key="improper_b_str").input("1")
    at.run()
    assert not at.exception
    warnings_text = " ".join(w.value for w in at.warning)
    all_alerts = " ".join([w.value for w in at.warning] + [e.value for e in at.error] + [i.value for i in at.info])
    assert "ขอบล่าง" in warnings_text and "ขอบบน" in warnings_text
    assert "ระบบยังคำนวณไม่ได้" not in all_alerts
    assert "ปริพันธ์ลู่ออก" not in all_alerts


def test_u4_improper_page_syntax_error_not_unsupported_or_divergent():
    at = AppTest.from_file(PAGE, default_timeout=30)
    at.run()
    at.text_input(key="improper_expr").input("1/(x-")
    at.text_input(key="improper_a_str").input("1")
    at.text_input(key="improper_b_str").input("inf")
    at.run()
    assert not at.exception
    errors_text = " ".join(e.value for e in at.error)
    assert "รูปแบบสมการไม่ถูกต้อง" in errors_text
    assert "ระบบยังคำนวณไม่ได้" not in errors_text
    assert "ปริพันธ์ลู่ออก" not in errors_text
