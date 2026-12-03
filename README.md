# 컴융 길잡이 (cnu-cc-guide)

충남대학교 컴퓨터융합학부 대학 생활 안내 RAG 챗봇입니다. 학교 문서에서 근거를 찾아 답하고, 답변 아래에 출처 문서를 보여 줍니다.

```
브라우저 ──> CloudFront ──┬── /        ──> S3 웹 버킷 (web/index.html)
                         └── /api/*   ──> API Gateway ──> Lambda (chat)
                                                         ├── Bedrock Knowledge Base ──> S3 Vectors
                                                         ├── Bedrock Claude (답변 생성)
                                                         └── DynamoDB (질문 log)
docs/ ──> S3 문서 버킷 raw/ ──> Knowledge Base 수집 작업 (Titan Embeddings V2)
```

| 경로 | 내용 |
| --- | --- |
| template.yaml | 모든 AWS 리소스 (AWS SAM) |
| src/chat/app.py | POST /api/chat: 검색, 근거 판단, 답변 생성 |
| src/health/app.py | GET /api/health |
| web/index.html | 질문 입력, 답변, 출처 카드 화면 |
| docs/ | Knowledge Base에 넣을 문서와 manifest.csv |
| scripts/ | metadata 생성, 문서 업로드, 화면 배포, 대표 질문 실행 |
| templates/ | manifest.csv, FAQ 작성 양식, 문서 준비 가이드 |
| tests/ | handler 테스트, 대표 질문 목록 |
| DEBUGGING.md | 오류 기록 |
| reports/ | 4주차 운영 점검 결과 (트래픽, 지표, 답변 품질 검토) |

## Knowledge Base 문서 (2026-11-30 수집, 33개)
| 분류 | 개수 | 내용 | 출처 |
| --- | --- | --- | --- |
| 졸업 | 20 | 학번별 졸업요건표(2013~2025 컴퓨터융합학부, 2026 컴퓨터인공지능학부), 별첨, 졸업 안내, 프로젝트와 트랙 이수, 졸업논문, 졸업 예비사정, 미래설계상담 | 학부 홈페이지 졸업요건 게시판과 학사공지, 학사지원과 |
| 학사 | 5 | 2026학년도 학사일정, 휴학 및 복학 안내, 수강신청 확인 및 변경, 동기 계절학기 수강신청, 교육과정 적용연도 변경 | 대학 홈페이지 학사일정, 학사지원과, 학부 학사공지 |
| 장학 | 5 | 대학 장학제도, 학부 성적장학 지침, 국가장학금 1차, 국가근로장학금 1차, 외국어성적우수 장학 | 학생과 장학 안내, 학부 홈페이지 |
| 규정 | 2 | 졸업에 관한 내규, 교과과정 운영에 관한 내규 (2025.5.1. 전부개정) | 학부 홈페이지 졸업요건 게시판 |
| FAQ | 1 | 위 문서를 근거로 직접 작성한 FAQ 9문항 | 직접 작성 |

- 문서 목록, 원문 주소, 적용 입학 연도는 `docs/manifest.csv`에 있습니다.
- 학교 문서 원본(PDF)과 웹 페이지를 옮겨 적은 Markdown은 저장소에 올리지 않습니다. 직접 작성한 `docs/faq/faq.md`와 manifest만 올립니다.
- 학부 졸업요건표는 한 PDF에 여러 학번이 들어 있어서, 입학 연도 필터가 동작하도록 학번별로 나눴습니다. 또 Bedrock PDF parser가 표의 항목 이름과 조건을 다른 청크로 나누는 문제가 있어, pypdf로 뽑은 텍스트를 Markdown 문서로 넣었습니다 (DEBUGGING.md 4번, 10번, 11번).
- 학부 홈페이지(computer.cnu.ac.kr)의 robots.txt는 수집을 허용합니다. 대학 홈페이지(plus.cnu.ac.kr)는 자동 수집을 막고 있어, 필요한 안내 페이지 몇 개만 직접 골라 옮겨 적었습니다.
- HWP 첨부파일은 Knowledge Base가 읽지 못해 넣지 않았습니다. 게시글 본문만 사용했습니다.

