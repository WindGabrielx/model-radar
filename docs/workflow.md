# Model Radar: ข้อมูลไหลอย่างไร

เอกสารนี้อธิบายเส้นทางของข้อมูลตั้งแต่ดึงจากแหล่งภายนอก ไปจนแสดงบน dashboard อ่านคู่กับแผนภาพด้านล่าง

![สถาปัตยกรรม Model Radar: แหล่งข้อมูล, n8n, Python worker, MongoDB, Supabase, NLP และ analytics, Streamlit](images/architecture.svg)

**สรุปสั้น:**
1. ทุกวัน 10:00 น. **n8n** สั่ง **Python worker** ให้ดึงข้อมูลจาก 5 แหล่ง
2. worker เก็บ **ข้อมูลดิบ** ไว้ใน **MongoDB** แล้วแปลงเป็นตารางลง **Supabase**
3. ขั้น **NLP** อ่านคอมเมนต์จาก MongoDB แล้วเขียนผล sentiment ลง Supabase
4. **Streamlit** อ่านจาก Supabase อย่างเดียวเพื่อแสดงผล

---

## 1. แหล่งข้อมูล (Data sources)

ทุกแหล่งเป็น API หรือหน้าเว็บสาธารณะที่ใช้ฟรีและอ่านอย่างเดียว ไม่มีการเรียกโมเดล AI แบบเสียเงิน

| แหล่ง | ได้อะไร | Limit ต่อรอบ |
|---|---|---|
| **OpenRouter API** | รายการโมเดลและราคา (`/models`), ความเร็วต่อผู้ให้บริการ (`/endpoints`), สัดส่วนการใช้งาน (`rankings-daily`), คะแนนคุณภาพ (`/benchmarks`), สัดส่วนประเภทงาน (`/tasks`) | Data API 30 ครั้งต่อนาที และ 500 ครั้งต่อวัน |
| **Hacker News** (Algolia API) | กระทู้ที่พูดถึงแต่ละ vendor และคอมเมนต์ในกระทู้ | ≤1,000 กระทู้ต่อ keyword; คอมเมนต์ 20 กระทู้ที่คุยมากสุด กระทู้ละ ≤500 |
| **Vendor RSS** | ข่าวจาก OpenAI และ DeepMind blog | ทั้ง feed |
| **GDELT** (DOC 2.0) | ข่าวจากสื่อทั่วโลก | ≤250 บทความต่อรอบ และเว้นอย่างน้อย 5 วินาทีระหว่างการเรียก |
| **หน้า vendor** | หน้า deprecation และ release notes ของ 5 vendor ซึ่งบอกวันปิดโมเดล | ทั้งหน้า |

---

## 2. n8n: ตัวตั้งเวลาและควบคุม (Orchestration)

n8n รันใน Docker และ**ทำหน้าที่ตั้งเวลา สั่งงาน ลองใหม่ และแจ้งเตือนเท่านั้น** logic ทั้งหมดอยู่ใน Python

![n8n workflow](images/n8n_workflow.png)

| ช่วง | node | ทำอะไร |
|---|---|---|
| เริ่มรอบ | `Daily 10:00` | ตั้งเวลาทุกวัน 10:00 น. (เวลาไทย) และเช็กซ้ำทุกชั่วโมงจนถึง 22:00 เผื่อตอน 10:00 คอมปิดอยู่ |
| | `Run now` | กดรันเองได้ |
| | `Start run` | ขอ `run_id` ใหม่จาก worker (1 รอบ = 1 `run_id`) |
| | `Run needed?` | ถ้าวันนี้รันครบแล้วจะไม่รันซ้ำ |
| งานหลัก | 01 OpenRouter models → 02 Endpoints | |
| | 03 Usage → 04 Benchmarks → 05 Tasks | |
| | 06 Hacker News → 06b Sentiment | |
| | 07 RSS + GDELT | |
| | 08 Lifecycle pages | |
| ปิดรอบ | `All steps done` | รอให้ทุกงานจบ |
| | 09 DQ checks | ตรวจคุณภาพข้อมูล |
| | `Alert: DQ failed` | แจ้งเตือนถ้ามีข้อที่เป็น fail |

