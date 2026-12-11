#!/usr/bin/env python3
"""수집한 공고를 판단하고(꼭 맞음/검토 필요/제외), 중복을 걸러 대시보드 데이터를 만든다.

입력: data/raw/<오늘>.json (재수집이면 data/raw/<오늘>-retry.json), config/profile.json
출력: data/seen_jobs.json, docs/jobs.json, docs/jobs.js, data/run_log.md

사용법:
  python scripts/judge.py            # 7시 실행
  python scripts/judge.py --retry    # 9시 재수집 결과 반영
  python scripts/judge.py --rejudge  # profile.json 을 바꾼 뒤 기록된 공고 전체 재판단
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
KST = ZoneInfo("Asia/Seoul")
FIT, REVIEW, OUT = "꼭 맞음", "검토 필요", "제외"
UNKNOWN = "공고 확인 필요"


def load_json(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def norm_key(company: str, title: str) -> str:
    company = re.sub(r"\(주\)|㈜|주식회사|\(유\)|유한회사", "", company or "")
    return re.sub(r"[\W_]+", "", (company + title).lower())


def days_until(deadline: str | None, today: str) -> int | None:
    if not deadline:
        return None
    return (datetime.strptime(deadline, "%Y-%m-%d") - datetime.strptime(today, "%Y-%m-%d")).days


PROVINCES = {"서울특별시": "서울", "부산광역시": "부산", "대구광역시": "대구", "인천광역시": "인천", "광주광역시": "광주",
             "대전광역시": "대전", "울산광역시": "울산", "세종특별자치시": "세종", "경기도": "경기", "강원특별자치도": "강원",
             "강원도": "강원", "충청북도": "충북", "충청남도": "충남", "전북특별자치도": "전북", "전라북도": "전북",
             "전라남도": "전남", "경상북도": "경북", "경상남도": "경남", "제주특별자치도": "제주", "전체": ""}


def region_tokens(text: str) -> list[str]:
    """'경기 > 성남시 분당구', '경기도 성남시' 를 ['경기', '성남시', '분당구'] 처럼 나눈다."""
    out = []
    for tok in re.split(r"[\s>,/·]+", text or ""):
        tok = PROVINCES.get(tok, tok)
        if tok:
            out.append(tok)
    return out


def region_hits(text: str, regions: list[str]) -> list[str]:
    """희망 지역 중 text 안에 모든 토큰이 들어 있는 것."""
    toks = region_tokens(text)
    return [r for r in regions if r != "재택" and region_tokens(r) and all(t in toks for t in region_tokens(r))]


def clean_list(values) -> list[str]:
    return [v.strip() for v in (values or []) if isinstance(v, str) and v.strip() and "입력" not in v]


def judge(job: dict, profile: dict, today: str) -> tuple[str, str]:
    """CLAUDE.md 4번 판단 기준. (결과, 한 줄 평)"""
    text = f"{job.get('title', '')} {job.get('keywords', '')}"
    company = job.get("company", "")
    location = job.get("location", "")
    left = days_until(job.get("deadline"), today)

    if left is not None and left < 0:
        return OUT, "제외: 마감 지남"

    for c in clean_list(profile.get("exclude_companies")):
        if c and c.replace(" ", "") in company.replace(" ", ""):
            return OUT, f"제외: 제외 회사 '{c}'"
    for k in clean_list(profile.get("exclude_keywords")):
        if re.sub(r"\s+", "", k.lower()) in re.sub(r"\s+", "", text.lower()):
            return OUT, f"제외: 제외 키워드 '{k}'"

    if not profile.get("설정완료"):
        return REVIEW, "검토 필요: 내 조건(config/profile.json)이 아직 입력되지 않음"

    reasons_ok: list[str] = []
    reasons_review: list[str] = []

    # 지역: 괄호 밖 기본 근무지만 본다. 괄호 안에만 희망 지역이 있으면(조건부·선택 근무지) 검토 필요.
    regions = clean_list(profile.get("regions"))
    if regions:
        remote = any(w in (location + text) for w in ("재택", "원격", "리모트", "Remote", "remote"))
        primary = re.sub(r"\([^)]*\)", " ", location).strip()
        optional = " ".join(re.findall(r"\(([^)]*)\)", location))
        loc_hit = region_hits(primary, regions)
        opt_hit = region_hits(optional, regions)
        if loc_hit:
            reasons_ok.append(primary.split(",")[0].strip() or loc_hit[0])
        elif remote and "재택" in regions:
            reasons_ok.append("재택 가능")
        elif opt_hit:
            reasons_review.append(f"기본 근무지 {primary or UNKNOWN} (희망 지역은 조건부·선택 근무지)")
        elif not location.strip():
            reasons_review.append("근무지 표기 없음")
        elif "전국" in location:
            reasons_review.append("근무지 '전국' 표기")
        else:
            return OUT, f"제외: 근무지 {location} (희망 지역 아님)"

    # 경력
    years = profile.get("experience_years")
    kind, mn, mx = job.get("exp_kind"), job.get("exp_min"), job.get("exp_max")
    if isinstance(years, (int, float)):
        if kind == "new" and years >= 3:
            return OUT, "제외: 신입 전용"
        if kind == "new" and years > 0:
            reasons_review.append("신입 대상 공고")
        elif mn is not None and mn > years:
            if mn - years >= 2:
                return OUT, f"제외: 경력 {mn}년 이상 요구"
            reasons_review.append(f"경력 요건 {mn - years:g}년 부족")
        elif mx is not None and years > mx:
            if years - mx > 2:
                reasons_review.append(f"경력 상한 초과({mx}년)")
            else:
                reasons_ok.append(job.get("experience") or "경력 범위")
        else:
            reasons_ok.append(job.get("experience") or "경력 무관")

    # 고용 형태: '정규직 전환(가능)'은 정규직이 아니라 전환 조건으로 본다.
    wanted_types = clean_list(profile.get("job_types"))
    jt = job.get("job_type", "") or ""
    if wanted_types:
        conversion = re.search(r"정규직\s*전환", jt)
        jt_types = re.sub(r"정규직\s*전환\s*(가능|검토|예정|형)?", " ", jt)
        if not jt.strip() or UNKNOWN in jt:
            reasons_review.append("고용형태 공고 확인 필요")
        elif any(t in jt_types for t in wanted_types):
            pass
        elif conversion:
            reasons_review.append(f"{jt.strip()}로 시작")
        else:
            return OUT, f"제외: 고용 형태 {jt}"

    # 연봉
    min_sal = profile.get("min_salary_manwon")
    sal = job.get("salary_min")
    if isinstance(min_sal, (int, float)) and isinstance(sal, (int, float)) and sal < min_sal:
        reasons_review.append(f"연봉 하한 낮음 {sal}만원")

    # 직무 키워드
    keywords = clean_list(profile.get("keywords"))
    flat = re.sub(r"\s+", "", text.lower())
    kw_hit = [k for k in keywords if re.sub(r"\s+", "", k.lower()) in flat]
    if keywords and not kw_hit:
        reasons_review.append("제목·직무 분류에 희망 키워드 없음")
    elif kw_hit:
        reasons_ok.insert(0, f"키워드 '{kw_hit[0]}'")

    if reasons_review:
        return REVIEW, "검토 필요: " + ", ".join(reasons_review)
    comment = "꼭 맞음: " + ", ".join(reasons_ok) if reasons_ok else "꼭 맞음"
    if left is not None and left < 3:
        comment += " (마감 임박)"
    return FIT, comment


def qualification(job: dict) -> str:
    parts = [job.get("experience"), job.get("education"), job.get("job_type")]
    parts = [p for p in parts if p]
    return " · ".join(parts) if parts else UNKNOWN


def origin_url(rec: dict) -> str:
    """원문 공고 주소. origin_url 이 있으면 그것, freehire 재게시본이면 freehire의 원문 이동 주소(누르면 사람인·잡코리아 원문으로 넘어감)."""
    if rec.get("origin_url"):
        return rec["origin_url"]
    url = rec.get("url") or ""
    m = re.match(r"https://freehire\.me/jobs/([^/?#]+)", url)
    if m:
        return f"https://freehire.me/api/v1/go/{m.group(1)}?src=web"
    return url


def to_card(rec: dict, today: str) -> dict:
    deadline = rec.get("deadline")
    return {
        "id": rec["id"],
        "source": rec.get("source"),
        "공고명": rec.get("title") or UNKNOWN,
        "회사": rec.get("company") or UNKNOWN,
        "근무지": rec.get("location") or UNKNOWN,
        "연봉": rec.get("salary") or UNKNOWN,
        "마감일": deadline or (rec.get("deadline_text") or "상시"),
        "deadline": deadline,
        "d_day": days_until(deadline, today),
        "자격요건": qualification(rec),
        "링크": rec.get("url") or "",
        "원문": origin_url(rec),
        "원문출처": rec.get("origin") or "",
        "판단": rec["result"],
        "한줄평": rec["comment"],
        "first_seen": rec.get("first_seen"),
        "new": rec.get("first_seen") == today,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--retry", action="store_true")
    ap.add_argument("--rejudge", action="store_true")
    ap.add_argument("--date", help="처리할 날짜 (기본: 오늘, KST)")
    args = ap.parse_args()

    today = args.date or datetime.now(KST).strftime("%Y-%m-%d")
    profile = load_json(ROOT / "config/profile.json", {})
    sources_cfg = load_json(ROOT / "config/sources.json", {})
    seen: dict = load_json(ROOT / "data/seen_jobs.json", {})
    dash_prev = load_json(ROOT / "docs/jobs.json", {})
    by_key = {norm_key(r.get("company", ""), r.get("title", "")): k for k, r in seen.items()}

    raw_path = ROOT / f"data/raw/{today}{'-retry' if args.retry else ''}.json"
    if args.retry and not raw_path.exists():
        # 7시 실행이 없어 collect.py --retry 가 정기 수집 전체를 진행한 경우
        args.retry = False
        raw_path = ROOT / f"data/raw/{today}.json"
    raw = load_json(raw_path, None)
    if raw is None and not args.rejudge:
        print(f"원자료 없음: {raw_path.relative_to(ROOT)}", file=sys.stderr)
        raw = {"mode": "missing", "sources": [], "jobs": []}
    raw = raw or {"mode": "rejudge", "sources": [], "jobs": []}

    # 직접 수집(CLAUDE.md 3번) 원자료는 <날짜>-manual.json 에 따로 둔다.
    # 07:00 자동 수집이 <날짜>.json 을 덮어써도 직접 수집 결과가 지워지지 않게 하기 위함.
    manual_raw = load_json(ROOT / f"data/raw/{today}-manual.json", None)
    if manual_raw and not args.retry and not args.rejudge:
        raw = {**raw, "jobs": raw.get("jobs", []) + manual_raw.get("jobs", []),
               "sources": [s for s in raw.get("sources", []) if s.get("id") != "manual"]
               + [s for s in manual_raw.get("sources", []) if s.get("id") == "manual"]}

    counts = {FIT: 0, REVIEW: 0, OUT: 0}
    checked = 0

    if args.rejudge:
        for rec in seen.values():
            rec["result"], rec["comment"] = judge(rec, profile, today)
            counts[rec["result"]] += 1
        checked = len(seen)
        print(f"기록된 공고 {len(seen)}건 재판단")

    for job in raw.get("jobs", []):
        if not args.rejudge:
            checked += 1
        if not job.get("id"):
            job["id"] = f"{job.get('source', 'etc')}-{norm_key(job.get('company', ''), job.get('title', ''))[:60]}"
        key = norm_key(job.get("company", ""), job.get("title", ""))
        existing_id = job["id"] if job["id"] in seen else by_key.get(key)
        if existing_id:
            rec = seen[existing_id]
            if job.get("deadline") and rec.get("deadline") and job["deadline"] != rec["deadline"]:
                old = rec["deadline"]
                rec["deadline"] = job["deadline"]
                rec["comment"] = f"마감 변경: {old} → {job['deadline']} / " + re.sub(r"^마감 변경: [^/]*/ ", "", rec["comment"])
            continue
        if job.get("deadline") and days_until(job["deadline"], today) < 0:
            continue
        result, comment = judge(job, profile, today)
        counts[result] += 1
        seen[job["id"]] = {**job, "result": result, "comment": comment, "first_seen": today}
        by_key[key] = job["id"]

    # 오래된 기록 정리 (마감 90일 경과, 상시 공고는 처음 본 지 120일 경과)
    cutoff = (datetime.strptime(today, "%Y-%m-%d") - timedelta(days=90)).strftime("%Y-%m-%d")
    cutoff_open = (datetime.strptime(today, "%Y-%m-%d") - timedelta(days=120)).strftime("%Y-%m-%d")
    seen = {k: r for k, r in seen.items()
            if (r.get("deadline") or "9999") >= cutoff and (r.get("deadline") or r.get("first_seen", today) >= cutoff_open)}

    # 수집처 상태
    manual = [{"id": m["id"], "name": m["name"], "status": "manual", "count": 0,
               "note": m.get("note", ""), "url": m.get("url")} for m in sources_cfg.get("manual", [])]
    if args.retry and raw.get("mode") == "retry":
        sources = [dict(s) for s in dash_prev.get("sources", [])]
        retried = {s["id"]: s for s in raw.get("sources", [])}
        for s in sources:
            r = retried.get(s["id"])
            if not r:
                continue
            if r["status"] == "ok":
                s.update(status="ok", count=r["count"], note="9시 재수집 성공")
            else:
                s.update(status="fail", note=f"9시 재수집도 실패: {r.get('note', '')}")
    elif args.rejudge and not raw.get("sources"):
        sources = dash_prev.get("sources", []) or manual
    else:
        sources = raw.get("sources", []) + manual

    # 대시보드 데이터: 꼭 맞음 + 검토 필요, 마감 안 지난 것, 상시는 처음 본 지 30일까지
    open_cut = (datetime.strptime(today, "%Y-%m-%d") - timedelta(days=30)).strftime("%Y-%m-%d")
    cards = []
    for rec in seen.values():
        if rec["result"] == OUT:
            continue
        if rec.get("deadline"):
            if rec["deadline"] < today:
                continue
        elif rec.get("first_seen", today) < open_cut:
            continue
        cards.append(to_card(rec, today))
    order = {FIT: 0, REVIEW: 1}
    cards.sort(key=lambda c: (order[c["판단"]], c["d_day"] if c["d_day"] is not None else 999))

    # 실행 기록
    log_path = ROOT / "data/run_log.md"
    if not log_path.exists():
        log_path.write_text("# 실행 기록\n\n날짜 | 확인한 공고 수 | 꼭 맞음 | 검토 필요 | 제외 | 실패한 수집처\n---|---|---|---|---|---\n",
                            encoding="utf-8")
    failed = [s["name"] for s in sources if s.get("status") == "fail"]
    label = f"{today} 9시 재수집" if args.retry else (f"{today} 재판단" if args.rejudge else today)
    if args.retry and raw.get("mode") == "retry" and not raw.get("sources"):
        line = f"{label} | 재수집할 곳 없음 | - | - | - | -\n"
    else:
        line = (f"{label} | {checked} | 꼭 맞음 {counts[FIT]} | 검토 필요 {counts[REVIEW]} | 제외 {counts[OUT]} | "
                f"{', '.join(failed) if failed else '없음'}\n")
    with log_path.open("a", encoding="utf-8") as f:
        f.write(line)
    runs = [l.strip() for l in log_path.read_text(encoding="utf-8").splitlines() if re.match(r"^\d{4}-\d{2}-\d{2}", l)]

    dashboard = {
        "updated": today if not (args.rejudge and not raw.get("jobs")) else dash_prev.get("updated", today),
        "generated_at": datetime.now(KST).isoformat(timespec="seconds"),
        "profile_ready": bool(profile.get("설정완료")),
        "summary": {"fit": sum(c["판단"] == FIT for c in cards),
                    "review": sum(c["판단"] == REVIEW for c in cards),
                    "new_today": sum(c["new"] for c in cards),
                    "closing_soon": sum(1 for c in cards if c["d_day"] is not None and c["d_day"] <= 3),
                    "closing_week": sum(1 for c in cards if c["d_day"] is not None and c["d_day"] <= 7),
                    "checked_today": checked,
                    "excluded_today": counts[OUT],
                    "seen_total": len(seen)},
        "sources": sources,
        "runs": runs[-14:][::-1],
        "jobs": cards,
    }
    write_json(ROOT / "data/seen_jobs.json", seen)
    write_json(ROOT / "docs/jobs.json", dashboard)
    (ROOT / "docs/jobs.js").write_text(
        "window.JOBS_DATA = " + json.dumps(dashboard, ensure_ascii=False) + ";\n", encoding="utf-8")
    print(line.strip())
    return 0


if __name__ == "__main__":
    sys.exit(main())
