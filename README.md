# 은행 채용모아 (bank-jobs)

시중은행·지방은행·국책은행·인터넷은행·상호금융·은행연합회의 **정규직(공개채용) 채용공고**를 **진행중인 것만** 모아
**달력 · 목록 · 은행별 · 지방이전 · 조직도** 다섯 가지 화면으로 보는 토스 UI 정적 웹앱입니다.
계약직·기간제·파트타임 같은 비정규 공고는 수집 단계에서 제외합니다.

> ⚠️ **비공식 오픈소스 프로젝트**
> 이 사이트는 KB국민은행·신한은행·하나은행·우리은행·NH농협은행·iM뱅크,
> BNK부산은행·BNK경남은행·JB전북은행·JB광주은행·제주은행,
> KDB산업은행·IBK기업은행·한국수출입은행, 케이뱅크·카카오뱅크·토스뱅크,
> 농협중앙회·수협중앙회·신협중앙회·산림조합중앙회, 은행연합회와 **아무런 관련이 없는** 개인 프로젝트입니다.
> 공고 원문 확인과 입사지원은 각 기관의 공식 채용 사이트에서만 진행됩니다.
> 이 사이트는 지원서를 받지 않으며, 어떤 대리 접수·수정도 하지 않습니다.

## 화면

| 탭 | 설명 |
| --- | --- |
| **달력** (`#calendar`) | 월간 달력에 **마감일** 기준 공고 수와 업권 색 점을 표시. 날짜를 누르면 그날 마감하는 공고가 아래에 열리고, 공고를 누르면 상세 시트가 뜹니다. 마감일이 구조화되지 않은 공고(토스 일부·수협·신협·산림조합)는 달력 아래 **‘마감일 미정 · 게시일 기준 공고’** 로 따로 모읍니다. |
| **목록** (`#list`) | 업권(전체 · **시중은행** · **지방은행** · **국책은행** · 인터넷은행 · 상호금융 중앙회 · 개별 상호금융 · 은행연합회), 기관, 채용구분, 정렬(마감임박·게시일·기관명), **D-3 마감임박만**, 검색어로 거릅니다. |
| **은행별** (`#banks`) | 기관별 카드에 **기관 공식 로고**, 진행중 건수, 가장 빠른 마감일, 대표 공고 2건을 보여 줍니다. 카드를 누르면 그 기관의 목록으로 이동합니다. 지역 농·축협 / 지역 신협(공동채용) / 지역 산림조합은 업권 카드로 묶었습니다. |
| **지방이전** (`#relocation`) | 2026-12-23 국토교통부 「제2차 공공기관 지방이전 계획」 기준 **지방이전 예정 금융기관 24곳(9대 공제회 포함)**의 **정규직 공개채용 공고만** 모읍니다. 맨 위에 **대한민국 픽토그램 지도**(7개 이전 권역 강조 + 권역별 기관 수·진행중 공고 수 배지)가 있고, 권역을 누르면 해당 시·도로 **확대**되어 **시·군·구 경계**(통계청 KOSTAT)가 나타나며 아래 기관·공고 목록이 바로 거릅니다. `← 전체 보기`·배경 클릭으로 전국 지도로 돌아옵니다. 보도자료에 시·군·구가 명시되지 않은 기관은 ‘세부 입지 미확정(추후 협의)’으로 표시합니다. |
| **조직도** (`#orgchart`) | 2026-12-25 기준 **시중은행 6 · 특수은행 4 · 협동조합중앙회 5 = 15곳**의 기관장·부문장(그룹장) 조직도입니다. 그룹 세그먼트(전체 · 시중은행(6) · 특수은행(4) · 협동조합중앙회(5))와 15곳 기관 칩을 누르면 상세가 펼쳐집니다. **기관장 카드**는 공식 사진·직함·성명·임기·사진 출처, **조직도 트리**는 그룹/부문/본부/부와 매칭된 부문장 이름·직책, **부문장·그룹장 명단**은 이름·직책만(사진 없음) 보여 줍니다. 2026년 12월 연말 인사로 발표된 **2027-01-01 차기 내정·조직개편**은 현직과 나눠 배지로 구분하고, 미공개 항목은 `미공개/확인 불가`로 표시합니다. |

