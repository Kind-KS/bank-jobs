#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
은행 채용모아 — 은행·상호금융 채용공고 무인 수집기

소스 17곳
  5대 은행 : KB국민은행(인크루트) · 신한은행(Recruiter) · 하나은행(career.co.kr)
             · 우리은행(인크루트) · NH농협은행(범농협 채용시스템)
  지방은행 : iM뱅크(Recruiter)
  국책은행 : KDB산업은행 · IBK기업은행 · 한국수출입은행(각 기관 인크루트 채용사이트)
             + 알리오(공공기관 채용정보) 교차확인
  인터넷은행: 케이뱅크(Recruiter) · 카카오뱅크(자체 API) · 토스뱅크(toss.im)
  상호금융 : 농협중앙회·지역 농·축협(범농협) · 수협중앙회 · 신협중앙회/공동채용
             · 산림조합중앙회/지역조합
  협회     : 은행연합회(Recruiter)

규칙
  - 정규직(공개채용·신입·경력 정규직) 채용만 남긴다. 계약직·일반/전문계약직·기간제·
    임시직·위촉직·준정규직·산전후(육아휴직)대체직·파트타임·시간제(시간선택제)·아르바이트·
    사무(영업)보조·퇴직자 재채용·체험형 인턴은 수집 단계에서 제외하고 소스별 제외 건수를 남긴다.
    (정규직 전환을 전제로 한 '채용연계형' 인턴은 정규직 채용으로 보고 남긴다.)
  - 상시 인재풀(인재 Pool·상시 등록·상시 모집 등) 공고는 수집 단계에서 제외하고
    소스별 제외 건수만 meta 에 남긴다.
  - 한 소스가 실패해도 나머지 소스는 그대로 반영한다(부분 실패 허용).
  - 마감일이 구조화되지 않은 소스는 date_kind="posted"(게시일) 로 남긴다.

사용:
    python3 scripts/scrape_bank_jobs.py                 # 전체 수집
    python3 scripts/scrape_bank_jobs.py --only kb,shinhan --max-pages 2   # 점검용
