const MEDIA = [["play_pause", "재생/정지"], ["next", "다음 곡"], ["prev", "이전 곡"], ["mute", "음소거"], ["vol_up", "볼륨 올림"], ["vol_down", "볼륨 내림"], ["lock", "화면 잠금"]];
const DEVICE_OPS = [["profile_next", "다음 프로필"], ["profile_prev", "이전 프로필"], ["profile_set", "프로필 지정"], ["brightness_up", "밝게"], ["brightness_down", "어둡게"]];
const STEP = { key: "step", label: "한 칸에 바뀌는 양 (%)", kind: "number", placeholder: "2" };

const ACTIONS = [
  { type: "launch", name: "프로그램 실행", glyph: "▶", fields: [{ key: "path", label: "프로그램 경로", kind: "file", wide: true }] },
  { type: "open", name: "열기", glyph: "↗", fields: [{ key: "target", label: "웹 주소, 폴더, 파일", kind: "text", wide: true }] },
  { type: "hotkey", name: "단축키", glyph: "⌘", fields: [{ key: "keys", label: "키 조합", kind: "hotkey" }] },
  { type: "text", name: "텍스트 입력", glyph: "T", fields: [{ key: "text", label: "문장", kind: "text", wide: true }] },
  { type: "macro", name: "매크로", glyph: "≡", fields: [{ key: "steps", label: "한 줄에 하나씩: keys ctrl+c / text 문장 / delay 200", kind: "macro", wide: true }] },
  { type: "media", name: "미디어·시스템", glyph: "♪", fields: [{ key: "key", label: "기능", kind: "choice", choices: MEDIA }] },
  { type: "command", name: "명령 실행", glyph: "$", fields: [{ key: "command", label: "명령", kind: "text", wide: true }] },
  { type: "device", name: "기기 제어", glyph: "◧", fields: [{ key: "op", label: "기능", kind: "choice", choices: DEVICE_OPS }, { key: "value", label: "프로필 번호 (0부터)", kind: "number", when: (a) => a.op === "profile_set" }] },
];

const KNOBS = [
  { preset: "none", name: "없음", glyph: "–", fields: [] },
  { preset: "system_volume", name: "시스템 볼륨", glyph: "♪", fields: [STEP], valued: true },
  { preset: "mic_volume", name: "마이크", glyph: "●", fields: [STEP], valued: true },
  { preset: "app_volume", name: "앱별 볼륨", glyph: "◔", fields: [{ key: "process", label: "프로세스 이름 (예: chrome.exe)", kind: "text" }, STEP], valued: true },
  { preset: "scroll", name: "스크롤", glyph: "↕", fields: [] },
  { preset: "zoom", name: "확대·축소", glyph: "±", fields: [] },
  { preset: "media", name: "미디어 탐색", glyph: "»", fields: [] },
  { preset: "profile", name: "프로필 넘기기", glyph: "⇄", fields: [] },
  { preset: "custom", name: "직접 지정", glyph: "✎", fields: [{ key: "cw", label: "오른쪽 돌림 단축키", kind: "hotkeyAction" }, { key: "ccw", label: "왼쪽 돌림 단축키", kind: "hotkeyAction" }, { key: "press", label: "누름 단축키", kind: "hotkeyAction" }] },
];

const emptyKey = () => ({ icon: null, label: null, action: null });
const newProfile = (name) => ({ name, keys: Array.from({ length: 8 }, emptyKey), knobs: [{ preset: "system_volume" }, { preset: "none" }] });

