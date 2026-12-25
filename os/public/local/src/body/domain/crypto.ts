// 손님 열 암호화(AES-256-GCM)와 오프라인 로그인 확인값.
// 열쇠는 이 컴퓨터에 묶인다 — 윈도우에서는 자료 보호 기능(DPAPI)으로 감싼다(설계 2.2, 6.4).
// 다른 컴퓨터에서 풀려면 처음 설정 때 적은 복구 문구(24단어)가 있어야 한다.
import * as crypto from "node:crypto";
import * as fs from "node:fs";
import * as path from "node:path";
import { execFileSync } from "node:child_process";
import { PATHS } from "../config";

// ───────── 손님 열 암호 열쇠 ─────────
// keyFile 에는 "감싼" 열쇠가 들어간다(윈도우: DPAPI, 그 밖: 평문 32바이트 + 접근권한 제한).
let cachedKey: Buffer | null = null;

export function loadOrCreateKey(): Buffer {
  if (cachedKey) return cachedKey;
  fs.mkdirSync(path.dirname(PATHS.keyFile), { recursive: true });
  if (fs.existsSync(PATHS.keyFile)) {
    const wrapped = fs.readFileSync(PATHS.keyFile);
    cachedKey = unwrapKey(wrapped);
    return cachedKey;
  }
  const key = crypto.randomBytes(32);
  fs.writeFileSync(PATHS.keyFile, wrapKey(key), { mode: 0o600 });
  cachedKey = key;
  return key;
}

// 윈도우면 DPAPI(CurrentUser 범위는 서비스 계정에 묶임). 그 밖이면 평문 저장(시험·개발).
// 라이브 전 확인: 윈도우 서비스 계정에서 DPAPI 감싸기/풀기가 실제로 되는지 확인한다.
function wrapKey(key: Buffer): Buffer {
  if (process.platform === "win32") {
    try {
      return dpapi("protect", key);
    } catch {
      // DPAPI 가 안 되면(세션 문제 등) 감싸지 않고 둘 수 없다 — 오류를 올린다.
      throw new Error("DPAPI_PROTECT_FAILED");
    }
  }
  return key;
}

function unwrapKey(wrapped: Buffer): Buffer {
  if (process.platform === "win32") {
    return dpapi("unprotect", wrapped);
  }
  return wrapped;
}

// 파워셸 System.Security.Cryptography.ProtectedData 로 감싸기/풀기. 창은 뜨지 않는다(-WindowStyle Hidden).
function dpapi(mode: "protect" | "unprotect", data: Buffer): Buffer {
  const b64 = data.toString("base64");
  const verb = mode === "protect" ? "Protect" : "Unprotect";
  const script =
    `$b=[Convert]::FromBase64String('${b64}');` +
    `Add-Type -AssemblyName System.Security;` +
    `$o=[Security.Cryptography.ProtectedData]::${verb}($b,$null,'CurrentUser');` +
    `[Console]::Out.Write([Convert]::ToBase64String($o))`;
  const out = execFileSync(
    "powershell.exe",
    ["-NoProfile", "-NonInteractive", "-WindowStyle", "Hidden", "-Command", script],
    { windowsHide: true, maxBuffer: 1024 * 1024 },
  );
  return Buffer.from(out.toString("utf8"), "base64");
}

// ───────── 열 암호화(AES-256-GCM) ─────────
// 저장 모양: [12바이트 nonce][16바이트 태그][암호문]. null/빈 값은 null 로 둔다.
export function encField(plain: string | null | undefined): Buffer | null {
  if (plain === null || plain === undefined || plain === "") return null;
  const key = loadOrCreateKey();
  const iv = crypto.randomBytes(12);
  const cipher = crypto.createCipheriv("aes-256-gcm", key, iv);
  const enc = Buffer.concat([cipher.update(plain, "utf8"), cipher.final()]);
  const tag = cipher.getAuthTag();
  return Buffer.concat([iv, tag, enc]);
}

export function decField(blob: Buffer | null | undefined): string | null {
  if (!blob || blob.length < 28) return null;
  const key = loadOrCreateKey();
  const iv = blob.subarray(0, 12);
  const tag = blob.subarray(12, 28);
  const enc = blob.subarray(28);
  const decipher = crypto.createDecipheriv("aes-256-gcm", key, iv);
  decipher.setAuthTag(tag);
  return Buffer.concat([decipher.update(enc), decipher.final()]).toString("utf8");
}

// ───────── 오프라인 로그인 확인값 ─────────
// 설계는 argon2id 를 권한다. 1판 본체는 네이티브 의존을 피하려 내장 scrypt(N=2^15)를 쓴다.
// 라이브 전 확인/2판: argon2id 로 바꿔 끼울 수 있게 접점만 둔다(verifyOffline 가 형식 태그로 구분).
const SCRYPT = { N: 1 << 15, r: 8, p: 1, keylen: 32 };

export function hashOffline(password: string): string {
  const salt = crypto.randomBytes(16);
  const dk = crypto.scryptSync(password, salt, SCRYPT.keylen, { N: SCRYPT.N, r: SCRYPT.r, p: SCRYPT.p, maxmem: 256 * 1024 * 1024 });
  return `scrypt$${SCRYPT.N}$${SCRYPT.r}$${SCRYPT.p}$${salt.toString("base64")}$${dk.toString("base64")}`;
}

export function verifyOffline(password: string, stored: string): boolean {
  const parts = stored.split("$");
  if (parts[0] !== "scrypt" || parts.length !== 6) return false;
  const N = Number(parts[1]), r = Number(parts[2]), p = Number(parts[3]);
  const salt = Buffer.from(parts[4] ?? "", "base64");
  const expected = Buffer.from(parts[5] ?? "", "base64");
  const dk = crypto.scryptSync(password, salt, expected.length, { N, r, p, maxmem: 256 * 1024 * 1024 });
  return dk.length === expected.length && crypto.timingSafeEqual(dk, expected);
}

// ───────── 복구 문구(24단어) ─────────
// 256비트 무작위를 영단어 24개로 바꾼다(간단한 단어표). 종이에 적어 둔다.
export function makeRecoveryPhrase(): string {
  const words: string[] = [];
  for (let i = 0; i < 24; i++) {
    const n = crypto.randomInt(0, WORDLIST.length);
    words.push(WORDLIST[n] as string);
  }
  return words.join(" ");
}

// 작은 단어표(2판에서 BIP-39 전체로 교체). 1판은 길이·형식 자리만.
const WORDLIST = [
  "apple", "amber", "anchor", "arbor", "basil", "beacon", "birch", "bloom",
  "cedar", "cobalt", "coral", "cove", "dawn", "delta", "ember", "fern",
  "flint", "garnet", "grove", "harbor", "hazel", "indigo", "ivory", "jade",
  "kelp", "lagoon", "linen", "maple", "meadow", "nectar", "oak", "onyx",
];