상세 시트에는 기관 로고·제목·기관·업권·채용구분·접수기간·지역·사무소, **원문 공고 링크**가 나옵니다.
모바일에서는 바텀시트, 데스크톱에서는 가운데 모달로 열립니다.

## 수집 소스

| 그룹 | 기관 | 수집 경로 |
| --- | --- | --- |
| 5대 은행 | KB국민은행 | `recruit.incruit.com/kbstar/job/` (서버렌더 HTML) |
| | 신한은행 | Recruiter API `shinhan.recruiter.co.kr` |
| | 하나은행 | `hanabankhr.career.co.kr/jobs/Default.asp` (EUC-KR, 9페이지) |
| | 우리은행 | `recruit.incruit.com/wooribank/job/` |
| | NH농협은행 | `with.nonghyup.com/jbnf/jbnfLst.do` (범농협 목록) |
| 시중은행 | iM뱅크 | Recruiter API `im.recruiter.co.kr` |
| 지방은행 | BNK부산은행 | Recruiter API `busanbank.recruiter.co.kr` |
| | BNK경남은행 | Recruiter API `knbank.recruiter.co.kr` |
| | JB전북은행 | Recruiter API `jbbank.recruiter.co.kr` |
| | JB광주은행 | 자체 사이트 `www.kjbank.com/ib20/mnu/BHPBKIF070200` (서버렌더 표: 번호·제목·시작일·종료일) |
| | 제주은행 | Recruiter API `jejubank.recruiter.co.kr` |
| 국책은행 | KDB산업은행 | 인크루트 채용사이트 `kdb.incruit.com` (홈·`hire/hirelist.asp`·`hire/viewhire.asp?projectid=` 상세의 접수기간) |
| | IBK기업은행 | 인크루트 채용사이트 `ibk.incruit.com` (`index_main_2025.asp`의 공고 링크 + `viewhire.asp?projectid=` 상세) |
| | 한국수출입은행 | 인크루트 채용사이트 `koreaexim.incruit.com` (홈의 접수 카드 `case_date` + `viewhire.asp?projectid=` 상세) |
| | 국책은행 교차확인 | 알리오(공공기관 채용정보) `job.alio.go.kr/recruit.do` — 고용형태 **정규직**만, 제목이 겹치는 건 제외 |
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

**정규직만 남기는 제외 규칙** (사용자 지시: “정규직채용(공개채용)만 하고 계약직은 필요없어.”)

| 사유 라벨 | 거르는 표기(제목·고용형태·원문 구분) |
| --- | --- |
| 계약·기간제 | 계약직 · 일반계약 · 전문계약 · 업무지원계약 · 계약인력 · 기간제 · 기간직 · 임시직 · 단기계약 · 촉탁 · 위촉직 · 무기계약 · **준정규직** · 비정규직 |
| 대체직 | 산전후대체 · 출산대체 · 육아휴직 대체 · 대체직 |
| 파트타임·시간제 | 파트타임 · 파트타이머 · 시간제 · **시간선택제** · 단시간 · 아르바이트 · PT · 주말 및 휴일 근무 |
| 보조·지원직 | 사무지원직 · 사무보조 · 업무보조 · 영업보조 · 단순보조 · 지원인력 |
| 퇴직자 재채용 | 퇴직직원 재채용 · 퇴직자 재채용 |
| 비정규 인턴 | 체험형 인턴 · 인턴십 · 인턴 근로 |
| (비채용) | 홍보대사 · 서포터즈 · 기자단 — `stats.excluded_nonjob` |

- 남기는 것: 정규직 · 신입(공개채용) · 경력(정규직) · **채용연계형**(정규직 전환 전제) · 고용형태 표기가 없는 정규 포지션.
- `영업지원직`(농·축협) · `일반관리직` · `기능직` 은 상호금융의 **정규직 직렬**이라 제외하지 않습니다.
- 고용형태 표기가 불명확한 공고(수협 해외 무역지원센터 현지직원 등)는 제목·직무에 계약/단기/대체 표시가 없으면 남깁니다.
- **Recruiter 계열 소스(신한·iM·케이뱅크·은행연합회·BNK부산·BNK경남·JB전북·제주은행)** 는 목록에 고용형태가 없어,
  상세 API(`api-recruiter.recruiter.co.kr/position/v2/jobflex/{sn}`)의 `jobDescription` 에서 **채용형태/고용형태** 줄을 한 번 더 확인합니다.
  예: BNK경남은행 ‘창신대학영업소 사무원 채용’은 제목만 보면 정규직 같지만 상세에 `채용형태 : 계약직(사무원)` 이라 제외됩니다(2026-12-16 실제 확인).
