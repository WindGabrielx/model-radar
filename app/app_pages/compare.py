"""Which model for which task (CLAUDE.md §7 "Task fit", §9.4). Every recommendation shows the benchmarks behind it."""
import math

import altair as alt
import pandas as pd
import streamlit as st

from lib.i18n import _

from lib import data, ui

ui.page_header(_('เลือกโมเดลตามงาน'), ":material/rule:",
               _('อยากใช้ทำอะไร แล้วโมเดลไหนเหมาะ ทุกอันดับมาจากผลทดสอบจริงที่เปิดดูได้ ไม่ได้เดา'))
as_of = ui.freshness()

TASKS = {
    "coding": (_('เขียนโค้ด'), ":material/code:",
               _('เขียนโปรแกรม ทำหน้าเว็บ UI และเกม แก้บั๊ก')),
    "agent": (_('Agent / งานอัตโนมัติ'), ":material/smart_toy:",
              _('ให้โมเดลใช้ tool ทำงานหลายขั้นต่อกันเอง เช่น จองตั๋ว ค้นเว็บ เรียก API')),
    "bulk_data": (_('งานข้อมูลปริมาณมาก'), ":material/dataset:",
                  _('จัดหมวด ดึงข้อมูลจากเอกสาร แปลงรูปแบบ ทีละมากๆ')),
    "reasoning": (_('คิดวิเคราะห์ / วิจัย'), ":material/psychology:",
                  _('คำถามยากที่ต้องใช้ความรู้และเหตุผลหลายขั้น')),
    "specialist": (_('เอกสารเฉพาะทาง'), ":material/gavel:",
                   _('กฎหมาย การเงินและบัญชี การแพทย์')),
    "chat_writing": (_('แชท / เขียนบทความ'), ":material/chat:",
                     _('คุยเล่น ตอบลูกค้า เขียนบทความ roleplay')),
    "image": (_('สร้างภาพ'), ":material/image:",
              _('สร้างภาพ แก้ภาพ ออกแบบกราฟิกและโลโก้')),
}
EVIDENCE = {
    "strong": (":green-badge[:material/verified: " + _('หลักฐานแข็ง') + "]",
               _('มี benchmark วัดคุณภาพของงานนี้โดยตรง หลายตัว และครอบคลุมโมเดลส่วนใหญ่')),
    "medium": (":orange-badge[:material/info: " + _('หลักฐานปานกลาง') + "]",
               _('มี benchmark วัดคุณภาพโดยตรง แต่โมเดลที่มีคะแนนยังน้อย หรือข้อสอบน้อย')),
    "weak": (":red-badge[:material/warning: " + _('หลักฐานอ่อน') + "]",
             _('ยังไม่มี benchmark วัดคุณภาพของงานนี้โดยตรง จึงไม่จัดอันดับ แสดงแค่ว่าคนใช้อะไร ราคา และความเร็ว')),
}
BENCH = {
    ("design-arena", "codecategories"): _('Design Arena · โค้ดทั่วไป'),
    ("design-arena", "website"): _('Design Arena · เว็บไซต์'),
    ("design-arena", "uicomponent"): _('Design Arena · UI component'),
    ("design-arena", "gamedev"): _('Design Arena · เกม'),
    ("design-arena", "dataviz"): _('Design Arena · กราฟข้อมูล'),
    ("design-arena", "3d"): _('Design Arena · 3D'),
    ("design-arena", "image"): _('Design Arena · สร้างภาพ'),
    ("design-arena", "imageediting"): _('Design Arena · แก้ภาพ'),
    ("design-arena", "graphicdesign"): _('Design Arena · กราฟิก'),
    ("design-arena", "logo"): _('Design Arena · โลโก้'),
    ("design-arena", "svg"): _('Design Arena · SVG'),
    ("openrouter", "gpqa_diamond"): _('GPQA Diamond · คำถามวิทยาศาสตร์ระดับปริญญาเอก'),
    ("openrouter", "tau_bench_verified_airline"): _('τ-bench Airline · agent ใช้ tool ทำงานแทนลูกค้า'),
    ("openrouter", "search_browsecomp"): _('BrowseComp · ค้นหาข้อมูลยากบนเว็บ'),
    ("openrouter", "search_widesearch"): _('WideSearch · ค้นเว็บแบบกว้าง'),
    ("openrouter", "search_hle"): _("Humanity's Last Exam · ค้นเว็บช่วยตอบ"),
    ("openrouter", "search_dsqa"): _('DSQA · ค้นเว็บตอบคำถาม'),
    ("artificial-analysis", "intelligence_index"): _('Artificial Analysis · Intelligence Index'),
    ("artificial-analysis", "engineering_index"): _('Artificial Analysis · งานวิศวกรรม'),
    ("artificial-analysis", "legal_index"): _('Artificial Analysis · กฎหมาย'),
    ("artificial-analysis", "finance_and_accounting_index"): _('Artificial Analysis · การเงินและบัญชี'),
    ("artificial-analysis", "healthcare_and_medical_index"): _('Artificial Analysis · การแพทย์'),
    ("artificial-analysis", "economics_index"): _('Artificial Analysis · เศรษฐศาสตร์'),
    ("artificial-analysis", "strategy_and_ops_index"): _('Artificial Analysis · กลยุทธ์และปฏิบัติการ'),
}
SOURCE_HOW = {
    "design-arena": _('คนโหวตเลือกผลงานที่ดีกว่าแบบไม่เห็นชื่อโมเดล แล้วคิดเป็นคะแนน Elo'),
    "openrouter": _('OpenRouter รันข้อสอบชุดมาตรฐานเอง แล้ววัดสัดส่วนข้อที่ทำถูก'),
    "artificial-analysis": _('Artificial Analysis รวมผลข้อสอบหลายชุดเป็นดัชนี 0–100'),
}
ASPECT_TH = {"coding": _('เขียนโค้ด'), "reasoning": _('การให้เหตุผล'), "writing": _('การเขียน'),
             "accuracy": _('ความถูกต้อง'), "speed": _('ความเร็ว'), "pricing": _('ราคา'),
             "reliability": _('ความเสถียร'), "context_window": _('Context'),
             "user_experience": _('ประสบการณ์การใช้งาน'), "multimodal": _('Multimodal')}


