---
task_id: YYYYMMDD-<공고ID>
job_id: <공고ID>
status: todo
assigned: codex
due: YYYY-MM-DD
deadline: YYYY-MM-DD
title: "<공고명>"
company: "<회사>"
url: <공고 링크>
---

# <회사> · <공고명> 지원서류 초안

## 공고 정보 (공개된 내용만)
- 근무지:
- 경력·학력·고용 형태:
- 연봉:
- 직무 키워드:
- 마감일:
- 원문 링크:

## 할 일 (Codex)
1. 공고 상세 페이지를 한 번 열어 담당 업무·자격요건·우대사항·자기소개서 문항(있으면 글자수 제한)을 확인한다. 못 열면 PR에 "열어 볼 수 없었음"을 적고, 직무명으로 추론한다("추정" 표시).
2. `CAREER_PROFILE`의 사실만으로 `tasks/README.md` "초안 형식"대로 공고 분석·자기소개서·경력기술서를 쓴다. 없는 사실은 `[확인 필요: …]`.
3. `python scripts/seal.py encrypt --in /tmp/<작업ID>.md --out tasks/out/<작업ID>.codex.enc.json` 후 원문을 지운다.
4. 이 파일의 `status`를 `codex-done`으로 바꾼다.
5. `codex/<작업ID>` 브랜치로 PR을 연다. PR 본문: 확인한 공고 항목, 열지 못한 페이지, `[확인 필요]` 개수, 공고 문항·글자수.

## 중점 (Claude 지시)
- 

## 검토 기록 (Claude)
- 
