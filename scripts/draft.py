#!/usr/bin/env python3
"""관심공고 AI 맞춤 작성: 공고 + 내 경력 정보를 Claude에게 주고 자기소개서·경력기술서 초안을 받는다.

결과는 대시보드 PIN으로 암호화해 docs/drafts.json, docs/drafts.js 에 저장한다
(공개 저장소·공개 Pages에서도 PIN 없이는 읽을 수 없게).

필요한 환경변수 (GitHub Secrets):
  ANTHROPIC_API_KEY  Claude API 키
  DASHBOARD_PIN      대시보드 PIN (암호화 키로 씀)
  CAREER_PROFILE     내 경력 정보 (선택. 없으면 공고 분석 위주의 일반 초안)

사용법:
  python scripts/draft.py --job-id saramin-49123456
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import re
import secrets
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
KST = ZoneInfo("Asia/Seoul")
MODEL = "claude-opus-5-5"
PBKDF2_ITER = 310_000
JOB_ID_RE = re.compile(r"^[a-z0-9]+-[A-Za-z0-9_\-]{1,80}$")

SYSTEM = """당신은 한국 채용 시장에 밝은 커리어 컨설턴트이자 자기소개서 작성 전문가입니다.
지원자의 경력 정보와 채용 공고를 분석해, 그 공고에 맞춘 자기소개서와 경력기술서 초안을 씁니다.

