"""3일차 실습 C: 한빛식당 밥 예보 페이지 — workbench/day3/outputs/hanbit_lunch.html 을 계산해서 쓴다.

입력: workbench/day3/outputs/lunch_clean.csv (깨끗한 표) · labs/day3/lab-c/nutritionist_memo.md (믿음 글)
지금 구역: 머리 · 영양사님 감 검증
페이지는 손으로 고치지 않는다 — 같은 입력이면 같은 페이지.
실행: uv run python scripts/lunch_page.py
"""
import html
import json
import re
from pathlib import Path

import pandas as pd

CLEAN = Path("workbench/day3/outputs/lunch_clean.csv")
MEMO = Path("labs/day3/lab-c/nutritionist_memo.md")
OUT = Path("workbench/day3/outputs/hanbit_lunch.html")
CHART_JS = "https://cdnjs.cloudflare.com/ajax/libs/Chart.js/4.4.1/chart.umd.min.js"
GAP = 2.0  # 100명당 2명 — 사람이 정한 '차이 있음' 선

df = pd.read_csv(CLEAN, encoding="utf-8-sig", keep_default_na=False)
df["per100"] = df["식수"] / df["출근예정"] * 100
df["최고기온_n"] = pd.to_numeric(df["최고기온"], errors="coerce")
base = df[df["행사"].eq("") & df["월급날"].eq(0)]  # 행사 없고 월급날 아닌 날

PERIOD = f"{df['날짜'].min()} ~ {df['날짜'].max()}"


def esc(s):
    return html.escape(str(s))


# ── 메모의 믿음 글 ──────────────────────────────────────────
memo = MEMO.read_text(encoding="utf-8")
beliefs_text = {}
for m in re.finditer(r"^(\d)\.\s+\*\*(.+?)\*\*\s*(.*)$", memo, re.M):
    beliefs_text[int(m[1])] = (m[2].strip(), m[3].strip())


# ── 감 검증 계산 ────────────────────────────────────────────
def mean(s):
    return float(s["per100"].mean())


def verdict(diff):
    """diff = 믿음 방향으로 잰 차이(양수면 믿음대로)."""
    if diff >= GAP:
        return "맞음"
    if diff <= -GAP:
        return "틀림"
    return "반만"


cards = []


def pair_card(no, a_label, a, b_label, b, diff, extra=""):
    cards.append({
        "no": no, "title": beliefs_text[no][0], "body": beliefs_text[no][1],
        "labels": [a_label, b_label],
        "values": [round(mean(a), 1), round(mean(b), 1)],
        "days": [len(a), len(b)],
        "diff": round(diff, 1), "badge": verdict(diff), "extra": extra,
    })


# 믿음 1 비 > 맑음
rain, sunny = base[base["날씨"].eq("비")], base[base["날씨"].eq("맑음")]
pair_card(1, "비 오는 날", rain, "맑은 날", sunny, mean(rain) - mean(sunny))

# 믿음 2 금 < 월–목
fri, mon_thu = base[base["요일"].eq("금")], base[base["요일"].isin(list("월화수목"))]
pair_card(2, "금요일", fri, "월–목", mon_thu, mean(mon_thu) - mean(fri))

# 믿음 3 메뉴별(높은 순) — 돈가스가 1등이고 2등보다 2명 이상
menu = (base.groupby("메인메뉴")["per100"].agg(["mean", "size"])
        .sort_values("mean", ascending=False))
top, second = menu.index[0], menu.index[1]
gap12 = float(menu["mean"].iloc[0] - menu["mean"].iloc[1])
if top == "돈가스":
    b3 = "맞음" if gap12 >= GAP else "반만"
else:
    b3 = "반만" if float(menu["mean"].iloc[0] - menu.at["돈가스", "mean"]) < GAP else "틀림"
don_rank = list(menu.index).index("돈가스") + 1
cards.append({
    "no": 3, "title": beliefs_text[3][0], "body": beliefs_text[3][1],
    "labels": list(menu.index), "values": [round(float(v), 1) for v in menu["mean"]],
    "days": [int(v) for v in menu["size"]],
    "diff": round(gap12, 1), "badge": b3,
    "extra": f"1등 {top} · 2등 {second} · 1–2등 차이 {gap12:.1f}명 · 돈가스는 {don_rank}등",
    "menu": True,
})

