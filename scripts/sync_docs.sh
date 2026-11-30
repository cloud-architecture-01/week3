#!/usr/bin/env bash
# docs/ 의 문서와 metadata를 S3 문서 버킷 raw/ 로 올리고, Knowledge Base 수집 작업을 실행합니다.
# 사용법: bash scripts/sync_docs.sh
set -euo pipefail
cd "$(dirname "$0")/.."
source scripts/common.sh

BUCKET="$(output DocsBucketName)"
KB_ID="$(output KnowledgeBaseId)"
DS_ID="$(output DataSourceId)"
echo "문서 버킷: ${BUCKET}, Knowledge Base: ${KB_ID}, Data source: ${DS_ID}"

echo "[1/2] 문서 업로드"
aws s3 sync docs/ "s3://${BUCKET}/raw/" --region "${REGION}" --delete \
  --exclude "manifest.csv" --exclude "*.hwp" --exclude "*.hwpx" --exclude ".DS_Store" --exclude "README*" --exclude "*.gitkeep"

echo "[2/2] 수집 작업 시작"
JOB_ID="$(aws bedrock-agent start-ingestion-job --region "${REGION}" \
  --knowledge-base-id "${KB_ID}" --data-source-id "${DS_ID}" \
  --query ingestionJob.ingestionJobId --output text)"
echo "ingestion job: ${JOB_ID}"

while true; do
  STATUS="$(aws bedrock-agent get-ingestion-job --region "${REGION}" \
    --knowledge-base-id "${KB_ID}" --data-source-id "${DS_ID}" --ingestion-job-id "${JOB_ID}" \
    --query ingestionJob.status --output text)"
  echo "  상태: ${STATUS}"
  case "${STATUS}" in
    COMPLETE|FAILED|STOPPED) break ;;
  esac
  sleep 10
done

aws bedrock-agent get-ingestion-job --region "${REGION}" \
  --knowledge-base-id "${KB_ID}" --data-source-id "${DS_ID}" --ingestion-job-id "${JOB_ID}" \
  --query "ingestionJob.{status:status,statistics:statistics,failureReasons:failureReasons}" --output json

[ "${STATUS}" = "COMPLETE" ] || { echo "수집 작업이 ${STATUS} 상태로 끝났습니다. 위 failureReasons를 확인해 주세요."; exit 1; }
echo "완료. statistics의 numberOfDocumentsFailed가 0인지 확인해 주세요."
