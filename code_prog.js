// 블록 프로그램(코딩 도우미 2단계): 모델이 낸 블록 구조(짧은 JSON)를 기기 IDE와 같은 Blockly에 올려 파이썬을 만듭니다.
// 브라우저 없이 node에서 IDE 파일(release/space-themaker/blockly/, openpibo-os에서 복사)을 그대로 돌립니다.
//
//   node code_prog.js catalog pibo            # 블록 상자에 보이는 블록: 이름·갈래·고르는 칸(값)·넣는 칸(값/블록 묶음)
//   node code_prog.js run pibo < progs.jsonl  # 한 줄에 {"id", "program"} → 한 줄에 {"id", "ok", "python" | "error"}
//
// 블록 구조(모델 출력)의 모양과 변환은 release/space-themaker/blockly/prog.js (체험 페이지와 같은 코드)
"use strict";
const fs = require("fs");
const path = require("path");
const vm = require("vm");

const DIR = path.join(__dirname, "release", "space-themaker", "blockly");
const [mode, devArg] = process.argv.slice(2);
const DEVICE = devArg === "pibrain" ? "pibrain" : "pibo";

// ---- IDE 파일을 브라우저 없이: Blockly는 이벤트용 XML 요소를 만들기만 하고 읽지 않으므로 아무 일도 안 하는 가짜 요소로
function el(tag) {
  const o = {tagName: tag || "", nodeName: tag || "", childNodes: [], attributes: {}, hasChildNodes() { return o.childNodes.length > 0; }, hasAttributes() { return Object.keys(o.attributes).length > 0; },
             setAttribute(k, v) { o.attributes[k] = String(v); }, getAttribute(k) { return o.attributes[k] ?? null; },
             appendChild(c) { o.childNodes.push(c); return c; }, insertBefore(c) { o.childNodes.push(c); return c; },
             removeChild() {}, cloneNode() { return el(); }, hasAttribute(k) { return k in o.attributes; }};
  return o;
}
const store = {};
const ctx = {console: {log() {}, warn() {}, error() {}}, setTimeout: () => 0, clearTimeout() {}, setInterval: () => 0, clearInterval() {},
             localStorage: {getItem: k => store[k] ?? null, setItem: (k, v) => { store[k] = String(v); }},
             navigator: {language: "ko-KR"},
             document: {createElementNS: () => el(), createElement: () => el(), createTextNode: t => ({nodeValue: t, textContent: t})},
             // controls_if 모양(<mutation elseif="1" else="1">)만 읽으면 되므로 속성만 뽑는 가짜 XML 읽기
             DOMParser: function () {
               this.parseFromString = str => {
                 const m = /<(\w+)([^>]*)>/.exec(String(str)) || [null, "xml", ""];
                 const root = el(m[1]);
                 for (const a of m[2].matchAll(/(\w+)="([^"]*)"/g)) root.setAttribute(a[1], a[2]);
                 return {documentElement: root, getElementsByTagName: () => []};
               };
             },
             XMLSerializer: function () { this.serializeToString = () => ""; }};
ctx.window = ctx;
vm.createContext(ctx);
for (const f of ["ko2en.js", "blockly_compressed.js", "blocks_compressed.js", "python_compressed.js", "ko.js",
                 `${DEVICE}/customblock.js`, `${DEVICE}/customblock_callback.js`, `${DEVICE}/customblock_toolbox.js`]) {
  vm.runInContext(fs.readFileSync(path.join(DIR, f), "utf8"), ctx, {filename: f});
}
const Blockly = vm.runInContext("Blockly", ctx);
const toolbox = vm.runInContext("toolbox('ko')", ctx);

// 블록 구조 → Blockly → 파이썬은 체험 페이지와 같은 코드로 (release/space-themaker/blockly/prog.js)
Blockly.Events.disable();
const P = require(path.join(DIR, "prog.js"))(Blockly, toolbox);
const ws = new Blockly.Workspace();
function run(program) {
  ws.clear();
  P.append(program, ws);
  return P.python(ws);
}

if (mode === "catalog") {
  process.stdout.write(JSON.stringify(P.catalog()));
} else if (mode === "run") {
  const lines = fs.readFileSync(0, "utf8").split("\n").filter(Boolean);
  const res = [];
  for (const line of lines) {
    let r;
    try {
      const {id, program} = JSON.parse(line);
      try { r = {id, ok: true, python: run(program)}; }
      catch (e) { r = {id, ok: false, error: String(e && e.message || e)}; }
    } catch (e) { r = {id: null, ok: false, error: "JSON: " + e.message}; }
    res.push(JSON.stringify(r));
  }
  process.stdout.write(res.join("\n") + "\n");
} else {
  console.error("사용법: node code_prog.js catalog|run pibo|pibrain");
  process.exit(2);
}
