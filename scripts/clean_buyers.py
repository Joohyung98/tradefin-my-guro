"""2일차: buyers 정제 — workbench/day2/rules/정제규칙.md 1–7칸을 코드로 옮긴 것.

입력(읽기 전용): data/checkpoints/d2_start.xlsx (시트 buyers · fx_at_ref)
                 data/checkpoints/fx_krw_daily.csv
출력: workbench/day2/outputs/d2_buyers_clean.csv  (150행, buyer_id 첫 열 · late_30d 마지막 열)
      workbench/day2/outputs/dq_report.md         (전·후 비교)
실행: uv run python scripts/clean_buyers.py
"""
import numbers
import re

import numpy as np
import pandas as pd

SRC = "data/checkpoints/d2_start.xlsx"
FX_CSV = "data/checkpoints/fx_krw_daily.csv"
OUT_CSV = "workbench/day2/outputs/d2_buyers_clean.csv"
OUT_MD = "workbench/day2/outputs/dq_report.md"
ASOF = pd.Timestamp("2026-08-31")

AR_COLS = ["ar_balance", "ar_current", "ar_1_30", "ar_31_60", "ar_61_90", "ar_91p"]
FIN5 = ["current_assets", "current_liabilities", "total_liabilities", "equity", "revenue"]
RATIOS = ["current_ratio", "debt_to_equity", "dso_buyer", "op_margin"]
OUT_COLS = [
    "buyer_id", "payment_method", "ccy_clean", "amt_num", "ar_balance_usd",
    "pct_current", "pct_ar_31p", "pct_91plus", "max_dpd", "avg_days_late",
    "late_ratio", "dpd_trend", "dispute_ratio", "current_ratio", "debt_to_equity",
    "dso_buyer", "op_margin", "fin_missing", "neg_equity", "country_risk",
    "crc_unclassified", "unit_flag", "fx_chg_30d", "fx_chg_30d_lag30", "late_30d",
]

raw = pd.read_excel(SRC, sheet_name="buyers", dtype=object)  # 원본 표기 그대로
assert raw.shape == (150, 28), raw.shape
assert raw.buyer_id.is_unique


def is_num(v):
    return isinstance(v, numbers.Number) and not isinstance(v, bool) and not pd.isna(v)


def safe_div(a, b):
    """분모가 0이거나 빈칸이면 빈칸(NaN)."""
    b = b.where(b != 0)
    return a / b


df = pd.DataFrame({"buyer_id": raw.buyer_id, "payment_method": raw.payment_method})

# ── 1. 통화 ───────────────────────────────────────────────
CCY_MAP = {"USD": "USD", "US$": "USD", "EUR": "EUR", "EURO": "EUR",
           "JPY": "JPY", "YEN": "JPY", "CNY": "CNY", "RMB": "CNY"}
df["ccy_clean"] = raw.currency.astype(str).str.strip().str.upper().map(CCY_MAP)
assert df.ccy_clean.notna().all(), raw.currency[df.ccy_clean.isna()].tolist()

# ── 2. 숫자 변환 ─────────────────────────────────────────
NUM_RE = re.compile(r"(?:([A-Z]{3})\s*)?([0-9]+(?:\.[0-9]+)?)(k?)(?:\s*([A-Z]{3}))?")
conv_log = []  # (buyer_id, 열, 원래 값, 바꾼 값)


def to_num(v, ccy, bid, col):
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return np.nan
    if is_num(v):
        return float(v)
    s = str(v).strip().replace(",", "")
    m = NUM_RE.fullmatch(s)
    if not m:
        raise ValueError(f"{bid} {col}: 숫자로 못 바꿈 {v!r}")
    tag = m.group(1) or m.group(4)
    if tag and CCY_MAP.get(tag) != ccy:
        raise ValueError(f"{bid} {col}: 값의 통화 {tag} ≠ currency {ccy}")
    out = float(m.group(2)) * (1000 if m.group(3) else 1)
    conv_log.append((bid, col, v, out))
    return out


ar = pd.DataFrame({
    c: [to_num(v, ccy, b, c) for v, ccy, b in zip(raw[c], df.ccy_clean, raw.buyer_id)]
    for c in AR_COLS
})

# ── 7. 환율 (4칸 판정에 필요해 먼저 계산) ──────────────────
fx_ref = pd.read_excel(SRC, sheet_name="fx_at_ref")
fx_ref = fx_ref[pd.to_datetime(fx_ref.ref_date) == ASOF].set_index("ccy")
assert set(fx_ref.index) == {"USD", "EUR", "CNY", "JPY100"}, fx_ref.index.tolist()
REF_KEY = {"USD": "USD", "EUR": "EUR", "CNY": "CNY", "JPY": "JPY100"}
PER_UNIT = {"USD": 1, "EUR": 1, "CNY": 1, "JPY": 100}  # JPY는 100엔당 원화
krw_usd = fx_ref.loc["USD", "krw_close"]
to_usd = {c: fx_ref.loc[REF_KEY[c], "krw_close"] / PER_UNIT[c] / krw_usd for c in REF_KEY}
chg30 = {c: fx_ref.loc[REF_KEY[c], "chg_30d"] for c in REF_KEY}