def bench_label(source: str, benchmark: str) -> str:
    return BENCH.get((source, benchmark), f"{source} · {benchmark}")


def margin(p: float, n) -> float | None:
    """95% margin of error of an accuracy p (0-1) over n questions, in percentage points."""
    if n is None or pd.isna(n) or n <= 0:
        return None
    return 196 * math.sqrt(max(p * (1 - p), 0) / n)


def score_text(r) -> str:
    """One benchmark result in words, with its sample size: the evidence behind a number."""
    if r["source"] == "design-arena":
        s = f"Elo {r['score']:,.0f}"
        if pd.notna(r.get("win_rate")):
            s += " · " + _('ชนะ {0:.0f}%').format(r["win_rate"])
        if pd.notna(r.get("sample_size")):
            s += " · " + _('{0:,} แมตช์').format(int(r["sample_size"]))
        return s
    if r["source"] == "openrouter":
        s = _('ทำถูก {0:.1f}%').format(r["score"] * 100)
        m = margin(r["score"], r.get("sample_size"))
        if m is not None:
            s += f" ±{m:.1f}"
        if pd.notna(r.get("sample_size")):
            s += " · " + _('{0:,} ข้อ').format(int(r["sample_size"]))
        return s
    return _('{0:.1f} คะแนน').format(r["score"])


def fit_order(pcts: pd.DataFrame, need: int) -> list:
    """Model ids ranked by mean percentile, the same rule as mart.v_task_fit (used to re-rank for the checks)."""
    g = pcts.dropna(subset=["pct"]).groupby("model_id")["pct"].agg(["mean", "count"])
    return g[g["count"] >= need].sort_values(["mean", "count"], ascending=False).index.tolist()


ELO_CLOSE = 25     # Design Arena gives no error bar; with thousands of matches an Elo gap under ~25 is within noise
AA_CLOSE = 2       # Artificial Analysis index points (also no error bar): 1–2 points is treated as the same


def versus(src: str, a, b) -> tuple[str, int]:
    """Who is ahead on one benchmark, only when the gap is larger than its uncertainty. -> (text, +1 a / -1 b / 0)."""
    if pd.isna(a["score"]) or pd.isna(b["score"]):
        return _('มีคะแนนแค่ฝั่งเดียว'), 0
    if src == "openrouter":
        gap = (a["score"] - b["score"]) * 100
        room = (margin(a["score"], a["sample_size"]) or 0) + (margin(b["score"], b["sample_size"]) or 0)
        if abs(gap) <= room:
            return _('ใกล้เคียง (ต่าง {0:.1f} จุด อยู่ในช่วงคลาดเคลื่อน ±{1:.1f})').format(abs(gap), room), 0
        return _('{0} ดีกว่า {1:.1f} จุด (เกินช่วงคลาดเคลื่อน)').format(a["model"] if gap > 0 else b["model"], abs(gap)), (1 if gap > 0 else -1)
    if src == "design-arena":
        gap = a["score"] - b["score"]
        if abs(gap) < ELO_CLOSE:
            return _('ใกล้เคียง (Elo ต่าง {0:.0f})').format(abs(gap)), 0
        p = 1 / (1 + 10 ** (-abs(gap) / 400))
        return _('{0} ดีกว่า Elo {1:.0f} = คาดว่าชนะ {2:.0%} ของแมตช์').format(a["model"] if gap > 0 else b["model"], abs(gap), p), (1 if gap > 0 else -1)
    gap = a["score"] - b["score"]
    if abs(gap) <= AA_CLOSE:
        return _('ใกล้เคียง (ต่าง {0:.1f} คะแนน)').format(abs(gap)), 0
    return _('{0} ดีกว่า {1:.1f} คะแนน').format(a["model"] if gap > 0 else b["model"], abs(gap)), (1 if gap > 0 else -1)


# ------------------------------------------------------------------ task picker
# Only tasks the evidence can rank are offered: at least 3 still-available models with enough primary benchmarks.
# The rest are named with the reason, and come back by themselves once the benchmarks cover them (no code change).
MIN_RANKED = 3
evidence = data.task_evidence()
if evidence.empty:
    ui.empty_state(_('ยังไม่มีข้อมูลหลักฐาน'), _('รัน `python scripts/migrate.py` เพื่อโหลด seed/task_evidence.csv'))
    st.stop()
fit_all = data.task_fit()
need_by_task = (evidence[evidence["role"] == "primary"].groupby("task_id").size() / 2).apply(math.ceil)
ok = fit_all[fit_all["fit_score"].notna()
             & (fit_all["n_primary_with_data"] >= fit_all["task_id"].map(need_by_task).fillna(1))]
rankable = [t for t in TASKS if (ok["task_id"] == t).sum() >= MIN_RANKED]
held = [t for t in TASKS if t not in rankable]
if not rankable:
    ui.empty_state(_('ยังไม่มีงานที่จัดอันดับได้'), _('รอให้ pipeline โหลดผล benchmark (ขั้น or_benchmarks)'))
    st.stop()
task = st.segmented_control(_('อยากใช้ทำอะไร'), rankable, default=rankable[0], required=True, key="task",
                            format_func=lambda t: f"{TASKS[t][1]} {TASKS[t][0]}", bind="query-params",
                            width="stretch")