แต่ละ node เรียก `POST http://worker:8000/run` พร้อม `run_id` และชื่อขั้น ถ้าขั้นใดล้ม ขั้นอื่นยังรันต่อ และรอบนั้นถูกบันทึกเป็น `partial`

---

## 3. Python worker: ดึงและแปลงข้อมูล

worker รันใน Docker และเป็นที่อยู่ของ logic ทั้งหมด (`worker/run_daily.py`, `worker/jobs/`) ทำงานตามลำดับนี้

1. **Fetch:** เรียก API ทุกครั้งโดยใส่ `User-Agent` ถ้าล้มจะลองใหม่ 3 ครั้ง (exponential backoff) และรอตาม `Retry-After` ที่ API บอก
2. **เก็บ raw ก่อน:** เขียน response ลง MongoDB ทันที ก่อนแปลงข้อมูล
3. **Parse และกรอง:**
   - เก็บเฉพาะโมเดลของ 5 vendor
   - แปลงราคาต่อ token เป็น USD ต่อ 1M token
   - รวมราคา `:batch` เข้ากับโมเดลหลัก
   - จับคู่ข่าวกับ vendor ด้วยกฎ keyword + คำบริบท
4. **Map model IDs:** จับคู่ชื่อโมเดลจากแต่ละแหล่งให้เป็นตัวเดียวกันผ่าน `core.map_model_alias` เช่น `claude-opus-5-5` = `anthropic/claude-opus-5.5`
5. **Upsert:** เขียนลง Supabase แบบ `INSERT … ON CONFLICT DO UPDATE` ตาม natural key รันซ้ำวันเดิมกี่ครั้งข้อมูลก็ไม่ซ้ำ
6. **Back-fill:** ถ้ามีวันที่ไม่ได้รัน รอบถัดไปจะดึงย้อนหลังให้เอง ได้แก่ usage สูงสุด 30 วัน, HN สูงสุด 30 วัน และ GDELT สูงสุด 90 วัน
7. **Log:** บันทึกทุกขั้นลง `ops.pipeline_run_log` ทั้งเวลาเริ่ม เวลาจบ สถานะ จำนวนแถว และ error

---

## 4. MongoDB Atlas: ข้อมูลดิบ (Raw landing zone)

เก็บ **response เต็มตามที่ได้มา** ไม่ตัดหรือแปลงอะไร 1 เอกสาร = 1 การเรียก API ยกเว้นคอมเมนต์ที่เก็บ 1 เอกสารต่อ 1 คอมเมนต์

| Collection | เก็บอะไร |
|---|---|
| `raw_openrouter` | response จาก OpenRouter ทั้ง 5 endpoint |
| `raw_news` | ผลค้น HN, RSS, GDELT |
| `raw_comments` | คอมเมนต์ HN (input ของ sentiment) |
| `raw_lifecycle_pages` | ข้อความเต็มของหน้า vendor พร้อม hash |

**ทำไมต้องเก็บ raw:**
- ราคาและความเร็วเป็น snapshot ที่ API ไม่เก็บประวัติให้ ถ้าวันหลังแก้ logic การแปลง หรืออยากใช้ฟิลด์ที่ยังไม่ได้ใช้ ก็**ประมวลผลวันเก่าใหม่จาก raw ได้**โดยไม่ต้องเรียก API ซ้ำ
- ตรวจสอบย้อนกลับได้ว่า API ส่งอะไรมาจริง

ถ้าต่อ MongoDB ไม่ได้ worker จะเขียน raw ลงไฟล์ `data/raw_spool/` แทน แล้วค่อยส่งขึ้นภายหลังด้วย `scripts/replay_raw_spool.py` ข้อมูลจึงไม่หาย

---

