"""2일차: 정제 바이어 표 + 뉴스 창 집계 + 연체 원천 열 → 최종 특성표.

기준일 2026-08-31, 뉴스 창 (2026-08-01, 2026-08-31]  (08-01 제외, 08-31 포함)
  news_cnt_30d       창 안 뉴스 건수
  news_sent_0_10_30d 창 안 news_sent_0_10 평균 — 뉴스가 없으면 5
  news_sent_min_30d  창 안 news_sent_0_10 최솟값 — 뉴스가 없으면 5
  news_risk_30d      10 − news_sent_0_10_30d
  no_news_flag       창 안 뉴스가 0건이면 1
buyer_features_raw(ref_date = 2026-08-31인 행만)에서
  overdue_usd        overdue_amount × (overdue_ccy 환율 ÷ USD 환율), 환율은 fx_at_ref 2026-08-31 (JPY는 100엔 단위)
  cum_dpd_days       그대로
붙이는 방법: d2_buyers_clean.csv에 buyer_id로 LEFT JOIN
열 순서(32열): 실습 A 24열(buyer_id … fx_chg_30d_lag30) → overdue_usd · cum_dpd_days · news_cnt_30d ·
              news_sent_0_10_30d · news_sent_min_30d · news_risk_30d · no_news_flag → late_30d
규칙: workbench/day2/rules/정제규칙.md 7칸(환율) · 8칸(뉴스 창)

입력(읽기 전용): workbench/day2/outputs/d2_buyers_clean.csv · workbench/day2/outputs/news_scored.jsonl
                 data/checkpoints/d2_start.xlsx (buyer_features_raw · fx_at_ref)
출력: workbench/day2/outputs/d2_end_features.csv (buyer_id 첫 열, late_30d 마지막 열)
실행: uv run python scripts/build_features.py
"""
import json

import pandas as pd

CLEAN = "workbench/day2/outputs/d2_buyers_clean.csv"
SCORED = "workbench/day2/outputs/news_scored.jsonl"
SRC = "data/checkpoints/d2_start.xlsx"
OUT = "workbench/day2/outputs/d2_end_features.csv"

ASOF = pd.Timestamp("2026-08-31")
WIN_START = pd.Timestamp("2026-08-01")  # 이 날은 창에 들어가지 않음
NO_NEWS_SENT = 5

clean = pd.read_csv(CLEAN)

# ── 뉴스 창 집계 ─────────────────────────────────────────
news = pd.DataFrame([json.loads(ln) for ln in open(SCORED, encoding="utf-8") if ln.strip()])
news["date"] = pd.to_datetime(news["date"])
win = news[(news.date > WIN_START) & (news.date <= ASOF)]

# 검사: 창 안에 9월(기준일 뒤) 기사가 0건 — 미래 정보 차단
n_sep = int((win.date.dt.month == 9).sum())
assert n_sep == 0, f"창 안에 9월 기사 {n_sep}건"
assert win.date.max() <= ASOF and win.date.min() > WIN_START

agg = (win.groupby("buyer_id")["news_sent_0_10"]
          .agg(news_cnt_30d="count", news_sent_0_10_30d="mean", news_sent_min_30d="min")
          .reset_index())

# ── buyer_features_raw (기준일 08-31) ────────────────────
raw = pd.read_excel(SRC, sheet_name="buyer_features_raw")
raw = raw[pd.to_datetime(raw.ref_date) == ASOF]
assert raw.buyer_id.is_unique, "buyer_features_raw 08-31에 buyer_id 중복"

fx = pd.read_excel(SRC, sheet_name="fx_at_ref")
fx = fx[pd.to_datetime(fx.ref_date) == ASOF].set_index("ccy")["krw_close"]
to_usd = {"USD": 1.0, "EUR": fx["EUR"] / fx["USD"], "CNY": fx["CNY"] / fx["USD"],
          "JPY": fx["JPY100"] / 100 / fx["USD"]}
ccy = raw.overdue_ccy.astype(str).str.strip().str.upper()
assert ccy.isin(to_usd).all(), f"모르는 통화: {sorted(set(ccy) - set(to_usd))}"
raw = raw.assign(overdue_usd=raw.overdue_amount * ccy.map(to_usd))[["buyer_id", "cum_dpd_days", "overdue_usd"]]

# ── LEFT JOIN ────────────────────────────────────────────
df = (clean.merge(agg, on="buyer_id", how="left", validate="one_to_one")
           .merge(raw, on="buyer_id", how="left", validate="one_to_one"))

df["no_news_flag"] = df.news_cnt_30d.isna().astype(int)
df["news_cnt_30d"] = df.news_cnt_30d.fillna(0).astype(int)
df["news_sent_0_10_30d"] = df.news_sent_0_10_30d.fillna(NO_NEWS_SENT)
df["news_sent_min_30d"] = df.news_sent_min_30d.fillna(NO_NEWS_SENT)
df["news_risk_30d"] = 10 - df.news_sent_0_10_30d

LAB_A = [c for c in clean.columns if c != "late_30d"]  # buyer_id … fx_chg_30d_lag30
NEW = ["overdue_usd", "cum_dpd_days", "news_cnt_30d", "news_sent_0_10_30d",
       "news_sent_min_30d", "news_risk_30d", "no_news_flag"]
out = df[LAB_A + NEW + ["late_30d"]]

# ── 검사 ─────────────────────────────────────────────────
assert LAB_A[0] == "buyer_id" and LAB_A[-1] == "fx_chg_30d_lag30", LAB_A
assert out.shape[1] == 32, f"열 수 {out.shape[1]} ≠ 32"
assert len(out) == 150, f"행 수 {len(out)} ≠ 150"
assert out.buyer_id.is_unique, f"buyer_id 중복: {out.buyer_id[out.buyer_id.duplicated()].tolist()}"
assert out.columns[0] == "buyer_id" and out.columns[-1] == "late_30d"
assert out[["cum_dpd_days", "overdue_usd"]].notna().all().all(), "buyer_features_raw에 없는 바이어"
assert int(out.news_cnt_30d.sum()) == len(win), "창 뉴스 건수 합 ≠ 창 뉴스 수(조인에서 빠진 바이어 뉴스)"

out.to_csv(OUT, index=False, encoding="utf-8")

print(f"뉴스 창 ({WIN_START.date()}, {ASOF.date()}]: {len(win)}건 · 9월 기사 {n_sep}건 · 뉴스 있는 바이어 {len(agg)}명")
print(f"no_news_flag=1: {int(out.no_news_flag.sum())}명 · overdue_usd>0: {int((out.overdue_usd > 0).sum())}명")
print(f"저장: {OUT} {out.shape} · buyer_id 중복 {int(out.buyer_id.duplicated().sum())}")
