#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""은행 채용모아 — 「조직도」 탭 로컬 HTTP 서버 + Playwright 검증.

확인 항목
  · 조직도 탭(#orgchart) 진입 · 그룹 필터(전체·시중은행(6)·특수은행(4)·협동조합중앙회(5)) · 15곳 기관 칩
  · 기관 상세 — 기관장 카드(사진·직함·성명·임기·출처), 2027-01-01 차기 내정 분리 배지
  · 조직도 트리(그룹/부문/본부/부) · 부문장·그룹장 명단(현직 vs 2027 차기 내정 분리, 사진 없음)
  · 미공개/확인 불가 표기 · 기준일·공식 조직도 URL·사진 출처
  · NH농협은행·농협중앙회 = 사용자 제공 이미지(assets/leaders/nh.jpg · nhhq.jpg, 연합뉴스 워터마크 사진 미사용)
  · 기존 4탭(달력·목록·은행별·지방이전) 동작 유지 · 모바일 390px 가로 스크롤 0
  · 스크린샷: downloads/bank_jobs_orgchart_desktop.png · _detail.png · _mobile.png
  · `--live` : 실서버 https://kind-ks.github.io/bank-jobs/#orgchart 반영 확인 + bank_jobs_orgchart_live.png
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
PORT = 8795
BASE = f"http://127.0.0.1:{PORT}/"
LIVE = "https://kind-ks.github.io/bank-jobs/"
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


def launch_kwargs():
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
    kw = {"headless": True, "env": env}
    if os.path.exists(chrome):
        kw["executable_path"] = chrome
    return kw


IGNORE = ("cdn.jsdelivr.net", "ERR_FAILED", "Failed to load resource")


def wire(p, errors):
    p.on("console", lambda m: errors.append(m.text)
         if m.type == "error" and not any(k in m.text for k in IGNORE) else None)
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.route("**cdn.jsdelivr.net/**", lambda r: r.abort())


def is_next(leader):
    return leader.get("phase") == "next" or (leader.get("phase") != "now" and "2027" in str(leader.get("basis") or ""))


def expected_leaders(inst):
    head = inst.get("head") or {}
    return [l for l in (inst.get("leaders") or [])
            if not (l.get("name") == head.get("name") and l.get("title") == head.get("title"))]


def is_safe_url(u):
    return (isinstance(u, str) and re.match(r"^https?://", u) is not None
            and not re.search(r"[\x00-\x1f\x7f]", u))


def image_loaded(page, selector):
    return page.evaluate(
        """(sel) => { const i = document.querySelector(sel);
            return !!i && i.complete && i.naturalWidth > 0; }""", selector)


def wait_img(page, selector, timeout=8000):
    try:
        page.wait_for_function(
            """(sel) => { const i = document.querySelector(sel);
                return !!i && i.complete && i.naturalWidth > 0; }""", arg=selector, timeout=timeout)
        return True
    except Exception:
        return False


def run_live(kw):
    with sync_playwright() as pw:
        browser = pw.chromium.launch(**kw)
        ctx = browser.new_context(viewport={"width": 1280, "height": 900})
        page = ctx.new_page()
        errors = []
        wire(page, errors)
        page.goto(LIVE + "#orgchart", wait_until="networkidle")
        page.wait_for_selector("#viewOrgchart:not([hidden])", timeout=30000)
        page.wait_for_selector("#orgInstChips .org-chip", timeout=30000)
        page.wait_for_timeout(800)
        check("실서버 — 해시 #orgchart 로 조직도 탭 열림",
              page.locator("#viewOrgchart").is_visible() and page.evaluate("location.hash") == "#orgchart")
        check("실서버 — 상단 탭 5개(달력·목록·은행별·지방이전·조직도)",
              page.locator("#viewTabs button").count() == 5,
              str(page.locator("#viewTabs button").all_inner_texts()))
        check("실서버 — 그룹 세그먼트 4개",
              page.locator("#orgGroupSeg button").all_inner_texts()
              == ["전체", "시중은행(6)", "특수은행(4)", "협동조합중앙회(5)"],
              str(page.locator("#orgGroupSeg button").all_inner_texts()))
        check("실서버 — 기관 칩 15곳", page.locator("#orgInstChips .org-chip").count() == 15,
              str(page.locator("#orgInstChips .org-chip").count()))
        check("실서버 — 기본 기관 상세(KB국민은행)", page.get_attribute("#orgDetail", "data-inst") == "kb"
              and page.inner_text(".org-detail-name") == "KB국민은행",
              page.inner_text(".org-detail-name"))
        ok_img = wait_img(page, ".org-head-photo img")
        check("실서버 — 기관장 사진 로드(naturalWidth>0)", ok_img and image_loaded(page, ".org-head-photo img"))

        page.locator('#orgInstChips .org-chip[data-inst="nh"]').click()
        page.wait_for_timeout(500)
        check("실서버 — NH농협은행 상세 전환·강태영 은행장",
              page.get_attribute("#orgDetail", "data-inst") == "nh"
              and page.inner_text(".org-head-name") == "강태영",
              page.inner_text(".org-head-name"))
        src_nh = page.get_attribute(".org-head-photo img", "src") or ""
        ok_nh = wait_img(page, ".org-head-photo img")
        check("실서버 — NH농협은행 사진 = 사용자 제공 assets/leaders/nh.jpg",
              src_nh.endswith("assets/leaders/nh.jpg") and ok_nh, src_nh[-40:])
        check("실서버 — NH농협은행 사진 출처 '사용자 제공 이미지'",
              "사용자 제공 이미지" in page.inner_text(".org-photo-credit")
              and "연합뉴스" not in page.inner_text(".org-photo-credit"),
              page.inner_text(".org-photo-credit"))

        page.locator('#orgInstChips .org-chip[data-inst="nhhq"]').click()
        page.wait_for_timeout(500)
        src_nhq = page.get_attribute(".org-head-photo img", "src") or ""
        ok_nhq = wait_img(page, ".org-head-photo img")
        check("실서버 — 농협중앙회 사진 = 사용자 제공 assets/leaders/nhhq.jpg",
              src_nhq.endswith("assets/leaders/nhhq.jpg") and ok_nhq, src_nhq[-40:])
        check("실서버 — 부문장 카드에 사진 없음", page.locator(".org-leaders-panel img").count() == 0)

        page.evaluate("window.scrollTo(0, document.querySelector('#orgDetail').getBoundingClientRect().top + window.scrollY - 80)")
        page.wait_for_timeout(300)
        page.screenshot(path=os.path.join(SHOTS, "bank_jobs_orgchart_live.png"))
        check("실서버 — 콘솔·페이지 에러 0", not errors, "; ".join(errors[:3]))
        browser.close()


def main():
    kw = launch_kwargs()
    org = json.load(open(os.path.join(ROOT, "data", "orgcharts.json"), encoding="utf-8"))
    insts = org["institutions"]
    inst_by_id = {i["id"]: i for i in insts}

    print("── 데이터 검증 ─────────────────────────────────────")
    check("기관 15곳", len(insts) == 15, str(len(insts)))
    groups = {g["key"]: g["ids"] for g in org["groups"]}
    check("그룹 인원 — 시중은행 6 · 특수은행 4 · 협동조합중앙회 5",
          [len(groups.get("commercial", [])), len(groups.get("policy", [])), len(groups.get("mutual_hq", []))]
          == [6, 4, 5], str({k: len(v) for k, v in groups.items()}))
    check("기준일 2026-12-25", org.get("as_of") == "2026-12-25", str(org.get("as_of")))
    check("부문장 전원 현직(now)/2027 차기(next) phase 구분",
          all(l.get("phase") in ("now", "next") for i in insts for l in (i.get("leaders") or [])))

    photo_bad, photo_missing, unsafe_urls = [], [], []
    for i in insts:
        ph = i.get("photo") or {}
        f = ph.get("file") or ""
        if not (f.startswith("assets/leaders/") and os.path.exists(os.path.join(ROOT, f))):
            photo_bad.append((i["id"], f))
        if not ph.get("credit"):
            photo_missing.append(i["id"])
        urls = [((i.get("org_chart") or {}).get("url")), ((i.get("head") or {}).get("profile_url")),
                ph.get("source_url"), ph.get("page_url"), (i.get("head_next") or {}).get("source_url")]
        urls += [s.get("url") for s in (i.get("sources") or [])]
        urls += [l.get("source_url") for l in (i.get("leaders") or [])]
        for u in urls:
            if u and not is_safe_url(u):
                unsafe_urls.append((i["id"], u))
        for l in (i.get("leaders") or []):
            if any("photo" in k.lower() or "img" in k.lower() for k in l.keys()):
                unsafe_urls.append((i["id"], "leader has photo field"))
    check("기관장 사진 15/15 로컬 번들(assets/leaders/) · 파일 존재", not photo_bad, str(photo_bad))
    check("기관장 사진 15/15 출처(credit) 표기", not photo_missing, str(photo_missing))
    check("모든 외부 URL http(s) · 제어문자 없음(safeHref 통과)", not unsafe_urls, str(unsafe_urls[:3]))
    check("부문장(leaders) 항목에 사진 필드 없음",
          all(not any("photo" in k.lower() or "img" in k.lower() for k in l.keys())
              for i in insts for l in (i.get("leaders") or [])))

    nh = inst_by_id["nh"]
    nhq = inst_by_id["nhhq"]
    check("NH농협은행 사진 = assets/leaders/nh.jpg · '사용자 제공 이미지'",
          nh["photo"]["file"] == "assets/leaders/nh.jpg" and nh["photo"]["credit"] == "사용자 제공 이미지"
          and nh["photo"].get("kind") == "user_provided",
          json.dumps(nh["photo"], ensure_ascii=False)[:120])
    check("농협중앙회 사진 = assets/leaders/nhhq.jpg · '사용자 제공 이미지'",
          nhq["photo"]["file"] == "assets/leaders/nhhq.jpg" and nhq["photo"]["credit"] == "사용자 제공 이미지"
          and nhq["photo"].get("kind") == "user_provided",
          json.dumps(nhq["photo"], ensure_ascii=False)[:120])
    check("연합뉴스 워터마크 원본 미사용(nh·nhhq 사진 source_url/page_url 비움)",
          not (nh["photo"].get("source_url") or nh["photo"].get("page_url")
               or nhq["photo"].get("source_url") or nhq["photo"].get("page_url")))
    yna_refs = [i["id"] for i in insts
                if "yna.co.kr/photo" in json.dumps(i.get("photo") or {}, ensure_ascii=False)
                or "yna.co.kr/photo" in json.dumps((i.get("photo") or {}).get("file") or "")]
    check("사진 URL 에 연합뉴스 이미지 경로 없음", not yna_refs, str(yna_refs))
    check("사용자 제공 이미지 파일이 work_orgchart 워터마크 원본과 다른 파일",
          os.path.getsize(os.path.join(ROOT, "assets", "leaders", "nh.jpg")) == 59570
          and os.path.getsize(os.path.join(ROOT, "assets", "leaders", "nhhq.jpg")) == 42902,
          f'{os.path.getsize(os.path.join(ROOT, "assets", "leaders", "nh.jpg"))} / '
          f'{os.path.getsize(os.path.join(ROOT, "assets", "leaders", "nhhq.jpg"))}')
    manifest = json.load(open(os.path.join(ROOT, "assets", "leaders", "manifest.json"), encoding="utf-8"))
    check("사진 manifest 15개 · 파일명 일치",
          len(manifest["files"]) == 15
          and sorted(f["file"] for f in manifest["files"])
          == sorted(os.path.basename(i["photo"]["file"]) for i in insts))

    # ── 로컬 HTTP 서버 + Playwright
    httpd = serve()
    errors = []
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(**kw)
            ctx = browser.new_context(viewport={"width": 1280, "height": 900})
            page = ctx.new_page()
            wire(page, errors)
            page.goto(BASE + "#orgchart", wait_until="networkidle")
            page.wait_for_selector("#viewOrgchart:not([hidden])", timeout=15000)
            page.wait_for_selector("#orgInstChips .org-chip", timeout=15000)
            page.wait_for_timeout(500)

            print("\n── 1. 조직도 탭 기본 렌더 ────────────────────────────")
            tabs = page.locator("#viewTabs button").all_inner_texts()
            check("상단 탭 5개 = 달력·목록·은행별·지방이전·조직도",
                  tabs == ["달력", "목록", "은행별", "지방이전", "조직도"], str(tabs))
            check("조직도 탭 활성 · 해시 #orgchart",
                  page.locator("#viewOrgchart").is_visible()
                  and page.get_attribute('#viewTabs button[data-view="orgchart"]', "aria-selected") == "true"
                  and page.evaluate("location.hash") == "#orgchart")
            check("안내 문구 — 기준일·대상 기관",
                  "2026년 12월 25일" in page.inner_text("#viewOrgchart")
                  and "시중은행 6곳" in page.inner_text("#viewOrgchart")
                  and "협동조합중앙회 5곳" in page.inner_text("#viewOrgchart"))
            check("기관 수 배지 15곳", page.inner_text("#orgCount") == "15곳", page.inner_text("#orgCount"))
            seg_labels = page.locator("#orgGroupSeg button").all_inner_texts()
            check("그룹 세그먼트 = 전체 · 시중은행(6) · 특수은행(4) · 협동조합중앙회(5)",
                  seg_labels == ["전체", "시중은행(6)", "특수은행(4)", "협동조합중앙회(5)"], str(seg_labels))
            check("기관 칩 15곳", page.locator("#orgInstChips .org-chip").count() == 15,
                  str(page.locator("#orgInstChips .org-chip").count()))
            check("기본 선택 = KB국민은행 상세", page.get_attribute("#orgDetail", "data-inst") == "kb"
                  and page.inner_text(".org-detail-name") == "KB국민은행")
            check("KB 기관장 카드 — 직함 은행장 · 이환주 · 임기",
                  page.inner_text(".org-head-role") == "은행장"
                  and page.inner_text(".org-head-name") == "이환주"
                  and "2025-01-01" in page.inner_text(".org-head-term")
                  and "2026-12-31" in page.inner_text(".org-head-term"),
                  page.inner_text(".org-head-term"))
            ok = wait_img(page, ".org-head-photo img")
            check("KB 기관장 사진 로드(naturalWidth>0)", ok, page.get_attribute(".org-head-photo img", "src"))
            check("KB 2027 차기 행장 내정 카드(서기원) · 차기 배지",
                  page.locator(".org-next-card").count() == 1
                  and "서기원" in page.inner_text(".org-next-card")
                  and "2027-01-01" in page.inner_text(".org-next-card"))
            check("KB 부문장 — 2027-01-01 차기 내정·개편 그룹 24명만 표시",
                  page.locator(".org-leader-group.next .org-leader").count() == 24
                  and page.locator(".org-leader-group.now").count() == 0,
                  page.locator(".org-leader-group-head").all_inner_texts())
            check("기준일·공식 조직도 URL·사진 출처 행 표시",
                  all(k in page.inner_text(".org-meta-list") for k in ("기준일", "공식 조직도", "사진 출처")))
            oc_url = inst_by_id["kb"]["org_chart"]["url"]
            meta_hrefs = page.eval_on_selector_all(
                ".org-meta-list a", "els => els.map(e => e.href)")
            check("공식 조직도 링크 = 데이터 URL", oc_url in meta_hrefs, oc_url)
            check("기본 뷰 스크린샷 저장",
                  (page.screenshot(path=os.path.join(SHOTS, "bank_jobs_orgchart_desktop.png"), full_page=True)
                   or True))

            print("\n── 2. 그룹 필터 ────────────────────────────────────")
            for gkey, label, n in (("commercial", "시중은행", 6), ("policy", "특수은행", 4),
                                   ("mutual_hq", "협동조합중앙회", 5)):
                page.locator(f'#orgGroupSeg button[data-org-group="{gkey}"]').click()
                page.wait_for_timeout(150)
                ids = page.eval_on_selector_all("#orgInstChips .org-chip", "els => els.map(e => e.dataset.inst)")
                check(f"그룹 필터 — {label}: 칩 {n}곳",
                      len(ids) == n and ids == [x for x in groups[gkey]], str(ids))
                cur = page.get_attribute("#orgDetail", "data-inst")
                check(f"그룹 필터 — {label}: 선택 기관도 그룹 안으로", cur in ids, str(cur))
            page.locator('#orgGroupSeg button[data-org-group="all"]').click()
            page.wait_for_timeout(150)
            check("그룹 필터 — 전체 복귀 15곳", page.locator("#orgInstChips .org-chip").count() == 15)

            print("\n── 3. 15곳 기관별 상세 검증 ─────────────────────────")
            for inst in insts:
                iid = inst["id"]
                page.locator(f'#orgInstChips .org-chip[data-inst="{iid}"]').click()
                page.wait_for_timeout(120)
                ok_inst = page.get_attribute("#orgDetail", "data-inst") == iid
                name_ok = page.inner_text(".org-detail-name") == inst["name"]
                head = inst["head"]
                role_ok = page.inner_text(".org-head-role") == head["title"]
                name_head_ok = page.inner_text(".org-head-name") == head["name"]
                img_ok = wait_img(page, ".org-head-photo img")
                src = page.get_attribute(".org-head-photo img", "src") or ""
                src_ok = src.endswith(inst["photo"]["file"])
                credit_text = page.inner_text(".org-photo-credit")
                credit_ok = inst["photo"]["credit"] in credit_text
                st_len = len((inst.get("org_chart") or {}).get("structure") or [])
                st_dom = page.locator(".org-node").count()
                kids_len = sum(len(n.get("children") or []) for n in (inst.get("org_chart") or {}).get("structure") or [])
                kids_dom = page.locator(".org-node-children li").count()
                exp = expected_leaders(inst)
                exp_now = sum(1 for l in exp if not is_next(l))
                exp_next = sum(1 for l in exp if is_next(l))
                dom_now = page.locator(".org-leader-group.now .org-leader").count()
                dom_next = page.locator(".org-leader-group.next .org-leader").count()
                dom_all = page.locator(".org-leader").count()
                no_photo = page.locator(".org-leaders-panel img").count() == 0
                hrefs = page.eval_on_selector_all("#orgDetail a", "els => els.map(e => e.getAttribute('href'))")
                links_ok = all(is_safe_url(h) for h in hrefs)
                external_ok = page.evaluate(
                    "Array.from(document.querySelectorAll('#orgDetail a')).every(a => a.target==='_blank' && a.rel.includes('noopener'))")
                meta_text = page.inner_text(".org-meta-list")
                meta_ok = all(k in meta_text for k in ("기준일", "공식 조직도", "사진 출처"))
                cond = (ok_inst and name_ok and role_ok and name_head_ok and img_ok and src_ok
                        and credit_ok and st_dom == st_len and kids_dom == kids_len
                        and dom_now == exp_now and dom_next == exp_next and dom_all == len(exp)
                        and no_photo and links_ok and external_ok and meta_ok)
                detail = ""
                if not cond:
                    detail = (f"inst={ok_inst} name={name_ok} role={role_ok} head={name_head_ok} img={img_ok} "
                              f"src={src_ok} credit={credit_ok} st={st_dom}/{st_len} kids={kids_dom}/{kids_len} "
                              f"now={dom_now}/{exp_now} next={dom_next}/{exp_next} all={dom_all}/{len(exp)} "
                              f"noPhoto={no_photo} links={links_ok} ext={external_ok} meta={meta_ok}")
                check(f"{inst['name']} — 기관장 카드·조직도·부문장({len(exp)}명: 현직 {exp_now}/2027 {exp_next})·출처",
                      cond, detail)

            print("\n── 4. 연말 인사 분리·미공개 표기·사용자 제공 사진 ──")
            page.locator('#orgInstChips .org-chip[data-inst="shinhan"]').click()
            page.wait_for_timeout(200)
            check("신한은행 — 현직 그룹(2026-12-25)과 차기 행장 내정(김정남) 분리",
                  page.locator(".org-leader-group.now .org-leader").count() == 20
                  and page.locator(".org-leader-group.next").count() == 0
                  and "김정남" in page.inner_text(".org-next-card")
                  and "2027-01-01" in page.inner_text(".org-next-card"))
            page.locator('#orgInstChips .org-chip[data-inst="hana"]').click()
            page.wait_for_timeout(200)
            check("하나은행 — 차기 행장 후보(강성묵) 카드 · 2027 인사 그룹",
                  "강성묵" in page.inner_text(".org-next-card")
                  and page.locator(".org-leader-group.next .org-leader").count() == 27)
            page.locator('#orgInstChips .org-chip[data-inst="nh"]').click()
            page.wait_for_timeout(300)
            nh_text = page.inner_text("#orgDetail")
            check("NH농협은행 — 강태영 은행장 사진(assets/leaders/nh.jpg) 로드",
                  wait_img(page, ".org-head-photo img")
                  and (page.get_attribute(".org-head-photo img", "src") or "").endswith("assets/leaders/nh.jpg"))
            check("NH농협은행 — 사진 출처 '사용자 제공 이미지' · 연합뉴스 문구 없음",
                  "사용자 제공 이미지" in page.inner_text(".org-photo-credit")
                  and "연합뉴스" not in page.inner_text(".org-photo-credit")
                  and "연합뉴스" not in page.inner_text(".org-head-card"),
                  page.inner_text(".org-photo-credit"))
            check("NH농협은행 — 현직 1명 / 2027 차기 내정·개편 42명 분리",
                  page.locator(".org-leader-group.now .org-leader").count() == 1
                  and page.locator(".org-leader-group.next .org-leader").count() == 42
                  and "2026-12-25 현직 기준" in page.inner_text(".org-leaders-panel")
                  and "2027-01-01 차기 내정 · 개편" in page.inner_text(".org-leaders-panel"),
                  page.locator(".org-leader-group-head").all_inner_texts())
            check("NH농협은행 — 2027 신규 부행장 '보직 미공개' 그대로 정직 표기",
                  "미공개" in page.inner_text(".org-leaders-panel"))
            check("NH농협은행 — 부문장 카드 사진 0장", page.locator(".org-leaders-panel img").count() == 0)

            # 기관 상세 스크린샷 (NH농협은행 · 상세 상단)
            page.evaluate("window.scrollTo(0, document.querySelector('#orgDetail').getBoundingClientRect().top + window.scrollY - 70)")
            page.wait_for_timeout(300)
            dy = page.evaluate("document.querySelector('#orgDetail').getBoundingClientRect().top + window.scrollY")
            ph = page.evaluate("document.documentElement.scrollHeight")
            page.screenshot(path=os.path.join(SHOTS, "bank_jobs_orgchart_detail.png"),
                            full_page=True,
                            clip={"x": 0, "y": max(0, dy - 60), "width": 1280,
                                  "height": min(1700, ph - max(0, dy - 60))})
            check("기관 상세 스크린샷 저장( NH농협은행 상세 )", True)

            page.locator('#orgInstChips .org-chip[data-inst="woori"]').click()
            page.wait_for_timeout(200)
            check("우리은행 — 2027-01-01 시행 조직개편 기준으로 22명 next 그룹",
                  page.locator(".org-leader-group.next .org-leader").count() == 22
                  and page.locator(".org-leader-group.now").count() == 0)

            page.locator('#orgInstChips .org-chip[data-inst="nhhq"]').click()
            page.wait_for_timeout(300)
            check("농협중앙회 — 강호동 회장 사진(assets/leaders/nhhq.jpg) 로드",
                  wait_img(page, ".org-head-photo img")
                  and (page.get_attribute(".org-head-photo img", "src") or "").endswith("assets/leaders/nhhq.jpg")
                  and page.inner_text(".org-head-name") == "강호동")
            check("농협중앙회 — 사진 출처 '사용자 제공 이미지' · 연합뉴스 문구 없음",
                  "사용자 제공 이미지" in page.inner_text(".org-photo-credit")
                  and "연합뉴스" not in page.inner_text(".org-photo-credit"))
            check("농협중앙회 — 2027-01-01 부·실장 인사 25명 그룹",
                  page.locator(".org-leader-group.next .org-leader").count() == 25
                  and page.locator(".org-leader-group.now").count() == 0)

            page.locator('#orgInstChips .org-chip[data-inst="shinhyup"]').click()
            page.wait_for_timeout(200)
            check("신협중앙회 — '미공개/확인 불가' 정직 표기(5명 전원 unknown)",
                  page.locator(".org-leader.unknown").count() == 5
                  and "미공개/확인 불가" in page.inner_text(".org-leaders-panel"))
            page.locator('#orgInstChips .org-chip[data-inst="kfcc"]').click()
            page.wait_for_timeout(200)
            check("새마을금고중앙회 — 상근이사 3직 '미공개/확인 불가' + 약칭 배지(MG) 칩",
                  "미공개/확인 불가" in page.inner_text(".org-leaders-panel")
                  and page.locator('#orgInstChips .org-chip[data-inst="kfcc"] .bank-logo.fallback').count() == 1)
            page.locator('#orgInstChips .org-chip[data-inst="sh"]').click()
            page.wait_for_timeout(200)
            check("Sh수협은행 — 조직도 탭에 포함(4번째 특수은행) · 신학기 은행장",
                  page.inner_text(".org-head-name") == "신학기"
                  and page.locator(".org-node").count() == 7)

            print("\n── 5. 기존 4탭 동작 유지 ─────────────────────────────")
            for view, sel in (("list", "#viewList"), ("banks", "#viewBanks"),
                              ("calendar", "#viewCalendar"), ("relocation", "#viewRelocation"),
                              ("orgchart", "#viewOrgchart")):
                page.click(f'#viewTabs button[data-view="{view}"]')
                page.wait_for_timeout(300)
                check(f"탭 전환 — {view} 정상", page.locator(sel).is_visible())
            page.click('#viewTabs button[data-view="list"]')
            page.wait_for_timeout(200)
            check("기존 목록 탭 — 공고 카드 렌더 유지", page.locator("#jobList .job").count() > 0)
            page.click('#viewTabs button[data-view="banks"]')
            page.wait_for_timeout(200)
            check("기존 은행별 탭 — 기관 카드 25곳 유지", page.locator("#bankGrid .bank-card").count() == 25)

            print("\n── 6. 모바일 390px ─────────────────────────────────")
            mob = ctx.new_page()
            wire(mob, errors)
            mob.set_viewport_size({"width": 390, "height": 844})
            mob.goto(BASE + "#orgchart", wait_until="networkidle")
            mob.wait_for_selector("#orgInstChips .org-chip", timeout=15000)
            mob.wait_for_timeout(500)
            check("모바일 — 조직도 탭 가로 스크롤 0",
                  mob.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1"),
                  mob.evaluate("document.documentElement.scrollWidth + '/' + window.innerWidth"))
            check("모바일 — 상단 탭 5개 표시(조직도 포함)",
                  mob.locator("#viewTabs button").count() == 5)
            check("모바일 — 기관 칩 15곳 · 기관장 사진 로드",
                  mob.locator("#orgInstChips .org-chip").count() == 15
                  and wait_img(mob, ".org-head-photo img"))
            mob.locator('#orgGroupSeg button[data-org-group="mutual_hq"]').click()
            mob.wait_for_timeout(200)
            check("모바일 — 그룹 필터(협동조합중앙회 5곳)", mob.locator("#orgInstChips .org-chip").count() == 5)
            mob.locator('#orgInstChips .org-chip[data-inst="nhhq"]').click()
            mob.wait_for_timeout(600)
            check("모바일 — 농협중앙회 상세 전환",
                  mob.get_attribute("#orgDetail", "data-inst") == "nhhq"
                  and mob.inner_text(".org-head-name") == "강호동")
            check("모바일 — 상세 전환 후 가로 스크롤 0",
                  mob.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1"),
                  mob.evaluate("document.documentElement.scrollWidth + '/' + window.innerWidth"))
            mob.evaluate("window.scrollTo(0, 0)")
            mob.wait_for_timeout(300)
            mob.screenshot(path=os.path.join(SHOTS, "bank_jobs_orgchart_mobile.png"), full_page=True)
            check("모바일 스크린샷 저장", True)

            print("\n── 7. 콘솔·페이지 에러 ───────────────────────────────")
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


def main_live():
    kw = launch_kwargs()
    run_live(kw)
    ok = sum(1 for r in results if r[0])
    print(f"\n결과(live): {ok}/{len(results)} 통과")
    if ok != len(results):
        for good, name, detail in results:
            if not good:
                print(f"  실패: {name} {detail}")
        return 1
    return 0


if __name__ == "__main__":
    if "--live" in sys.argv:
        sys.exit(main_live())
    sys.exit(main())
