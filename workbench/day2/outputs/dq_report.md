# 데이터 품질 보고서 — buyers 정제 전·후 (2일차)

- 입력(읽기 전용): `data/checkpoints/d2_start.xlsx` 시트 buyers · fx_at_ref, `data/checkpoints/fx_krw_daily.csv`
- 출력: `workbench/day2/outputs/d2_buyers_clean.csv`
- 규칙: `workbench/day2/rules/정제규칙.md` 1–7칸 · 코드: `scripts/clean_buyers.py` (이 보고서의 숫자는 모두 이 코드가 계산)
- 기준일: 2026-08-31

## 1. 모양
|  | 전 | 후 |
|---|---|---|
| 행 × 열 | 150 × 28 | 150 × 25 |
| buyer_id 중복 | 0 | 0 |

## 2. 통화 표기 (1칸)
표기 종류 9 → 4

| 원천 표기 | 건수 | → ccy_clean |
|---|---|---|
| `USD` | 81 | USD |
| `EUR` | 18 | EUR |
| `US$` | 15 | USD |
| `usd` | 14 | USD |
| `JPY` | 8 | JPY |
| `CNY` | 5 | CNY |
| `euro` | 5 | EUR |
| `RMB` | 2 | CNY |
| `yen` | 2 | JPY |

| ccy_clean | 건수 |
|---|---|
| USD | 110 |
| EUR | 23 |
| JPY | 10 |
| CNY | 7 |

## 3. 숫자 열의 문자열 셀 (2칸)
| 열 | 전: 문자열 셀 | 후 |
|---|---|---|
| ar_balance | 9 | 0 |
| ar_current | 2 | 0 |
| ar_1_30 | 2 | 0 |
| ar_31_60 | 0 | 0 |
| ar_61_90 | 0 | 0 |
| ar_91p | 0 | 0 |

바꾼 값:

| buyer_id | 열 | 원래 값 | 바꾼 값 |
|---|---|---|---|
| B005 | ar_balance | `' 195900 '` | 195,900 |
| B009 | ar_balance | `'CNY 317,000'` | 317,000 |
| B015 | ar_balance | `'7,680'` | 7,680 |
| B034 | ar_balance | `'200,520'` | 200,520 |
| B043 | ar_balance | `'155,200 CNY'` | 155,200 |
| B083 | ar_balance | `'2,200'` | 2,200 |
| B086 | ar_balance | `'EUR 143,620'` | 143,620 |
| B114 | ar_balance | `' 1458000 '` | 1,458,000 |
| B141 | ar_balance | `'47.0k'` | 47,000 |
| B076 | ar_current | `'51,970'` | 51,970 |
| B091 | ar_current | `'7,980'` | 7,980 |
| B008 | ar_1_30 | `'6,850'` | 6,850 |
| B072 | ar_1_30 | `'8,320'` | 8,320 |

## 4. 단위 의심 (4칸) — USD 환산 잔액 > 한도 × 10
| buyer_id | 원통화 잔액(전) | USD(전) | 한도 USD | 원통화 잔액(후, ÷1,000) | USD(후) |
|---|---|---|---|---|---|
| B072 | 8,320,000 | 9,665,368 | 10,000 | 8,320 | 9,665 |

참고: 원통화 그대로 비교했다면 12건이 걸렸음(통화 차이 때문).

## 5. 재무 결측 · 비율 대체 (3칸 · 5칸)
| 재무 원값 열 | 빈칸(전) |
|---|---|
| current_assets | 18 |
| current_liabilities | 39 |
| total_liabilities | 18 |
| equity | 34 |
| revenue | 18 |
| accounts_receivable | 39 |
| operating_income | 37 |

- `fin_missing`=1: 47행 (유동자산·유동부채·총부채·자기자본·매출 중 하나라도 빈칸)
- `neg_equity`=1: 2행 — B013, B048