- 제외 건수는 `sources[].excluded_contract` · `stats.excluded_contract` 와 사유별 `stats.excluded_contract_reasons` 에 기록합니다.

## 기관 로고

`assets/logos/` 에 25개 기관의 공식 로고를 **저장소에 직접 보관**합니다(외부 핫링크로 깨지지 않게).
파일별 출처·라이선스·가공 방법은 `assets/logos/manifest.json` 에 있습니다.
출처는 각 기관 공식 홈페이지·CI 페이지 또는 위키미디어 공용의 공개 로고 파일이며,
로고·상표의 권리는 각 기관에 있습니다. 파일이 없거나 못 불러오면 이니셜 배지로 자동 대체합니다.

| 기관 | 파일 | 기관 | 파일 |
| --- | --- | --- | --- |
| KB국민은행 | `kb.svg` | 농협중앙회 | `nhhq.png` |
| 신한은행 | `shinhan.png` | 수협중앙회 | `suhyup.svg` |
| 하나은행 | `hana.svg` | 신협중앙회 · 지역 신협 | `shinhyup.svg` |
| 우리은행 | `woori.png` | 산림조합중앙회 · 지역 산림조합 | `nfcf.png` |
| NH농협은행 | `nh.png` | 은행연합회 | `kfb.png` |
| iM뱅크 | `im.png` | 지역 농·축협 | `coop_local.png` |
| BNK부산은행 | `busan.png` | KDB산업은행 | `kdb.png` |
| BNK경남은행 | `kn.png` | IBK기업은행 | `ibk.svg` |
| JB전북은행 | `jb.png` | 한국수출입은행 | `kexim.png` |
| JB광주은행 | `kj.png` | 케이뱅크 | `kbank.svg` |
| 제주은행 | `jeju.png` | 카카오뱅크 | `kakao.svg` |
| | | 토스뱅크 | `toss.png` |

## 데이터 스키마

`data/jobs.json`

