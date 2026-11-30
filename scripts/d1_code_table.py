"""1일차: payment_terms_raw 표기 → 표준 결제조건 코드 매핑표 만들기 (원본 읽기만).

출력: workbench/day1/outputs/d1_code_table.csv (utf-8-sig)
실행: uv run python scripts/d1_code_table.py

규칙은 위에서부터 순서대로 검사하고, 처음 맞는 규칙을 씁니다.
애매하면 표준 코드 대신 '검토 필요'로 둡니다.
"""
import re

import pandas as pd

SRC = "data/day1/d1_buyers_raw.xlsx"
OUT = "workbench/day1/outputs/d1_code_table.csv"
REVIEW = "검토 필요"

# (정규식, 코드, 근거, 확신) — 소문자 · 앞뒤 공백 제거한 값에 적용
RULES = [
    # 분할 송금: 30/70만 TT_SPLIT_30_70, 다른 비율은 코드에 없음
    (r"^10% t/t advance \+ 90% o/a", REVIEW,
     "'10% T/T advance' + '90% O/A' — 10/90 분할이라 TT_SPLIT_30_70(30/70)과 비율이 다르고 맞는 코드 없음", "낮음"),
    (r"30% t/t advance, 70%", "TT_SPLIT_30_70",
     "'30% T/T advance' + '70% … after B/L' — 30% 선수 + 70% 잔금이 문장에 명시", "높음"),
    (r"^t/t 30[/:]70$", "TT_SPLIT_30_70",
     "'T/T' + '30/70'(또는 '30:70') — 업계 관용 표기(30% 선수/70% 잔금). 잔금 시점은 표기에 없음", "높음"),
    # 선수금
    (r"t/t in advance|100% t/t before shipment", "TT_ADV",
     "'in advance' 또는 '100% … before shipment' — 선적 전 전액 송금", "높음"),
    # 신용장
    (r"usance l/c", "LC_USANCE", "'Usance L/C' — 기한부 신용장 명시", "높음"),
    (r"^l/c \d+ days$", "LC_USANCE",
     "'L/C' + 'N days' — 신용장에 기한(일수)이 붙어 기한부로 판단. 'usance' 단어는 없음", "높음"),
    (r"(l/c|^lc) at sight", "LC_SIGHT", "'L/C'(또는 'LC') + 'at sight' — 일람불 신용장", "높음"),
    (r"신용장 일람불", "LC_SIGHT", "'신용장' + '일람불' — 일람불 신용장의 한글 표기", "높음"),
    # 추심
    (r"^(d/p|dp)( at)? sight$", "DP", "'D/P'(또는 'DP') + 'sight' — 지급인도조건", "높음"),
    (r"^d/p$", "DP", "'D/P' — 지급인도조건. at sight 여부는 표기에 없지만 코드 구분에는 영향 없음", "높음"),
    (r"^(d/a|da) ?\d+|documents against acceptance", "DA",
     "'D/A'(또는 'DA', 'Documents against acceptance') — 인수인도조건", "높음"),
    # 외상(Open Account)
    (r"(^|\s)(o/a|oa) ?\d+|open (account|acct)|\d+ days o/a", "OA",
     "'O/A'(또는 'OA', 'Open account', 'open acct') — 사후송금 외상", "높음"),
    (r"^net \d+", "OA",
     "'Net N' — 송장 기준 N일 외상. 'O/A' 단어는 없으나 서류 통제 없는 외상이라 OA로 봄", "낮음"),
    (r"^t/t \d+ ?days after b/l$", "OA",
     "'T/T' + 'N days after B/L' — 선적 후 N일 송금(후불). 선수금 아님. 'O/A' 단어는 없음", "낮음"),
    (r"^t/t \d+ ?days$", "OA",
     "'T/T' + 'N days' — 후불 송금으로 보이나 기산점(B/L·송장)이 없음. 'O/A' 단어 없음", "낮음"),
    # 시점 불명 송금
    (r"^tt$", REVIEW,
     "'TT'만 있음 — 송금 방식만 있고 선수/후불·기간이 없어 판단 불가", "낮음"),
]


def classify(raw: str):
    s = raw.strip().lower()
    for pat, code, why, conf in RULES:
        if re.search(pat, s):
            if raw != raw.strip():
                why += " (원문 앞뒤 공백 있음)"
            return code, why, conf
    return REVIEW, "맞는 규칙 없음", "낮음"


df = pd.read_excel(SRC, sheet_name="buyers", dtype=object)
raws = df["payment_terms_raw"].drop_duplicates().tolist()  # 원문 그대로(공백 포함) 고유값

rows = [(r, *classify(r)) for r in raws]
table = pd.DataFrame(rows, columns=["원래 표기", "표준 코드", "판단 근거(어느 단어로)", "확신(높음/낮음)"])
table = table.sort_values(["표준 코드", "원래 표기"], key=lambda s: s.str.strip().str.lower()).reset_index(drop=True)
table.to_csv(OUT, index=False, encoding="utf-8-sig")

print("고유 표기:", len(table))
print(table.groupby(["표준 코드", "확신(높음/낮음)"]).size())
cnt = df["payment_terms_raw"].map(dict(zip(table["원래 표기"], table["표준 코드"]))).value_counts()
print("\n행(153) 기준 코드별 건수:\n", cnt)
