# 은행 채용모아 (bank-jobs)

은행·인터넷은행·상호금융·은행연합회 채용공고를 **진행중인 것만** 모아
**달력 · 목록 · 은행별** 세 가지 화면으로 보는 토스 UI 정적 웹앱입니다.

> ⚠️ **비공식 오픈소스 프로젝트**
> 이 사이트는 KB국민은행·신한은행·하나은행·우리은행·NH농협은행·iM뱅크·케이뱅크·카카오뱅크·토스뱅크,
> 농협중앙회·수협중앙회·신협중앙회·산림조합중앙회, 은행연합회와 **아무런 관련이 없는** 개인 프로젝트입니다.
> 공고 원문 확인과 입사지원은 각 기관의 공식 채용 사이트에서만 진행됩니다.
> 이 사이트는 지원서를 받지 않으며, 어떤 대리 접수·수정도 하지 않습니다.

## 화면

| 탭 | 설명 |
| --- | --- |
| **달력** (`#calendar`) | 월간 달력에 **마감일** 기준 공고 수와 업권 색 점을 표시. 날짜를 누르면 그날 마감하는 공고가 아래에 열리고, 공고를 누르면 상세 시트가 뜹니다. 마감일이 구조화되지 않은 공고(토스 일부·수협·신협·산림조합)는 달력 아래 **‘마감일 미정 · 게시일 기준 공고’** 로 따로 모읍니다. |
| **목록** (`#list`) | 업권(전체 · 5대·iM은행 · 인터넷은행 · 상호금융 중앙회 · 개별 상호금융 · 은행연합회), 기관, 채용구분, 정렬(마감임박·게시일·기관명), **D-3 마감임박만**, 검색어로 거릅니다. |
| **은행별** (`#banks`) | 기관별 카드에 로고 자리에 이니셜 배지, 진행중 건수, 가장 빠른 마감일, 대표 공고 2건을 보여 줍니다. 카드를 누르면 그 기관의 목록으로 이동합니다. 지역 농·축협 / 지역 신협(공동채용) / 지역 산림조합은 업권 카드로 묶었습니다. |

상세 시트에는 제목, 기관, 업권, 채용구분, 접수기간, 지역·사무소, **원문 공고 링크**가 나옵니다.
모바일에서는 바텀시트, 데스크톱에서는 가운데 모달로 열립니다.

## 수집 소스

| 그룹 | 기관 | 수집 경로 |
| --- | --- | --- |
| 5대 은행 | KB국민은행 | `recruit.incruit.com/kbstar/job/` (서버렌더 HTML) |
| | 신한은행 | Recruiter API `shinhan.recruiter.co.kr` |
| | 하나은행 | `hanabankhr.career.co.kr/jobs/Default.asp` (EUC-KR, 9페이지) |
| | 우리은행 | `recruit.incruit.com/wooribank/job/` |
| | NH농협은행 | `with.nonghyup.com/jbnf/jbnfLst.do` (범농협 목록) |
| 지방은행 | iM뱅크 | Recruiter API `im.recruiter.co.kr` |
| 인터넷은행 | 케이뱅크 | Recruiter API `kbank.recruiter.co.kr` |
| | 카카오뱅크 | `POST recruit.kakaobank.com/api/notices/search` |
| | 토스뱅크 | `toss.im/career/jobs?job_category=…` (직군 11개) + 상세 산문에서 마감일 |
| 상호금융 | 농협중앙회 · 지역 농·축협 | `with.nonghyup.com` (법인 컬럼으로 분류) |
| | 수협중앙회 | `suhyup.co.kr/suhyup/221/subview.do` 게시판 |
| | 신협중앙회 · 공동채용 | `cu.co.kr` 게시판 bbsId 1012 · 1070 |
| | 산림조합중앙회 · 지역조합 | `nfcf.or.kr` 채용 게시판 |
| 협회 | 은행연합회 | Recruiter API `kfbrecruit.recruiter.co.kr` |

**상시 인재풀 제외**: `인재 Pool` · `인력 Pool` · `상시 Pool` · `상시 등록` · `상시 모집` · `상시 채용` ·
`인재풀` · `인력풀` · `Talent Pool` 이 제목에 들어간 공고는 수집 단계에서 빼고, 소스별·전체 제외 건수만
`data/jobs.json` 의 `sources[].excluded_pool` · `stats.excluded_pool` 에 남깁니다.
(예: 우리은행은 현재 공고 27건이 전부 ‘영업점 파트타이머 인재 Pool 상시 등록’이라 0건으로 표시됩니다.)

