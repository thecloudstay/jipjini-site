// 화면 공용 도우미 — 로그인 상태·CSRF·조회·공용 머리/메뉴/상태 줄. 화면마다 이 파일을 불러 쓴다.
// AI 티 없는 전문가용: 글보다 숫자, 선 아이콘(여기선 글자), 넉넉한 간격. 이모지 없음.
const JJ = {
  csrf: null,
  role: null,
  offline: false,

  async api(path, opts = {}) {
    const headers = Object.assign({ "Content-Type": "application/json" }, opts.headers || {});
    if (opts.method && opts.method !== "GET" && this.csrf) headers["x-csrf"] = this.csrf;
    const res = await fetch(path, { method: opts.method || "GET", headers, body: opts.body ? JSON.stringify(opts.body) : undefined });
    if (res.status === 401) { if (!location.pathname.endsWith("login.html")) location.href = "login.html"; return { ok: false, why: "no_session" }; }
    return res.json();
  },

  async requireSession() {
    const me = await this.api("/api/me");
    if (!me.ok) { location.href = "login.html"; return null; }
    this.csrf = me.csrf; this.role = me.role; this.offline = me.offline;
    return me;
  },

  // 머리 + 메뉴(역할에 따라 메뉴를 가린다).
  renderChrome(active, me) {
    const owner = me.role === "owner";
    const items = [
      ["today.html", "오늘", true],
      ["calendar.html", "달력", true],
      ["ledger.html", "예약 장부", true],
      ["cleaning.html", "청소", true],
      ["rooms.html", "객실·요금", owner],
      ["airbnb.html", "에어비앤비 연동", owner],
      ["staff.html", "직원·기기", owner],
      ["export.html", "내보내기·백업·해지", owner],
    ].filter((x) => x[2]);
    const menu = items.map(([h, t]) => `<a href="${h}" class="${h === active ? "on" : ""}">${t}</a>`).join("");
    const who = `${me.role === "owner" ? "주인" : "직원"}${me.offline ? " · 오프라인 로그인" : ""}`;
    document.getElementById("chrome").innerHTML =
      `<div class="topbar"><div class="topbar-inner">
         <span class="brand">숙소 관리</span>
         <nav class="menu">${menu}</nav>
         <span class="spacer"></span>
         <span class="who">${who}</span>
         <button onclick="JJ.logout()" style="margin-left:14px">로그아웃</button>
       </div></div>
       <div id="statusbar"></div>`;
    this.renderStatus(me.status);
  },

  // 상태 줄(설계 4.2 로컬판): 마지막 올리기 성공·밀림·격리·내보내기 정상/중단.
  renderStatus(st) {
    if (!st) return;
    let cls = "statusbar";
    let note = "";
    if (st.site_state !== "active" || !st.export_ok) cls += " is-warn";
    else if (st.pending > 0 || st.rejected > 0) cls += " is-caution";
    if (!st.export_ok) note = `<span class="note">에어비앤비 내보내기 중단 중 · 사유: ${st.export_reason || st.site_state}</span>`;
    const push = st.last_push_ok ? new Date(st.last_push_ok).toLocaleString("ko-KR") : "아직 없음";
    document.getElementById("statusbar").className = cls;
    document.getElementById("statusbar").innerHTML =
      `<div class="statusbar-inner">
         <span><span class="k">마지막 올리기 성공</span><span class="v">${push}</span></span>
         <span><span class="k">밀린 건수</span><span class="v">${st.pending}</span></span>
         <span><span class="k">격리</span><span class="v">${st.rejected}</span></span>
         <span><span class="k">숙소 상태</span><span class="v">${this.stateLabel(st.site_state)}</span></span>
         ${note}
       </div>`;
  },

  stateLabel(s) {
    return ({ setup: "설정", active: "정상", resyncing: "다시 올리는 중", uncertain: "불확실", suspended: "끊김" })[s] || s;
  },

  async logout() { await this.api("/api/logout", { method: "POST" }); location.href = "login.html"; },

  esc(s) { return String(s == null ? "" : s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]); },
  fmtDate(s) { return s ? new Date(s).toLocaleString("ko-KR", { month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit" }) : ""; },
};
