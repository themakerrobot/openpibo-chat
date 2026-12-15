// 블록 프로그램(코딩 도우미 2단계): 모델이 낸 블록 구조(짧은 JSON)를 기기 IDE와 같은 Blockly에 올려 파이썬을 만듭니다.
// 브라우저 없이 node에서 IDE 파일(release/space-themaker/blockly/, openpibo-os에서 복사)을 그대로 돌립니다.
//
//   node code_prog.js catalog pibo            # 블록 상자에 보이는 블록: 이름·갈래·고르는 칸(값)·넣는 칸(값/블록 묶음)
//   node code_prog.js run pibo < progs.jsonl  # 한 줄에 {"id", "program"} → 한 줄에 {"id", "ok", "python" | "error"}
//
// 블록 구조 (모델 출력): 블록 목록. 블록 하나는 {"b": 블록 이름, 칸 이름: 값, …}
//   - 고르는 칸: 보이는 이름(예: "오른팔[2]") 또는 코드 값
//   - 값 칸: 숫자·글은 그대로(블록 상자의 기본 숫자·글 블록에 넣음), 블록이면 {"b": …}
//   - 블록 묶음 칸(반복의 DO 등): 블록 목록
//   - 만약(controls_if): IF0, DO0, IF1, DO1 …, ELSE — 몇 개인지는 알아서 맞춤
//   - 빠진 값 칸은 블록 상자의 기본값. 프로그램 전체는 "클릭했을 때"(flag_event) 아래에 붙여서 만듦 (IDE처럼)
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

// 블록 상자에 놓인 모양(값 칸의 기본값 블록 포함)과 갈래
const SHOWN = {};
(function walk(items, cat) {
  for (const it of items || []) {
    if (it.kind === "category") walk(it.contents, String(it.name || cat));
    else if (it.kind === "block" && it.type && !SHOWN[it.type]) SHOWN[it.type] = {cat, spec: it};
  }
})(toolbox.contents, "");

// 변수 갈래는 블록 상자에서 그때그때 만들어져 목록에 안 잡힘: 변수 블록은 따로 허용
for (const t of ["variables_get", "variables_set", "math_change"]) if (!SHOWN[t]) SHOWN[t] = {cat: "변수", spec: {type: t}};

Blockly.Events.disable();
const ws = new Blockly.Workspace();

function info(type) {
  // 블록 하나를 만들어 칸을 읽음 (정의가 JSON이든 init 함수든 같게)
  const b = ws.newBlock(type);
  const fields = {}, inputs = {};
  for (const input of b.inputList) {
    for (const f of input.fieldRow) {
      if (!f.name) continue;
      if (typeof f.getOptions === "function") {
        try { fields[f.name] = f.getOptions(false).filter(o => typeof o[0] === "string" && o[1] !== "").map(o => [o[0], o[1]]); }
        catch (_) { fields[f.name] = []; }
      } else fields[f.name] = String(f.getValue());
    }
    if (input.type === Blockly.inputTypes.VALUE) inputs[input.name] = {kind: "value", check: (input.connection.getCheck() || [])[0] || null};
    else if (input.type === Blockly.inputTypes.STATEMENT) inputs[input.name] = {kind: "statement"};
  }
  const out = {type, cat: (SHOWN[type] || {}).cat || "", fields, inputs,
               output: !!b.outputConnection, statement: !!(b.previousConnection || b.nextConnection),
               mutator: !!(b.saveExtraState || b.mutationToDom)};
  b.dispose();
  return out;
}

const SHADOW_NUMBER = n => ({shadow: {type: "math_number", fields: {NUM: n}}});
const SHADOW_TEXT = t => ({shadow: {type: "text", fields: {TEXT: t}}});

