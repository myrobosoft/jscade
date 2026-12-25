// Minimal DOM/THREE stand-ins so the editor's inline script can run under Node (no browser) for logic tests.
const mk = () => new Proxy(function () {}, { get: (t, k) => k === Symbol.toPrimitive ? () => 0 : k === "value" ? globalThis.__v : k === "children" ? [] : k === "length" ? 0 : mk(), set: (t, k, v) => { if (k === "value") globalThis.__v = v; return true }, apply: () => mk(), construct: () => mk() });
let store = ""; const els = {};
global.document = { documentElement: { setAttribute() {}, getAttribute() { return null }, dataset: {}, style: {} }, title: "", querySelectorAll: () => [], body: {},
  getElementById: id => els[id] || (els[id] = new Proxy({ style: {}, dataset: {}, addEventListener() {}, querySelector: () => mk(), prepend() {}, appendChild() {}, clientWidth: 800, clientHeight: 600, classList: { toggle() {}, add() {}, remove() {} },
    set value(v) { store = v }, get value() { return store }, set innerHTML(v) { this._h = v }, get innerHTML() { return this._h }, set textContent(v) { if (String(v).startsWith("⚠")) console.log("MSG", v) }, onclick: null }, { get: (t, k) => k in t ? t[k] : mk(), set: (t, k, v) => { t[k] = v; return true } })), createElement: () => mk() };
global.addEventListener = () => {}; global.requestAnimationFrame = () => {}; global.performance = { now: () => 0 }; global.DOMPoint = mk(); global.devicePixelRatio = 1;

// Minimal real geometry classes (enough for box/cylinder booleans) so the editor's mesh-boolean code can be tested under Node.
class BufG { constructor() { this.attributes = {}; this.index = null } setAttribute(n, a) { this.attributes[n] = a; return this } setIndex(a) { this.index = { array: a }; return this } computeVertexNormals() {}
  rotateX(a) { const p = this.attributes.position.array, c = Math.cos(a), s = Math.sin(a); for (let i = 0; i < p.length; i += 3) { const y = p[i + 1], z = p[i + 2]; p[i + 1] = y * c - z * s; p[i + 2] = y * s + z * c } return this } }
class F32 { constructor(a, n) { this.array = Float32Array.from(a); this.itemSize = n } }
const solid = (verts, tris) => { let v = 0; for (const [a, b, c] of tris) { const A = verts[a], B = verts[b], C = verts[c]; v += A[0] * (B[1] * C[2] - B[2] * C[1]) - A[1] * (B[0] * C[2] - B[2] * C[0]) + A[2] * (B[0] * C[1] - B[1] * C[0]) }
  if (v < 0) tris = tris.map(([a, b, c]) => [a, c, b]); const g = new BufG(); g.setAttribute("position", new F32(verts.flat(), 3)); g.setIndex(Uint32Array.from(tris.flat())); return g };
class BoxG { constructor(w, h, d) { const x = w / 2, y = h / 2, z = d / 2; return solid([[-x, -y, -z], [x, -y, -z], [x, y, -z], [-x, y, -z], [-x, -y, z], [x, -y, z], [x, y, z], [-x, y, z]],
  [[0, 3, 2], [0, 2, 1], [4, 5, 6], [4, 6, 7], [0, 1, 5], [0, 5, 4], [3, 7, 6], [3, 6, 2], [0, 4, 7], [0, 7, 3], [1, 2, 6], [1, 6, 5]]) } }
class CylG { constructor(rt, rb, h, n) { const V = [], T = [], ring = (r, y) => Array.from({ length: n }, (_, i) => V.push([r * Math.cos(2 * Math.PI * i / n), y, -r * Math.sin(2 * Math.PI * i / n)]) - 1);
  const t = ring(rt, h / 2), b = ring(rb, -h / 2), ct = V.push([0, h / 2, 0]) - 1, cb = V.push([0, -h / 2, 0]) - 1;
  for (let i = 0; i < n; i++) { const j = (i + 1) % n; T.push([b[i], b[j], t[j]], [b[i], t[j], t[i]], [ct, t[i], t[j]], [cb, b[j], b[i]]) } return solid(V, T) } }
global.THREE = new Proxy({}, { get: (t, k) => k === "BoxGeometry" ? BoxG : k === "CylinderGeometry" ? CylG : k === "BufferGeometry" ? BufG : k === "Float32BufferAttribute" ? F32 : k === "Vector3" ? class { constructor(x, y, z) { this.x = x || 0; this.y = y || 0; this.z = z || 0 } clone() { return this } copy() {} set() {} setComponent() { return this } getComponent() { return 0 } add() { return this } multiplyScalar() { return this } project() { return this } } : mk() });