daily = pd.read_csv(FX_CSV, encoding="utf-8-sig", parse_dates=["date"]).set_index("date").sort_index()
DAILY_COL = {"USD": "usd_krw", "EUR": "eur_krw", "CNY": "cny_krw", "JPY": "jpy100_krw"}


def obs_on_or_before(t):
    """그날 값이 없으면 직전 관측일."""
    d = daily.index[daily.index <= t].max()
    return d, daily.loc[d]


d30, row30 = obs_on_or_before(ASOF - pd.Timedelta(days=30))
d60, row60 = obs_on_or_before(ASOF - pd.Timedelta(days=60))
lag30 = {c: row30[DAILY_COL[c]] / row60[DAILY_COL[c]] - 1 for c in DAILY_COL}

# 검산: 일별 파일로 다시 계산한 30일 변화 = fx_at_ref의 chg_30d (소수 4자리)
_, row0 = obs_on_or_before(ASOF)
for c in DAILY_COL:
    assert round(row0[DAILY_COL[c]] / row30[DAILY_COL[c]] - 1, 4) == round(chg30[c], 4), c

rate = df.ccy_clean.map(to_usd)

# ── 4. 단위 의심 ─────────────────────────────────────────
amt = ar.ar_balance.copy()
usd = amt * rate
limit = raw.credit_limit_usd.astype(float)
df["unit_flag"] = (usd > limit * 10).astype(int)
unit_before = pd.DataFrame({"buyer_id": raw.buyer_id, "amt": amt, "usd": usd, "limit": limit})[df.unit_flag == 1]
amt = amt.where(df.unit_flag == 0, amt / 1000)
df["amt_num"] = amt
df["ar_balance_usd"] = amt * rate

# ── 잔액 구성비 (규칙 문서에 없음 — 분모 = amt_num, 0이면 빈칸) ──
df["pct_current"] = safe_div(ar.ar_current, amt)
df["pct_ar_31p"] = safe_div(ar.ar_31_60 + ar.ar_61_90 + ar.ar_91p, amt)
df["pct_91plus"] = safe_div(ar.ar_91p, amt)

# ── 연체 이력 (규칙 문서에 없음 — 원천 열로 단순 계산) ──
num = lambda c: pd.to_numeric(raw[c])  # noqa: E731
df["max_dpd"] = num("max_dpd")
df["avg_days_late"] = num("avg_days_late_12m")  # 3칸 ④: 채우지 않음
df["late_ratio"] = safe_div(num("late_invoices_12m"), num("invoices_12m"))
df["dpd_trend"] = num("avg_dpd_last3m") - num("avg_dpd_prev3m")
df["dispute_ratio"] = safe_div(num("dispute_cnt_12m"), num("invoices_12m"))

# ── 5. 자본잠식 · 3. 결측 ─────────────────────────────────
fin = {c: pd.to_numeric(raw[c]) for c in FIN5 + ["accounts_receivable", "operating_income"]}
df["neg_equity"] = (fin["equity"] <= 0).astype(int)  # 빈칸은 False → 0
df["fin_missing"] = pd.concat([fin[c].isna() for c in FIN5], axis=1).any(axis=1).astype(int)

df["current_ratio"] = fin["current_assets"] / fin["current_liabilities"]
df["debt_to_equity"] = (fin["total_liabilities"] / fin["equity"]).where(df.neg_equity == 0)
df["dso_buyer"] = fin["accounts_receivable"] / fin["revenue"] * 365
df["op_margin"] = fin["operating_income"] / fin["revenue"]

before_fill = df[RATIOS].copy()
medians = before_fill.median()  # 대체 전 150행, 빈칸 제외
for c in RATIOS:
    fill_mask = df[c].isna()
    if c == "debt_to_equity":
        fill_mask &= df.neg_equity == 0  # 자본잠식 빈칸은 그대로
    df.loc[fill_mask, c] = medians[c]

# ── 6. 국가위험 ──────────────────────────────────────────
crc = raw.oecd_crc
uncls = crc.isna() | (crc.astype(str).str.strip() == "-")
df["crc_unclassified"] = uncls.astype(int)
df["country_risk"] = pd.to_numeric(crc.where(~uncls, 0)).astype(int)
assert df.country_risk.between(0, 7).all()

