# Changelog - Calculus Learning Sandbox

บันทึกประวัติการปรับปรุงและพัฒนาโครงการ Calculus Learning Sandbox (`SubwatG/calculus-integration-app`)

---

## [2026-12-19] - PR #5 Three-Part Lesson Flow, Concept Bank & Bauhaus Practice UX

* **โครงสร้างบทเรียน 3 ส่วนและกิจกรรมสองทาง (`utils/lesson_flow.py`, `utils/practice_cases.py`, `utils/decision_cases.py`, `data/practice/*.json`, `pages/*.py`):**
  * จัดเรียงหน้าบทเรียนหลักทั้ง 6 บทเป็นลำดับเดียวกัน (`01 แนวคิด`, `02 ลองคิดและทดลอง`, `03 คำนวณและตรวจคำตอบ`) พร้อมแถบนำทางข้ามส่วนในหน้า
  * ขยายกิจกรรมฝึกตัดสินใจสองทางเป็น 34 สถานการณ์ (ลิมิต 6, เส้นสัมผัส 5, แทนตัวแปร 7, ทีละส่วน 6, พื้นที่ระหว่างเส้นโค้ง 5, ปริพันธ์ไม่ตรงแบบ 5) โหลดสถานการณ์เสริมจาก `data/practice/*.json`
  * รวมรูปแบบ dropdown เลือกสถานการณ์ ป้ายระบุข้อ และการ์ดสไตล์ Bauhaus ให้สม่ำเสมอทั้ง 6 บท พร้อมปรับโทนสีและลำดับขั้นการมองเห็น (solid-card, concept/caution callout, color-coded worked steps) โดยไม่แก้ไข `utils/theme.py`
  * เปิดแสดงตารางสรุปและขั้นตอนวิธีทำในหน้าบทเรียนทั้ง 6 บทโดยตรง
* **คลังข้อสอบแนวคิด 60 ข้อ (`data/quizzes/concept/*.json`, `utils/quiz_engine.py`, `pages/quiz.py`):**
  * เพิ่มคลังข้อสอบแนวคิด 60 ข้อ (บทละ 10 ข้อ ครบทั้ง 6 บท) พร้อมคำใบ้ 3 ระดับ ข้อเสนอแนะแยกตามตัวเลือก และวิธีทำทีละขั้นที่เปิดเมื่อผู้เรียนกดขอ
* **ความถูกต้องของกราฟ การรับอินพุตคณิตศาสตร์ และศัพท์ไทย (`utils/plotter.py`, `utils/sympy_solver.py`, `utils/limit_solver.py`, `utils/substitution_solver.py`, `utils/by_parts_solver.py`, `utils/improper_solver.py`, `utils/math_render.py`):**
  * แก้กราฟลิมิตให้ไม่วาดเส้นเป้าหมาย $L$ ในกรณี `dne` และหยุดลากเส้นข้ามจุดไม่ต่อเนื่อง พร้อมปรับสเกลกรณีอินทิเกรตทีละส่วน ขั้นตอนการแทนตัวแปร โจทย์ติดเงื่อนไขโดเมน และป้ายภาษาไทยบน Matplotlib
  * รองรับการพิมพ์นิพจน์แบบคนเขียนจริง (`|x|`, `sin^2(x)`, เลขยกกำลังตัวยก, สัญลักษณ์อนันต์ Unicode) และข้อความแจ้งเตือนภาษาไทยเมื่อกรอกจุดเป้าหมายไม่ถูกต้อง
  * ปรับคำศัพท์คณิตศาสตร์ภาษาไทยให้สอดคล้องกับพจนานุกรมศัพท์คณิตศาสตร์ ราชบัณฑิตยสภา ทั่วคลังข้อสอบ สถานการณ์ฝึก และตัวคำนวณ
* **ชุดทดสอบอัตโนมัติ (`tests/`):**
  * เพิ่มชุดทดสอบ `test_concept_bank.py`, `test_lesson_activity.py`, `test_limit_tail.py`, `test_parts_scale.py`, `test_plot_limits_consistency.py`, `test_sub_steps.py` และขยาย AppTest/sanitization ครอบคลุม PR #5 ผ่านครบ 717/717 เคส

