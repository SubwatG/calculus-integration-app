# Calculus Learning Sandbox: Interactive Integration App
> **สื่อการเรียนรู้คณิตศาสตร์เชิงโต้ตอบสำหรับแคลคูลัสเบื้องต้น (การอินทิเกรต)**  
> โครงงานระดับปริญญาตรี สาขาวิชาคณิตศาสตร์ประยุกต์ ภาควิชาวิทยาการคำนวณและเทคโนโลยีดิจิทัล คณะศิลปศาสตร์และวิทยาศาสตร์ มหาวิทยาลัยเกษตรศาสตร์ วิทยาเขตกำแพงแสน

[![Python](https://img.shields.io/badge/Python-3.11%2B-blue.svg)](https://www.python.org/)
[![Framework](https://img.shields.io/badge/Framework-Streamlit-red.svg)](https://streamlit.io/)
[![Engine](https://img.shields.io/badge/CAS-SymPy-green.svg)](https://www.sympy.org/)
[![Tests](https://img.shields.io/badge/Tests-Pytest-yellow.svg)](https://pytest.org/)
[![Streamlit App](https://static.streamlit.io/badges/streamlit_badge_black_white.svg)](https://calculus-integration-app-dwdsz8vq2omsddezfjvday.streamlit.app/)

> 🚀 **เปิดใช้งานเว็บแอปพลิเคชันออนไลน์:** [https://calculus-integration-app-dwdsz8vq2omsddezfjvday.streamlit.app/](https://calculus-integration-app-dwdsz8vq2omsddezfjvday.streamlit.app/)  
> 📱 **สแกน QR Code เพื่อเข้าเรียนรู้ผ่านสมาร์ตโฟน/แท็บเล็ต:**  
> <img src="docs/calculus-app-qr.png" alt="QR Code สำหรับเข้าใช้งาน Calculus Learning Sandbox" width="160">

---

## 📌 วิสัยทัศน์และเป้าหมายของโครงงาน (Project Overview)

ในปัจจุบัน ผู้เรียนมีเครื่องมือแก้โจทย์คณิตศาสตร์หลากหลายประเภท เช่น **ChatGPT, WolframAlpha** หรือ **GeoGebra** แต่เครื่องมือส่วนใหญ่มักเน้นการ **"ให้คำตอบสำเร็จรูป"** หรือเป็นเพียง **"กระดานวาดกราฟว่างเปล่า"** ซึ่งไม่ได้ช่วยส่งเสริมกระบวนการคิดหรือชี้จุดเข้าใจผิดของผู้เรียน

**Calculus Learning Sandbox** ถูกออกแบบขึ้นภายใต้หลักคิด **"ห้องทดลองแนวคิด (Conceptual Sandbox)"** ที่ทำหน้าที่เป็นนั่งร้านทางปัญญา (Pedagogical Scaffolding) เพื่อช่วยให้ผู้เรียน:
1. **สร้างสัญชาตญาณเชิงภาพ (Visual & Geometric Intuition):** เชื่อมโยงความหมายของสูตรคณิตศาสตร์กับภาพเรขาคณิตผ่านกราฟเชิงโต้ตอบ
2. **ฝึกกระบวนการตัดสินใจ (Decision-Making Scaffolding):** ทดลองเลือกเทคนิคและตัวแปรในการอินทิเกรต โดยระบบจะสะท้อนผลลัพธ์ว่าสมการง่ายขึ้นหรือซับซ้อนกว่าเดิม
3. **ตรวจจับจุดเข้าใจผิดที่พบบ่อย (Misconception Detection):** มีระบบแจ้งเตือนกรณีพิเศษ เช่น จุดไม่ต่อเนื่องที่ตัวหารเป็นศูนย์ หรือการเลือกคู่ตัวแปรที่ผิดทิศทาง
4. **ไม่เฉลยคำตอบในทันที (Delayed Feedback & Active Learning):** กรณีศึกษาและแบบทดสอบมีระบบคำใบ้ชี้นำความคิด (Hint) เพื่อเปิดโอกาสให้ผู้เรียนได้คิดทบทวนก่อนเปิดดูเฉลย

---

## ⚖️ ตารางเปรียบเทียบมิติการเรียนรู้ (4-Pillar Comparison Matrix)

| มิติการเปรียบเทียบ | ปัญญาประดิษฐ์สร้างข้อความ<br>*(ChatGPT / Gemini)* | โปรแกรมคำนวณสำเร็จรูป<br>*(WolframAlpha / Symbolab)* | โปรแกรมวาดกราฟทั่วไป<br>*(GeoGebra / Desmos)* | โครงงานของเรา<br>*(Calculus Learning Sandbox)* |
| :--- | :--- | :--- | :--- | :--- |
| **1. หน้าที่หลัก** | ตอบคำถามทั่วไปเชิงข้อความ | แก้โจทย์และคำนวณสำเร็จรูป | กระดานวาดกราฟว่างเปล่า | **ห้องทดลองคณิตศาสตร์สำหรับสร้างความเข้าใจเชิงแนวคิด** |
| **2. การปฏิสัมพันธ์** | ทางเดียว (ถาม $\to$ อ่านคำตอบ) | ทางเดียว (ใส่โจทย์ $\to$ ดูผลลัพธ์) | ปรับกราฟอิสระบนกระดานว่าง | **โต้ตอบสองทางที่มีโครงสร้างนำทาง** |
| **3. การช่วยเหลือ** | บอกวิธีทำทั้งหมดทันที | แสดงผลลัพธ์ทันที (วิธีทำติดค่าบริการ) | ไม่มีระบบการสอนในตัว | **ไม่เฉลยคำตอบทันที มีคำใบ้ชี้นำความคิด** |
| **4. ตรวจจุดเข้าใจผิด** | ตรวจไม่ได้ เสี่ยงแต่งข้อมูลเท็จ | ตรวจไม่ได้ แจ้งเตือนแค่ไวยากรณ์ผิด | ตรวจไม่ได้ วาดตามที่พิมพ์ | **ตรวจจับจุดเข้าใจผิดและแจ้งเตือนตรรกะสด** |
| **5. ความเข้ากับหลักสูตร** | ตอบกว้าง ไม่ตรงบริบทรายวิชา | มีแต่เครื่องคิดเลข ไม่มีสรุปเนื้อหา | แยกส่วนกับเนื้อหา ไม่มีข้อสอบในตัว | **ครบวงจร: สรุปทฤษฎีไทย $\to$ กราฟ $\to$ ข้อสอบ** |
| **6. ต้นทุนการเข้าถึง** | โมเดลคิดวิเคราะห์คิดค่าบริการ | วิธีทำแบบละเอียดคิดค่าบริการสูง | ต้องพิมพ์สูตรเชิงเทคนิคเอง | **โอเพนซอร์ส 100% ใช้งานฟรีผ่านเว็บ** |

---

## 🚀 ฟังก์ชันหลักที่พัฒนาแล้ว (Core Learning Modules 1–6)

### 1. ลิมิตเข้าใกล้จุดและลิมิตที่อนันต์ (Limits, Directional Analysis & Asymptotes)
* วิเคราะห์ลิมิตซ้าย ($x \to a^-$) และลิมิตขวา ($x \to a^+$) พร้อมการ์ดแนวคิดทิศทาง 2 คอลัมน์
* รองรับค่าสัญลักษณ์ ($\pi, \pi/2, e$) และลิมิตที่อนันต์ ($x \to \pm\infty$) พร้อมเส้นกำกับแนวนอน (Horizontal Asymptote)
* ตารางวิเคราะห์เชิงตัวเลข (Numerical Inspection) จำลองการเข้าใกล้ค่าลิมิต

### 2. เส้นสัมผัสและอนุพันธ์ (Tangent Lines & Linear Approximation)
* คำนวณความชัน $m = f'(a)$ และสมการเส้นสัมผัส $y - f(a) = m(x - a)$ พร้อมกราฟโต้ตอบ
* รองรับการวิเคราะห์จุดมุมหัก (Corner Point), เส้นสัมผัสแนวดิ่ง และรากเลขคี่บนโดเมนจำนวนจริง
* แผงปุ่มลัดสัญลักษณ์คณิตศาสตร์ (Math Keypad) และอธิบายแนวคิดการประมาณค่าเชิงเส้นเฉพาะที่

### 3. การอินทิเกรตโดยการแทนตัวแปร (Integration by Substitution)
* กิจกรรมฝึกตัดสินใจเลือกตัวแปร $u$ และเปลี่ยนตัวแปรให้ครบทุกพจน์ (7 กรณีศึกษา) แบบซ่อนคำตอบจนกว่าผู้เรียนจะเลือก
* รองรับการทดลองตั้ง $u$ ด้วยตนเอง พร้อมตรวจจับกรณีจัดรูปพีชคณิตเสริมเมื่อยังเหลือตัวแปร $x$
* แสดงปฏิยานุพันธ์ของลอการิทึมพร้อมค่าสัมบูรณ์ ($\ln|u|$) และเงื่อนไขโดเมนที่ชัดเจน

### 4. การอินทิเกรตทีละส่วน (Integration by Parts & LIATE Rule)
* กิจกรรมฝึกตัดสินใจเลือก $u$ และ $dv$ ตามกฎ LIATE (6 กรณีศึกษา) รวมถึงกรณีวนลูป (Cyclic Integration)
* แสดงขั้นตอนวิธีทำทีละขั้นและตรวจจับปริพันธ์ที่ไม่มีปฏิยานุพันธ์มูลฐาน (Non-elementary Integrals)

### 5. พื้นที่ระหว่างเส้นโค้ง (Area Between Curves)
* คำนวณพื้นที่ปิดล้อมระหว่าง $f(x)$ และ $g(x)$ พร้อมหาจุดตัดสลับฝั่งและแยกจุดสัมผัสอัตโนมัติ
* กราฟแรเงาพื้นที่ระหว่างเส้นโค้งด้วย Plotly (พร้อม Matplotlib สำรอง) และแสดงสูตรแยกช่วง $(\text{บน} - \text{ล่าง})$

### 6. ปริพันธ์ไม่ตรงแบบ (Improper Integrals)
* คำนวณปริพันธ์ไม่ตรงแบบทั้งช่วงอนันต์ $[a, \infty)$, $(-\infty, b]$, $(-\infty, \infty)$ และจุดไม่ต่อเนื่องที่ขอบหรือภายในช่วง
* จำแนกผลลัพธ์ชัดเจนเป็น 4 สถานะ: ลู่เข้า (`finite`), ลู่ออก (`divergent`), นอกโดเมนจำนวนจริง (`outside_domain`) และระบบยังคำนวณไม่ได้ (`unsupported`)

### 7. เครื่องมือและการประเมิน (Tools & Evaluation)
* **โครงสร้างบทเรียน 3 ส่วน (Three-Part Lesson Flow):** ทุกบทเรียนหลักทั้ง 6 บทจัดเรียงเหมือนกันคือ `01 แนวคิด`, `02 ลองคิดและทดลอง` (กิจกรรมสองทางรวม 34 สถานการณ์) และ `03 คำนวณและตรวจคำตอบ`
* **เครื่องคิดเลขสัญลักษณ์ SymPy (Solver):** คำนวณอนุพันธ์ อินทิกรัล และลิมิต พร้อม Math Keypad และรองรับสัญกรณ์แบบคนเขียนจริง (`|x|`, `sin^2(x)`)
* **แบบทดสอบแนวคิด (Diagnostic Quiz):** คลังข้อสอบแนวคิด 60 ข้อ ครอบคลุม 6 บทเรียน (10 ข้อ/บท) พร้อมคำใบ้ 3 ระดับ ข้อเสนอแนะรายตัวเลือก สุ่มตัวเลือก และบันทึกประวัติคะแนนในเซสชัน
* **แบบประเมินความพึงพอใจ (SUS Survey):** แบบสอบถาม System Usability Scale 10 ข้อ ลิงก์ Google Forms และ QR Code
* *(หมายเหตุ: โมดูลเสริม `riemann.py` และ `volume_revolution.py` ยังคงมี solver และชุดทดสอบครบถ้วน แต่ซ่อนจากเมนูหลักตามขอบเขต 6 บทเรียนปัจจุบัน)*

---

## 📂 สถาปัตยกรรมและโครงสร้างโปรเจกต์ (Project Architecture)

โปรเจกต์แยกความรับผิดชอบออกเป็น 5 ชั้นตามหลัก Separation of Concerns (SoC):

```text
calculus-integration-app/
├── app.py                      # Main entry point และ navigation router
├── pages/                      # หน้าจอส่วนต่อประสานผู้ใช้ (UI Presentation)
│   ├── home.py                 # หน้าแรก เมนูนำทาง และสรุปคะแนนล่าสุด
│   ├── limit_approach.py       # บทที่ 1: ลิมิตเข้าใกล้จุดและลิมิตที่อนันต์
│   ├── tangent.py              # บทที่ 2: เส้นสัมผัสและอนุพันธ์
│   ├── substitution.py         # บทที่ 3: การอินทิเกรตโดยการแทนตัวแปร (u-Substitution)
│   ├── by_parts.py             # บทที่ 4: การอินทิเกรตทีละส่วน (Integration by Parts)
│   ├── area_between.py         # บทที่ 5: พื้นที่ระหว่างเส้นโค้ง
│   ├── improper_integrals.py   # บทที่ 6: ปริพันธ์ไม่ตรงแบบ
│   ├── solver.py               # เครื่องคิดเลขสัญลักษณ์ SymPy
│   ├── quiz.py                 # แบบทดสอบแนวคิด 60 ข้อ (6 บทเรียน พร้อมคำใบ้)
│   ├── survey.py               # แบบประเมินความพึงพอใจ (SUS Questionnaire & QR Code)
│   ├── lessons.py              # ภาพรวมบทเรียนและเอกสารอ้างอิง
│   ├── history.py              # ประวัติคะแนนในเซสชัน
│   ├── creators.py             # คณะผู้จัดทำและอาจารย์ที่ปรึกษา
│   └── help.py                 # คู่มือการใช้งาน
├── utils/                      # ชั้นตรรกะการคำนวณ (Mathematical Logic & Solvers)
│   ├── keypad.py               # แผงปุ่มลัดสัญลักษณ์คณิตศาสตร์ (Shared Math Keypad)
│   ├── lesson_flow.py          # แถบนำทาง 3 ส่วน และกล่อง callout สไตล์ Bauhaus
│   ├── decision_cases.py       # กิจกรรมฝึกตัดสินใจสองทาง (u-Sub, By Parts และบทเรียนทั้ง 6 บท)
│   ├── practice_cases.py       # โหลดและจัดการสถานการณ์ฝึกสองทางจากข้อมูล JSON
│   ├── limit_solver.py         # คำนวณลิมิตสองด้าน ลิมิตที่อนันต์ และกฎโลปีตาล
│   ├── tangent_solver.py       # คำนวณความชันและสมการเส้นสัมผัส
│   ├── substitution_solver.py  # ตรรกะการแทนตัวแปร u และตรวจจับ Non-elementary
│   ├── by_parts_solver.py      # ตรรกะการอินทิเกรตทีละส่วน กฎ LIATE และแบบวนลูป
│   ├── area_solver.py          # คำนวณพื้นที่ระหว่างเส้นโค้ง จุดตัด และจุดสัมผัส
│   ├── improper_solver.py      # คำนวณปริพันธ์ไม่ตรงแบบและจำแนกสถานะ 4 แบบ
│   ├── sympy_solver.py         # เครื่องมือคำนวณ SymPy ทั่วไปและการทำความสะอาดอินพุต
│   ├── plotter.py              # วาดกราฟเชิงโต้ตอบด้วย Plotly พร้อม Matplotlib สำรอง
│   ├── quiz_engine.py          # ตัวโหลด สรุปคะแนน และตรวจข้อสอบแนวคิด 60 ข้อ
│   ├── math_render.py          # ตัวช่วยจัดรูปแบบ LaTeX / KaTeX และขั้นตอนวิธีทำ
│   ├── theory.py               # คลังทฤษฎีและแหล่งกำหนดบทเรียนที่ซ่อน
│   └── theme.py                # ธีมและส่วนประกอบ UI กลาง
├── data/
│   ├── lessons/                # เอกสารอ้างอิง Markdown ภาษาไทย (cal1/cal2)
│   ├── practice/               # สถานการณ์ฝึกสองทาง JSON สำหรับบทเรียนหลัก
│   └── quizzes/                # คลังข้อสอบ JSON และคลังข้อสอบแนวคิด 60 ข้อ (concept/)
├── tests/                      # ชุดทดสอบอัตโนมัติ (pytest tests/ -v ผ่านครบ 717/717 เคส)
└── docs/                       # ศูนย์รวมเอกสารโครงการ (ดูรายละเอียดใน docs/README.md)
```

---

## 📚 ศูนย์รวมเอกสารโครงการ (Documentation Hub)

ดูสารบัญเอกสารทั้งหมดอย่างละเอียดได้ที่ 📄 [docs/README.md](docs/README.md)

| หมวดหมู่เอกสาร | เอกสารสำคัญที่แนะนำ | รายละเอียด |
| :--- | :--- | :--- |
| **การสอบโครงร่าง** | [slide-deck.html](docs/proposal/slide-deck.html) | สไลด์นำเสนอ 20 สไลด์ พร้อม KaTeX |
| | [โครงร่างคณิตศาสตร์ประยุกต์.docx](docs/proposal/โครงร่างคณิตศาสตร์ประยุกต์.docx) | เล่มข้อเสนอโครงงานฉบับทางการ |
| | [proposal-defense-guide.html](docs/proposal/proposal-defense-guide.html) | คู่มือซักซ้อมตอบคำถามกรรมการ |
| **สถาปัตยกรรมระบบ** | [system-architecture-master.html](docs/architecture/system-architecture-master.html) | แผนผังสถาปัตยกรรมระบบแม่บท |
| **ตัวสาธิตต้นแบบ** | [master-interactive-demo.html](docs/mockup/master-interactive-demo.html) | สื่อจำลองแบบ Standalone (Canvas 2D) |
| **คู่มือนักศึกษา** | [windows-student-setup.md](docs/windows-student-setup.md) | ขั้นตอนติดตั้งและรันบน Windows |
| | [student-interactive-lesson-guide.md](docs/student-interactive-lesson-guide.md) | คู่มือการเขียนโค้ดเพิ่มบทเรียนใหม่ |

---

## 🛠️ วิธีการติดตั้งและรันระบบ (Quick Start)

### 1. ความต้องการของระบบ (Requirements)
* Python 3.11 หรือใหม่กว่า
* Git

### 2. รันบน Windows
เปิด PowerShell ในโฟลเดอร์ที่ต้องการ:
```powershell
git clone https://github.com/SubwatG/calculus-integration-app.git
cd calculus-integration-app
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
streamlit run app.py
```

### 3. รันบน Linux / macOS
```bash
git clone https://github.com/SubwatG/calculus-integration-app.git
cd calculus-integration-app
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
streamlit run app.py
```

เปิดเว็บเบราว์เซอร์ที่: `http://localhost:8501`

### 4. การรันชุดทดสอบ (Testing)
```bash
pytest tests/ -v
```

---

## 👥 ข้อมูลโครงงาน
* **สาขาวิชา:** คณิตศาสตร์ประยุกต์ (Applied Mathematics)
* **ภาควิชา:** วิทยาการคำนวณและเทคโนโลยีดิจิทัล คณะศิลปศาสตร์และวิทยาศาสตร์ มหาวิทยาลัยเกษตรศาสตร์ วิทยาเขตกำแพงแสน
* **ที่ปรึกษาโครงงาน:** อาจารย์กิตติพงศ์ ทรัพย์วัฒนาชัย
