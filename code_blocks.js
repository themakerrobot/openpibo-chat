// 블록 코딩(Blockly) 블록마다: 이름, 한국어 글, 툴팁, 고르는 값, 그 블록이 만드는 파이썬 코드를 뽑습니다.
// 기기 저장소(openpibo-os.pibo / .pibrain)의 ide/static/ 파일을 가짜 Blockly 위에서 그대로 돌려서 읽습니다.
//
//   node code_blocks.js <기기 저장소>/ide/static > blocks.json
//   echo '[{"type":"motion_set_motion_dropdown","fields":{"name":"wave1"}}]' | node code_blocks.js <폴더> --render
//
// 첫째는 code_docs.py가, 둘째(고른 블록과 값 → 파이썬 코드와 import)는 code_cls.py가 부릅니다.
// --render: 고르는 칸은 fields 값, 값 칸은 inputs 값(없으면 블록 상자의 기본값 그림자 블록)으로 기기 IDE의 코드 생성기를 그대로 돌림
"use strict";
const fs = require("fs");
const path = require("path");
const vm = require("vm");

const dir = process.argv[2];
if (!dir) { console.error("사용법: node code_blocks.js <ide/static 폴더>"); process.exit(2); }

const blocks = [];
const forBlock = {};
let defs = {};
const Python = {
  forBlock, ORDER_ATOMIC: 0, ORDER_NONE: 99, ORDER_FUNCTION_CALL: 2, ORDER_MEMBER: 1, ORDER_UNARY_SIGN: 4,
  ORDER_MULTIPLICATIVE: 5, ORDER_ADDITIVE: 6, ORDER_RELATIONAL: 11, ORDER_LOGICAL_NOT: 12, ORDER_LOGICAL_AND: 13,
  ORDER_LOGICAL_OR: 14, ORDER_CONDITIONAL: 15, ORDER_LAMBDA: 16, INDENT: "  ",
  get definitions_() { return defs; }, set definitions_(v) { defs = v; },
  valueToCode: (b, name) => (b.inputs_ && name in b.inputs_ ? b.inputs_[name] : `<${name}>`),
  statementToCode: (b, name) => `  <${name}>\n`,
  nameDB_: { getName: n => n }, variableDB_: { getName: n => n },
  quote_: s => JSON.stringify(String(s)),
  provideFunction_: (name) => name,
  injectId: (s) => s,
  addLoopTrap: (s) => s,
  prefixLines: (s, p) => s.split("\n").map(l => p + l).join("\n"),
};
const anything = new Proxy(function () {}, {
  get: (t, k) => k === Symbol.toPrimitive ? () => "" : anything,
  apply: () => anything, construct: () => anything,
});
const Blockly = new Proxy({
  Msg: {}, Python,
  defineBlocksWithJsonArray: arr => blocks.push(...arr),
  Blocks: {}, Extensions: { register: () => {}, registerMixin: () => {} },
  FieldDropdown: function () {}, Names: { NameType: { VARIABLE: "VARIABLE", PROCEDURE: "PROCEDURE" } },
}, { get: (t, k) => (k in t ? t[k] : anything) });

const ctx = vm.createContext({
  Blockly, console: { log() {}, warn() {}, error() {} }, window: anything, document: anything,
  navigator: anything, localStorage: anything, fetch: anything, setTimeout: () => 0, $: anything, jQuery: anything,
});
// 카테고리 이름: ko2en.js의 translations가 있으면 그 한국어 이름, 없으면 키 그대로 (device, motion …)
ctx.translations = new Proxy({}, { get: (t, k) => new Proxy({}, { get: () => String(k) }) });
for (const f of ["ko2en.js", "ko.js", "customblock.js", "customblock_callback.js", "customblock_toolbox.js"]) {
  const file = path.join(dir, f);
  if (!fs.existsSync(file)) {
    if (f === "ko2en.js") continue;
    console.error(file + " 없음"); process.exit(1);
  }
  try { vm.runInContext(fs.readFileSync(file, "utf8"), ctx, { filename: f }); }
  catch (e) { console.error(f + ": " + e.message); }
}

// 툴박스(학생 화면의 블록 상자)에 실제로 보이는 블록과 그 카테고리: 기기에 없는 블록은 정의만 남아 있음
const shown = {};
const shadows = {};   // 블록 → 값 칸 → 블록 상자에 놓인 기본값 블록 (예: cycle → math_number 1)
try {
  const tb = vm.runInContext("typeof toolbox === 'function' ? toolbox('ko') : null", ctx);
  (function walk(items, cat) {
    for (const it of items || []) {
      if (it.kind === "category") walk(it.contents, String(it.name || cat));
      else if (it.kind === "block" && it.type) { shown[it.type] = cat; if (it.inputs) shadows[it.type] = it.inputs; }
    }
  })(tb && tb.contents, "");
} catch (e) { console.error("toolbox: " + e.message); }