---

## [2026-12-07] - PR #4 Math Correctness, UX & Terminology Polish

* **รอบ 1 (M1-M7):**
  * `utils/improper_solver.py` (M1, M2): แยกช่วงคำนวณตามจุดไม่ต่อเนื่องภายในทุกจุดพร้อมจุดกึ่งกลาง ตรวจจับการลู่ออกที่ $x = 2$ สำหรับ $\int_0^3 \left(\frac{1}{(x-1)^{2/3}} + \frac{1}{(x-2)^2}\right)dx$ และคำนวณ $\int_{-2}^2 \frac{1}{\sqrt{|x^2-1|}}\,dx = 2\operatorname{arcosh}(2) + \pi$ ได้ถูกต้อง พร้อมแสดงเครื่องหมายลิมิตลู่ออก $+\infty$ / $-\infty$ ตรงตามเครื่องหมายจริง
  * `data/lessons/cal2/ch02/01-integration-by-substitution.md` และ `data/lessons/cal2/ch04/03-improper-type2-unbounded.md` (M3, M6): แก้ไขขั้นตอนสูตรลดทอนในตัวอย่าง 2.3.3 และผลลัพธ์ $\int_0^{\ln 2}\ln x\,dx = \ln(2)(\ln\ln(2)-1)$ ในตัวอย่าง 4.2.3
  * `utils/area_solver.py` (M4, M5): ตรวจสอบจุดหักมุมก่อนบันทึกเป็นจุดสัมผัส (ไม่รายงาน $0$ เป็นจุดสัมผัสของ $|x|$ กับ $1/2$) และคำนวณพื้นที่ช่วงตัดประชิดด้วยเลขตรรกยะแม่นยำและ `evalf(30)` ผ่านชุดตรวจบท 5-6 ครบ 40/40 เคส
  * `utils/limit_analysis.py`, `utils/limit_solver.py`, `pages/limit_approach.py` (M7): แยกกรณีฟังก์ชันไม่นิยามที่จุด (`sqrt(x)` ที่ `-1`, `ln(x)` ที่ `-2`) ออกจากจุดโดดเดี่ยวในโดเมน (`sqrt(-x**2)` ที่ `0`)
