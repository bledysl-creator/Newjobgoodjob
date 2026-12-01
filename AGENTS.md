# AGENTS.md (Codex용)

이 저장소는 이직 공고를 찾아 대시보드 **New Changes!**에 정리하고, 관심공고의 자기소개서·경력기술서 초안을 쓰는 작업 공간이다.
Claude와 Codex가 함께 쓴다. **규칙 원본은 `CLAUDE.md`다. 작업을 시작하기 전에 `CLAUDE.md` 전체를 읽고 그대로 따른다.** 이 파일과 `CLAUDE.md`가 다르면 `CLAUDE.md`를 따른다.

## 꼭 지킬 것 (요약)

- 공고를 찾아 알리기만 한다. 지원, 이력서 제출, 회원가입, 로그인, 기업·헤드헌터 연락을 하지 않는다.
- robots.txt와 약관을 지킨다. 사람인·잡코리아 검색 목록 페이지는 열지 않고, 공고 상세 페이지만 한 건씩 확인한다 (`CLAUDE.md` 3번 "직접 수집").
- "공고에 없음"과 "확인 못 함"을 구분한다. 못 읽은 값으로 공고를 제외하지 않는다 (`CLAUDE.md` 5번).
- 판단(꼭 맞음/검토 필요/제외)은 `CLAUDE.md` 2·4번 기준과 `scripts/judge.py`를 따른다.
- 저장소는 공개다. 경력 자료, 이력서, 자기소개서 원문, PIN, API 키를 파일·PR·이슈·커밋 메시지에 쓰지 않는다. 경력 정보는 Codex 환경의 비밀값으로만 쓴다.

## 작업 방식

1. main에 바로 올리지 않는다. 작업마다 `codex/<작업명>` 브랜치를 만들고 PR을 연다.
2. 새로 찾은 공고는 `data/raw/<YYYY-MM-DD>-codex.json`에 넣는다. 형식은 `data/raw/`의 기존 파일과 같다 (`id`, `source`, `title`, `company`, `location`, `salary`, `experience`, `exp_kind`, `exp_min`, `exp_max`, `education`, `job_type`, `keywords`, `deadline`, `url`). 모르는 값은 `"공고 확인 필요"`.
3. `data/seen_jobs.json`, `docs/jobs.json`, `docs/jobs.js`, `docs/drafts.*`는 직접 고치지 않는다. Claude가 PR을 검토한 뒤 `scripts/judge.py`로 반영하고 배포한다.
4. 초안을 썼다면 PR에 평문을 올리지 말고, `scripts/draft.py`의 `encrypt`로 암호화한 결과만 올리거나 Claude에게 반영을 맡긴다. 경력 자료에 없는 사실은 `[확인 필요: …]`로 남긴다.
5. PR 본문에는 무엇을 확인했는지(열어 본 공고 수, 제외 이유, 못 연 페이지)를 적는다.

## 분업 (기본값, 사용자가 바꿀 수 있음)

- Codex: 공고 후보 찾기와 상세 확인, 자기소개서·경력기술서 1차 초안
- Claude: 판단 규칙, 대시보드, 초안 검토·사실 확인, 암호화 업로드, main 반영과 배포