const mock = {
  data: (() => {
    const first = newProfile("기본");
    first.keys[0] = { icon: null, label: "크롬", action: { type: "launch", path: "C:/Program Files/Google/Chrome/Application/chrome.exe" } };
    first.keys[1] = { icon: null, label: "저장", action: { type: "hotkey", keys: "ctrl+s" } };
    first.keys[2] = { icon: null, label: "재생\n정지", action: { type: "media", key: "play_pause" } };
    first.keys[5] = { icon: null, label: "다음\n프로필", action: { type: "device", op: "profile_next" } };
    return { brightness: 80, current: 0, profiles: [first, newProfile("작업")], status: "가짜 데이터 (기기 연결 안 됨)", online: false, knob_values: [62, null],
      device: { port: null, info: { firmware: "0.1.0", protocol: 0, keys: 8, knobs: 2, icon: "120 × 120" } },
      fake: false, icons: [], backups: [],
      app: { config_path: "(가짜 데이터)", version: "0.1.0" } };
  })(),
  async get_state() { return structuredClone(this.data); },
  async save() {},
  async pick_file() { return null; },
  async render_key() { return null; },
  async list_ports() { return ["COM3", "COM5"]; },
  async icon_thumbs() { return {}; },
  async restore_backup() { return false; },
  async set_port() {},
  async reconnect() {},
  async add_icons() { return []; },
  async remove_icons() { return []; },
  async describe_file(path) { return { kind: "open", name: path.split(/[\\/]/).pop(), icon: null }; },
  async run_action() {},
  async fake_key() {},
  async fake_knob() {},
  async open_config_dir() {},
  async export_config() {},
  async import_config() { return false; },
};

let api = mock;
let cfg;
let selected = { kind: "key", index: 0 };
let knobValues = [null, null];
const images = new Map();
const thumbs = new Map();
let library = [];
let fake = false;
let dragFrom = null;
let fileTarget = null;
let clipboard = null;
let lastSaved = null;
const undoStack = [];

const $ = (id) => document.getElementById(id);
const el = (tag, props = {}, ...children) => {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...children.filter((child) => child != null));
  return node;
};
const profile = () => cfg.profiles[cfg.current];

let saveTimer;
function save() {
  clearTimeout(saveTimer);
  saveTimer = setTimeout(flush, 250);
}

function flush() {
  clearTimeout(saveTimer);
  if (!cfg) return;
  const next = JSON.stringify({ brightness: cfg.brightness, current: cfg.current, profiles: cfg.profiles });
  if (next === lastSaved) return;
  if (lastSaved) undoStack.push(lastSaved);
  if (undoStack.length > 50) undoStack.shift();
  lastSaved = next;
  api.save(JSON.parse(next));
}

function undo() {
  flush();
  const previous = undoStack.pop();
  if (!previous) return;
  Object.assign(cfg, JSON.parse(previous));
  lastSaved = previous;
  api.save(JSON.parse(previous));
  renderAll();
}

function twice(node, label, action) {
  const original = node.textContent;
  node.onclick = (event) => {
    event.stopPropagation();
    if (node.classList.contains("armed")) return action();
    node.classList.add("armed");
    node.textContent = label;
    setTimeout(() => { node.classList.remove("armed"); node.textContent = original; }, 2500);
  };
}

window.addEventListener("pagehide", flush);

function select(kind, index) {
  selected = { kind, index };
  renderDevice();
  renderInspector();
}

function renderProfiles() {
  const nav = $("profiles");
  nav.replaceChildren(
    ...cfg.profiles.map((item, index) => {
      const name = el("span", { className: "name", textContent: item.name });
      const remove = el("span", { className: "remove", textContent: "✕", title: "프로필 삭제" });
      const copy = el("span", { className: "remove", textContent: "⧉", title: "프로필 복제" });
      copy.onclick = (event) => {
        event.stopPropagation();
        cfg.profiles.splice(index + 1, 0, { ...structuredClone(item), name: item.name + " 복사" });
        cfg.current = index + 1;
        save();
        renderAll();
      };
      const tab = el("button", { className: "profile" + (index === cfg.current ? " active" : ""), title: "두 번 눌러 이름 바꾸기" }, name, copy, cfg.profiles.length > 1 ? remove : null);
      tab.onclick = () => {
        if (index === cfg.current) return;
        cfg.current = index;
        save();
        renderAll();
      };
      name.ondblclick = () => rename(name, item);
      remove.onclick = (event) => {
        event.stopPropagation();
        if (!remove.classList.contains("armed")) {
          remove.classList.add("armed");
          remove.textContent = "삭제?";
          setTimeout(() => { remove.classList.remove("armed"); remove.textContent = "✕"; }, 2500);
          return;
        }
        cfg.profiles.splice(index, 1);
        cfg.current = 0;
        save();
        renderAll();
      };
      return tab;
    }),
    el("button", {
      className: "profile add", textContent: "+", title: "프로필 추가",
      onclick: () => {
        cfg.profiles.push(newProfile(`프로필 ${cfg.profiles.length + 1}`));
        cfg.current = cfg.profiles.length - 1;
        save();
        renderAll();
        rename(nav.querySelector(".profile.active .name"), profile());
      },
    }),
  );
}

