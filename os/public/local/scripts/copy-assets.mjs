// 빌드 뒤 비-타입스크립트 자원을 dist 로 복사한다(schema.sql, 화면 ui/).
// tsc 는 .ts 만 다루므로, 런타임이 __dirname 으로 읽는 schema.sql·ui 를 같은 자리에 둔다.
import { cpSync, mkdirSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const root = join(here, "..");

mkdirSync(join(root, "dist/body/db"), { recursive: true });
cpSync(join(root, "src/body/db/schema.sql"), join(root, "dist/body/db/schema.sql"));
cpSync(join(root, "src/body/ui"), join(root, "dist/body/ui"), { recursive: true });
console.log("자원 복사 완료: schema.sql, ui/");
