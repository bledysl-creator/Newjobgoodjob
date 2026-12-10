#!/usr/bin/env python3
"""지원서류 초안 암호화·복호화·대시보드 반영·메일용 파일 만들기.

Codex가 쓴 초안을 공개 저장소에 평문으로 올리지 않도록, 대시보드 PIN으로
암호화한 파일만 주고받는다 (scripts/draft.py 와 같은 방식: PBKDF2-SHA256 31만 회 + AES-256-GCM).

초안 원문(.md)은 아래 세 제목으로 나눈다. 제목 이름이 정확해야 한다.
    ## 공고 분석
    ## 자기소개서
    ## 경력기술서

필요한 환경변수: DASHBOARD_PIN (Codex 환경, Claude 환경 각각의 비밀값)

사용법:
  python scripts/seal.py encrypt  --in 초안.md --out tasks/out/<작업ID>.codex.enc.json   # Codex
  python scripts/seal.py decrypt  --in tasks/out/<작업ID>.codex.enc.json --out /tmp/검토.md  # Claude 검토
  python scripts/seal.py publish  --in /tmp/검토.md --task <작업ID>                       # Claude 승인 → docs/drafts.*
  python scripts/seal.py docx     --in /tmp/검토.md --out /tmp/<파일명>.docx               # 메일 첨부용

원문 .md, .docx 는 저장소 밖(/tmp 등)에만 두고, 쓰고 나면 지운다.
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import re
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from draft import KST, PBKDF2_ITER, ROOT, encrypt, load_json, write_index  # noqa: E402

SECTIONS = {"공고 분석": "analysis", "자기소개서": "cover", "경력기술서": "career"}
TITLES = {v: k for k, v in SECTIONS.items()}


def pin() -> str:
    p = os.environ.get("DASHBOARD_PIN", "").strip()
    if not p:
        sys.exit("DASHBOARD_PIN 환경변수가 없어요. 이 환경의 비밀값에 대시보드 PIN을 넣어 주세요.")
    return p


def inside_repo(path: Path) -> bool:
    try:
        path.resolve().relative_to(ROOT)
        return True
    except ValueError:
        return False


def md_to_doc(text: str) -> dict:
    doc, cur = {}, None
    for line in text.splitlines():
        m = re.match(r"^##\s+(.+?)\s*$", line)
        if m and m.group(1) in SECTIONS:
            cur = SECTIONS[m.group(1)]
            doc[cur] = []
            continue
        if cur:
            doc[cur].append(line)
    missing = [t for t, k in SECTIONS.items() if k not in doc]
    if missing:
        sys.exit(f"초안에 이 제목이 없어요: {', '.join('## ' + t for t in missing)}")
    return {k: "\n".join(v).strip() for k, v in doc.items()}


def doc_to_md(doc: dict) -> str:
    return "\n\n".join(f"## {TITLES[k]}\n\n{doc.get(k, '').strip()}" for k in ("analysis", "cover", "career")) + "\n"


def decrypt(enc: dict, p: str) -> dict:
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

    d = lambda s: base64.b64decode(s)
    key = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=d(enc["salt"]), iterations=enc.get("iter", PBKDF2_ITER)).derive(p.encode())
    try:
        return json.loads(AESGCM(key).decrypt(d(enc["iv"]), d(enc["ct"]), None))
    except Exception:
        sys.exit("복호화 실패: PIN이 다르거나 파일이 손상됐어요.")


def read_task(task_id: str) -> tuple[Path, str, dict]:
    path = ROOT / "tasks" / f"{task_id}.md"
    if not path.exists():
        sys.exit(f"작업 지시서가 없어요: {path}")
    text = path.read_text(encoding="utf-8")
    meta = {}
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    if m:
        for line in m.group(1).splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                meta[k.strip()] = v.strip().strip('"')
    return path, text, meta


def set_status(path: Path, text: str, status: str) -> None:
    path.write_text(re.sub(r"(?m)^status:.*$", f"status: {status}", text, count=1), encoding="utf-8")


def cmd_encrypt(a) -> None:
    src, out = Path(a.inp), Path(a.out)
    doc = md_to_doc(src.read_text(encoding="utf-8"))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(encrypt(doc, pin()), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"암호화 완료: {out}")
    if inside_repo(src):
        print(f"주의: 원문 {src} 이 저장소 안에 있어요. 커밋하지 말고 지우세요.", file=sys.stderr)


def cmd_decrypt(a) -> None:
    out = Path(a.out)
    if inside_repo(out):
        sys.exit("복호화한 원문은 저장소 밖(/tmp 등)에만 저장하세요.")
    enc = json.loads(Path(a.inp).read_text(encoding="utf-8"))
    enc = enc.get("enc", enc)
    out.write_text(doc_to_md(decrypt(enc, pin())), encoding="utf-8")
    print(f"복호화 완료: {out}")


def cmd_publish(a) -> None:
    path, text, meta = read_task(a.task)
    job_id = meta.get("job_id", "")
    doc = md_to_doc(Path(a.inp).read_text(encoding="utf-8"))
    now = datetime.now(KST).isoformat(timespec="seconds")

    from draft import card_of, find_job

    index = load_json(ROOT / "docs/drafts.json", {"items": {}})
    item = index["items"].get(job_id, {})
    job = find_job(job_id)
    card = card_of(job) if job else item.get("job") or {"공고명": meta.get("title"), "회사": meta.get("company"), "링크": meta.get("url")}
    item.update({"job": card, "requested_at": item.get("requested_at", now), "updated": now, "status": "done",
                 "model": "Codex 초안 + Claude 검토", "error": None, "enc": encrypt(doc, pin()),
                 "task": a.task, "approved_at": now})
    index["items"][job_id] = item
    write_index(index)
    set_status(path, text, "approved")
    print(f"대시보드 반영 완료: {job_id} (작업 {a.task} → approved)")


def cmd_docx(a) -> None:
    from docx import Document
    from docx.oxml.ns import qn
    from docx.shared import Pt

    out = Path(a.out)
    if inside_repo(out):
        sys.exit("메일용 파일은 저장소 밖(/tmp 등)에만 만드세요.")
    doc = md_to_doc(Path(a.inp).read_text(encoding="utf-8"))
    d = Document()
    st = d.styles["Normal"]
    st.font.name, st.font.size = "맑은 고딕", Pt(10.5)
    st.element.rPr.rFonts.set(qn("w:eastAsia"), "맑은 고딕")
    if a.title:
        d.add_heading(a.title, level=0)
    for i, k in enumerate(("cover", "career", "analysis")):
        if i:
            d.add_page_break()
        d.add_heading(TITLES[k], level=1)
        buf: list[str] = []

        def flush() -> None:
            if buf:
                d.add_paragraph("\n".join(buf).replace("**", ""))
                buf.clear()

        for line in doc[k].splitlines():
            s = line.strip()
            if not s:
                flush()
            elif s.startswith("### "):
                flush()
                d.add_heading(s[4:], level=2)
            elif s.startswith(("- ", "* ")):
                flush()
                d.add_paragraph(s[2:].replace("**", ""), style="List Bullet")
            else:
                buf.append(s)
        flush()
    d.save(out)
    print(f"메일용 파일 완료: {out}")


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("encrypt", "decrypt", "publish", "docx"):
        p = sub.add_parser(name)
        p.add_argument("--in", dest="inp", required=True)
        if name == "publish":
            p.add_argument("--task", required=True)
        else:
            p.add_argument("--out", required=True)
        if name == "docx":
            p.add_argument("--title", default="")
    a = ap.parse_args()
    {"encrypt": cmd_encrypt, "decrypt": cmd_decrypt, "publish": cmd_publish, "docx": cmd_docx}[a.cmd](a)


if __name__ == "__main__":
    main()