```json
{
  "generated_at": "2026-12-16T10:30:00+09:00",
  "today": "2026-12-16",
  "stats": {"jobs": 0, "open": 0, "today": 0, "d3": 0, "undated": 0,
            "excluded_pool": 0, "excluded_contract": 0, "excluded_nonjob": 0,
            "excluded_contract_reasons": {"계약·기간제": 0},
            "sources_ok": 22, "sources_total": 22},
  "sources": [{"id": "kb", "name": "KB국민은행", "ok": true, "count": 11,
               "scanned": 49, "excluded_pool": 11, "excluded_contract": 26,
               "excluded_contract_reasons": {"퇴직자 재채용": 17}, "closed": 1, "error": null}],
  "jobs": [{
    "id": "kb-2612150008",
    "sector": "bank",                // bank | mutual | association  (추후 securities 확장)
    "group": "commercial",           // commercial | regional | policy | internet | mutual_hq | mutual_local | association
    "institution": "KB국민은행",
    "institution_id": "kb",
    "title": "…",
    "category": "공채",              // 공채·신입·경력·정규직·채용연계형·무관·기타(계약직은 수집 제외)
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

`data/institutions.json` — 기관 메타(이니셜 배지, 대표색, 업권, 그룹, 정렬 순서, **로고 경로 `logo`**).
증권사를 붙일 때는 `sector: "securities"`, 새 `group` 값과 기관 항목만 추가하면 됩니다.

## 배포

- **GitHub Pages (공개, 자동 갱신)**: <https://kind-ks.github.io/bank-jobs/> — `main` 브랜치 루트를 그대로 서빙합니다.
  GitHub Actions 가 하루 한 번(08:10 KST) `data/jobs.json` 을 커밋하면 사이트도 같은 파일을 읽으므로 별도 재배포가 필요 없습니다.
  같은 실행에서 `scripts/scrape_bank_jobs.py` 가 `scripts/scrape_relocation_jobs.py` 도 불러 `data/relocation_jobs.json`·`data/relocation_institutions.json` 을 갱신하고, Actions 안에서는 그 두 파일도 함께 `git add` 합니다(워크플로 파일은 건드리지 않음).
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
index.html            토스 UI 5탭 화면(달력·목록·은행별·지방이전·조직도)
styles.css            디자인 시스템 (Pretendard, #3182F6, #F2F4F6)
app.js                data/jobs.json 렌더 · 달력 · 필터 · 상세 시트 · 지방이전 지도 · 조직도 · 해시 라우팅
assets/logos/         기관 공식 로고 25종 + manifest.json(출처·라이선스)
assets/leaders/       기관장 사진 15장 + manifest.json(출처·사용자 제공 이미지 기록)
data/jobs.json        수집 결과
data/institutions.json 기관 메타
data/orgcharts.json   조직도 15곳 데이터(기관장·차기 내정·사진 출처·조직 구조·부문장 명단·출처·유의사항)
data/relocation_institutions.json  지방이전 24곳 메타(권역·이전 예정지·공식 채용사이트·추진 조건)
data/relocation_jobs.json          지방이전 24곳 정규직 공고 + 기관별 수집 상태(sources[])
data/relocation_map.json           시·도 17개 경계 SVG(Natural Earth, 어제 픽토그램 지도와 같은 투영)
data/relocation_sigungu.json       지방이전 8개 시·도 시·군·구 경계 SVG(통계청 KOSTAT 2013, 약 40KB)
scripts/scrape_bank_jobs.py  무인 수집기 (소스별 성공/실패·제외 건수 기록)
scripts/scrape_relocation_jobs.py  지방이전 24곳 수집기(공식 사이트 + 알리오 + 기존 수집 재사용)
scripts/build_relocation_map.py    지도 데이터 생성기(투영·단순화·시군구 라벨 오프셋)
tests/verify.py       Playwright 검증 (탭·해시·필터·모달·로고 로드·모바일 가로 스크롤·콘솔 에러)
tests/verify_relocation.py  지방이전 탭 검증(지도·권역 확대·시·군·구·필터·모바일)
tests/verify_orgchart.py    조직도 탭 검증(그룹 필터·15곳 상세·연말 인사 분리·부문장 사진 없음·mobile) + `--live` 실서버 확인
.github/workflows/scrape.yml  매일 1회 자동 수집 (KST 08:10)
```

## 지방이전 탭

- **기준**: 국토교통부 보도자료(2026-12-23, 혁신도시정책총괄과) 「제2차 공공기관 지방이전 계획」 — <https://www.molit.go.kr/USR/NEWS/m_71/dtl.jsp?id=95092788>
- **대상 24곳(7개 권역)**: 세종 금융정책 5곳(한국은행·예금보험공사·서민금융진흥원·신용회복위원회·예울에프엠씨), 전북 자산운용·농생명 12곳(한국투자공사·9대 공제회·농협중앙회·농업정책보험금융원), 부산 보증금융 1곳(서울보증보험), 대구 상호금융 1곳(새마을금고중앙회), 전남·광주 상호금융 1곳(수협중앙회), 경북 우편·임업·자동차 3곳(우체국금융개발원·산림조합중앙회·자동차손해배상진흥원), 대전 벤처투자 1곳(한국벤처투자).
- **단서**: 한국은행·예금보험공사·농협중앙회·수협중앙회·새마을금고중앙회는 법령상 서울 소재 기관으로 **관련 법 개정 및 협의 후 추진**됩니다(보도자료·안내 문구에 병기).
- **정규직 필터**: 기존 은행 채용모아와 같은 기준(계약직·기간제·위촉직·무기계약직·대체직·파트타임·시간제·보조직·퇴직자 재채용·체험형 인턴·상시 인재풀 제외, 채용연계형 인턴 포함).
  단, `정규직 전환` 문구가 있어도 **계약직(1년)** 으로 시작하는 공고는 제외하고, `인턴`(청년인턴·대학생인턴)은 체험형으로 봐 제외합니다.
