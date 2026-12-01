"""2일차: 뉴스 점수 결과(news_scored.jsonl) 검사 — 읽기 전용, 고치지 않는다.

검사 4가지
  1. 줄 수 = 100
  2. news_sent_0_10이 0–10 정수
  3. label이 점수 대역과 맞음 (0–2 severe · 3–4 high · 5 watch · 6–10 low)
  4. evidence가 원문 headline 또는 body_short 안에 글자 그대로 있음 (news_id로 원문을 찾음)

실행: uv run python scripts/validate_scores.py
위반이 있으면 위반 행을 출력하고 종료 코드 1.
"""
import csv
import json
import sys

SCORED = "workbench/day2/outputs/news_scored.jsonl"
NEWS = "data/checkpoints/d2_news.csv"
EXPECTED_LINES = 100


def band(score):
    if score <= 2:
        return "severe"
    if score <= 4:
        return "high"
    if score == 5:
        return "watch"
    return "low"


news = {r["news_id"]: r for r in csv.DictReader(open(NEWS, encoding="utf-8-sig"))}
lines = [ln for ln in open(SCORED, encoding="utf-8").read().splitlines() if ln.strip()]

problems = []  # (줄 번호, news_id, 무엇)

if len(lines) != EXPECTED_LINES:
    problems.append((0, "-", f"줄 수 {len(lines)} ≠ {EXPECTED_LINES}"))

for i, ln in enumerate(lines, 1):
    try:
        o = json.loads(ln)
    except json.JSONDecodeError as e:
        problems.append((i, "-", f"JSON 아님: {e}"))
        continue
    nid = o.get("news_id", "-")
    s = o.get("news_sent_0_10")

    # 2. 점수: 0–10 정수 (bool은 int의 하위형이라 따로 제외)
    score_ok = isinstance(s, int) and not isinstance(s, bool) and 0 <= s <= 10
    if not score_ok:
        problems.append((i, nid, f"점수가 0–10 정수가 아님: {s!r}"))

    # 3. 라벨 대역
    if score_ok and o.get("label") != band(s):
        problems.append((i, nid, f"라벨 {o.get('label')!r} ≠ 점수 {s}의 대역 {band(s)!r}"))

    # 4. evidence 원문 그대로
    src = news.get(nid)
    ev = o.get("evidence")
    if src is None:
        problems.append((i, nid, "원문에 없는 news_id"))
    elif not isinstance(ev, str) or not ev.strip():
        problems.append((i, nid, "evidence 비어 있음"))
    elif ev not in src["headline"] and ev not in src["body_short"]:
        problems.append((i, nid, f"evidence가 원문에 그대로 없음: {ev!r}"))

print(f"검사 대상: {SCORED} ({len(lines)}줄)")
if problems:
    print(f"위반 {len(problems)}건")
    for ln_no, nid, what in problems:
        print(f"  {ln_no:>3}행 {nid}: {what}")
    sys.exit(1)
print("위반 0건 — 4개 검사 모두 통과")