function rename(node, item) {
  node.contentEditable = "true";
  node.focus();
  document.getSelection().selectAllChildren(node);
  const commit = () => {
    node.contentEditable = "false";
    item.name = node.textContent.trim() || item.name;
    node.textContent = item.name;
    save();
  };
  node.onblur = commit;
  node.onkeydown = (event) => {
    if (event.key === "Enter") { event.preventDefault(); node.blur(); }
    event.stopPropagation();
  };
}

function faceUrl(key, onReady) {
  const signature = JSON.stringify([key.icon, key.label, key.action]);
  if (!images.has(signature)) {
    if (images.size > 300) images.clear();
    images.set(signature, null);
    api.render_key({ icon: key.icon, label: key.label, action: key.action }).then((url) => { images.set(signature, url); if (url) onReady(); });
  }
  return images.get(signature);
}

function keyFace(key) {
  if (!key.icon && !key.label && !key.action) return el("div", { className: "empty", textContent: "+" });
  const url = faceUrl(key, renderDevice);
  if (url) return el("img", { src: url, alt: key.label || "", draggable: false });
  return el("div", { className: "face", textContent: key.label || "" });
}

function renderDevice() {
  const isSelected = (kind, index) => selected.kind === kind && selected.index === index;
  $("keys").replaceChildren(
    ...profile().keys.map((key, index) => {
      const action = ACTIONS.find((item) => item.type === key.action?.type);
      const node = el("button", { className: "key" + (isSelected("key", index) ? " selected" : ""), title: `키 ${index + 1}` + (action ? ` · ${action.name}` : "") }, keyFace(key));
      node.onclick = () => select("key", index);
      node.ondblclick = () => { if (fake) api.fake_key(index); };
      node.draggable = true;
      node.ondragstart = (event) => { dragFrom = index; event.dataTransfer.setData("text/plain", String(index)); event.dataTransfer.effectAllowed = "move"; };
      node.ondragend = () => { dragFrom = null; };
      node.ondragover = (event) => { event.preventDefault(); fileTarget = index; node.classList.add("drop"); };
      node.ondragleave = () => node.classList.remove("drop");
      node.ondrop = () => {
        node.classList.remove("drop");
        if (dragFrom == null || dragFrom === index) return;
        const keys = profile().keys;
        [keys[dragFrom], keys[index]] = [keys[index], keys[dragFrom]];
        dragFrom = null;
        save();
        select("key", index);
      };
      return node;
    }),
  );
  $("strip").replaceChildren(
    ...profile().knobs.map((knob, index) => {
      const def = KNOBS.find((item) => item.preset === knob.preset);
      const value = def?.valued ? knobValues[index] : null;
      if (value == null) return el("div", { className: "row" });
      return el("div", { className: "row" }, el("div", { className: "bar" }, el("i", { style: `width:${value}%` })), el("div", { className: "num", textContent: value }));
    }),
  );
  $("knobs").replaceChildren(
    ...profile().knobs.map((knob, index) => {
      const def = KNOBS.find((item) => item.preset === knob.preset) || KNOBS[0];
      const node = el("button", { className: "knob" + (isSelected("knob", index) ? " selected" : ""), title: `노브 ${index + 1}` }, el("span", { textContent: def.name }));
      node.onclick = () => select("knob", index);
      node.ondblclick = () => { if (fake) api.fake_knob(index, 0); };
      node.onwheel = (event) => { if (fake) { event.preventDefault(); api.fake_knob(index, event.deltaY < 0 ? 1 : -1); } };
      return node;
    }),
  );
  document.querySelector(".screen").style.filter = `brightness(${0.35 + cfg.brightness * 0.0065})`;
}

