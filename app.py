import streamlit as st
from utils.theme import inject_css
from utils.theory import HIDDEN_LESSON_KEYS

st.set_page_config(
    page_title="Calculus Learning Sandbox",
    page_icon=":material/square_foot:",
    layout="wide",
)


def initialize_session_state() -> None:
    if "quiz_scores" not in st.session_state:
        st.session_state.quiz_scores = {}
    if "quiz_answers" not in st.session_state:
        st.session_state.quiz_answers = {}
    if "quiz_submitted" not in st.session_state:
        st.session_state.quiz_submitted = False


initialize_session_state()

# -----------------------------------------------------------------------------
# 1. System Overview
# -----------------------------------------------------------------------------
home_page = st.Page("pages/home.py", title="หน้าหลัก", icon=":material/home:")
lessons_page = st.Page("pages/lessons.py", title="ภาพรวมบทเรียนและทฤษฎี", icon=":material/menu_book:")

# -----------------------------------------------------------------------------
# 2. Learning Topics grouped into the three main areas
#    (filtered via shared HIDDEN_LESSON_KEYS in utils/theory.py)
# -----------------------------------------------------------------------------
LEARNING_TOPIC_PAGES = [
    ("limit", st.Page("pages/limit_approach.py", title="1. ลิมิต", icon=":material/adjust:")),
    ("tangent", st.Page("pages/tangent.py", title="2. เส้นสัมผัสและอนุพันธ์", icon=":material/trending_up:")),
    ("substitution", st.Page("pages/substitution.py", title="3. การหาปริพันธ์โดยการแทนตัวแปร", icon=":material/sync:")),
    ("by_parts", st.Page("pages/by_parts.py", title="4. การหาปริพันธ์ทีละส่วน", icon=":material/call_split:")),
    ("area_between", st.Page("pages/area_between.py", title="5. พื้นที่ระหว่างเส้นโค้ง", icon=":material/area_chart:")),
    ("improper", st.Page("pages/improper_integrals.py", title="6. ปริพันธ์ไม่ตรงแบบ", icon=":material/all_inclusive:")),
    ("riemann_sum", st.Page("pages/riemann.py", title="ผลรวมรีมันน์", icon=":material/bar_chart:")),
    ("volume", st.Page("pages/volume_revolution.py", title="ปริมาตรของรูปทรงตัน", icon=":material/rotate_right:")),
]
PAGES_BY_KEY = dict(LEARNING_TOPIC_PAGES)

# Three main areas shown as sidebar headings; sub-lesson order is preserved.
TOPIC_NAV_GROUPS = (
    ("ลิมิต", ("limit",)),
    ("อนุพันธ์", ("tangent",)),
    ("ปริพันธ์", ("substitution", "by_parts", "area_between", "improper", "riemann_sum", "volume")),
)

# -----------------------------------------------------------------------------
# 3. Tools & Assessment
# -----------------------------------------------------------------------------
solver_page = st.Page("pages/solver.py", title="เครื่องคิดเลขสัญลักษณ์ SymPy", icon=":material/calculate:")
quiz_page = st.Page("pages/quiz.py", title="แบบทดสอบความเข้าใจ (มีคำใบ้)", icon=":material/lightbulb:")
survey_page = st.Page("pages/survey.py", title="แบบประเมินความพึงพอใจ (SUS)", icon=":material/rate_review:")

# -----------------------------------------------------------------------------
# 4. System Info
# -----------------------------------------------------------------------------
history_page = st.Page("pages/history.py", title="ประวัติคะแนนในเซสชัน", icon=":material/history:")
help_page = st.Page("pages/help.py", title="คู่มือการใช้งานและโครงงาน", icon=":material/help:")
creators_page = st.Page("pages/creators.py", title="ประวัติคณะผู้จัดทำ", icon=":material/group:")

navigation_sections: dict[str, list[st.Page]] = {
    "ภาพรวมระบบ": [home_page, lessons_page],
}
for group_title, group_keys in TOPIC_NAV_GROUPS:
    group_pages = [
        PAGES_BY_KEY[key]
        for key in group_keys
        if key not in HIDDEN_LESSON_KEYS and key in PAGES_BY_KEY
    ]
    if group_pages:
        navigation_sections[group_title] = group_pages
navigation_sections["เครื่องมือและการประเมิน"] = [solver_page, quiz_page, survey_page]
navigation_sections["ข้อมูลโครงงาน"] = [history_page, help_page, creators_page]

pg = st.navigation(navigation_sections, position="sidebar")

inject_css()

pg.run()