"""
from __future__ import annotations

import argparse
import datetime as dt
import gzip
import html as htmllib
import http.cookiejar
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
JOBS_PATH = os.path.join(DATA, "jobs.json")
INST_PATH = os.path.join(DATA, "institutions.json")
KST = dt.timezone(dt.timedelta(hours=9))
UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")

NOW = dt.datetime.now(KST)
TODAY = NOW.date()


# ── 공통 유틸 ────────────────────────────────────────────────────────────────
def clean(s: str) -> str:
    """태그를 지우고 공백을 정리한다."""
    if not s:
        return ""
    s = re.sub(r"<script.*?</script>", " ", s, flags=re.S | re.I)
    s = re.sub(r"<style.*?</style>", " ", s, flags=re.S | re.I)
    s = re.sub(r"<[^>]+>", " ", s)
    s = htmllib.unescape(s)
    s = " ".join(s.replace("\xa0", " ").split())
    # 하나은행 목록이 숨김 span 으로 붙이는 "(1)" 같은 표기를 떼어 낸다
    return re.sub(r"\s*\(\d{1,2}\)\s*$", "", s).strip()


def http_get(url: str, cs: str | None = None, headers: dict | None = None,
             tries: int = 3, timeout: int = 45) -> str:
    hdr = {"User-Agent": UA, "Accept-Language": "ko-KR,ko;q=0.9",
           "Accept-Encoding": "gzip"}
    if headers:
        hdr.update(headers)
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers=hdr)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                raw = r.read()
                ct = r.headers.get("Content-Type", "")
            if r.headers.get("Content-Encoding") == "gzip":
                raw = gzip.decompress(raw)
            enc = cs or ("euc-kr" if "euc-kr" in ct.lower() else "utf-8")
            return raw.decode(enc, "replace")
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(1.5 * (i + 1))
    raise RuntimeError(f"GET 실패: {url} ({last})")


def http_get_json(url: str, headers: dict | None = None,
                  tries: int = 2, timeout: int = 40) -> dict:
    """GET 으로 JSON 을 받아 온다(Recruiter 상세 API 등)."""
    hdr = {"User-Agent": UA, "Accept": "application/json", "Accept-Encoding": "gzip"}
    if headers:
        hdr.update(headers)
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers=hdr)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                raw = r.read()
                if r.headers.get("Content-Encoding") == "gzip":
                    raw = gzip.decompress(raw)
            return json.loads(raw)
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(1.2 * (i + 1))
    raise RuntimeError(f"GET(JSON) 실패: {url} ({last})")


def http_post_json(url: str, payload: dict, headers: dict | None = None,
                   tries: int = 3, timeout: int = 45) -> dict:
    hdr = {"User-Agent": UA, "Accept": "application/json",
           "Accept-Encoding": "gzip", "Content-Type": "application/json"}
    if headers:
        hdr.update(headers)
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, data=json.dumps(payload).encode(),
                                         headers=hdr, method="POST")
            with urllib.request.urlopen(req, timeout=timeout) as r:
                raw = r.read()
                if r.headers.get("Content-Encoding") == "gzip":
                    raw = gzip.decompress(raw)
            return json.loads(raw)
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(1.5 * (i + 1))
    raise RuntimeError(f"POST 실패: {url} ({last})")


def iso(d: dt.date | None) -> str | None:
    return d.isoformat() if d else None


def parse_dot_date(s: str) -> dt.date | None:
    m = re.search(r"(\d{4})[.\-/](\d{1,2})[.\-/](\d{1,2})", s or "")
    if not m:
        return None
    try:
        return dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except ValueError:
        return None


# ── 상시 인재풀 제외 규칙 ────────────────────────────────────────────────────
POOL_PATTERNS = [
    r"인재\s*pool", r"인력\s*pool", r"talent\s*pool", r"인재풀", r"인력풀",
    r"상시\s*pool", r"상시\s*등록", r"상시\s*모집", r"상시\s*채용",
    r"수시\s*pool", r"상시\s*채용\s*중",
]
POOL_RE = re.compile("|".join(POOL_PATTERNS), re.I)


def is_pool(title: str) -> bool:
    """상시 인재풀 성격의 공고인지."""
    return bool(POOL_RE.search(title or ""))


# 채용 '결과·발표' 게시글은 모집 공고가 아니므로 뺀다(합격자 발표·전형 결과·결격사유 안내).
NOTICE_RE = re.compile(r"합격자|합격\s*발표|전형\s*결과|결과\s*발표|채용\s*결격|최종\s*합격", re.I)


def is_notice(title: str) -> bool:
    return bool(NOTICE_RE.search(title or ""))


# ── 비정규(계약직) 제외 규칙 ──────────────────────────────────────────────────
# 사용자 지시: "정규직채용(공개채용)만 하고 계약직은 필요없어."
# 제목·고용형태(원문 표기)·정규화 구분을 모두 보고, 정규직이 아닌 고용형태를 걸러 낸다.
# '영업지원직'·'일반관리직'·'기능직'은 농협·축협·산림조합의 정규직 직렬이므로 제외하지 않는다.
CONTRACT_RULES = [
    ("계약·기간제", [r"계약직", r"계약\s*인력", r"계약제", r"일반\s*계약", r"전문\s*계약",
                 r"업무\s*지원\s*계약", r"계약\s*사원", r"계약\s*근로", r"기간제", r"기간직",
                 r"임시직", r"임시\s*근로", r"단기\s*(계약|근로|직)", r"촉탁", r"위촉직",
                 r"무기\s*계약", r"준\s*정규직", r"비정규직"]),
    ("대체직", [r"산전\s*후", r"출산\s*대체", r"육아\s*휴직\s*대체", r"대체직"]),
    ("파트타임·시간제", [r"파트\s*타임", r"파트\s*타이머", r"시간제", r"시간\s*선택제", r"단시간",
                    r"아르바이트", r"\balba\b", r"\bPT\b", r"주말\s*및\s*휴일\s*근무"]),
    ("보조·지원직", [r"사무\s*지원직", r"사무\s*보조", r"업무\s*보조", r"영업\s*보조",
                 r"단순\s*보조", r"보조\s*인력", r"지원\s*인력"]),
    ("퇴직자 재채용", [r"퇴직\s*직원\s*재채용", r"퇴직자\s*재채용"]),
    ("비정규 인턴", [r"체험형\s*인턴", r"인턴십", r"인턴\s*근로"]),
]
CONTRACT_RULES = [(label, re.compile("|".join(pats), re.I)) for label, pats in CONTRACT_RULES]
KEEP_OVERRIDE_RE = re.compile(r"채용\s*연계형|정규직\s*전환", re.I)
NONJOB_RE = re.compile(r"홍보\s*대사|서포터즈|기자단|모니터\s*단|명예\s*시민", re.I)


def contract_reason(*texts: str) -> str | None:
    """비정규 계약직이면 사유 라벨, 정규직이면 None."""
    text = " ".join(t for t in texts if t)
    if not text:
        return None
    if KEEP_OVERRIDE_RE.search(text):
        return None
    for label, rx in CONTRACT_RULES:
        if rx.search(text):
            return label
    return None


def is_nonjob(title: str) -> bool:
    """채용이 아닌 모집(홍보대사·서포터즈 등)인지."""
    return bool(NONJOB_RE.search(title or ""))


# ── 채용구분 정규화 ──────────────────────────────────────────────────────────
def norm_category(*raws: str) -> str:
    """여러 표기(태그·구분·제목)에서 채용구분 하나를 골라 정규화한다.

    남는 공고는 정규직 채용뿐이므로 구분도 정규직 기준으로만 나눈다.
    (계약직·파트타임·인턴은 수집 단계에서 걸러져 화면에 오지 않는다.)
    """
    text = " ".join(r for r in raws if r).lower()
    rules = [
        (("채용연계형",), "채용연계형"),
        (("공개채용", "공채"), "공채"),
        (("신입",), "신입"),
        (("경력", "career", "전문직무", "전문인력"), "경력"),
        (("정규직",), "정규직"),
        (("무관",), "무관"),
    ]
    for keys, label in rules:
        if any(k in text for k in keys):
            return label
    return "기타"


# ── 소스 정의 ────────────────────────────────────────────────────────────────
INSTITUTIONS = [
    # id, 기관명, 업권, 그룹, 배지, 대표색, 로고(저장소 로컬 번들)
    {"id": "kb", "name": "KB국민은행", "sector": "bank", "group": "commercial",
     "badge": "KB", "color": "#ffb800", "order": 1, "logo": "assets/logos/kb.svg"},
    {"id": "shinhan", "name": "신한은행", "sector": "bank", "group": "commercial",
     "badge": "신한", "color": "#0046ff", "order": 2, "logo": "assets/logos/shinhan.png"},
    {"id": "hana", "name": "하나은행", "sector": "bank", "group": "commercial",
     "badge": "하나", "color": "#008485", "order": 3, "logo": "assets/logos/hana.svg"},
    {"id": "woori", "name": "우리은행", "sector": "bank", "group": "commercial",
     "badge": "우리", "color": "#0067ac", "order": 4, "logo": "assets/logos/woori.png"},
    {"id": "nh", "name": "NH농협은행", "sector": "bank", "group": "commercial",
     "badge": "NH", "color": "#00a05b", "order": 5, "logo": "assets/logos/nh.png"},
    {"id": "im", "name": "iM뱅크", "sector": "bank", "group": "commercial",
     "badge": "iM", "color": "#0f4c9a", "order": 6, "logo": "assets/logos/im.png"},
    {"id": "busan", "name": "BNK부산은행", "sector": "bank", "group": "regional",
     "badge": "부산", "color": "#d6001c", "order": 7, "logo": "assets/logos/busan.png"},
    {"id": "kn", "name": "BNK경남은행", "sector": "bank", "group": "regional",
     "badge": "경남", "color": "#b5121b", "order": 8, "logo": "assets/logos/kn.png"},
    {"id": "jb", "name": "JB전북은행", "sector": "bank", "group": "regional",
     "badge": "전북", "color": "#1b3f7a", "order": 9, "logo": "assets/logos/jb.png"},
    {"id": "kj", "name": "JB광주은행", "sector": "bank", "group": "regional",
     "badge": "광주", "color": "#11337a", "order": 10, "logo": "assets/logos/kj.png"},
    {"id": "jeju", "name": "제주은행", "sector": "bank", "group": "regional",
     "badge": "제주", "color": "#0b5cd5", "order": 11, "logo": "assets/logos/jeju.png"},
    {"id": "kdb", "name": "KDB산업은행", "sector": "bank", "group": "policy",
     "badge": "KDB", "color": "#003a70", "order": 12, "logo": "assets/logos/kdb.png"},
    {"id": "ibk", "name": "IBK기업은행", "sector": "bank", "group": "policy",
     "badge": "IBK", "color": "#0055a2", "order": 13, "logo": "assets/logos/ibk.svg"},
    {"id": "kexim", "name": "한국수출입은행", "sector": "bank", "group": "policy",
     "badge": "수은", "color": "#0b5aa5", "order": 14, "logo": "assets/logos/kexim.png"},
    {"id": "kbank", "name": "케이뱅크", "sector": "bank", "group": "internet",
     "badge": "K", "color": "#e6007e", "order": 15, "logo": "assets/logos/kbank.svg"},
    {"id": "kakao", "name": "카카오뱅크", "sector": "bank", "group": "internet",
     "badge": "kakao", "color": "#fee500", "order": 16, "logo": "assets/logos/kakao.svg"},
    {"id": "toss", "name": "토스뱅크", "sector": "bank", "group": "internet",
     "badge": "toss", "color": "#3182f6", "order": 17, "logo": "assets/logos/toss.png"},
    {"id": "nhhq", "name": "농협중앙회", "sector": "mutual", "group": "mutual_hq",
     "badge": "농협", "color": "#00a05b", "order": 18, "logo": "assets/logos/nhhq.png"},
    {"id": "suhyup", "name": "수협중앙회", "sector": "mutual", "group": "mutual_hq",
     "badge": "수협", "color": "#1c4fa1", "order": 19, "logo": "assets/logos/suhyup.svg"},
    {"id": "shinhyup", "name": "신협중앙회", "sector": "mutual", "group": "mutual_hq",
     "badge": "신협", "color": "#0073cf", "order": 20, "logo": "assets/logos/shinhyup.svg"},
    {"id": "nfcf", "name": "산림조합중앙회", "sector": "mutual", "group": "mutual_hq",
     "badge": "산림", "color": "#2e7d32", "order": 21, "logo": "assets/logos/nfcf.png"},
    {"id": "kfb", "name": "은행연합회", "sector": "association", "group": "association",
     "badge": "은행", "color": "#4e5968", "order": 22, "logo": "assets/logos/kfb.png"},
    {"id": "coop_local", "name": "지역 농·축협", "sector": "mutual", "group": "mutual_local",
     "badge": "농협", "color": "#00a05b", "order": 23, "logo": "assets/logos/coop_local.png"},
    {"id": "shinhyup_local", "name": "지역 신협(공동채용)", "sector": "mutual",
     "group": "mutual_local", "badge": "신협", "color": "#0073cf", "order": 24,
     "logo": "assets/logos/shinhyup.svg"},
    {"id": "nfcf_local", "name": "지역 산림조합", "sector": "mutual",
     "group": "mutual_local", "badge": "산림", "color": "#2e7d32", "order": 25,
     "logo": "assets/logos/nfcf.png"},
]
INST_BY_ID = {i["id"]: i for i in INSTITUTIONS}


def inst_meta(inst_id: str) -> dict:
    i = INST_BY_ID[inst_id]
    return {"institution": i["name"], "sector": i["sector"], "group": i["group"],
            "institution_id": inst_id}


def make_job(source_id: str, inst_id: str, jid: str, title: str, *,
             category: str = "", region: str = "", start: dt.date | None = None,
             end: dt.date | None = None, posted: dt.date | None = None,
             url: str = "", extra: dict | None = None) -> dict:
    """공고 하나를 공통 스키마로 만든다."""
    if end and end >= TODAY:
        kind = "deadline"
    elif posted or start:
        kind = "posted"
    else:
        kind = "rolling"
    job = {
        "id": f"{source_id}-{jid}",
        "title": clean(title),
        "category": category or "기타",
        "region": clean(region),
        "start_date": iso(start),
        "end_date": iso(end),
        "posted_date": iso(posted or start),
        "date_kind": kind,
        "url": url,
        "source_id": source_id,
        "updated_at": NOW.strftime("%Y-%m-%dT%H:%M:%S+09:00"),
        **inst_meta(inst_id),
    }
    if extra:
        job.update(extra)
    return job


# ── 1) 인크루트 (KB국민은행 · 우리은행) ───────────────────────────────────────
INC_RE = re.compile(
    r'<a href="(//recruit\.incruit\.com/[^"]+/job/(\d+))">\s*'
    r'<strong class="title">(.*?)</strong>\s*'
    r'<span class="day"><strong>접수시간</strong> <em>(.*?)</em>', re.S)


def collect_incruit(source_id: str, inst_id: str, path: str) -> dict:
    html = http_get(f"https://recruit.incruit.com/{path}/job/")
    items = INC_RE.findall(html)
    jobs, excluded, closed = [], 0, 0
    for _href, jid, title, period in items:
        title = clean(title)
        period = clean(period)
        if is_pool(title):
            excluded += 1
            continue
        start = parse_dot_date(period.split("~")[0])
        end = parse_dot_date(period.split("~")[1]) if "~" in period else None
        if "접수마감" in period or (end and end < TODAY):
            closed += 1
            continue
        url = f"https://recruit.incruit.com/{path}/job/{jid}"
        jobs.append(make_job(source_id, inst_id, jid, title,
                             category=norm_category(title), start=start, end=end,
                             url=url))
    return {"jobs": jobs, "scanned": len(items), "excluded_pool": excluded,
            "closed": closed}


# ── 2) 하나은행 (hanabankhr.career.co.kr) ────────────────────────────────────
HANA_RE = re.compile(
    r"<td class=\"sub\"><a href='\./jobs_view_m\.asp\?ID=(\d+)'>(.*?)</a></td>\s*"
    r"<td>([\d/]+)</td>\s*<td>([\d/]+)</td>\s*"
    r"<td>\s*<span class=(\w+)>([^<]+)</span>", re.S)


def collect_hana(source_id: str, inst_id: str, max_pages: int = 20) -> dict:
    jobs, excluded, closed, scanned = [], 0, 0, 0
    for page in range(1, max_pages + 1):
        try:
            html = http_get(f"http://hanabankhr.career.co.kr/jobs/Default.asp?page={page}",
                            cs="euc-kr", tries=2)
        except Exception:  # noqa: BLE001  (마지막 페이지를 넘기면 500)
            break
        rows = HANA_RE.findall(html)
        if not rows:
            break
        scanned += len(rows)
        for jid, title, start_s, end_s, _cls, status in rows:
            title = clean(title)
            if is_pool(title):
                excluded += 1
                continue
            start, end = parse_dot_date(start_s), parse_dot_date(end_s)
            if status.strip() == "접수마감" or (end and end < TODAY):
                closed += 1
                continue
            url = f"http://hanabankhr.career.co.kr/jobs/jobs_view_m.asp?ID={jid}"
            jobs.append(make_job(source_id, inst_id, jid, title,
                                 category=norm_category(title), start=start, end=end,
                                 url=url))
        time.sleep(0.4)
    return {"jobs": jobs, "scanned": scanned, "excluded_pool": excluded,
            "closed": closed}


# ── 3) Recruiter API (신한 · iM · 케이뱅크 · 은행연합회) ───────────────────────
RECRUITER_API = "https://api-recruiter.recruiter.co.kr"
RECRUITER_SITES = {
    "shinhan": "shinhan.recruiter.co.kr",
    "im": "im.recruiter.co.kr",
    "kbank": "kbank.recruiter.co.kr",
    "kfb": "kfbrecruit.recruiter.co.kr",
}
CAREER_TYPE = {"NEW": "신입", "CAREER": "경력", "ANY": "무관"}
RECRUITER_DETAIL = RECRUITER_API + "/position/v2/jobflex/{sn}"
# 목록에는 고용형태가 없고 상세(jobDescription)에만 적히는 경우가 있어 상세에서 한 줄을 뽑는다.
#   예) "■ 근무조건 - 채용형태 : 계약직(사무원) - 근무기간 : 1년" → "계약직(사무원) - 근무기간 : 1년"
EMP_LINE_RE = re.compile(r"(?:채용\s*형태|고용\s*형태)\s*[:：]\s*([^\n]{0,24})")


def recruiter_employment(prefix: str, sn) -> str:
    """Recruiter 상세에서 고용형태 한 줄을 골라 낸다(없으면 빈 문자열)."""
    try:
        d = http_get_json(RECRUITER_DETAIL.format(sn=sn),
                          headers={"prefix": prefix, "Origin": f"https://{prefix}",
                                   "Referer": f"https://{prefix}/"})
    except Exception:  # noqa: BLE001
        return ""
    desc = clean(d.get("jobDescription") or "")
    m = EMP_LINE_RE.search(desc)
    return m.group(1).strip() if m else ""


def collect_recruiter(source_id: str, inst_id: str, prefix: str,
                      max_pages: int = 10, check_employment: bool = True) -> dict:
    headers = {"prefix": prefix, "Origin": f"https://{prefix}",
               "Referer": f"https://{prefix}/"}
    jobs, excluded, closed, scanned = [], 0, 0, 0
    emp_excluded, emp_reasons, emp_samples = 0, {}, []
    page = 1
    while page <= max_pages:
        data = http_post_json(RECRUITER_API + "/position/v1/jobflex",
                              {"pageableRq": {"page": page, "size": 100},
                               "filter": {}}, headers=headers)
        items = data.get("list", [])
        scanned += len(items)
        for it in items:
            title = it.get("title", "")
            if is_pool(title):
                excluded += 1
                continue
            start = parse_dot_date(it.get("startDateTime") or "")
            end = parse_dot_date(it.get("endDateTime") or "")
            if it.get("submissionStatus") != "IN_SUBMISSION" or (end and end < TODAY):
                closed += 1
                continue
            sn = it.get("positionSn")
            employment = ""
            if check_employment:
                employment = recruiter_employment(prefix, sn)
                if employment:
                    reason_emp = contract_reason(employment)
                    if reason_emp:
                        emp_excluded += 1
                        emp_reasons[reason_emp] = emp_reasons.get(reason_emp, 0) + 1
                        if len(emp_samples) < 3:
                            emp_samples.append(f"{clean(title)[:50]} ({employment})")
                        time.sleep(0.2)
                        continue
                time.sleep(0.2)
            tags = " ".join(t.get("tagName", "") for t in it.get("tagList", []) or [])
            cat_raw = it.get("classificationCode") or ""
            career = CAREER_TYPE.get(it.get("careerType") or "", "")
            category_candidates = [cat_raw]
            if career:
                category_candidates.append(career)
            category_candidates.append(tags)
            category = norm_category(*category_candidates)
            jobs.append(make_job(source_id, inst_id, str(sn), title,
                                 category=category, start=start, end=end,
                                 url=f"https://{prefix}/career/jobs/{sn}",
                                 extra={"employment": employment} if employment else None))
        pg = data.get("pagination") or {}
        if page >= int(pg.get("totalPages") or 1):
            break
        page += 1
    return {"jobs": jobs, "scanned": scanned, "excluded_pool": excluded,
            "closed": closed, "employment_excluded": emp_excluded,
            "employment_reasons": emp_reasons, "employment_samples": emp_samples}


# ── 4) 카카오뱅크 (recruit.kakaobank.com) ───────────────────────────────────
def collect_kakao(source_id: str, inst_id: str, max_pages: int = 20) -> dict:
    jobs, excluded, closed, scanned = [], 0, 0, 0
    page = 1
    while page <= max_pages:
        data = http_post_json("https://recruit.kakaobank.com/api/notices/search",
                              {"pageNumber": page, "pageSize": 20},
                              headers={"Origin": "https://recruit.kakaobank.com",
                                       "Referer": "https://recruit.kakaobank.com/jobs"})
        items = data.get("list", [])
        scanned += len(items)
        for it in items:
            title = it.get("recruitNoticeName", "")
            if is_pool(title):
                excluded += 1
                continue
            start = parse_dot_date(it.get("receiveStartDatetime") or "")
            end = parse_dot_date(it.get("receiveEndDatetime") or "")
            if end and end < TODAY:
                closed += 1
                continue
            sn = it.get("recruitNoticeSn")
            url = it.get("recruitNoticeUrl") or ""
            if url and not url.startswith("http"):
                url = "https://" + url
            cat = norm_category(it.get("recruitClassName") or "",
                                it.get("recruitTypeName") or "", title)
            jobs.append(make_job(source_id, inst_id, str(sn),
                                 title, category=cat, start=start, end=end, url=url))
        pg = data.get("paging") or {}
        if page >= int(pg.get("totalPages") or 1):
            break
        page += 1
    return {"jobs": jobs, "scanned": scanned, "excluded_pool": excluded,
            "closed": closed}


# ── 5) 토스뱅크 (toss.im/career) ────────────────────────────────────────────
TOSS_CATEGORIES = ["engineering", "data", "security", "product", "design",
                   "marketing", "customer", "people", "business", "domain", "legal"]
TOSS_ROW_RE = re.compile(
    r'<a [^>]*href="(/career/job-detail\?job_id=(\d+)[^"]*)"[^>]*>(.*?)</a>', re.S)
TOSS_MONTH_DAY = re.compile(r"(\d{4})년\s*(\d{1,2})월\s*(\d{1,2})일")
TOSS_MONTH_DAY2 = re.compile(r"(?<!\d)(\d{1,2})월\s*(\d{1,2})일\s*\(?[월화수목금토일]?\)?\s*(?:에|까지)?\s*마감")


def toss_deadline(job_id: str) -> dt.date | None:
    """상세 페이지 산문에서 마감일을 찾는다(없으면 None)."""
    try:
        html = http_get(f"https://toss.im/career/job-detail?job_id={job_id}",
                        tries=2, timeout=30)
    except Exception:  # noqa: BLE001
        return None
    text = clean(html)
    m = TOSS_MONTH_DAY.search(text)
    if m:
        try:
            return dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        except ValueError:
            pass
    m = TOSS_MONTH_DAY2.search(text)
    if m:
        month, day = int(m.group(1)), int(m.group(2))
        year = TODAY.year
        try:
            d = dt.date(year, month, day)
        except ValueError:
            return None
        if d < TODAY - dt.timedelta(days=30):
            d = dt.date(year + 1, month, day)
        return d
    return None


def collect_toss(source_id: str, inst_id: str) -> dict:
    seen: dict[str, dict] = {}
    for cat in TOSS_CATEGORIES:
        try:
            html = http_get(f"https://toss.im/career/jobs?job_category={cat}")
        except Exception:  # noqa: BLE001
            continue
        for href, jid, inner in TOSS_ROW_RE.findall(html):
            href = htmllib.unescape(href)
            q = urllib.parse.parse_qs(urllib.parse.urlparse(href).query)
            company = (q.get("company") or [""])[0]
            if company != "토스뱅크":
                continue
            title = re.split(r"<", inner)[0].strip()
            if not title:
                pm = re.search(r"<p[^>]*>(.*?)</p>", inner, re.S)
                title = clean(pm.group(1)) if pm else ""
            # 카드 오른쪽에 붙는 배지 글자(이벤트)는 제목이 아니다
            title = re.sub(r"\s*이벤트$", "", title).strip()
            if not title or jid in seen:
                continue
            seen[jid] = {"title": title, "href": href, "category": cat}
        time.sleep(0.3)

    jobs, excluded = [], 0
    cat_label = {"engineering": "엔지니어링", "data": "AI·데이터", "security": "보안",
                 "product": "프로덕트", "design": "디자인", "marketing": "마케팅",
                 "customer": "고객서비스", "people": "경영지원", "business": "사업",
                 "domain": "도메인", "legal": "법무"}
    for jid, info in seen.items():
        if is_pool(info["title"]):
            excluded += 1
            continue
        end = toss_deadline(jid)
        jobs.append(make_job(
            source_id, inst_id, jid, info["title"],
            category=norm_category(info["title"]),
            end=end, posted=None if end else None,
            url=f"https://toss.im/career/job-detail?job_id={jid}",
            extra={"role": cat_label.get(info["category"], info["category"])}))
    return {"jobs": jobs, "scanned": len(seen), "excluded_pool": excluded,
            "closed": 0}


# ── 6) 범농협 (with.nonghyup.com) — NH농협은행 · 농협중앙회 · 지역 농·축협 ────
NH_LIST = "https://with.nonghyup.com/jbnf/jbnfLst.do"
NH_DETAIL = "https://with.nonghyup.com/jbnf/jbnfDtl.do"
NH_ROW_RE = re.compile(r"<tr>(.*?)</tr>", re.S)
NH_SEQ_RE = re.compile(r"fn_jbnfDtl\('(\d+)'\)\">(.*?)</a>", re.S)
NH_DATE_RE = re.compile(r"(\d{4}-\d{2}-\d{2})\s*~\s*(\d{4}-\d{2}-\d{2})")
NH_ASSOC = ("농협중앙회",)


class NHSession:
    def __init__(self) -> None:
        cj = http.cookiejar.CookieJar()
        self.op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
        self.op.addheaders = [("User-Agent", UA),
                              ("Accept-Language", "ko-KR,ko;q=0.9")]

    def post(self, data: dict) -> str:
        body = urllib.parse.urlencode(data).encode()
        last = None
        for i in range(3):
            try:
                req = urllib.request.Request(NH_LIST, data=body,
                                             headers={"Referer": NH_LIST})
                with self.op.open(req, timeout=60) as r:
                    return r.read().decode("utf-8", "replace")
            except Exception as e:  # noqa: BLE001
                last = e
                time.sleep(2 * (i + 1))
        raise RuntimeError(f"범농협 목록 실패 ({last})")

    def detail(self, seq: str) -> str:
        url = NH_DETAIL + "?jbnfSqno=" + urllib.parse.quote(seq)
        req = urllib.request.Request(url, headers={"Referer": NH_LIST})
        with self.op.open(req, timeout=60) as r:
            return r.read().decode("utf-8", "replace")


def nh_parse_list(html: str) -> list[dict]:
    try:
        tbody = html.split("<tbody>")[1].split("</tbody>")[0]
    except IndexError:
        return []
    out = []
    for tr in NH_ROW_RE.findall(tbody):
        m = NH_SEQ_RE.search(tr)
        if not m:
            continue
        tds = re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)
        cat = ""
        cm = re.search(r'<i class="icon_txt[^"]*"[^>]*>(.*?)</i>', tr, re.S)
        if cm:
            cat = clean(cm.group(1))
        period = clean(tds[-1]) if tds else ""
        dm = NH_DATE_RE.search(period)
        out.append({
            "id": m.group(1),
            "title": clean(m.group(2)),
            "corp": clean(tds[2]) if len(tds) > 2 else "",
            "category": cat,
            "region": clean(tds[3]) if len(tds) > 3 else "",
            "office": clean(tds[4]) if len(tds) > 4 else "",
            "start": dm.group(1) if dm else "",
            "end": dm.group(2) if dm else "",
        })
    return out


def nh_total_pages(html: str) -> int:
    m = re.search(r"fn_egov_link_page\((\d+)\); return false;\"><span>마지막 페이지로",
                  html)
    return int(m.group(1)) if m else 1


NH_CACHE = os.path.join(DATA, ".nh_cache")


def nh_cache_day() -> str:
    """오늘 자 캐시만 쓴다(하루 지난 목록은 버린다)."""
    stamp = os.path.join(NH_CACHE, "day.txt")
    try:
        with open(stamp, encoding="utf-8") as f:
            day = f.read().strip()
    except OSError:
        day = ""
    if day != TODAY.isoformat():
        if os.path.isdir(NH_CACHE):
            for name in os.listdir(NH_CACHE):
                try:
                    os.remove(os.path.join(NH_CACHE, name))
                except OSError:
                    pass
        os.makedirs(NH_CACHE, exist_ok=True)
        with open(stamp, "w", encoding="utf-8") as f:
            f.write(TODAY.isoformat())
    return NH_CACHE


def nh_cached_page(page: int) -> str | None:
    path = os.path.join(nh_cache_day(), f"p{page:03d}.html")
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return f.read()
    return None


def nh_store_page(page: int, html: str) -> None:
    with open(os.path.join(nh_cache_day(), f"p{page:03d}.html"), "w",
              encoding="utf-8") as f:
        f.write(html)


def collect_nh(max_pages: int = 200, budget: float = 1200.0) -> dict:
    """범농협 목록을 페이지 단위로 훑는다.

    범농협은 10건/페이지에 160여 페이지라 전부 받으면 8분 넘게 걸린다.
    그래서 페이지를 오늘 자 캐시(data/.nh_cache)에 쌓고, budget(초) 안에서 받을 수 있는
    만큼만 받는다. 다 못 받으면 partial=True 로 알리고 다음 실행이 이어받는다.
    """
    started = time.time()
    cached_first = nh_cached_page(1)
    jobs, scanned, excluded, closed, skipped = [], 0, 0, 0, 0
    buckets = {"nh": [], "nhhq": [], "coop_local": []}
    ses = NHSession()
    pages_done, pages, partial = 0, 0, False
    page = 1
    while page <= max_pages:
        html = nh_cached_page(page)
        if html is None:
            if time.time() - started > budget:
                partial = True
                break
            html = ses.post({"pageIndex": str(page)})
            nh_store_page(page, html)
        if page == 1:
            pages = min(nh_total_pages(html), max_pages)
        pages_done += 1
        for r in nh_parse_list(html):
            scanned += 1
            corp = r["corp"]
            if corp == "NH농협은행":
                buckets["nh"].append(r)
            elif corp in NH_ASSOC:
                buckets["nhhq"].append(r)
            elif corp in ("농·축협", "농협", "축협"):
                buckets["coop_local"].append(r)
            else:
                skipped += 1
        if page % 10 == 0:
            print(f"    범농협 {page}/{pages or '?'} 페이지 … ({round(time.time() - started)}초)",
                  flush=True)
        page += 1
        if pages and page > pages:
            break
    if pages and pages_done < pages:
        partial = True
        print(f"    범농협 {pages_done}/{pages} 페이지 수집 — 남은 페이지는 다음 실행이 이어받습니다",
              flush=True)

    for inst_id, rows in buckets.items():
        for r in rows:
            if is_pool(r["title"]):
                excluded += 1
                continue
            end = parse_dot_date(r["end"])
            start = parse_dot_date(r["start"])
            if end and end < TODAY:
                closed += 1
                continue
            src = {"nh": "nh", "nhhq": "nhhq", "coop_local": "nh_coop"}[inst_id]
            jobs.append(make_job(
                src, inst_id, r["id"], r["title"],
                category=norm_category(r["category"], r["title"]),
                region=r["region"], start=start, end=end,
                url=f"{NH_DETAIL}?jbnfSqno={r['id']}",
                extra={"office": r["office"], "category_raw": r["category"]}))
    return {"jobs": jobs, "scanned": scanned, "excluded_pool": excluded,
            "closed": closed, "skipped_other": skipped, "pages": pages,
            "pages_done": pages_done, "partial": partial}


# ── 7) 게시판형 (수협중앙회 · 신협중앙회/공동채용 · 산림조합) ─────────────────
def board_item(source_id: str, inst_id: str, jid: str, title: str, posted: dt.date | None,
               url: str, region: str = "", office: str = "") -> dict:
    return make_job(source_id, inst_id, jid, title,
                    category=norm_category(title), region=region, posted=posted,
                    start=posted, url=url, extra={"office": office})


def collect_suhyup(source_id: str = "suhyup", inst_id: str = "suhyup",
                   max_pages: int = 2) -> dict:
    jobs, excluded, scanned = [], 0, 0
    for page in range(1, max_pages + 1):
        url = "https://www.suhyup.co.kr/suhyup/221/subview.do"
        if page > 1:
            url += f"?page={page}"
        html = http_get(url)
        rows = re.findall(r'<tr id="artclRows_\d+_(\d+)"[^>]*>(.*?)</tr>', html, re.S)
        if not rows:
            break
        scanned += len(rows)
        for aid, inner in rows:
            tds = [clean(t) for t in re.findall(r"<td[^>]*>(.*?)</td>", inner, re.S)]
            title = tds[1] if len(tds) > 1 else ""
            if not title:
                continue
            if is_pool(title):
                excluded += 1
                continue
            posted = parse_dot_date(tds[2]) if len(tds) > 2 else None
            if posted and posted < TODAY - dt.timedelta(days=180):
                continue
            jobs.append(board_item(source_id, inst_id, aid, title, posted,
                                   f"https://www.suhyup.co.kr/bbs/suhyup/70/{aid}/artclView.do"))
        time.sleep(0.4)
    return {"jobs": jobs, "scanned": scanned, "excluded_pool": excluded, "closed": 0}


CU_BOARDS = [
    ("shinhyup", "shinhyup", "1012", "100072"),
    ("shinhyup_local", "shinhyup_local", "1070", "100074"),
]


def collect_cu(source_id: str, inst_id: str, bbs: str, mi: str) -> dict:
    html = http_get(f"https://cu.co.kr/cu/na/ntt/selectNttList.do?bbsId={bbs}&mi={mi}")
    rows = re.findall(r'<tr[^>]*>(.*?)</tr>', html, re.S)
    jobs, excluded, scanned = [], 0, 0
    for tr in rows:
        m = re.search(r'selectNttInfo\.do\?[^"\']*?nttSn=(\d+)', tr)
        if not m:
            continue
        link = re.search(r'>([^<>]{2,200})</a>', tr)
        title = clean(link.group(1)) if link else ""
        if not title:
            continue
        scanned += 1
        if is_pool(title):
            excluded += 1
            continue
        posted = None
        for d in re.findall(r"\d{4}[.\-/]\d{2}[.\-/]\d{2}", tr):
            posted = parse_dot_date(d)
            if posted:
                break
        if posted and posted < TODAY - dt.timedelta(days=400):
            continue
        jobs.append(board_item(source_id, inst_id, m.group(1), title, posted,
                               f"https://cu.co.kr/cu/na/ntt/selectNttInfo.do?nttSn={m.group(1)}&mi={mi}"))
    return {"jobs": jobs, "scanned": scanned, "excluded_pool": excluded, "closed": 0}


def collect_nfcf(source_id: str = "nfcf", max_pages: int = 2) -> dict:
    jobs, excluded, scanned = [], 0, 0
    for page in range(1, max_pages + 1):
        html = http_get("https://www.nfcf.or.kr/forest/user.tdf?a=user.board.BoardApp"
                        f"&c=2001&board_id=GPB_RECRUIT&mc=KOR_RCT_NTC&pg={page}",
                        cs="euc-kr", tries=4)
        rows = re.findall(r"<tr>(.*?)</tr>", html, re.S)
        if not rows:
            break
        for tr in rows:
            m = re.search(r"seq=(\d+)", tr)
            if not m:
                continue
            link = re.search(r'>([^<>]{2,200})</a>', tr)
            title = clean(link.group(1)) if link else ""
            if not title:
                continue
            scanned += 1
            tds = [clean(t) for t in re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)]
            office = tds[2] if len(tds) > 2 else ""
            posted = parse_dot_date(tds[3]) if len(tds) > 3 else None
            if is_pool(title):
                excluded += 1
                continue
            if posted and posted < TODAY - dt.timedelta(days=180):
                continue
            inst_id = "nfcf" if "산림조합중앙회" in title else "nfcf_local"
            jobs.append(board_item(source_id if inst_id == "nfcf" else "nfcf_local",
                                   inst_id, m.group(1), title, posted,
                                   "https://www.nfcf.or.kr/forest/user.tdf?a=user.board.BoardApp"
                                   f"&c=2002&d=&board_id=GPB_RECRUIT&mc=KOR_RCT_NTC"
                                   f"&ctx=&skin=&seq={m.group(1)}&search_cons_with_keyword="
                                   "&search_cons_without_keyword=&clobs=&sel_basic=&searchVal="
                                   "&cp=1&pg=1&basic=&isSearch=",
                                   office=office))
        time.sleep(0.4)
    return {"jobs": jobs, "scanned": scanned, "excluded_pool": excluded, "closed": 0}


# ── 8) 국책은행 인크루트 채용 사이트 (KDB산업은행 · IBK기업은행 · 한국수출입은행) ──
# 세 기관 모두 '인크루트 프로젝트형' 채용 사이트를 공식 채용 홈페이지로 쓴다.
#   · 홈(/)·목록(/hire/hirelist.asp)·상세(viewhire.asp?projectid=N) 세 화면만 읽으면 되고,
#     접수기간은 홈 카드(case_date) 또는 상세의 '접수기간 : …' 줄에서 얻는다.
#   · 상세 페이지가 비어 있는 메뉴 링크(구 프로젝트)는 공고로 보지 않고 건너뛴다.
INC_POLICY_SITES = {
    "kdb": "https://kdb.incruit.com",
    "ibk": "https://ibk.incruit.com",
    "kexim": "https://koreaexim.incruit.com",
}
META_REFRESH_RE = re.compile(
    r'<meta[^>]+http-equiv=["\']?refresh["\']?[^>]*content=["\'][^;"\']*;\s*url=([^"\']+)', re.I)
INC_ANCHOR_RE = re.compile(
    r'<a\b[^>]*href="([^"]*viewhire\.asp\?projectid=(\d+)[^"]*)"[^>]*>(.*?)</a>', re.S | re.I)
RECEIPT_TIT_RE = re.compile(r'<p[^>]*class="[^"]*receipt_tit[^"]*"[^>]*>(.*?)</p>', re.S | re.I)
CASE_T_RE = re.compile(r'<span[^>]*class="[^"]*case_t[^"]*"[^>]*>(.*?)</span>', re.S | re.I)
CASE_DATE_RE = re.compile(r'<span[^>]*class="[^"]*case_date[^"]*"[^>]*>(.*?)</span>', re.S | re.I)
_DATE_SEP = r"\s*(?:[~∼〜\-–]|부터)\s*"
_DATE_WDAY = r"\s*\([^)]{1,3}\)?"
_DATE_GAP = r".{0,40}?"
PERIOD_RANGES = [
    re.compile(r"(\d{4})-(\d{1,2})-(\d{1,2})" + _DATE_SEP + r"(\d{4})-(\d{1,2})-(\d{1,2})"),
    re.compile(r"(\d{4})\s*\.\s*(\d{1,2})\s*\.\s*(\d{1,2})\s*\.?" + _DATE_WDAY + _DATE_GAP
               + _DATE_SEP + r"(?:(\d{4})\s*\.\s*)?(\d{1,2})\s*\.\s*(\d{1,2})\s*\."),
    re.compile(r"[’'‘]?\s*(\d{2,4})\s*\.\s*(\d{1,2})\s*\.\s*(\d{1,2})\s*\.?" + _DATE_WDAY + _DATE_GAP
               + _DATE_SEP + r"[’'‘]?\s*(\d{2,4})\s*\.\s*(\d{1,2})\s*\.\s*(\d{1,2})\s*\."),
    re.compile(r"[’'‘]?\s*(\d{2,4})\s*\.\s*(\d{1,2})\s*\.\s*(\d{1,2})\s*\.?" + _DATE_WDAY
               + _DATE_SEP + r"(\d{1,2})\s*\.\s*(\d{1,2})\s*\."),
]
PERIOD_KEYS_RE = re.compile(
    r"(?:접수\s*기간|서류\s*접수|원서\s*접수|지원서\s*접수|입행\s*지원서\s*접수)\s*[:：]?\s*")


class IncruitSite:
    """인크루트 프로젝트형 사이트 — 세션 쿠키를 유지하며 EUC-KR 페이지를 읽는다."""

    def __init__(self, host: str) -> None:
        self.host = host
        cj = http.cookiejar.CookieJar()
        self.op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
        self.op.addheaders = [("User-Agent", UA),
                              ("Accept-Language", "ko-KR,ko;q=0.9"),
                              ("Accept-Encoding", "gzip")]

    def _open(self, url: str, timeout: int) -> str:
        with self.op.open(url, timeout=timeout) as r:
            raw = r.read()
            final = r.geturl()
            if r.headers.get("Content-Encoding") == "gzip":
                raw = gzip.decompress(raw)
        return final, raw.decode("euc-kr", "replace")

    def get(self, url: str, tries: int = 3, timeout: int = 45) -> str:
        """GET. 메타 리프레시(<meta refresh>) 안내 페이지는 한 번 따라간다."""
        last: Exception | None = None
        for i in range(tries):
            try:
                final, text = self._open(url, timeout)
                m = META_REFRESH_RE.search(text)
                if m and len(text) < 3000:
                    nxt = urllib.parse.urljoin(final, htmllib.unescape(m.group(1)))
                    _, text = self._open(nxt, timeout)
                return text
            except Exception as e:  # noqa: BLE001
                last = e
                time.sleep(1.5 * (i + 1))
        raise RuntimeError(f"GET 실패: {url} ({last})")


def period_range(text: str, anchored: bool = False) -> tuple[dt.date | None, dt.date | None]:
    """'접수기간 : 2026. 8. 31.(월) ∼ 9. 14.(월)' 같은 표기에서 시작·마감일을 뽑는다.

    네이버·기관마다 연도 생략·요일 삽입·2자리 연도 표기가 섞여 있어 패턴을 여러 개 둔다.
    끝 연도가 없고 시작보다 앞서면 해를 넘긴 공고로 본다(12월 접수 → 1월 마감).
    """
    text = clean(text or "")
    if anchored:
        for m in PERIOD_KEYS_RE.finditer(text):
            s, e = period_range(text[m.end():m.end() + 100])
            if s and e:
                return s, e
    for i, rx in enumerate(PERIOD_RANGES):
        m = rx.search(text)
        if not m:
            continue
        g = m.groups()
        try:
            if i == 0:
                return (dt.date(int(g[0]), int(g[1]), int(g[2])),
                        dt.date(int(g[3]), int(g[4]), int(g[5])))
            y1 = int(g[0]) + 2000 if int(g[0]) < 100 else int(g[0])
            start = dt.date(y1, int(g[1]), int(g[2]))
            if len(g) >= 6:
                y2 = (int(g[3]) + 2000 if int(g[3]) < 100 else int(g[3])) if g[3] else y1
                end = dt.date(y2, int(g[4]), int(g[5]))
            else:
                end = dt.date(y1, int(g[3]), int(g[4]))
            if end < start:
                end = dt.date(end.year + 1, end.month, end.day)
            return start, end
        except (TypeError, ValueError):
            continue
    return None, None


def incruit_projects(html: str) -> dict[str, dict]:
    """한 페이지에서 viewhire.asp?projectid=N 링크를 모아 제목·상태·접수기간을 뽑는다."""
    got: dict[str, dict] = {}
    for m in INC_ANCHOR_RE.finditer(html):
        href, pid, inner = m.group(1), m.group(2), m.group(3)
        title, status, period = "", "", ""
        mt = RECEIPT_TIT_RE.search(inner)
        if mt:
            title = clean(mt.group(1))
            ms, md = CASE_T_RE.search(inner), CASE_DATE_RE.search(inner)
            status = clean(ms.group(1)) if ms else ""
            period = clean(md.group(1)) if md else ""
        else:
            title = clean(inner)
        if not title:
            continue
        cur = got.setdefault(pid, {"id": pid, "href": href, "title": title,
                                   "status": status, "period": period})
        for k, v in (("title", title), ("status", status), ("period", period)):
            if v and not cur[k]:
                cur[k] = v
    return got


def collect_incruit_policy(source_id: str, inst_id: str, max_projects: int = 12) -> dict:
    """국책은행 인크루트 채용 사이트 — 홈·목록·상세에서 진행중 공고를 모은다."""
    host = INC_POLICY_SITES[source_id]
    site = IncruitSite(host)
    pages = [site.get(host + "/")]
    try:
        pages.append(site.get(host + "/hire/hirelist.asp"))
    except Exception:  # noqa: BLE001  (목록이 없거나 단일 공고로 넘어가는 사이트)
        pass

    projs: dict[str, dict] = {}
    for html in pages:
        for pid, p in incruit_projects(html).items():
            cur = projs.setdefault(pid, dict(p))
            for k in ("title", "period", "status", "href"):
                if not cur.get(k) and p.get(k):
                    cur[k] = p[k]

    jobs, excluded, closed, scanned = [], 0, 0, 0
    unknown = 0
    detail_error = 0
    for pid, p in list(projs.items())[:max_projects]:
        scanned += 1
        title = p["title"]
        start, end = period_range(p.get("period") or "")
        url = p["href"]
        if url.startswith("//"):
            url = "https:" + url
        elif url.startswith("/"):
            url = host + url
        elif not url.startswith("http"):
            url = host + "/hire/" + url
        if not end:
            # 홈 카드에 기간이 없으면 상세에서 '접수기간 : …' 을 찾는다
            try:
                detail = site.get(url)
            except Exception:  # noqa: BLE001  (상세 조회 실패는 건너뛰고 건수로 남긴다)
                detail = None
            if detail is None:
                detail_error += 1
                continue
            if len(detail) < 800:  # 메뉴 링크(지난 프로젝트) — 공고가 아니다
                unknown += 1
                continue
            start, end = period_range(detail, anchored=True)
            if not end:
                unknown += 1
                continue
        time.sleep(0.3)
        if is_pool(title):
            excluded += 1
            continue
        if ("마감" in (p.get("status") or "")) or end < TODAY:
            closed += 1
            continue
        jobs.append(make_job(source_id, inst_id, pid, title,
                             category=norm_category(title), start=start, end=end,
                             url=url))

    return {"jobs": jobs, "scanned": scanned, "excluded_pool": excluded,
            "closed": closed, "skipped_unknown": unknown,
            "detail_error": detail_error}


# ── 9) 알리오(공공기관 채용정보 시스템) — 국책은행 교차확인 ────────────────────
# 세 국책은행은 공고를 인크루트 채용 사이트 밖(기관 홈페이지·알리오)에도 올린다.
# 알리오는 기획재정부가 운영하는 공식 통합 채용정보로 고용형태(정규직/무기계약직/
# 비정규직/청년인턴)·등록일·마감일이 구조화되어 있어, 인크루트에서 놓친 정규직 공고를
# 보완한다. 이미 모은 공고와 제목이 겹치면 넣지 않는다.
ALIO_LIST = "https://job.alio.go.kr/recruit.do"
ALIO_TARGETS = {
    "kdb": {"keywords": ["한국산업은행", "산업은행"],
            "orgs": {"한국산업은행", "KDB산업은행"}},
    "ibk": {"keywords": ["기업은행"],
            "orgs": {"중소기업은행", "IBK기업은행", "기업은행"}},
    "kexim": {"keywords": ["한국수출입은행", "수출입은행"],
              "orgs": {"한국수출입은행", "수출입은행"}},
}
ALIO_TD_RE = re.compile(r"<td[^>]*>(.*?)</td>", re.S | re.I)
ALIO_ROW_RE = re.compile(r"<tr>(.*?)</tr>", re.S | re.I)
ALIO_IDX_RE = re.compile(r"recruitview\.do\?idx=(\d+)")
ALIO_DATE_RE = re.compile(r"(\d{2,4})\.(\d{1,2})\.(\d{1,2})")


def _norm_title(text: str) -> str:
    return re.sub(r"[\s()\[\]{}<>·\-–—~,./'\"「」『』]+", "", (text or "")).lower()


def _same_opening(a: str, b: str) -> bool:
    """제목이 사실상 같은 공고인지(한쪽이 다른 쪽을 포함하거나 글자 대부분이 겹침)."""
    na, nb = _norm_title(a), _norm_title(b)
    if not na or not nb:
        return False
    if na == nb or na in nb or nb in na:
        return True
    sa, sb = set(na), set(nb)
    return len(sa & sb) / max(1, min(len(sa), len(sb))) >= 0.85


def collect_alio(prior_jobs: list[dict], window_days: int = 120,
                 max_pages: int = 3) -> dict:
    """알리오에서 국책은행의 진행중 공고를 읽어, 인크루트에서 빠진 정규직만 더한다."""
    start_day = TODAY - dt.timedelta(days=window_days)
    cj = http.cookiejar.CookieJar()
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
    op.addheaders = [("User-Agent", UA), ("Accept-Language", "ko-KR,ko;q=0.9"),
                     ("Accept-Encoding", "gzip")]
    with op.open(ALIO_LIST, timeout=45) as r:
        r.read()

    rows: dict[str, dict] = {}
    scanned = 0
    for inst_id, cfg in ALIO_TARGETS.items():
        for kw in cfg["keywords"]:
            for page in range(1, max_pages + 1):
                form = {"pageNo": str(page), "s_date": start_day.strftime("%Y.%m.%d"),
                        "e_date": TODAY.strftime("%Y.%m.%d"), "keyword": kw,
                        "order": "", "sort": "", "pageSet": "50", "ing": "2"}
                req = urllib.request.Request(
                    ALIO_LIST, data=urllib.parse.urlencode(form).encode(),
                    headers={"Content-Type": "application/x-www-form-urlencoded",
                             "Referer": ALIO_LIST})
                with op.open(req, timeout=60) as r:
                    raw = r.read()
                    if r.headers.get("Content-Encoding") == "gzip":
                        raw = gzip.decompress(raw)
                html = raw.decode("utf-8", "replace")
                page_rows = 0
                for tr in ALIO_ROW_RE.findall(html):
                    mid = ALIO_IDX_RE.search(tr)
                    if not mid:
                        continue
                    page_rows += 1
                    tds = [clean(t) for t in ALIO_TD_RE.findall(tr)]
                    if len(tds) < 9:
                        continue
                    title, org = tds[2], tds[3]
                    if org not in cfg["orgs"]:
                        continue
                    idx = mid.group(1)
                    if idx in rows:
                        continue
                    rows[idx] = {"id": idx, "inst": inst_id, "title": title, "org": org,
                                 "region": tds[4], "employment": tds[5],
                                 "posted": tds[6], "deadline": tds[7], "status": tds[8]}
                scanned += page_rows
                if page_rows < 50:
                    break
                time.sleep(0.4)

    prior: dict[str, list[str]] = {}
    for j in prior_jobs:
        prior.setdefault(j.get("institution_id", ""), []).append(j.get("title", ""))

    jobs, pre_excluded, dup = [], 0, 0
    reasons: dict[str, int] = {}
    for row in rows.values():
        emp = row["employment"]
        if "진행중" not in row["status"]:
            continue
        reason = None
        if emp.startswith("정규직"):
            reason = None
        elif "인턴" in emp:
            reason = "비정규 인턴"
        elif "무기계약" in emp or "비정규" in emp:
            reason = "계약·기간제"
        if reason:
            pre_excluded += 1
            reasons[reason] = reasons.get(reason, 0) + 1
            continue
        if any(_same_opening(row["title"], t) for t in prior.get(row["inst"], [])):
            dup += 1
            continue
        end = None
        m = ALIO_DATE_RE.search(row["deadline"])
        if m:
            y = int(m.group(1))
            y = y + 2000 if y < 100 else y
            try:
                end = dt.date(y, int(m.group(2)), int(m.group(3)))
            except ValueError:
                end = None
        posted = None
        m = ALIO_DATE_RE.search(row["posted"])
        if m:
            y = int(m.group(1))
            y = y + 2000 if y < 100 else y
            try:
                posted = dt.date(y, int(m.group(2)), int(m.group(3)))
            except ValueError:
                posted = None
        jobs.append(make_job("alio", row["inst"], row["id"], row["title"],
                             category=norm_category(row["title"], emp),
                             region=row["region"], end=end, posted=posted,
                             url=f"https://job.alio.go.kr/recruitview.do?idx={row['id']}",
                             extra={"employment": emp, "via": "alio"}))
    print(f"    알리오 — {len(rows)}건 확인, 교차추가 {len(jobs)}건(중복 {dup}, "
          f"비정규 제외 {pre_excluded})", flush=True)
    return {"jobs": jobs, "scanned": scanned, "excluded_pool": 0, "closed": 0,
            "pre_excluded": pre_excluded, "pre_reasons": reasons, "dup_skipped": dup}


# ── 10) JB광주은행 자체 채용공고 (www.kjbank.com) ──────────────────────────────
# 광주은행은 인터넷뱅킹과 같은 IB20 프레임 안에 채용공고 목록을 둔다. 목록 페이지가
# 서버렌더 표로 나오고(번호·제목·시작일·종료일), 상세는 `SEQNO`를 받는 위젯 주소로 연다.
KJ_LIST = "https://www.kjbank.com/ib20/mnu/BHPBKIF070200"
KJ_DETAIL = ("https://www.kjbank.com/ib20/wgt/BHPBKIF070200V10:BHPBKIF070200V20"
             "?END_NO=10&PAGE_NO=1&SEQNO={seq}&SRCH_CTNT_S100=&STRT_NO=1&action_type=wgt"
             "&ib20_cur_mnu=BHPBKIF070200&ib20_pre_wgt=BHPBKIF070200V10")
KJ_ROW_RE = re.compile(
    r"onDetail\('(\d+)'[^)]*\)[^>]*>(.*?)</a>.*?<td>\s*(\d{4}-\d{2}-\d{2})\s*</td>"
    r"\s*<td>\s*(\d{4}-\d{2}-\d{2})", re.S)


def collect_kjbank(source_id: str = "kj", inst_id: str = "kj", max_pages: int = 2) -> dict:
    jobs, excluded, closed, scanned = [], 0, 0, 0
    for page in range(1, max_pages + 1):
        url = KJ_LIST if page == 1 else KJ_LIST + f"?PAGE_NO={page}"
        html = http_get(url)
        rows = KJ_ROW_RE.findall(html)
        if not rows:
            break
        scanned += len(rows)
        for seq, title, start_s, end_s in rows:
            title = clean(title)
            if not title:
                continue
            if is_pool(title):
                excluded += 1
                continue
            start, end = parse_dot_date(start_s), parse_dot_date(end_s)
            if end and end < TODAY:
                closed += 1
                continue
            jobs.append(make_job(source_id, inst_id, seq, title,
                                 category=norm_category(title), start=start, end=end,
                                 url=KJ_DETAIL.format(seq=seq)))
        time.sleep(0.4)
    return {"jobs": jobs, "scanned": scanned, "excluded_pool": excluded, "closed": closed}


# ── 실행 ────────────────────────────────────────────────────────────────────
COLLECTORS = {
    "kb": ("KB국민은행", "kb", lambda: collect_incruit("kb", "kb", "kbstar")),
    "woori": ("우리은행", "woori", lambda: collect_incruit("woori", "woori", "wooribank")),
    "shinhan": ("신한은행", "shinhan",
                lambda: collect_recruiter("shinhan", "shinhan", "shinhan.recruiter.co.kr")),
    "hana": ("하나은행", "hana", lambda: collect_hana("hana", "hana")),
    "nh": ("범농협(NH농협은행·농협중앙회·농·축협)", "nh", lambda: collect_nh()),
    "im": ("iM뱅크", "im", lambda: collect_recruiter("im", "im", "im.recruiter.co.kr")),
    "busan": ("BNK부산은행", "busan",
              lambda: collect_recruiter("busan", "busan", "busanbank.recruiter.co.kr")),
    "kn": ("BNK경남은행", "kn",
           lambda: collect_recruiter("kn", "kn", "knbank.recruiter.co.kr")),
    "jb": ("JB전북은행", "jb",
           lambda: collect_recruiter("jb", "jb", "jbbank.recruiter.co.kr")),
    "kj": ("JB광주은행", "kj", lambda: collect_kjbank("kj", "kj")),
    "jeju": ("제주은행", "jeju",
             lambda: collect_recruiter("jeju", "jeju", "jejubank.recruiter.co.kr")),
    "kdb": ("KDB산업은행", "kdb", lambda: collect_incruit_policy("kdb", "kdb")),
    "ibk": ("IBK기업은행", "ibk", lambda: collect_incruit_policy("ibk", "ibk")),
    "kexim": ("한국수출입은행", "kexim", lambda: collect_incruit_policy("kexim", "kexim")),
    "kbank": ("케이뱅크", "kbank",
              lambda: collect_recruiter("kbank", "kbank", "kbank.recruiter.co.kr")),
    "kakao": ("카카오뱅크", "kakao", lambda: collect_kakao("kakao", "kakao")),
    "toss": ("토스뱅크", "toss", lambda: collect_toss("toss", "toss")),
    "suhyup": ("수협중앙회", "suhyup", lambda: collect_suhyup()),
    "shinhyup": ("신협중앙회·공동채용", "shinhyup", None),
    "nfcf": ("산림조합중앙회·지역조합", "nfcf", lambda: collect_nfcf()),
    "kfb": ("은행연합회", "kfb",
            lambda: collect_recruiter("kfb", "kfb", "kfbrecruit.recruiter.co.kr")),
    "alio": ("알리오(공공기관 채용정보) 교차확인", "kdb", None),
}


def run_source(key: str, max_pages: int, args_budget: float = 1200.0,
               prior_jobs: list[dict] | None = None) -> dict:
    """소스 하나를 수집한다. 실패해도 예외를 밖으로 던지지 않는다."""
    name, inst_id, fn = COLLECTORS[key]
    t0 = time.time()
    print(f"  · {name} 수집 …", flush=True)
    try:
        if key == "shinhyup":
            res = {"jobs": [], "scanned": 0, "excluded_pool": 0, "closed": 0}
            for source_id, iid, bbs, mi in CU_BOARDS:
                part = collect_cu(source_id, iid, bbs, mi)
                res["jobs"] += part["jobs"]
                for k in ("scanned", "excluded_pool", "closed"):
                    res[k] += part[k]
            res["jobs"] = [j for j in res["jobs"]]
        elif key == "nh":
            res = collect_nh(max_pages=max_pages, budget=args_budget)
        elif key == "alio":
            res = collect_alio(prior_jobs or [])
        else:
            res = fn()
        jobs_raw = res["jobs"]
        jobs, contract_n, nonjob_n = [], 0, 0
        reasons: dict[str, int] = {}
        samples: list[str] = []
        # 알리오·Recruiter 상세처럼 고용형태 칸으로 이미 걸러 낸 소스는 그 건수를 그대로 더한다
        contract_n = int(res.get("pre_excluded") or 0) + int(res.get("employment_excluded") or 0)
        for k, v in (res.get("pre_reasons") or {}).items():
            reasons[k] = reasons.get(k, 0) + v
        for k, v in (res.get("employment_reasons") or {}).items():
            reasons[k] = reasons.get(k, 0) + v
        for j in jobs_raw:
            title = j["title"]
            if is_pool(title):
                continue
            if is_notice(title):
                continue
            if is_nonjob(title):
                nonjob_n += 1
                continue
            reason = contract_reason(title, j.get("category_raw", ""), j.get("category", ""))
            if reason:
                contract_n += 1
                reasons[reason] = reasons.get(reason, 0) + 1
                if len(samples) < 3:
                    samples.append(title[:60])
                continue
            jobs.append(j)
        notice_n = sum(1 for j in jobs_raw if is_notice(j["title"]))
        meta = {
            "id": key,
            "name": name,
            "ok": True,
            "count": len(jobs),
            "scanned": res.get("scanned", 0),
            "excluded_pool": res.get("excluded_pool", 0),
            "excluded_contract": contract_n,
            "excluded_contract_reasons": reasons,
            "excluded_contract_samples": (list(res.get("employment_samples") or []) + samples)[:3],
            "excluded_nonjob": nonjob_n,
            "closed": res.get("closed", 0),
            "excluded_notice": notice_n,
            "skipped_other": res.get("skipped_other", 0),
            "skipped_unknown": res.get("skipped_unknown", 0),
            "detail_error": res.get("detail_error", 0),
            "dup_skipped": res.get("dup_skipped", 0),
            "pages": res.get("pages"),
            "pages_done": res.get("pages_done"),
            "partial": res.get("partial", False),
            "error": None,
            "seconds": round(time.time() - t0, 1),
        }
        print(f"    → {len(jobs)}건 (스캔 {meta['scanned']}, 인재풀 제외 "
              f"{meta['excluded_pool']}, 계약직 제외 {contract_n}, 마감 {meta['closed']}, "
              f"{meta['seconds']}초)", flush=True)
        return {"meta": meta, "jobs": jobs}
    except Exception as e:  # noqa: BLE001
        msg = f"{type(e).__name__}: {e}"
        print(f"    ✗ 실패 — {msg}", flush=True)
        return {"meta": {"id": key, "name": name, "ok": False, "count": 0,
                         "scanned": 0, "excluded_pool": 0, "excluded_contract": 0,
                         "excluded_contract_reasons": {}, "excluded_nonjob": 0,
                         "closed": 0, "error": msg,
                         "seconds": round(time.time() - t0, 1)},
                "jobs": []}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="", help="쉼표로 구분한 소스 id (예: kb,shinhan)")
    ap.add_argument("--max-pages", type=int, default=200, help="소스별 페이지 상한(점검용)")
    ap.add_argument("--nh-budget", type=float, default=1200.0,
                    help="범농협 목록에 쓸 시간(초). 짧으면 캐시에 쌓고 다음 실행이 이어받는다")
    args = ap.parse_args()

    keys = [k.strip() for k in args.only.split(",") if k.strip()] or list(COLLECTORS)
    print(f"은행 채용모아 수집 시작 — {NOW.strftime('%Y-%m-%d %H:%M')} KST, 소스 {len(keys)}곳",
          flush=True)

    sources, jobs = [], []
    for key in keys:
        if key not in COLLECTORS:
            print(f"  ! 알 수 없는 소스 {key}")
            continue
        res = run_source(key, args.max_pages, args.nh_budget, prior_jobs=jobs)
        sources.append(res["meta"])
        jobs.extend(res["jobs"])

    # 중복 제거(같은 id)
    uniq: dict[str, dict] = {}
    for j in jobs:
        uniq.setdefault(j["id"], j)
    jobs = list(uniq.values())

    # 정렬: 마감일 있는 것 먼저(마감 임박순), 그다음 게시일 최신순
    def sort_key(j: dict):
        kind_rank = {"deadline": 0, "posted": 1, "rolling": 2}.get(j["date_kind"], 3)
        posted = j.get("posted_date") or "0000-00-00"
        # 게시일은 최신순이므로 문자열을 뒤집어 오름차순 정렬에 얹는다
        return (kind_rank, j.get("end_date") or "9999-12-31",
                "".join(chr(255 - ord(c)) if c.isdigit() else c for c in posted),
                j["title"])
    jobs.sort(key=sort_key)

    deadline_jobs = [j for j in jobs if j["date_kind"] == "deadline"]
    open_count = len(deadline_jobs)
    d3 = sum(1 for j in deadline_jobs
             if (dt.date.fromisoformat(j["end_date"]) - TODAY).days <= 3)
    today_n = sum(1 for j in deadline_jobs if j["end_date"] == TODAY.isoformat())
    excluded_total = sum(s.get("excluded_pool", 0) for s in sources)
    notice_total = sum(s.get("excluded_notice", 0) for s in sources)
    contract_total = sum(s.get("excluded_contract", 0) for s in sources)
    nonjob_total = sum(s.get("excluded_nonjob", 0) for s in sources)
    contract_reasons: dict[str, int] = {}
    for s in sources:
        for k, v in (s.get("excluded_contract_reasons") or {}).items():
            contract_reasons[k] = contract_reasons.get(k, 0) + v

    payload = {
        "generated_at": NOW.strftime("%Y-%m-%dT%H:%M:%S+09:00"),
        "today": TODAY.isoformat(),
        "stats": {
            "jobs": len(jobs),
            "open": open_count,
            "today": today_n,
            "d3": d3,
            "undated": len(jobs) - open_count,
            "excluded_pool": excluded_total,
            "excluded_notice": notice_total,
            "excluded_contract": contract_total,
            "excluded_contract_reasons": contract_reasons,
            "excluded_nonjob": nonjob_total,
            "sources_ok": sum(1 for s in sources if s["ok"]),
            "sources_total": len(sources),
        },
        "sources": sources,
        "jobs": jobs,
    }

    os.makedirs(DATA, exist_ok=True)
    with open(JOBS_PATH, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=1)
    with open(INST_PATH, "w", encoding="utf-8") as f:
        json.dump({"generated_at": payload["generated_at"],
                   "institutions": sorted(INSTITUTIONS, key=lambda i: i["order"])},
                  f, ensure_ascii=False, indent=1)

    print(f"\n완료 — 전체 {len(jobs)}건 · 마감일 있음 {open_count}건 · 오늘 마감 {today_n}건 "
          f"· D-3 {d3}건 · 인재풀 제외 {excluded_total}건 · 계약직 제외 {contract_total}건 "
          f"· 결과공고 제외 {notice_total}건 · 비채용 {nonjob_total}건")
    for s in sources:
        flag = "✅" if s["ok"] else "❌"
        print(f"  {flag} {s['name']}: {s['count']}건 (스캔 {s['scanned']}, "
              f"인재풀 {s['excluded_pool']}, 계약직 {s.get('excluded_contract', 0)}, "
              f"마감 {s['closed']})"
              + (f" — {s['error']}" if s["error"] else ""))
    print(f"저장: {JOBS_PATH}")

    # ── 지방이전 탭 데이터 — 별도 수집기(scrape_relocation_jobs.py)도 같은 실행에서 갱신한다.
    #    · 실패해도 은행 채용 수집 결과에는 영향이 없도록 try/except 로 격리한다.
    #    · GitHub Actions 워크플로는 data/jobs.json·data/institutions.json 만 git add 하므로,
    #      Actions 안에서는 지방이전 파일도 함께 stage 해 둔다(워크플로 파일은 건드리지 않음).
    try:
        import subprocess
        import scrape_relocation_jobs
        argv_backup = sys.argv
        sys.argv = [argv_backup[0]]
        try:
            rc = scrape_relocation_jobs.main()
        finally:
            sys.argv = argv_backup
        if rc == 0 and os.environ.get("GITHUB_ACTIONS") == "true":
            subprocess.run(["git", "-C", ROOT, "add", "data/relocation_jobs.json",
                            "data/relocation_institutions.json"], check=False, capture_output=True)
    except Exception as e:  # noqa: BLE001
        print(f"  ! 지방이전 채용 수집 건너뜀(은행 수집 결과는 정상 저장): {e}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
