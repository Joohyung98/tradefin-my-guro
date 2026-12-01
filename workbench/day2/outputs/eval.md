# 뉴스 점수 평가 — 정답 20건 비교 (2일차)

- 내 결과: `workbench/day2/outputs/news_scored.jsonl` (프롬프트 `workbench/day2/prompts/news_score_v1.md`, AI가 직접 읽고 채점)
- 정답: `data/checkpoints/d2_news_answer.csv` (20건) · 원문: `data/checkpoints/d2_news.csv`
- 계산 코드: `scripts/eval_scores.py`

## 지표

| 지표 | 값 | 계산 |
|---|---|---|
| MAE | 0.40 | Σ\|내 점수 − 정답\| ÷ 20 = 8 ÷ 20 |
| ±2 이내 비율 | 100% | 20 ÷ 20 |
| 라벨 일치율 | 95% | 19 ÷ 20 |
| (참고) 완전 일치 | 60% | 12 ÷ 20 |
| (참고) 치우침 | -0.20 | Σ(내 점수 − 정답) ÷ 20 — 음수면 정답보다 위험 쪽 |

## 차이가 가장 큰 2건

최대 |차이|는 1이고 이 값의 건이 8건이다. 순서는 라벨 불일치 먼저, 그다음 confidence 높은 순으로 정했다.

### N01339 (B032) — 내 점수 4(high) vs 정답 5(watch), confidence 0.55

- 원문 headline: "Nilora Water & Wastewater Authority warns margins will narrow on higher input costs"
- 원문 body_short: "Management expects operating margin to fall by about 19 points this year."
- 정답 메모: 약한 부정·경계(실적 둔화 전망·원가 상승·소규모 소송·투자·가동 연기) → 앵커 5
- 이유: 규칙 척도상 '원가 상승·실적 둔화 전망'은 5인데, 본문의 '19 points' 하락 폭을 보고 한 단계 더 내려 4(high)로 매겨 라벨까지 어긋났다.

### N01321 (B140) — 내 점수 7(low) vs 정답 8(low), confidence 0.9

- 원문 headline: "Kalora Machinery LLC to exhibit at international water technology fair"
- 원문 body_short: "The company will present its latest monitoring solutions."
- 정답 메모: 중립·일상 소식(신제품·전시회·인사 — 위험 신호 없음) → 앵커 6–8
- 이유: 전시회 참가는 둘 다 6–8 중립 대역이지만, 나는 일상 소식을 7로, 정답은 8로 두었다(N01361·N01356도 같은 방향 −1).

## 전체 20건

| news_id | buyer | 내 점수 | 정답 | 차이 | 내 라벨 | 정답 라벨 | confidence |
|---|---|---|---|---|---|---|---|
| N01314 | B088 | 4 | 3 | +1 | high | high | 0.6 |
| N01321 | B140 | 7 | 8 | -1 | low | low | 0.9 |
| N01339 | B032 | 4 | 5 | -1 | high ✗ | watch | 0.55 |
| N01347 | B077 | 9 | 10 | -1 | low | low | 0.85 |
| N01356 | B065 | 7 | 8 | -1 | low | low | 0.8 |
| N01360 | B086 | 8 | 9 | -1 | low | low | 0.6 |
| N01361 | B002 | 7 | 8 | -1 | low | low | 0.85 |
| N01371 | B066 | 4 | 3 | +1 | high | high | 0.6 |
| N01295 | B128 | 7 | 7 | +0 | low | low | 0.6 |
| N01311 | B013 | 0 | 0 | +0 | severe | severe | 0.9 |
| N01312 | B081 | 7 | 7 | +0 | low | low | 0.6 |
| N01327 | B053 | 7 | 7 | +0 | low | low | 0.6 |
| N01334 | B053 | 5 | 5 | +0 | watch | watch | 0.7 |
| N01343 | B113 | 5 | 5 | +0 | watch | watch | 0.6 |
| N01351 | B134 | 9 | 9 | +0 | low | low | 0.65 |
| N01354 | B048 | 0 | 0 | +0 | severe | severe | 0.85 |
| N01357 | B018 | 7 | 7 | +0 | low | low | 0.6 |
| N01374 | B085 | 2 | 2 | +0 | severe | severe | 0.8 |
| N01381 | B141 | 9 | 9 | +0 | low | low | 0.9 |
| N01383 | B034 | 7 | 7 | +0 | low | low | 0.85 |
