"""utils/decision_cases.py

Active Scaffolding decision cases data and renderer for calculus learning.
Extracts repetitive case study blocks from page files into clean, reusable structures.
"""

import json
from pathlib import Path
from typing import Any
import streamlit as st

from utils.practice_cases import CASES

PRACTICE_DATA_DIR = Path(__file__).resolve().parents[1] / "data" / "practice"
PRACTICE_DROPDOWN_LABEL = "เลือกกรณีศึกษาที่ต้องการเรียนรู้:"
PRACTICE_PROMPT_INFO = "โปรดเลือกแนวทางด้านบนเพื่อตรวจสอบความเข้าใจและรับผลป้อนกลับ"
TANGENT_FIRST_TITLE = "เส้นสัมผัสแนวนอนบอกอะไรได้บ้าง"

HINT_LEVEL_STYLES: tuple[tuple[str, str, str, str], ...] = (
    ("คำใบ้ที่ 1 · สังเกต", "#DBEAFE", "#1E3A8A", "#1D4ED8"),
    ("คำใบ้ที่ 2 · หลักการ", "#FEF08A", "#78350F", "#B45309"),
    ("คำใบ้ที่ 3 · เริ่มทำ", "#D1FAE5", "#065F46", "#047857"),
)

_PRACTICE_CARD_CSS = r"""
<style>
/* Solid opaque white card for the outer practice case container (Streamlit 1.67+) */
[data-testid="stVerticalBlockBorderWrapper"]:has(.practice-case-header),
[data-testid="stVerticalBlock"] [data-testid="stVerticalBlock"]:has(> [data-testid="stElementContainer"] .practice-case-header) {
    background-color: #FFFFFF !important;
    border: 2.5px solid #18181B !important;
    border-radius: 16px !important;
    box-shadow: 5px 5px 0px #18181B !important;
    padding: 1.25rem !important;
}

/* Problem prompt spotlight card inside practice activities */
[data-testid="stVerticalBlockBorderWrapper"]:has(.practice-problem-spotlight),
[data-testid="stVerticalBlock"] [data-testid="stVerticalBlock"]:has(> [data-testid="stElementContainer"] .practice-problem-spotlight) {
    background: linear-gradient(135deg, #E0F2FE 0%, #EEF2FF 100%) !important;
    border: 2.5px solid #18181B !important;
    border-left: 9px solid #2563EB !important;
    border-radius: 14px !important;
    box-shadow: 4px 4px 0px #18181B !important;
    padding: 1rem 1.15rem !important;
}

/* Worked solution reveal card inside practice activities */
[data-testid="stVerticalBlockBorderWrapper"]:has(.practice-solution-spotlight),
[data-testid="stVerticalBlock"] [data-testid="stVerticalBlock"]:has(> [data-testid="stElementContainer"] .practice-solution-spotlight) {
    background: linear-gradient(135deg, #D1FAE5 0%, #ECFDF5 100%) !important;
    border: 2.5px solid #18181B !important;
    border-left: 9px solid #059669 !important;
    border-radius: 14px !important;
    box-shadow: 4px 4px 0px #18181B !important;
    padding: 1rem 1.15rem !important;
}

/* Radio options styled as vibrant tactile Bauhaus cards */
div[data-testid="stRadio"] div[role="radiogroup"]:not([aria-orientation="horizontal"]) {
    display: flex !important;
    flex-direction: column !important;
    gap: 11px !important;
    margin-top: 8px !important;
    margin-bottom: 14px !important;
}
div[data-testid="stRadio"] div[role="radiogroup"]:not([aria-orientation="horizontal"]) > label {
    background-color: #FFFFFF !important;
    border: 2.5px solid #18181B !important;
    border-radius: 12px !important;
    box-shadow: 3.5px 3.5px 0px #18181B !important;
    padding: 13px 16px !important;
    margin: 0 !important;
    cursor: pointer !important;
    transition: all 0.12s ease-out !important;
    width: 100% !important;
    display: flex !important;
    align-items: center !important;
}
div[data-testid="stRadio"] div[role="radiogroup"]:not([aria-orientation="horizontal"]) > label:hover {
    background-color: #FDE047 !important;
    transform: translate(-2px, -2px) !important;
    box-shadow: 5px 5px 0px #18181B !important;
}
div[data-testid="stRadio"] div[role="radiogroup"]:not([aria-orientation="horizontal"]) > label:has(input:checked) {
    background-color: #BBF7D0 !important;
    border: 2.5px solid #18181B !important;
    border-left: 8px solid #059669 !important;
    box-shadow: 4px 4px 0px #18181B !important;
}
div[data-testid="stRadio"] div[role="radiogroup"]:not([aria-orientation="horizontal"]) > label p {
    font-family: "Mali", "Outfit", sans-serif !important;
    font-size: 1.02rem !important;
    font-weight: 600 !important;
    line-height: 1.45 !important;
    margin: 0 !important;
    color: #18181B !important;
}
</style>
"""