if held:
    no_bench = [t for t in held if evidence[(evidence["task_id"] == t) & (evidence["role"] == "primary")].empty]
    few = [t for t in held if t not in no_bench]
    notes = []
    if no_bench:
        notes.append(_('{0}: ยังไม่มี benchmark ที่วัดคุณภาพโดยตรง').format(", ".join(TASKS[t][0] for t in no_bench)))
    if few:
        notes.append(_('{0}: มีโมเดลที่ยังเปิดใช้ได้และมีคะแนนไม่ถึง {1} ตัว').format(", ".join(TASKS[t][0] for t in few), MIN_RANKED))
    st.caption(_('ยังไม่แสดง เพราะหลักฐานยังไม่พอ · ') + " · ".join(notes) + _(' · จะแสดงเองเมื่อมีคะแนนครบ'))
name, icon, desc = TASKS[task]
ev = evidence[evidence["task_id"] == task]
level = ev["evidence"].iloc[0]
primary = ev[ev["role"] == "primary"]
st.markdown(f"{EVIDENCE[level][0]} {desc}", help=EVIDENCE[level][1])

# Models in scope: sidebar vendor / tier / retired filters. The image task always looks at image models,
# the others at text models, whatever the "include image models" switch says.
models = data.models()
models = models[models["vendor_name"].isin(data.selected_vendors())]
if task == "image":
    models = models[models["output_type"] != "text"]
else:
    models = models[(models["output_type"] == "text") & models["tier"].isin(st.session_state.get("f_tiers") or data.TIERS)]
if not st.session_state.get("f_retired", False):
    models = models[models["status"] != "retired"]
models = models.assign(model=models["model_name"].map(ui.short_name))

bench_task = data.task_benchmark()
bench_task = bench_task[bench_task["task_id"] == task]
# Rank among every still-available model of the 5 vendors, the same set the percentile uses (not the sidebar filter).
bench_task = bench_task.assign(rank=bench_task.groupby(["source", "benchmark"])["score"].rank(ascending=False, method="min"))
bench = bench_task[bench_task["model_id"].isin(models["model_id"])]
bench_date = bench["snapshot_date"].max() if len(bench) else None
cols = ["model_id", "model", "vendor_name", "tier", "status", "retire_date", "blended_price_per_m",
        "throughput_p50", "latency_p50", "context_length", "quality"]

