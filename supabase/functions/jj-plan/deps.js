// 사이트와 같은 파일을 그대로 쓴다(두 벌 두지 않는다). 연결 도구로 올릴 때는 이 넷을 files 에 같이 넣고 길만 바꾼다.
import "./window.js";
import "../../../assets/watermark.js";
import "../../../assets/plan_shape.js";
import "../../../assets/plan_style.js";
import * as Q from "../../../assets/qty_calc.js";
export const Shape = globalThis.JJPlanShape, Style = globalThis.JJPlanStyle, Qty = globalThis.JJQty ?? Q.default;
