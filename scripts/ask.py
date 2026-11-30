"""대표 질문을 배포된 서비스에 보내고, 결과를 results/ 에 Markdown 표로 저장합니다.

사용법:
  python scripts/ask.py                      # stack Outputs의 SiteUrl 사용
  python scripts/ask.py --url https://xxxx.cloudfront.net
질문 목록: tests/questions.csv (question, admission_year, student_type, expect)
"""

import argparse
import csv
import json
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def site_url():
    out = subprocess.run(
        ["aws", "cloudformation", "describe-stacks", "--region", "ap-northeast-2",
         "--stack-name", "cnu-cc-guide-dev",
         "--query", "Stacks[0].Outputs[?OutputKey=='SiteUrl'].OutputValue", "--output", "text"],
        capture_output=True, text=True, check=True)
    return out.stdout.strip()


def ask(url, row):
    payload = {"question": row["question"]}
    if row.get("admission_year"):
        payload["admission_year"] = int(row["admission_year"])
    if row.get("student_type"):
        payload["student_type"] = row["student_type"]
    req = urllib.request.Request(
        url.rstrip("/") + "/api/chat",
        data=json.dumps(payload, ensure_ascii=False).encode(),
        headers={"Content-Type": "application/json"}, method="POST")
    started = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=40) as res:
            body = json.loads(res.read().decode())
            status = res.status
    except urllib.error.HTTPError as err:
        status = err.code
        body = {"error": err.read().decode(errors="replace")}
    body["_wall_ms"] = round((time.perf_counter() - started) * 1000)
    body["_status"] = status
    return body


def cell(text):
    return str(text).replace("|", "\\|").replace("\n", " ")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url")
    args = ap.parse_args()
    url = args.url or site_url()

    rows = list(csv.DictReader((ROOT / "tests/questions.csv").open(encoding="utf-8-sig")))
    lines = [f"# 대표 질문 실행 결과 ({datetime.now():%Y-%m-%d %H:%M})", "", f"서비스 주소: {url}", "",
             "| # | 질문 | 필터 | HTTP | 답변 가능 | 기대 | 일치 | 답변 | 출처 | 응답 시간(ms) |",
             "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    matched = 0
    for i, row in enumerate(rows, 1):
        r = ask(url, row)
        answerable = r.get("answerable")
        expect = row.get("expect", "").strip()
        ok = (expect == "answer" and answerable is True) or (expect == "no_answer" and answerable is False)
        matched += ok
        srcs = "; ".join(f"[{s['n']}] {s['title']}" for s in r.get("sources", []))
        flt = " ".join(x for x in [row.get("admission_year", ""), row.get("student_type", "")] if x) or "없음"
        lines.append(f"| {i} | {cell(row['question'])} | {flt} | {r['_status']} | {answerable} | {expect} | "
                     f"{'O' if ok else 'X'} | {cell(r.get('answer') or r.get('error', ''))} | {cell(srcs)} | {r['_wall_ms']} |")
        print(f"[{i}] {row['question']} -> answerable={answerable}, {r['_wall_ms']}ms")
        print(f"    {r.get('answer') or r.get('error')}")
        for s in r.get("sources", []):
            print(f"    [{s['n']}] {s['title']} ({s.get('category')}, {s.get('posted_at')}) score={s.get('score')}")
    lines += ["", f"기대와 일치: {matched}/{len(rows)}"]

    out_dir = ROOT / "results"
    out_dir.mkdir(exist_ok=True)
    out = out_dir / f"answers-{datetime.now():%Y%m%d-%H%M}.md"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\n저장: {out.relative_to(ROOT)}  (기대와 일치 {matched}/{len(rows)})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
