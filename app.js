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
  const VIEWS = { calendar: "#viewCalendar", list: "#viewList", banks: "#viewBanks" };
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
    setView(VIEWS[name] ? name : "calendar", { keepHash: true });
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