* **รอบ 2 (U1-U5, T1-T4) และเก็บรายละเอียดกราฟ/UI:**
  * `utils/math_render.py`, `utils/plotter.py`, และ `pages/area_between.py` (U1): แสดงสมการในกรอบเลื่อนแนวนอนพร้อมข้อความแนะนำบนจอแคบ (ลด padding ซ้าย-ขวาตัดแถบเลื่อนส่วนเกิน), ย้ายชื่อกราฟลงมาใต้ modebar และย้าย legend ไว้ด้านล่างทั้งกราฟพื้นที่และปริพันธ์ไม่ตรงแบบ, ตัดหัวข้อวิธีทำซ้ำซ้อนในบทพื้นที่, แก้กราฟบทที่ 6 ให้รองรับรากคี่ของจำนวนลบ (`_lambdify_real`) และไม่ตัดแกน $y$ ฝั่งลบที่ `-1`, พร้อมปรับชื่อกราฟเป็น "ปริพันธ์ไม่ตรงแบบ"
  * `pages/quiz.py` และ `utils/quiz_engine.py` (U2): รองรับการตอบผิด ขอคำใบ้ ลองใหม่โดยไม่เปิดเฉลยอัตโนมัติ ป้องกันการบวกคะแนนซ้ำ และแยกแถบแจ้งเตือนเมื่อกด "ขอดูเฉลยและวิธีทำ" โดยยังไม่ได้ตอบเป็น `st.info`
  * `pages/substitution.py` (U3): เริ่มช่อง $u$ เป็นค่าว่าง ปิดปุ่มตรวจจนกว่าจะกรอก และล้างค่าเมื่อเปลี่ยนโจทย์ตัวอย่าง
  * `pages/improper_integrals.py` และ `pages/area_between.py` (U4, U5): แยกข้อผิดพลาดขอบกลับด้าน/ไวยากรณ์ผิดออกจากสถานะระบบยังคำนวณไม่ได้และลู่ออก, ไม่สั่งกรอกขอบซ้ำเมื่อกรอกครบแล้ว, และตัดข้อความ `(จากรายงาน)` ออกจาก UI
  * ปรับคำศัพท์ "แนวคิด" และ "ปริพันธ์" ให้สม่ำเสมอ ทำชื่อชุดข้อสอบให้ตรงบท ลบคำใบ้ที่ชี้ไปหน้าที่ซ่อน ตัดคำว่า `Singularity` ออกจากข้อความผู้เรียน รองรับฟังก์ชัน `arcsin`/`arccos`/`arctan` และ `sanitize_math_input` ครบทุกโมดูล แก้เครื่องหมาย `-∞` ในหน้าลิมิต (รวมถึงลิมิตข้างเดียวที่ลู่ออก) กับสถานะ M7/non-elementary และสูตรตรวจอนุพันธ์ `ln|...|` ในหน้าเครื่องคิดเลข, รองรับรากเลขคี่ฝั่งลบในทุกฟังก์ชันกราฟและระบบคำนวณลิมิต, แก้การหาอนุพันธ์/ปริพันธ์ของ `abs(x)` บนจำนวนจริงในเครื่องคิดเลข SymPy, จำแนกฟังก์ชันพิเศษ (`erf`, `erfi`, `Si`, `li`, `fresnels`, `fresnelc`, `Shi`, `Chi`) เป็น `non_elementary` ในหน้าอินทิเกรตทีละส่วน, รองรับการแทนตัวแปรพร้อมจัดรูปพีชคณิตเสริม (`x*sqrt(x+1)`) และแนะนำ By Parts สำหรับ $a^x$ (`2^x*cos(x)`) ในหน้าแทนตัวแปร, ย้าย logic ข้อสอบเข้า `utils/quiz_engine.py` พร้อมป้ายระบุบทในโหมดรวม, เพิ่ม keypad สำหรับ `g(x)` ในบทพื้นที่, ถอดกรอบขาวหลังสมการ KaTeX, ลบหน้าเก่า `pages/topics.py`, ห่อ KaTeX บนปุ่มจุดตัดบทพื้นที่, ปิดปุ่ม `∞` บน keypad ช่องฟังก์ชัน, กัน `st.balloons()` เด้งซ้ำ (ทั้งรายข้อเมื่อตอบถูกและตอนทำครบชุด), ลบข้อสอบซ้ำและปรับข้อความแนะนำตามบทในคลังข้อสอบ, แก้ raw LaTeX ในขั้นตอน M7/แกว่งกวัด/ไม่ต่อเนื่องและแสดงขอบเขตสะสมจริงของฟังก์ชันแกว่งกวัด, ย้าย helper สรุปเคสของหน้าลิมิตและเส้นสัมผัสเข้า `utils/`, แก้คำผิด OCR ในตำราอ้างอิง, แทนที่พารามิเตอร์ `use_container_width=True` ที่เลิกใช้ใน Streamlit เป็น `width="stretch"` ครบทั้ง 17 ไฟล์, ลบคอมเมนต์ `TODO` เก่าและเพิ่มชุดทดสอบ `tests/test_content_loader.py` ขยายชุดทดสอบเป็น 544/544 เคส

---

## [2026-11-30] — PR #3 Math Rigor & State Discrimination

