import streamlit as st


def render_lesson_nav():
    if st.query_params.get("cards") == "1":
        st.html("""
<style>
.lesson-jump[href="#concept"], #concept {--accent-paper:#FECDD3}
.lesson-jump[href="#practice"], #practice {--accent-paper:#FEF08A}
.lesson-jump[href="#calculate"], #calculate {--accent-paper:#BAE6FD}
nav a.lesson-jump {background:var(--accent-paper);box-shadow:2px 2px #18181b}
nav a.lesson-jump:is(:hover,:focus-visible) {background:white;outline:2px solid #18181b}
:is(#concept,#practice,#calculate) {
  background:linear-gradient(to right,var(--accent-paper) 0 10px,#fff 10px);
  border:2px solid #18181b;border-radius:12px;box-shadow:3px 3px #18181b;
  padding:10px 8px 10px 21px!important;margin:12px 4px 4px 0!important;
  width:calc(100% - 4px);box-sizing:border-box;
}
</style>
""")
    elif st.query_params.get("plain") == "1":
        st.html('<style>[data-testid="stMain"] {background: #FFF0F5 !important}</style>')
    st.html("""
<nav aria-label="ส่วนของบทเรียน" style="display:flex;gap:8px;flex-wrap:wrap">
<style>
:is(#concept,#practice,#calculate) {scroll-margin-top:5rem;font-size:clamp(20px,5.3vw,30px)!important;line-height:1.4}
.lesson-jump:focus {background:#fef08a}
.lesson-jump {display:flex;align-items:center;justify-content:center;flex:1;min-height:44px;
 border:2px solid #18181b;border-radius:10px;background:#fff;color:#18181b!important;
 font-weight:700;text-decoration:none!important;white-space:nowrap;font-size:clamp(14px,2vw,17px)}
.lesson-jump:hover,.lesson-jump:focus-visible {background:#fef08a;box-shadow:2px 2px #18181b}
</style>
<a class="lesson-jump" href="#concept">01 แนวคิด</a>
<a class="lesson-jump" href="#practice">02 ทดลอง</a>
<a class="lesson-jump" href="#calculate">03 คำนวณ</a>
</nav>
""")
