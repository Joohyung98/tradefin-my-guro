"""2일차: 뉴스 점수(news_scored.jsonl)를 정답 20건(d2_news_answer.csv)과 비교.

지표
  MAE        = mean(|내 점수 − 정답 점수|)
  ±2 이내    = |차이| ≤ 2 인 건 ÷ 정답 건수
  라벨 일치율 = label == label_true 인 건 ÷ 정답 건수
차이가 가장 큰 2건: |차이| 큰 순 → 같으면 라벨 불일치 먼저 → 같으면 confidence 높은 순(확신하고 틀린 것 먼저).

입력(읽기 전용): workbench/day2/outputs/news_scored.jsonl · data/checkpoints/d2_news_answer.csv · data/checkpoints/d2_news.csv
출력: workbench/day2/outputs/eval.md
실행: uv run python scripts/eval_scores.py
"""
import csv
import json

SCORED = "workbench/day2/outputs/news_scored.jsonl"
ANSWER = "data/checkpoints/d2_news_answer.csv"
NEWS = "data/checkpoints/d2_news.csv"
OUT = "workbench/day2/outputs/eval.md"
PROMPT = "workbench/day2/prompts/news_score_v1.md"

# 이유 문장 — 원문과 규칙을 읽고 사람이(이번에는 AI 초안) 쓴 해석. 숫자가 아니므로 코드가 만들지 않는다.
REASONS = {
    "N01339": "규칙 척도상 '원가 상승·실적 둔화 전망'은 5인데, 본문의 '19 points' 하락 폭을 보고 한 단계 더 내려 4(high)로 매겨 라벨까지 어긋났다.",
    "N01321": "전시회 참가는 둘 다 6–8 중립 대역이지만, 나는 일상 소식을 7로, 정답은 8로 두었다(N01361·N01356도 같은 방향 −1).",
}

mine = {o["news_id"]: o for o in map(json.loads, open(SCORED, encoding="utf-8"))}
ans = list(csv.DictReader(open(ANSWER, encoding="utf-8-sig")))
news = {r["news_id"]: r for r in csv.DictReader(open(NEWS, encoding="utf-8-sig"))}

missing = [a["news_id"] for a in ans if a["news_id"] not in mine]
assert not missing, f"내 결과에 없는 정답 news_id: {missing}"

rows = []
for a in ans:
    m = mine[a["news_id"]]
    t = int(a["news_sent_0_10_true"])
    rows.append({
        "news_id": a["news_id"], "buyer_id": m["buyer_id"], "mine": m["news_sent_0_10"], "true": t,
        "diff": m["news_sent_0_10"] - t, "label": m["label"], "label_true": a["label_true"],
        "confidence": m["confidence"], "evidence": m["evidence"], "note": a["note_ko"],
    })

n = len(rows)
mae = sum(abs(r["diff"]) for r in rows) / n
within2 = sum(abs(r["diff"]) <= 2 for r in rows)
label_ok = sum(r["label"] == r["label_true"] for r in rows)

ranked = sorted(rows, key=lambda r: (-abs(r["diff"]), r["label"] == r["label_true"], -r["confidence"]))
top2 = ranked[:2]
max_abs = abs(ranked[0]["diff"])
n_at_max = sum(abs(r["diff"]) == max_abs for r in rows)

L = ["# 뉴스 점수 평가 — 정답 20건 비교 (2일차)\n",
     f"- 내 결과: `{SCORED}` (프롬프트 `{PROMPT}`, AI가 직접 읽고 채점)",
     f"- 정답: `{ANSWER}` ({n}건) · 원문: `{NEWS}`",
     "- 계산 코드: `scripts/eval_scores.py`\n",
     "## 지표\n",
     "| 지표 | 값 | 계산 |",
     "|---|---|---|",
     f"| MAE | {mae:.2f} | Σ\\|내 점수 − 정답\\| ÷ {n} = {sum(abs(r['diff']) for r in rows)} ÷ {n} |",
     f"| ±2 이내 비율 | {within2 / n:.0%} | {within2} ÷ {n} |",
     f"| 라벨 일치율 | {label_ok / n:.0%} | {label_ok} ÷ {n} |",
     f"| (참고) 완전 일치 | {sum(r['diff'] == 0 for r in rows) / n:.0%} | {sum(r['diff'] == 0 for r in rows)} ÷ {n} |",
     f"| (참고) 치우침 | {sum(r['diff'] for r in rows) / n:+.2f} | Σ(내 점수 − 정답) ÷ {n} — 음수면 정답보다 위험 쪽 |\n",
     "## 차이가 가장 큰 2건\n",
     f"최대 |차이|는 {max_abs}이고 이 값의 건이 {n_at_max}건이다. 순서는 라벨 불일치 먼저, 그다음 confidence 높은 순으로 정했다.\n"]
for r in top2:
    src = news[r["news_id"]]
    L += [f"### {r['news_id']} ({r['buyer_id']}) — 내 점수 {r['mine']}({r['label']}) vs 정답 {r['true']}({r['label_true']}), confidence {r['confidence']}\n",
          f"- 원문 headline: \"{src['headline']}\"",
          f"- 원문 body_short: \"{src['body_short']}\"",
          f"- 정답 메모: {r['note']}",
          f"- 이유: {REASONS.get(r['news_id'], '확인 필요 — 이유 문장 없음')}\n"]

L += ["## 전체 20건\n",
      "| news_id | buyer | 내 점수 | 정답 | 차이 | 내 라벨 | 정답 라벨 | confidence |",
      "|---|---|---|---|---|---|---|---|"]
for r in sorted(rows, key=lambda r: (-abs(r["diff"]), r["news_id"])):
    mark = "" if r["label"] == r["label_true"] else " ✗"
    L.append(f"| {r['news_id']} | {r['buyer_id']} | {r['mine']} | {r['true']} | {r['diff']:+d} | {r['label']}{mark} | {r['label_true']} | {r['confidence']} |")

open(OUT, "w", encoding="utf-8").write("\n".join(L) + "\n")
print(f"MAE {mae:.2f} · ±2 이내 {within2}/{n} · 라벨 일치 {label_ok}/{n}")
print("가장 큰 2건:", [(r["news_id"], r["diff"]) for r in top2], f"(|차이|={max_abs}인 건 {n_at_max}개)")
print(f"저장: {OUT}")
