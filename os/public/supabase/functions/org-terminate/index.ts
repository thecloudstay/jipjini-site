// org-terminate — 해지. 설계 4.3
// 주인의 2단계(aal2) 토큰 + 숙소 이름 직접 입력 일치가 있어야 한다.
// 두 단계로 나눈다(설계 4.3 「내보내기 안내 → 이름 입력·재확인 → 삭제」):
//   1) prepare(=확인 없음): 지울 것 미리 보기 + 클라우드 비민감 요약 내보내기(CSV) + 안내. 아무것도 안 지운다.
//   2) confirm=true: 조직 연쇄 삭제 + 이 조직에만 속한 계정 삭제 + 파기 확인서(지운 것/못 지운 것).
// 내보내기 주소는 삭제 순간부터 app.ical_lookup 이 404 를 준다(빈 달력 금지).
import {
  admin, publicClient, cors, json, readJson, decodeJwtPayload,
} from "../_shared/common.ts";

// 손님 이름·전화·금액은 클라우드에 "열 자체가 없다". 그래서 아래 CSV 에도 없다(설계 2.4).
// 손님 정보가 든 예약 장부 CSV 는 숙소 컴퓨터에서 따로 내려받아야 한다(이 안내를 응답에 넣는다).
function toCsv(rows: Record<string, unknown>[], cols: string[]): string {
  const esc = (v: unknown) => {
    const s = v === null || v === undefined ? "" : String(v);
    return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
  };
  const head = cols.join(",");
  const body = rows.map((r) => cols.map((c) => esc(r[c])).join(",")).join("\n");
  return "\uFEFF" + head + "\n" + body + "\n"; // 엑셀 호환 BOM
}