# ── 7. 환율 변화 ─────────────────────────────────────────
df["fx_chg_30d"] = df.ccy_clean.map(chg30)
df["fx_chg_30d_lag30"] = df.ccy_clean.map(lag30)

df["late_30d"] = pd.to_numeric(raw.late_30d).astype(int)

# ── 출력 ─────────────────────────────────────────────────
out = df[OUT_COLS]
assert out.shape == (150, 25) and out.columns[0] == "buyer_id" and out.columns[-1] == "late_30d"
assert not any(out[c].map(lambda v: isinstance(v, str)).any() for c in OUT_COLS[3:])
out.to_csv(OUT_CSV, index=False, encoding="utf-8")


# ── 전·후 비교 보고서 ────────────────────────────────────
def md_table(header, rows):
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    lines += ["| " + " | ".join(str(x) for x in r) + " |" for r in rows]
    return "\n".join(lines)


def fmt(x, nd=4):
    return "" if pd.isna(x) else (f"{x:,.{nd}f}" if isinstance(x, float) else f"{x:,}")


L = []
L.append("# 데이터 품질 보고서 — buyers 정제 전·후 (2일차)\n")
L.append(f"- 입력(읽기 전용): `{SRC}` 시트 buyers · fx_at_ref, `{FX_CSV}`")
L.append(f"- 출력: `{OUT_CSV}`")
L.append("- 규칙: `workbench/day2/rules/정제규칙.md` 1–7칸 · 코드: `scripts/clean_buyers.py` (이 보고서의 숫자는 모두 이 코드가 계산)")
L.append(f"- 기준일: {ASOF.date()}\n")

L.append("## 1. 모양")
L.append(md_table(["", "전", "후"], [["행 × 열", f"{raw.shape[0]} × {raw.shape[1]}", f"{out.shape[0]} × {out.shape[1]}"],
                                      ["buyer_id 중복", raw.buyer_id.duplicated().sum(), out.buyer_id.duplicated().sum()]]))

L.append("\n## 2. 통화 표기 (1칸)")
vc_b = raw.currency.value_counts()
vc_a = df.ccy_clean.value_counts()
L.append(f"표기 종류 {raw.currency.nunique()} → {df.ccy_clean.nunique()}\n")
L.append(md_table(["원천 표기", "건수", "→ ccy_clean"], [[f"`{k}`", v, CCY_MAP[k.strip().upper()]] for k, v in vc_b.items()]))
L.append("")
L.append(md_table(["ccy_clean", "건수"], [[k, v] for k, v in vc_a.items()]))

L.append("\n## 3. 숫자 열의 문자열 셀 (2칸)")
L.append(md_table(["열", "전: 문자열 셀", "후"], [[c, raw[c].map(lambda v: isinstance(v, str)).sum(), 0] for c in AR_COLS]))
L.append("\n바꾼 값:\n")
L.append(md_table(["buyer_id", "열", "원래 값", "바꾼 값"], [[b, c, f"`{v!r}`", fmt(o, 0)] for b, c, v, o in conv_log]))

L.append("\n## 4. 단위 의심 (4칸) — USD 환산 잔액 > 한도 × 10")
L.append(md_table(["buyer_id", "원통화 잔액(전)", "USD(전)", "한도 USD", "원통화 잔액(후, ÷1,000)", "USD(후)"],
                  [[r.buyer_id, fmt(r.amt, 0), fmt(r.usd, 0), fmt(r.limit, 0),
                    fmt(df.amt_num[i], 0), fmt(df.ar_balance_usd[i], 0)] for i, r in unit_before.iterrows()]))
naive = (amt.where(df.unit_flag == 0, amt * 1000) > limit * 10)
L.append(f"\n참고: 원통화 그대로 비교했다면 {int(naive.sum())}건이 걸렸음(통화 차이 때문).")

L.append("\n## 5. 재무 결측 · 비율 대체 (3칸 · 5칸)")
L.append(md_table(["재무 원값 열", "빈칸(전)"], [[c, int(fin[c].isna().sum())] for c in fin]))
L.append(f"\n- `fin_missing`=1: {int(df.fin_missing.sum())}행 (유동자산·유동부채·총부채·자기자본·매출 중 하나라도 빈칸)")
L.append(f"- `neg_equity`=1: {int(df.neg_equity.sum())}행 — {', '.join(df.buyer_id[df.neg_equity == 1])}\n")
L.append(md_table(["비율 열", "계산식", "빈칸(대체 전)", "중위수(대체 전, 빈칸 제외)", "채운 수", "빈칸(후)"],
                  [[c, f, int(before_fill[c].isna().sum()), fmt(medians[c]),
                    int(before_fill[c].isna().sum() - df[c].isna().sum()), int(df[c].isna().sum())]
                   for c, f in zip(RATIOS, ["유동자산 ÷ 유동부채", "총부채 ÷ 자기자본 (자기자본 ≤ 0이면 빈칸)",
                                            "매출채권 ÷ 매출 × 365", "영업이익 ÷ 매출"])]))