const KEY_NAMES = { " ": "space", Escape: "esc", ArrowUp: "up", ArrowDown: "down", ArrowLeft: "left", ArrowRight: "right", PageUp: "pageup", PageDown: "pagedown", PrintScreen: "printscreen" };

function hotkeyInput(value, onChange) {
  const input = el("input", { type: "text", value: value || "", placeholder: "눌러서 키 조합 입력", readOnly: true });
  input.onkeydown = (event) => {
    if (event.key === "Tab") return;
    event.preventDefault();
    if (["Control", "Shift", "Alt", "Meta"].includes(event.key)) return;
    if (event.key === "Backspace" && !event.ctrlKey && !event.altKey && !event.shiftKey) {
      input.value = "";
      return onChange("");
    }
    const parts = [event.ctrlKey && "ctrl", event.shiftKey && "shift", event.altKey && "alt", event.metaKey && "win"].filter(Boolean);
    parts.push(KEY_NAMES[event.key] || event.key.toLowerCase());
    input.value = parts.join("+");
    onChange(input.value);
  };
  return input;
}

function fieldNode(field, target, onChange) {
  const set = (value) => {
    if (value === "" || value == null) delete target[field.key];
    else target[field.key] = value;
    onChange();
  };
  let control;
  if (field.kind === "choice") {
    control = el("select", {}, ...field.choices.map(([value, label]) => el("option", { value, textContent: label })));
    if (!target[field.key]) target[field.key] = field.choices[0][0];
    control.value = target[field.key];
    control.onchange = () => { set(control.value); renderInspector(); };
  } else if (field.kind === "macro") {
    const toText = (steps) => (steps || []).map((step) => Object.entries(step).map(([kind, value]) => `${kind} ${value}`).join("")).join("\n");
    control = el("textarea", { value: toText(target[field.key]), spellcheck: false });
    const error = el("div", { className: "error" });
    control.oninput = () => {
      const steps = [];
      const bad = control.value.split("\n").map((line) => line.trim()).filter(Boolean).find((line) => {
        const [kind, ...rest] = line.split(" ");
        const value = rest.join(" ");
        if (kind === "delay" && /^\d+$/.test(value)) steps.push({ delay: Number(value) });
        else if ((kind === "keys" || kind === "text") && value) steps.push({ [kind]: value });
        else return true;
        return false;
      });
      error.textContent = bad ? `알 수 없는 줄: ${bad}` : "";
      if (!bad) set(steps);
    };
    return el("label", { className: "field wide" }, el("span", { textContent: field.label }), control, error);
  } else if (field.kind === "hotkey") {
    control = hotkeyInput(target[field.key], set);
  } else if (field.kind === "hotkeyAction") {
    const current = target[field.key]?.type === "hotkey" ? target[field.key].keys : "";
    control = hotkeyInput(current, (keys) => set(keys ? { type: "hotkey", keys } : null));
  } else if (field.kind === "file") {
    const input = el("input", { type: "text", value: target[field.key] || "" });
    input.oninput = () => set(input.value.trim());
    const browse = el("button", { className: "btn", textContent: "찾기", type: "button" });
    browse.onclick = async () => {
      const path = await api.pick_file("program");
      if (path) { input.value = path; set(path); field.after?.(path); }
    };
    control = el("div", { className: "row" }, input, browse);
  } else {
    control = el("input", { type: field.kind === "number" ? "number" : "text", value: target[field.key] ?? "", placeholder: field.placeholder || "" });
    control.oninput = () => set(field.kind === "number" ? (control.value === "" ? null : Number(control.value)) : control.value);
  }
  return el("label", { className: "field" + (field.wide ? " wide" : "") }, el("span", { textContent: field.label }), control);
}

function tiles(defs, active, idOf, onPick) {
  return el("div", { className: "tiles" }, ...defs.map((def) => {
    const node = el("button", { type: "button", className: "tile" + (idOf(def) === active ? " active" : "") }, el("span", { className: "glyph", textContent: def.glyph }), def.name);
    node.onclick = () => onPick(def);
    return node;
  }));
}