# =============================================================================
# 1. Integration by Substitution Cases (6 Cases)
# =============================================================================
SUBSTITUTION_CASES: list[dict[str, Any]] = [
    {
        "id": 1,
        "total": 6,
        "title": "ฟังก์ชันใต้กรณฑ์ยกกำลัง",
        "selector_title": "กรณีที่ 1: ฟังก์ชันใต้กรณฑ์ยกกำลัง (2x √(x² + 1))",
        "latex": r"\int 2x\sqrt{x^2+1} \, dx",
        "description": None,
        "question": "**ท่านจะเลือกกำหนดตัวแปร $u$ เป็นฟังก์ชันใด?**",
        "radio_label": "ท่านจะเลือกกำหนด u เป็นฟังก์ชันใด?",
        "radio_key": "radio_u_case1",
        "options": [
            "แนวทาง A: ให้ u = x² + 1 (ฟังก์ชันใต้กรณฑ์)",
            "แนวทาง B: ให้ u = 2x (ฟังก์ชันสัมประสิทธิ์ด้านนอก)",
            "แนวทาง C: ให้ u = x (ตัวแปรเดิม)",
        ],
        "feedbacks": {
            "แนวทาง A": {
                "type": "success",
                "message": r"**ถูกต้องตามหลักการ:** เมื่อเลือก $u = x^2 + 1$ จะได้ $du = 2x\,dx$ ซึ่งพจน์ $2x$ จะตัดทอนกับตัวคูณด้านหน้าหมดพอดี",
                "latex_ans": r"\int 2x\sqrt{x^2+1} \, dx = \frac{2}{3}(x^2+1)^{3/2} + C",
                "worked_steps": r"""
1. **กำหนดตัวแปรและหาอนุพันธ์:**
   $$u = x^2 + 1 \implies \frac{du}{dx} = 2x \implies dx = \frac{du}{2x}$$
2. **แทนค่าในโจทย์:**
   $$\int 2x\sqrt{x^2+1} \, dx = \int 2x \cdot \sqrt{u} \cdot \frac{du}{2x}$$
3. **ตัดทอนตัวแปรเดิม:**
   $$\int \sqrt{u} \, du = \int u^{1/2} \, du = \frac{2}{3}u^{3/2} + C$$
4. **แทนค่า $u$ กลับคืน:**
   $$= \frac{2}{3}(x^2+1)^{3/2} + C$$
""",
            },
            "แนวทาง B": {
                "type": "error",
                "message": r"**ยังไม่เหมาะสม:** หากเลือก $u = 2x$ จะได้ $du = 2dx$ ใต้กรณฑ์จะกลายเป็น $\sqrt{(u/2)^2+1}$ ซึ่งยังคงติดตัวแปร $u$ ซับซ้อนและตัดทอนไม่ได้",
            },
        },
        "default_feedback": {
            "type": "warning",
            "message": "**ไม่มีการเปลี่ยนแปลง:** การให้ $u = x$ เป็นเพียงการเปลี่ยนชื่อตัวแปร ไม่ได้ช่วยลดความซับซ้อนของโจทย์",
        },
    },
    {
        "id": 2,
        "total": 6,
        "title": "ฟังก์ชันตัวส่วนและลอการิทึม",
        "selector_title": "กรณีที่ 2: ฟังก์ชันตัวส่วนและลอการิทึม ((ln x) / x)",
        "latex": r"\int \frac{\ln x}{x} \, dx",
        "description": None,
        "question": "**ท่านจะเลือกกำหนดตัวแปร $u$ เป็นฟังก์ชันใด?**",
        "radio_label": "ท่านจะเลือกกำหนด u เป็นฟังก์ชันใด?",
        "radio_key": "radio_u_case2",
        "options": [
            "แนวทาง A: ให้ u = x (ตัวส่วน)",
            "แนวทาง B: ให้ u = ln(x) (ตัวเศษ)",
            "แนวทาง C: ให้ u = 1/x",
        ],
        "feedbacks": {
            "แนวทาง B": {
                "type": "success",
                "message": r"**ถูกต้องตามหลักการ:** อนุพันธ์ของ $\ln(x)$ คือ $\frac{1}{x}$ ซึ่งจะตัดกับตัวส่วน $x$ หายไปหมดพอดี",
                "latex_ans": r"\int \frac{\ln x}{x} \, dx = \frac{(\ln x)^2}{2} + C",
                "worked_steps": r"""
1. **กำหนดตัวแปรและหาอนุพันธ์:**
   $$u = \ln x \implies \frac{du}{dx} = \frac{1}{x} \implies dx = x\,du$$
2. **แทนค่าในโจทย์:**
   $$\int \frac{\ln x}{x} \, dx = \int \frac{u}{x} \cdot (x\,du)$$
3. **ตัดทอนตัวแปรเดิม:**
   $$\int u \, du = \frac{u^2}{2} + C$$
4. **แทนค่า $u$ กลับคืน:**
   $$= \frac{(\ln x)^2}{2} + C \quad (x > 0)$$
""",
            },
            "แนวทาง A": {
                "type": "warning",
                "message": r"**ไม่มีการเปลี่ยนแปลง:** ได้เพียง $\int \frac{\ln u}{u}\,du$ ซึ่งเหมือนโจทย์เดิม",
            },
        },
        "default_feedback": {
            "type": "error",
            "message": r"**รูปจะซับซ้อนขึ้น:** หากเลือก $u = 1/x$ จะได้ $du = -\frac{1}{x^2}\,dx$ ซึ่งทำให้ดีกรีตัวส่วนเพิ่มขึ้นเป็น $x^2$",
        },
    },
    {
        "id": 3,
        "total": 6,
        "title": "ฟังก์ชันตรีโกณมิติและเลขชี้กำลัง",
        "selector_title": "กรณีที่ 3: ฟังก์ชันตรีโกณมิติและเลขชี้กำลัง (cos(x) e^(sin x))",
        "latex": r"\int \cos(x) e^{\sin(x)} \, dx",
        "description": None,
        "question": "**ท่านจะเลือกกำหนดตัวแปร $u$ เป็นฟังก์ชันใด?**",
        "radio_label": "ท่านจะเลือกกำหนด u เป็นฟังก์ชันใด?",
        "radio_key": "radio_u_case3",
        "options": [
            "แนวทาง A: ให้ u = sin(x) (ฟังก์ชันภายในเลขชี้กำลัง)",
            "แนวทาง B: ให้ u = cos(x) (สัมประสิทธิ์ด้านหน้า)",
            "แนวทาง C: ให้ u = e^(sin x)",
        ],
        "feedbacks": {
            "แนวทาง A": {
                "type": "success",
                "message": r"**ถูกต้องตามหลักการ:** หาอนุพันธ์ของ $u = \sin(x)$ ได้ $du = \cos(x)\,dx$ ซึ่งตัดกับ $\cos(x)$ ด้านหน้าหมดพอดี",
                "latex_ans": r"\int \cos(x) e^{\sin(x)} \, dx = e^{\sin(x)} + C",
                "worked_steps": r"""
1. **กำหนดตัวแปรและหาอนุพันธ์:**
   $$u = \sin(x) \implies du = \cos(x)\,dx \implies dx = \frac{du}{\cos(x)}$$
2. **แทนค่าและตัดทอน:**
   $$\int \cos(x) e^u \cdot \frac{du}{\cos(x)} = \int e^u \, du = e^u + C$$
3. **แทนค่า $u$ กลับคืน:**
   $$= e^{\sin(x)} + C$$
""",
            },
            "แนวทาง C": {
                "type": "info",
                "message": r"**ทำได้เช่นกัน:** หากให้ $u = e^{\sin x} \implies du = e^{\sin x}\cos(x)dx$ จะได้ $\int 1\,du = u + C = e^{\sin x} + C$",
            },
        },
        "default_feedback": {
            "type": "error",
            "message": r"**ยังไม่เหมาะสม:** หาอนุพันธ์ของ $\cos(x)$ ได้ $-\sin(x)$ ซึ่งไม่สามารถตัดกับ $\sin(x)$ ที่ติดอยู่บนเลขชี้กำลังได้",
        },
    },
    {
        "id": 4,
        "total": 6,
        "title": "การจัดรูปพีชคณิตเสริมเมื่อยังเหลือตัวแปร x",
        "selector_title": "กรณีที่ 4: การจัดรูปพีชคณิตเสริมเมื่อยังเหลือตัวแปร x (x √(x + 1))",
        "latex": r"\int x\sqrt{x+1} \, dx",
        "description": None,
        "question": "**ท่านจะแก้ปัญหาตัวแปร $x$ ด้านหน้าที่เหลืออยู่อย่างไร?**",
        "radio_label": "ท่านจะแก้ปัญหาตัวแปร x ด้านหน้าที่เหลืออยู่อย่างไร?",
        "radio_key": "radio_u_case4",
        "options": [
            "แนวทาง A: แทน x = u - 1 แล้วคูณกระจายเข้าไปในวงเล็บ",
            "แนวทาง B: ดึง x ออกนอกปริพันธ์เลยเพราะเป็นตัวคูณ",
            "แนวทาง C: ถือว่าทำไม่ได้ด้วย u-Substitution ต้องเปลี่ยนไปใช้วิธีอื่นทันที",
            "แนวทาง D: ให้ u = √(x+1)",
        ],
        "feedbacks": {
            "แนวทาง B": {
                "type": "error",
                "message": r"**ข้อควรระวัง:** ห้ามดึงตัวแปรที่กำลังหาปริพันธ์ ($x$) ออกนอกเครื่องหมาย $\int$ ดึงได้เฉพาะค่าคงที่เท่านั้น",
            },
            "แนวทาง A": {
                "type": "success",
                "message": "**ถูกต้องตามหลักการ:** จัดรูป $x = u - 1$ แล้วคูณกระจาย $(u - 1)u^{1/2} = u^{3/2} - u^{1/2}$ ทำให้หาปริพันธ์ทีละพจน์ได้",
                "latex_ans": r"\int x\sqrt{x+1} \, dx = \frac{2}{5}(x+1)^{5/2} - \frac{2}{3}(x+1)^{3/2} + C",
                "worked_steps": r"""
1. **สลับรูปตัวแปร:**
   $$u = x + 1 \implies x = u - 1 \quad \text{และ} \quad dx = du$$
2. **แทนค่าลงในปริพันธ์:**
   $$\int x\sqrt{x+1}\,dx = \int (u - 1)\sqrt{u}\,du = \int (u - 1)u^{1/2}\,du$$
3. **คูณกระจายและหาปริพันธ์ทีละพจน์:**
   $$= \int (u^{3/2} - u^{1/2})\,du = \frac{2}{5}u^{5/2} - \frac{2}{3}u^{3/2} + C$$
4. **แทนค่า $u$ กลับคืน:**
   $$= \frac{2}{5}(x+1)^{5/2} - \frac{2}{3}(x+1)^{3/2} + C$$
""",
            },
            "แนวทาง D": {
                "type": "info",
                "message": r"**ทำได้เช่นกัน:** หากให้ $u = \sqrt{x+1} \implies u^2 = x+1$ จัดรูปเป็น $\int 2(u^4 - u^2)\,du$ ซึ่งได้ผลลัพธ์เดียวกัน",
            },
        },
        "default_feedback": {
            "type": "warning",
            "message": r"**ยังไม่ถูกต้อง:** โจทย์ข้อนี้ยังสามารถแก้ได้ด้วยการจัดรูปพีชคณิต $x = u - 1$",
        },
    },
    {
        "id": 5,
        "total": 6,
        "title": "ฟังก์ชันเศษส่วนและอนุพันธ์ของตัวส่วน",
        "selector_title": "กรณีที่ 5: ฟังก์ชันเศษส่วนและอนุพันธ์ของตัวส่วน (2x / (x² + 1))",
        "latex": r"\int \frac{2x}{x^2+1} \, dx",
        "description": None,
        "question": "**ท่านจะเลือกกำหนดตัวแปร $u$ เป็นฟังก์ชันใด?**",
        "radio_label": "ท่านจะเลือกกำหนด u เป็นฟังก์ชันใด?",
        "radio_key": "radio_u_case5",
        "options": [
            "แนวทาง A: ให้ u = x² + 1 (ตัวส่วนทั้งก้อน)",
            "แนวทาง B: ให้ u = 2x (ตัวเศษ)",
            "แนวทาง C: ให้ u = x",
        ],
        "feedbacks": {
            "แนวทาง A": {
                "type": "success",
                "message": r"**ถูกต้องตามหลักการ:** ตัวเศษ $2x$ คืออนุพันธ์ของตัวส่วนพอดี ได้รูปพื้นฐาน $\int \frac{1}{u}\,du = \ln|u| + C$",
                "latex_ans": r"\int \frac{2x}{x^2+1} \, dx = \ln(x^2+1) + C",
                "worked_steps": r"""
1. **กำหนดตัวแปรและหาอนุพันธ์:**
   $$u = x^2 + 1 \implies du = 2x\,dx \implies dx = \frac{du}{2x}$$
2. **แทนค่าลงในปริพันธ์และตัดทอน:**
   $$\int \frac{2x}{x^2+1}\,dx = \int \frac{2x}{u} \cdot \frac{du}{2x} = \int \frac{1}{u}\,du$$
3. **คำนวณปริพันธ์พื้นฐาน:**
   $$= \ln|u| + C = \ln(x^2+1) + C \quad (\text{เนื่องจาก } x^2+1 > 0 \text{ เสมอ})$$
""",
            },
            "แนวทาง B": {
                "type": "error",
                "message": "**ยังไม่เหมาะสม:** หากให้ $u = 2x$ จะได้ตัวส่วนเป็น $(u/2)^2+1$ ซึ่งยังคงเป็นเศษส่วนพีชคณิตและไม่ช่วยให้ง่ายขึ้น",
            },
        },
        "default_feedback": {
            "type": "warning",
            "message": "**ไม่มีการเปลี่ยนแปลง:** การให้ $u = x$ ไม่ได้ช่วยลดความซับซ้อนของฟังก์ชัน",
        },
    },
    {
        "id": 6,
        "total": 6,
        "title": "พหุนามยกกำลังและอนุพันธ์ภายใน",
        "selector_title": "กรณีที่ 6: พหุนามยกกำลังและอนุพันธ์ภายใน (3x² (x³ + 5)⁴)",
        "latex": r"\int 3x^2 (x^3+5)^4 \, dx",
        "description": None,
        "question": "**ท่านจะเลือกกำหนดตัวแปร $u$ เป็นฟังก์ชันใด?**",
        "radio_label": "ท่านจะเลือกกำหนด u เป็นฟังก์ชันใด?",
        "radio_key": "radio_u_case6",
        "options": [
            "แนวทาง A: ให้ u = x³ + 5 (ฟังก์ชันฐานในวงเล็บยกกำลัง)",
            "แนวทาง B: ให้ u = 3x² (สัมประสิทธิ์ด้านหน้า)",
            "แนวทาง C: ให้ u = (x³ + 5)⁴",
        ],
        "feedbacks": {
            "แนวทาง A": {
                "type": "success",
                "message": r"**ถูกต้องตามหลักการ:** หาอนุพันธ์ของฐาน $u = x^3 + 5$ ได้ $du = 3x^2\,dx$ ตัดกับ $3x^2$ ด้านหน้าหมด เหลือเพียง $\int u^4\,du$",
                "latex_ans": r"\int 3x^2 (x^3+5)^4 \, dx = \frac{(x^3+5)^5}{5} + C",
                "worked_steps": r"""
1. **กำหนดตัวแปรและหาอนุพันธ์:**
   $$u = x^3 + 5 \implies du = 3x^2\,dx \implies dx = \frac{du}{3x^2}$$
2. **แทนค่าและตัดทอน:**
   $$\int 3x^2(x^3+5)^4\,dx = \int 3x^2 \cdot u^4 \cdot \frac{du}{3x^2} = \int u^4\,du$$
3. **คำนวณปริพันธ์และแทนค่ากลับ:**
   $$= \frac{u^5}{5} + C = \frac{(x^3+5)^5}{5} + C$$
""",
            },
            "แนวทาง C": {
                "type": "error",
                "message": "**รูปจะซับซ้อนขึ้น:** ถ้าเลือก $u=(x^3+5)^4$ จะต้องหาอนุพันธ์ของกำลังซ้อน ซึ่งทำให้ย้อนกลับไปหารยากขึ้น",
            },
        },
        "default_feedback": {
            "type": "error",
            "message": "**ยังไม่เหมาะสม:** หาอนุพันธ์ของ $3x^2$ ได้ $6x$ ซึ่งไม่สามารถตัดทอนพจน์ $(x^3+5)^4$ ได้",
        },
    },
]