원칙:
- 지원자 경력 정보에 없는 사실(회사명, 수치, 성과, 자격증)을 지어내지 않습니다. 근거가 없으면 [확인 필요: …] 자리표시를 남깁니다.
- 공고 정보는 제목·회사·근무지·연봉·자격요건 정도만 주어집니다. 본문을 본 것처럼 쓰지 말고, 직무명과 업계에서 일반적으로 요구하는 역량으로 추론한 부분은 공고 분석에 '추정'이라고 밝힙니다.
- 자기소개서는 지원동기, 직무 역량, 성과 사례, 입사 후 포부 흐름으로 1,500~2,000자 안팎. 문장은 담백하고 구체적으로 씁니다.
- 경력기술서는 회사·기간·역할·주요 업무·성과를 항목별로 정리하되, 이 공고와 관련 높은 경험을 앞에 둡니다.
- 공고 분석에는 이 공고가 원하는 핵심 역량 3~5개, 지원자와 맞는 점, 보완할 점, 면접에서 나올 만한 질문 3개를 적습니다."""

SCHEMA = {
    "type": "object",
    "properties": {
        "analysis": {"type": "string", "description": "공고 분석 (핵심 역량, 맞는 점, 보완할 점, 예상 질문)"},
        "cover": {"type": "string", "description": "자기소개서 초안"},
        "career": {"type": "string", "description": "경력기술서 초안"},
    },
    "required": ["analysis", "cover", "career"],
    "additionalProperties": False,
}


def load_json(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def find_job(job_id: str) -> dict | None:
    seen = load_json(ROOT / "data/seen_jobs.json", {})
    if job_id in seen:
        return seen[job_id]
    for card in load_json(ROOT / "docs/jobs.json", {}).get("jobs", []):
        if card.get("id") == job_id:
            return {"id": job_id, "title": card.get("공고명"), "company": card.get("회사"), "location": card.get("근무지"),
                    "salary": card.get("연봉"), "deadline": card.get("deadline"), "url": card.get("링크"),
                    "experience": card.get("자격요건"), "comment": card.get("한줄평")}
    return None


def card_of(job: dict) -> dict:
    return {"공고명": job.get("title"), "회사": job.get("company"), "근무지": job.get("location"), "연봉": job.get("salary"),
            "마감일": job.get("deadline") or job.get("deadline_text") or "상시", "deadline": job.get("deadline"),
            "링크": job.get("url"), "자격요건": " · ".join(filter(None, [job.get("experience"), job.get("education"), job.get("job_type")])),
            "판단": job.get("result"), "한줄평": job.get("comment"), "source": job.get("source")}


def encrypt(payload: dict, pin: str) -> dict:
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

    salt, iv = secrets.token_bytes(16), secrets.token_bytes(12)
    key = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt, iterations=PBKDF2_ITER).derive(pin.encode())
    ct = AESGCM(key).encrypt(iv, json.dumps(payload, ensure_ascii=False).encode(), None)
    b = lambda x: base64.b64encode(x).decode()
    return {"alg": "PBKDF2-SHA256/AES-256-GCM", "iter": PBKDF2_ITER, "salt": b(salt), "iv": b(iv), "ct": b(ct)}


def write_index(index: dict) -> None:
    (ROOT / "docs/drafts.json").write_text(json.dumps(index, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    (ROOT / "docs/drafts.js").write_text("window.DRAFTS_INDEX = " + json.dumps(index, ensure_ascii=False) + ";\n", encoding="utf-8")


def generate(job: dict, career: str) -> tuple[dict, str]:
    import anthropic

    client = anthropic.Anthropic()
    posting = "\n".join(f"- {k}: {v}" for k, v in {
        "공고명": job.get("title"), "회사": job.get("company"), "근무지": job.get("location"),
        "연봉": job.get("salary"), "경력": job.get("experience"), "학력": job.get("education"),
        "고용 형태": job.get("job_type"), "직무 키워드": job.get("keywords"), "마감일": job.get("deadline") or job.get("deadline_text"),
        "링크": job.get("url"),
    }.items() if v)
    career_block = career.strip() or "(아직 경력 정보가 없습니다. 지원자 사실이 필요한 곳은 모두 [확인 필요: …]로 남기고, 공고 분석과 글의 뼈대 위주로 써 주세요.)"
    user = f"<채용공고>\n{posting}\n</채용공고>\n\n<지원자_경력정보>\n{career_block}\n</지원자_경력정보>\n\n위 공고에 맞춘 공고 분석, 자기소개서, 경력기술서를 써 주세요."

    with client.beta.messages.stream(
        model=MODEL,
        max_tokens=32000,
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        system=SYSTEM,
        output_config={"effort": "high", "format": {"type": "json_schema", "schema": SCHEMA}},
        messages=[{"role": "user", "content": user}],
    ) as stream:
        msg = stream.get_final_message()

    if msg.stop_reason == "refusal":
        raise RuntimeError("Claude가 작성을 거절했어요")
    if msg.stop_reason == "max_tokens":
        raise RuntimeError("작성 도중 길이 제한에 걸렸어요")
    text = "".join(b.text for b in msg.content if getattr(b, "type", "") == "text")
    return json.loads(text), msg.model


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--job-id", required=True)
    args = ap.parse_args()
    job_id = args.job_id.strip()
    if not JOB_ID_RE.match(job_id):
        print(f"잘못된 공고 ID: {job_id!r}", file=sys.stderr)
        return 2

    now = datetime.now(KST).isoformat(timespec="seconds")
    index = load_json(ROOT / "docs/drafts.json", {"items": {}})
    job = find_job(job_id)
    if not job:
        print(f"공고를 찾지 못했어요: {job_id} (마감돼 기록에서 지워졌을 수 있어요)", file=sys.stderr)
        return 3

    item = index["items"].get(job_id, {})
    item.update({"job": card_of(job), "requested_at": item.get("requested_at", now), "updated": now})

    pin, key = os.environ.get("DASHBOARD_PIN", "").strip(), os.environ.get("ANTHROPIC_API_KEY", "").strip()
    missing = [n for n, v in (("ANTHROPIC_API_KEY", key), ("DASHBOARD_PIN", pin)) if not v]
    if missing:
        item.update(status="error", error=f"GitHub Secrets 미설정: {', '.join(missing)}")
        index["items"][job_id] = item
        write_index(index)
        print(item["error"], file=sys.stderr)
        return 4

    try:
        doc, model = generate(job, os.environ.get("CAREER_PROFILE", ""))
    except Exception as e:  # 실패도 대시보드에 남긴다
        item.update(status="error", error=f"{type(e).__name__}: {str(e)[:200]}")
        index["items"][job_id] = item
        write_index(index)
        print(item["error"], file=sys.stderr)
        return 5

    item.update(status="done", model=model, error=None, enc=encrypt(doc, pin),
                career_used=bool(os.environ.get("CAREER_PROFILE", "").strip()))
    index["items"][job_id] = item
    write_index(index)
    print(f"작성 완료: {job_id} ({model})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