# ------------------------------------------------------------------ ranked tasks
if len(primary):
    fit = fit_all[fit_all["task_id"] == task].merge(models[cols], on="model_id")
    n_primary = int(primary.shape[0])
    need = math.ceil(n_primary / 2)          # a model must have at least half the task's benchmarks to be ranked
    ranked = fit[fit["fit_score"].notna() & (fit["n_primary_with_data"] >= need)]
    ranked = ranked.sort_values(["fit_score", "n_primary_with_data"], ascending=False)

    st.subheader(_('แนะนำสำหรับ{0}').format(name), icon=icon)
    ui.provenance("third-party", "derived",
                  note=_('คะแนนความเหมาะ 0–100 = เปอร์เซ็นไทล์เฉลี่ยใน benchmark หลักของงานนี้ เทียบกับโมเดลที่ยังเปิดใช้ได้ของ 5 ค่าย'))
    if ranked.empty:
        ui.empty_state(_('ยังจัดอันดับไม่ได้'),
                       _('โมเดลในตัวกรองนี้ยังมีคะแนนไม่พอ: ต้องมีคะแนนอย่างน้อย {0} จาก {1} benchmark หลัก และแต่ละ benchmark ต้องมีโมเดลที่ยังเปิดใช้ได้ให้เทียบอย่างน้อย 3 ตัว · ดูคะแนนดิบในตารางด้านล่าง').format(need, n_primary),
                       ":material/query_stats:")
    else:
        top = ranked.head(3)
        with st.container(horizontal=True, gap="medium"):
            for i, r in enumerate(top.itertuples(index=False), 1):
                with st.container(border=True, width="stretch", height="stretch", key=f"glow-pick-{i}"):
                    st.markdown(f"**{i}. {r.model}** {ui.vendor_badge(r.vendor_name)}")
                    st.metric(_('คะแนนความเหมาะ'), f"{r.fit_score:.0f} / 100",
                              help=_('ดีกว่าโมเดลอื่นประมาณ {0:.0f}% โดยเฉลี่ย ในแต่ละ benchmark หลักของงานนี้').format(r.fit_score))
                    rows = bench[(bench["model_id"] == r.model_id) & (bench["role"] == "primary")]
                    lines = [f"- {bench_label(b.source, b.benchmark)}: {score_text(b._asdict())} · "
                             + _('**อันดับ {0:.0f}** จาก {1}').format(b.rank, b.n_models)
                             for b in rows.itertuples(index=False)]
                    st.markdown("\n".join(lines) or "–")
                    st.caption(_('ราคาเฉลี่ย {0} / 1M tokens · {1} tokens/วินาที · หลักฐาน {2}/{3} benchmark').format(
                        ui.money(r.blended_price_per_m), ui.num(r.throughput_p50, 0), r.n_primary_with_data, n_primary))
        if len(ranked) < 3:
            st.caption(_('มีโมเดลที่จัดอันดับได้แค่ {0} ตัวในตัวกรองนี้').format(len(ranked)))
        # Accuracy over a few hundred questions has a real margin of error: say so when the top 3 overlap.
        if len(top) >= 2:
            tied = []
            for (src, b), g in bench[(bench["role"] == "primary") & (bench["source"] == "openrouter")
                                     & bench["model_id"].isin(top["model_id"])].groupby(["source", "benchmark"]):
                if len(g) < 2:
                    continue
                lo = (g["score"] * 100 - [margin(p, n) or 0 for p, n in zip(g["score"], g["sample_size"])]).max()
                hi = (g["score"] * 100 + [margin(p, n) or 0 for p, n in zip(g["score"], g["sample_size"])]).min()
                if hi >= lo:
                    tied.append(bench_label(src, b))
            if tied:
                st.info(_('ใน {0} คะแนนของโมเดลที่แนะนำซ้อนกันอยู่ในช่วงความคลาดเคลื่อน (±, ความเชื่อมั่น 95%) '
                          'จึงถือว่าใกล้เคียงกัน ลำดับ 1–3 ไม่ได้แปลว่าต่างกันจริง ให้ดูราคาและความเร็วประกอบ').format(", ".join(tied)),
                        icon=":material/balance:")
        st.caption(_('ใช้ค่ายอื่นอยู่? เลื่อนลงไปที่ "เทียบ 2 โมเดลเอง" เพื่อดูทีละ benchmark ว่าต่างกันจริงแค่ไหน'))

        # ------------------------------------------------------------ is the recommendation robust?
        # Three checks a sceptical reader can repeat: drop any one benchmark, look back over every stored
        # snapshot, and count how much measurement stands behind the top pick.
        prim = bench[bench["role"] == "primary"]
        keys = prim.dropna(subset=["pct"])[["source", "benchmark"]].drop_duplicates()
        top1, top3 = top["model_id"].iloc[0], top["model_id"].tolist()
        top1_name = top["model"].iloc[0]
        names = dict(zip(models["model_id"], models["model"]))

        loo = []
        if len(keys) >= 2:
            need_loo = max(1, math.ceil((n_primary - 1) / 2))
            for s, b in keys.itertuples(index=False):
                order = fit_order(prim[~((prim["source"] == s) & (prim["benchmark"] == b))], need_loo)
                loo.append({"dropped": bench_label(s, b), "first": names.get(order[0], "–") if order else "–",
                            "top3": ", ".join(names.get(m, m) for m in order[:3]),
                            "top1_rank": (order.index(top1) + 1) if top1 in order else None})

        hist = data.task_benchmark_history()
        hist = hist[(hist["task_id"] == task) & hist["model_id"].isin(models["model_id"])]
        over_time, in_top3 = [], {}
        for d, g in hist.groupby("snapshot_date"):
            order = fit_order(g, need)
            over_time.append({"date": d, **{m: (order.index(m) + 1) if m in order else None for m in top3}})
            for m in order[:3]:
                in_top3[m] = in_top3.get(m, 0) + 1
        over_time = pd.DataFrame(over_time)
        for m in top3:
            if m in over_time:
                over_time[m] = pd.to_numeric(over_time[m], errors="coerce")

        top1_rows = prim[prim["model_id"] == top1]
        matches = top1_rows.loc[top1_rows["source"] == "design-arena", "sample_size"].sum()
        questions = top1_rows.loc[top1_rows["source"] == "openrouter", "sample_size"].sum()
        n_sources = top1_rows["source"].nunique()

        st.subheader(_('ผลนี้เชื่อได้แค่ไหน'), icon=":material/verified_user:")
        ui.provenance("derived", note=_('ตรวจซ้ำจากข้อมูลชุดเดียวกัน ด้วยสูตรเดียวกันกับทุกค่าย ไม่มีการถ่วงน้ำหนักหรือคัดค่าย'))
        with st.container(horizontal=True, gap="medium"):
            with st.container(border=True, width="stretch", height="stretch"):
                if loo:
                    stay = sum(r["top1_rank"] == 1 for r in loo)
                    in3 = sum(r["top1_rank"] is not None and r["top1_rank"] <= 3 for r in loo)
                    st.metric(_('ตัด benchmark ออกทีละตัว'), _('{0}/{1} ครั้ง').format(stay, len(loo)),
                              help=_('ลองตัด benchmark หลักออกทีละตัวแล้วคิดคะแนนใหม่ นับว่าอันดับ 1 ยังเป็นอันดับ 1 กี่ครั้ง '
                                     'ถ้าผลขึ้นกับ benchmark ตัวเดียว ตัวเลขนี้จะต่ำ'))
                    st.caption(_('{0} ยังเป็นอันดับ 1 · ยังอยู่ใน 3 อันดับแรก {1}/{2} ครั้ง').format(top1_name, in3, len(loo)))
                else:
                    st.metric(_('ตัด benchmark ออกทีละตัว'), "–")
                    st.caption(_('งานนี้มี benchmark หลักที่ใช้ได้ตัวเดียว จึงทดสอบแบบนี้ไม่ได้'))
            with st.container(border=True, width="stretch", height="stretch"):
                if len(over_time):
                    first = int((over_time[top1] == 1).sum())
                    in3 = int((over_time[top1] <= 3).sum())
                    st.metric(_('ย้อนหลังทุกรอบที่วัด'), _('{0}/{1} รอบ').format(first, len(over_time)),
                              help=_('คิดอันดับใหม่จาก benchmark ทุกรอบที่ระบบเก็บไว้ ด้วยกติกาเดียวกัน นับว่าเป็นอันดับ 1 กี่รอบ '
                                     'รอบที่โมเดลยังไม่ออกหรือยังไม่มีคะแนนนับว่าไม่ติดอันดับ'))
                    st.caption(_('อันดับ 1 · อยู่ใน 3 อันดับแรก {0}/{1} รอบ · {2} ถึง {3}').format(
                        in3, len(over_time), ui.short_date(over_time["date"].min()), ui.short_date(over_time["date"].max())))
                else:
                    st.metric(_('ย้อนหลังทุกรอบที่วัด'), "–")
            with st.container(border=True, width="stretch", height="stretch"):
                amount = []
                if matches:
                    amount.append(_('{0:,} แมตช์โหวต').format(int(matches)))
                if questions:
                    amount.append(_('{0:,} ข้อสอบ').format(int(questions)))
                st.metric(_('หลักฐานเบื้องหลังอันดับ 1'), amount[0] if amount else _('{0} ดัชนี').format(len(top1_rows)),
                          help=_('จำนวนการวัดที่อยู่เบื้องหลังคะแนนของอันดับ 1 ยิ่งมากยิ่งไม่ใช่ความบังเอิญ · '
                                 'Artificial Analysis ไม่เปิดเผยจำนวนข้อ'))
                st.caption(" · ".join(amount[1:] + [_('จาก {0} แหล่งวัด, {1} benchmark').format(n_sources, len(top1_rows))]))

        # Say it plainly when the top pick does not pass its own checks, and name the model that does.
        top1_cov = int(top["n_primary_with_data"].iloc[0])
        weak_loo = bool(loo) and sum(r["top1_rank"] == 1 for r in loo) * 2 < len(loo)
        weak_time = len(over_time) >= 2 and int((over_time[top1] == 1).sum()) * 2 < len(over_time)
        if weak_loo or weak_time:
            why = []
            if top1_cov < n_primary:
                why.append(_('มีคะแนนแค่ {0} จาก {1} benchmark หลัก ถ้า benchmark ที่ขาดเป็นจุดอ่อน คะแนนเฉลี่ยจะดูสูงเกินจริง').format(top1_cov, n_primary))
            if weak_time:
                why.append(_('เป็นอันดับ 1 แค่ {0} จาก {1} รอบที่วัด').format(int((over_time[top1] == 1).sum()), len(over_time)))
            if weak_loo:
                why.append(_('อันดับ 1 เปลี่ยนเมื่อตัด benchmark บางตัวออก'))
            steady = max(in_top3.items(), key=lambda kv: kv[1]) if in_top3 else None
            msg = _('**อันดับ 1 ยังไม่นิ่ง:** {0} {1}').format(top1_name, " · ".join(why))
            if steady and steady[0] != top1:
                msg += _(' · ตัวที่ติด 3 อันดับแรกสม่ำเสมอที่สุดคือ **{0}** ({1}/{2} รอบ)').format(
                    names.get(steady[0], steady[0]), steady[1], len(over_time))
            st.warning(msg, icon=":material/report:")

        with st.expander(_('ดูรายละเอียดการตรวจซ้ำ'), icon=":material/manage_search:"):
            if loo:
                st.markdown(_('**ตัด benchmark ออกทีละตัว** แล้ว 3 อันดับแรกเปลี่ยนเป็นอะไร'))
                st.dataframe(pd.DataFrame(loo)[["dropped", "first", "top3"]], hide_index=True, width="stretch",
                             column_config={"dropped": _('ตัดออก'), "first": _('อันดับ 1 ใหม่'), "top3": _('3 อันดับแรกใหม่')})
            if len(over_time):
                st.markdown(_('**อันดับของ 3 ตัวที่แนะนำ ในแต่ละรอบที่วัด** (ว่าง = ยังไม่มีคะแนนพอในรอบนั้น)'))
                ot = over_time.assign(date=over_time["date"].map(ui.short_date)).set_index("date")
                ot.columns = [names.get(m, m) for m in ot.columns]
                st.dataframe(ot.T, width="stretch",
                             column_config={c: st.column_config.NumberColumn(c, format="%d") for c in ot.index})

        # ------------------------------------------------------------ where every vendor stands
        # One row per vendor, its best rank on each primary benchmark: answers "where is my vendor?" at a glance.
        pts = prim.dropna(subset=["rank"]).sort_values("rank").drop_duplicates(["vendor_name", "source", "benchmark"])
        if len(pts):
            st.subheader(_('แต่ละค่ายได้อันดับเท่าไรในแต่ละ benchmark'), icon=":material/leaderboard:")
            ui.provenance("third-party", "derived",
                          note=_('ตัวที่ดีที่สุดของแต่ละค่ายใน benchmark นั้น · อันดับ 1 = ดีที่สุด เทียบกับโมเดลที่ยังเปิดใช้ได้ทั้งหมดของ 5 ค่าย'))
            pts = pts.assign(col=[f"{bench_label(s, b)} " + _('({0} โมเดล)').format(n)
                                  for s, b, n in zip(pts["source"], pts["benchmark"], pts["n_models"])],
                             cell=[_('อันดับ {0:.0f} · {1}').format(r, names.get(m, m))
                                   for r, m in zip(pts["rank"], pts["model_id"])])
            grid = pts.pivot_table(index="vendor_name", columns="col", values="cell", aggfunc="first")
            order_v = pts.groupby("vendor_name")["rank"].mean().sort_values().index
            grid = grid.reindex(order_v).reset_index().assign(vendor_name=lambda d: ui.as_list(d["vendor_name"]))
            st.dataframe(grid, hide_index=True, width="stretch",
                         column_config={"vendor_name": ui.vendor_column(pinned=True),
                                        **{c: st.column_config.TextColumn(c) for c in grid.columns if c != "vendor_name"}})
            st.caption(_('เรียงค่ายตามอันดับเฉลี่ย · ช่องว่าง = ค่ายนี้ยังไม่มีโมเดลที่มีคะแนนใน benchmark นั้น · ตัวเลขดิบของทุกโมเดลอยู่ในตาราง "ทุกโมเดลที่มีคะแนน"'))

    # ---------------------------------------------------------------- best per vendor
    if len(ranked):
        left, right = st.columns([2, 3], gap="medium")
    else:
        left, right = None, st.container()
    if left is not None:
        with left, st.container(border=True, height="stretch"):
            st.subheader(_('ตัวที่ดีที่สุดของแต่ละค่าย'))
            ui.provenance("derived")
            best = ranked.drop_duplicates("vendor_name")
            missing_v = [v for v in data.selected_vendors() if v not in set(best["vendor_name"])]
            st.dataframe(best[["vendor_name", "model", "fit_score", "blended_price_per_m"]].assign(
                             vendor_name=lambda d: ui.as_list(d["vendor_name"])),
                         hide_index=True, width="stretch",
                         column_config={"vendor_name": ui.vendor_column(),
                                        "model": st.column_config.TextColumn(_('โมเดล')),
                                        "fit_score": st.column_config.ProgressColumn(_('คะแนนความเหมาะ'), min_value=0,
                                                                                     max_value=100, format="%.0f"),
                                        "blended_price_per_m": st.column_config.NumberColumn(_('ราคา $/1M'), format="$%.2f")})
            if missing_v:
                st.caption(_('ไม่มีคะแนนพอจะจัดอันดับ: {0}').format(", ".join(missing_v)))

    # ---------------------------------------------------------------- full table, one column per benchmark
    with right, st.container(border=True, height="stretch"):
        st.subheader(_('ทุกโมเดลที่มีคะแนน'))
        ui.provenance("third-party", "derived", note=_('ตัวเลขดิบของแต่ละ benchmark ชี้ที่หัวคอลัมน์เพื่อดูว่าวัดอะไร'))
        wide = bench[bench["role"] == "primary"].assign(col=lambda d: [bench_label(s, b) for s, b in zip(d["source"], d["benchmark"])])
        wide = wide.pivot_table(index="model_id", columns="col", values="score", aggfunc="max").reset_index()
        table = fit.merge(wide, on="model_id", how="left").sort_values(["fit_score", "n_primary_with_data"],
                                                                        ascending=False, na_position="last")
        table = table.assign(coverage=table["n_primary_with_data"].astype(str) + f"/{n_primary}",
                             vendor_name=ui.as_list(table["vendor_name"]))
        bcols = [c for c in wide.columns if c != "model_id"]
        cfg = {"vendor_name": ui.vendor_column(), "model": st.column_config.TextColumn(_('โมเดล'), pinned=True),
               "fit_score": st.column_config.ProgressColumn(_('ความเหมาะ'), min_value=0, max_value=100, format="%.0f"),
               "coverage": st.column_config.TextColumn(_('หลักฐาน'), help=_('มีคะแนนกี่ benchmark จาก benchmark หลักทั้งหมดของงานนี้')),
               "blended_price_per_m": st.column_config.NumberColumn(_('ราคา $/1M'), format="$%.2f"),
               "throughput_p50": st.column_config.NumberColumn(_('tokens/วินาที'), format="%.0f")}
        for c in bcols:
            src = next((s for (s, b), lab in BENCH.items() if lab == c), "")
            fmt = "%.0f" if src == "design-arena" else ("%.3f" if src == "openrouter" else "%.1f")
            cfg[c] = st.column_config.NumberColumn(c, format=fmt, help=SOURCE_HOW.get(src))
        st.dataframe(table[["model", "vendor_name", "fit_score", "coverage", *bcols, "blended_price_per_m", "throughput_p50"]],
                     hide_index=True, width="stretch", height=360, column_config=cfg)
        st.caption(_('จัดอันดับเฉพาะโมเดลที่มีคะแนนอย่างน้อย {0} จาก {1} benchmark หลัก').format(need, n_primary))

    # ---------------------------------------------------------------- head to head: check your own favourite
    cand = bench[bench["role"] == "primary"].drop_duplicates("model_id")
    if len(ranked) and cand["model_id"].nunique() >= 2:
        with st.container(border=True):
            st.subheader(_('เทียบ 2 โมเดลเอง'), icon=":material/compare_arrows:")
            ui.provenance("third-party", "derived",
                          note=_('ทีละ benchmark หลัก · บอกว่าใครดีกว่าก็ต่อเมื่อห่างกันเกินความคลาดเคลื่อน ไม่งั้นนับว่าใกล้เคียง'))
            order = ranked["model_id"].tolist() + [m for m in cand["model_id"] if m not in set(ranked["model_id"])]
            names_all = dict(zip(models["model_id"], models["model"]))
            vend = dict(zip(models["model_id"], models["vendor_name"]))
            label = {m: f"{names_all.get(m, m)} · {vend.get(m, '')}" for m in order}
            other = next((m for m in order[1:] if vend.get(m) != vend.get(order[0])), order[1])
            c1, c2 = st.columns(2, gap="medium")
            a_id = c1.selectbox(_('โมเดล A'), order, index=0, format_func=label.get, key=f"h2h_a_{task}")
            b_id = c2.selectbox(_('โมเดล B'), order, index=order.index(other), format_func=label.get, key=f"h2h_b_{task}")
            if a_id == b_id:
                st.caption(_('เลือก 2 โมเดลที่ต่างกัน'))
            else:
                p = bench[bench["role"] == "primary"].assign(model=lambda d: d["model_id"].map(names_all))
                rows, tally = [], {1: 0, -1: 0, 0: 0}
                for (s, bm), g in p.groupby(["source", "benchmark"], sort=False):
                    ra = g[g["model_id"] == a_id].to_dict("records")
                    rb = g[g["model_id"] == b_id].to_dict("records")
                    if not ra and not rb:
                        continue
                    blank = {"score": float("nan"), "sample_size": None, "model": ""}
                    ra, rb = (ra[0] if ra else blank), (rb[0] if rb else blank)
                    text, who = versus(s, ra, rb)
                    if ra is not blank and rb is not blank:
                        tally[who] += 1
                    rows.append({"bench": bench_label(s, bm),
                                 "a": score_text(ra) + _(' · อันดับ {0:.0f}').format(ra["rank"]) if ra is not blank else "–",
                                 "b": score_text(rb) + _(' · อันดับ {0:.0f}').format(rb["rank"]) if rb is not blank else "–",
                                 "verdict": text})
                na, nb = names_all.get(a_id), names_all.get(b_id)
                st.markdown(_('**{0}** ดีกว่าชัดเจน {1} benchmark · **{2}** ดีกว่าชัดเจน {3} benchmark · ใกล้เคียงกัน {4}').format(
                    na, tally[1], nb, tally[-1], tally[0]))
                st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch",
                             column_config={"bench": "Benchmark", "a": na, "b": nb, "verdict": _('สรุป')})
                st.caption(_('เกณฑ์ "ใกล้เคียง": ข้อสอบ OpenRouter ช่วง ±95% ของสองฝั่งซ้อนกัน · Design Arena ต่างกันไม่ถึง {0} Elo · '
                             'Artificial Analysis ต่างกันไม่เกิน {1} คะแนน (สองแหล่งหลังไม่เผยช่วงคลาดเคลื่อน จึงใช้เกณฑ์นี้แทน)').format(ELO_CLOSE, AA_CLOSE))

    # Few available models have a score (image): show the retired ones too, labelled, as a reference.
    if len(ranked) < 3:
        allb = data.task_benchmark_all()
        old = allb[(allb["task_id"] == task) & (allb["role"] == "primary") & (allb["status"] == "retired")
                   & allb["vendor_name"].isin(data.selected_vendors())]
        if len(old):
            with st.expander(_('คะแนนของรุ่นที่ปิดให้บริการแล้ว (ใช้อ้างอิงเท่านั้น)'), icon=":material/history:"):
                st.caption(_('รุ่นที่ปิดแล้วมีคะแนนใน Design Arena แต่รุ่นที่มาแทนยังไม่มี จึงแสดงไว้เพื่อเทียบ ไม่ได้นำไปจัดอันดับ'))
                rep = data.models().set_index("model_id")["status_replacement"]
                old = (old.sort_values("sample_size", ascending=False)
                          .drop_duplicates(["model_id", "benchmark"])
                          .assign(bench=lambda d: [bench_label(s, b) for s, b in zip(d["source"], d["benchmark"])],
                                  result=lambda d: [score_text(r) for r in d.to_dict("records")],
                                  replacement=lambda d: d["model_id"].map(rep),
                                  model=lambda d: d["model_name"].map(ui.short_name)))
                st.dataframe(old[["model", "bench", "result", "replacement"]], hide_index=True, width="stretch",
                             column_config={"model": _('โมเดล'), "bench": "Benchmark", "result": _('ผล'),
                                            "replacement": _('รุ่นที่มาแทน')})