* ปรับปรุง `utils/area_solver.py` (Close roots, Small amplitude, Overlapping identities)
* ปรับปรุง `utils/improper_solver.py` และ `pages/improper_integrals.py` (4-state discrimination, preset buttons ตามรายงาน)
* แก้ไข `utils/math_render.py` รองรับ KaTeX สำหรับสมการที่มี `\text{บน}` และ `\text{ล่าง}`
* ปรับแก้คำศัพท์ "จุดเอกฐาน" ใน `data/quizzes/improper_integrals.json` และการตรวจสอบใน `tests/test_riemann_solver.py` เป็น "จุดไม่ต่อเนื่อง" ตามข้อกำหนดอาจารย์
* ปรับปรุงฟังก์ชัน `render_steps` ใน `utils/math_render.py` ให้แสดงขั้นตอนวิธีทำและสรุปผลลัพธ์โดยตรงอย่างประณีตและต่อเนื่อง
* ปรับปรุงการจัดการ Session State ในหน้าบทเรียน (`pages/*.py` และ `pages/solver.py`) ให้ประกาศค่าเริ่มต้นก่อนเรียกใช้วิดเจ็ต และยกเลิกการส่งค่า default ซ้ำซ้อนเข้าวิดเจ็ตที่มี key ป้องกันคำเตือน Streamlit API
* แก้ไข `pages/riemann.py` ป้องกัน TypeError ใน `st.metric` เมื่ออินทิกรัลแท้จริงมีค่าเป็นศูนย์ (`error_pct` เป็น `None`)
* ปรับปรุง `utils/plotter.py` ให้ครอบคลุม `np.errstate(all="ignore")` ขณะประเมินจุดเข้าใกล้ลิมิต $x \pm \delta$ ป้องกัน RuntimeWarning เมื่อฟังก์ชันอยู่นอกโดเมนจริง เช่น $\ln(x)$ ที่ $x \le 0$
* จัดทำเอกสารรายงานผลประเมินความถูกต้อง 50 ข้อมาตรฐานใน `docs/ACCURACY-BENCHMARK-50.md` (Accuracy 100%)
* ปรับปรุง `utils/volume_solver.py` ตรวจเงื่อนไขรัศมี $R(x) \ge r(x) \ge 0$ สำหรับวิธีวงแหวนและยกเลิกการห่อค่าสัมบูรณ์ (`MATH-13`)
* ปรับปรุง `utils/improper_solver.py` แสดงขั้นตอนปฏิยานุพันธ์และการแทนลิมิตที่ขอบทั้งสองอย่างถูกต้องสำหรับกรณีไม่ต่อเนื่องทั้งสองปลาย (`MATH-12`)
* ปรับปรุง `utils/plotter.py`, `app.py`, และหน้าบทเรียนทั้ง 6 หน้า: เปลี่ยนเส้นขอบช่วงเป็นเส้นทึบ (`DOC-02`), รวม fallback กราฟเข้า `render_plotly_or_static` (`PERF-03`), ใช้ `HIDDEN_LESSON_KEYS` ร่วมกัน (`ARCH-03`), ลบ unused imports (`ARCH-04`), และปรับปรุงชุดทดสอบ (`TEST-04`, `TEST-05`, `ARCH-05`)
* ผสานชุดแพตช์อ้างอิงจาก `pr3-student-handoff.zip` (`utils/limit_analysis.py`, `utils/limit_solver.py`, `utils/sympy_solver.py`, `utils/tangent_solver.py`, `utils/substitution_solver.py`, `utils/by_parts_solver.py`, `utils/improper_solver.py`, และหน้า UI ที่เกี่ยวข้อง) ผ่านชุดตรวจ `focused_pages.py` (15/15), `run_pages.py` (10/10), battery 400/400, และ `pytest` ครบ 439 เคส
* ปรับความสอดคล้องของระบบแบบทดสอบ (`utils/quiz_engine.py`, `pages/home.py`, `pages/history.py`, `pages/quiz.py`, `pages/creators.py`, `pages/help.py`) ให้ตรงกับ 6 บทเรียน (60 ข้อ) แสดงผลคะแนนล่าสุดจากทุกหมวดในหน้าแรก และปรับคำศัพท์ใน `data/quizzes/*.json` (เปลี่ยน "มโนทัศน์"/"ดิฟ"/"ไส้ใน") พร้อมเพิ่มชุดทดสอบ รวมผ่านครบ 451 เคส

---

## [2026-10-08] — Production-Ready Upgrade & Pedagogical Expansion

รอบการปรับปรุงใหญ่เพื่อยกระดับเว็บแอปพลิเคชันให้พร้อมสำหรับระดับ Production ครอบคลุมทั้งความถูกต้องเชิงคณิตศาสตร์ สถาปัตยกรรมซอฟต์แวร์ และการสร้างมโนทัศน์ (Pedagogical Scaffolding)

