#!/usr/bin/env bash
# web/ 의 화면 파일을 웹 버킷에 올리고 CloudFront cache를 비웁니다.
# 사용법: bash scripts/deploy_web.sh
set -euo pipefail
cd "$(dirname "$0")/.."
source scripts/common.sh

BUCKET="$(output WebBucketName)"
DIST_ID="$(output DistributionId)"

aws s3 sync web/ "s3://${BUCKET}/" --region "${REGION}" --delete --exclude ".DS_Store"
aws cloudfront create-invalidation --distribution-id "${DIST_ID}" --paths "/*" --query Invalidation.Id --output text

echo "완료. 1~2분 뒤 접속해 보세요: $(output SiteUrl)"
