#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""지방이전 금융기관 정규직 채용공고 수집기 (「지방이전」 탭 전용)

대상: 국토교통부 보도자료(2026.12.23, 혁신도시정책총괄과) 「제2차 공공기관 지방이전 계획」
      지방이전 예정 금융기관 24곳(9대 공제회 포함) — data/relocation_institutions.json

수집 경로
  · 공식 채용사이트(서버렌더 HTML/JSON): 한국은행 · 예금보험공사 · 한국교직원공제회 ·
    경찰공제회 · 과학기술인공제회 · 대한소방공제회 · 한국지방재정공제회 · 한국벤처투자 ·
    우체국금융개발원
  · 알리오(공공기관 채용정보) 우회 확인: 24곳 전체(특히 공식 사이트가 자바스크립트 앱이거나
    자동 요청을 거부하는 기관)
  · 기존 은행 채용모아 수집 재사용: 농협중앙회(nhhq) · 수협중앙회(suhyup) · 산림조합중앙회(nfcf)

규칙 — 기존 은행 채용모아와 같은 정규직 기준
  포함: 정규직 공개채용, 신입·경력 정규직, 정규직 전환을 전제로 한 채용연계형 인턴
  제외: 계약직, 일반/전문계약직, 기간제, 임시직, 위촉직, 준정규직(무기계약직 포함),
        산전후/육아휴직 대체직, 파트타임, 시간제, 아르바이트, 사무보조, 퇴직자 재채용,
        체험형 인턴(청년인턴·대학생인턴 등), 상시 인재풀(Pool)

수집할 수 없는 기관은 이유와 공식 채용사이트 링크를 sources[].note / url 에 남긴다.
한 기관이 실패해도 나머지는 그대로 저장한다.

사용:
    python3 scripts/scrape_relocation_jobs.py            # 전체 수집
    python3 scripts/scrape_relocation_jobs.py --only bok,kdic
