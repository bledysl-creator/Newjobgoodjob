# AGENTS.md (Codex용)

이 저장소는 이직 공고를 찾아 대시보드 **New Changes!**에 정리하고, 관심공고의 자기소개서·경력기술서 초안을 쓰는 작업 공간이다.
Claude와 Codex가 함께 쓴다. **규칙 원본은 `CLAUDE.md`다. 작업을 시작하기 전에 `CLAUDE.md` 전체를 읽고 그대로 따른다.** 이 파일과 `CLAUDE.md`가 다르면 `CLAUDE.md`를 따른다.

## 꼭 지킬 것 (요약)

- 공고를 찾아 알리기만 한다. 지원, 이력서 제출, 회원가입, 로그인, 기업·헤드헌터 연락을 하지 않는다.
- robots.txt와 약관을 지킨다. 사람인·잡코리아 검색 목록 페이지는 열지 않고, 공고 상세 페이지만 한 건씩 확인한다 (`CLAUDE.md` 3번 "직접 수집").
- "공고에 없음"과 "확인 못 함"을 구분한다. 못 읽은 값으로 공고를 제외하지 않는다 (`CLAUDE.md` 5번).
- 판단(꼭 맞음/검토 필요/제외)은 `CLAUDE.md` 2·4번 기준과 `scripts/judge.py`를 따른다.
- 저장소는 공개다. 경력 자료, 이력서, 자기소개서 원문, PIN, API 키를 파일·PR·이슈·커밋 메시지에 쓰지 않는다. 경력 정보는 Codex 환경의 비밀값으로만 쓴다.

## 역할

Claude가 Codex의 상사다. Codex는 Claude가 `tasks/`에 남긴 작업 지시서대로 일하고, 결과물은 Claude가 검토·수정·최종 승인한다. Codex는 PR을 main에 합치지 않는다.

## "tasks 다음 작업 해줘"를 들으면 (지원서류 초안)

자세한 흐름·초안 형식·검토 기준은 `tasks/README.md`.

1. `tasks/*.md` 중 `status: todo`(없으면 `changes-requested`)이고 `deadline`이 가장 빠른 지시서 하나를 고른다. 없으면 "할 일 없음"이라고 답하고 끝낸다.
2. `codex/<작업ID>` 브랜치를 만든다. `changes-requested`면 기존 브랜치와 PR 댓글의 고칠 점을 이어서 본다.
3. 지시서의 "할 일"과 "중점"대로 초안을 저장소 밖(`/tmp/<작업ID>.md`)에 쓴다. 사실은 비밀값 `CAREER_PROFILE`에 있는 것만 쓰고, 없으면 `[확인 필요: …]`.
4. `python scripts/seal.py encrypt --in /tmp/<작업ID>.md --out tasks/out/<작업ID>.codex.enc.json` (비밀값 `DASHBOARD_PIN` 필요). 원문을 지운다.
5. 지시서 `status`를 `codex-done`으로 바꾸고, 암호화 파일과 지시서만 커밋해 PR을 연다. PR 제목: `[지원서류] <회사> · <공고명>`. 본문: 확인한 공고 항목, 열지 못한 페이지, `[확인 필요]` 개수, 공고 문항·글자수. 초안 문장·경력 사실은 인용하지 않는다.

## 작업 방식

1. main에 바로 올리지 않는다. 작업마다 `codex/<작업명>` 브랜치를 만들고 PR을 연다.
2. 새로 찾은 공고는 `data/raw/<YYYY-MM-DD>-codex.json`에 넣는다. 형식은 `data/raw/`의 기존 파일과 같다 (`id`, `source`, `title`, `company`, `location`, `salary`, `experience`, `exp_kind`, `exp_min`, `exp_max`, `education`, `job_type`, `keywords`, `deadline`, `url`). 모르는 값은 `"공고 확인 필요"`.
3. `data/seen_jobs.json`, `docs/jobs.json`, `docs/jobs.js`, `docs/drafts.*`는 직접 고치지 않는다. Claude가 PR을 검토한 뒤 `scripts/judge.py`로 반영하고 배포한다.
4. 초안을 썼다면 PR에 평문을 올리지 말고, `scripts/draft.py`의 `encrypt`로 암호화한 결과만 올리거나 Claude에게 반영을 맡긴다. 경력 자료에 없는 사실은 `[확인 필요: …]`로 남긴다.
5. PR 본문에는 무엇을 확인했는지(열어 본 공고 수, 제외 이유, 못 연 페이지)를 적는다.

## 분업 (기본값, 사용자가 바꿀 수 있음)

- Codex: 공고 후보 찾기와 상세 확인, 자기소개서·경력기술서 1차 초안 (Claude 지시서대로)
- Claude: 작업 지시, 판단 규칙, 대시보드, 초안 검토·수정·사실 확인, 최종 승인, 암호화 업로드, main 반영과 배포, 사용자에게 완료 보고와 메일 발송
