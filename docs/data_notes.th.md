# บันทึกเรื่องข้อมูล: raw ใน MongoDB, ช่วงข้อมูลขาด และตัวเลขข่าว HN

บันทึกจากการตรวจสอบเมื่อ 3 ธ.ค. 2026 อธิบายว่าระบบเก็บอะไร ทำไมบางตัวเลขบน dashboard ดูแปลก และต้องทำอะไรเมื่อเกิดปัญหาซ้ำ

---

## 1. MongoDB เก็บอะไร

MongoDB (database `ai_model_tracker`) คือที่เก็บ **raw** ทุกครั้งที่ยิง API หรือดึงหน้าเว็บ ระบบจะเก็บ response ตามที่ได้มาจริงไว้ก่อน แล้วค่อยแปลงเป็นตารางใน Supabase ถ้าวันหลังพบว่าโค้ดแปลงข้อมูลผิด หรืออยากดึงฟิลด์เพิ่ม ก็ประมวลผลวันเก่าใหม่จาก raw ได้โดยไม่ต้องยิง API ซ้ำ

| Collection | เก็บอะไร |
|---|---|
| `raw_openrouter` | response จาก OpenRouter: `/models`, `/endpoints` ของแต่ละโมเดล, rankings-daily, `/benchmarks`, classifications/task |
| `raw_news` | ผลค้นข่าว: Hacker News stories, RSS ของ OpenAI และ DeepMind, GDELT |
| `raw_comments` | คอมเมนต์ Hacker News ทีละคอมเมนต์ ใช้เป็น input ของ sentiment |
| `raw_lifecycle_pages` | ข้อความเต็มของหน้า deprecation หรือ release notes ของ 5 vendor พร้อม hash |

แต่ละเอกสารมีฟิลด์ต่อไปนี้:
- `source`: มาจาก API ไหน
- `request_key`: ขอข้อมูลของอะไร เช่น model id, คำค้น หรือ comment id
- `request_url`
- `run_id`: ผูกกับ `ops.pipeline_run_log`
- `fetched_at` และ `fetched_date`: เวลาที่ดึงมา
- `http_status`
- `content_hash`
- `payload`: response ตัวจริงที่ไม่ได้แก้ไข

ใครใช้ข้อมูลนี้:
- **Sentiment** อ่านคอมเมนต์จาก `raw_comments` มาให้คะแนน ถ้าต่อ MongoDB ไม่ได้ ขั้นนี้จะถูกข้ามทั้งขั้น
- **`scripts/export_label_sample.py`** อ่านจาก `raw_comments` เหมือนกัน
- **Dashboard** ไม่ได้อ่าน MongoDB โดยตรง อ่านแค่ Supabase (`mart.*`) และเห็นแค่จำนวนเอกสารที่ขั้น DQ นับไว้

---

## 2. การ์ด "เอกสาร raw ใน MongoDB" ขึ้น 0

### อาการ
หน้า Pipeline health แสดงจำนวนเอกสาร raw ใน MongoDB เป็น 0 ทั้งที่ Supabase มีข้อมูลปกติ

### สาเหตุ
1. worker ต่อ Atlas ไม่ได้ และได้ error `SSL handshake failed … TLSV1_ALERT_INTERNAL_ERROR` ซึ่งเป็นอาการปกติเมื่อ **IP ของเครื่องไม่อยู่ใน Atlas Network Access** เพราะ IP สาธารณะของเน็ตบ้านเปลี่ยน
2. เมื่อต่อไม่ได้ `RawStore` ([worker/tracker/common.py](../worker/tracker/common.py)) จะเขียน raw ลงไฟล์ `data/raw_spool/<วันที่>_<collection>.jsonl` แทน **ข้อมูลไม่หาย**
3. ขั้น DQ นับเอกสารใน MongoDB เฉพาะตอนที่ต่อได้ ([worker/jobs/dq_checks.py](../worker/jobs/dq_checks.py)) พอต่อไม่ได้จึงไม่มีแถวของ MongoDB การ์ดเลยขึ้น 0 ซึ่งไม่ได้แปลว่าใน Atlas ไม่มีข้อมูล

