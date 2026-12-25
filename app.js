/* 은행 채용모아 — data/jobs.json 을 읽어 달력·목록·은행별 3탭을 그린다. */
(function () {
  "use strict";

  const GROUP_LABEL = {
    commercial: "시중은행",
    regional: "지방은행",
    policy: "국책은행",
    internet: "인터넷은행",
    mutual_hq: "상호금융 중앙회",
    mutual_local: "개별 상호금융",
    association: "은행연합회",
    relocation: "지방이전",
  };
  const GROUP_COLOR = {
    commercial: "var(--blue)",
    regional: "var(--regional)",
    policy: "var(--policy)",
    internet: "var(--violet)",
    mutual_hq: "var(--green)",
    mutual_local: "var(--teal)",
    association: "var(--slate)",
  };
  const SECTOR_MATCH = {
    all: null,
    commercial: ["commercial"],
    regional: ["regional"],
    policy: ["policy"],
    internet: ["internet"],
    mutual_hq: ["mutual_hq"],
    mutual_local: ["mutual_local"],
    association: ["association"],
  };
  const DOW = ["일", "월", "화", "수", "목", "금", "토"];

  const state = {
    data: null,
    insts: {},
    view: "calendar",
    sector: "all",
    inst: "all",
    cat: "all",
    sort: "deadline",
    d3: false,
    q: "",
    calYear: 0,
    calMonth: 0, // 0-11
    selectedDay: null,
    reloc: null,
    relocBuilt: false,
    relocRegion: "all",
    relocInst: "all",
    relocD3: false,
    relocZoom: null,
    relocSgg: null,
    relocVb: [0, 0, 560, 1048],
    org: null,
    orgBuilt: false,
    orgGroup: "all",
    orgInst: "kb",
  };

  const $ = (sel) => document.querySelector(sel);
  const el = (tag, cls, text) => {
    const n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text !== undefined && text !== null) n.textContent = text;
    return n;
  };
  // 외부 링크·로고는 http(s) 또는 저장소 안 상대 경로만 허용한다(javascript: 등 차단).
  const safeHref = (u) => {
    const s = String(u == null ? "" : u).trim();
    return /^https?:\/\//i.test(s) && !/[\u0000-\u001f\u007f]/.test(s) ? s : "";
  };
  const safeImg = (u) => {
    const s = String(u == null ? "" : u).trim();
    if (!s || /[\u0000-\u001f\u007f]/.test(s)) return "";
    if (/^assets\//.test(s) && !s.includes("..")) return s;
    return /^https:\/\//i.test(s) ? s : "";
  };
  const todayISO = () => {
    const d = new Date();
    const p = (n) => String(n).padStart(2, "0");
    return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`;
  };
  const parseISO = (s) => {
    if (!s) return null;
    const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(s);
    if (!m) return null;
    return new Date(Number(m[1]), Number(m[2]) - 1, Number(m[3]));
  };
  const daysBetween = (aISO, bISO) => {
    const a = parseISO(aISO), b = parseISO(bISO);
    if (!a || !b) return null;
    return Math.round((b - a) / 86400000);
  };
  const fmtMD = (iso) => {
    const d = parseISO(iso);
    return d ? `${d.getMonth() + 1}/${d.getDate()}` : "";
  };
  const fmtDot = (iso) => {
    const d = parseISO(iso);
    if (!d) return "";
    return `${d.getFullYear()}.${String(d.getMonth() + 1).padStart(2, "0")}.${String(d.getDate()).padStart(2, "0")}`;
  };
  const fmtRange = (s, e) => {
    if (s && e) return `${fmtDot(s)} ~ ${fmtDot(e)}`;
    if (e) return `${fmtDot(e)} 마감`;
    if (s) return `${fmtDot(s)} 게시`;
    return "접수기간 미확인";
  };

  /* ── 데이터 ─────────────────────────────────────────── */
  // 배포본은 저장소의 최신 JSON 을 직접 읽어, GitHub Actions 가 하루 한 번 커밋한
  // 공고가 재배포 없이 바로 반영된다. 로컬(개발·검증)에서는 같은 폴더의 파일을 읽는다.
  const IS_LOCAL = /^(localhost|127\.0\.0\.1|0\.0\.0\.0|\[::1\])$/.test(location.hostname)
    || location.protocol === "file:";
  const RAW_BASE = "https://raw.githubusercontent.com/Kind-KS/bank-jobs/main/";

  async function fetchJSON(path) {
    const urls = IS_LOCAL ? [path] : [RAW_BASE + path + "?v=" + Date.now(), path];
    for (const url of urls) {
      try {
        const res = await fetch(url, { cache: "no-store" });
        if (res.ok) return await res.json();
      } catch (err) { /* 다음 경로로 */ }
    }
    return null;
  }

  async function load() {
    const data = await fetchJSON("data/jobs.json");
    if (!data) {
      $("#stampText").textContent = "공고를 불러오지 못했습니다. 잠시 뒤 새로고침해 주세요.";
      return;
    }
    state.data = data;
    const d2 = await fetchJSON("data/institutions.json");
    if (d2) (d2.institutions || []).forEach((i) => { state.insts[i.id] = i; });

    const now = new Date();
    state.calYear = now.getFullYear();
    state.calMonth = now.getMonth();

    renderSummary();
    buildSelects();
    renderCalendar();
    renderUndated();
    renderList();
    renderBanks();
    await loadRelocation();
    await loadOrgchart();
    applyRoute(location.hash);
  }

  const jobs = () => (state.data && state.data.jobs) || [];
  const isOpen = (j) => j.date_kind !== "deadline" || (j.end_date && j.end_date >= todayISO());

  function instInfo(job) {
    return state.insts[job.institution_id] || {
      name: job.institution, badge: (job.institution || "?").slice(0, 1),
      color: "#4e5968", group: job.group, logo: "",
    };
  }

  /* 기관 로고(저장소에 로컬 번들한 공식 CI) — 파일이 없으면 글자 배지로 대체한다. */
  function logoNode(info, size) {
    const box = el("span", "bank-logo " + size);
    const name = info.name || "기관";
    if (info.logo && safeImg(info.logo)) {
      const img = document.createElement("img");
      img.src = safeImg(info.logo);
      img.alt = name + " 로고";
      img.decoding = "async";
      img.addEventListener("error", () => {
        box.classList.add("fallback");
        box.textContent = info.badge || name.slice(0, 1);
        box.style.background = info.color || "#4e5968";
        box.style.color = info.color === "#fee500" ? "#191f28" : "#fff";
      });
      box.appendChild(img);
    } else {
      box.classList.add("fallback");
      box.textContent = info.badge || name.slice(0, 1);
      box.style.background = info.color || "#4e5968";
      box.style.color = info.color === "#fee500" ? "#191f28" : "#fff";
    }
    return box;
  }

  function renderSummary() {
    const st = state.data.stats || {};
    const set = (id, v) => { $(id).textContent = v === undefined || v === null ? "–" : String(v); };
    set("#statOpen", st.open);
    set("#statToday", st.today);
    set("#statD3", st.d3);
    set("#statAll", st.jobs);
    const when = state.data.generated_at
      ? state.data.generated_at.replace("T", " ").slice(0, 16)
      : "";
    const ok = st.sources_ok, tot = st.sources_total;
    const excl = [];
    if (st.excluded_contract) excl.push(`비정규(계약직 등) ${st.excluded_contract}건`);
    if (st.excluded_pool) excl.push(`상시 인재풀 ${st.excluded_pool}건`);
    $("#stampText").textContent = when
      ? `업데이트 ${when} · ${ok}/${tot}개 소스 · 정규직 공개채용만`
        + (excl.length ? ` · ${excl.join(" · ")} 제외` : "")
      : "공고를 불러오는 중…";
  }

  /* ── 필터 셀렉트 ─────────────────────────────────────── */
  function buildSelects() {
    const instSel = $("#instSel");
    const list = Object.values(state.insts).sort((a, b) => (a.order || 0) - (b.order || 0));
    list.forEach((i) => {
      const o = document.createElement("option");
      o.value = i.id;
      o.textContent = i.name;
      instSel.appendChild(o);
    });
    const cats = Array.from(new Set(jobs().map((j) => j.category)
      .filter((c) => c && c !== "계약직" && c !== "파트타임"))).sort();
    const catSel = $("#catSel");
    cats.forEach((c) => {
      const o = document.createElement("option");
      o.value = c;
      o.textContent = c;
      catSel.appendChild(o);
    });
  }

  /* ── 달력 ───────────────────────────────────────────── */
  function renderCalendar() {
    const grid = $("#calGrid");
    grid.textContent = "";
    const y = state.calYear, m = state.calMonth;
    $("#calTitle").textContent = `${y}년 ${m + 1}월`;

    DOW.forEach((d, i) => {
      const h = el("div", "cal-dow" + (i === 0 ? " sun" : i === 6 ? " sat" : ""), d);
      grid.appendChild(h);
    });

    const first = new Date(y, m, 1);
    const startPad = first.getDay();
    const daysInMonth = new Date(y, m + 1, 0).getDate();

    // 이 달 마감 공고를 날짜별로 모은다
    const byDay = {};
    jobs().forEach((j) => {
      if (j.date_kind !== "deadline" || !j.end_date) return;
      const d = parseISO(j.end_date);
      if (!d || d.getFullYear() !== y || d.getMonth() !== m) return;
      (byDay[j.end_date] = byDay[j.end_date] || []).push(j);
    });

    for (let i = 0; i < startPad; i++) grid.appendChild(el("div", "cal-cell empty"));

    const todayStr = todayISO();
    for (let day = 1; day <= daysInMonth; day++) {
      const iso = `${y}-${String(m + 1).padStart(2, "0")}-${String(day).padStart(2, "0")}`;
      const items = byDay[iso] || [];
      const dow = new Date(y, m, day).getDay();
      const cell = el("button", "cal-cell");
      cell.type = "button";
      cell.dataset.date = iso;
      if (dow === 0) cell.classList.add("sun");
      if (dow === 6) cell.classList.add("sat");
      if (items.length) cell.classList.add("has");
      if (iso === todayStr) cell.classList.add("today");
      if (iso === state.selectedDay) cell.classList.add("sel");
      cell.setAttribute("aria-label",
        `${m + 1}월 ${day}일${items.length ? ` · 마감 ${items.length}건` : ""}`);

      cell.appendChild(el("span", "d", String(day)));
      if (items.length) {
        const groups = [];
        items.forEach((j) => { if (!groups.includes(j.group)) groups.push(j.group); });
        const dots = el("span", "cal-dots");
        groups.slice(0, 3).forEach((g) => {
          const dot = el("i");
          dot.style.background = GROUP_COLOR[g] || "var(--blue)";
          dots.appendChild(dot);
        });
        cell.appendChild(dots);
        if (items.length > 1) cell.appendChild(el("span", "cal-num", String(items.length)));
        cell.addEventListener("click", () => selectDay(iso));
      } else {
        cell.disabled = true;
        cell.style.cursor = "default";
      }
      grid.appendChild(cell);
    }

    // 남은 칸을 채워 6줄을 유지한다(요일 정렬)
    const cells = startPad + daysInMonth;
    const tail = (7 - (cells % 7)) % 7;
    for (let i = 0; i < tail; i++) grid.appendChild(el("div", "cal-cell empty"));
  }

  function selectDay(iso) {
    state.selectedDay = iso;
    renderCalendar();
    const items = jobs().filter((j) => j.date_kind === "deadline" && j.end_date === iso);
    $("#dayPanel").hidden = false;
    const d = parseISO(iso);
    $("#dayTitle").textContent = `${d.getFullYear()}년 ${d.getMonth() + 1}월 ${d.getDate()}일 (${DOW[d.getDay()]}) 마감`;
    $("#dayCount").textContent = `${items.length}건`;
    const ul = $("#dayList");
    ul.textContent = "";
    sortJobs(items).forEach((j) => ul.appendChild(jobCard(j)));
    // 달력 아래에 열린 목록으로 시선을 옮긴다(상단 고정 바 높이만큼 띄운다)
    const y = $("#dayPanel").getBoundingClientRect().top + window.scrollY - 72;
    window.scrollTo({ top: y, behavior: "smooth" });
  }

  /* ── 공고 카드 ───────────────────────────────────────── */
  function ddayTag(job) {
    if (job.date_kind !== "deadline" || !job.end_date) return null;
    const diff = daysBetween(todayISO(), job.end_date);
    const t = el("span", "tag dday");
    if (diff === null) { t.textContent = "마감일 확인"; return t; }
    if (diff < 0) { t.textContent = "마감"; t.classList.add("today"); return t; }
    if (diff === 0) { t.textContent = "오늘 마감"; t.classList.add("today"); return t; }
    if (diff <= 3) { t.textContent = `D-${diff}`; t.classList.add("soon"); return t; }
    t.textContent = `D-${diff}`;
    return t;
  }

  function jobCard(job, opts) {
    const li = el("li", "job");
    li.dataset.id = job.id;
    li.tabIndex = 0;
    li.setAttribute("role", "button");

    const top = el("div", "job-top");
    const info = instInfo(job);
    top.appendChild(logoNode(info, "sm"));
    top.appendChild(el("span", "bank-name", job.institution));
    top.appendChild(el("span", "tag group-" + (job.group || "association"),
      GROUP_LABEL[job.group] || "기타"));
    const dd = ddayTag(job);
    if (dd) top.appendChild(dd);
    li.appendChild(top);

    li.appendChild(el("h3", "job-title", job.title));

    const meta = el("div", "job-meta");
    meta.appendChild(el("span", "tag cat", job.category || "기타"));
    if (job.role) meta.appendChild(el("span", "tag role", job.role));
    if (job.region) meta.appendChild(el("span", "tag region", job.region));
    meta.appendChild(el("span", "sep", "·"));
    const period = job.date_kind === "deadline"
      ? fmtRange(job.start_date, job.end_date)
      : (job.posted_date ? `${fmtDot(job.posted_date)} 게시 · 마감일 미확인` : "마감일 미확인");
    meta.appendChild(el("span", null, period));
    li.appendChild(meta);

    const open = () => openModal(job);
    li.addEventListener("click", open);
    li.addEventListener("keydown", (e) => {
      if (e.key === "Enter" || e.key === " ") { e.preventDefault(); open(); }
    });
    return li;
  }

  /* ── 마감일 미정 ─────────────────────────────────────── */
  function renderUndated() {
    const items = jobs().filter((j) => j.date_kind !== "deadline");
    items.sort((a, b) => {
      const pa = a.posted_date || "", pb = b.posted_date || "";
      if (pa !== pb) return pb.localeCompare(pa);
      return (a.institution || "").localeCompare(b.institution || "");
    });
    $("#undatedCount").textContent = `${items.length}건`;
    const ul = $("#undatedList");
    ul.textContent = "";
    items.forEach((j) => ul.appendChild(jobCard(j)));
    $("#undatedSection").hidden = items.length === 0;
  }

  /* ── 목록 ───────────────────────────────────────────── */
  function passesFilters(job) {
    const sectors = SECTOR_MATCH[state.sector];
    if (sectors && !sectors.includes(job.group)) return false;
    if (state.inst !== "all" && job.institution_id !== state.inst) return false;
    if (state.cat !== "all" && job.category !== state.cat) return false;
    if (state.q) {
      const hay = [job.title, job.institution, job.region, job.category, job.office, job.role]
        .filter(Boolean).join(" ").toLowerCase();
      if (!hay.includes(state.q)) return false;
    }
    if (state.d3) {
      if (job.date_kind !== "deadline" || !job.end_date) return false;
      const diff = daysBetween(todayISO(), job.end_date);
      if (diff === null || diff < 0 || diff > 3) return false;
    }
    return true;
  }

  function sortJobs(list) {
    const arr = list.slice();
    if (state.sort === "latest") {
      arr.sort((a, b) => (b.posted_date || "").localeCompare(a.posted_date || ""));
    } else if (state.sort === "name") {
      arr.sort((a, b) => (a.institution || "").localeCompare(b.institution || "")
        || (a.end_date || "9999").localeCompare(b.end_date || "9999"));
    } else {
      arr.sort((a, b) => {
        const ea = a.date_kind === "deadline" ? a.end_date : "9999-12-31";
        const eb = b.date_kind === "deadline" ? b.end_date : "9999-12-31";
        if (ea !== eb) return ea.localeCompare(eb);
        return (b.posted_date || "").localeCompare(a.posted_date || "");
      });
    }
    return arr;
  }

  function renderList() {
    const list = sortJobs(jobs().filter(passesFilters));
    const ul = $("#jobList");
    ul.textContent = "";
    list.forEach((j) => ul.appendChild(jobCard(j)));
    $("#listCount").textContent = `${list.length}건`;
    $("#listEmpty").hidden = list.length > 0;

    const parts = [];
    if (state.sector !== "all") {
      const btn = document.querySelector(`#sectorSeg button[data-sector="${state.sector}"]`);
      if (btn) parts.push(btn.textContent.trim());
    }
    if (state.inst !== "all" && state.insts[state.inst]) parts.push(state.insts[state.inst].name);
    if (state.cat !== "all") parts.push(state.cat);
    if (state.d3) parts.push("D-3 이내");
    if (state.q) parts.push(`‘${$("#q").value.trim()}’`);
    $("#listTitle").textContent = parts.length ? parts.join(" · ") : "전체 공고";
    const dirty = state.sector !== "all" || state.inst !== "all" || state.cat !== "all"
      || state.d3 || state.q;
    $("#listReset").hidden = !dirty;
  }

  /* ── 은행별 ─────────────────────────────────────────── */
  function renderBanks() {
    const grid = $("#bankGrid");
    grid.textContent = "";
    const all = jobs();
    const cards = Object.values(state.insts).sort((a, b) => (a.order || 0) - (b.order || 0));
    let shown = 0;
    cards.forEach((inst) => {
      const mine = all.filter((j) => j.institution_id === inst.id);
      if (state.q) {
        const hay = (inst.name + " " + mine.map((j) => j.title).join(" ")).toLowerCase();
        if (!hay.includes(state.q)) return;
      }
      shown++;
      const openItems = mine.filter(isOpen);
      const dated = openItems.filter((j) => j.date_kind === "deadline" && j.end_date)
        .sort((a, b) => a.end_date.localeCompare(b.end_date));
      const nearest = dated[0];
      const preview = sortJobs(openItems).slice(0, 2);

      const card = el("button", "bank-card");
      card.type = "button";
      card.dataset.inst = inst.id;
      if (!openItems.length) card.classList.add("quiet");

      const top = el("div", "bank-card-top");
      top.appendChild(logoNode(inst, "md"));
      top.appendChild(el("span", "bank-card-name", inst.name));
      top.appendChild(el("span", "bank-card-sub", GROUP_LABEL[inst.group] || ""));
      card.appendChild(top);

      const nums = el("div", "bank-card-nums");
      nums.appendChild(el("b", null, String(openItems.length)));
      nums.appendChild(el("span", null, "건 진행중"));
      if (nearest) {
        const diff = daysBetween(todayISO(), nearest.end_date);
        const lbl = diff === 0 ? "오늘 마감" : diff !== null && diff > 0 ? `${diff}일 뒤 마감` : "마감 지남";
        nums.appendChild(el("span", "soon", `· ${lbl} (${fmtMD(nearest.end_date)})`));
      }
      card.appendChild(nums);

      const ul = el("ul", "bank-card-preview");
      if (preview.length) {
        preview.forEach((j) => ul.appendChild(el("li", null, j.title)));
      } else {
        ul.appendChild(el("li", null, "진행중인 공고가 없습니다"));
      }
      card.appendChild(ul);

      card.addEventListener("click", () => {
        state.sector = "all";
        state.inst = inst.id;
        state.d3 = false;
        syncFilterUI();
        setView("list");
        renderList();
        window.scrollTo({ top: 0, behavior: "smooth" });
      });
      grid.appendChild(card);
    });
    $("#bankCount").textContent = `${shown}곳`;
  }

  /* ── 지방이전 ──────────────────────────────────────────── */
  const SVG_NS = "http://www.w3.org/2000/svg";
  const RELOC_VB_FULL = "0 0 560 1048";
  const CALLOUT_W = 132;
  const CALLOUT_H = 42;
  // 전국 지도에서 권역 라벨(콜아웃) 위치(지도 좌표) — 작은 권역끼리 겹치지 않게 수동 배치
  const RELOC_CALLOUT = {
    sejong: { x: 6, y: 312, anchor: [190, 402], side: "right" },
    daejeon: { x: 6, y: 452, anchor: [215, 436], side: "right" },
    jeonbuk: { x: 6, y: 540, anchor: [168, 566], side: "right" },
    jeonnam_gwangju: { x: 6, y: 700, anchor: [132, 728], side: "right" },
    gyeongbuk: { x: 398, y: 290, anchor: [420, 438], side: "left" },
    daegu: { x: 420, y: 484, anchor: [404, 526], side: "left" },
    busan: { x: 420, y: 700, anchor: [471, 662], side: "left" },
  };

  const relocDoc = () => (state.reloc ? state.reloc.instDoc : null);
  const relocJobs = () => (state.reloc && state.reloc.jobs && state.reloc.jobs.jobs) || [];
  const relocStats = () => (state.reloc && state.reloc.jobs && state.reloc.jobs.stats) || {};
  const relocRegion = (id) => ((relocDoc() || {}).regions || []).find((r) => r.id === id) || null;
  const relocInst = (id) => ((relocDoc() || {}).institutions || []).find((i) => i.id === id) || null;
  const svgEl = (tag, attrs) => {
    const n = document.createElementNS(SVG_NS, tag);
    Object.keys(attrs || {}).forEach((k) => n.setAttribute(k, attrs[k]));
    return n;
  };

  async function loadRelocation() {
    try {
      const [instDoc, jobs, map, sgg] = await Promise.all([
        fetchJSON("data/relocation_institutions.json"),
        fetchJSON("data/relocation_jobs.json"),
        fetchJSON("data/relocation_map.json"),
        fetchJSON("data/relocation_sigungu.json"),
      ]);
      if (!instDoc || !jobs || !map) return;
      state.reloc = { instDoc, jobs, map, sgg: sgg || null };
    } catch (err) { /* 지방이전 데이터가 없어도 나머지 탭은 그대로 동작한다 */ }
  }

  function renderRelocation() {
    if (!state.reloc) {
      $("#relocCount").textContent = "–";
      $("#relocEmpty").hidden = false;
      return;
    }
    if (!state.relocBuilt) {
      buildRelocControls();
      state.relocBuilt = true;
      renderRelocStatus();
    }
    syncRelocUI();
    renderRelocList();
    renderRelocInstCards();
  }

  function buildRelocControls() {
    const doc = relocDoc();
    // 권역 세그먼트
    const seg = $("#relocRegionSeg");
    seg.textContent = "";
    const addSeg = (id, label) => {
      const b = el("button", null, label);
      b.type = "button"; b.setAttribute("role", "tab"); b.dataset.region = id;
      b.setAttribute("aria-selected", id === state.relocRegion ? "true" : "false");
      b.addEventListener("click", () => selectRelocRegion(id === "all" ? null : id));
      seg.appendChild(b);
    };
    addSeg("all", "전체");
    doc.regions.forEach((r) => addSeg(r.id, r.name));

    // 권역 목록(지도 옆/아래)
    const ul = $("#relocRegionList");
    ul.textContent = "";
    doc.regions.forEach((r) => {
      const li = el("li");
      const b = el("button", "reloc-region-chip");
      b.type = "button"; b.dataset.region = r.id;
      b.style.setProperty("--rc", r.color);
      const i = el("i", "reloc-chip-dot"); i.style.background = r.color;
      b.appendChild(i);
      b.appendChild(el("strong", null, r.name));
      b.appendChild(el("span", "reloc-chip-cat", r.category));
      const meta = el("span", "reloc-chip-meta");
      meta.dataset.role = "meta";
      b.appendChild(meta);
      b.addEventListener("click", () => selectRelocRegion(state.relocRegion === r.id ? null : r.id));
      li.appendChild(b); ul.appendChild(li);
    });

    // 기관 선택
    const sel = $("#relocInstSel");
    sel.textContent = "";
    const o0 = document.createElement("option"); o0.value = "all"; o0.textContent = "전체 기관";
    sel.appendChild(o0);
    doc.institutions.slice().sort((a, b) => (a.order || 0) - (b.order || 0)).forEach((i) => {
      const o = document.createElement("option"); o.value = i.id; o.textContent = i.name;
      sel.appendChild(o);
    });
    sel.addEventListener("change", (e) => {
      state.relocInst = e.target.value;
      syncRelocUI(); renderRelocList(); renderRelocInstCards();
    });
    $("#relocD3Only").addEventListener("click", () => {
      state.relocD3 = !state.relocD3;
      syncRelocUI(); renderRelocList();
    });
    $("#relocReset").addEventListener("click", () => selectRelocRegion(null));
    $("#relocMapBack").addEventListener("click", () => selectRelocRegion(null));

    buildRelocMapSvg();
  }

  /* 전국 지도: 시·도 17개 + 권역 콜아웃(라벨). 시·군·구 레이어는 확대할 때 그린다. */
  function buildRelocMapSvg() {
    const svg = $("#relocMap");
    svg.textContent = "";
    const doc = relocDoc();
    const provToRegion = {};
    doc.regions.forEach((r) => r.provinces.forEach((p) => { provToRegion[p] = r.id; }));

    const gProv = svgEl("g", { class: "reloc-layer reloc-provs" });
    state.reloc.map.provinces.forEach((p) => {
      const path = svgEl("path", { d: p.d, class: "reloc-prov", "data-prov": p.id });
      const rid = provToRegion[p.id];
      if (rid) {
        const r = relocRegion(rid);
        path.setAttribute("data-region", rid);
        path.style.setProperty("--rc", r.color);
        path.classList.add("on");
        path.setAttribute("tabindex", "0");
        path.setAttribute("role", "button");
        path.setAttribute("aria-label", r.name + " 권역 — 누르면 이 권역으로 확대합니다");
        const go = () => selectRelocRegion(rid);
        path.addEventListener("click", (e) => { e.stopPropagation(); go(); });
        path.addEventListener("keydown", (e) => {
          if (e.key === "Enter" || e.key === " ") { e.preventDefault(); go(); }
        });
      } else {
        path.classList.add("off");
      }
      gProv.appendChild(path);
    });
    svg.appendChild(gProv);

    svg.appendChild(svgEl("g", { id: "relocSigungu", class: "reloc-layer reloc-sgg-layer" }));

    const gCal = svgEl("g", { id: "relocCallouts", class: "reloc-layer reloc-callouts" });
    doc.regions.forEach((r) => {
      const c = RELOC_CALLOUT[r.id];
      if (!c) return;
      const g = svgEl("g", { class: "reloc-callout", "data-region": r.id, tabindex: "0", role: "button" });
      g.style.setProperty("--rc", r.color);
      const [ax, ay] = c.anchor;
      const lx = c.side === "right" ? c.x + CALLOUT_W : c.x;
      const ly = c.y + CALLOUT_H / 2;
      g.appendChild(svgEl("line", { x1: lx, y1: ly, x2: ax, y2: ay, class: "reloc-leader" }));
      g.appendChild(svgEl("circle", { cx: ax, cy: ay, r: 4.4, class: "reloc-anchor" }));
      g.appendChild(svgEl("rect", { x: c.x, y: c.y, width: CALLOUT_W, height: CALLOUT_H, rx: 10, class: "reloc-cal-card" }));
      const t1 = svgEl("text", { x: c.x + 10, y: c.y + 18, class: "reloc-cal-t1" });
      const t2 = svgEl("text", { x: c.x + 10, y: c.y + 33, class: "reloc-cal-t2" });
      t1.dataset.role = "t1"; t2.dataset.role = "t2";
      g.appendChild(t1); g.appendChild(t2);
      const go = () => selectRelocRegion(r.id);
      g.addEventListener("click", (e) => { e.stopPropagation(); go(); });
      g.addEventListener("keydown", (e) => {
        if (e.key === "Enter" || e.key === " ") { e.preventDefault(); go(); }
      });
      gCal.appendChild(g);
    });
    svg.appendChild(gCal);

    // 지도 배경(빈 곳) 클릭 → 확대 해제(전체 보기)
    svg.addEventListener("click", () => {
      if (state.relocZoom) selectRelocRegion(null);
    });
  }

  function relocZoomBox(regionId) {
    const r = relocRegion(regionId);
    if (!r) return RELOC_VB_FULL;
    // 시·군·구 경계(통계청) 합집합에서 계산한 권역별 확대 상자(먼 섬은 뺐다)
    let box = r.zoom_bbox;
    if (!box) {
      const boxes = (r.provinces || []).map((pid) => (state.reloc.map.provinces.find((p) => p.id === pid) || {}).bbox)
        .filter(Boolean);
      if (!boxes.length) return RELOC_VB_FULL;
      box = [Math.min(...boxes.map((b) => b[0])), Math.min(...boxes.map((b) => b[1])),
        Math.max(...boxes.map((b) => b[2])), Math.max(...boxes.map((b) => b[3]))];
    }
    const [x0, y0, x1, y1] = box;
    const w = x1 - x0, h = y1 - y0;
    const pad = Math.max(w, h) * 0.06;
    const vx = x0 - pad, vy = y0 - pad, vw = w + pad * 2, vh = h + pad * 2;
    return `${vx.toFixed(1)} ${vy.toFixed(1)} ${vw.toFixed(1)} ${vh.toFixed(1)}`;
  }

  let relocVbAnim = null;
  function setRelocViewBox(target, animate) {
    const svg = $("#relocMap");
    if (relocVbAnim) cancelAnimationFrame(relocVbAnim);
    const from = (state.relocVb || [0, 0, 560, 1048]).slice();
    const to = String(target).split(" ").map(Number);
    if (!animate) {
      state.relocVb = to;
      svg.setAttribute("viewBox", to.join(" "));
      return;
    }
    const t0 = performance.now(), dur = 380;
    const step = (t) => {
      const k = Math.min(1, (t - t0) / dur);
      const e = 1 - Math.pow(1 - k, 3);
      const cur = from.map((v, i) => v + (to[i] - v) * e);
      state.relocVb = cur;
      svg.setAttribute("viewBox", cur.map((v) => v.toFixed(1)).join(" "));
      if (k < 1) relocVbAnim = requestAnimationFrame(step);
    };
    relocVbAnim = requestAnimationFrame(step);
  }

  function renderRelocSigungu(regionId) {
    const g = $("#relocSigungu");
    g.textContent = "";
    const r = relocRegion(regionId);
    const sgg = (state.reloc.sgg && state.reloc.sgg.provinces) || {};
    const vb = relocZoomBox(regionId).split(" ").map(Number);
    const fs = Math.max(1.0, vb[2] * 0.034);
    const hubs = new Set(r.hub_sigungu || []);
    const stated = r.sigungu_status === "stated";
    r.provinces.forEach((pid) => {
      (sgg[pid] || []).forEach((s) => {
        const isHub = hubs.has(s.name);
        const path = svgEl("path", {
          d: s.d, "data-code": s.code, "data-name": s.name,
          class: "reloc-sgg" + (isHub ? " hub" : "") + (stated ? " stated" : ""),
        });
        path.style.setProperty("--rc", r.color);
        path.addEventListener("click", (e) => { e.stopPropagation(); showRelocSggInfo(regionId, s); });
        g.appendChild(path);
        const t = svgEl("text", {
          x: (Number(s.cx) + Number(s.label_dx || 0)).toFixed(2),
          y: (Number(s.cy) + Number(s.label_dy || 0)).toFixed(2),
          "text-anchor": "middle", "font-size": fs.toFixed(2),
          class: "reloc-sgg-label" + (isHub ? " hub" : ""),
        });
        t.textContent = s.label || s.name;
        g.appendChild(t);
      });
    });
  }

  function showRelocSggInfo(regionId, s) {
    const r = relocRegion(regionId);
    const box = $("#relocSggInfo");
    box.textContent = "";
    box.hidden = false;
    box.style.setProperty("--rc", r.color);
    const isHub = (r.hub_sigungu || []).includes(s.name);
    box.appendChild(el("strong", null, s.name));
    let text;
    if (r.sigungu_status === "stated") {
      text = `${r.sigungu_note} — 보도자료에 ‘${r.name}’ 배치가 명시되었습니다.`;
    } else if (isHub) {
      text = `${r.hub_label} — 보도자료가 밝힌 ‘혁신도시·행복도시 중심 배치’의 중심지입니다. 기관별 세부 입지는 미확정(추후 협의).`;
    } else {
      text = "보도자료에 기관별 입지로 명시되지 않은 시·군·구입니다 — 세부 입지 미확정(추후 협의).";
    }
    box.appendChild(el("span", null, text));
    document.querySelectorAll("#relocSigungu .reloc-sgg").forEach((p) => {
      p.classList.toggle("sel", p.getAttribute("data-code") === s.code);
    });
  }

  function zoomRelocTo(regionId) {
    const svg = $("#relocMap");
    state.relocZoom = regionId;
    const r = relocRegion(regionId);
    const sggProv = (state.reloc.sgg && state.reloc.sgg.provinces) || {};
    const hasSgg = !!(r && r.provinces.some((pid) => (sggProv[pid] || []).length));
    svg.classList.add("zoomed");
    svg.classList.toggle("no-sgg", !hasSgg);
    svg.setAttribute("data-zoom", regionId);
    $("#relocMapBack").hidden = false;
    if (hasSgg) renderRelocSigungu(regionId);
    setRelocViewBox(hasSgg ? relocZoomBox(regionId) : (
      // 시·군·구 데이터가 없으면 시·도 경계 상자로 확대
      (() => {
        const b = r.provinces.map((pid) => (state.reloc.map.provinces.find((p) => p.id === pid) || {}).bbox).filter(Boolean);
        const x0 = Math.min(...b.map((v) => v[0])), y0 = Math.min(...b.map((v) => v[1]));
        const x1 = Math.max(...b.map((v) => v[2])), y1 = Math.max(...b.map((v) => v[3]));
        const pad = Math.max(x1 - x0, y1 - y0) * 0.08;
        return `${(x0 - pad).toFixed(1)} ${(y0 - pad).toFixed(1)} ${(x1 - x0 + pad * 2).toFixed(1)} ${(y1 - y0 + pad * 2).toFixed(1)}`;
      })()), true);
  }

  function clearRelocZoom(animate) {
    const svg = $("#relocMap");
    state.relocZoom = null;
    svg.classList.remove("zoomed");
    svg.classList.remove("no-sgg");
    svg.removeAttribute("data-zoom");
    $("#relocMapBack").hidden = true;
    const g = $("#relocSigungu");
    if (g) g.textContent = "";
    setRelocViewBox(RELOC_VB_FULL, animate);
  }

  function selectRelocRegion(id) {
    state.relocRegion = id || "all";
    state.relocInst = "all";
    state.relocSgg = null;
    $("#relocSggInfo").hidden = true;
    if (state.relocRegion === "all") clearRelocZoom(true);
    else zoomRelocTo(state.relocRegion);
    syncRelocUI();
    renderRelocList();
    renderRelocInstCards();
  }

  function syncRelocUI() {
    if (!state.reloc) return;
    const doc = relocDoc();
    const st = relocStats();
    const byRegion = st.by_region || {};
    const byInst = st.by_institution || {};
    document.querySelectorAll("#relocRegionSeg button").forEach((b) => {
      b.setAttribute("aria-selected", b.dataset.region === state.relocRegion ? "true" : "false");
    });
    document.querySelectorAll("#relocRegionList .reloc-region-chip").forEach((b) => {
      const id = b.dataset.region;
      b.classList.toggle("active", id === state.relocRegion);
      const meta = b.querySelector('[data-role="meta"]');
      if (meta) meta.textContent = `${byRegion[id] ? byRegion[id].institutions : 0}곳 · 진행중 ${byRegion[id] ? byRegion[id].open : 0}건`;
    });
    // 지도 권역 하이라이트 + 콜아웃 숫자 갱신
    document.querySelectorAll("#relocMap .reloc-prov").forEach((p) => {
      const rid = p.getAttribute("data-region");
      if (!rid) return;
      p.classList.toggle("sel", state.relocZoom === rid);
      p.classList.toggle("dim", !!state.relocZoom && state.relocZoom !== rid);
    });
    document.querySelectorAll("#relocCallouts .reloc-callout").forEach((g) => {
      const rid = g.getAttribute("data-region");
      const r = relocRegion(rid);
      const t1 = g.querySelector('[data-role="t1"]');
      const t2 = g.querySelector('[data-role="t2"]');
      if (t1) t1.textContent = `${r ? r.name : rid} · ${byRegion[rid] ? byRegion[rid].institutions : 0}곳`;
      if (t2) t2.textContent = `진행중 ${byRegion[rid] ? byRegion[rid].open : 0}건`;
      if (r) g.setAttribute("aria-label", `${r.name} 권역: 기관 ${byRegion[rid] ? byRegion[rid].institutions : 0}곳, 진행중 공고 ${byRegion[rid] ? byRegion[rid].open : 0}건 — 누르면 확대합니다`);
    });
    $("#relocInstSel").value = state.relocInst;
    $("#relocD3Only").setAttribute("aria-pressed", state.relocD3 ? "true" : "false");
    const dirty = state.relocRegion !== "all" || state.relocInst !== "all" || state.relocD3;
    $("#relocReset").hidden = !dirty;
  }

  function relocPasses(j) {
    if (state.relocRegion !== "all" && j.region_id !== state.relocRegion) return false;
    if (state.relocInst !== "all" && j.institution_id !== state.relocInst) return false;
    if (state.relocD3) {
      if (j.date_kind !== "deadline" || !j.end_date) return false;
      const diff = daysBetween(todayISO(), j.end_date);
      if (diff === null || diff < 0 || diff > 3) return false;
    }
    return true;
  }

  function relocSort(list) {
    const arr = list.slice();
    arr.sort((a, b) => {
      const ea = a.date_kind === "deadline" ? a.end_date : "9999-12-31";
      const eb = b.date_kind === "deadline" ? b.end_date : "9999-12-31";
      if (ea !== eb) return ea.localeCompare(eb);
      return (b.posted_date || "").localeCompare(a.posted_date || "");
    });
    return arr;
  }

  function relocJobCard(job) {
    const li = el("li", "job reloc-job");
    li.dataset.id = job.id;
    li.tabIndex = 0;
    li.setAttribute("role", "button");
    const inst = relocInst(job.institution_id);
    const region = relocRegion(job.region_id);
    const top = el("div", "job-top");
    top.appendChild(logoNode({
      name: job.institution, badge: inst ? inst.badge : "", color: inst ? inst.color : "#4e5968",
      logo: inst ? inst.logo : "",
    }, "sm"));
    top.appendChild(el("span", "bank-name", job.institution));
    if (region) {
      const rt = el("span", "tag reloc-region-tag", region.name);
      rt.style.background = region.soft; rt.style.color = region.color;
      top.appendChild(rt);
    }
    const dd = ddayTag(job);
    if (dd) top.appendChild(dd);
    li.appendChild(top);
    li.appendChild(el("h3", "job-title", job.title));
    const meta = el("div", "job-meta");
    meta.appendChild(el("span", "tag cat", job.category || "기타"));
    meta.appendChild(el("span", "tag reloc-regular", "정규직"));
    if (job.region) meta.appendChild(el("span", "tag region", job.region));
    meta.appendChild(el("span", "sep", "·"));
    const period = job.date_kind === "deadline"
      ? fmtRange(job.start_date, job.end_date)
      : (job.posted_date ? `${fmtDot(job.posted_date)} 게시 · 마감일 미확인` : "마감일 미확인");
    meta.appendChild(el("span", null, period));
    li.appendChild(meta);
    if (inst) {
      const sg = el("p", "reloc-job-sgg");
      sg.textContent = inst.sigungu
        ? `이전 예정지: ${region ? region.name : ""} ${inst.sigungu} (${inst.sigungu_basis || "보도자료 명시"})`
        : `이전 예정지: ${region ? region.name : ""} · 세부 입지 미확정(추후 협의)`;
      li.appendChild(sg);
    }
    const open = () => openModal(job);
    li.addEventListener("click", open);
    li.addEventListener("keydown", (e) => {
      if (e.key === "Enter" || e.key === " ") { e.preventDefault(); open(); }
    });
    return li;
  }

  function renderRelocList() {
    if (!state.reloc) return;
    const all = relocJobs();
    const list = relocSort(all.filter(relocPasses));
    const ul = $("#relocJobList");
    ul.textContent = "";
    list.forEach((j) => ul.appendChild(relocJobCard(j)));
    $("#relocListCount").textContent = `${list.length}건`;
    $("#relocEmpty").hidden = list.length > 0;
    $("#relocCount").textContent = `${all.length}건 진행중`;
    const parts = [];
    if (state.relocRegion !== "all") {
      const r = relocRegion(state.relocRegion);
      if (r) parts.push(`${r.name} 권역`);
    }
    if (state.relocInst !== "all") {
      const i = relocInst(state.relocInst);
      if (i) parts.push(i.name);
    }
    if (state.relocD3) parts.push("D-3 이내");
    $("#relocListTitle").textContent = parts.length ? parts.join(" · ") : "전체 권역";
  }

  function renderRelocInstCards() {
    if (!state.reloc) return;
    const doc = relocDoc();
    const byInst = relocStats().by_institution || {};
    const grid = $("#relocInstGrid");
    grid.textContent = "";
    const list = doc.institutions.slice().sort((a, b) => (a.order || 0) - (b.order || 0))
      .filter((i) => state.relocRegion === "all" || i.region_id === state.relocRegion);
    list.forEach((inst) => {
      const r = relocRegion(inst.region_id);
      const n = byInst[inst.id] || 0;
      const card = el("div", "reloc-inst-card" + (n ? "" : " quiet") + (state.relocInst === inst.id ? " sel" : ""));
      card.setAttribute("role", "button");
      card.tabIndex = 0;
      card.dataset.inst = inst.id;
      card.style.setProperty("--rc", inst.color);
      const top = el("div", "reloc-inst-top");
      top.appendChild(logoNode({ name: inst.name, logo: inst.logo, badge: inst.badge, color: inst.color }, "md"));
      const names = el("div", "reloc-inst-names");
      names.appendChild(el("span", "reloc-inst-name", inst.name));
      names.appendChild(el("span", "reloc-inst-cat", `${r ? r.name : ""} · ${inst.category}`));
      top.appendChild(names);
      card.appendChild(top);
      const nums = el("div", "reloc-inst-nums");
      nums.appendChild(el("b", null, String(n)));
      nums.appendChild(el("span", null, "건 진행중"));
      card.appendChild(nums);
      if (inst.sigungu) {
        card.appendChild(el("span", "reloc-sgg-badge stated", `${inst.sigungu} · 보도자료 명시`));
      } else {
        card.appendChild(el("span", "reloc-sgg-badge", "세부 입지 미확정(추후 협의)"));
      }
      if (inst.condition) card.appendChild(el("span", "reloc-cond", "법령 개정·협의 후 추진"));
      const a = document.createElement("a");
      a.className = "reloc-inst-link";
      a.href = safeHref(inst.url) || "#"; a.target = "_blank"; a.rel = "noopener noreferrer";
      a.textContent = `${inst.url_label || "공식 채용사이트"} ↗`;
      a.addEventListener("click", (e) => e.stopPropagation());
      card.appendChild(a);
      const toggle = () => {
        state.relocInst = state.relocInst === inst.id ? "all" : inst.id;
        if (state.relocRegion !== "all" && inst.region_id !== state.relocRegion) state.relocRegion = "all";
        syncRelocUI(); renderRelocList(); renderRelocInstCards();
        if (state.relocInst !== "all") {
          const el2 = $("#relocJobList");
          if (el2) window.scrollTo({ top: el2.getBoundingClientRect().top + window.scrollY - 70, behavior: "smooth" });
        }
      };
      card.addEventListener("click", toggle);
      card.addEventListener("keydown", (e) => {
        if (e.target !== card) return;
        if (e.key === "Enter" || e.key === " ") { e.preventDefault(); toggle(); }
      });
      grid.appendChild(card);
    });
    $("#relocInstCount").textContent = `${list.length}곳`;
  }

  function renderRelocStatus() {
    const ul = $("#relocStatusList");
    if (!ul || !state.reloc) return;
    ul.textContent = "";
    const src = (state.reloc.jobs && state.reloc.jobs.sources) || [];
    src.forEach((s) => {
      const li = el("li", "reloc-status" + (s.ok ? "" : " fail"));
      const head = el("div", "reloc-status-head");
      head.appendChild(el("span", "reloc-status-dot " + (s.ok ? "ok" : "fail"), s.ok ? "✓" : "✕"));
      head.appendChild(el("strong", null, s.name));
      head.appendChild(el("span", "reloc-status-cnt", `${s.count}건`));
      li.appendChild(head);
      li.appendChild(el("p", "reloc-status-path", s.path || (s.ok ? "" : "수집 경로 없음")));
      if (s.note) li.appendChild(el("p", "reloc-status-note", s.note));
      if (s.url) {
        const a = document.createElement("a");
        a.className = "reloc-status-link";
        a.href = safeHref(s.url) || "#"; a.target = "_blank"; a.rel = "noopener noreferrer";
        a.textContent = "공식 채용사이트 ↗";
        li.appendChild(a);
      }
      ul.appendChild(li);
    });
    const st = relocStats();
    $("#relocStatusCount").textContent = `${st.sources_ok || 0}/${st.sources_total || 0}곳`;
  }

  /* ── 조직도 ────────────────────────────────────────────── */
  const ORG_GROUP_ORDER = [
    { key: "all", label: "전체" },
    { key: "commercial", label: "시중은행" },
    { key: "policy", label: "특수은행" },
    { key: "mutual_hq", label: "협동조합중앙회" },
  ];
  const orgInsts = () => (state.org && state.org.institutions) || [];
  const orgInst = (id) => orgInsts().find((i) => i.id === id) || null;
  const orgGroupLabel = (key) => {
    if (key === "commercial") return "시중은행";
    if (key === "policy") return "특수은행";
    if (key === "mutual_hq") return "협동조합중앙회";
    const g = ((state.org && state.org.groups) || []).find((x) => x.key === key);
    return g ? g.label : (key || "기타");
  };
  const orgInstsInGroup = (key) => {
    if (key === "all") return orgInsts();
    const g = ((state.org && state.org.groups) || []).find((x) => x.key === key);
    if (g && g.ids) return g.ids.map(orgInst).filter(Boolean);
    return orgInsts().filter((i) => i.group === key);
  };
  const orgLogoInfo = (inst) => ({
    name: inst.name,
    badge: inst.badge,
    color: inst.color,
    logo: inst.logo || (state.insts[inst.id] && state.insts[inst.id].logo) || "",
  });

  async function loadOrgchart() {
    try {
      const doc = await fetchJSON("data/orgcharts.json");
      if (doc && Array.isArray(doc.institutions) && doc.institutions.length) state.org = doc;
    } catch (err) { /* 조직도 데이터가 없어도 나머지 탭은 그대로 동작한다 */ }
  }

  function renderOrgchart() {
    const box = $("#orgDetail");
    if (!box) return;
    if (!state.org) {
      box.textContent = "";
      box.appendChild(el("p", "empty", "조직도 데이터를 불러오지 못했습니다. 잠시 뒤 새로고침해 주세요."));
      return;
    }
    if (!state.orgBuilt) {
      buildOrgControls();
      state.orgBuilt = true;
    }
    if (!orgInst(state.orgInst)) state.orgInst = orgInstsInGroup(state.orgGroup)[0]?.id || orgInsts()[0]?.id || null;
    syncOrgUI();
    renderOrgDetail();
  }

  function buildOrgControls() {
    const seg = $("#orgGroupSeg");
    seg.textContent = "";
    ORG_GROUP_ORDER.forEach((g) => {
      const n = orgInstsInGroup(g.key).length;
      const b = el("button", null, g.key === "all" ? g.label : `${g.label}(${n})`);
      b.type = "button";
      b.setAttribute("role", "tab");
      b.dataset.orgGroup = g.key;
      b.addEventListener("click", () => {
        state.orgGroup = g.key;
        const list = orgInstsInGroup(g.key);
        if (!list.some((i) => i.id === state.orgInst)) state.orgInst = list.length ? list[0].id : null;
        syncOrgUI();
        renderOrgDetail();
      });
      seg.appendChild(b);
    });
  }

  function buildOrgChips() {
    const box = $("#orgInstChips");
    box.textContent = "";
    const list = orgInstsInGroup(state.orgGroup);
    list.forEach((inst) => {
      const b = el("button", "org-chip");
      b.type = "button";
      b.dataset.inst = inst.id;
      b.setAttribute("role", "option");
      b.setAttribute("aria-selected", inst.id === state.orgInst ? "true" : "false");
      b.appendChild(logoNode(orgLogoInfo(inst), "sm"));
      const txt = el("span", "org-chip-txt");
      txt.appendChild(el("strong", "org-chip-name", inst.name));
      const head = inst.head || {};
      txt.appendChild(el("span", "org-chip-head", `${head.title || ""} ${head.name || ""}`.trim()));
      b.appendChild(txt);
      if (inst.head_next) b.appendChild(el("span", "org-chip-next", "차기 내정"));
      b.addEventListener("click", () => {
        state.orgInst = inst.id;
        syncOrgUI();
        renderOrgDetail();
        if (window.innerWidth < 720) {
          const detail = $("#orgDetail");
          if (detail) {
            const y = detail.getBoundingClientRect().top + window.scrollY - 70;
            window.scrollTo({ top: y, behavior: "smooth" });
          }
        }
      });
      box.appendChild(b);
    });
    if (!list.length) box.appendChild(el("p", "org-empty", "해당 구분의 기관이 없습니다."));
  }

  function syncOrgUI() {
    if (!state.org) return;
    document.querySelectorAll("#orgGroupSeg button").forEach((b) => {
      b.setAttribute("aria-selected", b.dataset.orgGroup === state.orgGroup ? "true" : "false");
    });
    buildOrgChips();
    $("#orgCount").textContent = `${orgInsts().length}곳`;
  }

  function orgLink(url, label, cls) {
    const href = safeHref(url);
    if (!href) return el("span", (cls ? cls + " " : "") + "org-link-off", label);
    const a = document.createElement("a");
    a.className = (cls ? cls + " " : "") + "org-link";
    a.href = href;
    a.target = "_blank";
    a.rel = "noopener noreferrer";
    a.textContent = label + " ↗";
    return a;
  }

  function orgBadge(inst) {
    const b = el("span", "org-head-badge", inst.badge || (inst.name || "?").slice(0, 2));
    b.style.background = inst.color || "#4e5968";
    b.style.color = "#fff";
    return b;
  }

  function orgHeadCard(inst) {
    const head = inst.head || {};
    const ph = inst.photo || {};
    const card = el("article", "org-head-card");
    const photoBox = el("div", "org-head-photo");
    const src = safeImg(ph.file || "");
    if (src) {
      const img = document.createElement("img");
      img.src = src;
      img.alt = `${inst.name} ${head.title || ""} ${head.name || ""}`.trim();
      img.decoding = "async";
      img.addEventListener("error", () => {
        photoBox.textContent = "";
        photoBox.appendChild(orgBadge(inst));
      });
      photoBox.appendChild(img);
    } else {
      photoBox.appendChild(orgBadge(inst));
    }
    card.appendChild(photoBox);

    const body = el("div", "org-head-body");
    body.appendChild(el("span", "org-head-role", head.title || "기관장"));
    body.appendChild(el("h3", "org-head-name", head.name || "미공개/확인 불가"));
    const termParts = [];
    if (head.since) termParts.push(`취임 ${head.since}`);
    if (head.term_until) termParts.push(`임기 ${head.term_until}`);
    if (termParts.length) body.appendChild(el("p", "org-head-term", termParts.join(" · ")));
    if (head.note) body.appendChild(el("p", "org-head-note", head.note));
    if (head.profile_url) {
      const p = el("p", "org-head-link");
      p.appendChild(orgLink(head.profile_url, `${inst.name} 공식 프로필`));
      body.appendChild(p);
    }
    const credit = el("p", "org-photo-credit");
    if (ph.credit) {
      credit.appendChild(el("span", null, `사진 출처: ${ph.credit}`));
      if (ph.page_url) {
        credit.appendChild(document.createTextNode(" · "));
        credit.appendChild(orgLink(ph.page_url, "원본 페이지"));
      }
      if (ph.source_url) {
        credit.appendChild(document.createTextNode(" · "));
        credit.appendChild(orgLink(ph.source_url, "이미지 URL"));
      }
    } else {
      credit.appendChild(el("span", null, "사진 출처: 미확인"));
    }
    body.appendChild(credit);
    card.appendChild(body);
    return card;
  }

  function orgNextCard(inst) {
    const n = inst.head_next;
    const card = el("article", "org-head-card org-next-card");
    const body = el("div", "org-head-body");
    body.appendChild(el("span", "org-next-badge", "2027-01-01 차기 내정 · 개편"));
    body.appendChild(el("span", "org-head-role next", n.title || "차기 기관장"));
    body.appendChild(el("h3", "org-head-name", n.name || "미공개/확인 불가"));
    if (n.note) body.appendChild(el("p", "org-head-note", n.note));
    if (n.source_url) {
      const p = el("p", "org-head-link");
      p.appendChild(orgLink(n.source_url, "출처 기사"));
      body.appendChild(p);
    }
    card.appendChild(body);
    return card;
  }

  const isNextBasis = (basis) => /2027/.test(String(basis || ""));
  // 데이터의 phase(next/now)를 우선 쓰고, 없으면 basis의 연도로 판단한다.
  const isNextLeader = (l) => (l && l.phase === "next") || (l && l.phase !== "now" && isNextBasis(l.basis));
  const normOrgName = (s) => String(s || "").replace(/\([^)]*\)/g, "").replace(/\s+/g, "").trim();

  function orgLeaderForNode(leaders, nodeName) {
    const parts = String(nodeName || "").split(/[\/·]/).map(normOrgName).filter(Boolean);
    return leaders.find((l) => {
      if (!l.name || l.name === "미공개/확인 불가") return false;
      const scopeParts = String(l.scope || "").split(/[\/·]/).map(normOrgName).filter(Boolean);
      return parts.some((p) => scopeParts.some((s) => s === p || s.startsWith(p) || p.startsWith(s)));
    }) || null;
  }

  function orgStructureSection(inst) {
    const oc = inst.org_chart || {};
    const sec = el("section", "panel org-structure-panel");
    const sh = el("div", "org-sec-head");
    sh.appendChild(el("h3", null, "조직도"));
    if (oc.as_of) sh.appendChild(el("span", "org-asof", oc.as_of));
    sec.appendChild(sh);
    if (oc.summary) sec.appendChild(el("p", "org-summary", oc.summary));
    if (oc.url_note) sec.appendChild(el("p", "org-url-note", `조직도 URL 참고: ${oc.url_note}`));
    const leaders = inst.leaders || [];
    const tree = el("div", "org-tree");
    (oc.structure || []).forEach((node) => {
      const card = el("article", "org-node");
      const nh = el("div", "org-node-head");
      nh.appendChild(el("span", "org-node-name", node.name));
      const l = orgLeaderForNode(leaders, node.name);
      if (l) {
        const next = isNextLeader(l);
        const pill = el("span", "org-node-leader" + (next ? " next" : ""), `${l.title} ${l.name}${next ? " · 2027 예정" : ""}`);
        nh.appendChild(pill);
      }
      card.appendChild(nh);
      const kids = node.children || [];
      if (kids.length) {
        const ul = el("ul", "org-node-children");
        kids.forEach((c) => ul.appendChild(el("li", null, String(c))));
        card.appendChild(ul);
      }
      tree.appendChild(card);
    });
    if (!(oc.structure || []).length) tree.appendChild(el("p", "empty", "조직도 구조가 공개되지 않았습니다 — 미공개/확인 불가."));
    sec.appendChild(tree);
    return sec;
  }

  function orgLeaderCard(l, kind) {
    const unknown = !l.name || l.name === "미공개/확인 불가";
    const card = el("article", "org-leader" + (kind === "next" ? " next" : "") + (unknown ? " unknown" : ""));
    const top = el("div", "org-leader-top");
    top.appendChild(el("strong", "org-leader-name", unknown ? "미공개/확인 불가" : l.name));
    top.appendChild(el("span", "org-leader-title", l.title || "직책 미상"));
    card.appendChild(top);
    if (l.scope && l.scope !== "-") card.appendChild(el("p", "org-leader-scope", l.scope));
    if (l.basis) card.appendChild(el("p", "org-leader-basis", l.basis));
    if (l.source_url) {
      const p = el("p", "org-leader-src");
      p.appendChild(orgLink(l.source_url, "출처"));
      card.appendChild(p);
    }
    return card;
  }

  function orgLeadersSection(inst) {
    const all = (inst.leaders || []).filter((l) => {
      const head = inst.head || {};
      return !(l.name === head.name && l.title === head.title);
    });
    const sec = el("section", "panel org-leaders-panel");
    const sh = el("div", "org-sec-head");
    sh.appendChild(el("h3", null, "부문장 · 그룹장"));
    sh.appendChild(el("span", "count-pill soft", `${all.length}명`));
    sec.appendChild(sh);
    sec.appendChild(el("p", "org-leaders-note", "부문장·그룹장은 이름과 직책만 표시합니다(사진 없음). 2026년 12월 연말 인사로 발표된 2027-01-01 차기 내정·개편은 현직과 나눠 표시합니다."));
    if (!all.length) {
      sec.appendChild(el("p", "empty", "공개된 부문장 명단이 없습니다 — 미공개/확인 불가."));
      return sec;
    }
    const groups = [
      { kind: "now", badge: "2026-12-25 현직 기준", list: all.filter((l) => !isNextLeader(l)) },
      { kind: "next", badge: "2027-01-01 차기 내정 · 개편", list: all.filter((l) => isNextLeader(l)) },
    ];
    groups.forEach((g) => {
      if (!g.list.length) return;
      const gl = el("div", "org-leader-group " + g.kind);
      const gh = el("div", "org-leader-group-head");
      gh.appendChild(el("span", g.kind === "next" ? "org-badge-next" : "org-badge-now", g.badge));
      gh.appendChild(el("strong", null, `${g.list.length}명`));
      gl.appendChild(gh);
      const grid = el("div", "org-leader-grid");
      g.list.forEach((l) => grid.appendChild(orgLeaderCard(l, g.kind)));
      gl.appendChild(grid);
      sec.appendChild(gl);
    });
    return sec;
  }

  function orgMetaSection(inst) {
    const oc = inst.org_chart || {};
    const ph = inst.photo || {};
    const sec = el("section", "panel org-meta-panel");
    const dl = el("dl", "org-meta-list");
    const addRow = (k, node) => {
      dl.appendChild(el("dt", null, k));
      const dd = el("dd");
      if (typeof node === "string") dd.textContent = node;
      else dd.appendChild(node);
      dl.appendChild(dd);
    };
    addRow("기준일", `${inst.as_of || state.org.as_of || ""}${oc.as_of ? " · " + oc.as_of : ""}`);
    if (oc.url) {
      const p = el("span");
      p.appendChild(orgLink(oc.url, oc.title || "공식 조직도"));
      addRow("공식 조직도", p);
    } else {
      addRow("공식 조직도", "미확인");
    }
    const cp = el("span");
    if (ph.credit) cp.appendChild(document.createTextNode(ph.credit));
    if (ph.page_url) {
      if (ph.credit) cp.appendChild(document.createTextNode(" · "));
      cp.appendChild(orgLink(ph.page_url, "원본 페이지"));
    }
    if (ph.source_url) {
      if (ph.credit || ph.page_url) cp.appendChild(document.createTextNode(" · "));
      cp.appendChild(orgLink(ph.source_url, "이미지 URL"));
    }
    addRow("사진 출처", cp.childNodes.length ? cp : "미확인");
    if ((inst.sources || []).length) {
      const sp = el("div", "org-source-list");
      inst.sources.forEach((s) => {
        sp.appendChild(orgLink(s.url, s.label || "출처", "org-source-link"));
      });
      addRow("참고 출처", sp);
    }
    sec.appendChild(dl);
    if (inst.notes) {
      const np = el("p", "org-meta-notes");
      np.appendChild(el("strong", null, "유의사항 · "));
      np.appendChild(document.createTextNode(inst.notes));
      sec.appendChild(np);
    }
    sec.appendChild(el("p", "org-meta-foot", "사진·초상·상표의 권리는 각 기관과 권리자에게 있습니다. 부문장·그룹장 사진은 수집·표시하지 않습니다."));
    return sec;
  }

  function renderOrgDetail() {
    const box = $("#orgDetail");
    box.textContent = "";
    const inst = orgInst(state.orgInst);
    if (!inst) {
      box.appendChild(el("p", "empty", "기관을 선택해 주세요."));
      return;
    }
    box.dataset.inst = inst.id;

    const main = el("div", "panel org-main-panel");
    const top = el("div", "org-detail-top");
    top.appendChild(logoNode(orgLogoInfo(inst), "md"));
    const tw = el("div", "org-detail-title");
    tw.appendChild(el("h2", "org-detail-name", inst.name));
    const sub = el("div", "org-detail-sub");
    sub.appendChild(el("span", "tag org-group-tag", orgGroupLabel(inst.group)));
    sub.appendChild(el("span", "org-asof-pill", `기준일 ${inst.as_of || state.org.as_of || ""}`));
    tw.appendChild(sub);
    top.appendChild(tw);
    main.appendChild(top);

    const hgrid = el("div", "org-head-grid" + (inst.head_next ? "" : " single"));
    hgrid.appendChild(orgHeadCard(inst));
    if (inst.head_next) hgrid.appendChild(orgNextCard(inst));
    main.appendChild(hgrid);
    box.appendChild(main);

    box.appendChild(orgStructureSection(inst));
    box.appendChild(orgLeadersSection(inst));
    box.appendChild(orgMetaSection(inst));
  }

  /* ── 모달 ───────────────────────────────────────────── */
  let lastFocused = null;
  function openModal(job) {
    lastFocused = document.activeElement;
    const info = instInfo(job);
    const badgeBox = $("#modalBadge");
    badgeBox.textContent = "";
    badgeBox.className = "modal-logo";
    badgeBox.appendChild(logoNode(info, "md"));
    $("#modalInst").textContent = job.institution;
    $("#modalTitle").textContent = job.title;
    const dl = $("#modalMeta");
    dl.textContent = "";
    const rows = [
      ["업권", GROUP_LABEL[job.group] || "기타"],
      ["채용구분", job.category || "기타"],
    ];
    if (job.group === "relocation") {
      const rg = relocRegion(job.region_id);
      const inr = relocInst(job.institution_id);
      if (rg) rows.push(["이전 권역", `${rg.name} (${rg.category})`]);
      if (inr) {
        rows.push(["이전 예정지", inr.sigungu
          ? `${rg ? rg.name : ""} ${inr.sigungu} (${inr.sigungu_basis || "보도자료 명시"})`
          : `${rg ? rg.name : ""} · 세부 입지 미확정(추후 협의)`]);
      }
      if (inr && inr.condition) rows.push(["추진 조건", inr.condition_note || "법령 개정·협의 후 추진"]);
    }
    if (job.role) rows.push(["직무", job.role]);
    rows.push(["접수기간", fmtRange(job.start_date, job.end_date)]);
    if (job.date_kind !== "deadline") rows.push(["마감일", "원문에서 확인 필요"]);
    if (job.region) rows.push(["지역", job.region]);
    if (job.office) rows.push(["사무소", job.office]);
    rows.forEach(([k, v]) => {
      dl.appendChild(el("dt", null, k));
      dl.appendChild(el("dd", null, v));
    });
    const link = $("#modalLink");
    link.href = safeHref(job.url) || "#";
    link.textContent = job.date_kind === "deadline" ? "원문 공고 보기" : "원문에서 기간 확인";
    $("#modal").hidden = false;
    document.body.classList.add("lock");
    $("#modalClose").focus();
  }

  function closeModal() {
    $("#modal").hidden = true;
    document.body.classList.remove("lock");
    if (lastFocused && lastFocused.focus) lastFocused.focus();
  }

  /* ── 탭·라우팅 ──────────────────────────────────────── */
  const VIEWS = { calendar: "#viewCalendar", list: "#viewList", banks: "#viewBanks", relocation: "#viewRelocation", orgchart: "#viewOrgchart" };
  function setView(name, opts) {
    if (!VIEWS[name]) name = "calendar";
    state.view = name;
    Object.entries(VIEWS).forEach(([k, sel]) => { $(sel).hidden = k !== name; });
    document.querySelectorAll("#viewTabs button").forEach((b) => {
      b.setAttribute("aria-selected", b.dataset.view === name ? "true" : "false");
    });
    if (!opts || !opts.keepHash) {
      const target = "#" + name;
      if (location.hash !== target) {
        try { history.replaceState(null, "", target); } catch (e) { location.hash = target; }
      }
    }
  }

  function applyRoute(hash) {
    const name = (hash || "").replace("#", "").trim();
    const v = VIEWS[name] ? name : "calendar";
    setView(v, { keepHash: true });
    if (v === "relocation") renderRelocation();
    if (v === "orgchart") renderOrgchart();
  }

  function syncFilterUI() {
    document.querySelectorAll("#sectorSeg button").forEach((b) => {
      b.setAttribute("aria-selected", b.dataset.sector === state.sector ? "true" : "false");
    });
    $("#instSel").value = state.inst;
    $("#catSel").value = state.cat;
    $("#sortSel").value = state.sort;
    $("#d3Only").setAttribute("aria-pressed", state.d3 ? "true" : "false");
    const q = $("#q");
    if (q.value.trim().toLowerCase() !== state.q) q.value = state.q;
    $("#qClear").hidden = !state.q;
  }

  /* ── 이벤트 ─────────────────────────────────────────── */
  function bind() {
    document.querySelectorAll("#viewTabs button").forEach((b) => {
      b.addEventListener("click", () => {
        setView(b.dataset.view);
        if (b.dataset.view === "calendar") renderCalendar();
        if (b.dataset.view === "list") renderList();
        if (b.dataset.view === "banks") renderBanks();
        if (b.dataset.view === "relocation") renderRelocation();
        if (b.dataset.view === "orgchart") renderOrgchart();
        window.scrollTo({ top: 0, behavior: "smooth" });
      });
    });
    window.addEventListener("hashchange", () => applyRoute(location.hash));

    $("#calPrev").addEventListener("click", () => {
      state.calMonth -= 1;
      if (state.calMonth < 0) { state.calMonth = 11; state.calYear -= 1; }
      renderCalendar();
    });
    $("#calNext").addEventListener("click", () => {
      state.calMonth += 1;
      if (state.calMonth > 11) { state.calMonth = 0; state.calYear += 1; }
      renderCalendar();
    });
    $("#calToday").addEventListener("click", () => {
      const now = new Date();
      state.calYear = now.getFullYear();
      state.calMonth = now.getMonth();
      renderCalendar();
      if (jobs().some((j) => j.date_kind === "deadline" && j.end_date === todayISO())) {
        selectDay(todayISO());
      }
    });

    document.querySelectorAll("#sectorSeg button").forEach((b) => {
      b.addEventListener("click", () => {
        state.sector = b.dataset.sector;
        state.inst = "all";
        syncFilterUI();
        renderList();
      });
    });
    $("#instSel").addEventListener("change", (e) => {
      state.inst = e.target.value;
      if (state.inst !== "all" && state.insts[state.inst]) {
        const g = state.insts[state.inst].group;
        const bucket = Object.keys(SECTOR_MATCH).find((k) => SECTOR_MATCH[k] && SECTOR_MATCH[k].includes(g));
        if (bucket) state.sector = bucket;
      }
      syncFilterUI();
      renderList();
    });
    $("#catSel").addEventListener("change", (e) => { state.cat = e.target.value; renderList(); });
    $("#sortSel").addEventListener("change", (e) => { state.sort = e.target.value; renderList(); });
    $("#d3Only").addEventListener("click", () => {
      state.d3 = !state.d3;
      syncFilterUI();
      renderList();
    });
    $("#listReset").addEventListener("click", () => {
      state.sector = "all"; state.inst = "all"; state.cat = "all";
      state.d3 = false; state.q = ""; state.sort = "deadline";
      syncFilterUI();
      renderList();
      renderBanks();
    });

    const q = $("#q");
    let timer = null;
    q.addEventListener("input", () => {
      clearTimeout(timer);
      timer = setTimeout(() => {
        state.q = q.value.trim().toLowerCase();
        $("#qClear").hidden = !state.q;
        if (state.view !== "list") setView("list");
        renderList();
        renderBanks();
      }, 120);
    });
    $("#qClear").addEventListener("click", () => {
      q.value = "";
      state.q = "";
      $("#qClear").hidden = true;
      renderList();
      renderBanks();
      q.focus();
    });

    $("#modalClose").addEventListener("click", closeModal);
    $("#modalDismiss").addEventListener("click", closeModal);
    $("#modalBackdrop").addEventListener("click", closeModal);
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && !$("#modal").hidden) closeModal();
    });
  }

  bind();
  load();
})();