# ------------------------------------------------------------------ what people use (all tasks)
usage = data.task_usage()
usage = usage[(usage["task_id"] == task) & usage["vendor_name"].isin(data.selected_vendors())]
with st.container(border=True):
    st.subheader(_('คนเลือกใช้อะไรในงานนี้'), icon=":material/groups:")
    ui.provenance("third-party", "derived",
                  note=_('สัดส่วนคำขอในงานนี้บน OpenRouter 7 วันล่าสุด · บอกว่าคนเลือกอะไร ไม่ได้บอกว่าตัวไหนเก่งกว่า (ของถูกมักถูกใช้มาก)'))
    if usage.empty:
        st.caption(_('ยังไม่มีข้อมูลการใช้งานของงานนี้'))
    else:
        u = usage.merge(data.models()[["model_id", "blended_price_per_m", "throughput_p50", "quality"]], on="model_id", how="left")
        u = u.assign(model=u["model_name"].map(ui.short_name)).nlargest(10, "task_usage_share")
        c1, c2 = st.columns([3, 2], gap="medium")
        with c1:
            chart = alt.Chart(u).mark_bar(cornerRadiusEnd=3).encode(
                x=alt.X("task_usage_share:Q", title=_('สัดส่วนคำขอในงานนี้'), axis=alt.Axis(format="%")),
                y=alt.Y("model:N", sort="-x", title=None),
                color=ui.vendor_color(),
                tooltip=[alt.Tooltip("model:N", title=_('โมเดล')),
                         alt.Tooltip("task_usage_share:Q", title=_('สัดส่วน'), format=".1%"),
                         alt.Tooltip("blended_price_per_m:Q", title=_('ราคา $/1M'), format="$.2f")])
            st.altair_chart(chart.properties(height=max(160, 32 * len(u))),
                            alt=_('โมเดลที่ถูกใช้มากที่สุดในงานนี้บน OpenRouter'))
        with c2:
            st.dataframe(u[["model", "task_usage_share", "blended_price_per_m", "throughput_p50", "quality"]],
                         hide_index=True, width="stretch",
                         column_config={"model": _('โมเดล'),
                                        "task_usage_share": st.column_config.NumberColumn(_('สัดส่วน'), format="percent"),
                                        "blended_price_per_m": st.column_config.NumberColumn(_('ราคา $/1M'), format="$%.2f"),
                                        "throughput_p50": st.column_config.NumberColumn(_('tokens/วินาที'), format="%.0f"),
                                        "quality": st.column_config.NumberColumn(_('Intelligence'), format="%.1f",
                                                                                 help=_('Artificial Analysis Intelligence Index: ความฉลาดรวม ไม่เฉพาะงานนี้'))})
        st.caption(_('OpenRouter บอกแค่ 10 อันดับแรกของแต่ละหมวดย่อย โมเดลที่ไม่ติดอันดับจึงไม่มีตัวเลข (ไม่ใช่ศูนย์)'))
        ui.openrouter_attribution(usage["as_of"].max(), "rankings")