### 1. การผสานสาขาและแก้ไขการแสดงผล UI/KaTeX (Branch Merge & UI Fixes)
* **Merge `fix/katex-clipping-and-bounds`:** ผนวกการปรับแก้สไตล์ KaTeX clipping ที่นิสิตได้ส่งมา ทำให้ตัวสูตรและกรอบไม่ถูกตัดขอบ
* **Emoji Policy Compliance:** กู้คืน Emoji ที่เป็นมิตรใน UI ของนิสิตทั้งหมดตามเจตนารมณ์ผู้ใช้
* **Defensive Math Formatting (`utils/math_render.py`):**
  * พัฒนาฟังก์ชัน `auto_wrap_bare_latex()` ตรวจจับสัญลักษณ์ LaTeX ลอย ๆ (เช่น `\pi`, `\frac{...}{...}`, `\infty`) ที่อยู่นอก `$ ... $` และห่อหุ้มอัตโนมัติ ป้องกันปัญหา KaTeX ไม่เรนเดอร์ข้ามทุกหน้าจอ
  * จัดการเว้นวรรคช่องว่างระหว่างภาษาไทยและสัญลักษณ์คณิตศาสตร์ด้วย `format_math_spacing()`
* **Popular Points Grid Layout (`pages/limit_approach.py` & `utils/theme.py`):**
  * ปรับโครงสร้างปุ่มจุดยอดนิยมจาก 8 คอลัมน์แถวเดียวที่แคบจนมองไม่เห็นตัวอักษร เป็นแบบกริด 2 แถว $\times$ 4 คอลัมน์ (ความกว้างปุ่ม $\ge 54\text{ px}$)
  * ปรับแต่งตัวอักษรในธีมให้เป็นตัวหนา คมชัด สวยงาม (`font-weight: 700`)

### 2. ขยายขีดความสามารถของโมดูลแคลคูลัส (Core Modules 1–7)
* **โมดูล 1: เส้นสัมผัสและอนุพันธ์ (`pages/tangent.py`):**
  * ติดตั้งแผงปุ่มลัดสัญลักษณ์คณิตศาสตร์ (Shared Math Keypad)
  * เพิ่มขั้นตอนอธิบายมโนทัศน์การประมาณค่าเชิงเส้นเฉพาะที่ (Local Linear Approximation)
* **โมดูล 2: ลิมิตเข้าใกล้จุดและลิมิตที่อนันต์ (`pages/limit_approach.py` & `utils/limit_solver.py`):**
  * เพิ่มการ์ดมโนทัศน์ทิศทาง 2 คอลัมน์ (ซ้าย $x \to a^-$ vs ขวา $x \to a^+$) เปลี่ยนตามจุด $a$ แบบไดนามิก
  * ปลดล็อกการป้อนค่าสัญลักษณ์จำกัด ($\pi, \pi/2, e$) และลิมิตที่อนันต์ ($x \to \pm\infty, \pm\text{oo}$)
  * วาดเส้นกำกับแนวนอน (Horizontal Asymptote) และเพิ่มตารางตรวจสอบเชิงตัวเลขขนาดใหญ่ (Numerical Inspection)
  * แปลงปุ่มทั้งหมดเป็น `on_click` callback แก้ปัญหา `StreamlitWidgetAlreadyInstantiatedError` ได้ 100%
* **โมดูล 3: ผลรวมรีมันน์ (`pages/riemann.py` & `utils/riemann_solver.py`):**
  * ติดตั้ง Math Keypad และปุ่มโจทย์ยอดนิยม
  * เสริมข้อสังเกตมโนทัศน์การลู่เข้าเมื่อ $n \to \infty$ ($\Delta x \to 0$) สู่นิยามปริพันธ์จำกัดเขต $\int_a^b f(x) dx$
