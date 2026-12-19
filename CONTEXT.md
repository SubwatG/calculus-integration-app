# Context

## Integration

อินทิเกรต (integration) คือหัวข้อหลักของแอป ใช้ครอบคลุมทั้งแนวคิดปฏิยานุพันธ์และการสะสมในระดับแคลคูลัสเบื้องต้น

## Lesson (interactive)

บทเรียน (lesson) ในปัจจุบันคือบทเรียน interactive ที่ประกอบด้วย 5 ส่วนต่อบท:
theory dict ใน `utils/theory.py`, solver ใน `utils/<topic>_solver.py`,
plotter ใน `utils/plotter.py`, หน้า UI ใน `pages/<topic>.py` และ test ใน `tests/`

ทุกโมดูล (tangent, limit, riemann, substitution, by_parts, area_between, improper, volume)
ได้รับการพัฒนาเสร็จสมบูรณ์แบบ interactive พร้อม solver, plotter, dynamic keypad
โดย 6 บทเรียนหลักใช้โครงสร้าง 3 ส่วน (แนวคิด, ลองคิดและทดลอง 34 สถานการณ์, คำนวณและตรวจคำตอบ)
พร้อมคลังข้อสอบแนวคิด 60 ข้อ และผ่านชุดทดสอบทั้งหมด 717 ข้อเรียบร้อยแล้ว (100% test passing)

## Reference content

`data/lessons/*.md` (60 ไฟล์ แบ่ง cal1/cal2) คือเอกสารอ้างอิงฉบับเต็ม
ไม่ใช่บทเรียนหลัก เปิดดูได้ใน tab "เอกสารอ้างอิง" ของหน้าเรียน

## Quiz

แบบทดสอบ (quiz) คือชุดคำถาม multiple choice ที่ตรวจด้วยคำตอบที่กำหนดไว้ และต้องมี explanation ทุกข้อ

## Score

คะแนน (score) คือผลรวมคำตอบถูกของ quiz ใน session ปัจจุบัน เก็บผ่าน `st.session_state`
