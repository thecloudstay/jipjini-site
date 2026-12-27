// 사이트의 그리기·물량 코드(assets)는 브라우저용이라 window 에 붙는다. 다른 것보다 먼저 불러야 한다.
globalThis.window = globalThis.window ?? globalThis;
