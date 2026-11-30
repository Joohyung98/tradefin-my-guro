"""1일차 EDA: 바이어 원본 + 결제조건 코드표 → 분석용 표 (메모리에서만 만듦, 원본은 읽기만).

입력
- data/day1/d1_buyers_raw.xlsx  (시트 buyers, 153행)
- workbench/day1/outputs/d1_code_table.csv  (payment_terms_raw 원문 표기 → 표준 코드, 사람이 확정한 판정 포함)

출력: 파일로 쓰지 않음. build_analysis_table()이 DataFrame을 돌려줍니다.
사용: 노트북 workbench/day1/notebooks/d1_eda.ipynb 첫 셀
점검: uv run python scripts/d1_eda_prep.py  (요약만 출력)

정리 규칙 (근거: workbench/day1/outputs/d1_quality_report.md)
| # | 대상 | 규칙 | 근거(보고서) |
|---|---|---|---|
| R1 | 중복 행 | buyer_id 기준으로 첫 행만 남김 (B047 B094 B114의 뒤쪽 행 삭제). 삭제 전에 이름을 뺀 나머지 열이 같은지 확인하고, 다르면 멈춤 | §2-1 |
| R2 | 국가 | 표시용 국가명은 country 원문(오타·약어 섞임) 대신 country_code(ISO3)로 다시 매핑 → country_ko | §1 #3·#4 |
| R3 | max_dpd_days | 정수는 그대로. `90일` `381 days`처럼 숫자+단위는 숫자만. `확인중` `-`는 결측(NaN) + dpd_check_needed=True. 그 밖의 글자가 나오면 멈춤 | §2-2 |
| R4 | 연체 바이어 | is_overdue = max_dpd_days > 0. 연체일이 결측인 바이어는 판정하지 않음(NaN) → 비율의 분모에서 빠짐 | 과제 정의 |
| R5 | 결제방식 | payment_terms_raw 원문(앞뒤 공백 포함 그대로)을 코드표로 매핑 → pay_code. 코드표에 없는 표기가 나오면 멈춤 | 코드표 |

이번 EDA에 쓰지 않는 열(금액 · 통화 · 날짜 등)은 원문 그대로 둡니다. 그 열의 정제는 2일차 몫입니다.
"""
import re
from pathlib import Path

import numpy as np
import pandas as pd

SRC = "data/day1/d1_buyers_raw.xlsx"
CODE_TABLE = "workbench/day1/outputs/d1_code_table.csv"

# R2: ISO3 → 한글 국가명 (데이터에 나오는 20개국)
ISO3_KO = {
    "ARE": "아랍에미리트", "BRA": "브라질", "CHN": "중국", "DEU": "독일", "EGY": "이집트",
    "GBR": "영국", "IDN": "인도네시아", "IND": "인도", "JPN": "일본", "MEX": "멕시코",
    "MYS": "말레이시아", "NGA": "나이지리아", "NLD": "네덜란드", "POL": "폴란드",
    "SAU": "사우디아라비아", "THA": "태국", "TUR": "튀르키예", "TWN": "대만",
    "USA": "미국", "VNM": "베트남",
}

# R3: 값 없음 표시
DPD_MISSING = {"확인중", "-"}
DPD_NUM_UNIT = re.compile(r"^\s*(\d+)\s*(일|days?)?\s*$", re.IGNORECASE)


def parse_dpd(v):
    """max_dpd_days 한 칸 → (숫자 또는 NaN, 확인필요 여부)."""
    if isinstance(v, (int, np.integer)):
        return float(v), False
    if isinstance(v, float) and not np.isnan(v):
        return v, False
    if isinstance(v, str):
        if v.strip() in DPD_MISSING:
            return np.nan, True
        m = DPD_NUM_UNIT.match(v)
        if m:
            return float(m.group(1)), False
    raise ValueError(f"max_dpd_days 규칙에 없는 값: {v!r}")


def build_analysis_table(src=SRC, code_table=CODE_TABLE, verbose=True):
    raw = pd.read_excel(src, sheet_name="buyers", dtype=object)
    log = {"원본 행": len(raw)}

    # R1 중복 제거 (이름 표기만 다른 중복도 buyer_id로 잡음)
    dup = raw[raw.buyer_id.duplicated(keep=False)]
    other_cols = [c for c in raw.columns if c != "buyer_name"]
    for bid, g in dup.groupby("buyer_id"):
        if len(g[other_cols].astype(str).drop_duplicates()) != 1:
            raise ValueError(f"{bid}: 이름 외 열이 달라 자동 삭제할 수 없음")
    df = raw.drop_duplicates("buyer_id", keep="first").reset_index(drop=True)
    log["중복 삭제(buyer_id)"] = len(raw) - len(df)

    # R2 국가명
    unknown = set(df.country_code) - set(ISO3_KO)
    if unknown:
        raise ValueError(f"ISO3_KO에 없는 국가 코드: {unknown}")
    df["country_ko"] = df.country_code.map(ISO3_KO)

    # R3 연체일
    parsed = df.max_dpd_days.map(parse_dpd)
    df["max_dpd_days_raw"] = df.max_dpd_days
    df["max_dpd_days"] = parsed.str[0]
    df["dpd_check_needed"] = parsed.str[1]
    log["연체일 확인 필요"] = int(df.dpd_check_needed.sum())

    # R4 연체 바이어
    df["is_overdue"] = (df.max_dpd_days > 0).astype("boolean")
    df.loc[df.max_dpd_days.isna(), "is_overdue"] = pd.NA

    # R5 결제방식 코드 (keep_default_na=False: 'NA' 같은 표기도 글자로 유지, 앞뒤 공백도 유지)
    ct = pd.read_csv(code_table, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    code_map = dict(zip(ct["원래 표기"], ct["표준 코드"]))
    df["pay_code"] = df.payment_terms_raw.map(code_map)
    miss = df.loc[df.pay_code.isna(), "payment_terms_raw"].unique().tolist()
    if miss:
        raise ValueError(f"코드표에 없는 결제조건 표기: {miss}")

    log["분석용 행"] = len(df)
    if verbose:
        for k, v in log.items():
            print(f"{k}: {v}")
    return df


if __name__ == "__main__":
    t = build_analysis_table()
    print(t[["buyer_id", "country_ko", "max_dpd_days", "is_overdue", "pay_code"]].head())