- **수집 경로**(`data/relocation_jobs.json` 의 `sources[]` 에 기관별 상태·사유·공식 링크):
  - 공식 채용사이트 직접 수집 — 한국은행(`apply.bok.or.kr` 공고 목록 JSON), 예금보험공사(`kdic.or.kr` 채용공고 표), 한국교직원공제회(`ktcu.or.kr`), 경찰공제회·과학기술인공제회(`*.career.co.kr`), 대한소방공제회·한국지방재정공제회·한국벤처투자(`*.incruit.com`), 우체국금융개발원(`recruit.posid.or.kr`)
  - 알리오(공공기관 채용정보) 진행중 공고 검색 — 24곳 전체. 공식 사이트가 자바스크립트 앱이거나 자동 요청을 거부(HTTP 400)·응답 없음(시간 초과)인 기관(서민금융진흥원·신용회복위원회·한국투자공사·교정공제회·건설근로자공제회·군인공제회·대한지방행정공제회·농업정책보험금융원·서울보증보험·새마을금고중앙회·자동차손해배상진흥원)은 알리오로만 확인합니다.
  - 기존 은행 채용모아 수집 재사용 — 농협중앙회(nhhq)·수협중앙회(suhyup)·산림조합중앙회(nfcf)는 `data/jobs.json` 에서 다시 거릅니다.
  - 수집 불가 — 예울에프엠씨는 공고가 잡코리아 기업페이지에만 있고 자동 요청이 차단되어 링크만 제공합니다.
