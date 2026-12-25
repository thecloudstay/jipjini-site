// 갱신기(StayLocalUpdater) — 새 판 확인·검증·교체·건강검사·되돌림(설계 6.3).
// 6시간마다 판 정보를 받고, 서명·해시가 맞으면 숙소 새벽 3~5시에 교체한다. 실패하면 이전 판으로 자동 복귀.
// ★ 라이브 금지: UPDATE_FEED_URL 이 없으면 아무 것도 내려받지 않는다(대표 배포 설정 전).
import * as fs from "node:fs";
import * as path from "node:path";
import { execFileSync } from "node:child_process";
import { verifyManifest, sha256Hex, type VersionManifest } from "./verify";
import { PATHS, APP_VERSION } from "../body/config";

const CHECK_MS = 6 * 60 * 60 * 1000;         // 6시간마다
const HEALTH_TIMEOUT_MS = 90 * 1000;         // 시작 후 90초 안에 건강검사 통과
const FEED_URL = process.env["STAYLOCAL_UPDATE_FEED"] ?? ""; // version.json 주소. 없으면 라이브 전

// 윈도우 프로그램 폴더(현재 판이 'current' 심볼릭/정션으로 가리킴). 교체는 폴더 전환으로.
const PROGRAM_ROOT = process.env["STAYLOCAL_PROGRAM"] ?? "C:\\Program Files\\StayLocal";

function ulog(line: string): void {
  try {
    fs.mkdirSync(PATHS.logsDir, { recursive: true });
    fs.appendFileSync(path.join(PATHS.logsDir, `updater-${new Date().toISOString().slice(0, 10)}.log`), `${new Date().toISOString()} ${line}\n`);
  } catch { /* 무시 */ }
}

async function fetchManifest(): Promise<VersionManifest | null> {
  if (!FEED_URL) return null;
  const res = await fetch(FEED_URL, { signal: AbortSignal.timeout(15_000) });
  if (!res.ok) return null;
  return (await res.json()) as VersionManifest;
}

// 숙소 새벽 3~5시이고 진행 중 작업이 없을 때만 교체(설계 6.3). 간이로 3~5시만 본다.
function inWindow(): boolean {
  const h = new Date().getHours();
  return h >= 3 && h < 5;
}

async function checkOnce(): Promise<void> {
  const m = await fetchManifest();
  if (!m) return;
  if (m.version === APP_VERSION) return;        // 이미 최신
  if (!verifyManifest(m)) { ulog(`서명 불일치: ${m.version}`); return; } // 서명 틀리면 진행 안 함
  if (!inWindow()) return;                       // 시점이 아니면 다음에

  ulog(`교체 시작 ${APP_VERSION} → ${m.version}`);
  fs.mkdirSync(PATHS.updateDir, { recursive: true });
  const bundlePath = path.join(PATHS.updateDir, `staylocal-${m.version}.zip`);
  const res = await fetch(m.url, { signal: AbortSignal.timeout(120_000) });
  if (!res.ok) { ulog(`내려받기 실패 ${res.status}`); return; }
  const buf = Buffer.from(await res.arrayBuffer());
  if (sha256Hex(buf) !== m.sha256) { ulog("해시 불일치 — 중단"); return; } // 파일 변조·잘림
  fs.writeFileSync(bundlePath, buf);

  // 교체: 자료 백업 → 본체 정지 → 새 판 폴더 전환 → 시작 → 건강검사 → 실패면 되돌림.
  // 실제 폴더 전환·서비스 재시작은 윈도우에서. 라이브 전 확인: 아래 swapAndRestart 의 PowerShell.
  const prev = currentTarget();
  try {
    swapAndRestart(m.version, bundlePath);
    if (await healthy()) {
      ulog(`교체 성공 ${m.version}`);
    } else {
      ulog(`건강검사 실패 — 되돌림 ${prev}`);
      rollback(prev);
    }
  } catch (e) {
    ulog(`교체 예외 ${String(e)} — 되돌림 ${prev}`);
    rollback(prev);
  }
}

function currentTarget(): string {
  const link = path.join(PROGRAM_ROOT, "current");
  try { return fs.readlinkSync(link); } catch { return ""; }
}

// 새 판 폴더로 'current' 정션을 바꾸고 서비스를 재시작. 창은 뜨지 않는다.
function swapAndRestart(version: string, _bundlePath: string): void {
  if (process.platform !== "win32") { ulog("비윈도우 — 교체 생략(개발)"); return; }
  const target = path.join(PROGRAM_ROOT, `v-${version}`);
  // 묶음 풀기(실제 구현은 배포 묶음 형식에 맞춘다). 라이브 전 확인.
  const ps =
    `New-Item -ItemType Directory -Force -Path '${target}' | Out-Null;` +
    `$c='${path.join(PROGRAM_ROOT, "current")}';` +
    `if (Test-Path $c) { (Get-Item $c).Delete() };` +
    `cmd /c mklink /J "$c" "${target}" | Out-Null;` +
    `Restart-Service -Name StayLocal`;
  execFileSync("powershell.exe", ["-NoProfile", "-NonInteractive", "-WindowStyle", "Hidden", "-Command", ps], { windowsHide: true });
}

function rollback(prev: string): void {
  if (process.platform !== "win32" || !prev) return;
  const ps =
    `$c='${path.join(PROGRAM_ROOT, "current")}';` +
    `if (Test-Path $c) { (Get-Item $c).Delete() };` +
    `cmd /c mklink /J "$c" "${prev}" | Out-Null;` +
    `Restart-Service -Name StayLocal`;
  try { execFileSync("powershell.exe", ["-NoProfile", "-NonInteractive", "-WindowStyle", "Hidden", "-Command", ps], { windowsHide: true }); } catch { /* 무시 */ }
}

// 건강검사: 90초 안에 화면 서버 응답(간이). 자료 열기·올리기 1회는 본체가 시작 때 한다.
async function healthy(): Promise<boolean> {
  const deadline = Date.now() + HEALTH_TIMEOUT_MS;
  const port = process.env["STAYLOCAL_PORT"] ?? "7325";
  while (Date.now() < deadline) {
    try {
      const r = await fetch(`http://127.0.0.1:${port}/`, { signal: AbortSignal.timeout(5000) });
      if (r.ok || r.status === 404) return true; // 서버가 응답하면 통과(화면 또는 404)
    } catch { /* 아직 안 뜸 */ }
    await new Promise((r) => setTimeout(r, 3000));
  }
  return false;
}

function main(): void {
  ulog(`갱신기 시작 (현재 판 ${APP_VERSION})`);
  const loop = async () => {
    try { await checkOnce(); } catch (e) { ulog(`확인 예외 ${String(e)}`); }
    setTimeout(() => void loop(), CHECK_MS);
  };
  void loop();
  process.on("SIGTERM", () => process.exit(0));
}

main();
