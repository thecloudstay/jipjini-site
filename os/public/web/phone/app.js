// 폰 읽기 화면 — 클라우드 비민감 요약만 읽는다. 쓰기 없음.(설계 4.2)
// 로그인(아이디+비밀번호+앱 인증기 2단계) 뒤 자기 조직의 숙소·오늘·달력·청소·충돌을 본다.
// 통제는 전부 서버(행 수준 보안 + aal2)에 있다. 이 파일에는 비밀값이 없다(발행키만 config.js 에).
import { createClient } from "https://esm.sh/@supabase/supabase-js@2.121.0";

const CFG = window.__STAY__;
const $ = (id) => document.getElementById(id);

// 설정이 없으면(배포 전) 안내만 띄운다.
if (!CFG || !CFG.SUPABASE_URL || CFG.SUPABASE_URL.includes("<")) {
  document.querySelector("main").innerHTML =
    '<div class="card setup-missing"><h1 class="brand">설정 전</h1>' +
    "<p class=\"muted\">config.example.js 를 config.js 로 복사하고 프로젝트 주소와 발행키를 채우면 화면이 켜집니다.</p></div>";
  throw new Error("config_missing");
}

const sb = createClient(CFG.SUPABASE_URL, CFG.SUPABASE_PUBLISHABLE_KEY, {
  auth: { persistSession: true, autoRefreshToken: true, detectSessionInUrl: false },
});

const KST_UNKNOWN = "—";
let state = { sites: [], siteId: null, tz: "Asia/Seoul" };

// ───────────────────────── 시각·날짜 도우미 ─────────────────────────
function ymdIn(tz, d = new Date()) {
  const p = Object.fromEntries(new Intl.DateTimeFormat("en-CA", {
    timeZone: tz, year: "numeric", month: "2-digit", day: "2-digit",
  }).formatToParts(d).map((x) => [x.type, x.value]));
  return `${p.year}-${p.month}-${p.day}`;
}
function hhmmIn(tz, iso) {
  if (!iso) return KST_UNKNOWN;
  return new Intl.DateTimeFormat("ko-KR", {
    timeZone: tz, hour: "2-digit", minute: "2-digit", hour12: false,
  }).format(new Date(iso));
}
// 오늘이면 HH:MM, 아니면 M/D HH:MM
function stampIn(tz, iso) {
  if (!iso) return KST_UNKNOWN;
  const today = ymdIn(tz);
  const day = ymdIn(tz, new Date(iso));
  const hm = hhmmIn(tz, iso);
  if (day === today) return hm;
  const [, mo, da] = day.split("-");
  return `${Number(mo)}/${Number(da)} ${hm}`;
}
function minutesSince(iso) {
  if (!iso) return Infinity;
  return (Date.now() - new Date(iso).getTime()) / 60000;
}
function addDays(ymd, n) {
  const [y, m, d] = ymd.split("-").map(Number);
  const t = new Date(Date.UTC(y, m - 1, d + n));
  return t.toISOString().slice(0, 10);
}
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) =>
  ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

// ───────────────────────── 로그인 ─────────────────────────
async function currentAal() {
  const { data } = await sb.auth.mfa.getAuthenticatorAssuranceLevel();
  return data ?? { currentLevel: null, nextLevel: null };
}

