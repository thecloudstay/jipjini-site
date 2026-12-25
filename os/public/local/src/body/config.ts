// 경로·상수 한 곳. 설계 6.1 의 폴더 구조를 그대로 쓴다.
// 운영은 윈도우라 C:\ProgramData\StayLocal\... 지만, 시험·다른 운영체제에서는 STAYLOCAL_DATA 로 바꿀 수 있다.
import * as path from "node:path";
import * as os from "node:os";

// 자료·기록·백업·갱신 뿌리. 윈도우 기본값은 ProgramData.
export function dataRoot(): string {
  if (process.env["STAYLOCAL_DATA"]) return process.env["STAYLOCAL_DATA"] as string;
  if (process.platform === "win32") {
    const pd = process.env["ProgramData"] ?? "C:\\ProgramData";
    return path.join(pd, "StayLocal");
  }
  // 시험·개발용(리눅스/맥): 홈 밑
  return path.join(os.homedir(), ".staylocal");
}

export const PATHS = {
  get root() { return dataRoot(); },
  get dbFile() { return path.join(dataRoot(), "data", "stay.db"); },
  get logsDir() { return path.join(dataRoot(), "logs"); },
  get backupDir() { return path.join(dataRoot(), "backup"); },
  get updateDir() { return path.join(dataRoot(), "update"); },
  get keyFile() { return path.join(dataRoot(), "data", "guest.key"); }, // 손님 열 암호 열쇠(윈도우 자료 보호로 감쌈)
};

// 화면(정적 파일)은 프로그램 폴더에 함께 깔린다. 개발 때는 소스 옆.
export function uiDir(): string {
  return process.env["STAYLOCAL_UI"] ?? path.join(__dirname, "ui");
}

// ── 로컬 화면 서버 ──
export const HTTP = {
  host: "127.0.0.1",            // 설계 3.6: 127.0.0.1 만 듣는다. 같은 망 접속은 1판에서 뺐다
  port: Number(process.env["STAYLOCAL_PORT"] ?? 7325),
  sessionHours: 12,             // 설계 3.6
  offlineLoginFailMax: 5,       // 계정별 5회 실패 시 15분 대기
  offlineLockMinutes: 15,
  offlineLoginDays: 30,         // 최근 30일 안에 온라인 로그인한 계정만 오프라인 로그인
};

// ── 동기화(클라우드 계약 4절) ──
export const SYNC = {
  batchMaxRows: 200,            // 한 묶음 최대 행(서버 _cap_batch 과 같게)
  batchMaxBytes: 262144,        // 256KB(서버 _cap_body 과 같게)
  gatherMs: 5000,               // 5초 모음
  heartbeatMs: 10 * 60 * 1000,  // 생존 신호 10분(빈 묶음)
  retryStartMs: 5000,           // 재시도 5초 →
  retryMaxMs: 10 * 60 * 1000,   // 최대 10분
};

// ── 에어비앤비 가져오기(설계 5.2) ──
export const ICAL = {
  allowedHosts: ["airbnb.com", "airbnb.co.kr"], // 그 하위 포함
  maxUrlLen: 2000,
  timeoutMs: 10000,
  maxBytes: 1024 * 1024,        // 1MB
  maxEvents: 2000,
  pollMinMs: 15 * 60 * 1000,    // 최소 15분
  pollDefaultMs: 30 * 60 * 1000,
  failBackoffMaxMs: 6 * 60 * 60 * 1000, // 최대 6시간
  failHardCount: 6,             // 연속 6회 실패 시 '오류'
  feedsPerUnit: 3,
  feedsPerSite: 30,
  verifyHorizonDays: 365,       // 새벽 대조·내보내기 범위(오늘~365일)
};

// ── 백업(설계 6.4) ──
export const BACKUP = {
  keepDays: 14,                 // 14일치
};

// 서비스가 쓰는 판 번호(자가 점검·상태 숫자에 싣는다). 갱신기가 올린다.
export const APP_VERSION = "1.0.0";