## 데이터 스키마

`data/jobs.json`

```json
{
  "generated_at": "2026-12-16T10:30:00+09:00",
  "today": "2026-12-16",
  "stats": {"jobs": 0, "open": 0, "today": 0, "d3": 0, "undated": 0,
            "excluded_pool": 0, "sources_ok": 13, "sources_total": 13},
  "sources": [{"id": "kb", "name": "KB국민은행", "ok": true, "count": 37,
               "scanned": 49, "excluded_pool": 11, "closed": 1, "error": null}],
  "jobs": [{
    "id": "kb-2612150008",
    "sector": "bank",                // bank | mutual | association  (추후 securities 확장)
    "group": "major5",               // major5 | regional | internet | mutual_hq | mutual_local | association
    "institution": "KB국민은행",
    "institution_id": "kb",
    "title": "…",
    "category": "공채",              // 신입·경력·계약직·인턴·공채·수시·파트타임·기타
    "region": "서울",
    "start_date": "2026-12-15",
    "end_date": "2027-01-13",
    "posted_date": "2026-12-15",
    "date_kind": "deadline",         // deadline | posted | rolling
    "url": "https://…",
    "source_id": "kb",
    "updated_at": "2026-12-16T10:30:00+09:00"
  }]
}
```

`data/institutions.json` — 기관 메타(이니셜 배지, 대표색, 업권, 그룹, 정렬 순서).
증권사를 붙일 때는 `sector: "securities"`, 새 `group` 값과 기관 항목만 추가하면 됩니다.

## 배포

- **GitHub Pages (공개, 자동 갱신)**: <https://kind-ks.github.io/bank-jobs/> — `main` 브랜치 루트를 그대로 서빙합니다.
  GitHub Actions 가 하루 한 번(08:10 KST) `data/jobs.json` 을 커밋하면 사이트도 같은 파일을 읽으므로 별도 재배포가 필요 없습니다.
- **Vercel**: 저장소에 연결할 프로젝트(`kind-ks/bank-jobs`)를 만들어 두었습니다.
  Vercel 대시보드 → 프로젝트 → Settings → Git → Connect Git Repository 에서 `Kind-KS/bank-jobs` 를 고르면
  이후 푸시마다 자동 배포됩니다(사이트는 Pages 와 같은 코드·같은 데이터 소스를 씁니다).

## 데이터 갱신 방식

배포본은 `data/jobs.json` 을 **저장소의 최신 파일(raw.githubusercontent.com)** 에서 읽습니다.
그래서 GitHub Actions 가 하루 한 번 커밋하는 것만으로 사이트가 재배포 없이 갱신되고,
같은 폴더의 `data/jobs.json` 은 로컬 실행·검증용 폴백으로 남습니다.
GitHub 저장소를 Vercel 프로젝트에 연결해 두면 푸시할 때마다 자동 배포도 함께 일어납니다.

## 구조

```
index.html            토스 UI 3탭 화면
styles.css            디자인 시스템 (Pretendard, #3182F6, #F2F4F6)
app.js                data/jobs.json 렌더 · 달력 · 필터 · 상세 시트 · 해시 라우팅
data/jobs.json        수집 결과
data/institutions.json 기관 메타
scripts/scrape_bank_jobs.py  무인 수집기 (소스별 성공/실패·제외 건수 기록)
tests/verify.py       Playwright 검증 (3탭·해시·필터·모달·모바일 가로 스크롤·콘솔 에러)
.github/workflows/scrape.yml  매일 1회 자동 수집 (KST 08:10)
```

## 로컬 실행

```bash
python3 -m http.server 8000          # 이 폴더에서
python3 scripts/scrape_bank_jobs.py  # 공고 다시 수집
python3 tests/verify.py              # Playwright 검증
```

## 라이선스

MIT. 각 기관의 상표·로고·공고문은 해당 권리자에게 있으며, 이 저장소는 공개된 채용공고의
제목·기간·링크만 모아 보여 줍니다.