### วิธีแก้
1. หา IP สาธารณะของเครื่อง `ipconfig` ใช้ไม่ได้ เพราะแสดงแค่ IP ภายในวง LAN (`192.168.x.x`) ให้ใช้วิธีใดวิธีหนึ่ง:
   - ใน Atlas ไปที่ **Network Access** กด **Add IP Address** แล้วกด **Add Current IP Address**
   - หรือรัน `curl.exe https://api.ipify.org` ใน PowerShell
   - ไม่ควรใช้ `0.0.0.0/0`
2. ส่งไฟล์ spool ที่ค้างขึ้น MongoDB โฟลเดอร์ `scripts/` ไม่ได้ถูกคัดลอกเข้า worker container จึงต้องส่งตัว script เข้าไปทาง stdin:
   ```bash
   sed '/sys.path.insert/d' scripts/replay_raw_spool.py \
     | MSYS_NO_PATHCONV=1 docker compose exec -T -e PYTHONPATH=/app/worker worker python -
   ```
   - การส่งเป็น upsert จึงรันซ้ำได้ไม่เสียหาย
   - ไฟล์ที่ส่งแล้วจะถูกเปลี่ยนชื่อเป็น `.replayed` ไม่ได้ลบทิ้ง
3. อัปเดตตัวเลขบน dashboard:
   ```bash
   MSYS_NO_PATHCONV=1 docker compose exec -T worker python /app/worker/run_daily.py --only dq_checks
   ```

ถ้าเครื่องสลับเครือข่ายบ่อย เช่นใช้ VPN หรือเน็ตที่ทำงาน IP จะเปลี่ยนตามไปด้วย ให้เพิ่ม IP ของทุกเครือข่ายที่ใช้ประจำไว้ใน Atlas

---

## 3. วันที่ pipeline ไม่ได้รัน เติมย้อนหลังได้แค่ไหน

ถ้าคอมปิดหรือ Docker ไม่ได้เปิดตอน 10:00 รอบของวันนั้นจะไม่รัน รอบถัดไปจะเติมย้อนหลังให้เองเฉพาะแหล่งที่ API มีข้อมูลย้อนหลัง

| ข้อมูล | เติมย้อนหลังได้ไหม | หมายเหตุ |
|---|---|---|
| Usage (rankings-daily) | ได้ อัตโนมัติ | ดึงย้อนตั้งแต่วันล่าสุดที่มีข้อมูล สูงสุด 30 วัน |
| Hacker News stories และ comments | ได้ อัตโนมัติ | หน้าต่างย้อนไปถึงรอบที่สำเร็จล่าสุด สูงสุด 30 วัน |
| RSS (OpenAI, DeepMind) | ได้บางส่วน | feed มีแค่รายการล่าสุด ถ้าขาดนานมากอาจไม่ครบ |
| GDELT | ได้ อัตโนมัติ | GDELT เก็บย้อนหลังได้ 3 เดือน แต่โดน rate limit (429) บ่อย ถ้าโดนก็รอรอบถัดไป |
| Sentiment | ได้ อัตโนมัติ | ให้คะแนนเฉพาะคอมเมนต์ที่ยังไม่มีคะแนน **ต้องต่อ MongoDB ได้** |
| `/models` (ราคา), `/endpoints` (ความเร็ว), `/benchmarks`, `/tasks`, หน้า lifecycle | **ไม่ได้** | API ส่งกลับแค่สถานะ ณ วันที่เรียก วันที่ขาดจึงขาดถาวร |

ตัวอย่างจริง: ช่วง 28 พ.ย. ถึง 2 ธ.ค. 2026 pipeline ไม่ได้รัน
- Usage, HN และ RSS ถูกเติมครบในรอบ 3 ธ.ค.
- ราคา ความเร็ว และ benchmark ของ 5 วันนั้นไม่มี
- `price_change` ยังจับได้จากการเทียบ snapshot 27 พ.ย. กับ 3 ธ.ค.

---

## 4. ตัวเลขข่าวบน dashboard มาจาก Hacker News ไม่ใช่หน้าบทความ