# 믿음 4 더우면 덜 온다: 31도 이상 < 25도 이상 31도 미만
hot = base[base["최고기온_n"] >= 31]
warm = base[(base["최고기온_n"] >= 25) & (base["최고기온_n"] < 31)]
pair_card(4, "31도 이상", hot, "25–31도 미만", warm, mean(warm) - mean(hot),
          extra=f"31도 이상인 날 {len(hot)}일")

# 믿음 5 월 < 화–목
mon, tue_thu = base[base["요일"].eq("월")], base[base["요일"].isin(list("화수목"))]
pair_card(5, "월요일", mon, "화–목", tue_thu, mean(tue_thu) - mean(mon))

# 메모에 없던 규칙: 월급날(모두) vs 보통 날
pay = df[df["월급날"].eq(1)]
pdiff = mean(pay) - mean(base)
cards.append({
    "no": 0, "title": "월급날", "body": "메모에 없던 규칙 — 데이터에서 따로 견줘 봤어요.",
    "labels": ["월급날", "보통 날"], "values": [round(mean(pay), 1), round(mean(base), 1)],
    "days": [len(pay), len(base)], "diff": round(pdiff, 1),
    "badge": "차이 있음" if abs(pdiff) >= GAP else "차이 작음",
    "extra": "월급날은 행사 여부와 상관없이 모두 · 보통 날은 행사 없고 월급날 아닌 날",
})


# ── 페이지 조각 ─────────────────────────────────────────────
def header():
    return f"""
<header class="head">
  <h1>한빛식당 밥 예보</h1>
  <p class="sub">(가상) 한빛정밀(주) 본사 구내식당 · 기록 기간 {esc(PERIOD)} · 만든 사람 총무팀 최 대리(가상)</p>
</header>"""


BADGE_CLASS = {"맞음": "ok", "반만": "half", "틀림": "bad", "차이 있음": "ok", "차이 작음": "half"}


def belief_card(c, i):
    if c.get("menu"):
        nums = f'<p class="nums">{esc(c["extra"])}</p>'
    else:
        a, b = c["values"]
        nums = (f'<p class="nums"><b>{esc(c["labels"][0])}</b> {a:.1f}명 '
                f'<span class="dim">({c["days"][0]}일)</span> · '
                f'<b>{esc(c["labels"][1])}</b> {b:.1f}명 '
                f'<span class="dim">({c["days"][1]}일)</span></p>')
        if c["extra"]:
            nums += f'<p class="dim small">{esc(c["extra"])}</p>'
    head = f"믿음 {c['no']}" if c["no"] else "메모에 없던 규칙"
    h = 300 if c.get("menu") else 120
    return f"""
  <article class="card">
    <div class="card-top"><span class="tag">{head}</span>
      <span class="badge {BADGE_CLASS[c['badge']]}">{esc(c['badge'])}</span></div>
    <h3>{esc(c['title'])}</h3>
    <p class="quote">{esc(c['body'])}</p>
    {nums}
    <div class="chart" style="height:{h}px"><canvas id="belief{i}"></canvas></div>
  </article>"""


def section_beliefs():
    body = "".join(belief_card(c, i) for i, c in enumerate(cards))
    return f"""
<section id="beliefs">
  <h2>영양사님 감 검증</h2>
  <p class="lead">출근 인원이 다른 날도 견줄 수 있게 <b>출근 100명당 식수</b>(식수 ÷ 출근예정 × 100)로 비교했어요.
  행사가 없고 월급날이 아닌 날 {len(base)}일만 썼습니다. 100명당 2명 이상 차이 나면 '차이 있음'으로 봤어요(사람이 정한 선).</p>
  <p class="legend"><span class="badge ok">맞음</span> 믿음대로 차이 있음
  <span class="badge half">반만</span> 차이가 2명보다 작음
  <span class="badge bad">틀림</span> 믿음과 반대로 차이 있음</p>
  <div class="grid">{body}
  </div>
</section>"""


