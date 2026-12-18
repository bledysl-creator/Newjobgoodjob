---
task_id: 20261210-manual-bg4pesqe
job_id: manual-bg4pesqe
status: approved
assigned: claude (Codex 미연결로 사용자 요청에 따라 대신 작성)
due: 2026-12-19
deadline: 2026-12-25
title: "정부 R&D 과제 기획·관리 담당자"
company: "(주)이몰디노"
url: https://freehire.me/jobs/jeongbu-r-amp-d-gwaje-gihoeg-gwanri-damdangja-ju-imoldino-bg4pesqe
---

# (주)이몰디노 · 정부 R&D 과제 기획·관리 담당자 지원서류 초안

## 공고 정보 (공개된 내용만)
- 근무지: 서울 강남구
- 경력·학력·고용 형태: 경력 1년 이상 · 학력 공고 확인 필요 · 정규직
- 연봉: 공고 확인 필요
- 직무 키워드: R&D 과제, 과제관리, IRIS·RCMS, 협약·정산
- 마감일: 2026-12-25
- 원문 링크: 재게시 사이트(freehire.me) 링크다. 원 공고(사람인·잡코리아 등) 상세 페이지를 찾아 확인한다. 검색 목록 페이지는 열지 않는다.

## 할 일 (Codex)
1. 공고 상세 페이지를 한 번 열어 담당 업무·자격요건·우대사항·자기소개서 문항(있으면 글자수 제한)을 확인한다. 못 열면 PR에 "열어 볼 수 없었음"을 적고, 직무명으로 추론한다("추정" 표시).
2. `CAREER_PROFILE`의 사실만으로 `tasks/README.md` "초안 형식"대로 공고 분석·자기소개서·경력기술서를 쓴다. 없는 사실은 `[확인 필요: …]`.
3. `python scripts/seal.py encrypt --in /tmp/20261210-manual-bg4pesqe.md --out tasks/out/20261210-manual-bg4pesqe.codex.enc.json` 후 원문을 지운다.
4. 이 파일의 `status`를 `codex-done`으로 바꾼다.
5. `codex/20261210-manual-bg4pesqe` 브랜치로 PR을 연다. PR 본문: 확인한 공고 항목, 열지 못한 페이지, `[확인 필요]` 개수, 공고 문항·글자수.

## 중점 (Claude 지시)
- 공고 키워드가 IRIS·RCMS, 협약·정산이다. 경력 자료에 있는 정부 R&D 과제 협약·집행·정산 경험과 사용 시스템을 자기소개서 직무 역량과 경력기술서 맨 앞에 둔다.
- 요구 경력(1년 이상)보다 경력이 많으므로, 실무 담당을 넘어 과제 기획·수주까지 맡을 수 있다는 점을 성과 숫자로 보인다 (경력 자료에 숫자가 없으면 `[확인 필요: …]`).
- 스타트업·중소기업이라면(추정) 총무·경영지원 겸무 경험도 한 문단 넣는다.

## 검토 기록 (Claude)
- 2026-12-18: Codex 환경 미설정으로 Claude가 초안 작성(사용자 승인). 경력 자료 대조, 공고 키워드(IRIS·RCMS, 협약·정산) 앞배치, 자기소개서 약 1,500자. `[확인 필요]` 6곳은 사용자에게 확인 요청.
- 승인본을 대시보드 AI맞춤 작성에 암호화 반영. 최종 파일은 사용자 본인 메일로 발송.