function iconField(key, refresh) {
  const current = library.find((item) => item.id === key.icon);
  const preview = el("button", { type: "button", className: "icon", title: "아이콘 고르기" });
  const url = key.icon || key.label || key.action ? faceUrl(key, renderInspector) : null;
  if (url) preview.append(el("img", { src: url, alt: "" }));
  const change = el("button", { type: "button", className: "btn", textContent: "바꾸기" });
  preview.onclick = change.onclick = () => openIconDialog(key, refresh);
  return el("div", { className: "row iconField" }, preview, el("span", { className: "iconName", textContent: key.icon ? (current ? current.name : "찾을 수 없는 아이콘") : "자동" }), change);
}

function openIconDialog(key, refresh) {
  const dialog = $("iconDialog");
  const choose = (id) => () => { key.icon = id; refresh(); renderInspector(); dialog.close(); };
  const tile = (className, title, onclick, child) => {
    const node = el("button", { type: "button", className, title }, child);
    node.onclick = onclick;
    return node;
  };
  const forget = async (ids) => {
    setLibrary(await api.remove_icons(ids));
    cfg.profiles.forEach((item) => item.keys.forEach((other) => { if (ids.includes(other.icon)) other.icon = null; }));
    refresh();
    renderInspector();
    draw();
  };

  const draw = () => {
    const missing = library.filter((item) => !thumbs.has(item.id)).map((item) => item.id);
    if (missing.length) {
      const batch = missing.slice(0, 48);
      batch.forEach((id) => thumbs.set(id, null));
      api.icon_thumbs(batch).then((found) => { Object.entries(found).forEach(([id, url]) => thumbs.set(id, url)); if (dialog.open) draw(); });
    }
    const used = new Set(cfg.profiles.flatMap((item) => item.keys.map((other) => other.icon)).filter(Boolean));
    const unused = library.filter((item) => !used.has(item.id));
    const query = $("iconSearch").value.trim().toLowerCase();
    $("iconGrid").replaceChildren(
      tile("icon auto" + (key.icon ? "" : " active"), "프로그램 아이콘이나 동작에 맞는 기본 그림을 쓴다", choose(null), "자동"),
      ...library.filter((item) => item.name.toLowerCase().includes(query)).map((item) => {
        const remove = el("span", { className: "del", textContent: "✕", title: used.has(item.id) ? "쓰는 키가 있다. 지우면 그 키는 자동으로 바뀐다" : "보관함에서 지우기" });
        twice(remove, "삭제", () => forget([item.id]));
        return el("div", { className: "iconWrap" }, tile("icon" + (key.icon === item.id ? " active" : ""), item.name, choose(item.id), thumbs.get(item.id) ? el("img", { src: thumbs.get(item.id), alt: item.name, loading: "lazy" }) : item.name.slice(0, 4)), remove);
      }),
    );
    const size = Math.max(1, Math.round(library.reduce((sum, item) => sum + (item.bytes || 0), 0) / 1024));
    const prune = el("button", { type: "button", className: "btn ghost", textContent: `안 쓰는 ${unused.length}개 지우기` });
    twice(prune, "정말 지울까?", () => forget(unused.map((item) => item.id)));
    $("iconInfo").replaceChildren(library.length ? `보관함 ${library.length}개 · ${size}KB` : "보관함이 비어 있다. 이미지를 추가하면 120×120으로 줄여서 저장한다.", unused.length ? prune : "");
  };

  $("iconSearch").value = "";
  $("iconSearch").oninput = draw;
  $("iconAdd").onclick = async () => { setLibrary(await api.add_icons()); draw(); };
  $("iconClose").onclick = () => dialog.close();
  dialog.onclick = (event) => { if (event.target === dialog) dialog.close(); };
  draw();
  dialog.showModal();
}

function setLibrary(items) {
  library = items || [];
}

async function adopt(key, path) {
  const info = await api.describe_file(path);
  if (!key.label || ACTIONS.some((item) => item.name === key.label)) key.label = info.name;
  save();
  renderDevice();
  renderInspector();
}