### อาการ
ข่าว "Anthropic and OpenAI should release their secret internal models" บนหน้าบทความ dwarkesh.com มี **266 ไลก์และ 43 คอมเมนต์** แต่ dashboard แสดง **769 และ 495**

### คำอธิบาย
ตัวเลขถูกทั้งสองฝั่ง แต่มาจากคนละเว็บ

| ที่มา | ไลก์ / คะแนน | คอมเมนต์ |
|---|---|---|
| หน้าบทความ dwarkesh.com | 266 ไลก์ | 43 |
| กระทู้ Hacker News ที่ dashboard ใช้ | 769 points | 495 |

- ข่าวจาก HN ใน dashboard คือ**กระทู้บน Hacker News** ที่มีคนนำลิงก์บทความไปโพสต์
- คอลัมน์ `points` และ `num_comments` คือคะแนนโหวตและจำนวนคอมเมนต์**ในกระทู้ HN** ตามที่ HN Algolia รายงาน เราไม่ได้นับเอง
- คอลัมน์ "ต้นฉบับ" ลิงก์ไปหน้าบทความต้นทาง จึงเห็นตัวเลขของบล็อกซึ่งเป็นคนละชุด
- จำนวนคอมเมนต์ของ HN นับ**ทุกชั้น**รวมการตอบกลับ ไม่ใช่แค่คอมเมนต์ชั้นบนสุด
- ตัวเลขอาจต่างจาก HN ตอนนี้เล็กน้อย เพราะเป็นค่า ณ เวลาที่ดึงมา และคนยังคอมเมนต์เพิ่มได้
- ข่าวจาก RSS และ GDELT ไม่มี points และไม่มีคอมเมนต์

คอมเมนต์ที่ใช้ทำ sentiment มาจากกระทู้ HN ทั้งหมด ไม่ได้มาจากหน้าบทความ

---

## 5. คอมเมนต์ผูกกับข่าวถูกต้องไหม

### วิธีดึงคอมเมนต์
สำหรับ 20 กระทู้ที่คนคุยมากที่สุดในแต่ละรอบ ระบบดึงคอมเมนต์ด้วย `tags=comment,story_<id>` ได้สูงสุด 500 คอมเมนต์ต่อกระทู้ต่อรอบ ([worker/jobs/news.py](../worker/jobs/news.py))

### ผลตรวจเมื่อ 3 ธ.ค. 2026 (12,375 คอมเมนต์)

| การตรวจ | ผล |
|---|---|
| สุ่ม 40 คอมเมนต์ไปถาม HN ว่าอยู่ใต้กระทู้ไหน | ตรงกับที่เราเก็บ 40/40 |
| คอมเมนต์ที่ไม่มีข่าวแม่ใน `core.fact_news_item` | 0 |
| ชื่อกระทู้ที่เก็บพร้อมคอมเมนต์ไม่ตรงกับชื่อใน `fact_news_item` | 0 |
| `story_id` ใน `core.fact_comment_sentiment` ไม่ตรงกับ raw | 0 จาก 6,984 |

### ข้อควรรู้
- โค้ดบันทึก `story_id` เป็นเลขกระทู้ที่**เราขอไป** ไม่ได้ใช้ค่า `story_id` ที่ HN ส่งกลับมากับแต่ละคอมเมนต์ ผลตรวจข้างบนยืนยันว่าตอนนี้ตรงกัน ถ้าจะให้แน่นขึ้นอีก ให้เก็บค่า `story_id` จาก HN ไว้ใน payload ด้วย
- กระทู้ใหญ่ เช่นกระทู้ IPO ของ Anthropic มีคอมเมนต์ 600–2,300 อัน ซึ่งส่วนใหญ่คุยเรื่องหุ้นและการเงิน ไม่ใช่ตัวโมเดล กระทู้แบบนี้จึงอาจดึง sentiment ของ vendor ไปทางใดทางหนึ่ง ควรพิจารณากรองหรือลดน้ำหนักกระทู้ที่ไม่เกี่ยวกับตัวโมเดล ตอนนี้ยังไม่ได้ทำ