// 블록 구조 하나 → Blockly 저장 형식 (틀리면 Error)
function toSerial(node, where) {
  if (!node || typeof node !== "object" || Array.isArray(node) || typeof node.b !== "string")
    throw new Error(`${where}: 블록이 아님`);
  const type = node.b;
  if (!SHOWN[type] || !Blockly.Blocks[type]) throw new Error(`${where}: 없는 블록 ${type}`);
  const meta = info(type);
  const spec = JSON.parse(JSON.stringify(SHOWN[type].spec));
  delete spec.kind;
  const out = {type, fields: Object.assign({}, spec.fields || {}), inputs: Object.assign({}, spec.inputs || {})};
  // 만약: IF·DO 번호와 ELSE로 모양을 정함
  if (type === "controls_if") {
    const n = Math.max(0, ...Object.keys(node).map(k => /^(IF|DO)(\d+)$/.exec(k)).filter(Boolean).map(m => Number(m[2])));
    out.extraState = {};
    if (n > 0) out.extraState.elseIfCount = n;
    if ("ELSE" in node) out.extraState.hasElse = true;
    for (let i = 0; i <= n; i++) { meta.inputs["IF" + i] = {kind: "value", check: "Boolean"}; meta.inputs["DO" + i] = {kind: "statement"}; }
    if ("ELSE" in node) meta.inputs.ELSE = {kind: "statement"};
  }
  for (const [k, v] of Object.entries(node)) {
    if (k === "b") continue;
    if (k in meta.fields) {
      const opts = meta.fields[k];
      if (k === "VAR") {          // 변수 칸: 이름을 글자로 (영어만, 파이썬 이름이 깔끔하게)
        if (!/^[A-Za-z_][A-Za-z0-9_]*$/.test(String(v))) throw new Error(`${where}.${k}: 변수 이름은 영어로 (${v})`);
        out.fields[k] = {name: String(v)};
      } else if (Array.isArray(opts)) {
        const want = String(v).split("(")[0].trim();
        const o = opts.find(([label, value]) => label === String(v) || label === want || value === String(v) || value === want);
        if (!o) throw new Error(`${where}.${k}: ${type}에 없는 값 ${v}`);
        out.fields[k] = o[1];
      } else out.fields[k] = v;
      continue;
    }
    const inp = meta.inputs[k];
    if (!inp) throw new Error(`${where}: ${type}에 없는 칸 ${k}`);
    if (inp.kind === "statement") {
      if (!Array.isArray(v)) throw new Error(`${where}.${k}: 블록 목록이어야 함`);
      if (v.length) out.inputs[k] = {block: chain(v, `${where}.${k}`)};
    } else if (v && typeof v === "object") {
      const sub = toSerial(v, `${where}.${k}`);
      out.inputs[k] = Object.assign({}, out.inputs[k] && out.inputs[k].shadow ? {shadow: out.inputs[k].shadow} : {}, {block: sub});
    } else if (inp.check === "String" || inp.check === "Colour") {
      out.inputs[k] = SHADOW_TEXT(String(v));       // 글자 칸에 숫자를 쓰면 글자로 (IDE는 숫자 블록을 글자 칸에 못 꽂음)
    } else if (typeof v === "number" || (inp.check === "Number" && /^-?\d+(\.\d+)?$/.test(String(v)))) {
      out.inputs[k] = SHADOW_NUMBER(Number(v));
    } else if (typeof v === "boolean") {
      out.inputs[k] = {block: {type: "logic_boolean", fields: {BOOL: v ? "TRUE" : "FALSE"}}};
    } else out.inputs[k] = SHADOW_TEXT(String(v));
  }
  if (!Object.keys(out.fields).length) delete out.fields;
  if (!Object.keys(out.inputs).length) delete out.inputs;
  return out;
}
function chain(list, where) {
  let head = null, tail = null;
  list.forEach((node, i) => {
    const s = toSerial(node, `${where}[${i}]`);
    if (!head) head = s; else tail.next = {block: s};
    tail = s;
  });
  return head;
}

function run(program) {
  ws.clear();
  if (!Array.isArray(program) || !program.length) throw new Error("빈 프로그램");
  const top = {type: "flag_event", next: {block: chain(program, "p")}};
  const root = Blockly.serialization.blocks.append(top, ws);
  // 연결이 안 된 블록(값 블록을 줄에 놓는 등)이 있으면 틀림
  for (const b of ws.getAllBlocks(false)) {
    if (b !== root && !b.getParent()) throw new Error(`이어지지 않은 블록 ${b.type}`);
  }
  Blockly.Python.init(ws);
  let code = Blockly.Python.workspaceToCode(ws);
  code = code.replace(/\n{3,}/g, "\n\n").trim();
  if (/\(\s*,|,\s*,|,\s*\)/.test(code)) throw new Error("빈 인자가 있는 코드");
  return code;
}

if (mode === "catalog") {
  const out = Object.keys(SHOWN).filter(t => Blockly.Blocks[t]).map(info);
  process.stdout.write(JSON.stringify(out));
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