async function handleLogin(ev) {
  ev.preventDefault();
  const btn = $("login-btn");
  const err = $("login-error");
  err.hidden = true;
  btn.disabled = true;
  try {
    const { data: sess } = await sb.auth.getSession();
    // 아직 세션이 없으면 비밀번호로 로그인
    if (!sess?.session) {
      const { error } = await sb.auth.signInWithPassword({
        email: $("email").value.trim().toLowerCase(),
        password: $("password").value,
      });
      if (error) { showLoginError("아이디 또는 비밀번호가 올바르지 않습니다."); return; }
    }
    // 2단계 필요 여부
    const aal = await currentAal();
    if (aal.currentLevel !== "aal2" && aal.nextLevel === "aal2") {
      const totp = $("totp").value.trim();
      if (!totp) {
        $("totp-field").hidden = false;
        $("totp").focus();
        showLoginError("앱 인증기 6자리를 입력하세요.");
        return;
      }
      const { data: fdata } = await sb.auth.mfa.listFactors();
      const factor = (fdata?.totp ?? []).find((f) => f.status === "verified");
      if (!factor) { showLoginError("이 계정에 앱 인증기가 등록돼 있지 않습니다. 숙소 컴퓨터 또는 가입 화면에서 먼저 등록하세요."); return; }
      const { error: vErr } = await sb.auth.mfa.challengeAndVerify({ factorId: factor.id, code: totp });
      if (vErr) { showLoginError("인증기 코드가 맞지 않습니다."); return; }
    }
    await enterDash();
  } catch (e) {
    console.error(e);
    showLoginError("로그인 중 문제가 생겼습니다. 잠시 뒤 다시 시도하세요.");
  } finally {
    btn.disabled = false;
  }
  function showLoginError(m) { err.textContent = m; err.hidden = false; }
}

async function logout() {
  await sb.auth.signOut();
  location.reload();
}

// ───────────────────────── 자료 읽기 ─────────────────────────
async function enterDash() {
  const { data: sites, error } = await sb
    .from("site").select("id,name,timezone,state,epoch").order("name");
  if (error) { console.error(error); return; }
  state.sites = sites ?? [];
  if (state.sites.length === 0) {
    $("view-login").hidden = true;
    $("view-dash").hidden = false;
    $("statusbar").hidden = false;
    $("today-tiles").hidden = true;
    $("refreshed").textContent = "볼 수 있는 숙소가 없습니다.";
    return;
  }
  const sel = $("site-select");
  sel.innerHTML = state.sites.map((s) => `<option value="${esc(s.id)}">${esc(s.name)}</option>`).join("");
  state.siteId = state.sites[0].id;
  $("view-login").hidden = true;
  $("view-dash").hidden = false;
  $("statusbar").hidden = false;
  await loadSite();
}

async function loadSite() {
  const site = state.sites.find((s) => s.id === state.siteId);
  if (!site) return;
  state.tz = site.timezone || "Asia/Seoul";
  const today = ymdIn(state.tz);
  const until = addDays(today, 14);

  const [ds, units, bookings, cleaning, conflicts] = await Promise.all([
    sb.from("device_state")
      .select("last_push_ok_at,last_contact_at,pending_count,oldest_pending_sec,rejected_count,rejected_booking,verify_ok_at")
      .eq("site_id", site.id).maybeSingle(),
    sb.from("unit").select("id,name,sort_order,active").eq("site_id", site.id).order("sort_order"),
    sb.from("booking")
      .select("id,unit_id,block_unit_id,stay_type,checkin_at,checkout_at,block_from,block_to,status,source,has_conflict")
      .eq("site_id", site.id).is("deleted_at", null)
      .in("status", ["held", "confirmed", "checked_in"])
      .lt("block_from", until).gte("block_to", today),
    sb.from("cleaning").select("unit_id,state").eq("site_id", site.id),
    sb.from("conflict").select("unit_id,block_from,block_to,kind").eq("site_id", site.id).is("deleted_at", null),
  ]);

  const data = {
    site,
    ds: ds.data ?? null,
    units: (units.data ?? []).filter((u) => u.active),
    bookings: bookings.data ?? [],
    cleaning: cleaning.data ?? [],
    conflicts: conflicts.data ?? [],
    today,
  };
  renderStatusbar(data);
  renderTiles(data);
  renderCalendar(data);
  renderCleaning(data);
  renderAlerts(data);
  $("refreshed").textContent = `갱신 ${hhmmIn(state.tz, new Date().toISOString())} · 숙소 시각 기준`;
}

