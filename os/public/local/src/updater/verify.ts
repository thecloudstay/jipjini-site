// 판 정보 검증 — 서명(Ed25519)과 파일 해시(sha256). 기존 키오스크 자가 갱신 방식을 넓힌 것(설계 6.3).
// 서명은 "우리 열쇠"로 하는 것이라 비용이 없다(코드 서명 인증서와 다르다).
import * as crypto from "node:crypto";

export interface VersionManifest {
  version: string;       // 예: "2026.12.25.1"
  sha256: string;        // 내려받을 묶음 파일의 해시
  url: string;           // 묶음 파일 주소(https)
  note?: string;
  sig: string;           // 위 네 값(sig 제외)의 정규화 JSON 에 대한 Ed25519 서명(base64)
}

// 공개 발행키(Ed25519, SPKI PEM). 배포 때 실제 값으로 바꾼다. 라이브 전 확인.
export const UPDATE_PUBLIC_KEY_PEM =
  "-----BEGIN PUBLIC KEY-----\n<배포 전 Ed25519 공개키로 교체>\n-----END PUBLIC KEY-----\n";

// 서명 대상 문자열(sig 를 뺀 나머지를 키 정렬로 직렬화 — 서명하는 쪽도 같은 방식이어야).
export function signingBytes(m: Omit<VersionManifest, "sig">): Buffer {
  const ordered = { note: m.note ?? "", sha256: m.sha256, url: m.url, version: m.version };
  return Buffer.from(JSON.stringify(ordered), "utf8");
}

export function verifyManifest(m: VersionManifest, publicKeyPem: string = UPDATE_PUBLIC_KEY_PEM): boolean {
  try {
    const key = crypto.createPublicKey(publicKeyPem);
    const data = signingBytes(m);
    return crypto.verify(null, data, key, Buffer.from(m.sig, "base64")); // Ed25519 는 알고리즘 인자 null
  } catch {
    return false;
  }
}

export function sha256Hex(buf: Buffer): string {
  return crypto.createHash("sha256").update(buf).digest("hex");
}
