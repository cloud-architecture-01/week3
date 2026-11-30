# 문서 준비 가이드

Knowledge Base에 넣을 문서는 학생이 직접 학교 사이트에서 받습니다. 최소 6~10개면 MVP 확인에 충분합니다.

## 1. 받을 문서 (1주차 기획서 2장 기준)
| 폴더 | category | 예시 | 받는 곳 |
| --- | --- | --- | --- |
| docs/academic | 학사 | 연도별 교육과정 책자, 학사 일정, 수강신청 안내 | 충남대학교 학사 정보 사이트, 대학 홈페이지 학사 공지 |
| docs/regulation | 규정 | 학칙, 학사운영규정 | 대학 규정집 |
| docs/scholarship | 장학 | 교내 장학금 안내, 학기별 장학 공지 | 대학 장학 안내, 학부 공지 |
| docs/graduation | 졸업 | 학부 졸업 요건 안내 | 학부 홈페이지 |
| docs/faq | FAQ | 직접 작성한 FAQ (templates/faq_template.md 참고) | 직접 작성 |

## 2. 형식 규칙
- Knowledge Base는 HWP를 읽지 못합니다. 한글 파일은 한컴오피스나 한컴독스에서 PDF로 저장합니다.
- 공지 본문만 있는 게시글은 브라우저 인쇄 기능의 "PDF로 저장"을 씁니다.
- 파일 이름은 영문, 숫자, 하이픈(-), 밑줄(_)만 씁니다. 예: 2026-1_scholarship_notice.pdf
- 스캔 이미지로만 된 PDF는 글자를 읽지 못할 수 있습니다. 텍스트를 드래그할 수 있는 PDF인지 확인합니다.

## 3. manifest.csv 작성
templates/manifest.csv 를 docs/manifest.csv 로 복사하고 문서마다 한 줄씩 적습니다.

| 열 | 내용 | 예시 |
| --- | --- | --- |
| file | docs/ 기준 경로 | academic/2022_curriculum.pdf |
| title | 출처 카드에 보일 제목 | 2022학년도 충남대학교 교육과정 |
| category | 학사, 장학, 졸업, 규정, FAQ 중 하나 | 학사 |
| source_url | 원문 주소 (출처 카드 링크) | https://... |
| posted_at | 게시일 YYYYMMDD | 20220301 |
| admission_from, admission_to | 적용 입학 연도 범위. 모든 학번이면 2000, 2100 | 2022, 2022 |
| student_type | 주전공, 복수전공, 편입, 전체 중 하나 | 전체 |

작성 후 `python scripts/make_metadata.py` 를 실행하면 문서마다 metadata 파일이 생깁니다.
