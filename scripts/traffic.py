"""4주차 운영 점검용 트래픽 발생 script입니다.

질문 세트(tests/questions_week4.csv)를 여러 번 섞어서 일정 간격으로 보내고,
잘못된 요청(400)과 짧은 몰림 구간(throttle 429)도 함께 만듭니다.
결과는 results/traffic-<label>-<시각>.jsonl 에 한 줄씩 저장합니다.

사용법:
  python scripts/traffic.py --label round1 --passes 3 --minutes 30
  python scripts/traffic.py --label round2 --passes 1 --minutes 10 --no-burst
"""

import argparse
import concurrent.futures as cf
import csv
import json
import random
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ask import site_url  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


def post(url, path, payload=None, raw=None, timeout=40):
    data = raw if raw is not None else json.dumps(payload, ensure_ascii=False).encode()
    req = urllib.request.Request(url.rstrip("/") + path, data=data,
                                 headers={"Content-Type": "application/json"}, method="POST")
    return send(req, timeout)


def get(url, path, timeout=10):
    return send(urllib.request.Request(url.rstrip("/") + path, method="GET"), timeout)


def send(req, timeout):
    started = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as res:
            status, text = res.status, res.read().decode()
    except urllib.error.HTTPError as err:
        status, text = err.code, err.read().decode(errors="replace")
    except Exception as err:  # timeout, 연결 오류
        status, text = 0, str(err)
    try:
        body = json.loads(text)
    except json.JSONDecodeError:
        body = {"raw": text[:300]}
    return status, body, round((time.perf_counter() - started) * 1000)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url")
    ap.add_argument("--label", default="run")
    ap.add_argument("--passes", type=int, default=3)
    ap.add_argument("--minutes", type=float, default=30)
    ap.add_argument("--ids", help="보낼 질문 id 목록 (예: 1,5,8)")
    ap.add_argument("--no-burst", action="store_true")
    ap.add_argument("--seed", type=int, default=4)
    args = ap.parse_args()

    url = args.url or site_url()
    rows = list(csv.DictReader((ROOT / "tests/questions_week4.csv").open(encoding="utf-8-sig")))
    if args.ids:
        keep = set(args.ids.split(","))
        rows = [r for r in rows if r["id"] in keep]
    rnd = random.Random(args.seed)
    plan = []
    for p in range(args.passes):
        batch = rows[:]
        rnd.shuffle(batch)
        plan += [("chat", r, p + 1) for r in batch]

    # 잘못된 요청: 빈 질문, 500자 초과, JSON 형식 오류
    if not args.no_burst:
        for pos, bad in zip([5, len(plan) // 2, len(plan) - 3],
                            [{"question": "   "}, {"question": "가" * 501}, b"{not json"]):
            plan.insert(pos, ("bad", bad, 0))
        plan.insert(len(plan) // 3, ("burst", None, 0))

    out = ROOT / "results" / f"traffic-{args.label}-{datetime.now():%Y%m%d-%H%M}.jsonl"
    out.parent.mkdir(exist_ok=True)
    gap = args.minutes * 60 / max(len(plan), 1)
    print(f"{len(plan)}건을 약 {gap:.1f}초 간격으로 보냅니다 -> {out.relative_to(ROOT)}")

    with out.open("w", encoding="utf-8") as f:
        for i, (kind, item, p) in enumerate(plan, 1):
            t = time.time()
            if kind == "chat":
                payload = {"question": item["question"]}
                if item["admission_year"]:
                    payload["admission_year"] = int(item["admission_year"])
                if item["student_type"]:
                    payload["student_type"] = item["student_type"]
                status, body, ms = post(url, "/api/chat", payload)
                rec = {"kind": kind, "id": item["id"], "pass": p, "group": item["group"],
                       "question": item["question"], "filter": [item["admission_year"], item["student_type"]],
                       "expect": item["expect"], "status": status, "wall_ms": ms, **body}
                print(f"[{i}/{len(plan)}] #{item['id']} {status} answerable={body.get('answerable')} {ms}ms")
            elif kind == "bad":
                status, body, ms = post(url, "/api/chat", raw=item) if isinstance(item, bytes) else post(url, "/api/chat", item)
                rec = {"kind": kind, "payload": item.decode() if isinstance(item, bytes) else
                       {k: (v[:20] + "...") if len(v) > 20 else v for k, v in item.items()},
                       "status": status, "wall_ms": ms, **body}
                print(f"[{i}/{len(plan)}] 잘못된 요청 -> {status}")
            else:
                # health 경로로 40건을 동시에 보내 stage throttle(초당 5건, burst 10)을 확인합니다.
                with cf.ThreadPoolExecutor(max_workers=40) as ex:
                    res = list(ex.map(lambda _: get(url, "/api/health"), range(40)))
                codes = {}
                for status, _, _ in res:
                    codes[status] = codes.get(status, 0) + 1
                # 질문 API에도 12건을 동시에 보내 Lambda 동시 실행 한도(10)를 넘길 때의 응답을 확인합니다.
                q = {"question": "졸업논문 제출 기한은 언제인가요?", "admission_year": 2023, "student_type": "주전공"}
                with cf.ThreadPoolExecutor(max_workers=12) as ex:
                    res2 = list(ex.map(lambda _: post(url, "/api/chat", q), range(12)))
                chat_codes = {}
                for status, _, _ in res2:
                    chat_codes[status] = chat_codes.get(status, 0) + 1
                rec = {"kind": kind, "requests": 40, "status_counts": codes,
                       "chat_requests": 12, "chat_status_counts": chat_codes}
                print(f"[{i}/{len(plan)}] 몰림 구간 health 40건 -> {codes}, chat 12건 -> {chat_codes}")
            rec["sent_at"] = datetime.fromtimestamp(t).isoformat(timespec="seconds")
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            f.flush()
            rest = gap - (time.time() - t)
            if rest > 0 and i < len(plan):
                time.sleep(rest)
    print(f"저장: {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
