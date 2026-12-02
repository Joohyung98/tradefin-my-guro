"""3일차 실습 C: 한빛식당 점심 기록 품질 진단 — 읽기 전용.

원본(labs/day3/lab-c/hanbit_lunch_log.csv, UTF-8 BOM)을 고치지 않고 엉망인 곳만 셉니다.
결과 보고서: workbench/day3/outputs/lunch_quality.md
실행: uv run python scripts/lunch_quality.py
"""
import re
from datetime import date
from pathlib import Path

import pandas as pd

SRC = "labs/day3/lab-c/hanbit_lunch_log.csv"
OUT = Path("workbench/day3/outputs/lunch_quality.md")

df = pd.read_csv(SRC, encoding="utf-8-sig", dtype=str, keep_default_na=False)
df.index = df.index + 2  # 인덱스 = CSV 줄 번호(1줄은 머리글)

KDAY = "월화수목금토일"


def parse_date(s):
    """진단용 날짜 해석(원본은 바꾸지 않음). 못 읽으면 None."""
    s = s.strip()
    m = re.fullmatch(r"(\d{4})[-./](\d{1,2})[-./](\d{1,2})", s)
    if m:
        return date(int(m[1]), int(m[2]), int(m[3]))
    m = re.fullmatch(r"(\d{1,2})월\s*(\d{1,2})일", s)
    if m:
        mo, d = int(m[1]), int(m[2])
        return date(2025 if mo >= 10 else 2026, mo, d)
    return None


df["_d"] = df["날짜"].map(parse_date)
unparsed = df[df["_d"].isna()]

lines = []
w = lines.append

# 1) 줄 수 · 열 · 날짜 범위
dmin, dmax = df["_d"].dropna().min(), df["_d"].dropna().max()
w("# 한빛식당 점심 기록 품질 진단 (가상 데이터)\n")
w(f"- 원본: `{SRC}` (읽기만 함) · 코드: `scripts/lunch_quality.py`\n")
w("## 1. 줄 수 · 열 · 날짜 범위\n")
w(f"- 줄 수(머리글 제외): **{len(df)}**")
w(f"- 열 {len(df.columns) - 1}개: " + " · ".join(c for c in df.columns if c != "_d"))
w(f"- 날짜 범위(형식을 맞춰 읽었을 때): **{dmin} ~ {dmax}**"
  + (f" · 못 읽은 날짜 {len(unparsed)}줄" if len(unparsed) else ""))
w("")

# 2) 엉망 종류별
def ex(mask, cols):
    sub = df[mask].head(2)
    return " / ".join(
        ", ".join(f"{c}=`{sub.at[i, c]}`" for c in cols) for i in sub.index
    ) or "-"


rows = []
def add(kind, mask, cols, note=""):
    rows.append((kind, int(mask.sum()), ex(mask, cols), note))


holiday = df["비고"].eq("휴무")

m = ~df["날짜"].str.fullmatch(r"\d{4}-\d{2}-\d{2}")
add("날짜 형식 섞임", m, ["날짜"], "YYYY-MM-DD가 아닌 줄")

m = ~df["요일"].isin(list("월화수목금"))
add("요일 표기 섞임", m, ["날짜", "요일"], "한 글자(월–금)가 아닌 줄")

EN = {"Mon": "월", "Tue": "화", "Wed": "수", "Thu": "목", "Fri": "금"}
wd_norm = df["요일"].map(lambda s: EN.get(s, s[:1]))
wd_real = df["_d"].map(lambda d: KDAY[d.weekday()] if d else "")
m = wd_norm.ne(wd_real) & df["_d"].notna()
add("ㄴ 적힌 요일 ≠ 날짜의 실제 요일", m, ["날짜", "요일"], "표기 차이 말고 요일 자체가 다른 줄")

m = df["_d"].notna() & df["_d"].duplicated(keep=False)
add("같은 날짜가 두 줄", m, ["날짜", "식수", "비고"], f"날짜 {df.loc[m, '_d'].nunique()}개")

