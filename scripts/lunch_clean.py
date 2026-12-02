"""3일차 실습 C: 한빛식당 점심 기록 정제 — workbench/day3/outputs/lunch_rules.md의 규칙 표 그대로.

원본(labs/day3/lab-c/hanbit_lunch_log.csv)은 읽기만 합니다.
결과: workbench/day3/outputs/lunch_clean.csv (UTF-8 BOM) · lunch_clean_log.md
적용 순서: R1 → R2 → R3 → R4 → R5 → R10 → R6 → R7 → R8 → R9
R6 '수기 집계' 줄: 수강생 결정 = 뺀다
실행: uv run python scripts/lunch_clean.py
"""
import math
import re
from datetime import date
from pathlib import Path

import pandas as pd

SRC = "labs/day3/lab-c/hanbit_lunch_log.csv"
OUT_DIR = Path("workbench/day3/outputs")
OUT_CSV = OUT_DIR / "lunch_clean.csv"
OUT_LOG = OUT_DIR / "lunch_clean_log.md"
MANUAL_DECISION = "뺀다"  # R6 '수기 집계' 줄 — 수강생 결정

df = pd.read_csv(SRC, encoding="utf-8-sig", dtype=str, keep_default_na=False)
COLS = list(df.columns)
n_start = len(df)
log = []  # (규칙, 할 일, 고친/뺀 줄 수, 남은 줄 수)


def note(rule, what, n):
    log.append((rule, what, n, len(df)))


def half_up(x):
    return int(math.floor(x + 0.5))


# R1 날짜 → YYYY-MM-DD
def to_iso(s):
    s = s.strip()
    m = re.fullmatch(r"(\d{4})[-./](\d{1,2})[-./](\d{1,2})", s)
    if m:
        return date(int(m[1]), int(m[2]), int(m[3])).isoformat()
    m = re.fullmatch(r"(\d{1,2})월\s*(\d{1,2})일", s)
    if m:
        mo, d = int(m[1]), int(m[2])
        return date(2025 if mo >= 10 else 2026, mo, d).isoformat()
    raise ValueError(f"날짜를 읽을 수 없음: {s!r}")


new = df["날짜"].map(to_iso)
note("R1", "날짜를 YYYY-MM-DD로", int((new != df["날짜"]).sum()))
df["날짜"] = new

# R2 요일을 날짜에서 다시 계산 (실제 요일이 달랐던 줄만 셈)
KDAY = "월화수목금토일"
EN = {"Mon": "월", "Tue": "화", "Wed": "수", "Thu": "목", "Fri": "금"}
real = df["날짜"].map(lambda s: KDAY[date.fromisoformat(s).weekday()])
written = df["요일"].map(lambda s: EN.get(s, s[:1]))
note("R2", "요일을 날짜에서 다시 계산", int((written != real).sum()))
df["요일"] = real

# R3 휴무 줄 빼기
m = df["비고"].eq("휴무")
note_n = int(m.sum())
df = df[~m]
note("R3", "휴무 줄 빼기", note_n)

# R4 같은 날짜 두 줄 → 재집계 줄, 없으면 나중 줄
df = df.reset_index(drop=True)
df["_order"] = range(len(df))
df["_re"] = df["비고"].str.contains("재집계").astype(int)
before = len(df)
df = (df.sort_values(["날짜", "_re", "_order"])
        .drop_duplicates("날짜", keep="last")
        .sort_values("_order")
        .drop(columns=["_re"]))
note("R4", "같은 날짜 두 줄 → 한 줄", before - len(df))

# R5 식수 빈칸 빼기
m = df["식수"].eq("")
note_n = int(m.sum())
df = df[~m]
note("R5", "식수 빈칸 줄 빼기", note_n)

# R10 출근예정 빈칸 → 같은 요일 바로 앞 4개(출근예정 있는 줄)의 median 반올림
df = df.sort_values("날짜").reset_index(drop=True)
filled = []
for i in df.index[df["출근예정"].eq("")]:
    prev = df.loc[(df.index < i) & (df["요일"] == df.at[i, "요일"]) & df["출근예정"].ne("")]
    vals = prev["출근예정"].astype(float).tail(4)
    if len(vals) < 4:
        raise ValueError(f"{df.at[i, '날짜']}: 같은 요일 앞 기록이 4개 안 됨")
    v = half_up(vals.median())
    filled.append((df.at[i, "날짜"], list(vals.astype(int)), v))
    df.at[i, "출근예정"] = str(v)
