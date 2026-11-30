"""1일차: 바이어 원본(d1_buyers_raw.xlsx) 품질 진단 — 읽기 전용.

원본을 고치지 않고 숫자만 셉니다. 결과 보고서: workbench/day1/outputs/d1_quality_report.md
실행: uv run python scripts/d1_quality_check.py
"""
import re

import openpyxl
import pandas as pd

SRC = "data/day1/d1_buyers_raw.xlsx"

df = pd.read_excel(SRC, sheet_name="buyers", dtype=object)
df.index = df.index + 2  # 인덱스 = 엑셀 행 번호(1행은 머리글)

print("행 × 열:", df.shape)

# 1) 열별 유형 · 결측
print("\n[열별 파이썬 값 유형 · 결측 수]")
for c in df.columns:
    types = df[c].dropna().map(lambda v: type(v).__name__).value_counts().to_dict()
    print(f"{c:24s} 결측={df[c].isna().sum():3d} 고유={df[c].nunique():3d} 유형={types}")

# 2) 중복
print("\n[완전 중복 행]")
print(df[df.duplicated(keep=False)][["buyer_id", "buyer_name"]])
print("\n[buyer_id 중복]")
print(df[df.buyer_id.duplicated(keep=False)][["buyer_id", "buyer_name"]])

# 3) 숫자 열에 들어간 글자
print("\n[숫자 열의 비숫자(int/float 아님) 값]")
for c in ["ar_balance", "overdue_amount", "max_dpd_days", "oecd_crc"]:
    bad = [(i, df.buyer_id[i], v) for i, v in df[c].items()
           if isinstance(v, str)]
    print(c, len(bad), bad)

print("\n[엑셀 셀이 텍스트인데 숫자 모양(쉼표 포함)]")
ws = openpyxl.load_workbook(SRC)["buyers"]
hdr = [c.value for c in ws[1]]
for row in ws.iter_rows(min_row=2):
    for cell in row:
        v = cell.value
        if isinstance(v, str) and re.fullmatch(r"-?[\d,]+(\.\d+)?", v.strip()):
            print(hdr[cell.column - 1], cell.coordinate, repr(v))

# 4) 날짜 형식
PATS = {
    "YYYY-MM-DD": r"^\d{4}-\d{2}-\d{2}$",
    "YYYY.M.D": r"^\d{4}\.\d{1,2}\.\d{1,2}$",
    "DD/MM/YYYY": r"^\d{2}/\d{2}/\d{4}$",
    "Mon D YYYY": r"^[A-Z][a-z]{2} \d{1,2} \d{4}$",
}
fmt = df.since_date.map(lambda v: next((k for k, p in PATS.items() if re.match(p, str(v))), "기타"))
print("\n[since_date 형식]\n", fmt.value_counts())
sl = df.since_date[fmt == "DD/MM/YYYY"].str.split("/", expand=True).astype(int)
print("슬래시형: 앞자리>12 =", (sl[0] > 12).sum(), "/ 뒷자리>12 =", (sl[1] > 12).sum(),
      "/ 둘 다 ≤12(모호) =", ((sl[0] <= 12) & (sl[1] <= 12)).sum())

# 5) 표기 흔들림
print("\n[country]\n", df.country.value_counts().to_dict())
print("\n[ar_currency]\n", df.ar_currency.value_counts().to_dict())
print("\n[payment_terms_raw] 고유", df.payment_terms_raw.nunique(),
      "/ 앞뒤 공백", (df.payment_terms_raw != df.payment_terms_raw.str.strip()).sum())
print("\n[재무 미수령 문구 vs 매출 결측]",
      df.fin_summary_text.str.contains("not received").sum(), df.revenue_usd_fy2025.isna().sum())
