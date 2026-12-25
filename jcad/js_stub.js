// Minimal DOM/THREE stand-ins so the editor's inline script can run under Node (no browser) for logic tests.
const mk = () => new Proxy(function () {}, { get: (t, k) => k === Symbol.toPrimitive ? () => 0 : k === "value" ? globalThis.__v : k === "children" ? [] : k === "length" ? 0 : mk(), set: (t, k, v) => { if (k === "value") globalThis.__v = v; return true }, apply: () => mk(), construct: () => mk() });
let store = ""; const els = {};
global.document = { documentElement: { setAttribute() {}, getAttribute() { return null }, dataset: {}, style: {} }, title: "", querySelectorAll: () => [], body: {},
  getElementById: id => els[id] || (els[id] = new Proxy({ style: {}, dataset: {}, addEventListener() {}, querySelector: () => mk(), prepend() {}, appendChild() {}, clientWidth: 800, clientHeight: 600, classList: { toggle() {}, add() {}, remove() {} },
    set value(v) { store = v }, get value() { return store }, set innerHTML(v) {}, set textContent(v) { if (String(v).startsWith("⚠")) console.log("MSG", v) }, onclick: null }, { get: (t, k) => k in t ? t[k] : mk(), set: (t, k, v) => { t[k] = v; return true } })), createElement: () => mk() };
global.addEventListener = () => {}; global.requestAnimationFrame = () => {}; global.performance = { now: () => 0 }; global.DOMPoint = mk(); global.devicePixelRatio = 1;
global.THREE = new Proxy({}, { get: (t, k) => k === "Vector3" ? class { clone() { return this } copy() {} set() {} setComponent() { return this } getComponent() { return 0 } add() { return this } multiplyScalar() { return this } project() { return this } } : mk() });