## 준비물
AWS CLI v2 (2.32 이상), AWS SAM CLI, Python 3.13, Git, Claude Code.
Bedrock 콘솔 Model catalog에서 Anthropic 모델 사용 사례 양식(FTU)을 한 번 제출해야 Claude를 호출할 수 있습니다.

## 실행 순서
```bash
# 1. 로그인
aws configure set region ap-northeast-2
aws login

# 2. 테스트와 배포 (처음 배포는 CloudFront 생성 때문에 10분 안팎 걸립니다)
python -m pip install pytest boto3
python -m pytest -q
sam build
sam deploy --guided          # 이후에는 sam deploy

# 3. 문서 준비 (templates/DOCS_GUIDE.md 참고)
cp templates/manifest.csv docs/manifest.csv   # 문서마다 한 줄씩 작성
python scripts/make_metadata.py
bash scripts/sync_docs.sh

# 4. 화면 배포
bash scripts/deploy_web.sh

# 5. 대표 질문 실행 (결과는 results/ 에 저장)
python scripts/ask.py
```

## 모니터링 (4주차)
- CloudWatch 대시보드 `cnu-cc-guide`: API 요청 수, 4XX/5XX, 응답 시간(p50, p90), 답변 가능/불가, 검색과 답변 생성 시간, 관련도 점수, Lambda 호출과 throttle, CloudFront 요청 수, 경보 상태, 최근 질문을 한 화면에서 봅니다. 주소는 stack Outputs의 `DashboardUrl`입니다.
- 사용자 지정 지표(namespace `CnuCcGuide`): Lambda가 CloudWatch Embedded Metric Format으로 log를 남기면 CloudWatch가 log에서 지표를 만듭니다. PutMetricData 권한이 필요 없습니다.
- 경보 4개: `cnu-cc-guide-api-5xx`, `cnu-cc-guide-chat-errors`, `cnu-cc-guide-slow-p90`(p90 8초 초과), `cnu-cc-guide-no-answer-rate`(5분 답변 불가 40% 초과). 알림 대상(SNS)은 붙이지 않았습니다.
- Logs Insights 저장 쿼리: `cnu-cc-guide/최근 질문`, `답변 불가 질문`, `느린 요청과 단계별 시간`, `오류`. log의 질문은 학번과 전화번호를 가린 뒤 남깁니다.

```bash
# 트래픽 발생 (질문 세트 tests/questions_week4.csv, 결과는 results/traffic-*.jsonl)
python scripts/traffic.py --label round1 --passes 3 --minutes 30
# 결과 요약과 CloudWatch 지표 집계 (시각은 한국 시간)
python scripts/analyze_traffic.py results/traffic-round1-*.jsonl
python scripts/metrics_summary.py --start 2026-12-03T18:10 --end 2026-12-03T18:42
```

## 자주 생기는 문제
| 현상 | 확인할 것 |
| --- | --- |
| 모든 질문에 "답을 찾지 못했습니다" | sync_docs.sh의 수집 결과에서 numberOfDocumentsIndexed가 0인지, CloudWatch log의 top_scores가 MIN_SCORE보다 낮은지 |
| 필터를 바꾸면 답이 사라짐 | manifest.csv의 admission_from, admission_to, student_type 값 |
| 502 "답변 생성 중 오류" | Anthropic FTU 제출 여부, ModelId가 `aws bedrock list-inference-profiles` 목록에 있는지 |
| 화면이 예전 그대로 | deploy_web.sh 실행 후 1~2분 기다리기, 브라우저 강력 새로고침 |

log 확인: `aws logs tail /aws/lambda/cnu-cc-guide-chat --since 10m --region ap-northeast-2`

관련도 기준값 바꾸기: `sam deploy --parameter-overrides MinScore=0.3`

## 정리
문서 버킷과 웹 버킷을 비운 뒤 `sam delete --stack-name cnu-cc-guide-dev --region ap-northeast-2`.