L.append("\n## 6. 국가위험 (6칸)")
L.append(md_table(["", "건수"], [["원천 `oecd_crc` = `-`", int((raw.oecd_crc.astype(str).str.strip() == '-').sum())],
                                ["원천 `oecd_crc` 빈칸", int(raw.oecd_crc.isna().sum())],
                                ["`crc_unclassified`=1 (→ country_risk 0)", int(df.crc_unclassified.sum())]]))
L.append("\n" + md_table(["country_risk", "건수"], [[k, v] for k, v in df.country_risk.value_counts().sort_index().items()]))

L.append("\n## 7. 환율 (7칸)")
L.append(f"- USD 환산: `fx_at_ref` ref_date={ASOF.date()} 행만 사용")
L.append(f"- lag30: 기준일−30일 → 관측일 {d30.date()}, 기준일−60일 → 관측일 {d60.date()} (값 없으면 직전 관측일)")
L.append("- 검산: 일별 파일로 다시 계산한 30일 변화가 `fx_at_ref`의 chg_30d와 4개 통화 모두 일치(코드 assert)\n")
L.append(md_table(["통화", "krw_close(기준일)", "1단위 → USD", "fx_chg_30d", f"{d30.date()}", f"{d60.date()}", "fx_chg_30d_lag30"],
                  [[c, fmt(fx_ref.loc[REF_KEY[c], 'krw_close'], 2) + (" /100엔" if c == "JPY" else ""), f"{to_usd[c]:.6f}",
                    fmt(chg30[c]), fmt(row30[DAILY_COL[c]], 2), fmt(row60[DAILY_COL[c]], 2), fmt(lag30[c])] for c in REF_KEY]))

L.append("\n## 8. 결과 열별 빈칸 (후)")
miss = out.isna().sum()
L.append(md_table(["열", "빈칸", "이유"],
                  [[c, int(miss[c]), {
                      "pct_current": "잔액 0 → 분모 0", "pct_ar_31p": "잔액 0 → 분모 0", "pct_91plus": "잔액 0 → 분모 0",
                      "avg_days_late": "invoices_12m=0 (3칸 ④: 채우지 않음)",
                      "late_ratio": "invoices_12m=0 → 분모 0", "dispute_ratio": "invoices_12m=0 → 분모 0",
                      "dpd_trend": "avg_dpd_last3m 또는 prev3m 빈칸 (3칸 ④: 채우지 않음)",
                      "debt_to_equity": "자본잠식(5칸: 채우지 않음)"}.get(c, "")] for c in OUT_COLS if miss[c] > 0]))

L.append("\n## 9. 규칙 문서에 없어 이번 코드에서 정한 것 (확인 필요)")
L.append("- `amt_num` = 2칸 변환 + 4칸 ÷1,000을 거친 원통화 잔액. `ar_balance_usd` = amt_num × 기준일 환율.")
L.append("- `pct_current` = ar_current ÷ amt_num · `pct_ar_31p` = (ar_31_60 + ar_61_90 + ar_91p) ÷ amt_num · `pct_91plus` = ar_91p ÷ amt_num. 잔액 0이면 빈칸.")
L.append("- `avg_days_late` = avg_days_late_12m 그대로 · `late_ratio` = late_invoices_12m ÷ invoices_12m · `dispute_ratio` = dispute_cnt_12m ÷ invoices_12m (건수 0이면 빈칸).")
L.append("- `dpd_trend` = avg_dpd_last3m − avg_dpd_prev3m (양수 = 최근 악화). 둘 중 하나라도 빈칸이면 빈칸.")
L.append("- 분모 0 → 빈칸으로 두었음. 0으로 둘지, 중위수로 채울지는 사람이 정할 것.")
L.append("- 2칸 확인 필요 항목은 변환만 하고 값은 그대로: B141 `47.0k` → 47,000(버킷 합 47,030) · B029 소수값.")

open(OUT_MD, "w", encoding="utf-8").write("\n".join(L) + "\n")

print(f"저장: {OUT_CSV} {out.shape}")
print(f"저장: {OUT_MD}")
print("unit_flag:", df.buyer_id[df.unit_flag == 1].tolist(), "| neg_equity:", df.buyer_id[df.neg_equity == 1].tolist(),
      "| fin_missing:", int(df.fin_missing.sum()), "| crc_unclassified:", int(df.crc_unclassified.sum()))
print("빈칸:", {c: int(v) for c, v in out.isna().sum().items() if v})