"""
from __future__ import annotations

import argparse
import datetime as dt
import gzip
import html as htmllib
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import scrape_bank_jobs as base  # noqa: E402  (기존 수집기의 정규식·정리 함수 재사용)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
OUT_PATH = os.path.join(DATA, "relocation_jobs.json")
INST_PATH = os.path.join(DATA, "relocation_institutions.json")
BANK_JOBS_PATH = os.path.join(DATA, "jobs.json")

KST = dt.timezone(dt.timedelta(hours=9))
NOW = dt.datetime.now(KST)
TODAY = NOW.date()
UA = base.UA

# 마감일이 구조화되지 않은(게시일만 있는) 공고를 '진행중'으로 볼 창(일)
UNDATED_DAYS = 60


# ── 공통 유틸 ────────────────────────────────────────────────────────────────
def http_get(url: str, cs: str = "utf-8", headers: dict | None = None,
             tries: int = 2, timeout: int = 35) -> str:
    hdr = {"User-Agent": UA, "Accept-Language": "ko-KR,ko;q=0.9",
           "Accept-Encoding": "gzip", "Accept": "text/html,application/xhtml+xml,*/*;q=0.8"}
    if headers:
        hdr.update(headers)
    last: Exception | None = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers=hdr)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                raw = r.read()
                if r.headers.get("Content-Encoding") == "gzip":
                    raw = gzip.decompress(raw)
            return raw.decode("cp949" if cs == "euc-kr" else cs, "replace")
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(1.2 * (i + 1))
    raise RuntimeError(f"GET 실패: {url} ({last})")


def http_post(url: str, form: dict, headers: dict | None = None,
              tries: int = 2, timeout: int = 40) -> str:
    hdr = {"User-Agent": UA, "Accept-Language": "ko-KR,ko;q=0.9", "Accept-Encoding": "gzip"}
    if headers:
        hdr.update(headers)
    last: Exception | None = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, data=urllib.parse.urlencode(form).encode(),
                                         headers=hdr)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                raw = r.read()
                if r.headers.get("Content-Encoding") == "gzip":
                    raw = gzip.decompress(raw)
            return raw.decode("utf-8", "replace")
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(1.2 * (i + 1))
    raise RuntimeError(f"POST 실패: {url} ({last})")


def h2t(s: str) -> str:
    """HTML 조각 → 평문."""
    if not s:
        return ""
    s = re.sub(r"<script.*?</script>|<style.*?</style>", " ", s, flags=re.S | re.I)
    s = re.sub(r"<[^>]+>", " ", s)
    return " ".join(htmllib.unescape(s).replace("\xa0", " ").split())


def parse_ymd_range(text: str):
    """'2026-12-10 16:00 ~ 2026-12-24 18:00' 같은 표기에서 날짜만 뽑는다."""
    m = re.search(r"(\d{4})-(\d{2})-(\d{2})(?:\s+\d{1,2}:\d{2})?\s*~\s*"
                  r"(\d{4})-(\d{2})-(\d{2})", text or "")
    if not m:
        return None, None
    try:
        return (dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3))),
                dt.date(int(m.group(4)), int(m.group(5)), int(m.group(6))))
    except ValueError:
        return None, None


# ── 정규직 필터 ──────────────────────────────────────────────────────────────
# 기존 은행 채용모아의 CONTRACT_RULES 를 그대로 쓰되, '정규직 전환' 문구만으로
# 계약직을 통과시키던 예외(KEEP_OVERRIDE_RE)는 쓰지 않는다.
# 여기서는 '채용연계형'(정규직 전환 전제 인턴)만 남긴다.
RELOC_KEEP_RE = re.compile(r"채용\s*연계형|채용\s*형\s*인턴", re.I)
# 채용 공고가 아닌 기관 공지(선거일 공고·총회 소집 등)
RELOC_NONRECRUIT_RE = re.compile(
    r"선거일\s*등\s*공고|회장\s*선거|조합장\s*선거|임원\s*선출|총회\s*소집|대의원\s*선출")
RELOC_EXTRA_RULES = [
    ("인턴", re.compile(r"인턴", re.I)),
]


def reloc_contract_reason(*texts: str) -> str | None:
    text = " ".join(t for t in texts if t)
    if not text:
        return None
    if RELOC_KEEP_RE.search(text):
        return None
    for label, rx in base.CONTRACT_RULES:
        if rx.search(text):
            return label
    for label, rx in RELOC_EXTRA_RULES:
        if rx.search(text):
            return label
    return None


def make_reloc_job(inst: dict, source_id: str, jid: str, title: str, *, category: str = "",
                   start: dt.date | None = None, end: dt.date | None = None,
                   posted: dt.date | None = None, url: str = "", region: str = "",
                   extra: dict | None = None) -> dict:
    if end and end >= TODAY:
        kind = "deadline"
    elif posted or start:
        kind = "posted"
    else:
        kind = "rolling"
    job = {
        "id": f"reloc-{inst['id']}-{jid}",
        "title": base.clean(title),
        "category": category or base.norm_category(title),
        "region": region or "",
        "start_date": base.iso(start),
        "end_date": base.iso(end),
        "posted_date": base.iso(posted or start),
        "date_kind": kind,
        "url": url,
        "source_id": source_id,
        "updated_at": NOW.strftime("%Y-%m-%dT%H:%M:%S+09:00"),
        "institution": inst["name"],
        "institution_id": inst["id"],
        "region_id": inst["region_id"],
        "group": "relocation",
        "sector": "relocation",
    }
    if extra:
        job.update(extra)
    return job


def is_open_job(end: dt.date | None, posted: dt.date | None) -> bool:
    if end is not None:
        return end >= TODAY
    if posted is not None:
        return (TODAY - posted).days <= UNDATED_DAYS
    return False


class Acc:
    """기관 하나의 수집 결과(공고·제외 건수)를 모은다."""

    def __init__(self):
        self.jobs: list[dict] = []
        self.scanned = 0
        self.excluded_contract = 0
        self.excluded_pool = 0
        self.excluded_notice = 0
        self.closed = 0

    def add(self, inst: dict, source_id: str, jid: str, title: str, *, start=None, end=None,
            posted=None, url="", region="", category="", employment: str = "",
            extra: dict | None = None) -> None:
        self.scanned += 1
        if base.is_pool(title):
            self.excluded_pool += 1
            return
        if base.is_notice(title) or RELOC_NONRECRUIT_RE.search(title):
            self.excluded_notice += 1
            return
        reason = reloc_contract_reason(title, employment)
        if reason:
            self.excluded_contract += 1
            return
        if not is_open_job(end, posted):
            self.closed += 1
            return
        self.jobs.append(make_reloc_job(inst, source_id, jid, title, category=category,
                                        start=start, end=end, posted=posted, url=url,
                                        region=region, extra=extra))


# ── 1) 한국은행 — apply.bok.or.kr 채용공고(IBSheet JSON) ─────────────────────
BOK_LIST = "https://apply.bok.or.kr/board/noticeLst.do"
BOK_VIEW = "https://apply.bok.or.kr/board/noticeView.do?notiId={}"


def collect_bok(inst: dict) -> Acc:
    acc = Acc()
    form = {"writerId": "wiseapp", "topMenuId": "", "menuId": "", "pageUrl": "", "notiId": "",
            "endRow": "30", "startRow": "1", "pageNo": "0", "fromDt": "", "toDt": "",
            "serOpt2": "1", "serVal": ""}
    raw = http_post(BOK_LIST, form, headers={
        "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
        "Referer": "https://apply.bok.or.kr/board/noticeList.do",
        "X-Requested-With": "XMLHttpRequest", "Accept": "application/json, text/javascript, */*; q=0.01"})
    data = json.loads(raw)
    for it in data.get("DATA", []):
        title = it.get("notiTitle") or ""
        body = h2t(it.get("notiCont") or "")
        posted = base.parse_dot_date(it.get("writeDate") or "")
        start, end = base.period_range(body)
        if not end and "접수기간" not in body:
            # '향후 변경사항 안내'·제출서류 반환 고지 등 공고가 아닌 글
            acc.excluded_notice += 1
            continue
        acc.add(inst, "bok", str(it.get("notiId")), title, start=start, end=end,
                posted=posted, url=BOK_VIEW.format(it.get("notiId")), region="서울")
    return acc


# ── 2) 예금보험공사 — kdic.or.kr 채용공고 표 ─────────────────────────────────
KDIC_LIST = "https://www.kdic.or.kr/di/empm/selectPbcrEmpmPbancList.do"
KDIC_DTL = "https://www.kdic.or.kr/di/empm/selectPbcrEmpmPbancDtl.do?empmPbancRegSn={}"
KDIC_ROW_RE = re.compile(
    r"detailView\((\d+)\);[^>]*>(.*?)</a>.*?(\d{4}-\d{2}-\d{2}).*?"
    r'<span class="mThTxt">상태</span>\s*([^<]*)', re.S)


def collect_kdic(inst: dict) -> Acc:
    acc = Acc()
    html = http_get(KDIC_LIST, headers={"Referer": "https://www.kdic.or.kr/"})
    for m in KDIC_ROW_RE.finditer(html):
        sid, title, date_s, status = m.group(1), h2t(m.group(2)), m.group(3), h2t(m.group(4))
        posted = base.parse_dot_date(date_s)
        # 사이트의 '상태'는 오래된 공고에도 채용중으로 남아 있어 게시일 창으로 거른다
        if "채용중" not in status:
            acc.closed += 1
            continue
        if not posted or (TODAY - posted).days > UNDATED_DAYS:
            acc.closed += 1
            continue
        acc.add(inst, "kdic", sid, title, posted=posted, url=KDIC_DTL.format(sid), region="서울")
    return acc


# ── 3) 한국교직원공제회 — ktcu.or.kr 채용공고 목록 ───────────────────────────
KTCU_LIST = "https://www.ktcu.or.kr/IN/IPW-INE-300201"
KTCU_ITEM_RE = re.compile(
    r'<li class="cont-box">(?:(?!</li>).)*?<span class="flag[^"]*">([^<]*)</span>.*?'
    r"fn_view\('([^']+)'\)\"[^>]*>([^<]+)</a>.*?<p class=\"date\">(.*?)</p>", re.S)


def collect_ktcu(inst: dict) -> Acc:
    acc = Acc()
    html = http_get(KTCU_LIST, headers={"Referer": "https://www.ktcu.or.kr/"})
    for m in KTCU_ITEM_RE.finditer(html):
        flag, seq, title, date_txt = h2t(m.group(1)), m.group(2), h2t(m.group(3)), h2t(m.group(4))
        start, end = parse_ymd_range(date_txt)
        if "마감" in flag:
            acc.closed += 1
            continue
        url = KTCU_LIST + "/" + seq
        acc.add(inst, "ktcu", seq, title, start=start, end=end, posted=start, url=url)
    return acc


# ── 4) career.co.kr 채용페이지 (경찰공제회 · 과학기술인공제회) ───────────────
CAREER24_TITLE_RE = re.compile(
    r'<div class="title_area hire">\s*<h3>(.*?)</h3>\s*<span>\s*접수기간\s*:?\s*(.*?)</span>', re.S)
EMP_LINE_RE = re.compile(r"근무형태\s*[·:：]\s*(.{0,60})")
STATUS_LINE_RE = re.compile(r"신분\s*[●·:：]\s*([^\s]{0,12})")


def collect_career24(inst: dict, host: str) -> Acc:
    acc = Acc()
    html = http_get(host + "/jobs/", cs="euc-kr", headers={"Referer": host + "/"})
    job_ids = re.findall(r"(?:jobs_view\.asp\?ID=|apply_agree\.asp\?jobid=)(\d+)", html)
    blocks = list(CAREER24_TITLE_RE.finditer(html))
    for i, m in enumerate(blocks):
        title, period = h2t(m.group(1)), h2t(m.group(2))
        start, end = base.period_range(period)
        # 이 공고 블록의 상세 본문(다음 블록 전까지)
        tail = html[m.end(): blocks[i + 1].start() if i + 1 < len(blocks) else len(html)]
        txt = h2t(tail[:60000])
        employment = ""
        ms = STATUS_LINE_RE.search(txt)
        mw = EMP_LINE_RE.search(txt)
        if mw:
            employment = mw.group(1).strip()
        if ms and "정규직" in ms.group(1):
            employment = (employment + " 정규직").strip()
        jid = job_ids[i] if i < len(job_ids) else str(m.start())
        url = f"{host}/jobs/jobs_view.asp?ID={jid}"
        acc.add(inst, "career24", jid, title, start=start, end=end, posted=None, url=url,
                employment=employment)
    return acc


# ── 5) 인크루트 프로젝트형 채용사이트 (대한소방공제회 · 지방재정공제회 · 한국벤처투자)
def collect_incruit(inst: dict, host: str) -> Acc:
    acc = Acc()
    site = base.IncruitSite(host)
    pages = [site.get(host + "/")]
    try:
        pages.append(site.get(host + "/hire/hirelist.asp"))
    except Exception:  # noqa: BLE001
        pass
    projs: dict[str, dict] = {}
    for html in pages:
        for pid, p in base.incruit_projects(html).items():
            cur = projs.setdefault(pid, dict(p))
            for k in ("title", "period", "status", "href"):
                if not cur.get(k) and p.get(k):
                    cur[k] = p[k]
    for pid, p in list(projs.items())[:12]:
        title = p["title"]
        url = p["href"]
        if url.startswith("//"):
            url = "https:" + url
        elif url.startswith("/"):
            url = host + url
        elif not url.startswith("http"):
            url = host + "/hire/" + url
        start, end = base.period_range(p.get("period") or "")
        if not end:
            try:
                detail = site.get(url)
                start, end = base.period_range(detail, anchored=True)
            except Exception:  # noqa: BLE001
                pass
        if "마감" in (p.get("status") or ""):
            acc.closed += 1
            continue
        acc.add(inst, "incruit", pid, title, start=start, end=end, url=url)
        time.sleep(0.3)
    return acc


# ── 6) 우체국금융개발원 — recruit.posid.or.kr (inbus) ────────────────────────
POSID_LIST = "https://recruit.posid.or.kr/MAIN.inbus"
POSID_ROW_RE = re.compile(
    r'<a\s+href="(RLISTV\.inbus\?[^"]+)"[^>]*title="([^"]*)"[^>]*>.*?</a>.*?'
    r'<td class="column3">(\d{4}-\d{2}-\d{2})</td>', re.S)


def collect_posid(inst: dict) -> Acc:
    acc = Acc()
    html = http_get(POSID_LIST, headers={"Referer": "https://recruit.posid.or.kr/"})
    for m in POSID_ROW_RE.finditer(html):
        href, title, date_s = m.group(1), m.group(2), m.group(3)
        posted = base.parse_dot_date(date_s)
        url = "https://recruit.posid.or.kr/" + href
        start = end = None
        try:
            detail = h2t(http_get(url, headers={"Referer": POSID_LIST}))
            m2 = re.search(r"접수기간\s*(\d{4}-\d{2}-\d{2}(?:\s+\d{1,2}:\d{2})?\s*~\s*"
                           r"\d{4}-\d{2}-\d{2}(?:\s+\d{1,2}:\d{2})?)", detail)
            if m2:
                start, end = parse_ymd_range(m2.group(1))
        except Exception:  # noqa: BLE001
            pass
        acc.add(inst, "posid", url.rsplit("seq=", 1)[-1].split("&")[0], title,
                start=start, end=end, posted=posted, url=url)
        time.sleep(0.2)
    return acc


# ── 7) 알리오(공공기관 채용정보) — 24곳 전체 우회 확인 ────────────────────────
ALIO_LIST = "https://job.alio.go.kr/recruit.do"
ALIO_TD_RE = re.compile(r"<td[^>]*>(.*?)</td>", re.S | re.I)
ALIO_IDX_RE = re.compile(r"recruitview\.do\?idx=(\d+)")
ALIO_DATE_RE = re.compile(r"(\d{2,4})\.(\d{1,2})\.(\d{1,2})")
ALIO_ORG_MATCH = [
    ("한국은행", "bok"), ("예금보험공사", "kdic"), ("서민금융진흥원", "kinfa"),
    ("신용회복위원회", "ccrs"), ("예울", "yeulfmc"), ("한국투자공사", "kic"),
    ("한국교직원공제회", "ktcu"), ("경찰공제회", "pmaa"), ("소방공제회", "focu"),
    ("교정공제회", "cmaa"), ("건설근로자공제회", "cw"), ("군인공제회", "mma"),
    ("지방재정공제회", "lofa"), ("지방행정공제회", "poba"), ("과학기술인공제회", "sema"),
    ("농업협동조합중앙회", "nhhq"), ("농협중앙회", "nhhq"), ("농업정책보험금융원", "apfs"),
    ("서울보증보험", "sgi"), ("새마을금고중앙회", "kfcc"), ("수산업협동조합중앙회", "suhyup"),
    ("수협중앙회", "suhyup"), ("우체국금융개발원", "posid"), ("산림조합중앙회", "nfcf"),
    ("자동차손해배상진흥원", "tacss"), ("한국벤처투자", "kvic"),
]


def ai_alio_date(s: str) -> dt.date | None:
    m = ALIO_DATE_RE.search(s or "")
    if not m:
        return None
    y = int(m.group(1))
    y = y + 2000 if y < 100 else y
    try:
        return dt.date(y, int(m.group(2)), int(m.group(3)))
    except ValueError:
        return None


def collect_alio(insts_by_id: dict[str, dict]) -> dict[str, Acc]:
    """진행중(ing=2) 알리오 공고를 페이지 전체로 읽어 기관명으로 거른다."""
    accs = {iid: Acc() for iid in insts_by_id}
    cj = urllib.request.build_opener(urllib.request.HTTPCookieProcessor())
    cj.addheaders = [("User-Agent", UA), ("Accept-Language", "ko-KR,ko;q=0.9"),
                     ("Accept-Encoding", "gzip")]
    rows: list[tuple[str, list[str]]] = []
    seen: set[str] = set()
    for page in range(1, 12):
        form = {"pageNo": str(page), "s_date": (TODAY - dt.timedelta(days=35)).strftime("%Y.%m.%d"),
                "e_date": TODAY.strftime("%Y.%m.%d"), "keyword": "", "search_type": "",
                "order": "", "sort": "", "pageSet": "50", "ing": "2"}
        req = urllib.request.Request(ALIO_LIST, data=urllib.parse.urlencode(form).encode(),
                                     headers={"Content-Type": "application/x-www-form-urlencoded",
                                              "Referer": ALIO_LIST})
        with cj.open(req, timeout=60) as r:
            raw = r.read()
            if r.headers.get("Content-Encoding") == "gzip":
                raw = gzip.decompress(raw)
        html = raw.decode("utf-8", "replace")
        got = 0
        for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", html, re.S):
            mid = ALIO_IDX_RE.search(tr)
            if not mid or mid.group(1) in seen:
                continue
            seen.add(mid.group(1))
            tds = [h2t(t) for t in ALIO_TD_RE.findall(tr)]
            if len(tds) < 9:
                continue
            rows.append((mid.group(1), tds))
            got += 1
        if got < 50:
            break
        time.sleep(0.3)

    for idx, tds in rows:
        # tds: [번호, 제목, 기관명, 근무지, 고용형태, 등록일, 마감일, 상태]
        title, org, region, emp, posted_s, deadline_s, status = (
            tds[1], tds[2], tds[3], tds[4], tds[5], tds[6], tds[7])
        iid = next((v for k, v in ALIO_ORG_MATCH if k in org), None)
        if not iid or iid not in accs:
            continue
        acc = accs[iid]
        acc.scanned += 1
        if "진행중" not in status:
            acc.closed += 1
            continue
        if emp != "정규직":
            reason = reloc_contract_reason(emp) or "비정규"
            if reason:
                acc.excluded_contract += 1
            continue
        if base.is_pool(title):
            acc.excluded_pool += 1
            continue
        if base.is_notice(title):
            acc.excluded_notice += 1
            continue
        posted, end = ai_alio_date(posted_s), ai_alio_date(deadline_s)
        if end and end < TODAY:
            acc.closed += 1
            continue
        inst = insts_by_id[iid]
        acc.jobs.append(make_reloc_job(
            inst, "alio", idx, title, category=base.norm_category(title),
            end=end, posted=posted, region=region,
            url=f"https://job.alio.go.kr/recruitview.do?idx={idx}",
            extra={"employment": emp, "via": "alio"}))
    return accs


# ── 8) 기존 은행 채용모아 수집 재사용 (농협중앙회 · 수협중앙회 · 산림조합중앙회) ──
def collect_reuse(inst: dict, bank_jobs: list[dict]) -> Acc:
    acc = Acc()
    for j in bank_jobs:
        if j.get("institution_id") != inst["id"]:
            continue
        end = base.parse_dot_date(j.get("end_date") or "")
        posted = base.parse_dot_date(j.get("posted_date") or "")
        start = base.parse_dot_date(j.get("start_date") or "")
        acc.add(inst, "reuse", str(j.get("id", "")).split("-", 1)[-1], j.get("title", ""),
                start=start, end=end, posted=posted, url=j.get("url", ""),
                region=j.get("region", ""), category=j.get("category", ""),
                extra={"via": "bank-jobs"})
    return acc


# ── 수집 경로 설명·차단 사유 ──────────────────────────────────────────────────
SITE_PATH = {
    "bok": "한국은행 채용사이트(apply.bok.or.kr) 채용공고 목록",
    "kdic": "예금보험공사 인재채용(kdic.or.kr) 채용공고 표",
    "ktcu": "한국교직원공제회 채용공고(ktcu.or.kr)",
    "pmaa": "경찰공제회 채용정보(pmaa.career.co.kr)",
    "sema": "과학기술인공제회 채용페이지(sema.career.co.kr)",
    "focu": "대한소방공제회 채용사이트(focu.incruit.com)",
    "lofa": "한국지방재정공제회 채용사이트(lofa.incruit.com)",
    "kvic": "한국벤처투자 채용사이트(kvic.incruit.com)",
    "posid": "우체국금융개발원 채용 홈페이지(recruit.posid.or.kr)",
}
REUSE_PATH = "기존 은행 채용모아 수집(data/jobs.json) 재사용"
ALIO_PATH = "알리오(공공기관 채용정보) 진행중 공고 검색"
BLOCKED_NOTE = {
    "kinfa": "공식 채용사이트(kinfa.scout.co.kr)가 공고 상세만 열람 가능하고 목록을 제공하지 않아 알리오로만 확인",
    "ccrs": "공식 채용사이트(ccrs.saramin.co.kr)가 자동 요청에 응답하지 않음(연결 시간 초과) — 알리오로만 확인",
    "yeulfmc": "채용공고가 잡코리아 기업페이지에만 올라오고, 자동 요청이 차단됨(응답 없음) — 수집 불가, 링크만 제공",
    "kic": "채용사이트(kicrecruit.fairyhr.com)가 자바스크립트 앱으로 목록을 제공 — 알리오로만 확인",
    "cmaa": "공식 채용 게시판(cmaa.or.kr)이 자동 요청을 거부(HTTP 400) — 알리오로만 확인",
    "cw": "채용사이트(cw.careerlink.kr)가 자바스크립트 앱으로 목록을 제공 — 알리오로만 확인",
    "mma": "채용사이트(jrs.jobkorea.co.kr)가 자동 요청에 응답하지 않음(연결 시간 초과) — 알리오로만 확인",
    "poba": "공식 홈페이지 채용 게시판(poba.or.kr)이 자바스크립트로 로드됨 — 알리오로만 확인",
    "apfs": "채용사이트(apfs.recruitlab.co.kr)가 자바스크립트 앱으로 목록을 제공 — 알리오로만 확인",
    "sgi": "채용사이트(sgic.recruiter.co.kr)가 자동 요청을 거부(HTTP 400) — 알리오로만 확인",
    "kfcc": "공식 채용 게시판(kfcc.co.kr)이 자동 요청을 거부(HTTP 400) — 알리오로만 확인",
    "tacss": "채용사이트(recruit.incruit.com/tacss)가 자바스크립트로 공고를 표시 — 알리오로만 확인",
}
DIRECT_FN = {
    "bok": collect_bok,
    "kdic": collect_kdic,
    "ktcu": collect_ktcu,
    "pmaa": lambda inst: collect_career24(inst, "https://pmaa.career.co.kr"),
    "sema": lambda inst: collect_career24(inst, "https://sema.career.co.kr"),
    "focu": lambda inst: collect_incruit(inst, "https://focu.incruit.com"),
    "lofa": lambda inst: collect_incruit(inst, "https://lofa.incruit.com"),
    "kvic": lambda inst: collect_incruit(inst, "https://kvic.incruit.com"),
    "posid": collect_posid,
}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="", help="쉼표로 구분한 기관 id (점검용)")
    args = ap.parse_args()
    only = [s.strip() for s in args.only.split(",") if s.strip()]

    inst_doc = json.load(open(INST_PATH, encoding="utf-8"))
    institutions = inst_doc["institutions"]
    insts_by_id = {i["id"]: i for i in institutions}
    regions_by_id = {r["id"]: r for r in inst_doc["regions"]}

    bank_jobs: list[dict] = []
    if os.path.exists(BANK_JOBS_PATH):
        try:
            bank_jobs = json.load(open(BANK_JOBS_PATH, encoding="utf-8")).get("jobs", [])
        except Exception:  # noqa: BLE001
            bank_jobs = []

    print(f"지방이전 금융기관 채용 수집 시작 — {NOW.strftime('%Y-%m-%d %H:%M')} KST "
          f"· 기관 {len(institutions)}곳", flush=True)

    accs: dict[str, Acc] = {}
    status: dict[str, dict] = {}

    for inst in institutions:
        iid = inst["id"]
        if only and iid not in only and inst.get("channel") != "alio":
            continue
        ch = inst.get("channel", "none")
        entry = {"institution_id": iid, "name": inst["name"], "channel": ch,
                 "ok": False, "count": 0, "scanned": 0, "excluded_contract": 0,
                 "closed": 0, "path": "", "note": "", "url": inst.get("url", "")}
        if ch == "site" and iid in DIRECT_FN:
            try:
                acc = DIRECT_FN[iid](inst)
                accs[iid] = acc
                entry.update(ok=True, path=SITE_PATH.get(iid, "공식 채용사이트"))
                if iid in BLOCKED_NOTE:
                    entry["note"] = BLOCKED_NOTE[iid]
            except Exception as e:  # noqa: BLE001
                entry["note"] = f"공식 채용사이트 수집 실패: {str(e)[:90]} — 알리오로 보완"
                accs.setdefault(iid, Acc())
        elif ch == "reuse":
            try:
                accs[iid] = collect_reuse(inst, bank_jobs)
                entry.update(ok=True, path=REUSE_PATH)
            except Exception as e:  # noqa: BLE001
                entry["note"] = f"재사용 실패: {str(e)[:90]}"
        else:
            # 알리오 우회 확인 (아래에서 한 번에 수집)
            accs.setdefault(iid, Acc())
        status[iid] = entry

    # 알리오 — 24곳 전체
    try:
        alio_accs = collect_alio({iid: insts_by_id[iid] for iid in accs})
        for iid, a in alio_accs.items():
            entry = status.get(iid)
            if not entry:
                continue
            site_acc = accs.get(iid) or Acc()
            # 이미 공식 사이트에서 모은 공고와 제목이 겹치면 알리오에서는 건너뛴다
            added = 0
            for j in a.jobs:
                if any(base._same_opening(j["title"], x["title"]) for x in site_acc.jobs):
                    continue
                site_acc.jobs.append(j)
                added += 1
            site_acc.scanned += a.scanned
            site_acc.excluded_contract += a.excluded_contract
            site_acc.closed += a.closed
            accs[iid] = site_acc
            entry["alio_checked"] = True
            if entry["channel"] == "alio":
                # 알리오만 확인하는 기관
                entry["ok"] = True
                entry["path"] = ALIO_PATH
                if iid in BLOCKED_NOTE:
                    entry["note"] = BLOCKED_NOTE[iid]
            elif entry["channel"] == "site" and not entry.get("ok"):
                # 공식 사이트 수집 실패 → 알리오로 보완
                entry["ok"] = True
                entry["path"] = (entry.get("path") or "") + " + " + ALIO_PATH
            # 'none'(수집 경로 없음)은 알리오에서도 잡히지 않으면 그대로 수집 불가로 둔다
            entry["via_alio"] = a.scanned > 0
    except Exception as e:  # noqa: BLE001
        print(f"  ! 알리오 수집 실패: {e}", flush=True)
        for iid, entry in status.items():
            if entry["channel"] == "alio":
                entry["ok"] = False
                entry["note"] = (entry.get("note", "") + f" · 알리오 조회 실패: {str(e)[:60]}").strip(" ·")

    # 결과 취합
    all_jobs: list[dict] = []
    for inst in institutions:
        iid = inst["id"]
        acc = accs.get(iid)
        entry = status.get(iid)
        if not entry:
            continue
        entry["count"] = len(acc.jobs) if acc else 0
        entry["scanned"] = acc.scanned if acc else entry["scanned"]
        entry["excluded_contract"] = acc.excluded_contract if acc else entry["excluded_contract"]
        entry["closed"] = acc.closed if acc else entry["closed"]
        if entry["channel"] == "none" and iid in BLOCKED_NOTE:
            entry["note"] = BLOCKED_NOTE[iid]
        if acc:
            all_jobs.extend(acc.jobs)

    # 같은 id 중복 제거 + 정렬(마감임박 → 게시일 최신 → 기관명)
    uniq: dict[str, dict] = {}
    for j in all_jobs:
        uniq.setdefault(j["id"], j)
    jobs = list(uniq.values())

    def sort_key(j):
        kind_rank = {"deadline": 0, "posted": 1, "rolling": 2}.get(j["date_kind"], 3)
        posted = j.get("posted_date") or "0000-00-00"
        return (kind_rank, j.get("end_date") or "9999-12-31",
                "".join(chr(255 - ord(c)) if c.isdigit() else c for c in posted), j["title"])
    jobs.sort(key=sort_key)

    by_region: dict[str, dict] = {}
    for r in inst_doc["regions"]:
        by_region[r["id"]] = {"name": r["name"], "institutions": 0, "open": 0}
    for inst in institutions:
        by_region.setdefault(inst["region_id"], {"name": "", "institutions": 0, "open": 0})
        by_region[inst["region_id"]]["institutions"] += 1
    by_inst = {i["id"]: 0 for i in institutions}
    for j in jobs:
        by_region[j["region_id"]]["open"] += 1
        by_inst[j["institution_id"]] = by_inst.get(j["institution_id"], 0) + 1

    sources = [status[i["id"]] for i in institutions if i["id"] in status]
    payload = {
        "generated_at": NOW.strftime("%Y-%m-%dT%H:%M:%S+09:00"),
        "today": TODAY.isoformat(),
        "policy": "정규직 공개채용만(계약직·기간제·위촉직·무기계약직·대체직·파트타임·시간제·보조직·퇴직자 재채용·체험형 인턴·상시 인재풀 제외, 채용연계형 인턴 포함)",
        "stats": {
            "jobs": len(jobs),
            "open": len(jobs),
            "deadline": sum(1 for j in jobs if j["date_kind"] == "deadline"),
            "undated": sum(1 for j in jobs if j["date_kind"] != "deadline"),
            "sources_ok": sum(1 for s in sources if s["ok"]),
            "sources_total": len(sources),
            "excluded_contract": sum(s.get("excluded_contract", 0) for s in sources),
            "closed": sum(s.get("closed", 0) for s in sources),
            "by_region": by_region,
            "by_institution": by_inst,
        },
        "sources": sources,
        "jobs": jobs,
    }
    os.makedirs(DATA, exist_ok=True)
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=1)

    print(f"\n완료 — 진행중 정규직 {len(jobs)}건 · 수집경로 정상 {payload['stats']['sources_ok']}/"
          f"{len(sources)}곳 · 계약직 등 제외 {payload['stats']['excluded_contract']}건 "
          f"· 마감 {payload['stats']['closed']}건")
    for s in sources:
        flag = "✅" if s["ok"] else "❌"
        print(f"  {flag} {s['name']}: {s['count']}건 ({s['path'] or s['channel']})"
              + (f" — {s['note']}" if s.get("note") else ""))
    print(f"저장: {OUT_PATH}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
