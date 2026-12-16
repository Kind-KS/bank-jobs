#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""은행 채용모아 — 로컬 HTTP 서버 + Playwright 검증.

확인 항목
  · 달력 / 목록 / 기관별 3탭 전환과 #calendar · #list · #banks 해시 딥링크
  · 정규직만 유지 — 계약직·기간제·파트타임·대체직·보조직·퇴직자 재채용·체험형 인턴 0건
  · 상시 인재풀 공고 미포함(데이터 + 화면)
  · 기관 로고 25곳 전부 로드(naturalWidth > 0) — 목록·기관별·상세·달력 상세
  · 업권 필터(**시중은행** · **지방은행** · **국책은행** · 인터넷은행 · 상호금융 … ) · 기관·채용구분 필터, D-3, 검색
  · 날짜 클릭 → 그날 마감 목록 → 공고 상세 모달(원문 링크)
  · 마감일 미정 섹션
  · 은행별 카드 → 목록 이동
  · 모바일 390px 가로 스크롤 0
  · 콘솔/페이지 에러 0
"""
import functools
import http.server
import json
import os
import re
import socketserver
import sys
import threading

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = 8793
BASE = f"http://127.0.0.1:{PORT}/"

results = []
POOL_RE = re.compile(r"인재\s*pool|인력\s*pool|talent\s*pool|인재풀|인력풀|상시\s*pool|"
                     r"상시\s*등록|상시\s*모집|상시\s*채용", re.I)
# 수집에서 빠져 있어야 하는 비정규 고용형태
CONTRACT_RE = re.compile(
    r"계약직|계약\s*인력|계약제|일반\s*계약|전문\s*계약|업무\s*지원\s*계약|기간제|기간직|"
    r"임시직|단기\s*(계약|근로|직)|촉탁|위촉직|산전\s*후|대체직|파트\s*타임|파트\s*타이머|"
    r"시간제|시간\s*선택제|단시간|아르바이트|사무\s*지원직|사무\s*보조|업무\s*보조|영업\s*보조|"
    r"퇴직\s*직원\s*재채용|체험형\s*인턴|준\s*정규직|비정규직", re.I)
BAD_CATEGORIES = {"계약직", "파트타임", "인턴", "수시"}


def num(text):
    """'333건' → 333"""
    digits = re.sub(r"[^0-9]", "", text or "")
    return int(digits) if digits else 0


def check(name, cond, detail=""):
    results.append((bool(cond), name, detail))
    print(("  ✅ " if cond else "  ❌ ") + name + (f"  — {detail}" if detail else ""), flush=True)


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


IGNORE_ERR = ("cdn.jsdelivr.net", "ERR_FAILED", "Failed to load resource")


def _console_watch(bucket):
    """바깥 CDN 을 막아 생기는 자원 로드 실패는 앱 오류가 아니므로 뺀다."""
    def handler(msg):
        if msg.type != "error":
            return
        text = msg.text
        if any(k in text for k in IGNORE_ERR):
            return
        bucket.append(text)
    return handler


def serve():
    handler = functools.partial(QuietHandler, directory=ROOT)
    socketserver.TCPServer.allow_reuse_address = True
    httpd = socketserver.ThreadingTCPServer(("127.0.0.1", PORT), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd


def images(page, selector):
    """선택자에 걸린 img 들의 로드 상태를 돌려준다."""
    return page.eval_on_selector_all(
        selector,
        "els => els.map(e => ({src: e.getAttribute('src') || '', "
        "alt: e.getAttribute('alt') || '', "
        "ok: e.complete && e.naturalWidth > 0, w: e.naturalWidth}))")


def main():
    env = dict(os.environ)
    deps = ":".join([
        "/workspace/.chromedeps/root/usr/lib/x86_64-linux-gnu",
        "/workspace/.chromedeps/usr/lib/x86_64-linux-gnu",
        "/workspace/.chromedeps/root/lib/x86_64-linux-gnu",
        "/workspace/.chromedeps/lib/x86_64-linux-gnu",
        "/workspace/.tools/root/usr/lib/x86_64-linux-gnu",
    ])
    env["LD_LIBRARY_PATH"] = deps + ":" + env.get("LD_LIBRARY_PATH", "")
    chrome = "/workspace/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome"
    launch_kw = {"headless": True, "env": env}
    if os.path.exists(chrome):
        launch_kw["executable_path"] = chrome

    data = json.load(open(os.path.join(ROOT, "data", "jobs.json"), encoding="utf-8"))
    jobs = data["jobs"]
    today = data["today"]
    deadline_jobs = [j for j in jobs if j["date_kind"] == "deadline"]
    undated = [j for j in jobs if j["date_kind"] != "deadline"]
    # 시험용 날짜: 마감 공고가 가장 많은 날
    by_day = {}
    for j in deadline_jobs:
        by_day.setdefault(j["end_date"], []).append(j)
    busy_day = sorted(by_day.items(), key=lambda kv: (-len(kv[1]), kv[0]))[0]

    print(f"데이터: 전체 {len(jobs)}건 · 마감일 있음 {len(deadline_jobs)}건 · "
          f"마감일 미정 {len(undated)}건 · 시험 날짜 {busy_day[0]} ({len(busy_day[1])}건)")

    insts = json.load(open(os.path.join(ROOT, "data", "institutions.json"),
                           encoding="utf-8"))["institutions"]

    httpd = serve()
    errors = []
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(**launch_kw)
            ctx = browser.new_context(viewport={"width": 1280, "height": 900})
            page = ctx.new_page()

            def wire(p):
                p.on("console", _console_watch(errors))
                p.on("pageerror", lambda e: errors.append(str(e)))
                # 바깥 CDN 폰트는 시험 환경에서 못 받을 수 있으니 막고 오류 집계에서 뺀다
                p.route("**cdn.jsdelivr.net/**", lambda r: r.abort())

            wire(page)
            page.goto(BASE, wait_until="networkidle")
            page.wait_for_selector("#calGrid .cal-cell.has", timeout=15000)

            # ── 1. 요약·기본 상태
            check("상단 요약 — 전체 공고 수",
                  num(page.inner_text("#statAll")) == len(jobs),
                  page.inner_text("#statAll"))
            check("상단 요약 — 진행중 건수",
                  num(page.inner_text("#statOpen")) == len(deadline_jobs),
                  page.inner_text("#statOpen"))
            check("상단 스탬프에 업데이트 시각·제외 건수",
                  "업데이트" in page.inner_text("#stampText")
                  and "제외" in page.inner_text("#stampText"),
                  page.inner_text("#stampText")[:80])
            legend = page.inner_text(".cal-legend")
            check("달력 범례에 시중은행·지방은행·국책은행 모두 표기",
                  all(k in legend for k in ("시중은행", "지방은행", "국책은행")),
                  legend.replace("\n", " "))

            # ── 2. 3탭 전환
            check("기본 탭 = 달력", page.locator("#viewCalendar").is_visible())
            page.click('#viewTabs button[data-view="list"]')
            page.wait_for_timeout(250)
            check("목록 탭 전환", page.locator("#viewList").is_visible()
                  and page.locator("#viewCalendar").is_hidden())
            check("목록 탭 해시 #list", page.evaluate("location.hash") == "#list",
                  page.evaluate("location.hash"))
            page.click('#viewTabs button[data-view="banks"]')
            page.wait_for_timeout(250)
            check("은행별 탭 전환", page.locator("#viewBanks").is_visible())
            check("은행별 탭 해시 #banks", page.evaluate("location.hash") == "#banks")
            page.click('#viewTabs button[data-view="calendar"]')
            page.wait_for_timeout(250)
            check("달력 탭 복귀 · 해시 #calendar",
                  page.locator("#viewCalendar").is_visible()
                  and page.evaluate("location.hash") == "#calendar")

            # ── 3. 해시 딥링크로 바로 열기
            for h, sel in (("#list", "#viewList"), ("#banks", "#viewBanks"),
                           ("#calendar", "#viewCalendar")):
                p2 = ctx.new_page()
                wire(p2)
                p2.goto(BASE + h, wait_until="networkidle")
                p2.wait_for_timeout(500)
                check(f"딥링크 {h} 로 바로 열림", p2.locator(sel).is_visible())
                p2.close()

            # ── 4. 정규직만 — 비정규 계약직 미포함
            contract_titles = [j["title"] for j in jobs
                               if CONTRACT_RE.search(j["title"])
                               or CONTRACT_RE.search(j.get("category_raw") or "")]
            check("데이터에 비정규(계약직·기간제·파트타임 등) 공고 0건",
                  not contract_titles, str(contract_titles[:3]))
            bad_cat = [j["title"] for j in jobs if j.get("category") in BAD_CATEGORIES]
            check("채용구분에 계약직·파트타임·인턴 항목 0건", not bad_cat, str(bad_cat[:3]))
            check("메타에 계약직 제외 건수 기록",
                  isinstance(data["stats"].get("excluded_contract"), int)
                  and data["stats"]["excluded_contract"] > 0,
                  str(data["stats"].get("excluded_contract")))
            check("메타에 제외 사유별 집계",
                  bool(data["stats"].get("excluded_contract_reasons")),
                  str(data["stats"].get("excluded_contract_reasons"))[:70])
            cat_options = page.eval_on_selector_all(
                "#catSel option", "els => els.map(e => e.textContent.trim())")
            check("채용구분 선택지에 계약직 없음",
                  not any(c in BAD_CATEGORIES for c in cat_options), str(cat_options))

            # ── 4b. 기관 로고 — 파일·경로 먼저
            check(f"기관 {len(insts)}곳 모두 로고 경로 보유",
                  all(i.get("logo") for i in insts),
                  str([i["id"] for i in insts if not i.get("logo")]))
            missing = [i["logo"] for i in insts
                       if i.get("logo") and not os.path.exists(os.path.join(ROOT, i["logo"]))]
            check("로고 파일이 저장소에 실제 존재", not missing, str(missing))

            # ── 4c. 업권 구성 — 시중은행·지방은행·국책은행·인터넷은행
            def ids_of(group):
                return {i["id"] for i in insts if i.get("group") == group}

            check("시중은행 6곳(KB·신한·하나·우리·NH·iM)",
                  ids_of("commercial") == {"kb", "shinhan", "hana", "woori", "nh", "im"},
                  str(sorted(ids_of("commercial"))))
            check("지방은행 5곳(BNK부산·BNK경남·JB전북·JB광주·제주)",
                  ids_of("regional") == {"busan", "kn", "jb", "kj", "jeju"},
                  str(sorted(ids_of("regional"))))
            check("국책은행 3곳(KDB산업·IBK기업·한국수출입)",
                  ids_of("policy") == {"kdb", "ibk", "kexim"},
                  str(sorted(ids_of("policy"))))
            check("인터넷은행 3곳(케이·카카오·토스)",
                  ids_of("internet") == {"kbank", "kakao", "toss"},
                  str(sorted(ids_of("internet"))))
            check("옛 그룹값 major5 가 데이터에 남아있지 않음",
                  not any(i.get("group") == "major5" for i in insts)
                  and not any(j.get("group") == "major5" for j in jobs))
            check("지방은행·국책은행 로고 파일 8개 존재",
                  all(i.get("logo") and os.path.exists(os.path.join(ROOT, i["logo"]))
                      for i in insts if i.get("group") in ("regional", "policy")),
                  str([i.get("logo") for i in insts
                       if i.get("group") in ("regional", "policy")]))
            src_ids = {s["id"]: s for s in data.get("sources", [])}
            check("소스 22곳에 지방은행 5곳·국책은행 3곳·알리오 교차확인이 포함",
                  {"busan", "kn", "jb", "kj", "jeju", "kdb", "ibk", "kexim", "alio"}
                  <= set(src_ids) and len(data.get("sources", [])) == 22,
                  str(sorted(src_ids)))
            bad_src = [s["id"] for s in data.get("sources", []) if not s["ok"]]
            check("소스 전부 수집 성공(부분 실패 0)", not bad_src, str(bad_src))
            pol_jobs = [j for j in jobs if j["group"] in ("regional", "policy")]
            check("지방·국책은행 공고의 institution_id 가 해당 기관 중 하나",
                  all(j["institution_id"] in ({"busan", "kn", "jb", "kj", "jeju"}
                                               | {"kdb", "ibk", "kexim"}) for j in pol_jobs),
                  str(sorted({j["institution_id"] for j in pol_jobs})))

            # ── 5. 상시 인재풀 미포함
            pool_titles = [j["title"] for j in jobs if POOL_RE.search(j["title"])]
            check("데이터에 상시 인재풀 공고 0건", not pool_titles, str(pool_titles[:2]))
            check("메타에 인재풀 제외 건수 기록",
                  isinstance(data["stats"].get("excluded_pool"), int)
                  and data["stats"]["excluded_pool"] > 0,
                  str(data["stats"].get("excluded_pool")))
            woori = [j for j in jobs if j["institution"] == "우리은행"]
            check("우리은행 인재풀 공고 미노출", len(woori) == 0, f"{len(woori)}건")

            # ── 5. 목록 필터
            page.click('#viewTabs button[data-view="list"]')
            page.wait_for_timeout(200)
            total_n = len(jobs)
            check("목록 전체 건수 일치",
                  num(page.inner_text("#listCount")) == total_n,
                  page.inner_text("#listCount"))
            check("목록 카드 수 = 전체 건수",
                  page.locator("#jobList .job").count() == total_n,
                  str(page.locator("#jobList .job").count()))
            list_logos = images(page, "#jobList .job .bank-logo img")
            check("목록 카드 로고 수 = 공고 수", len(list_logos) == total_n,
                  f"{len(list_logos)} / 기대 {total_n}")
            check("목록 카드 로고 전부 로드(naturalWidth>0)",
                  list_logos and all(i["ok"] for i in list_logos),
                  str([i["src"] for i in list_logos if not i["ok"]][:3]))
            check("목록 카드 로고 alt 에 기관명",
                  list_logos and all("로고" in i["alt"] for i in list_logos),
                  str(list_logos[0]["alt"] if list_logos else ""))

            SECTORS = [("commercial", "시중은행"), ("regional", "지방은행"), ("policy", "국책은행"),
                       ("internet", "인터넷은행"), ("mutual_hq", "상호금융 중앙회"),
                       ("mutual_local", "개별 상호금융"), ("association", "은행연합회")]
            seg_labels = page.eval_on_selector_all(
                "#sectorSeg button", "els => els.map(e => e.textContent.trim())")
            check("업권 세그먼트 = 전체·시중은행·지방은행·국책은행·인터넷은행·상호금융 중앙회·개별 상호금융·은행연합회",
                  seg_labels == ["전체"] + [lab for _, lab in SECTORS], str(seg_labels))
            check("옛 분류(5대·iM은행) 표기 사라짐",
                  not any("5대" in s for s in seg_labels), str(seg_labels))
            for sector, label in SECTORS:
                page.click(f'#sectorSeg button[data-sector="{sector}"]')
                page.wait_for_timeout(200)
                expect = len([j for j in jobs if j["group"] == sector])
                check(f"업권 필터 — {label} 건수",
                      num(page.inner_text("#listCount")) == expect,
                      f"{page.inner_text('#listCount')} / 기대 {expect}")
                if expect:
                    tags = page.eval_on_selector_all(
                        "#jobList .job .tag[class*='group-']",
                        "els => els.map(e => e.textContent.trim())")
                    check(f"업권 필터 — 카드가 모두 {label}",
                          tags and all(g == label for g in tags), str(set(tags)))
                else:
                    check(f"업권 필터 — {label} 0건이면 빈 상태 안내",
                          page.locator("#listEmpty").is_visible())

            page.click('#sectorSeg button[data-sector="all"]')
            page.wait_for_timeout(150)
            page.select_option("#instSel", "kb")
            page.wait_for_timeout(200)
            kb_n = len([j for j in jobs if j["institution_id"] == "kb"])
            check("기관 필터 — KB국민은행",
                  num(page.inner_text("#listCount")) == kb_n,
                  f"{page.inner_text('#listCount')} / 기대 {kb_n}")
            check("기관 필터 후 제목 표시",
                  "KB국민은행" in page.inner_text("#listTitle"), page.inner_text("#listTitle"))

            page.click("#listReset")
            page.wait_for_timeout(200)
            cats = page.eval_on_selector_all(
                "#catSel option", "els => els.map(e => e.value).filter(v => v !== 'all')")
            if cats:
                page.select_option("#catSel", cats[0])
                page.wait_for_timeout(200)
                cat_n = len([j for j in jobs if j["category"] == cats[0]])
                check(f"채용구분 필터 — {cats[0]}",
                      num(page.inner_text("#listCount")) == cat_n,
                      f"{page.inner_text('#listCount')} / 기대 {cat_n}")
                page.click("#listReset")
                page.wait_for_timeout(150)

            # D-3
            page.click("#d3Only")
            page.wait_for_timeout(200)
            d3_n = len([j for j in deadline_jobs
                        if 0 <= (__import__("datetime").date.fromisoformat(j["end_date"])
                                 - __import__("datetime").date.fromisoformat(today)).days <= 3])
            check("D-3 마감임박 필터",
                  num(page.inner_text("#listCount")) == d3_n,
                  f"{page.inner_text('#listCount')} / 기대 {d3_n}")
            check("D-3 토글 눌림 표시", page.get_attribute("#d3Only", "aria-pressed") == "true")
            page.click("#d3Only")
            page.wait_for_timeout(150)

            # 검색
            sample = sorted(jobs, key=lambda j: len(j["title"]))[3]["title"][:6]
            page.fill("#q", sample)
            page.wait_for_timeout(400)
            check("검색 — 결과가 줄고 제목에 검색어 포함",
                  page.locator("#jobList .job").count() > 0
                  and page.inner_text("#listTitle").find("‘") >= 0,
                  f"{page.locator('#jobList .job').count()}건 / {page.inner_text('#listTitle')}")
            page.click("#qClear")
            page.wait_for_timeout(300)
            check("검색 지우면 전체 복귀",
                  num(page.inner_text("#listCount")) == total_n,
                  page.inner_text("#listCount"))

            # ── 6. 달력: 날짜 클릭 → 목록 → 상세 모달
            page.click('#viewTabs button[data-view="calendar"]')
            page.wait_for_timeout(300)
            day_iso, day_jobs = busy_day
            year, month, dd = map(int, day_iso.split("-"))
            # 오늘이 있는 달로 이동
            for _ in range(24):
                title = page.inner_text("#calTitle")
                if f"{year}년 {month}월" == title:
                    break
                page.click("#calNext" if (year, month) > (
                    int(title.split("년")[0]), int(title.split("년")[1].split("월")[0].strip()))
                    else "#calPrev")
                page.wait_for_timeout(150)
            check("달력이 해당 월로 이동", page.inner_text("#calTitle") == f"{year}년 {month}월",
                  page.inner_text("#calTitle"))
            cell = page.locator(f'#calGrid .cal-cell[data-date="{day_iso}"]')
            check("달력 칸에 마감 공고 표시", cell.count() == 1 and "has" in (cell.get_attribute("class") or ""))
            cell.click()
            page.wait_for_timeout(300)
            check("날짜 클릭 → 그날 마감 목록 열림",
                  page.locator("#dayPanel").is_visible()
                  and num(page.inner_text("#dayCount")) == len(day_jobs),
                  page.inner_text("#dayCount"))
            check("날짜 목록 카드 수 일치",
                  page.locator("#dayList .job").count() == len(day_jobs),
                  str(page.locator("#dayList .job").count()))
            day_logos = images(page, "#dayList .job .bank-logo img")
            check("달력 상세 로고 전부 로드",
                  day_logos and all(i["ok"] for i in day_logos),
                  f"{len(day_logos)}장 / 실패 {[i['src'] for i in day_logos if not i['ok']][:2]}")

            page.locator("#dayList .job").first.click()
            page.wait_for_timeout(300)
            check("공고 카드 → 상세 모달", page.locator("#modal").is_visible())
            check("모달에 제목", len(page.inner_text("#modalTitle")) > 1, page.inner_text("#modalTitle")[:40])
            meta_text = page.inner_text("#modalMeta")
            check("모달에 업권·채용구분·접수기간",
                  all(k in meta_text for k in ("업권", "채용구분", "접수기간")), meta_text[:80])
            modal_logo = images(page, "#modalBadge img")
            check("모달에 기관 로고 표시(로드됨)",
                  len(modal_logo) == 1 and modal_logo[0]["ok"],
                  str(modal_logo))
            href = page.get_attribute("#modalLink", "href")
            check("모달 원문 링크", bool(href) and href.startswith("http"), str(href)[:60])
            check("모달 링크 새 창", page.get_attribute("#modalLink", "target") == "_blank")
            page.keyboard.press("Escape")
            page.wait_for_timeout(250)
            check("ESC 로 모달 닫힘", page.locator("#modal").is_hidden())

            # ── 7. 마감일 미정 섹션
            check("마감일 미정 섹션 노출", page.locator("#undatedSection").is_visible())
            check("마감일 미정 건수",
                  num(page.inner_text("#undatedCount")) == len(undated),
                  f"{page.inner_text('#undatedCount')} / 기대 {len(undated)}")
            if undated:
                check("마감일 미정 카드 렌더",
                      page.locator("#undatedList .job").count() == len(undated),
                      str(page.locator("#undatedList .job").count()))
                check("마감일 미정 카드에 '게시' 표기",
                      "게시" in page.inner_text("#undatedList").replace("\n", " "),
                      page.inner_text("#undatedList")[:60])

            # ── 8. 은행별 카드
            page.click('#viewTabs button[data-view="banks"]')
            page.wait_for_timeout(300)
            cards = page.locator("#bankGrid .bank-card")
            check("은행별 카드 수", cards.count() >= 14, str(cards.count()))
            check("은행별 카드 수 = 등록 기관 수", cards.count() == len(insts),
                  f"{cards.count()} / 기대 {len(insts)}")
            bank_logos = images(page, "#bankGrid .bank-card .bank-logo img")
            check("은행별 카드 로고 수 = 기관 수", len(bank_logos) == len(insts),
                  f"{len(bank_logos)} / 기대 {len(insts)}")
            check("은행별 카드 로고 전부 로드(naturalWidth>0) · 기관별 다른 파일",
                  bank_logos and all(i["ok"] for i in bank_logos)
                  and len({i["src"] for i in bank_logos}) >= 14,
                  f"실패 {[i['src'] for i in bank_logos if not i['ok']][:3]} / "
                  f"종류 {len({i['src'] for i in bank_logos})}")
            bank_logo_box = page.locator('#bankGrid .bank-card .bank-logo').first.bounding_box() or {}
            check("카드 로고가 배지 안에 비율 유지로 들어감",
                  bank_logo_box.get("width", 0) >= 40 and bank_logo_box.get("height", 0) >= 30,
                  str(bank_logo_box))
            check("은행별 카드에 진행중 건수·대표 공고",
                  "진행중" in cards.first.inner_text() and cards.first.locator("li").count() >= 1)
            pol_cards = page.locator(
                '#bankGrid .bank-card[data-inst="busan"], #bankGrid .bank-card[data-inst="kn"], '
                '#bankGrid .bank-card[data-inst="jb"], #bankGrid .bank-card[data-inst="kj"], '
                '#bankGrid .bank-card[data-inst="jeju"], #bankGrid .bank-card[data-inst="kdb"], '
                '#bankGrid .bank-card[data-inst="ibk"], #bankGrid .bank-card[data-inst="kexim"]')
            check("은행별 — 지방은행 5 + 국책은행 3 카드", pol_cards.count() == 8,
                  str(pol_cards.count()))
            pol_logos = images(page,
                               '#bankGrid .bank-card[data-inst="busan"] .bank-logo img, '
                               '#bankGrid .bank-card[data-inst="kn"] .bank-logo img, '
                               '#bankGrid .bank-card[data-inst="jb"] .bank-logo img, '
                               '#bankGrid .bank-card[data-inst="kj"] .bank-logo img, '
                               '#bankGrid .bank-card[data-inst="jeju"] .bank-logo img, '
                               '#bankGrid .bank-card[data-inst="kdb"] .bank-logo img, '
                               '#bankGrid .bank-card[data-inst="ibk"] .bank-logo img, '
                               '#bankGrid .bank-card[data-inst="kexim"] .bank-logo img')
            check("은행별 — 지방·국책은행 로고 8장 로드(naturalWidth>0)",
                  len(pol_logos) == 8 and all(i["ok"] for i in pol_logos),
                  str([(i["src"], i["w"]) for i in pol_logos]))
            check("은행별 — 지방·국책은행 카드에 업권 표기 일치",
                  all(("지방은행" if pol_cards.nth(i).get_attribute("data-inst") in
                       ("busan", "kn", "jb", "kj", "jeju") else "국책은행")
                      in pol_cards.nth(i).inner_text() for i in range(pol_cards.count())),
                  pol_cards.first.inner_text().replace("\n", " ")[:60])

            card = page.locator('#bankGrid .bank-card[data-inst="kb"]')
            card.click()
            page.wait_for_timeout(400)
            check("기관 카드 클릭 → 목록 탭 이동", page.locator("#viewList").is_visible())
            check("기관 카드 클릭 → 해당 기관 필터",
                  page.input_value("#instSel") == "kb"
                  and num(page.inner_text("#listCount")) == kb_n,
                  f"{page.input_value('#instSel')} / {page.inner_text('#listCount')}")

            # ── 9. 모바일 390px
            mob = ctx.new_page()
            wire(mob)
            mob.set_viewport_size({"width": 390, "height": 844})
            mob.goto(BASE, wait_until="networkidle")
            mob.wait_for_selector("#calGrid .cal-cell.has", timeout=15000)
            check("모바일 — 가로 스크롤 0",
                  mob.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1"),
                  mob.evaluate("document.documentElement.scrollWidth + '/' + window.innerWidth"))
            mob.click('#viewTabs button[data-view="list"]')
            mob.wait_for_timeout(300)
            check("모바일 — 목록 탭 가로 스크롤 0",
                  mob.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1"),
                  mob.evaluate("document.documentElement.scrollWidth + '/' + window.innerWidth"))
            mob.click('#viewTabs button[data-view="banks"]')
            mob.wait_for_timeout(300)
            check("모바일 — 은행별 탭 가로 스크롤 0",
                  mob.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1"),
                  mob.evaluate("document.documentElement.scrollWidth + '/' + window.innerWidth"))
            mob_logos = images(mob, "#bankGrid .bank-card .bank-logo img")
            check("모바일 — 은행별 카드 로고 전부 로드",
                  mob_logos and all(i["ok"] for i in mob_logos), str(len(mob_logos)))
            mob.locator("#bankGrid .bank-card").first.click()
            mob.wait_for_timeout(300)
            mob.locator("#jobList .job").first.click()
            mob.wait_for_timeout(400)
            check("모바일 — 상세 바텀시트 열림", mob.locator("#modal").is_visible())
            box = mob.locator(".modal-card").bounding_box() or {}
            check("모바일 시트가 화면 아래에 붙음",
                  box.get("width", 0) >= 380 and box.get("y", 0) > 100
                  and box.get("y", 0) + box.get("height", 0) <= 845,
                  f"w={box.get('width')} y={box.get('y')} h={box.get('height')}")
            mob.keyboard.press("Escape")
            mob.screenshot(path="/workspace/downloads/bank_jobs_mobile.png", full_page=False)

            desktop_note = sorted(set(errors))
            check("콘솔·페이지 에러 0", not desktop_note, "; ".join(desktop_note[:3]))
            browser.close()
    finally:
        httpd.shutdown()

    ok = sum(1 for r in results if r[0])
    print(f"\n결과: {ok}/{len(results)} 통과")
    if ok != len(results):
        for good, name, detail in results:
            if not good:
                print(f"  실패: {name} {detail}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