// ───────────────────────── 상태 줄(설계 4.2 표) ─────────────────────────
function renderStatusbar({ site, ds }) {
  const bar = $("statusbar");
  const note = $("s-note");
  const exp = $("s-export");
  bar.classList.remove("is-caution", "is-warn");
  note.hidden = true; exp.hidden = true;

  const contactIso = ds?.last_contact_at ?? null;
  const pushIso = ds?.last_push_ok_at ?? null;
  const pending = ds?.pending_count ?? 0;
  const rejected = ds?.rejected_count ?? 0;
  const rejBooking = ds?.rejected_booking ?? 0;
  const oldest = ds?.oldest_pending_sec ?? 0;
  const mins = minutesSince(contactIso);

  $("s-push").textContent = stampIn(state.tz, pushIso);
  $("s-contact").textContent = stampIn(state.tz, contactIso);

  // 응답이 25분 넘게 없으면: 밀린 건수를 클라우드가 알 수 없다 → 숫자 대신 경고(설계 4.2 마지막 문단)
  if (mins > 25 || !contactIso) {
    $("s-pending").textContent = KST_UNKNOWN;
    bar.classList.add("is-warn");
    note.textContent = `숙소 컴퓨터가 ${stampIn(state.tz, contactIso)} 이후 응답이 없습니다. 그 뒤 입력한 내용은 여기 보이지 않을 수 있고, 지금은 새 예약을 입력할 수 없습니다.`;
    note.hidden = false;
  } else {
    $("s-pending").textContent = String(pending);
    // 경고: 격리 행 있음 / 사본 불일치(uncertain) / 다시 올리는 중
    if (rejected > 0 || site.state === "uncertain" || site.state === "resyncing" || site.state === "setup" || site.state === "suspended") {
      bar.classList.add("is-warn");
      const why = site.state === "uncertain" ? "사본이 숙소 컴퓨터와 다릅니다"
        : site.state === "resyncing" ? "숙소 컴퓨터가 자료를 다시 올리는 중입니다"
        : site.state === "setup" ? "아직 숙소 컴퓨터와 짝짓기 전입니다"
        : site.state === "suspended" ? "숙소 컴퓨터 연결이 끊겼습니다"
        : `숙소 컴퓨터가 올리지 못한(격리) 변경 ${rejected}건이 있습니다`;
      note.textContent = `${why}.`;
      note.hidden = false;
    } else if (pending >= 1) {
      // 주의: 밀린 건수 1 이상
      bar.classList.add("is-caution");
      note.textContent = `숙소 컴퓨터에 아직 올라오지 않은 변경 ${pending}건이 있습니다.`;
      note.hidden = false;
    }
  }

  // 에어비앤비 내보내기 상태(설계 5.6 신선 기준을 그대로 비춘다)
  const fresh = site.state === "active" && mins <= 25 && oldest <= 600 && rejBooking === 0;
  exp.textContent = fresh ? "에어비앤비 내보내기 정상" : "에어비앤비 내보내기 중단 중";
  exp.hidden = false;
}

// ───────────────────────── 오늘 숫자 4개 ─────────────────────────
function renderTiles({ units, bookings, today }) {
  const t = state.tz;
  let cin = 0, cout = 0, stay = 0;
  const occupiedUnits = new Set();
  for (const b of bookings) {
    const inDay = ymdIn(t, new Date(b.checkin_at));
    const outDay = ymdIn(t, new Date(b.checkout_at));
    if (inDay === today) cin += 1;
    if (outDay === today) cout += 1;
    if (b.status === "checked_in") stay += 1;
    // 오늘 밤을 막는 예약: block_from <= today < block_to
    if (b.block_from <= today && today < b.block_to) {
      occupiedUnits.add(b.block_unit_id);
    }
  }
  const free = Math.max(0, units.length - occupiedUnits.size);
  $("t-in").textContent = String(cin);
  $("t-out").textContent = String(cout);
  $("t-stay").textContent = String(stay);
  $("t-free").textContent = String(free);
}