## 5. Supabase PostgreSQL: ข้อมูลที่พร้อมใช้

| Schema | เก็บอะไร | ใครเขียน |
|---|---|---|
| `core` | ตารางข้อเท็จจริง เช่น ราคาและความเร็วรายวัน, usage, benchmark, ข่าว, เหตุการณ์ lifecycle และผล sentiment | worker |
| `ops` | run log, ผล DQ, hash ของหน้าเว็บ, จำนวนข้อมูลในแต่ละที่ | worker |
| `mart` | SQL views ที่คำนวณ metric ให้ dashboard | migration เท่านั้น |

ไม่ใช้ schema `public` เพราะ Supabase เปิดให้เข้าถึงผ่าน REST API

---

## 6. NLP และ analytics

### Sentiment (อ่านคอมเมนต์จาก MongoDB แล้วเขียนผลลง Supabase)

| งาน | วิธี |
|---|---|
| Polarity (positive / negative / neutral / mixed) | โมเดล `cardiffnlp/twitter-roberta-base-sentiment-latest` (RoBERTa) รันบน CPU ในเครื่อง ไม่มีค่าใช้จ่าย ให้คะแนนทั้งคอมเมนต์และแต่ละประโยคย่อยที่พูดถึง aspect |
| Aspect (coding, pricing, speed … 10 หมวด) | รายการคำ (keyword lexicon) |
| Intent (comparison, complaint, question …) | กฎ (rules) |
| Vendor | หาคำ vendor ในคอมเมนต์ ถ้าไม่เจอ ใช้ vendor ของกระทู้ |

ให้คะแนนเฉพาะคอมเมนต์ใหม่ และบันทึก `model_version` กับทุกผลลัพธ์

### Metric (คำนวณใน SQL views)
- **Reference price:** ราคาจาก endpoint ของ vendor เอง ไม่ใช้ผู้ให้บริการที่ถูกที่สุด
- **Blended price:** `(3 × input + 1 × output) / 4`
- **Value score:** `quality / blended price` โดย quality คือ `intelligence_index` จาก Artificial Analysis
- **Price-change events:** วันที่ราคาต่างจาก snapshot ก่อนหน้า
- **Model status:** active / retiring / retired จากวันปิดที่ vendor ประกาศ

### Quality: คะแนนคุณภาพมาจากไหน

OpenRouter ไม่ได้ประเมินคุณภาพโมเดลเองเป็นหลัก `/benchmarks` รวมคะแนนจาก 3 แหล่ง และ dashboard ใช้แหล่งแรกเท่านั้น

**1. Artificial Analysis (263 แถว): แหล่งที่ dashboard ใช้**

Artificial Analysis เป็นบริษัทภายนอกที่รันชุดข้อสอบหลายชุดกับโมเดลเอง แล้วสรุปเป็นดัชนี 0–100 แยกเป็นแกนดังนี้ (ข้อมูล ณ 6 ธ.ค. 2026)

| แกน | จำนวนโมเดลที่มีคะแนน | ช่วงคะแนน |
|---|---|---|
| **`intelligence_index`** (ภาพรวม) | 73 | 3–65 |
| `engineering_index` | 73 | 10–73 |
| `finance_and_accounting_index` | 76 | 7–65 |
| `legal_index` | 76 | 7–64 |
| `economics_index` | 76 | 8–67 |
| `strategy_and_ops_index` | 80 | 5–67 |
| `healthcare_and_medical_index` | 63 | 6–65 |
| `multilingual_index` | 74 | 34–93 |
| `cyber_index` | 25 | 13–64 |
| `decision_index` | 23 | 58–76 |
| `openness_index` | 194 | 6–89 |

- **"Quality" บน dashboard = `intelligence_index`**
- `openness_index` วัดความเปิดของโมเดล (น้ำหนักและข้อมูลที่เปิดเผย) ไม่ได้วัดความเก่ง
- `coding_index` และ `agentic_index` มาจาก `/models` ไม่ใช่จาก `/benchmarks`
- โมเดลที่ไม่มี `intelligence_index` จะไม่มี value score

