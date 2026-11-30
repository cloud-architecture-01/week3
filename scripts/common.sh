#!/usr/bin/env bash
# 다른 script에서 공통으로 쓰는 값과 함수입니다.
REGION="ap-northeast-2"
STACK="cnu-cc-guide-dev"

# CloudFormation stack의 Outputs 값을 읽습니다. 예: output SiteUrl
output() {
  aws cloudformation describe-stacks --region "${REGION}" --stack-name "${STACK}" \
    --query "Stacks[0].Outputs[?OutputKey=='$1'].OutputValue" --output text
}