function msg(s) {   // '%{BKY_X}' → 한국어 글
  return String(s || "").replace(/%\{BKY_([A-Z0-9_]+)\}/g, (m, k) => Blockly.Msg[k] !== undefined ? Blockly.Msg[k] : m);
}
// 블록 글: %1, %2 … 를 칸 종류에 맞게 (아이콘은 빼고 이름이 있으면 (이름), 값 칸은 □)
function blockText(def) {
  const args = def.args0 || [];
  return msg(def.message0).replace(/%(\d+)/g, (m, n) => {
    const a = args[Number(n) - 1];
    if (!a) return "□";
    if (a.type === "field_image") return a.alt ? `(${a.alt})` : "";
    if (a.type === "input_dummy") return "";
    return "□";
  }).replace(/\s+/g, " ").trim();
}
function fakeBlock(def, chosen, inputs) {
  const options = Object.assign({}, chosen || {});
  for (const a of def.args0 || []) {       // 고르는 칸은 첫 실제 값 (코드가 값에 따라 갈리는 블록도 예가 나오게)
    if (a && Array.isArray(a.options) && !(a.name in options)) {
      const o = a.options.find(o => Array.isArray(o) && o[1] !== "");
      if (o) options[a.name] = o[1];
    }
  }
  return {
    type: def.type, id: "b", inputs_: inputs || null,
    getFieldValue: name => (name in options ? options[name] : `<${name}>`),
    getInputTargetBlock: () => null, getInput: () => null, getField: () => null,
    getChildren: () => [], getNextBlock: () => null, getSurroundParent: () => null,
    itemCount_: 2, elseifCount_: 0, elseCount_: 0,
  };
}

const byType = {};
for (const def of blocks) if (def && def.type) byType[def.type] = def;

// 값 칸에 넣을 코드: 학생이 말한 값이 있으면 그것, 없으면 블록 상자의 그림자 블록 (숫자·글·색은 직접, 나머지는 그 블록의 생성기)
function shadowCode(sh) {
  if (!sh || !sh.type) return null;
  const f = sh.fields || {};
  if (sh.type === "math_number") return String(f.NUM !== undefined ? f.NUM : 0);
  if (sh.type === "text") return JSON.stringify(String(f.TEXT !== undefined ? f.TEXT : "")).replace(/^"|"$/g, "'");
  if (sh.type === "colour_picker") return `'${f.COLOUR || "#ff0000"}'`;
  if (sh.type === "variables_get") return String((f.VAR && f.VAR.name) || f.VAR || "item");
  const def = byType[sh.type], fn = forBlock[sh.type];
  if (!def || typeof fn !== "function") return null;
  const r = fn.call(null, fakeBlock(def, f, inputsOf(sh.type, sh.inputs || {}, {})));
  return Array.isArray(r) ? r[0] : r;
}
function inputsOf(type, given, said) {
  const out = {};
  const def = byType[type] || {};
  for (const a of def.args0 || []) {
    if (!a || a.type !== "input_value") continue;
    if (said && a.name in said) {
      const v = said[a.name];
      out[a.name] = (a.check === "Number" && /^-?\d+(\.\d+)?$/.test(String(v))) ? String(v) : `'${String(v).replace(/'/g, "\\'")}'`;
      continue;
    }
    const sh = given[a.name] && (given[a.name].shadow || given[a.name].block);
    let c = null;
    try { c = shadowCode(sh); } catch (e) { c = null; }
    if (c !== null) out[a.name] = c;
  }
  return out;
}

if (process.argv[3] === "--render") {
  const reqs = JSON.parse(fs.readFileSync(0, "utf8") || "[]");
  const res = reqs.map(q => {
    const def = byType[q.type], fn = forBlock[q.type];
    if (!def || typeof fn !== "function") return { code: null, imports: [] };
    defs = {};
    try {
      const r = fn.call(null, fakeBlock(def, q.fields || {}, inputsOf(q.type, shadows[q.type] || {}, q.inputs || {})));
      return { code: Array.isArray(r) ? r[0] : r, imports: Object.values(defs) };
    } catch (e) { return { code: null, imports: [], error: e.message }; }
  });
  process.stdout.write(JSON.stringify(res));
  process.exit(0);
}

const out = [];
for (const def of blocks) {
  if (!def || !def.type || !(def.type in shown)) continue;
  const args = (def.args0 || []).filter(a => a && a.type !== "field_image" && a.type !== "input_dummy");
  const fields = args.map(a => {
    const f = { name: a.name, type: a.type };
    if (a.check) f.check = a.check;
    if (Array.isArray(a.options)) f.options = a.options.map(o => Array.isArray(o) ? [msg(o[0]), o[1]] : o);
    if (a.value !== undefined) f.value = a.value;
    return f;
  });
  let code = null, imports = [], byOption;
  const fn = forBlock[def.type];
  const gen = chosen => {
    defs = {};
    try { const r = fn.call(null, fakeBlock(def, chosen)); return [Array.isArray(r) ? r[0] : r, Object.values(defs)]; }
    catch (e) { return [null, []]; }
  };
  if (typeof fn === "function") {
    [code, imports] = gen();
    // 첫 고르는 칸의 값에 따라 코드가 달라지면 값마다 (예: 이미지 바꾸기 [만화 ▾] → 다른 함수)
    const dd = (def.args0 || []).find(a => a && Array.isArray(a.options));
    if (dd) {
      const seen = {};
      for (const o of dd.options.filter(o => Array.isArray(o) && o[1] !== "").slice(0, 8)) {
        const [c] = gen({[dd.name]: o[1]});
        if (c !== null) seen[msg(o[0])] = c;
      }
      if (new Set(Object.values(seen)).size > 1) byOption = {field: dd.name, codes: seen};
    }
  }
  out.push({
    type: def.type, category: shown[def.type], text: blockText(def),
    tooltip: msg(def.tooltip), fields, output: def.output !== undefined ? def.output : undefined,
    statement: !!(def.previousStatement || def.nextStatement), code, imports, byOption,
  });
}
process.stdout.write(JSON.stringify(out, null, 1));