**2. Design Arena (1,301 แถว): ยังไม่ได้ใช้**

คนโหวตเปรียบเทียบผลงานของสองโมเดลโดยไม่รู้ว่าเป็นโมเดลไหน แล้วคิดเป็น Elo และ win rate แยกตามหมวด เช่น website, gamedev, uicomponent, dataviz, svg และ 3d

**3. OpenRouter (300 แถว): ยังไม่ได้ใช้**

OpenRouter รันข้อสอบเองและรายงาน accuracy กับต้นทุนต่อข้อ ได้แก่ `gpqa_diamond` (วิทยาศาสตร์ระดับป.เอก), `tau_bench_verified_airline` (งาน agent ที่ใช้ tool) และงานค้นเว็บอีก 4 ชุด

ข้อมูลของแหล่ง 2 และ 3 อยู่ใน raw ของ MongoDB ครบแล้ว ถ้าจะนำมาใช้ภายหลังก็ประมวลผลจาก raw ได้เลย

### Data-quality checks
ตรวจ 15 ข้อท้ายทุกรอบ เช่น key หมดอายุ, จำนวนโมเดลลดฮวบ, ราคาเปลี่ยนเกิน 50%, ข้อมูลซ้ำ, หน้าเว็บ parse ไม่ได้ ผลเป็น pass / warn / fail ถ้ามี fail ระบบจะแจ้งเตือนและไม่เขียนทับข้อมูลดีของวันก่อน

---

## 7. Streamlit: Dashboard

- อ่านเฉพาะ `mart.*` ด้วย user ที่**อ่านได้อย่างเดียว** (`streamlit_ro`) และไม่เรียก API ภายนอกเอง
- มี 6 หน้า ได้แก่ Overview, Price & value, Usage, News & sentiment, Lifecycle และ Pipeline health
- แสดงได้ทั้งภาษาไทยและอังกฤษ
- ทุกตัวเลขบอกที่มาว่าเป็น official (vendor), third-party (OpenRouter / Artificial Analysis) หรือ derived (เราคำนวณเอง)
- แสดงเวลาเป็นเวลาไทย แต่เก็บในฐานข้อมูลเป็น UTC

---

## 8. App สำหรับ label และการประเมินโมเดล

แยกจาก dashboard เพราะต้องเขียนข้อมูล

```
scripts/export_label_sample.py   → สุ่มคอมเมนต์ 300 อัน
labeler/labeler_app.py           → ให้คน label ทีละคอมเมนต์ (เก็บเป็น CSV ในเครื่อง ไม่แตะฐานข้อมูล)
scripts/eval_sentiment.py        → เทียบผลโมเดลกับ label → precision / recall / F1
```

---

## 9. หนึ่งวันของ pipeline

| ขั้น | เวลาโดยประมาณ |
|---|---|
| OpenRouter ทั้ง 5 ขั้น | ~2 นาที (`/endpoints` ใช้นานสุด เพราะเรียกทีละโมเดล) |
| Hacker News | ~2 นาที |
| Sentiment | ~8 นาทีสำหรับคอมเมนต์ราว 1,000 อัน บน CPU |
| RSS + GDELT | ~3 นาที (GDELT รอเป็นช่วงเพราะ rate limit) |
| Lifecycle + DQ | < 1 นาที |
| **รวม** | **ราว 15 นาที** |

**สิ่งที่ต้องพร้อมตอน 10:00:**
- คอมเปิดอยู่และ Docker Desktop ทำงาน
- เครือข่ายต่อ Supabase (พอร์ต 5432) ได้
- IP ของเครื่องอยู่ใน Atlas Network Access

รายละเอียดการแก้ปัญหาเมื่อรอบไม่รันหรือต่อฐานข้อมูลไม่ได้ อยู่ใน [data_notes.th.md](data_notes.th.md)