# =============================================================================
# 2. Integration by Parts Cases (6 Cases)
# =============================================================================
BY_PARTS_CASES: list[dict[str, Any]] = [
    {
        "id": 1,
        "total": 6,
        "title": "พหุนามคูณกับเอกซ์โพเนนเชียล",
        "selector_title": "กรณีที่ 1: พหุนามคูณกับเอกซ์โพเนนเชียล",
        "latex": r"\int x e^x \, dx",
        "description": "โจทย์ข้อนี้เกิดจากฟังก์ชันพีชคณิต ($A$: $x$) คูณกับเอกซ์โพเนนเชียล ($E$: $e^x$)",
        "question": "**เลือก $u$ และ $dv$ อย่างไรให้ปริพันธ์ที่เหลือง่ายขึ้น**",
        "radio_label": "ตามแนวทาง LIATE ท่านควรเลือก u และ dv อย่างไร?",
        "radio_key": "radio_parts_case1",
        "hints": (
            'ตัวประกอบใดเป็นพหุนาม',
            'เมื่อหาอนุพันธ์ของพหุนามที่ไม่คงตัว ดีกรีจะลดลง',
            'ลองเปรียบเทียบ $v\\,du$ ของทั้งสองวิธีเมื่อ $v=e^x$ และเมื่อ $v=x^2/2$',
        ),
        "options": [
            r"แนวทางที่ 1: ให้ $u = x$ และ $dv = e^x\,dx$",
            r"แนวทางที่ 2: ให้ $u = e^x$ และ $dv = x\,dx$",
        ],
        "feedbacks": {
            "แนวทางที่ 1": {
                "type": "success",
                "message": "**ถูกต้องตามหลักการ:** อนุพันธ์ของ $x$ คือ $1$ จึงเหลือเพียงปริพันธ์ของ $e^x$",
                "latex_ans": r"\int x e^x \, dx = e^x(x - 1) + C",
                "worked_steps": r"""
**1. เลือกส่วนที่จะหาอนุพันธ์**

เลือก $u=x$ เพราะเมื่อหาอนุพันธ์แล้วจะเหลือค่าคงตัว

$$u=x,\qquad du=dx$$

**2. หาปฏิยานุพันธ์ของส่วนที่เหลือ**

$$dv=e^x\,dx,\qquad v=e^x$$

**3. แทนค่าในสูตรการหาปริพันธ์ทีละส่วน**

$$\int u\,dv=uv-\int v\,du$$

$$\int xe^x\,dx=xe^x-\int e^x\,dx$$

**4. หาปริพันธ์แล้วดึงตัวประกอบร่วม**

$$xe^x-e^x+C=e^x(x-1)+C$$
""",
            },
        },
        "default_feedback": {
            "type": "warning",
            "message": r"วิธีนี้ใช้ได้ แต่ $v=x^2/2$ ทำให้เหลือ $\int (x^2/2)e^x\,dx$ ลองสลับบทบาทเพื่อลดดีกรี",
        },
    },
    {
        "id": 2,
        "total": 6,
        "title": "ฟังก์ชันเดี่ยว (ln x)",
        "selector_title": "กรณีที่ 2: ฟังก์ชันเดี่ยวที่หาอนุพันธ์ง่ายแต่หาปริพันธ์ยาก",
        "latex": r"\int \ln(x) \, dx",
        "description": None,
        "question": r"**ตามแนวทาง LIATE ท่านควรแบ่งบทบาท $u$ และ $dv$ อย่างไรสำหรับ $\int \ln(x) \cdot 1 \, dx$?**",
        "radio_label": "ท่านจะแบ่งบทบาทอย่างไร?",
        "radio_key": "radio_parts_case2",
        "hints": (
            'เขียนลอการิทึมเป็นผลคูณกับหนึ่ง',
            'เลือกส่วนที่หาอนุพันธ์แล้วตัดกับอีกตัวประกอบได้',
            'ลองคูณ $x$ กับ $1/x$ เมื่อ $x>0$',
        ),
        "options": [
            r"แนวทางที่ 1: ให้ $u = 1$ และ $dv = \ln x\,dx$",
            r"แนวทางที่ 2: ให้ $u = \ln x$ และ $dv =\,dx$",
        ],
        "feedbacks": {
            "แนวทางที่ 2": {
                "type": "success",
                "message": r"**ถูกต้องตามหลักการ:** เมื่อ $x>0$ อนุพันธ์ของ $\ln x$ คือ $1/x$ เมื่อคูณกับ $v=x$ จึงได้ $1$",
                "latex_ans": r"\int \ln(x) \, dx = x(\ln x - 1) + C",
                "worked_steps": r"""
1. **กำหนดส่วนประกอบ:**
   * $u = \ln(x) \implies du = \frac{1}{x} dx$ (เปลี่ยนลอการิทึมเป็นเศษส่วนพีชคณิต)
   * $dv = dx \implies v = x$
2. **แทนในสูตร By Parts:**
   $$\int \ln(x) \, dx = (\ln x)(x) - \int x \cdot \frac{1}{x} \, dx = x \ln(x) - \int 1 \, dx$$
3. **สรุปผลลัพธ์:**
   $$= x \ln(x) - x + C = x(\ln x - 1) + C \quad (x > 0)$$
""",
            },
        },
        "default_feedback": {
            "type": "warning",
            "message": r"**ทางตัน:** หากเลือก $dv = \ln(x) dx$ ท่านจะต้องหา $v = \int \ln(x) dx$ ซึ่งก็คือโจทย์ตั้งต้นนั่นเอง",
        },
    },
    {
        "id": 3,
        "total": 6,
        "title": "พหุนามดีกรีสูงกว่า 1",
        "selector_title": "กรณีที่ 3: ลดดีกรีของพหุนามทีละขั้น",
        "latex": r"\int x^2 e^x \, dx",
        "description": None,
        "question": "**ขั้นตอนการลดรูปพหุนามควรเป็นอย่างไร?**",
        "radio_label": "ขั้นตอนการลดรูปควรเป็นอย่างไร?",
        "radio_key": "radio_parts_case3",
        "hints": (
            'พิจารณาดีกรีของพหุนาม',
            'หาอนุพันธ์ของพหุนามซ้ำเพื่อลดดีกรี',
            'เริ่มจากอนุพันธ์ของ $x^2$ แล้วหาอนุพันธ์อีกครั้ง',
        ),
        "options": [
            "แนวทาง A: ลดจาก $x^2$ เป็น $2x$ แล้วลดเป็น $2$ ในรอบถัดไป",
            "แนวทาง B: สลับ $u$ และ $dv$ ในรอบที่สอง เพื่อความรวดเร็ว",
        ],
        "feedbacks": {
            "แนวทาง A": {
                "type": "success",
                "message": r"**ถูกต้องตามหลักการ (ลดทอนดีกรีแบบต่อเนื่อง):** พหุนามดีกรี 2 ต้องทำ 2 รอบ ($x^2 \to 2x \to 2$) จนกระทั่งเหลือปริพันธ์พื้นฐาน",
                "latex_ans": r"\int x^2 e^x \, dx = e^x(x^2 - 2x + 2) + C",
                "worked_steps": r"""
1. **รอบที่ 1:** ให้ $u = x^2 \implies du = 2x dx$, $dv = e^x dx \implies v = e^x$
   $$\int x^2 e^x dx = x^2 e^x - 2\int x e^x dx$$
2. **รอบที่ 2 (ทำซ้ำกับก้อน $\int x e^x dx$):** ให้ $u = x \implies du = dx$, $dv = e^x dx \implies v = e^x$
   $$\int x e^x dx = x e^x - e^x$$
3. **ประกอบผลลัพธ์:**
   $$\int x^2 e^x dx = x^2 e^x - 2(x e^x - e^x) + C = e^x(x^2 - 2x + 2) + C$$
""",
            },
        },
        "default_feedback": {
            "type": "warning",
            "message": "**ข้อควรระวัง:** การสลับบทบาท $u$ และ $dv$ ในรอบถัดไปจะทำให้พจน์ตัดทอนกันหมดกลายเป็น $0 = 0$",
        },
    },
    {
        "id": 4,
        "total": 6,
        "title": "ปริพันธ์ที่ย้อนกลับมาในรูปเดิม (Cyclic Integration)",
        "selector_title": "กรณีที่ 4: ปริพันธ์ที่ย้อนกลับมาในรูปเดิม",
        "latex": r"I = \int e^x \cos(x) \, dx",
        "description": None,
        "question": "**ท่านจะเริ่มต้นกำหนด $u$ และ $dv$ รอบแรกอย่างไร?**",
        "radio_label": "ท่านจะเริ่มต้นกำหนด u และ dv รอบแรกอย่างไร?",
        "radio_key": "radio_parts_case4",
        "hints": (
            'ทั้งสองตัวประกอบยังคงมีตัวแปรหลังหาอนุพันธ์',
            'เลือกบทบาทให้สอดคล้องกันทั้งสองรอบ',
            'ถ้ารอบแรกหาอนุพันธ์ของ $e^x$ รอบสองให้ทำเช่นเดิม',
        ),
        "options": [
            r"แนวทางที่ 1: กำหนด $u = \cos x$ และ $dv = e^x\,dx$ (แล้วทำรอบสองให้สอดคล้องกัน)",
            r"แนวทางที่ 2: กำหนด $u = e^x$ และ $dv = \cos x\,dx$ (แล้วทำรอบสองให้สอดคล้องกัน)",
            r"แนวทางที่ 3: รอบแรกเลือก $u = \cos x$ แต่รอบสองเลือก $u=e^x$",
        ],
        "feedbacks": {
            "แนวทางที่ 3": {
                "type": "warning",
                "message": "**ข้อควรระวัง:** หากรอบแรกกำหนดฟังก์ชันหนึ่งเป็น $u$ แต่รอบที่สองสลับกลับมา ผลลัพธ์จะหักล้างกันกลายเป็น $I = I$ หรือ $0 = 0$",
            },
        },
        "default_feedback": {
            "type": "success",
            "message": r"**ถูกต้องตามหลักการ (Cyclic By Parts):** ทั้ง $e^x$ และ $\cos(x)$ วนกลับมารูปเดิม ทำ By Parts 2 รอบแล้วย้ายข้างสมการทางพีชคณิตเพื่อหาคำตอบ",
            "latex_ans": r"\int e^x \cos(x) \, dx = \frac{e^x(\sin x + \cos x)}{2} + C",
            "worked_steps": r"""
1. **รอบที่ 1 ($u = e^x, dv = \cos(x) dx$):**
   $$u = e^x \implies du = e^x dx, \quad dv = \cos(x) dx \implies v = \sin(x)$$
   $$I = e^x \sin(x) - \int e^x \sin(x) \, dx$$
2. **รอบที่ 2 (ทำ By Parts ซ้ำกับ $\int e^x \sin x dx$ โดยคงบทบาทเดิม):**
   $$u = e^x \implies du = e^x dx, \quad dv = \sin(x) dx \implies v = -\cos(x)$$
   $$\int e^x \sin(x) \, dx = -e^x \cos(x) - \int (-e^x \cos x) \, dx = -e^x \cos(x) + I$$
3. **นำผลรอบที่ 2 แทนกลับในสมการแรกแล้วย้ายข้าง:**
   $$I = e^x \sin(x) - \left[ -e^x \cos(x) + I \right] = e^x \sin(x) + e^x \cos(x) - I$$
   $$2I = e^x(\sin x + \cos x) \implies I = \frac{e^x}{2}(\sin x + \cos x) + C$$
""",
        },
    },
    {
        "id": 5,
        "total": 6,
        "title": "พีชคณิตคูณกับตรีโกณมิติ",
        "selector_title": "กรณีที่ 5: พีชคณิตคูณกับฟังก์ชันตรีโกณมิติ",
        "latex": r"\int x \sin(x) \, dx",
        "description": None,
        "question": "**เลือก $u$ และ $dv$ อย่างไรให้ปริพันธ์ที่เหลือง่ายขึ้น**",
        "radio_label": "ท่านจะเลือกกำหนด u และ dv อย่างไร?",
        "radio_key": "radio_parts_case5",
        "hints": (
            'ตัวประกอบใดหาอนุพันธ์แล้วได้ค่าคงตัว',
            'เปรียบเทียบดีกรีของพหุนามที่เหลือ',
            'ลองหาปฏิยานุพันธ์ของไซน์แล้วตรวจเครื่องหมาย',
        ),
        "options": [
            r"แนวทางที่ 1: ให้ $u = x$ และ $dv = \sin x\,dx$",
            r"แนวทางที่ 2: ให้ $u = \sin x$ และ $dv = x\,dx$",
        ],
        "feedbacks": {
            "แนวทางที่ 1": {
                "type": "success",
                "message": r"**ถูกต้องตามแนวทาง LIATE (A มาก่อน T):** เลือก $u = x$ ทำให้หาอนุพันธ์ได้ $du = dx$ ดีกรีลดลง ส่วน $\sin(x)$ หาปริพันธ์ได้ $-\cos(x)$",
                "latex_ans": r"\int x \sin(x) \, dx = -x\cos(x) + \sin(x) + C",
                "worked_steps": r"""
1. **กำหนดตัวแปรและหาอนุพันธ์/ปฏิยานุพันธ์:**
   * $u = x \implies du = dx$
   * $dv = \sin(x)dx \implies v = -\cos(x)$
2. **แทนค่าในสูตร By Parts:**
   $$\int x\sin(x)\,dx = (x)(-\cos x) - \int (-\cos x)\,dx = -x\cos(x) + \int \cos(x)\,dx$$
3. **คำนวณผลลัพธ์สุดท้าย:**
   $$= -x\cos(x) + \sin(x) + C$$
""",
            },
        },
        "default_feedback": {
            "type": "warning",
            "message": r"วิธีนี้ใช้ได้ แต่เหลือ $\int (x^2/2)\cos x\,dx$ ลองเลือกให้พหุนามมีดีกรีลดลง",
        },
    },
    {
        "id": 6,
        "total": 6,
        "title": "พีชคณิตคูณกับลอการิทึม",
        "selector_title": "กรณีที่ 6: พีชคณิตคูณกับลอการิทึม",
        "latex": r"\int x \ln(x) \, dx",
        "description": None,
        "question": "**ตามแนวทาง LIATE ท่านควรเลือก $u$ เป็นฟังก์ชันใด?**",
        "radio_label": "ตามแนวทาง LIATE ท่านควรเลือก u เป็นฟังก์ชันใด?",
        "radio_key": "radio_parts_case6",
        "hints": (
            'พิจารณาลอการิทึมเมื่อ $x>0$',
            'อนุพันธ์ของลอการิทึมช่วยลดกำลังของอีกตัวประกอบ',
            'ลองคูณ $x^2/2$ กับ $1/x$',
        ),
        "options": [
            r"แนวทางที่ 1: ให้ $u = \ln x$ และ $dv = x\,dx$",
            r"แนวทางที่ 2: ให้ $u = x$ และ $dv = \ln x\,dx$",
        ],
        "feedbacks": {
            "แนวทางที่ 1": {
                "type": "success",
                "message": r"**ถูกต้องตามหลักการ:** เมื่อ $x>0$ เลือก $u=\ln x$ จะได้ $du=dx/x$ ซึ่งช่วยลดกำลังของ $x$ ในปริพันธ์ที่เหลือ",
                "latex_ans": r"\int x \ln(x) \, dx = \frac{x^2}{4}(2\ln x - 1) + C",
                "worked_steps": r"""
1. **กำหนดตัวแปรและหาอนุพันธ์:**
   * $u = \ln(x) \implies du = \frac{1}{x}dx$
   * $dv = x dx \implies v = \frac{x^2}{2}$
2. **แทนค่าลงในสูตร By Parts:**
   $$\int x\ln(x)\,dx = (\ln x)\left(\frac{x^2}{2}\right) - \int \frac{x^2}{2} \cdot \frac{1}{x}\,dx = \frac{x^2\ln x}{2} - \frac{1}{2}\int x\,dx$$
3. **คำนวณผลลัพธ์สุดท้าย:**
   $$= \frac{x^2\ln x}{2} - \frac{x^2}{4} + C = \frac{x^2}{4}(2\ln x - 1) + C$$
""",
            },
        },
        "default_feedback": {
            "type": "warning",
            "message": r"วิธีนี้ใช้ได้ แต่ต้องหาปฏิยานุพันธ์ของ $\ln x$ ก่อน ลองเปลี่ยนบทบาทให้ลอการิทึมอยู่ในส่วนที่หาอนุพันธ์",
        },
    },
]


