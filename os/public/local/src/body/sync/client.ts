// 클라우드 동기화 클라이언트 — 기기 계정으로 sync 스키마 함수를 부른다.
// 접점은 다섯이다(설계 2.5): push, pull_control, begin_resync, finish_resync, verify.
// 2판에서 구현만 갈아 끼울 수 있게 접점을 좁게 둔다.
//
// ★ 라이브 금지 안전장치: SUPABASE_URL·발행키·기기 토큰이 없으면 어떤 네트워크 호출도 하지 않는다.
//   대표가 계정을 줄 때까지 본체는 전부 로컬로 돌고, 올릴 것은 대기열에 쌓인다(설계대로).
import type { DB } from "../db/db";
import { getSetting, setSetting, KEYS } from "./state";
import type { WireRow, StatusNumbers } from "./wire";

export interface PushResult {
  ok: boolean;
  why?: string;
  epoch?: number;
  site_state?: string;
  member_version?: number;
  counts?: { applied: number; stale: number; rejected: number };
  results?: Array<{ seq: number; r: "stale" | "rejected"; why?: string }>;
}

export interface PullControlResult {
  ok: boolean;
  why?: string;
  site_state?: string;
  epoch?: number;
  member_version?: number;
  members?: Array<{ user_id: string; login_id: string; role: "owner" | "staff" }>;
}

export interface VerifyUnit { unit_id: string; nights: number; digest: string }
export interface VerifyResult { ok: boolean; why?: string; units?: Array<{ unit_id: string; server_nights: number; device_nights: number }> }

export class SyncClient {
  private accessToken: string | null = null;
  private accessExp = 0;

  constructor(private db: DB) {}

  // 라이브 연결에 필요한 값이 다 있는지. 없으면 네트워크를 쓰지 않는다.
  isConfigured(): boolean {
    return Boolean(
      getSetting(this.db, KEYS.supabaseUrl) &&
      getSetting(this.db, KEYS.publishableKey) &&
      getSetting(this.db, KEYS.deviceToken),
    );
  }

  private url(): string { return (getSetting(this.db, KEYS.supabaseUrl) ?? "").replace(/\/+$/, ""); }
  private apikey(): string { return getSetting(this.db, KEYS.publishableKey) ?? ""; }

  // 기기 갱신 토큰으로 접근 토큰을 받는다(만료 1분 전이면 다시). 토큰은 윈도우 자료 보호로 감싸 저장돼 있다.
  private async ensureToken(): Promise<string> {
    if (this.accessToken && Date.now() < this.accessExp - 60_000) return this.accessToken;
    const refresh = unwrapToken(getSetting(this.db, KEYS.deviceToken));
    const res = await fetch(`${this.url()}/auth/v1/token?grant_type=refresh_token`, {
      method: "POST",
      headers: { "Content-Type": "application/json", apikey: this.apikey() },
      body: JSON.stringify({ refresh_token: refresh }),
      signal: AbortSignal.timeout(15_000),
    });
    if (!res.ok) throw new Error(`token_refresh_${res.status}`);
    const j = (await res.json()) as { access_token: string; refresh_token: string; expires_in: number };
    this.accessToken = j.access_token;
    this.accessExp = Date.now() + j.expires_in * 1000;
    if (j.refresh_token) setSetting(this.db, KEYS.deviceToken, wrapToken(j.refresh_token));
    return this.accessToken;
  }

  // sync 스키마의 함수를 PostgREST RPC 로 부른다. 스키마 노출은 Content/Accept-Profile 로 고른다.
  private async rpc<T>(fn: string, args: Record<string, unknown>): Promise<T> {
    const token = await this.ensureToken();
    const res = await fetch(`${this.url()}/rest/v1/rpc/${fn}`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        apikey: this.apikey(),
        Authorization: `Bearer ${token}`,
        "Content-Profile": "sync",
        "Accept-Profile": "sync",
      },
      body: JSON.stringify(args),
      signal: AbortSignal.timeout(20_000),
    });
    if (!res.ok) throw new Error(`rpc_${fn}_${res.status}`);
    return (await res.json()) as T;
  }

  async push(epoch: number, status: StatusNumbers, rows: WireRow[]): Promise<PushResult> {
    return this.rpc<PushResult>("push", { p_epoch: epoch, p_status: status, p_rows: rows });
  }
  async pullControl(): Promise<PullControlResult> {
    return this.rpc<PullControlResult>("pull_control", {});
  }
  async beginResync(): Promise<{ ok: boolean; epoch?: number; why?: string }> {
    return this.rpc("begin_resync", {});
  }
  async finishResync(): Promise<{ ok: boolean; epoch?: number; retired?: number; why?: string }> {
    return this.rpc("finish_resync", {});
  }
  async verify(units: VerifyUnit[]): Promise<VerifyResult> {
    return this.rpc<VerifyResult>("verify", { p_units: units });
  }
}

// 기기 갱신 토큰 감싸기/풀기 — 윈도우에서는 DPAPI 로 감싸야 한다(crypto.ts 와 같은 방식).
// 1판 정적 점검 단계에서는 감싼 값 모양만 둔다. 라이브 전 확인: pair-device 응답의 refresh_token 을 DPAPI 로 감싸 저장.
function wrapToken(raw: string): string { return raw; }
function unwrapToken(stored: string | null): string { return stored ?? ""; }
