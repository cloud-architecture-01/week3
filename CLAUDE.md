# 컴융 길잡이 (cnu-cc-guide)

충남대학교 컴퓨터융합학부 학생에게 학사 공지, 장학금, 졸업 요건을 근거 문서와 함께 안내하는 RAG 챗봇입니다.

## 구성 (모두 template.yaml 하나로 배포)
- 리전: ap-northeast-2 (서울). stack 이름: cnu-cc-guide-dev
- 문서: S3 `cnu-cc-guide-docs-<계정 ID>/raw/` → Bedrock Knowledge Base `cnu-cc-guide-kb` (Titan Text Embeddings V2, 고정 크기 500 tokens, 20% overlap) → S3 Vectors `cnu-cc-guide-index`
- API: API Gateway REST → Lambda `cnu-cc-guide-chat` (src/chat/app.py): Retrieve, 관련도 점수 판단(MIN_SCORE), Claude Converse 호출, 인용 번호 [n] 파싱, DynamoDB log
- 화면: web/index.html (빌드 없는 단일 파일) → S3 `cnu-cc-guide-web-<계정 ID>` → CloudFront. `/api/*` 는 CloudFront가 API Gateway로 전달
- 검색 필터 metadata: admission_from, admission_to (숫자), student_type (주전공, 복수전공, 편입, 전체), category, title, source_url, posted_at

## 자주 쓰는 명령
- 테스트: `python -m pytest -q`
- 배포: `sam build && sam deploy`
- 문서 metadata 생성: `python scripts/make_metadata.py`
- 문서 업로드와 수집: `bash scripts/sync_docs.sh`
- 화면 배포: `bash scripts/deploy_web.sh`
- 대표 질문 실행: `python scripts/ask.py`
- Lambda log 보기: `aws logs tail /aws/lambda/cnu-cc-guide-chat --since 10m --region ap-northeast-2`

## 규칙
- access key 같은 비밀 값은 코드와 커밋에 넣지 않습니다.
- Lambda IAM 권한은 필요한 action과 resource만 template.yaml에 적습니다.
- 오류를 고치면 DEBUGGING.md에 현상(원문), 원인, 수정 내용, 확인 결과를 한 줄로 남깁니다.
- 커밋 메시지는 `feat:`, `fix:`, `docs:`, `chore:`, `test:` 로 시작합니다.
