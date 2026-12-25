#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""은행 채용모아 — 「지방이전」 탭 로컬 HTTP 서버 + Playwright 검증.

확인 항목
  · 지방이전 탭(#relocation) 진입 · 지도·콜아웃·권역 목록·기관 카드·수집 상태 렌더
  · 권역 클릭 → 시·도 viewBox 확대 + 시·군·구 경계 표시 + 목록 필터
  · 시·군·구 클릭 → 안내 패널(세부 입지 미확정 문구)
  · '전체 보기' → 전국 지도로 축소(viewBox 복귀)
  · 정규직만 · 기존 달력/목록/은행별 탭 동작 유지
  · 모바일 390px 가로 스크롤 0
  · 스크린샷 저장(데스크톱·확대·모바일)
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
PORT = 8794
BASE = f"http://127.0.0.1:{PORT}/"
SHOTS = "/workspace/downloads"

results = []


def check(name, cond, detail=""):
    results.append((bool(cond), name, detail))
    print(("  ✅ " if cond else "  ❌ ") + name + (f"  — {detail}" if detail else ""), flush=True)


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def serve():
    handler = functools.partial(QuietHandler, directory=ROOT)
    socketserver.TCPServer.allow_reuse_address = True
    httpd = socketserver.ThreadingTCPServer(("127.0.0.1", PORT), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd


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

    inst_doc = json.load(open(os.path.join(ROOT, "data", "relocation_institutions.json"), encoding="utf-8"))
    reloc = json.load(open(os.path.join(ROOT, "data", "relocation_jobs.json"), encoding="utf-8"))
    sgg = json.load(open(os.path.join(ROOT, "data", "relocation_sigungu.json"), encoding="utf-8"))
    jobs = reloc["jobs"]
    n_inst = len(inst_doc["institutions"])

    httpd = serve()
    errors = []
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(**launch_kw)
            ctx = browser.new_context(viewport={"width": 1280, "height": 900})
            page = ctx.new_page()

            IGNORE = ("cdn.jsdelivr.net", "ERR_FAILED", "Failed to load resource")

            def wire(p):
                p.on("console", lambda m: errors.append(m.text)
                     if m.type == "error" and not any(k in m.text for k in IGNORE) else None)
                p.on("pageerror", lambda e: errors.append(str(e)))
                p.route("**cdn.jsdelivr.net/**", lambda r: r.abort())

            wire(page)
            page.goto(BASE + "#relocation", wait_until="networkidle")
            page.wait_for_selector("#viewRelocation:not([hidden])", timeout=15000)
            page.wait_for_selector("#relocMap .reloc-prov.on", timeout=15000)
            page.wait_for_timeout(400)

            # ── 1. 기본 렌더
            check("지방이전 탭 — 해시 #relocation 으로 열림", page.locator("#viewRelocation").is_visible())
            check("지도 — 시·도 17개 경로 렌더",
                  page.locator("#relocMap .reloc-prov").count() == 17,
                  str(page.locator("#relocMap .reloc-prov").count()))
            n_on = sum(len(r["provinces"]) for r in inst_doc["regions"])
            check("지도 — 권역 시·도 강조(전남·광주 포함 8개 시도)", page.locator("#relocMap .reloc-prov.on").count() == n_on,
                  f'{page.locator("#relocMap .reloc-prov.on").count()} / {n_on}')
            check("지도 — 권역 콜아웃 7개", page.locator("#relocCallouts .reloc-callout").count() == 7,
                  str(page.locator("#relocCallouts .reloc-callout").count()))
            check("권역 목록 7개", page.locator("#relocRegionList .reloc-region-chip").count() == 7)
            check("권역 세그먼트 — 전체 + 7개", page.locator("#relocRegionSeg button").count() == 8)
            check("기관 카드 24곳", page.locator("#relocInstGrid .reloc-inst-card").count() == n_inst,
                  str(page.locator("#relocInstGrid .reloc-inst-card").count()))
            check("기관 선택 옵션 25개(전체+24)", page.locator("#relocInstSel option").count() == n_inst + 1)
            check("공고 목록 건수 표시", page.inner_text("#relocListCount") == f"{len(jobs)}건",
                  page.inner_text("#relocListCount"))
            check("공고 카드 수 = 데이터 건수",
                  page.locator("#relocJobList .job").count() == len(jobs),
                  str(page.locator("#relocJobList .job").count()))
            check("상단 카운트 표시", "진행중" in page.inner_text("#relocCount"), page.inner_text("#relocCount"))
            check("수집 상태 — 24곳 표시", page.locator("#relocStatusList .reloc-status").count() == n_inst)
            check("수집 상태 — 경로 정상 건수 요약", "/" in page.inner_text("#relocStatusCount"),
                  page.inner_text("#relocStatusCount"))
            check("출처 표기(국토교통부 보도자료)",
                  "국토교통부 보도자료(2026.12.23" in page.inner_text("#relocMapPanel"))
            check("법령 개정·협의 단서 문구", "관련 법 개정 및 협의 후 추진" in page.inner_text("#viewRelocation"))

            # 정규직만: 계약직·인턴·기간제·위촉직 제목이 섞여 있지 않아야 한다
            bad = re.compile(r"계약직|기간제|위촉직|인턴|파트타임|시간제|아르바이트|대체직")
            titles = page.eval_on_selector_all("#relocJobList .job .job-title", "els => els.map(e => e.textContent)")
            check("공고 목록 — 비정규(계약직·인턴 등) 0건", not any(bad.search(t) for t in titles),
                  "; ".join(t for t in titles if bad.search(t))[:120])

            page.screenshot(path=os.path.join(SHOTS, "bank_jobs_relocation_desktop.png"), full_page=True)

            # ── 2. 권역 클릭 → 확대 + 시·군·구
            vb0 = page.get_attribute("#relocMap", "viewBox")
            page.locator("#relocRegionList .reloc-region-chip[data-region=\"jeonbuk\"]").click()
            page.wait_for_timeout(650)
            vb1 = page.get_attribute("#relocMap", "viewBox")
            check("권역 클릭 — 지도 확대(viewBox 변경)", vb0 != vb1, f"{vb0} → {vb1}")
            check("권역 클릭 — 시·군·구 경계 표시",
                  page.locator("#relocSigungu .reloc-sgg").count() == len(sgg["provinces"]["jeonbuk"]),
                  f'{page.locator("#relocSigungu .reloc-sgg").count()} / {len(sgg["provinces"]["jeonbuk"])}')
            check("권역 클릭 — 콜아웃 숨김(zoomed)", "zoomed" in (page.get_attribute("#relocMap", "class") or ""))
            check("권역 클릭 — 목록 필터 제목", "전북 권역" in page.inner_text("#relocListTitle"),
                  page.inner_text("#relocListTitle"))
            expect_j = [j for j in jobs if j["region_id"] == "jeonbuk"]
            check("권역 클릭 — 공고 목록 필터",
                  page.locator("#relocJobList .job").count() == len(expect_j),
                  f'{page.locator("#relocJobList .job").count()} vs {len(expect_j)}')
            check("권역 클릭 — 기관 카드 필터(전북 12곳)",
                  page.locator("#relocInstGrid .reloc-inst-card").count() == 12,
                  str(page.locator("#relocInstGrid .reloc-inst-card").count()))
            check("확대 시 뒤로 버튼 보임", page.locator("#relocMapBack").is_visible())
            page.evaluate("document.querySelector('.topbar').style.visibility='hidden'")
            page.locator("#relocMapPanel").screenshot(path=os.path.join(SHOTS, "bank_jobs_relocation_zoom_jeonbuk.png"))
            page.evaluate("document.querySelector('.topbar').style.visibility=''")

            # 시·군·구 클릭 → 안내 패널
            hub = page.locator("#relocSigungu .reloc-sgg.hub").first
            if hub.count():
                hub.click()
                page.wait_for_timeout(200)
                check("시·군·구 클릭 — 안내 패널 표시",
                      page.locator("#relocSggInfo").is_visible()
                      and "미확정" in page.inner_text("#relocSggInfo"),
                      page.inner_text("#relocSggInfo")[:80])
            else:
                check("시·군·구 클릭 — 안내 패널 표시", False, "hub sigungu 없음")

            # ── 3. 전체 보기 → 축소
            page.click("#relocMapBack")
            page.wait_for_timeout(650)
            vb2 = page.get_attribute("#relocMap", "viewBox")
            check("전체 보기 — 전국 viewBox 복귀", vb2.strip().replace(".0", "") == "0 0 560 1048", vb2)
            check("전체 보기 — 시·군·구 레이어 제거", page.locator("#relocSigungu .reloc-sgg").count() == 0)
            check("전체 보기 — 필터 해제", page.inner_text("#relocListTitle") == "전체 권역",
                  page.inner_text("#relocListTitle"))

            # ── 4. 경북(우체국금융개발원 김천시 명시) 확대
            page.locator('#relocCallouts .reloc-callout[data-region="gyeongbuk"] rect').click()
            page.wait_for_timeout(650)
            check("지도 콜아웃 클릭 — 경북 확대", "경북 권역" in page.inner_text("#relocListTitle"),
                  page.inner_text("#relocListTitle"))
            hub2 = page.locator("#relocSigungu .reloc-sgg.hub")
            check("경북 — 김천시 혁신도시 강조", hub2.count() == 1 and hub2.get_attribute("data-name") == "김천시",
                  hub2.first.get_attribute("data-name") if hub2.count() else "")
            page.evaluate("document.querySelector('.topbar').style.visibility='hidden'")
            page.locator("#relocMapPanel").screenshot(path=os.path.join(SHOTS, "bank_jobs_relocation_zoom_gyeongbuk.png"))
            page.evaluate("document.querySelector('.topbar').style.visibility=''")

            # 기관 카드 → 기관 필터
            page.click("#relocMapBack")
            page.wait_for_timeout(500)
            card = page.locator('#relocInstGrid .reloc-inst-card[data-inst="posid"]')
            card.click()
            page.wait_for_timeout(200)
            check("기관 카드 클릭 — 기관 필터", page.input_value("#relocInstSel") == "posid",
                  page.input_value("#relocInstSel"))
            check("기관 카드 — 우체국금융개발원 이전지 김천시 표시",
                  "김천시" in page.inner_text('#relocInstGrid .reloc-inst-card[data-inst="posid"]'))
            page.click("#relocReset")

            # 공고 카드 클릭 → 모달
            if jobs:
                page.locator("#relocJobList .job").first.click()
                page.wait_for_timeout(300)
                check("공고 카드 클릭 — 상세 모달", page.locator("#modal").is_visible())
                check("상세 모달 — 이전 권역·예정지 표시", "이전 권역" in page.inner_text("#modalMeta"))
                page.keyboard.press("Escape")
                page.wait_for_timeout(200)

            # ── 5. 기존 탭 유지
            page.click('#viewTabs button[data-view="list"]')
            page.wait_for_timeout(300)
            check("기존 목록 탭 정상", page.locator("#viewList").is_visible() and page.locator("#jobList .job").count() >= 0)
            page.click('#viewTabs button[data-view="banks"]')
            page.wait_for_timeout(300)
            check("기존 은행별 탭 정상", page.locator("#viewBanks").is_visible())
            page.click('#viewTabs button[data-view="calendar"]')
            page.wait_for_timeout(300)
            check("기존 달력 탭 정상", page.locator("#viewCalendar").is_visible())

            # ── 6. 모바일 390
            mob = ctx.new_page()
            wire(mob)
            mob.set_viewport_size({"width": 390, "height": 844})
            mob.goto(BASE + "#relocation", wait_until="networkidle")
            mob.wait_for_selector("#relocMap .reloc-prov.on", timeout=15000)
            mob.wait_for_timeout(400)
            check("모바일 — 지방이전 탭 가로 스크롤 0",
                  mob.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1"),
                  mob.evaluate("document.documentElement.scrollWidth + '/' + window.innerWidth"))
            mob.screenshot(path=os.path.join(SHOTS, "bank_jobs_relocation_mobile.png"), full_page=True)
            mob.locator("#relocRegionList .reloc-region-chip[data-region=\"sejong\"]").click()
            mob.wait_for_timeout(650)
            check("모바일 — 권역 확대 시 가로 스크롤 0",
                  mob.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1"),
                  mob.evaluate("document.documentElement.scrollWidth + '/' + window.innerWidth"))
            check("모바일 — 세종 시·군·구 표시",
                  mob.locator("#relocSigungu .reloc-sgg").count() == len(sgg["provinces"]["sejong"]))
            mob.evaluate("document.querySelector('.topbar').style.visibility='hidden'")
            mob.locator("#relocMapPanel").screenshot(path=os.path.join(SHOTS, "bank_jobs_relocation_mobile_zoom.png"))
            mob.evaluate("document.querySelector('.topbar').style.visibility=''")

            check("콘솔·페이지 에러 0", not errors, "; ".join(errors[:3]))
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