* **โมดูล 4: เทคนิคการอินทิเกรต (`pages/substitution.py`):**
  * **Decision Compass:** เพิ่มกล่องเข็มทิศการตัดสินใจเปรียบเทียบ u-Sub (กฎลูกโซ่ย้อนกลับ) vs By Parts (กฎผลคูณย้อนกลับ)
  * **u-Substitution Scaffolding:** ขยายคลังโจทย์ฝึกตัดสินใจจาก 1 ข้อ เป็น 4 รูปแบบ (ฟังก์ชันใต้กรณฑ์, ฟังก์ชันเศษส่วน/ลอการิทึม, ฟังก์ชันเลขชี้กำลัง/ตรีโกณ, เทคนิคตัวแปรเหลือเศษ Linear Adjustment $x = u - 1$)
  * **Integration by Parts Scaffolding:** ขยายคลังโจทย์ฝึกตัดสินใจจาก 1 ข้อ เป็น 4 รูปแบบ (ลดดีกรีพีชคณิต, ปลดล็อคตรีโกณ, ลอการิทึมเดี่ยว $dv = dx$, การวนลูป Cyclic Integration)
  * **SymPy CAS Calculator:** เพิ่มปุ่มโหลดโจทย์ลัด 7 รูปแบบ พร้อมตรวจจับ Non-elementary integrals ($e^{-x^2}$)
* **โมดูล 5: พื้นที่ระหว่างเส้นโค้ง (`pages/area_between.py`):**
  * ติดตั้ง Math Keypad สองชุดสำหรับ $f(x)$ และ $g(x)$ พร้อมปุ่มตัวอย่างโจทย์
* **โมดูล 6: ปริพันธ์ไม่ตรงแบบ (`pages/improper_integrals.py` & `utils/improper_solver.py`):**
  * รองรับช่วงอนันต์สองทาง $(-\infty, \infty)$ เช่น $\int_{-\infty}^\infty \frac{1}{1+x^2} dx = \pi$ และช่วง $(-\infty, b]$
  * รองรับการใส่ขอบเขตเป็นตัวเลข สัญลักษณ์ ($\pi, e$) และ $\pm\infty$
  * อัปเกรดการแรเงากราฟสมดุลสองฝั่งใน `utils/plotter.py`
* **โมดูล 7: ปริมาตรของรูปทรงตัน (`pages/volume_revolution.py`):**
  * แปลงปุ่มเป็น Callback Pattern และติดตั้ง Math Keypad

### 3. ระบบแบบทดสอบและแบบประเมิน (Assessment & Diagnostic Tools)
* **แบบทดสอบมโนทัศน์ (`pages/quiz.py` & `data/quizzes/*.json`):**
  * ขยายคลังข้อสอบจาก 15 ข้อ เป็น **30 ข้อ** (10 ข้อ/หมวด: basic_rules, riemann, techniques)
  * ออกแบบระบบตรวจคำตอบ 2 จังหวะ พร้อมปุ่มคำใบ้ชี้นำความคิด (Hint System)
  * แสดงเฉลยอย่างละเอียดพร้อมเน้นสีและไฮไลต์ตัวเลือกที่ถูก (`st.success`) และตัวเลือกที่ผู้เรียนตอบผิด (`st.error`)
* **แบบประเมินความพึงพอใจ (`pages/survey.py`):**
  * กู้คืนระบบแบบสอบถาม System Usability Scale (SUS) 10 ข้อตามมาตรฐานวิชาการ
  * ติดตั้งกล่องลิงก์ Google Forms และ QR Code สำหรับให้นิสิตและผู้ทดลองสแกนประเมิน

### 4. การทดสอบและการรับประกันคุณภาพ (Quality Assurance & Test Suite)
* ขยายชุดทดสอบอัตโนมัติ Unit Tests ใน `tests/` จาก 94 เป็น **99 ข้อทดสอบ**
* ผลการรัน `pytest`: **99/99 passed (100% PASS)**
* ตรวจสอบสดผ่าน Chromium headless (`browser-box`) ทุกหน้าจอ ไม่พบบั๊กหรือคอนฟลิกต์
* บันทึกการเปลี่ยนแปลงขึ้น GitHub `main` เรียบร้อย
