# Newjobgoodjob · 이직 공고 자동수집 대시보드

매일 아침 7시(KST)에 채용 사이트 공식 API에서 공고를 모아, 내 조건에 맞는지 판단해 대시보드로 보여 줍니다.
규칙은 [`CLAUDE.md`](CLAUDE.md)에 있습니다. 지원·로그인·문의는 하지 않습니다.

```
GitHub Actions (07:00 KST)          (09:00 KST: 실패한 수집처만 재수집)
  └ scripts/collect.py  → data/raw/<날짜>.json
  └ scripts/judge.py    → data/seen_jobs.json (중복 기록)
                          docs/jobs.json · docs/jobs.js (대시보드 데이터)
                          data/run_log.md (실행 기록)
docs/index.html  ← 대시보드
```

## 화면 (New Changes!)

- 첫 화면 PIN NUMBER 잠금 → 좌측 메뉴: 통합 대시보드 · 맞춤 공고 · 마감 임박 · 관심공고 · AI맞춤 작성
- 좌측 하단 자동수집 현황: 초록불 = 수집 성공, 빨간불 = 실패 또는 API 키 없음 (원인 표시)
- ☆로 관심공고를 담고, "AI 맞춤 작성 요청"으로 자기소개서·경력기술서 초안을 받습니다.

> PIN 잠금은 화면을 가리는 가벼운 장치입니다. 공개 저장소라 `docs/jobs.json` 등 파일은 누구나 볼 수 있습니다.
> AI 작성본만 PIN으로 암호화해 저장합니다.

## AI 맞춤 작성 설정

Settings → Secrets and variables → Actions에 아래 3개를 넣습니다.

| Secret | 내용 |
|---|---|
| `ANTHROPIC_API_KEY` | Claude API 키 ([console.anthropic.com](https://console.anthropic.com/)) |
| `DASHBOARD_PIN` | 대시보드 PIN (작성본 암호화에 씀, 대시보드 PIN과 같아야 함) |
| `CAREER_PROFILE` | 내 경력 정보. `config/career_template.md` 양식대로 써서 Secret에만 넣고, 저장소 파일에는 쓰지 않습니다 |

## 처음 설정 (순서대로)

1. **내 조건 입력**: `config/profile.json`과 `CLAUDE.md` 2번 표를 채우고 `"설정완료": true`로 바꿉니다.
   채우기 전에는 모든 공고가 "검토 필요"로 분류됩니다.
2. **API 키 발급** (아래 표) → 저장소 **Settings → Secrets and variables → Actions → New repository secret**에 넣습니다.
   키는 절대 파일에 쓰지 않습니다.
3. **첫 실행**: Actions 탭 → "채용 공고 수집" → Run workflow (mode: daily).
4. **대시보드 보기**: 아래 "대시보드 보는 법" 참고.

## API 발급 방법 (2026년 12월 확인)

| 사이트 | 공식 API | 개인 발급 | 발급 방법 | Secret 이름 |
|---|---|---|---|---|
| **사람인** | 있음 (`oapi.saramin.co.kr`) | 신청 후 승인제. 개인 승인 여부는 공개 기준 없음 | [oapi.saramin.co.kr](https://oapi.saramin.co.kr/) → 이용 신청 → 승인 메일 → 로그인 → Application > 앱 등록 → 내 앱리스트에서 access-key 확인 ([안내](https://oapi.saramin.co.kr/guide/1)) | `SARAMIN_API_KEY` |
| **고용24 (구 워크넷)** | 있음 (OPEN-API "채용정보") | **기업회원 전용**으로 안내됨 → 개인은 어려움 | [고용24](https://www.work24.go.kr/) 로그인 → OPEN-API 서비스 소개 및 신청 → 심사 후 발급. 개발명세서의 요청 주소가 코드와 다르면 `WORK24_API_URL` Secret으로 덮어씀 | `WORK24_API_KEY` |
| **잡코리아** | 있음 (`jobkorea.co.kr/service/api`) | 공공기관·학교 우선, 개인·기업은 내부 심사로 거절될 수 있음 | [잡코리아 API](https://www.jobkorea.co.kr/service/api) → 신청하기 (운영 사이트·목적 필요) → 승인 → IP 등록 → 고유 호출 링크 발급. 승인되면 링크 형식에 맞춰 어댑터를 마저 작성 | `JOBKOREA_API_URL` |
| **링커리어** | **없음** (공개 API·RSS 확인 안 됨) | – | 자동 수집하지 않고 대시보드에 바로가기 링크만 둠 | – |
| 잡알리오 (공공기관) | 공공데이터포털 "공공기관 채용정보 조회서비스" | 개발계정 자동승인 | [data.go.kr](https://www.data.go.kr/data/15125273/openapi.do)에서 활용신청. 공공기관 이직을 원할 때만 추가 | `DATA_GO_KR_API_KEY` |

**현실적인 결론**: 개인이 지금 바로 쓸 수 있는 가능성이 가장 높은 건 **사람인 Open API**입니다.
잡코리아·고용24는 개인 발급이 어렵고, 링커리어는 공개 API가 없습니다.
공식 API가 없는 사이트를 긁어 오는 건 약관 위반·차단 위험이 있어 이 저장소는 하지 않습니다
(사람인 약관 제19조 ④항도 서비스에서 얻은 정보의 무단 복제·제공을 금지합니다).

## 대시보드 보는 법

이 저장소는 **비공개**입니다. 이직 준비 목록이 드러날 수 있으므로 공개 여부를 신중히 정하세요.

- **로컬에서 보기 (기본, 비공개 유지)**: `git pull` 후 `docs/index.html`을 더블클릭. `jobs.js`가 같이 있어 바로 열립니다.
- **GitHub Pages**: Settings → Pages → Source "Deploy from a branch", Branch `main` / `/docs`.
  무료 요금제는 저장소를 공개해야 하고, 공개 Pages 주소는 누구나 볼 수 있습니다 (현재 회사 포함). `noindex`는 걸어 두었지만 접근 차단은 아닙니다.

## 조건을 바꾼 뒤

Actions → Run workflow → mode `rejudge`를 실행하면 이미 기록된 공고를 새 조건으로 다시 판단합니다.

## 로컬 실행

```bash
export SARAMIN_API_KEY=...   # 파일에 쓰지 말 것
python scripts/collect.py
python scripts/judge.py
```
Python 3.11 이상, 외부 패키지 없음.
