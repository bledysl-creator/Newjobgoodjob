---
task_id: 20261218-design-application-template
job_id: ""
status: todo
assigned: codex
due: 2026-12-21
deadline: 2026-12-21
title: "지원서류(.docx) 디자인 템플릿과 렌더러 만들기"
company: ""
url: ""
---

# 지원서류 디자인 템플릿 (Codex 작업)

사용자가 "지원서류 디자인이 별로"라고 했다. Claude가 쓰는 지원서류 원문(.md)을 보기 좋은 Word 파일로 바꾸는 **템플릿과 렌더러**를 만든다.
이 작업에는 경력 정보·PIN이 필요 없다. 저장소가 공개이므로 **실제 사람 정보는 넣지 않고 가짜 예시(placeholder)만** 쓴다.

## 만들 것

1. `scripts/render_application.py`
   - 사용법: `python scripts/render_application.py --in 원문.md --out 결과.docx [--photo 사진.png] [--title "회사 · 포지션"] [--profile 프로필.json]`
   - 입력 원문은 `scripts/seal.py`와 같은 세 제목으로 나뉜다: `## 공고 분석`, `## 자기소개서`, `## 경력기술서`. 그 안에서 `###` 소제목, `**굵게**`, `- 목록`, 빈 줄 문단을 쓴다.
   - 출력 순서: 표지 머리글 → 자기소개서 → 경력기술서 → 공고 분석(맨 뒤, "참고용 · 제출하지 않음" 표시).
   - `--profile`은 머리글에 넣을 이름·직함·현 직장·학력·희망연봉 같은 값을 담은 JSON. 키 이름은 자유롭게 정하되 `templates/application/profile.sample.json`에 예시를 둔다.
   - `--out`이 저장소 안이면 거부한다(`seal.py`의 `inside_repo` 재사용). 원문·결과는 저장소 밖에서만 다룬다.
   - 의존성은 `python-docx`, `Pillow`만.
2. `templates/application/sample.md` — 가짜 인물·가짜 회사로 쓴 예시 원문 (예: 이름 "홍길동", 회사 "예시테크"). 실제 회사·실제 사람 이름 금지.
3. `templates/application/profile.sample.json` — 가짜 머리글 값.
4. `templates/application/preview/` — sample로 만든 결과의 페이지 미리보기 PNG 2~3장(LibreOffice로 PDF → PNG). .docx 자체는 올려도 된다(가짜 정보만 있으므로).
5. `tasks/out/20261218-design-application-template.codex.md` — 디자인 설명, 미리보기 링크, 검토받고 싶은 점.

## 디자인 기준 (사용자가 직접 만든 커리어 포트폴리오 스타일을 따른다)

- 글꼴: **Pretendard** 전체 (Word에서 없을 때를 대비해 동아시아 글꼴 대체로 맑은 고딕 지정).
- 색 (포트폴리오에서 쓰는 네이비 계열):
  - 진한 네이비 `#091D36` — 표지 띠, 큰 제목 배경
  - 본문 글자 `#192330`, 보조 글자 `#657180`
  - 포인트 블루 `#2A5B91`, `#0F2D4F`, 강조 청록 `#24919C` (아주 조금만)
  - 연한 바탕 `#F6F9FC`, 구분선·표 테두리 `#D2DCE8`
- 구성 아이디어 (포트폴리오에서 가져온 것):
  - 1쪽 머리글: 왼쪽 사진(3:4, 테두리 얇게), 오른쪽 이름·지원 포지션·한 줄 헤드라인, 아래에 "핵심 숫자" 3~4칸 카드(예: 큰 숫자 + 작은 설명). 숫자 칸은 원문 경력기술서의 굵은 요약 줄이나 `--profile`의 값에서 가져온다.
  - 섹션 제목: 왼쪽에 `01`, `02` 같은 번호 + 영문 소제목(예: COVER LETTER / CAREER DETAILS) + 한글 제목, 아래 얇은 선.
  - 자기소개서 `###` 소제목은 네이비 굵은 글씨, 본문은 10~10.5pt, 줄 간격 1.4 이상, 문단 사이 여백.
  - 경력기술서 회사 블록: 회사명·직급·기간을 한 줄 머리 띠(연한 바탕)로, 그 아래 업무 축별 목록. 숫자(금액·건수·%)는 굵게.
  - 바닥글: "APPLICATION | <회사>" + 쪽 번호.
- A4, 여백 2cm 안팎. 표·도형은 Word에서 편집 가능해야 한다(이미지로 굽지 않는다).
- 빽빽하지 않게. 한 쪽에 글이 꽉 차면 여백·줄 간격을 늘린다.

## 하지 않을 것

- 실제 사용자 이름·연락처·경력·회사 지원 내용을 저장소에 쓰지 않는다. `tasks/out/*.md`, PR 본문, 커밋 메시지에도.
- `docs/` 대시보드 파일은 건드리지 않는다.

## 끝나면

`codex/20261218-design-application-template` 브랜치로 PR을 열고 이 지시서를 `status: codex-done`으로 바꾼다. Claude가 실제 원문으로 렌더해 보고 검토한다.
