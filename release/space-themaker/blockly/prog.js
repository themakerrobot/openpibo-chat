// 블록 구조(코딩 도우미 블록 프로그램, 모델 출력) → Blockly 저장 형식 → 파이썬. 체험 페이지(blocks.html)와
// 학습 PC의 데이터 검사·채점(code_prog.js, node)이 같이 씀 (둘의 결과가 똑같게).
//
//   const P = makeProg(Blockly, toolbox("ko"));   // 기기 IDE 파일을 불러온 뒤
//   P.append(program, workspace)                  // "클릭했을 때" 아래에 블록 목록을 붙임 (틀리면 Error)
//   P.python(workspace)                           // IDE 생성기로 파이썬
//   P.catalog()                                   // 블록 상자의 블록: 이름·갈래·고르는 칸(값)·넣는 칸
//
// 블록 구조: 블록 목록. 블록 하나는 {"b": 블록 이름, 칸 이름: 값, …}
//   - 고르는 칸: 보이는 이름(예: "오른팔[2]") 또는 코드 값. 변수 칸(VAR): 영어 이름
//   - 값 칸: 숫자·글은 그대로(블록 상자의 기본 숫자·글 블록에 넣음, 글자 칸의 숫자는 글자로), 블록이면 {"b": …}
//   - 블록 묶음 칸(반복의 DO 등): 블록 목록
//   - 만약(controls_if): IF0, DO0, IF1, DO1 …, ELSE — 몇 개인지는 알아서 맞춤
//   - 빠진 값 칸은 블록 상자의 기본값
(function (root) {
  "use strict";
  function makeProg(Blockly, toolbox) {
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

    const scratch = new Blockly.Workspace();   // 칸을 읽기 위한 빈 작업 공간 (보이지 않음)
    const cache = {};
    function info(type) {
      if (cache[type]) return JSON.parse(JSON.stringify(cache[type]));
      const ev = Blockly.Events.isEnabled();
      if (ev) Blockly.Events.disable();
      const b = scratch.newBlock(type);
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
                   output: !!b.outputConnection, statement: !!(b.previousConnection || b.nextConnection)};
      b.dispose();
      if (ev) Blockly.Events.enable();
      cache[type] = out;
      return JSON.parse(JSON.stringify(out));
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
      if (type === "controls_if") {             // 만약: IF·DO 번호와 ELSE로 모양을 정함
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

    // "클릭했을 때"(flag_event) 아래에 붙임 (IDE처럼). 연결이 안 된 블록(값 블록을 줄에 놓는 등)이 있으면 틀림
    function append(program, ws) {
      if (!Array.isArray(program) || !program.length) throw new Error("빈 프로그램");
      const root = Blockly.serialization.blocks.append({type: "flag_event", next: {block: chain(program, "p")}}, ws);
      for (const b of ws.getAllBlocks(false)) {
        if (b !== root && !b.getParent()) throw new Error(`이어지지 않은 블록 ${b.type}`);
      }
      return root;
    }
    function python(ws) {
      Blockly.Python.init(ws);
      const code = Blockly.Python.workspaceToCode(ws).replace(/\n{3,}/g, "\n\n").trim();
      if (/\(\s*,|,\s*,|,\s*\)/.test(code)) throw new Error("빈 인자가 있는 코드");
      return code;
    }
    function catalog() {
      return Object.keys(SHOWN).filter(t => Blockly.Blocks[t]).map(info);
    }
    return {append, python, catalog, info, SHOWN};
  }
  if (typeof module !== "undefined" && module.exports) module.exports = makeProg;
  else root.makeProg = makeProg;
})(this);