- **지도 데이터·라이선스**:
  - 시·도 경계: Natural Earth 1:10m Admin 1 – States, Provinces (**Public Domain**), 등장방형 투영(위도 36° 보정)·약 0.6km 단순화(`data/relocation_map.json`).
  - 시·군·구 경계: 통계청(KOSTAT) 2013 센서스용 행정구역경계 GeoJSON — [southkorea/southkorea-maps](https://github.com/southkorea/southkorea-maps) 경유, 라이선스 **KOSTAT: Free to share or remix**. 지방이전 8개 시·도(세종·전북·부산·대구·전남·광주·경북·대전) 96개 시·군·구만 같은 투영으로 단순화해 로컬 번들(`data/relocation_sigungu.json`, 약 40KB).
  - 2013년 기준 경계라 군위군은 경북으로 표기되고(2023 대구 편입), 전북은 특별자치도 승격 전 구역입니다. 먼 섬(울릉도·신안 서쪽 섬)은 확대 상자에서 뺐습니다.
- **시·군·구 표기 원칙**: 보도자료는 시·도 배치와 ‘12개 혁신도시·행복도시 중심 배치’ 원칙만 밝히고 기관별 시·군·구는 명시하지 않았습니다. 그래서 **세종(행복도시, 단일 시·군·구)** 과 **우체국금융개발원(보도자료 ‘경북혁신도시’ = 김천시)** 만 시·군·구를 표시하고, 나머지는 ‘세부 입지 미확정(추후 협의)’으로 둡니다. 확대 지도에서는 혁신도시 소재지(전주·완주, 나주, 김천)를 ‘배치 중심’으로만 강조합니다.

## 조직도 탭

- **대상 15곳(기준일 2026-12-25)**: 시중은행 6곳(KB국민·신한·하나·우리·NH농협·iM뱅크) · 특수은행 4곳(KDB산업·IBK기업·한국수출입·Sh수협은행) · 협동조합중앙회 5곳(농협·수협·신협·산림조합·새마을금고중앙회).
- **데이터**: `data/orgcharts.json` — 기관별 `head`(현직 기관장), `head_next`(2027-01-01 차기 내정), `photo`(파일·출처 URL·크레딧·성격), `org_chart`(공식 조직도 URL·기준·요약·`structure` 트리), `leaders`(직책·성명·담당·`basis`·출처), `sources`, `notes`.
- **2026년 12월 연말 인사 분리**: 각 부문장의 `phase`(`now`/`next`)로 그룹을 나눠 **`2027-01-01 차기 내정 · 개편`**(호박색 배지)과 **`2026-12-25 현직 기준`**(초록색 배지) 중 해당하는 곳에 보여 줍니다(`next`는 `basis`에 `2027`이 있거나 2027-01-01 시행 조직개편이 이미 공식 페이지에 반영된 우리은행). KB·하나·우리·NH농협은행·농협중앙회는 2027 인사 기준이고, 신한은 현직 그룹과 별도로 김정남 차기 은행장 내정 카드가 뜰니다.
- **기관장 사진 15/15(로컬 번들 `assets/leaders/`)**: 각 기관 공식 홈페이지 프로필·기관 제공 보도사진 13장 + **NH농협은행(강태영)·농협중앙회(강호동)는 2026-12-25 사용자 제공 이미지 2장**입니다(농협중앙회 사진은 양옆 흰 여백을 잘라 960×600 → 488×600으로 저장). 수집 단계의 `work_orgchart` 연합뉴스 워터마크 보도사진 2장은 재배포 제한을 고려해 **저장소에 올리지 않았습니다**. 파일별 출처·크레딧·가공 방법은 `assets/leaders/manifest.json`에 있습니다.
- **부문장 사진 없음**: 부문장·그룹장은 `이름 + 직책`만 표시하며 사진을 수집·렌더하지 않습니다(검증 테스트가 `.org-leaders-panel img` 0장을 확인).
- **표기 원칙**: 공개 자료에서 성명이 확인되지 않으면 `미공개/확인 불가`로 그대로 표시합니다(신협·산림조합·새마을금고중앙회 상근이사 등). 모든 링크는 `safeHref`, 사진은 `safeImg`를 거치고 DOM은 `textContent`로만 만듭니다.
- **한계·갱신**: 신한은 공식 조직도 메뉴가 WebSquare SPA에 노출되지 않아 인사·공시·DART 기준 정리, NH농협은행·Sh수협은행·산림조합중앙회는 해외 IP 차단으로 보도·보도자료 기반입니다. 기관별 상세 한계는 화면 하단 `유의사항`과 `data/orgcharts.json`의 `notes`에 있습니다. **2027-01-01 이후**(KB 서기원·신한 김정남·하나 강성묵 취임, 우리·NH 개편 시행)에는 `head`/`head_next`/`photo`/`leaders` 갱신이 필요합니다.

## 지방은행·국책은행 수집 경로·확인 사항

| 기관 (업권) | 공식 채용 사이트 | 특이사항 |
| --- | --- | --- |
| BNK부산은행 (지방) | <https://busanbank.recruiter.co.kr> | Recruiter API. 진행중 2건은 ‘전문계약직’·‘코어/피크타이머(단시간·상시)’라 모두 제외되고 정규직 0건(2026-12-16). |
| BNK경남은행 (지방) | <https://knbank.recruiter.co.kr> | Recruiter API + 상세 고용형태 확인. ‘창신대학영업소 사무원’은 상세에 `채용형태 : 계약직(사무원)` 이라 제외, ‘CS강사’는 채용형태 표기가 없어 유지(1건 진행중). |
| JB전북은행 (지방) | <https://jbbank.recruiter.co.kr> | Recruiter API. 2026년 신입행원(09-26 마감) 1건뿐이라 현재 0건. |
| JB광주은행 (지방) | <https://www.kjbank.com/ib20/mnu/BHPBKIF070200> | 자체 IB20 채용 페이지가 서버렌더 표(번호·제목·시작일·종료일)로 나옵니다. 상세는 `SEQNO` 위젯 주소로 연결. 2026년 신입행원(09-30 마감) 1건이라 현재 0건. |
| 제주은행 (지방) | <https://jejubank.recruiter.co.kr> | Recruiter API. 2026-12-16 조회 결과 등록 공고 0건. |
| KDB산업은행 (국책) | <https://kdb.incruit.com> | 목록(`hire/hirelist.asp`)이 세션 쿠키를 요구해 홈을 먼저 한 번 읽고 부릅니다. 접수기간은 상세의 진행일정 표(`접수기간 : 2026. 8. 31. ∼ 9. 14.`)에서 읽습니다. 신규 포털 `recruit.kdb.co.kr`도 같은 내용을 게시합니다(둘 다 확인). |
| IBK기업은행 (국책) | <https://ibk.incruit.com> | 홈이 메타 리프레시로 `index_main_2025.asp`를 열고, 공고가 `ibk`·`ibk1`·`ibk4` 여러 하위 도메인에 나뉩니다(2026-12-16 4건). 접수기간은 `서류접수 : ’26.8.28.∼9.14.` 표기에서 읽습니다. |
| 한국수출입은행 (국책) | <https://koreaexim.incruit.com> | 홈 접수 카드에 상태(`진행`/`접수마감`)·기간이 그대로 있습니다. 기관 인재채용 포털 `recruit.koreaexim.go.kr/rr/HPHFRR033M01`도 같은 결과(진행중 0건, 2026-12-16). |

- **알리오 교차확인**: 국책은행은 공고를 채용 사이트 밖(기관 홈페이지·알리오)에도 올립니다. 기획재정부 알리오에서
  `진행중` + 기관명 일치 + 고용형태 `정규직`인 건만 모아, 인크루트 쪽과 제목이 사실상 같은 공고는 빼고 더합니다.
  (예: 2026-12-16 알리오 기준 KDB·IBK·수출입은행의 진행중 고용형태는 모두 무기계약직·비정규직이라 정규직 0건.)
- **무인 수집이 막힌 경로(사유 포함)**
  - `www.ibk.co.kr` 의 채용공고 목록(`/engage/recruitListEngage.ibk`)은 해외 IP 접속이 타임아웃돼 수집하지 않습니다(국내망 전제).
  - `www.koreaexim.go.kr` 은 TLS 중간 인증서가 빠져 일반 클라이언트가 인증서 검증에 실패합니다. 두 기관 모두 로고도 공식 채용 사이트 파일을 씁니다.
  - `kdb.incruit.com` 의 지난 프로젝트(예: projectid=123·129)는 상세가 빈 페이지라 공고로 세지 않습니다.
  - `www.busanbank.co.kr`·`www.knbank.co.kr`·`www.jbbank.co.kr`·`www.kjbank.com` 은 NetFunnel(유량제어) 스크립트를 거쳐야 본 화면이 열려 `urllib` 로는 본문을 얻을 수 없습니다.
    그래서 부산·경남·전북·제주는 Recruiter API 를, 광주은행은 NetFunnel 을 거치지 않는 채용공고 목록 주소를 씁니다.
  - `www.jejubank.com` 은 해외 IP 접속이 타임아웃돼, 제주은행 로고도 공식 채용 사이트 헤더 파일을 씁니다.
  - `kjbank.saramin.co.kr`(사람인 채용 템플릿)은 접속이 되지 않아 쓰지 않습니다.
- **별도 소스 확인**: Sh수협은행도 `shbank.incruit.com` 이라는 자체 채용 사이트가 있습니다(수협중앙회와 별개).
  2026-12-16 기준 진행중 공고 0건이라 이번에는 기관으로 넣지 않았습니다. 필요하면 `ibk` 와 같은 방식으로 추가하면 됩니다.
- **2026-12-16 수집 결과**
  - 국책: KDB 2건(모두 09-14 마감)·IBK 4건(준정규직 1·체험형 인턴 1·마감 2)·수출입은행 1건(10-19 마감) → 진행중 정규직 **0건**.
  - 지방: 부산 7건 중 정규직 0(계약직 1·상시풀 2·마감 4), 경남 11건 중 **1건**(CS강사, 12-20 마감), 전북 1건(마감), 광주 1건(마감), 제주 0건.
  - 그래서 사이트에는 해당 기관 카드가 “진행중인 공고가 없습니다” 로 표시되며, 새 공고가 올라오면 다음 자동 수집(매일 08:10 KST)에서 그대로 채워집니다.

## 로컬 실행

```bash
python3 -m http.server 8000          # 이 폴더에서
python3 scripts/scrape_bank_jobs.py  # 공고 다시 수집
python3 tests/verify.py              # Playwright 검증
```

## 라이선스

MIT. 각 기관의 상표·로고·공고문은 해당 권리자에게 있으며, 이 저장소는 공개된 채용공고의
제목·기간·링크만 모아 보여 줍니다.