async function dropFiles(paths) {
  let index = fileTarget ?? (selected.kind === "key" ? selected.index : 0);
  fileTarget = null;
  let last = index;
  for (const path of paths) {
    const info = await api.describe_file(path);
    const key = profile().keys[index];
    if (!key) break;
    if (info.kind === "image") {
      if (info.icon) {
        if (!library.some((item) => item.id === info.icon.id)) library.push(info.icon);
        if (last === index) key.icon = info.icon.id;
      }
      continue;
    }
    key.action = info.kind === "launch" ? { type: "launch", path } : { type: "open", target: path };
    key.label = info.name;
    key.icon = null;
    last = index;
    index += 1;
  }
  save();
  select("key", last);
}

function renderInspector(focus = false) {
  const box = $("inspector");
  const refresh = () => { save(); renderDevice(); };
  if (selected.kind === "key") {
    const key = profile().keys[selected.index];
    const def = ACTIONS.find((item) => item.type === key.action?.type);
    const test = el("button", { className: "btn ghost try", textContent: "실행해 보기", type: "button" });
    test.onclick = () => { flush(); api.run_action(key.action); };
    const clear = el("button", { className: "btn ghost", textContent: "비우기", type: "button" });
    clear.onclick = () => { profile().keys[selected.index] = emptyKey(); refresh(); renderInspector(); };

    const label = el("textarea", { className: "short", value: key.label || "", placeholder: "키에 그릴 글자", spellcheck: false });
    label.oninput = () => { key.label = label.value.trim() || null; refresh(); };

    const pick = (next) => {
      if (next.type === def?.type) return;
      if (!key.label || key.label === def?.name) key.label = next.name;
      key.action = { type: next.type };
      refresh();
      renderInspector(true);
    };

    box.replaceChildren(
      el("h1", {}, `키 ${selected.index + 1}`, el("small", { textContent: def ? def.name : "비어 있음" }), el("span", { className: "grow" }), def ? test : null, key.action || key.label || key.icon ? clear : null),
      el("h2", { textContent: "누르면 무엇을 할까" }),
      tiles(ACTIONS, def?.type, (item) => item.type, pick),
      def ? el("div", { className: "fields detail" }, ...def.fields.filter((field) => !field.when || field.when(key.action)).map((field) => fieldNode(field.kind === "file" ? { ...field, after: (path) => adopt(key, path) } : field, key.action, refresh))) : null,
      el("h2", { textContent: "모양" }),
      el("div", { className: "fields" },
        el("label", { className: "field" }, el("span", { textContent: "이름표" }), label),
        el("div", { className: "field" }, el("span", { textContent: "아이콘" }), iconField(key, refresh)),
      ),
    );
  } else {
    const knob = profile().knobs[selected.index];
    const def = KNOBS.find((item) => item.preset === knob.preset) || KNOBS[0];
    const pick = (next) => {
      if (next.preset === def.preset) return;
      profile().knobs[selected.index] = { preset: next.preset };
      refresh();
      renderInspector(true);
    };
    box.replaceChildren(
      el("h1", {}, `노브 ${selected.index + 1}`, el("small", { textContent: selected.index === 0 ? "위쪽" : "아래쪽" })),
      el("h2", { textContent: "돌리고 누르면 무엇을 할까" }),
      tiles(KNOBS, def.preset, (item) => item.preset, pick),
      def.fields.length ? el("div", { className: "fields detail" }, ...def.fields.map((field) => fieldNode(field, knob, refresh))) : null,
    );
  }
  if (focus) box.querySelector(".detail input, .detail textarea, .detail select")?.focus();
}

function renderStatus(text, online) {
  $("statusText").textContent = text;
  $("deviceStatus").textContent = text;
  $("status").classList.toggle("online", !!online);
}

function renderAll() {
  $("brightness").value = cfg.brightness;
  $("brightnessValue").textContent = cfg.brightness;
  renderProfiles();
  renderDevice();
  renderInspector();
}

async function load() {
  const state = await api.get_state();
  cfg = { brightness: state.brightness, current: state.current, profiles: state.profiles };
  lastSaved = JSON.stringify({ brightness: cfg.brightness, current: cfg.current, profiles: cfg.profiles });
  knobValues = state.knob_values || [null, null];
  fake = !!state.fake;
  $("fakeHint").hidden = !fake;
  setLibrary(state.icons);
  renderStatus(state.status, state.online);
  renderAll();
  renderPages(state);
}