| 비율 열 | 계산식 | 빈칸(대체 전) | 중위수(대체 전, 빈칸 제외) | 채운 수 | 빈칸(후) |
|---|---|---|---|---|---|
| current_ratio | 유동자산 ÷ 유동부채 | 39 | 1.4218 | 39 | 0 |
| debt_to_equity | 총부채 ÷ 자기자본 (자기자본 ≤ 0이면 빈칸) | 36 | 1.4579 | 34 | 2 |
| dso_buyer | 매출채권 ÷ 매출 × 365 | 39 | 66.4395 | 39 | 0 |
| op_margin | 영업이익 ÷ 매출 | 37 | 0.0654 | 37 | 0 |

## 6. 국가위험 (6칸)
|  | 건수 |
|---|---|
| 원천 `oecd_crc` = `-` | 57 |
| 원천 `oecd_crc` 빈칸 | 0 |
| `crc_unclassified`=1 (→ country_risk 0) | 57 |

| country_risk | 건수 |
|---|---|
| 0 | 57 |
| 2 | 35 |
| 3 | 40 |
| 4 | 4 |
| 5 | 7 |
| 6 | 7 |

## 7. 환율 (7칸)
- USD 환산: `fx_at_ref` ref_date=2026-08-31 행만 사용
- lag30: 기준일−30일 → 관측일 2026-07-31, 기준일−60일 → 관측일 2026-07-02 (값 없으면 직전 관측일)
- 검산: 일별 파일로 다시 계산한 30일 변화가 `fx_at_ref`의 chg_30d와 4개 통화 모두 일치(코드 assert)

| 통화 | krw_close(기준일) | 1단위 → USD | fx_chg_30d | 2026-07-31 | 2026-07-02 | fx_chg_30d_lag30 |
|---|---|---|---|---|---|---|
| USD | 1,368.25 | 1.000000 | -0.0477 | 1,436.81 | 1,538.05 | -0.0658 |
| EUR | 1,589.50 | 1.161703 | -0.0396 | 1,655.06 | 1,760.76 | -0.0600 |
| CNY | 203.62 | 0.148818 | -0.0433 | 212.83 | 226.56 | -0.0606 |
| JPY | 856.55 /100엔 | 0.006260 | -0.0512 | 902.75 | 955.90 | -0.0556 |

## 8. 결과 열별 빈칸 (후)
| 열 | 빈칸 | 이유 |
|---|---|---|
| pct_current | 51 | 잔액 0 → 분모 0 |
| pct_ar_31p | 51 | 잔액 0 → 분모 0 |
| pct_91plus | 51 | 잔액 0 → 분모 0 |
| avg_days_late | 11 | invoices_12m=0 (3칸 ④: 채우지 않음) |
| late_ratio | 11 | invoices_12m=0 → 분모 0 |
| dpd_trend | 55 | avg_dpd_last3m 또는 prev3m 빈칸 (3칸 ④: 채우지 않음) |
| dispute_ratio | 11 | invoices_12m=0 → 분모 0 |
| debt_to_equity | 2 | 자본잠식(5칸: 채우지 않음) |

## 9. 규칙 문서에 없어 이번 코드에서 정한 것 (확인 필요)
- `amt_num` = 2칸 변환 + 4칸 ÷1,000을 거친 원통화 잔액. `ar_balance_usd` = amt_num × 기준일 환율.
- `pct_current` = ar_current ÷ amt_num · `pct_ar_31p` = (ar_31_60 + ar_61_90 + ar_91p) ÷ amt_num · `pct_91plus` = ar_91p ÷ amt_num. 잔액 0이면 빈칸.
- `avg_days_late` = avg_days_late_12m 그대로 · `late_ratio` = late_invoices_12m ÷ invoices_12m · `dispute_ratio` = dispute_cnt_12m ÷ invoices_12m (건수 0이면 빈칸).
- `dpd_trend` = avg_dpd_last3m − avg_dpd_prev3m (양수 = 최근 악화). 둘 중 하나라도 빈칸이면 빈칸.
- 분모 0 → 빈칸으로 두었음. 0으로 둘지, 중위수로 채울지는 사람이 정할 것.
- 2칸 확인 필요 항목은 변환만 하고 값은 그대로: B141 `47.0k` → 47,000(버킷 합 47,030) · B029 소수값.