# =============================================================================
# 3. Decision Case Renderer
# =============================================================================

def inject_practice_card_css() -> None:
    """Inject tactile Bauhaus option-card styling for vertical practice radios."""
    st.markdown(_PRACTICE_CARD_CSS, unsafe_allow_html=True)


def format_practice_option(index: int, title: str) -> str:
    """Format a practice dropdown label consistently across all six chapters."""
    return f"กรณีที่ {index + 1}: {title}"


def load_practice_cases(topic: str, practice_dir: Path | None = None) -> list[dict[str, Any]]:
    """Return all practice cases for a topic (built-in case plus JSON cases)."""
    base_dir = practice_dir if practice_dir is not None else PRACTICE_DATA_DIR
    path = base_dir / f"{topic}.json"
    extra: list[dict[str, Any]] = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    if topic == "tangent":
        return [{"title": TANGENT_FIRST_TITLE, "builtin_tangent": True}, *extra]
    if topic in CASES:
        return [CASES[topic], *extra]
    return extra


def _render_case_header(case_number: int, total: int, subtitle: str) -> None:
    """Render the vibrant tactile Bauhaus case-study badge header."""
    badge_text = f"กรณีศึกษาที่ {case_number} / {total}"
    st.markdown(
        f"""
        <div class="practice-case-header" style="display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap; margin-bottom: 12px; padding-bottom: 8px; border-bottom: 2px dashed #18181B33;">
            <span style="background-color: #FDE047; border: 2px solid #18181B; border-radius: 8px; padding: 3px 12px; font-size: 13.5px; font-weight: 800; color: #18181B; box-shadow: 2.5px 2.5px 0px #18181B;">{badge_text}</span>
            <span style="background-color: #FCE7F3; border: 1.5px solid #18181B; border-radius: 8px; padding: 3px 11px; font-size: 13px; font-weight: 700; color: #831843;">{subtitle}</span>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _render_problem_spotlight(prompt_md: str | None = None, *, latex_expr: str | None = None) -> None:
    """Highlight the problem statement inside a vibrant Sky-Indigo Bauhaus box."""
    with st.container(border=True):
        st.markdown(
            """
            <div class="practice-problem-spotlight" style="display:flex;align-items:center;gap:8px;margin-bottom:6px;">
                <span style="background-color:#93C5FD;color:#1E3A8A;border:1.5px solid #18181B;border-radius:7px;padding:2px 10px;font-size:12.5px;font-weight:800;box-shadow:1.5px 1.5px 0px #18181B;">โจทย์สถานการณ์</span>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if latex_expr:
            st.latex(latex_expr)
        if prompt_md:
            st.markdown(prompt_md)


def _render_question_banner(question_md: str, step_number: int | None = None) -> None:
    """Highlight an interactive question prompt with a vivid Coral-Peach badge."""
    tag = f"คำถามที่ {step_number}" if step_number is not None else "คำถามชวนคิด"
    st.markdown(
        f"""
        <div style="display:flex;align-items:center;gap:8px;margin-top:12px;margin-bottom:4px;">
            <span style="background-color:#FDBA74;color:#7C2D12;border:1.5px solid #18181B;border-radius:7px;padding:2px 10px;font-size:12.5px;font-weight:800;box-shadow:1.5px 1.5px 0px #18181B;">{tag}</span>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.markdown(question_md)


def _help(key, hints, solution):
    level = key + '_level'
    if key + '_show' not in st.session_state:
        st.session_state.pop(level, None)
    count = st.session_state.get(level, 0)
    if count < len(hints):
        st.button('ขอคำใบ้ถัดไป' if count else 'ขอคำใบ้', key=key + '_hint',
                  on_click=st.session_state.update, args=({level: count + 1},))
    for (label, bg, ink, bar), hint in zip(HINT_LEVEL_STYLES, hints[:count]):
        st.markdown(
            f"""
            <div style="display:flex;align-items:center;gap:8px;margin-top:8px;margin-bottom:3px;border-left:5px solid {bar};background-color:{bg}55;border-radius:0 8px 8px 0;padding:4px 10px;">
                <span style="background-color:{bg};color:{ink};border:1.5px solid #18181B;border-radius:6px;padding:1px 9px;font-size:12px;font-weight:800;box-shadow:1.5px 1.5px 0px #18181B;">{label}</span>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.markdown(hint)
    if st.toggle('ดูเฉลยและวิธีทำ', key=key + '_show'):
        with st.container(border=True):
            st.markdown(
                """
                <div class="practice-solution-spotlight" style="display:flex;align-items:center;gap:8px;margin-bottom:6px;">
                    <span style="background-color:#6EE7B7;color:#064E3B;border:1.5px solid #18181B;border-radius:7px;padding:2px 10px;font-size:12.5px;font-weight:800;box-shadow:1.5px 1.5px 0px #18181B;">เฉลยและวิธีทำ</span>
                </div>
                """,
                unsafe_allow_html=True,
            )
            st.markdown(solution)


def _clear_help(key):
    st.session_state.pop(key + '_level', None)
    st.session_state[key + '_show'] = False


def render_practice(
    topic: str,
    *,
    case_number: int | None = None,
    total: int | None = None,
) -> None:
    inject_practice_card_css()
    key = f'practice_{topic}'
    if topic == 'substitution':
        case = CASES[topic]
        display_num = case_number if case_number is not None else len(SUBSTITUTION_CASES) + 1
        display_total = total if total is not None else len(SUBSTITUTION_CASES) + 1
    else:
        cases = load_practice_cases(topic)
        index = st.selectbox(
            PRACTICE_DROPDOWN_LABEL,
            range(len(cases)),
            key=key + '_case',
            format_func=lambda i: format_practice_option(i, cases[i]['title']),
        )
        display_num = index + 1
        display_total = len(cases)
        if index == 0 and topic == 'tangent':
            with st.container(border=True):
                render_tangent_activity(case_number=display_num, total=display_total)
            return
        case = cases[index]
        if index:
            key += f'_case{index}'
    with st.container(border=True):
        _render_case_header(display_num, display_total, case['title'])
        _render_problem_spotlight(case['prompt'])
        for i, (question, correct, feedback) in enumerate(case['steps']):
            options = list(feedback)
            _render_question_banner(f"**{question}**", step_number=i + 1)
            answer = st.radio(
                question,
                options,
                index=None,
                key=f'{key}_{i}',
                on_change=_clear_help,
                args=(key,),
                label_visibility="collapsed",
            )
            if answer is None:
                if i == 0:
                    st.info(PRACTICE_PROMPT_INFO)
                break
            if answer != options[correct]:
                st.warning(feedback[answer])
                break
            st.success(feedback[answer])
        _help(key, case['hints'], case['solution'])


def render_tangent_activity(case_number: int = 1, total: int = 5):
    _render_case_header(case_number, total, TANGENT_FIRST_TITLE)
    _render_problem_spotlight(
        r'เปรียบเทียบ $f(x)=(x-1)^2$ กับ $g(x)=(x-1)^3$ ลองเลือกตำแหน่งบนแกน $x$ แล้วพิจารณากราฟทั้งสอง'
    )
    key = 'tangent_pair'
    q1 = 'เส้นสัมผัสของทั้งสองกราฟขนานกับแกน $x$ ที่ตำแหน่งใด'
    _render_question_banner(f"**{q1}**", step_number=1)
    a = st.radio(
        q1,
        [0, 1, 2],
        index=None,
        format_func=lambda x: f"$x={x}$",
        key=key,
        on_change=_clear_help,
        args=(key,),
        label_visibility="collapsed",
    )
    if a is None:
        st.info(PRACTICE_PROMPT_INFO)
    elif a != 1:
        st.warning(f"ที่ $x={a}$ ความชันของกราฟแรกเท่ากับ ${2*(a-1)}$ ลองหาตำแหน่งที่ความชันเป็นศูนย์")
    if a == 1:
        st.success('ที่ $x=1$ อนุพันธ์ทั้งสองเป็นศูนย์ ลองเปรียบเทียบค่าใกล้จุดนี้ทั้งสองด้าน')
        q2 = 'กราฟใดมีจุดต่ำสุดสัมพัทธ์ที่ตำแหน่งนี้'
        _render_question_banner(f"**{q2}**", step_number=2)
        answer = st.radio(
            q2,
            ['ทั้งสองกราฟ', 'เฉพาะ f', 'เฉพาะ g', 'ไม่มีทั้งคู่'],
            index=None,
            format_func=lambda label: label.replace(' f', ' $f$').replace(' g', ' $g$'),
            key='tangent_kind',
            on_change=_clear_help,
            args=(key,),
            label_visibility="collapsed",
        )
        if answer == 'เฉพาะ f':
            st.success('ถูกต้อง $f$ มีค่าไม่ต่ำกว่าศูนย์ ส่วน $g$ มีค่าติดลบทางซ้ายและเป็นบวกทางขวาของ $1$')
        elif answer is not None:
            st.warning('ลองเปรียบเทียบค่า $g$ ทางซ้ายกับ $g(1)$' if 'ทั้งสอง' in answer or 'g' in answer
                       else 'ลองตรวจว่ากำลังสองของจำนวนจริงน้อยกว่าศูนย์ได้หรือไม่')
    _help(key, ('พิจารณาตัวประกอบที่ทั้งสองอนุพันธ์มีร่วมกัน',
                'เมื่อความชันเป็นศูนย์ ต้องตรวจค่าฟังก์ชันใกล้จุดนั้นต่อ',
                r"แก้ $2(x-1)=0$ แล้วเปรียบเทียบค่าที่ $1-h$ และ $1+h$ เมื่อ $h>0$"),
          r"""
**1. หาตำแหน่งที่เส้นสัมผัสเป็นแนวนอน**

$$f'(x)=2(x-1),\qquad g'(x)=3(x-1)^2$$

อนุพันธ์ทั้งสองเป็นศูนย์ที่ $x=1$ แต่ยังสรุปไม่ได้ว่าเป็นจุดต่ำสุด

**2. เปรียบเทียบค่าของ $f$ สองข้างของจุด**

ให้ $h>0$ แทนระยะจาก $1$ จะได้

$$f(1-h)=f(1+h)=h^2>f(1)=0$$

ทั้งสองด้านมีค่าสูงกว่าที่จุด จึงเป็นจุดต่ำสุดสัมพัทธ์ของ $f$

**3. ตรวจกราฟของ $g$ ด้วยวิธีเดียวกัน**

$$g(1-h)=-h^3<g(1)=0<h^3=g(1+h)$$

ทางซ้ายมีค่าต่ำกว่า ส่วนทางขวามีค่าสูงกว่า

**สรุป** ดังนั้นมีเพียง $f$ ที่มีจุดต่ำสุดสัมพัทธ์ที่ $x=1$
""")


def render_decision_case(case: dict[str, Any], *, total_override: int | None = None) -> None:
    """Render a single tactile Bauhaus decision challenge card."""
    inject_practice_card_css()
    total = total_override if total_override is not None else case.get("total", 6)
    subtitle = case.get("title", "")

    with st.container(border=True):
        _render_case_header(case["id"], total, subtitle)

        if case.get("latex") or case.get("description"):
            _render_problem_spotlight(case.get("description"), latex_expr=case.get("latex"))

        _render_question_banner(case.get("question", "**โปรดเลือกแนวทาง:**"))

        choice = st.radio(
            case.get("radio_label", "ตัวเลือก"),
            options=case["options"],
            index=None,
            key=case["radio_key"],
            on_change=_clear_help if "hints" in case else None, args=(case["radio_key"],),
            label_visibility="collapsed",
        )

        if "hints" in case:
            routes = [*case["feedbacks"].values(), case["default_feedback"]]
            solution = next(route["worked_steps"] for route in routes if route["type"] == "success")
            _help(case["radio_key"], case["hints"], "**ตัวอย่างวิธีหนึ่งสำหรับโจทย์นี้**\n\n" + solution)

        p_choice = choice or ""
        if not p_choice:
            st.info(PRACTICE_PROMPT_INFO)
            return

        # Find matching feedback by option trigger
        fb = None
        for trigger, fb_item in case.get("feedbacks", {}).items():
            if trigger in p_choice:
                fb = fb_item
                break

        if fb is None:
            fb = case.get("default_feedback")

        if not fb:
            return

        fb_type = fb.get("type", "info")
        msg = fb.get("message", "")

        if fb_type == "success":
            st.success(msg)
            if "hints" in case:
                return
            if fb.get("latex_ans"):
                st.markdown("##### ผลลัพธ์สุดท้าย")
                st.latex(fb["latex_ans"])
            if fb.get("worked_steps"):
                with st.container(border=True):
                    st.markdown("**วิธีทำทีละขั้นตอนอย่างละเอียด:**")
                    st.markdown(fb["worked_steps"])
        elif fb_type == "error":
            st.error(msg)
        elif fb_type == "warning":
            st.warning(msg)
        else:
            st.info(msg)
