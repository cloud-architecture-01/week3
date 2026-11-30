"""docs/manifest.csv 를 읽어 문서마다 <파일명>.metadata.json 을 만듭니다.

Knowledge Base는 같은 폴더에 있는 <파일명>.metadata.json 을 읽어 검색 필터용 metadata로 씁니다.
사용법: python scripts/make_metadata.py
"""

import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
MANIFEST = DOCS / "manifest.csv"

CATEGORIES = {"학사", "장학", "졸업", "규정", "FAQ"}
STUDENT_TYPES = {"주전공", "복수전공", "편입", "전체"}
SUPPORTED = {".pdf", ".txt", ".md", ".html", ".htm", ".doc", ".docx", ".csv", ".xls", ".xlsx"}


def fail(msg):
    print(f"[오류] {msg}")
    return 1


def main():
    if not MANIFEST.exists():
        return fail(f"{MANIFEST} 가 없습니다. templates/manifest.csv 를 docs/ 로 복사해서 채워 주세요.")

    errors = 0
    listed = set()
    with MANIFEST.open(encoding="utf-8-sig", newline="") as f:
        for line_no, row in enumerate(csv.DictReader(f), start=2):
            rel = (row.get("file") or "").strip()
            if not rel or rel.startswith("#"):
                continue
            path = DOCS / rel
            listed.add(path.resolve())
            where = f"manifest.csv {line_no}행 ({rel})"

            if not path.exists():
                errors += fail(f"{where}: 파일이 없습니다.")
                continue
            if path.suffix.lower() not in SUPPORTED:
                errors += fail(f"{where}: {path.suffix} 형식은 Knowledge Base가 읽지 못합니다. PDF로 변환해 주세요.")
                continue
            category = (row.get("category") or "").strip()
            if category not in CATEGORIES:
                errors += fail(f"{where}: category는 {sorted(CATEGORIES)} 중 하나여야 합니다.")
                continue
            student_type = (row.get("student_type") or "전체").strip()
            if student_type not in STUDENT_TYPES:
                errors += fail(f"{where}: student_type은 {sorted(STUDENT_TYPES)} 중 하나여야 합니다.")
                continue
            try:
                posted_at = int((row.get("posted_at") or "0").replace("-", ""))
                admission_from = int(row.get("admission_from") or 2000)
                admission_to = int(row.get("admission_to") or 2100)
            except ValueError:
                errors += fail(f"{where}: posted_at(YYYYMMDD), admission_from, admission_to는 숫자여야 합니다.")
                continue
            if admission_from > admission_to:
                errors += fail(f"{where}: admission_from이 admission_to보다 큽니다.")
                continue
            title = (row.get("title") or path.stem).strip()

            meta = {
                "metadataAttributes": {
                    "title": title[:120],
                    "category": category,
                    "source_url": (row.get("source_url") or "").strip(),
                    "posted_at": posted_at,
                    "admission_from": admission_from,
                    "admission_to": admission_to,
                    "student_type": student_type,
                }
            }
            out = path.with_name(path.name + ".metadata.json")
            out.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
            print(f"[완료] {out.relative_to(ROOT)}")

    for path in DOCS.rglob("*"):
        if path.is_file() and path.suffix.lower() in SUPPORTED and path.resolve() not in listed \
                and not path.name.endswith(".metadata.json") and path.name != "manifest.csv":
            print(f"[경고] manifest.csv에 없는 문서: {path.relative_to(ROOT)} (metadata 없이 올라가면 필터 검색에서 빠집니다)")

    if errors:
        print(f"\n오류 {errors}건을 고친 뒤 다시 실행해 주세요.")
        return 1
    print("\nmetadata 생성을 마쳤습니다. 다음 단계: bash scripts/sync_docs.sh")
    return 0


if __name__ == "__main__":
    sys.exit(main())
