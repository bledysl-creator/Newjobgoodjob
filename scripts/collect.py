#!/usr/bin/env python3
"""채용 공고 수집기.

수집처별 공식 API를 호출해 공고를 같은 형식으로 바꾼 뒤 data/raw/<날짜>.json 에 저장한다.
인증키는 환경변수(GitHub Secrets)에서만 읽고, 어떤 파일에도 쓰지 않는다.

사용법:
  python scripts/collect.py                 # 7시 정기 수집 (켜진 수집처 전체)
  python scripts/collect.py --retry         # 9시 재수집 (docs/jobs.json 에서 실패한 수집처만)
  python scripts/collect.py --only saramin  # 특정 수집처만
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
KST = ZoneInfo("Asia/Seoul")
UA = "Newjobgoodjob-collector/1.0 (personal job search; official APIs only)"
TIMEOUT = 30


def now_kst() -> datetime:
    return datetime.now(KST)


def load_json(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def http_get(url: str, params: dict, accept: str) -> bytes:
    full = url + ("&" if "?" in url else "?") + urllib.parse.urlencode(params, doseq=True)
    req = urllib.request.Request(full, headers={"User-Agent": UA, "Accept": accept})
    last_err = None
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
                return resp.read()
        except (urllib.error.URLError, TimeoutError) as e:
            last_err = e
            time.sleep(2 * (attempt + 1))
    # 키가 URL에 들어 있으므로 에러 메시지에 URL을 넣지 않는다.
    raise RuntimeError(f"접속 실패: {type(last_err).__name__}: {getattr(last_err, 'reason', last_err)}")


def parse_salary_min(text: str) -> int | None:
    """'3,000~3,500만원', '연봉 4000만원 이상' 등에서 하한(만원)을 뽑는다. 연봉이 아니면 None."""
    if not text:
        return None
    t = text.replace(",", "")
    if any(w in t for w in ("시급", "일급", "주급", "건별")):
        return None
    eok = re.search(r"(\d+(?:\.\d+)?)\s*억", t)
    if eok:
        return int(float(eok.group(1)) * 10000)
    nums = [int(n) for n in re.findall(r"(?<!\d)(\d{3,5})(?!\d)", t)] if "만" in t else []
    if nums:
        val = min(nums)
        if "월" in t and val < 1500:  # 월급이면 연봉으로 환산
            val *= 12
        return val
    won = [int(n) for n in re.findall(r"(\d{7,10})", t)]
    if won:
        val = min(won) // 10000
        if "월" in t and val < 1500:
            val *= 12
        return val
    return None


def parse_experience(text: str) -> tuple[str, int | None, int | None]:
    """경력 문구를 (종류, 최소년수, 최대년수)로. 종류: new|career|any|both"""
    t = (text or "").replace(" ", "")
    if not t or "무관" in t or "관계없음" in t:
        return "any", None, None
    rng = re.search(r"(\d+)\s*[~∼-]\s*(\d+)\s*년", t)
    lo = re.search(r"(\d+)\s*년\s*이상", t)
    mins = re.search(r"\((\d+)\s*년", t) or re.search(r"(\d+)\s*년", t)
    if "신입" in t and "경력" in t:
        kind = "both"
    elif "신입" in t:
        kind = "new"
    else:
        kind = "career"
    if rng:
        return kind, int(rng.group(1)), int(rng.group(2))
    if lo:
        return kind, int(lo.group(1)), None
    if mins and kind != "new":
        return kind, int(mins.group(1)), None
    return kind, None, None


def norm_date(value) -> str | None:
    """여러 날짜 표기를 YYYY-MM-DD로. 실패하면 None."""
    if value in (None, ""):
        return None
    if isinstance(value, (int, float)) or (isinstance(value, str) and value.isdigit() and len(value) >= 9):
        ts = int(value)
        if ts > 10**11:
            ts //= 1000
        return datetime.fromtimestamp(ts, KST).strftime("%Y-%m-%d")
    s = str(value)
    m = re.search(r"(20\d{2})[-./]?(\d{2})[-./]?(\d{2})", s)
    if m:
        return f"{m.group(1)}-{m.group(2)}-{m.group(3)}"
    m = re.search(r"\b(\d{2})-(\d{2})-(\d{2})\b", s)  # 고용24: 25-01-31
    if m:
        return f"20{m.group(1)}-{m.group(2)}-{m.group(3)}"
    return None


# ---------------------------------------------------------------- 사람인
SARAMIN_URL = "https://oapi.saramin.co.kr/job-search"
SARAMIN_ERRORS = {
    "1": "access-key 미입력", "2": "유효하지 않은 access-key", "3": "잘못된 요청 파라미터",
    "4": "일일 최대 요청 횟수 초과", "99": "사람인 서버 오류",
}


def collect_saramin(key: str, keywords: list[str], first_run: bool) -> list[dict]:
    since = now_kst() - timedelta(days=14 if first_run else 3)
    queries = keywords or [""]
    jobs: dict[str, dict] = {}
    for kw in queries:
        for page in range(0, 5):  # 키워드당 최대 550건
            params = {
                "access-key": key, "count": 110, "start": page, "sort": "pd",
                "published_min": int(since.timestamp()),
                "fields": "posting-date,expiration-date",
            }
            if kw:
                params["keywords"] = kw
            data = json.loads(http_get(SARAMIN_URL, params, "application/json"))
            if "code" in data and "jobs" not in data:
                code = str(data.get("code"))
                raise RuntimeError(f"사람인 API 오류 {code}: {SARAMIN_ERRORS.get(code, data.get('message', ''))}")
            block = data.get("jobs", {})
            items = block.get("job", []) or []
            for j in items:
                if str(j.get("active", "1")) != "1":
                    continue
                pos = j.get("position", {}) or {}
                exp = pos.get("experience-level", {}) or {}
                close = (j.get("close-type", {}) or {}).get("name", "")
                deadline = norm_date(j.get("expiration-timestamp"))
                if (j.get("close-type", {}) or {}).get("code") in ("2", "3", "4", 2, 3, 4):
                    deadline = None  # 채용시 마감 / 상시 / 수시
                kind, mn, mx = parse_experience(exp.get("name", ""))
                if exp.get("min") not in (None, "", 0, "0"):
                    mn = int(exp["min"])
                if exp.get("max") not in (None, "", 0, "0"):
                    mx = int(exp["max"])
                salary = (j.get("salary", {}) or {}).get("name", "")
                sid = str(j.get("id"))
                jobs[sid] = {
                    "id": f"saramin-{sid}",
                    "source": "saramin",
                    "title": pos.get("title", "").strip(),
                    "company": ((j.get("company", {}) or {}).get("detail", {}) or {}).get("name", "").strip(),
                    "location": (pos.get("location", {}) or {}).get("name", "").replace("&gt;", ">"),
                    "salary": salary,
                    "salary_min": parse_salary_min(salary),
                    "experience": exp.get("name", ""),
                    "exp_kind": kind, "exp_min": mn, "exp_max": mx,
                    "education": (pos.get("required-education-level", {}) or {}).get("name", ""),
                    "job_type": (pos.get("job-type", {}) or {}).get("name", ""),
                    "keywords": " ".join(filter(None, [
                        j.get("keyword", ""),
                        (pos.get("job-code", {}) or {}).get("name", ""),
                        (pos.get("industry", {}) or {}).get("name", ""),
                    ])),
                    "posted": norm_date(j.get("posting-timestamp")),
                    "deadline": deadline,
                    "deadline_text": close or "",
                    "url": j.get("url", ""),
                }
            total = int(block.get("total", 0) or 0)
            if (page + 1) * 110 >= total or not items:
                break
            time.sleep(0.5)
    return list(jobs.values())


# ---------------------------------------------------------------- 고용24
# 고용24 OPEN-API 채용정보 목록. 주소·필드명은 고용24 개발명세서 기준으로 확인한다.
# 명세가 바뀌면 GitHub Secrets 에 WORK24_API_URL 을 넣어 덮어쓸 수 있다.
WORK24_URL = "https://www.work24.go.kr/cm/openApi/call/wk/callOpenApiSvcInfo210L01.do"


def _xt(el, *names) -> str:
    for n in names:
        v = el.findtext(n)
        if v:
            return v.strip()
    return ""


def collect_work24(key: str, keywords: list[str], first_run: bool) -> list[dict]:
    url = os.environ.get("WORK24_API_URL") or WORK24_URL
    queries = keywords or [""]
    jobs: dict[str, dict] = {}
    for kw in queries:
        for page in range(1, 4):
            params = {"authKey": key, "callTp": "L", "returnType": "XML", "startPage": page, "display": 100}
            if kw:
                params["keyword"] = kw
            raw = http_get(url, params, "application/xml")
            try:
                root = ET.fromstring(raw)
            except ET.ParseError:
                raise RuntimeError("고용24 응답이 XML이 아님 (인증키 또는 주소 확인)")
            err = root.findtext(".//messageCd") or root.findtext(".//error")
            if err and not root.findall(".//wanted"):
                raise RuntimeError(f"고용24 API 오류: {err} {root.findtext('.//message') or ''}".strip())
            items = root.findall(".//wanted")
            for w in items:
                wid = _xt(w, "wantedAuthNo")
                close = _xt(w, "closeDt")
                salary = " ".join(filter(None, [_xt(w, "salTpNm"), _xt(w, "sal")]))
                career = _xt(w, "career")
                kind, mn, mx = parse_experience(career)
                rec = {
                    "id": f"work24-{wid}" if wid else "",
                    "source": "work24",
                    "title": _xt(w, "title"),
                    "company": _xt(w, "company"),
                    "location": _xt(w, "region", "basicAddr"),
                    "salary": salary,
                    "salary_min": parse_salary_min(salary),
                    "experience": career,
                    "exp_kind": kind, "exp_min": mn, "exp_max": mx,
                    "education": _xt(w, "minEdubg"),
                    "job_type": _xt(w, "empTpNm", "holidayTpNm"),
                    "keywords": _xt(w, "jobsCd", "jobsNm"),
                    "posted": norm_date(_xt(w, "regDt")),
                    "deadline": None if ("채용시" in close or "상시" in close) and not norm_date(close) else norm_date(close),
                    "deadline_text": close,
                    "url": _xt(w, "wantedInfoUrl", "wantedMobileInfoUrl"),
                }
                jobs[rec["id"] or rec["company"] + rec["title"]] = rec
            total = int(root.findtext(".//total") or 0)
            if page * 100 >= total or not items:
                break
            time.sleep(0.5)
    return list(jobs.values())


# ---------------------------------------------------------------- 잡코리아
def collect_jobkorea(call_url: str, keywords: list[str], first_run: bool) -> list[dict]:
    # 잡코리아 API는 승인 후 IP 등록과 함께 고유 호출 링크·가이드를 준다.
    # 응답 형식을 받기 전에는 어댑터를 만들 수 없으므로 실패로 기록한다.
    raise RuntimeError("어댑터 미완성: 승인 후 받은 호출 가이드에 맞춰 collect_jobkorea 를 작성해야 함")


COLLECTORS = {
    "saramin": collect_saramin,
    "work24": collect_work24,
    "jobkorea": collect_jobkorea,
}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--retry", action="store_true", help="7시 실행에서 실패한 수집처만 다시 수집")
    ap.add_argument("--only", nargs="*", help="이 수집처만 수집 (id)")
    args = ap.parse_args()

    profile = load_json(ROOT / "config/profile.json", {})
    sources_cfg = load_json(ROOT / "config/sources.json", {"auto": []})
    keywords = [k for k in profile.get("keywords", []) if k and "입력" not in k]
    today = now_kst().strftime("%Y-%m-%d")
    first_run = not load_json(ROOT / "data/seen_jobs.json", {})  # 기록이 비어 있으면 14일치

    targets = [s for s in sources_cfg.get("auto", []) if s.get("enabled", True)]
    mode = "daily"
    if args.retry:
        dash = load_json(ROOT / "docs/jobs.json", {})
        if dash.get("updated") != today:
            print("오늘 7시 실행 기록이 없어 정기 수집 전체를 진행합니다.")
        else:
            failed = {s["id"] for s in dash.get("sources", []) if s.get("status") == "fail"}
            targets = [s for s in targets if s["id"] in failed]
            mode = "retry"
            if not targets:
                print("재수집할 곳 없음")
                out = ROOT / f"data/raw/{today}-retry.json"
                out.write_text(json.dumps({"date": today, "mode": "retry", "sources": [], "jobs": []},
                                          ensure_ascii=False, indent=1), encoding="utf-8")
                return 0
    if args.only:
        targets = [s for s in targets if s["id"] in args.only]

    result = {"date": today, "mode": mode, "collected_at": now_kst().isoformat(timespec="seconds"),
              "sources": [], "jobs": []}
    for s in targets:
        sid, name = s["id"], s["name"]
        key = os.environ.get(s.get("secret", ""), "").strip()
        if not key:
            result["sources"].append({"id": sid, "name": name, "status": "off", "count": 0,
                                      "note": f"키 미설정 ({s.get('secret')})"})
            print(f"[{name}] 키 미설정 - 건너뜀")
            continue
        try:
            jobs = COLLECTORS[sid](key, keywords, first_run)
            result["jobs"].extend(jobs)
            result["sources"].append({"id": sid, "name": name, "status": "ok", "count": len(jobs), "note": ""})
            print(f"[{name}] {len(jobs)}건")
        except Exception as e:  # 수집처 하나가 실패해도 나머지는 계속
            msg = str(e).replace(key, "***")
            result["sources"].append({"id": sid, "name": name, "status": "fail", "count": 0, "note": msg[:200]})
            print(f"[{name}] 실패: {msg}", file=sys.stderr)

    suffix = "-retry" if mode == "retry" else ""
    out = ROOT / f"data/raw/{today}{suffix}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"저장: {out.relative_to(ROOT)} ({len(result['jobs'])}건)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