# ------------------------------------------------------------------ developer opinion (context only, not scored)
aspects = ev.loc[ev["role"] == "opinion", "benchmark"].tolist()
if aspects:
    asp = data.sentiment_aspect_30d()
    asp = asp[asp["aspect"].isin(aspects) & asp["vendor_name"].isin(data.selected_vendors())]
    with st.expander(_('ความเห็นนักพัฒนาเรื่อง{0} (ประกอบเท่านั้น ไม่นำไปคิดคะแนน)').format(
            ", ".join(ASPECT_TH.get(a, a) for a in aspects)), icon=":material/forum:"):
        st.caption(_('จากคอมเมนต์ Hacker News 30 วันล่าสุด ให้คะแนนด้วยโมเดลในเครื่องที่ยังไม่ผ่านการวัดผล · '
                     'วัดน้ำเสียงของคอมเมนต์ ไม่ใช่ความพอใจต่อโมเดลโดยตรง และคอมเมนต์ HN มักเป็นการโต้แย้ง คะแนนจึงติดลบง่าย '
                     'ใช้เทียบระหว่างค่ายดีกว่าดูค่าเดี่ยวๆ'))
        if asp.empty:
            st.caption(_('ยังไม่มีคอมเมนต์ที่พูดถึงประเด็นนี้'))
        else:
            st.dataframe(asp.assign(aspect=asp["aspect"].map(ASPECT_TH), vendor_name=ui.as_list(asp["vendor_name"]))
                         [["vendor_name", "aspect", "score", "n_positive", "n_negative", "n"]],
                         hide_index=True, width="stretch",
                         column_config={"vendor_name": ui.vendor_column(), "aspect": _('ประเด็น'),
                                        "score": st.column_config.NumberColumn(_('คะแนน −1 ถึง +1'), format="%+.2f"),
                                        "n_positive": _('บวก'), "n_negative": _('ลบ'), "n": _('คอมเมนต์ทั้งหมด')})