function renderPages(state) {
  const { device, app } = state;
  const port = $("port");
  port.replaceChildren(el("option", { value: "", textContent: "자동으로 찾기" }), device.port ? el("option", { value: device.port, textContent: device.port }) : null);
  port.value = device.port || "";
  $("rail").querySelector("[data-page=device]").addEventListener("click", async () => {
    const names = await api.list_ports();
    port.replaceChildren(el("option", { value: "", textContent: "자동으로 찾기" }), ...new Set([device.port, ...names].filter(Boolean)).values().map((name) => el("option", { value: name, textContent: name })));
    port.value = device.port || "";
  }, { once: true });
  port.onchange = () => api.set_port(port.value || null);
  $("reconnect").onclick = () => api.reconnect();
  const info = device.info;
  $("infoFirmware").textContent = info ? info.firmware : "–";
  $("infoProtocol").textContent = info ? `v${info.protocol}` : "–";
  $("infoLayout").textContent = info ? `키 ${info.keys}개, 노브 ${info.knobs}개` : "–";
  $("infoIcon").textContent = info ? info.icon : "–";
  $("configPath").textContent = app.config_path;
  $("backups").replaceChildren(...(state.backups.length ? state.backups.map((item) => {
    const restore = el("button", { type: "button", className: "btn ghost", textContent: "되돌리기" });
    twice(restore, "이때로 되돌릴까?", async () => { if (await api.restore_backup(item.id)) load(); });
    return el("div", { className: "line" }, el("span", { textContent: item.time }), restore);
  }) : [el("div", { className: "line" }, el("span", { textContent: "아직 백업이 없다. 프로그램을 켤 때마다 설정이 바뀌어 있으면 하나씩 남긴다." }))]));
  $("appVersion").textContent = app.version;
  $("openConfig").onclick = () => api.open_config_dir();
  $("exportConfig").onclick = () => api.export_config();
  $("importConfig").onclick = async () => { if (await api.import_config()) load(); };
}

$("rail").querySelectorAll("button").forEach((button) => {
  button.onclick = () => {
    $("rail").querySelectorAll("button").forEach((item) => item.classList.toggle("active", item === button));
    document.querySelectorAll(".page").forEach((page) => { page.hidden = page.id !== `page-${button.dataset.page}`; });
  };
});

document.addEventListener("dragover", (event) => {
  if (!event.dataTransfer.types.includes("Files")) return;
  event.preventDefault();
  if (!event.target.closest?.(".key")) fileTarget = null;
});

document.addEventListener("keydown", (event) => {
  if (event.target.closest("input, textarea, select, [contenteditable=true]") || !$("page-keys") || $("page-keys").hidden) return;
  const { kind, index } = selected;
  const list = kind === "key" ? profile().keys : profile().knobs;
  const key = event.key.toLowerCase();
  if (event.ctrlKey && key === "z") {
    undo();
  } else if (event.ctrlKey && key === "c") {
    clipboard = { kind, data: structuredClone(list[index]) };
  } else if (event.ctrlKey && key === "v" && clipboard?.kind === kind) {
    list[index] = structuredClone(clipboard.data);
    save();
    select(kind, index);
  } else if (event.key === "Delete") {
    list[index] = kind === "key" ? emptyKey() : { preset: "none" };
    save();
    select(kind, index);
  } else if (kind === "key" && event.key.startsWith("Arrow")) {
    const step = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -4, ArrowDown: 4 }[event.key];
    if (list[index + step]) select("key", index + step);
  } else {
    return;
  }
  event.preventDefault();
});

window.deck = {
  dropFiles,
  reload: load,
  status: renderStatus,
  knobs: (values) => { knobValues = values; renderDevice(); },
};

$("brightness").oninput = () => {
  cfg.brightness = Number($("brightness").value);
  $("brightnessValue").textContent = cfg.brightness;
  renderDevice();
  save();
};

new Promise((resolve) => {
  if (window.pywebview) return resolve();
  window.addEventListener("pywebviewready", resolve);
  setTimeout(resolve, 400);
}).then(() => {
  if (window.pywebview?.api?.get_state) api = window.pywebview.api;
  load();
});
