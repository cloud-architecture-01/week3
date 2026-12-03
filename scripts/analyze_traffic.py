"""traffic.py 결과(jsonl)를 요약합니다. 상태 코드, 응답 시간 분포, 답변 가능 여부의 기대 일치, 반복 질문의 답변 일관성을 봅니다.

사용법: python scripts/analyze_traffic.py results/traffic-round1-*.jsonl
"""

import json
import statistics
import sys
from collections import Counter, defaultdict


def pct(values, p):
    if not values:
        return 0
    s = sorted(values)
    k = max(0, min(len(s) - 1, round(p / 100 * (len(s) - 1))))
    return s[k]


def main(paths):
    recs = [json.loads(line) for p in paths for line in open(p, encoding="utf-8")]
    chats = [r for r in recs if r["kind"] == "chat"]
    status = Counter(r["status"] for r in chats)
    bad = [r for r in recs if r["kind"] == "bad"]
    bursts = [r for r in recs if r["kind"] == "burst"]
    ok = [r for r in chats if r["status"] == 200]
    lat = [r["latency_ms"] for r in ok]
    wall = [r["wall_ms"] for r in ok]
    ans = [r["latency_ms"] for r in ok if r.get("answerable")]
    noans = [r["latency_ms"] for r in ok if not r.get("answerable")]
    match = [r for r in ok if (r["expect"] == "answer") == bool(r.get("answerable"))]

    print(f"질문 요청 {len(chats)}건, 상태 코드 {dict(status)}")
    print(f"잘못된 요청 {len(bad)}건: {[r['status'] for r in bad]}")
    for b in bursts:
        print(f"몰림 구간 health {b['requests']}건: {b['status_counts']}, chat {b.get('chat_requests', 0)}건: {b.get('chat_status_counts')}")
    print(f"Lambda 처리 시간(ms) p50 {pct(lat, 50)}, p90 {pct(lat, 90)}, 최대 {max(lat, default=0)}, 평균 {round(statistics.mean(lat)) if lat else 0}")
    print(f"브라우저 체감 시간(ms) p50 {pct(wall, 50)}, p90 {pct(wall, 90)}, 최대 {max(wall, default=0)}")
    print(f"답변한 요청 p50 {pct(ans, 50)}ms ({len(ans)}건), 답변 불가 요청 p50 {pct(noans, 50)}ms ({len(noans)}건)")
    print(f"답변 가능 여부 기대 일치 {len(match)}/{len(ok)}")

    by_id = defaultdict(list)
    for r in ok:
        by_id[int(r["id"])].append(r)
    print("\nid | 기대 | 답변 가능(회차별) | 답변 동일 | 인용 출처 | p50 ms")
    for i in sorted(by_id):
        rs = by_id[i]
        flags = "".join("O" if r.get("answerable") else "X" for r in rs)
        same = len({r.get("answer") for r in rs}) == 1
        srcs = Counter(s["title"][:28] for r in rs for s in r.get("sources", []))
        print(f"{i} | {rs[0]['expect']} | {flags} | {'같음' if same else '다름'} | "
              f"{'; '.join(f'{t}x{c}' for t, c in srcs.most_common(3))} | {pct([r['latency_ms'] for r in rs], 50)}")


if __name__ == "__main__":
    main(sys.argv[1:])
