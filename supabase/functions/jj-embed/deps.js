// 물량 계산은 사이트와 같은 파일을 쓴다
import "../jj-plan/window.js";
import * as Q from "../../../assets/qty_calc.js";
export const Qty = globalThis.JJQty ?? Q.default;