Deno.serve(async (req: Request) => {
  const headers = cors(req);
  if (req.method === "OPTIONS") return new Response(null, { status: 204, headers });
  if (req.method !== "POST") return json(405, { ok: false, why: "method" }, headers);

  // ① 주인 토큰 확인: 관문이 공개키로 서명 검증을 끝냈지만, getUser 로 유효·만료를 한 번 더 본다.
  const authz = req.headers.get("authorization") ?? "";
  const jwt = authz.startsWith("Bearer ") ? authz.slice(7) : "";
  if (!jwt) return json(401, { ok: false, why: "no_token" }, headers);

  const { data: userData, error: userErr } = await publicClient().auth.getUser(jwt);
  if (userErr || !userData?.user) return json(401, { ok: false, why: "bad_token" }, headers);
  const uid = userData.user.id;

  // 앱 인증기 2단계 통과 토큰이어야 한다(설계 3.2·4.3 재확인)
  const claims = decodeJwtPayload(jwt);
  if ((claims?.aal as string) !== "aal2") return json(403, { ok: false, why: "need_aal2" }, headers);

  let body: Record<string, unknown>;
  try {
    body = await readJson(req);
  } catch {
    return json(413, { ok: false, why: "too_large" }, headers);
  }
  const siteId = String(body.site_id ?? "").trim();
  const confirmName = String(body.confirm_name ?? "").trim();
  const confirm = body.confirm === true;
  if (!siteId) return json(400, { ok: false, why: "missing_site" }, headers);

  const sb = admin();

  // ② 이 숙소의 조직과 주인 여부 확인(요청 값을 믿지 않고 서버가 묶는다)
  const { data: site, error: siteErr } = await sb
    .from("site").select("id, org_id, name").eq("id", siteId).maybeSingle();
  if (siteErr) { console.error("terminate site", siteErr.code); return json(500, { ok: false, why: "internal" }, headers); }
  if (!site) return json(404, { ok: false, why: "no_site" }, headers);

  const { data: member } = await sb
    .from("org_member").select("role").eq("org_id", site.org_id).eq("user_id", uid).maybeSingle();
  if (!member || member.role !== "owner") return json(403, { ok: false, why: "not_owner" }, headers);

  const orgId = site.org_id as string;

  // ③ prepare: 미리 보기 + 클라우드 비민감 요약 내보내기 + 안내. 아무것도 지우지 않는다.
  if (!confirm) {
    const { data: prep } = await sb.rpc("terminate_prepare", { p_org: orgId });

    // 비민감 요약 CSV(손님 열 없음). 숙소 컴퓨터의 "예약 장부(손님 포함)" CSV 는 따로 받아야 한다.
    const { data: units } = await sb.from("unit").select("id,name,sort_order,active").eq("org_id", orgId);
    const { data: bookings } = await sb.from("booking")
      .select("id,unit_id,block_unit_id,stay_type,checkin_at,checkout_at,block_from,block_to,status,source")
      .eq("org_id", orgId).is("deleted_at", null);

    return json(200, {
      ok: true,
      stage: "prepare",
      site_name: site.name,
      preview: prep ?? null,
      exports: {
        units_csv: toCsv((units ?? []) as Record<string, unknown>[],
          ["id", "name", "sort_order", "active"]),
        bookings_csv: toCsv((bookings ?? []) as Record<string, unknown>[],
          ["id", "unit_id", "block_unit_id", "stay_type", "checkin_at", "checkout_at",
            "block_from", "block_to", "status", "source"]),
      },
      notice: [
        "이 내보내기에는 손님 이름·전화·금액이 없습니다(클라우드에는 열 자체가 없습니다).",
        "손님 정보가 든 예약 장부는 숙소 컴퓨터의 ‘내보내기·백업’ 화면에서 먼저 내려받으세요.",
        "에어비앤비 쪽에 등록해 둔 ‘가져오기 주소’(우리 내보내기 주소)를 에어비앤비 달력 설정에서 지우세요. " +
        "해지 뒤 그 주소는 ‘없음(404)’으로 응답하며, 빈 달력을 주지 않습니다.",
        "확인하려면 숙소 이름을 그대로 입력하고 confirm=true 로 다시 호출하세요.",
      ],
    }, headers);
  }

  // ④ confirm: 숙소 이름 일치 재확인
  if (confirmName !== site.name) {
    return json(400, { ok: false, why: "name_mismatch" }, headers);
  }

  // ⑤ 연쇄 삭제(한 거래). 고아 계정 번호를 먼저 받아 둔다.
  const { data: commit, error: commitErr } = await sb.rpc("terminate_commit", {
    p_org: orgId, p_actor: uid,
  });
  if (commitErr || !commit) {
    console.error("terminate commit", commitErr?.code ?? "empty");
    return json(500, { ok: false, why: "internal" }, headers);
  }
  const res = commit as { ok: boolean; deleted: Record<string, number>; orphan_users: string[] };

  // ⑥ 이 조직에만 속했던 인증 사용자 삭제(주인·직원·기기)
  let removedUsers = 0;
  for (const u of res.orphan_users ?? []) {
    const { error } = await sb.auth.admin.deleteUser(u);
    if (!error) removedUsers += 1; else console.error("terminate delUser", error.status ?? "none");
  }

  const at = new Date().toISOString();
  // ⑦ 파기 확인서 — 「지운 것 / 우리가 지울 수 없는 것 / 귀하가 할 일」(설계 4.3 표). "복구 불가능" 이라 쓰지 않는다.
  return json(200, {
    ok: true,
    stage: "terminated",
    at,
    receipt: {
      지운_것: {
        클라우드: { ...res.deleted, 삭제한_계정: removedUsers, 일시: at },
        설명: "조직·숙소·예약 요약·청소·충돌·기기 상태·내보내기 주소·초대·짝짓기·동의/계정 기록을 지웠습니다.",
        내보내기_주소: "이 순간부터 ‘없음(404)’으로 응답합니다(빈 달력을 주지 않습니다).",
      },
      우리가_지울_수_없는_것: [
        "① 귀하가 내려받은 CSV·전체 자료 묶음",
        "② 외장 저장장치에 복사한 백업",
        "③ 종이에 적은 복구 문구(이것과 ②가 함께 있으면 손님 정보를 되살릴 수 있습니다)",
        "④ 클라우드 사업자가 자체적으로 일정 기간 보존하는 사본·기록",
        "⑤ 저장장치 특성상 지운 파일의 흔적",
        "⑥ 이 컴퓨터의 자료 파일·로컬 백업 폴더(숙소 컴퓨터에서 따로 지웁니다)",
      ],
      귀하가_할_일: [
        "①②③을 직접 파기하세요.",
        "숙소 컴퓨터의 해지 절차로 자료 파일·백업 폴더를 지우고 암호 열쇠를 폐기하세요.",
        "에어비앤비 달력 설정에서 우리 내보내기 주소를 지우세요.",
      ],
    },
  }, headers);
});