// ───────────────────────── 14일 달력 ─────────────────────────
function renderCalendar({ units, bookings, today, conflicts }) {
  const days = Array.from({ length: 14 }, (_, i) => addDays(today, i));
  const conflictNights = new Set();
  for (const c of conflicts) {
    for (let d = c.block_from; d < c.block_to; d = addDays(d, 1)) conflictNights.add(`${c.unit_id}|${d}`);
  }
  // 방×밤 → 종류
  const cell = new Map();
  for (const b of bookings) {
    for (let d = b.block_from; d < b.block_to; d = addDays(d, 1)) {
      const key = `${b.block_unit_id}|${d}`;
      const kind = b.has_conflict || conflictNights.has(key) ? "conflict"
        : b.source === "airbnb_block" ? "airbnb" : "manual";
      // 충돌 > 예약 > 외부차단 우선
      const prev = cell.get(key);
      if (prev === "conflict") continue;
      if (kind === "conflict" || prev !== "manual") cell.set(key, kind);
    }
  }

  const head = ["<tr><th class=\"unit\">객실</th>"];
  for (const d of days) {
    const [, mo, da] = d.split("-");
    const cls = d === today ? "is-today" : "";
    head.push(`<th class="${cls}">${Number(mo)}/${Number(da)}</th>`);
  }
  head.push("</tr>");

  const rows = [];
  const list = units.length ? units : [{ id: "", name: "(객실 없음)" }];
  for (const u of list) {
    const tds = [`<td class="unit">${esc(u.name)}</td>`];
    for (const d of days) {
      const k = `${u.id}|${d}`;
      const kind = cell.get(k);
      const cls = kind === "manual" ? "cell b-manual"
        : kind === "airbnb" ? "cell b-airbnb"
        : kind === "conflict" ? "cell b-conflict" : "cell";
      tds.push(`<td class="${cls}"></td>`);
    }
    rows.push(`<tr>${tds.join("")}</tr>`);
  }
  $("cal").innerHTML = head.join("") + rows.join("");
}

// ───────────────────────── 청소 상태 ─────────────────────────
function renderCleaning({ units, cleaning }) {
  const label = { dirty: "청소 필요", cleaning: "청소 중", clean: "청소 완료", inspect: "점검", blocked: "사용 중지" };
  const byUnit = new Map(cleaning.map((c) => [c.unit_id, c.state]));
  const html = units.map((u) => {
    const st = byUnit.get(u.id) ?? "clean";
    return `<div class="clean-item st-${st}"><span class="clean-name">${esc(u.name)}</span>` +
           `<span class="clean-state">${label[st] ?? st}</span></div>`;
  }).join("");
  $("clean").innerHTML = html || '<p class="muted">객실이 없습니다.</p>';
}

// ───────────────────────── 알림(충돌·보류) ─────────────────────────
function renderAlerts({ conflicts, bookings }) {
  const box = $("alerts");
  const items = [];
  if (conflicts.length) {
    items.push(`외부 차단과 예약이 겹친 충돌 ${conflicts.length}건이 있습니다. 숙소 컴퓨터에서 확인하세요.`);
  }
  const held = bookings.filter((b) => b.status === "held").length;
  if (held) items.push(`사람 확인이 필요한 보류 ${held}건이 있습니다.`);
  if (!items.length) { box.hidden = true; box.innerHTML = ""; return; }
  box.hidden = false;
  box.innerHTML = "<h2>확인이 필요합니다</h2><ul>" + items.map((i) => `<li>${esc(i)}</li>`).join("") + "</ul>";
}

// ───────────────────────── 당겨서 새로 고침 ─────────────────────────
function setupPullToRefresh() {
  let startY = 0, pulling = false;
  window.addEventListener("touchstart", (e) => {
    if (window.scrollY === 0 && !$("view-dash").hidden) { startY = e.touches[0].clientY; pulling = true; }
  }, { passive: true });
  window.addEventListener("touchend", (e) => {
    if (pulling && e.changedTouches[0].clientY - startY > 80) loadSite();
    pulling = false;
  }, { passive: true });
}

// ───────────────────────── 시작 ─────────────────────────
$("login-form").addEventListener("submit", handleLogin);
$("logout-btn").addEventListener("click", logout);
$("refresh-btn").addEventListener("click", loadSite);
$("site-select").addEventListener("change", (e) => { state.siteId = e.target.value; loadSite(); });
setupPullToRefresh();

// 이미 2단계까지 로그인돼 있으면 바로 조회로
(async () => {
  const { data } = await sb.auth.getSession();
  if (data?.session) {
    const aal = await currentAal();
    if (aal.currentLevel === "aal2") await enterDash();
  }
})();