add("휴무 줄", holiday, ["날짜", "비고"])

m = df["식수"].eq("")
add("식수 빈칸", m, ["날짜", "비고"])

att = pd.to_numeric(df["출근예정"], errors="coerce")
meal = pd.to_numeric(df["식수"], errors="coerce")
impossible = ~holiday & att.notna() & meal.notna() & ((meal > att) | (meal < att * 0.2))
add("불가능해 보이는 식수", impossible, ["날짜", "출근예정", "식수"],
    "휴무 제외 · 식수 > 출근예정 또는 < 출근예정의 20%")

m = ~df["날씨"].isin(["맑음", "흐림", "비", "눈", ""])
add("날씨 표기 섞임", m, ["날짜", "날씨"], "맑음·흐림·비·눈 밖의 글자")
m = df["날씨"].eq("") & ~holiday
add("ㄴ 날씨 빈칸(휴무 제외)", m, ["날짜", "날씨"])

m = df["최고기온"].str.contains("℃|°C")
add("최고기온 단위 붙음(℃·°C)", m, ["날짜", "최고기온"])
m = df["최고기온"].eq("")
add("ㄴ 최고기온 빈칸(전체)", m, ["날짜", "최고기온"], f"휴무 제외 {int((m & ~holiday).sum())}줄")

MENU_ALIAS = ["돈까스", "카레라이스", "제육", "치킨마요덮밥", "김치 찌개"]
EVENT_ALIAS = ["외부손님", "전사교육"]
m = df["메인메뉴"].isin(MENU_ALIAS)
add("메뉴 이름 섞임", m, ["날짜", "메인메뉴"])
m = df["행사"].isin(EVENT_ALIAS)
add("행사 이름 섞임", m, ["날짜", "행사"])
m = df["메인메뉴"].eq("") & ~holiday
add("ㄴ 메뉴 빈칸(휴무 제외)", m, ["날짜", "메인메뉴", "비고"])

m = df["출근예정"].eq("")
add("출근예정 빈칸", m, ["날짜", "출근예정"])

w("## 2. 엉망인 곳 — 종류별\n")
w("| 종류 | 줄 수 | 예시 2개(원본 글자 그대로) | 메모 |")
w("|---|---:|---|---|")
for k, n, e, note in rows:
    w(f"| {k} | {n} | {e} | {note} |")
w("")
w("값별 줄 수(참고):\n")
for c in ["요일", "날씨", "메인메뉴", "행사"]:
    vc = df[c].replace("", "(빈칸)").value_counts()
    w(f"- {c}: " + " · ".join(f"`{k}` {v}" for k, v in vc.items()))
w("")

# 3) 비고
w("## 3. 비고 열의 글\n")
w("| 비고 | 줄 수 |")
w("|---|---:|")
for k, v in df.loc[df["비고"].ne(""), "비고"].value_counts().items():
    w(f"| {k} | {v} |")
w("")

# 4) 사람이 정할 줄
dup = df["_d"].notna() & df["_d"].duplicated(keep=False)
decide = impossible | df["비고"].isin(["수기 집계"]) | df["비고"].str.contains("고장") | dup
w("## 4. 사람이 정할 줄 (지울지 · 고칠지)\n")
w("| CSV 줄 | 날짜 | 출근예정 | 식수 | 비고 | 왜 |")
w("|---:|---|---:|---:|---|---|")
for i in df[decide].sort_values("_d").index:
    r = df.loc[i]
    why = []
    if impossible[i]:
        why.append("식수 > 출근예정" if meal[i] > att[i] else "식수 < 출근예정의 20%")
    if dup[i]:
        why.append("같은 날짜 두 줄")
    if "고장" in r["비고"]:
        why.append("집계 못 함")
    w(f"| {i} | {r['날짜']} | {r['출근예정']} | {r['식수']} | {r['비고']} | {' · '.join(why)} |")
w("")

OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text("\n".join(lines), encoding="utf-8")
print("\n".join(lines))
print(f"\n저장: {OUT}")
