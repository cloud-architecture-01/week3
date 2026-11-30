"""배포 전에 로컬에서 handler 동작을 확인하는 테스트입니다. 실제 AWS를 호출하지 않습니다."""

import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load(name, rel, env=None, monkeypatch=None):
    if env and monkeypatch:
        for k, v in env.items():
            monkeypatch.setenv(k, v)
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def result(text, score, title="2026학년도 교육과정 해설", page=1.0, url="https://example.ac.kr/a.pdf"):
    return {
        "content": {"text": text},
        "score": score,
        "location": {"s3Location": {"uri": "s3://bucket/raw/academic/a.pdf"}},
        "metadata": {
            "title": title,
            "category": "학사",
            "posted_at": 20260301.0,
            "source_url": url,
            "x-amz-bedrock-kb-document-page-number": page,
        },
    }


class FakeAgentRuntime:
    def __init__(self, results):
        self.results = results
        self.calls = []

    def retrieve(self, **kwargs):
        self.calls.append(kwargs)
        return {"retrievalResults": self.results}


class FakeRuntime:
    def __init__(self, text):
        self.text = text
        self.calls = 0

    def converse(self, **kwargs):
        self.calls += 1
        return {"output": {"message": {"content": [{"text": self.text}]}}}


def chat_module(monkeypatch, results, answer):
    chat = load("chat_app", "src/chat/app.py",
                {"KB_ID": "KB123", "MODEL_ID": "m", "TABLE_NAME": "", "MIN_SCORE": "0.35"}, monkeypatch)
    agent, runtime = FakeAgentRuntime(results), FakeRuntime(answer)
    monkeypatch.setattr(chat, "_client", lambda name: agent if name == "bedrock-agent-runtime" else runtime)
    return chat, agent, runtime


def call(chat, body):
    res = chat.handler({"body": json.dumps(body, ensure_ascii=False)}, None)
    return res["statusCode"], json.loads(res["body"])


def test_health_returns_ok():
    health = load("health_app", "src/health/app.py")
    res = health.handler({}, None)
    assert res["statusCode"] == 200
    assert json.loads(res["body"])["status"] == "ok"


def test_answer_with_cited_sources_only(monkeypatch):
    chat, agent, runtime = chat_module(
        monkeypatch,
        [result("졸업 학점은 130학점을 원칙으로 한다.", 0.71), result("관련 없는 내용", 0.52, title="장학 안내")],
        "졸업에 필요한 학점은 130학점이 원칙입니다[1].",
    )
    status, body = call(chat, {"question": "졸업 학점이 몇 학점이야?", "admission_year": 2023, "student_type": "주전공"})
    assert status == 200
    assert body["answerable"] is True
    assert [s["n"] for s in body["sources"]] == [1]
    assert body["sources"][0]["posted_at"] == "2026-03-01"
    assert body["sources"][0]["page"] == 1
    assert "_text" not in body["sources"][0]


def test_filter_uses_year_range_and_student_type(monkeypatch):
    chat, agent, _ = chat_module(monkeypatch, [], "")
    call(chat, {"question": "졸업 요건", "admission_year": "2022", "student_type": "편입"})
    flt = agent.calls[0]["retrievalConfiguration"]["vectorSearchConfiguration"]["filter"]
    assert flt == {"andAll": [
        {"lessThanOrEquals": {"key": "admission_from", "value": 2022}},
        {"greaterThanOrEquals": {"key": "admission_to", "value": 2022}},
        {"in": {"key": "student_type", "value": ["편입", "전체"]}},
    ]}


def test_low_score_is_not_answerable_and_skips_model(monkeypatch):
    chat, _, runtime = chat_module(monkeypatch, [result("기숙사 이야기", 0.12)], "쓰이면 안 되는 답")
    status, body = call(chat, {"question": "기숙사 통금 시간은?"})
    assert status == 200
    assert body["answerable"] is False
    assert body["sources"] == []
    assert runtime.calls == 0


def test_model_no_answer_token(monkeypatch):
    chat, _, _ = chat_module(monkeypatch, [result("장학금 신청 기간은 3월이다.", 0.6)], "NO_ANSWER")
    _, body = call(chat, {"question": "기숙사 통금 시간은?"})
    assert body["answerable"] is False
    assert "학과사무실" in body["answer"]


def test_prompt_includes_today_for_relative_dates(monkeypatch):
    import datetime as dt
    chat, _, _ = chat_module(monkeypatch, [], "")
    src = chat.to_source(1, result("제2학기 수강신청 2026. 8. 3. ~ 8. 7.", 0.7))
    prompt = chat.build_prompt("이번 학기 수강신청 기간은?", [src], today=dt.date(2026, 11, 30))
    assert prompt.endswith("오늘 날짜: 2026-11-30 (한국 시간)")
    assert "[1] 제목: 2026학년도 교육과정 해설" in prompt


def test_snippet_skips_document_header(monkeypatch):
    chat, _, _ = chat_module(monkeypatch, [], "")
    text = ("# 휴학 안내\n\n- 출처: 학사지원과\n- 원문 주소: https://example.ac.kr/a\n- 수집일: 2026-11-30\n\n"
            "### 휴학 신청\n- 일반휴학은 통합정보시스템에서 신청합니다.")
    assert chat.make_snippet(text) == "- 일반휴학은 통합정보시스템에서 신청합니다."


def test_empty_and_too_long_question(monkeypatch):
    chat, _, _ = chat_module(monkeypatch, [], "")
    assert call(chat, {"question": "  "})[0] == 400
    assert call(chat, {"question": "가" * 501})[0] == 400


def test_mask_student_id_and_phone(monkeypatch):
    chat, _, _ = chat_module(monkeypatch, [], "")
    assert chat.mask("제 학번은 202312345이고 010-1234-5678입니다") == "제 학번은 [학번]이고 [전화번호]입니다"