# ------------------------------------------------------------------ method: the evidence map itself
with st.expander(_('หลักฐานที่ใช้และวิธีคิดคะแนน'), icon=":material/fact_check:"):
    role_th = {"primary": _('หลัก (ใช้จัดอันดับ)'), "supporting": _('ประกอบ (แสดง ไม่จัดอันดับ)'),
               "usage": _('การใช้งานบน OpenRouter'), "opinion": _('ความเห็นนักพัฒนา')}
    lines = []
    for role in ["primary", "supporting", "usage", "opinion"]:
        part = ev[ev["role"] == role]
        if part.empty:
            continue
        if role in ("primary", "supporting"):
            items = [bench_label(s, b) for s, b in zip(part["source"], part["benchmark"])]
        elif role == "opinion":
            items = [ASPECT_TH.get(b, b) for b in part["benchmark"]]
        else:
            items = [f"`{b}`" for b in part["benchmark"]]
        lines.append(f"**{role_th[role]}:** " + ", ".join(items))
    st.markdown("\n\n".join(lines))
    st.markdown(_('**คะแนนความเหมาะ** คิดแยกทีละ benchmark หลัก: เรียงคะแนนของโมเดลที่ยังเปิดใช้ได้ของ 5 ค่าย แล้วดูว่าโมเดลอยู่เปอร์เซ็นไทล์ที่เท่าไร (100 = ดีที่สุด, 0 = แย่ที่สุด) จากนั้นเฉลี่ยทุก benchmark หลักที่โมเดลมีคะแนน · ต้องมีคะแนนอย่างน้อยครึ่งหนึ่งของ benchmark หลักจึงจะถูกจัดอันดับ · benchmark ที่มีโมเดลให้เทียบไม่ถึง 3 ตัวจะไม่คิดเปอร์เซ็นไทล์ · ข้อสอบของ OpenRouter แสดงช่วงความคลาดเคลื่อน ± ที่ความเชื่อมั่น 95% ส่วน Design Arena และ Artificial Analysis ไม่ได้ให้ช่วงนี้ ความต่าง 1–2 คะแนนจึงถือว่าใกล้เคียงกัน · ถ้าโมเดลเดียวมีหลายเวอร์ชันใน Design Arena (เช่น Thinking, 2K) ใช้เวอร์ชันที่มีแมตช์มากที่สุด'))
    st.markdown(_('**ที่ไม่ได้นำมาคิด:** ราคา ความเร็ว การใช้งาน และความเห็นนักพัฒนา แสดงคู่กันเพื่อช่วยตัดสินใจ แต่ไม่รวมเป็นคะแนนเดียว'))
    for src, how in SOURCE_HOW.items():
        st.markdown(f"- **{src}**: {how}")
    st.markdown(_('**ตรวจสอบเองได้ที่ต้นทาง:** [Design Arena](https://www.designarena.ai) · '
                  '[Artificial Analysis](https://artificialanalysis.ai) · [OpenRouter](https://openrouter.ai) · '
                  'ทุกค่ายคิดด้วยสูตรเดียวกัน ไม่มีการถ่วงน้ำหนักหรือคัดค่ายออก ค่ายที่ไม่ติด 3 อันดับแรกดูอันดับของตัวเองได้ในตาราง "แต่ละค่ายได้อันดับเท่าไร"'))
    if bench_date is not None:
        st.caption(_('ที่มา: Design Arena, Artificial Analysis และ eval ของ OpenRouter ผ่าน OpenRouter /benchmarks ณ {0}').format(
            ui.th_date(bench_date)))
