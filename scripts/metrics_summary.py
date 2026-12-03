"""CloudWatch 지표를 기간별로 집계해 운영 보고서용 표를 만듭니다.

사용법:
  python scripts/metrics_summary.py --start 2026-12-03T18:10 --end 2026-12-03T18:42   (한국 시간)
"""

import argparse
import json
import subprocess
from datetime import datetime, timedelta, timezone

KST = timezone(timedelta(hours=9))
REGION = "ap-northeast-2"
API = [{"Name": "ApiName", "Value": "cnu-cc-guide-api"}, {"Name": "Stage", "Value": "dev"}]
FN = [{"Name": "FunctionName", "Value": "cnu-cc-guide-chat"}]
MODEL = [{"Name": "ModelId", "Value": "global.anthropic.claude-haiku-4-5-20251001-v1:0"}]

QUERIES = [
    ("api_count", "AWS/ApiGateway", "Count", API, "Sum"),
    ("api_4xx", "AWS/ApiGateway", "4XXError", API, "Sum"),
    ("api_5xx", "AWS/ApiGateway", "5XXError", API, "Sum"),
    ("api_lat_p50", "AWS/ApiGateway", "Latency", API, "p50"),
    ("api_lat_p90", "AWS/ApiGateway", "Latency", API, "p90"),
    ("api_lat_max", "AWS/ApiGateway", "Latency", API, "Maximum"),
    ("api_int_p50", "AWS/ApiGateway", "IntegrationLatency", API, "p50"),
    ("lambda_inv", "AWS/Lambda", "Invocations", FN, "Sum"),
    ("lambda_err", "AWS/Lambda", "Errors", FN, "Sum"),
    ("lambda_thr", "AWS/Lambda", "Throttles", FN, "Sum"),
    ("lambda_dur_p50", "AWS/Lambda", "Duration", FN, "p50"),
    ("lambda_dur_p90", "AWS/Lambda", "Duration", FN, "p90"),
    ("lambda_dur_max", "AWS/Lambda", "Duration", FN, "Maximum"),
    ("lambda_conc_max", "AWS/Lambda", "ConcurrentExecutions", FN, "Maximum"),
    ("claude_calls", "AWS/Bedrock", "Invocations", MODEL, "Sum"),
    ("claude_in_tokens", "AWS/Bedrock", "InputTokenCount", MODEL, "Sum"),
    ("claude_out_tokens", "AWS/Bedrock", "OutputTokenCount", MODEL, "Sum"),
    ("req", "CnuCcGuide", "Requests", [], "Sum"),
    ("answerable", "CnuCcGuide", "Answerable", [], "Sum"),
    ("noanswer", "CnuCcGuide", "NoAnswer", [], "Sum"),
    ("errors", "CnuCcGuide", "Errors", [], "Sum"),
    ("lat_p50", "CnuCcGuide", "LatencyMs", [], "p50"),
    ("lat_p90", "CnuCcGuide", "LatencyMs", [], "p90"),
    ("retrieve_avg", "CnuCcGuide", "RetrieveMs", [], "Average"),
    ("retrieve_p90", "CnuCcGuide", "RetrieveMs", [], "p90"),
    ("generate_avg", "CnuCcGuide", "GenerateMs", [], "Average"),
    ("generate_p90", "CnuCcGuide", "GenerateMs", [], "p90"),
    ("topscore_avg", "CnuCcGuide", "TopScore", [], "Average"),
    ("topscore_min", "CnuCcGuide", "TopScore", [], "Minimum"),
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", required=True)
    ap.add_argument("--end", required=True)
    args = ap.parse_args()
    start = datetime.fromisoformat(args.start).replace(tzinfo=KST)
    end = datetime.fromisoformat(args.end).replace(tzinfo=KST)
    period = int((end - start).total_seconds()) // 60 * 60
    md = [{"Id": qid, "MetricStat": {"Metric": {"Namespace": ns, "MetricName": name, "Dimensions": dims},
                                     "Period": period, "Stat": stat}, "ReturnData": True}
          for qid, ns, name, dims, stat in QUERIES]
    out = subprocess.run(["aws", "cloudwatch", "get-metric-data", "--region", REGION,
                          "--start-time", start.isoformat(), "--end-time", end.isoformat(),
                          "--metric-data-queries", json.dumps(md)], capture_output=True, text=True, check=True)
    res = {r["Id"]: (r["Values"][0] if r["Values"] else 0) for r in json.loads(out.stdout)["MetricDataResults"]}
    # CloudFront 지표는 us-east-1에 있습니다
    cf = [{"Id": "cf_req", "MetricStat": {"Metric": {"Namespace": "AWS/CloudFront", "MetricName": "Requests",
           "Dimensions": [{"Name": "DistributionId", "Value": "E3B9VNRTJPCPWI"}, {"Name": "Region", "Value": "Global"}]},
           "Period": period, "Stat": "Sum"}}]
    out = subprocess.run(["aws", "cloudwatch", "get-metric-data", "--region", "us-east-1",
                          "--start-time", start.isoformat(), "--end-time", end.isoformat(),
                          "--metric-data-queries", json.dumps(cf)], capture_output=True, text=True, check=True)
    for r in json.loads(out.stdout)["MetricDataResults"]:
        res[r["Id"]] = r["Values"][0] if r["Values"] else 0
    # Claude Haiku 4.5 단가: 입력 100만 토큰당 1달러, 출력 100만 토큰당 5달러 (global inference profile 기준)
    res["claude_cost_usd"] = res.get("claude_in_tokens", 0) / 1e6 * 1 + res.get("claude_out_tokens", 0) / 1e6 * 5
    if res.get("claude_calls"):
        res["in_tokens_per_call"] = res["claude_in_tokens"] / res["claude_calls"]
    print(json.dumps({k: round(v, 3) for k, v in res.items()}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