CSS = """
:root{--bg:#f4f5f7;--card:#fff;--ink:#1d2430;--dim:#5f6b7a;--line:#e3e6ea;
--accent:#1c64d9;--warn:#d4431f;--gray:#8b939e}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);
font-family:'Noto Sans KR',sans-serif;font-size:16px;line-height:1.6;word-break:keep-all;overflow-wrap:break-word}
main{max-width:1080px;margin:0 auto;padding:24px 16px 48px}
.head h1{margin:0;font-size:30px}
.sub{margin:4px 0 0;color:var(--dim);font-size:15px}
section{margin-top:32px}
h2{font-size:22px;margin:0 0 8px;border-left:4px solid var(--accent);padding-left:10px}
.lead{color:var(--dim);margin:0 0 8px}
.legend{font-size:14px;color:var(--dim);display:flex;flex-wrap:wrap;gap:6px 10px;align-items:center}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:16px;margin-top:12px}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:16px;min-width:0}
.card-top{display:flex;justify-content:space-between;align-items:center}
.tag{font-size:14px;color:var(--dim)}
.card h3{margin:6px 0 4px;font-size:18px}
.quote{margin:0 0 8px;color:var(--dim);font-size:15px}
.nums{margin:0 0 4px;font-size:15px}
.dim{color:var(--dim)} .small{font-size:14px;margin:0}
.badge{display:inline-block;padding:2px 10px;border-radius:999px;font-size:14px;font-weight:700;color:#fff}
.badge.ok{background:var(--accent)} .badge.half{background:var(--gray)} .badge.bad{background:var(--warn)}
.chart{position:relative;width:100%;margin-top:8px}
@media (max-width:420px){.grid{grid-template-columns:1fr}.head h1{font-size:26px}}
"""

JS = """
const D = JSON.parse(document.getElementById('data').textContent);
const css = getComputedStyle(document.documentElement);
const C = {ok: css.getPropertyValue('--accent').trim(), bad: css.getPropertyValue('--warn').trim(),
           gray: css.getPropertyValue('--gray').trim(), line: css.getPropertyValue('--line').trim()};
Chart.defaults.font.family = "'Noto Sans KR', sans-serif";
Chart.defaults.font.size = 14;
D.beliefs.forEach((c, i) => {
  const colors = c.menu ? c.labels.map(l => l === '돈가스' ? C.ok : C.gray)
                        : [C.ok, C.gray];
  new Chart(document.getElementById('belief' + i), {
    type: 'bar',
    data: {labels: c.labels, datasets: [{data: c.values, backgroundColor: colors, borderRadius: 4}]},
    options: {
      indexAxis: 'y', responsive: true, maintainAspectRatio: false, animation: false,
      plugins: {legend: {display: false},
                tooltip: {callbacks: {label: t => `100명당 ${t.raw.toFixed(1)}명 (${c.days[t.dataIndex]}일)`}}},
      scales: {x: {beginAtZero: true, grid: {color: C.line}, title: {display: true, text: '출근 100명당 식수'}},
               y: {grid: {display: false}}}
    }
  });
});
"""


def page(sections):
    data = json.dumps({"beliefs": cards}, ensure_ascii=False)
    return f"""<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>한빛식당 밥 예보</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Noto+Sans+KR:wght@400;700&display=swap" rel="stylesheet">
<style>{CSS}</style>
</head>
<body>
<main>{''.join(sections)}
</main>
<script id="data" type="application/json">{data}</script>
<script src="{CHART_JS}"></script>
<script>{JS}</script>
</body>
</html>
"""


OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(page([header(), section_beliefs()]), encoding="utf-8")

# ── 끝나면 보여 줄 것 ───────────────────────────────────────
print(f"기준(행사 없고 월급날 아닌 날): {len(base)}일 · 기록 기간 {PERIOD}\n")
print("| 구분 | 견준 두 숫자(출근 100명당) | 믿음 방향 차이 | 배지 |")
print("|---|---|---:|---|")
for c in cards:
    head = f"믿음 {c['no']} {c['title']}" if c["no"] else "메모에 없던 규칙: 월급날"
    if c.get("menu"):
        nums = " · ".join(f"{l} {v:.1f}" for l, v in zip(c["labels"], c["values"]))
    else:
        nums = (f"{c['labels'][0]} {c['values'][0]:.1f} ({c['days'][0]}일) vs "
                f"{c['labels'][1]} {c['values'][1]:.1f} ({c['days'][1]}일)")
        if c["extra"] and c["no"] == 4:
            nums += f" · {c['extra']}"
    print(f"| {head} | {nums} | {c['diff']:+.1f} | {c['badge']} |")
print(f"\n저장: {OUT} ({OUT.stat().st_size:,} bytes)")