note("R10", "출근예정 빈칸 채우기(같은 요일 앞 4개 median)", len(filled))

# R6 불가능한 식수 빼기 + '수기 집계' 줄은 수강생 결정대로
att = df["출근예정"].astype(float)
meal = df["식수"].astype(float)
manual = df["비고"].eq("수기 집계")
if MANUAL_DECISION == "×10 보정":
    df.loc[manual, "식수"] = (meal[manual] * 10).astype(int).astype(str)
    meal = df["식수"].astype(float)
    bad = ~manual & ((meal > att) | (meal < att * 0.2))
else:  # '뺀다'
    bad = manual | (meal > att) | (meal < att * 0.2)
r6_rows = df.loc[bad, ["날짜", "출근예정", "식수", "비고"]].values.tolist()
note_n = int(bad.sum())
df = df[~bad]
note("R6", f"불가능한 식수 줄 빼기('수기 집계' = {MANUAL_DECISION})", note_n)

# R7 날씨 네 가지로
WEATHER = {"맑": "맑음", "sunny": "맑음", "구름많음": "흐림", "cloudy": "흐림",
           "rain": "비", "우천": "비", "소나기": "비", "흐리고 비": "비",
           "snow": "눈", "": "모름"}
new = df["날씨"].map(lambda s: WEATHER.get(s, s))
note("R7", "날씨 네 가지로(빈칸 → 모름)", int((new != df["날씨"]).sum()))
df["날씨"] = new

# R8 최고기온 단위 떼기
new = df["최고기온"].str.replace("℃", "", regex=False).str.replace("°C", "", regex=False).str.strip()
note("R8", "최고기온 단위 · 공백 떼기", int((new != df["최고기온"]).sum()))
df["최고기온"] = new

# R9 이름 통일 (메뉴 + 행사 따로 세어 더함)
MENU = {"돈까스": "돈가스", "카레라이스": "카레", "제육": "제육볶음",
        "치킨마요덮밥": "치킨마요", "김치 찌개": "김치찌개"}
EVENT = {"외부손님": "외부 손님 방문", "전사교육": "전사 교육"}
n_menu = int(df["메인메뉴"].isin(MENU).sum())
n_event = int(df["행사"].isin(EVENT).sum())
df["메인메뉴"] = df["메인메뉴"].replace(MENU)
df["행사"] = df["행사"].replace(EVENT)
note("R9", f"이름 통일(메뉴 {n_menu} + 행사 {n_event})", n_menu + n_event)

# 마무리
df["월급날"] = df["월급날"].map({"Y": 1, "": 0}).astype(int)
df["출근예정"] = df["출근예정"].astype(int)
df["식수"] = df["식수"].astype(int)
df = df.sort_values("날짜")[COLS].reset_index(drop=True)

OUT_DIR.mkdir(parents=True, exist_ok=True)
df.to_csv(OUT_CSV, index=False, encoding="utf-8-sig")

lines = [
    "# 한빛식당 점심 기록 정제 로그 (가상 데이터)\n",
    "- 원본 `labs/day3/lab-c/hanbit_lunch_log.csv` → `workbench/day3/outputs/lunch_clean.csv`",
    "- 코드 `scripts/lunch_clean.py` · 규칙 `workbench/day3/outputs/lunch_rules.md`",
    f"- 처음 {n_start}줄 → 남은 {len(df)}줄 · 날짜 {df['날짜'].min()} ~ {df['날짜'].max()}",
    f"- R6 '수기 집계' 줄: **{MANUAL_DECISION}**\n",
    "| 적용 순서 | 규칙 | 할 일 | 고친(뺀) 줄 수 | 적용 뒤 남은 줄 |",
    "|---:|---|---|---:|---:|",
]
for k, (rule, what, n, left) in enumerate(log, 1):
    lines.append(f"| {k} | {rule} | {what} | {n} | {left} |")
lines += ["", "## R10으로 채운 출근예정\n", "| 날짜 | 같은 요일 앞 4개 | 채운 값 |", "|---|---|---:|"]
lines += [f"| {d} | {' · '.join(map(str, v))} | {x} |" for d, v, x in filled]
lines += ["", "## R6으로 뺀 줄\n", "| 날짜 | 출근예정 | 식수 | 비고 |", "|---|---:|---:|---|"]
lines += [f"| {d} | {a} | {m} | {b} |" for d, a, m, b in r6_rows]
OUT_LOG.write_text("\n".join(lines) + "\n", encoding="utf-8")
print("\n".join(lines))
print(f"\n저장: {OUT_CSV} · {OUT_LOG}")
