import * as T from "three";
import { RoundedBoxGeometry } from "three/addons/geometries/RoundedBoxGeometry.js";
import { RoomEnvironment } from "three/addons/environments/RoomEnvironment.js";
export { T };
export const C = {
  ink: "#0a4350",
  deep: "#062c35",
  mint: "#9fd8d1",
  pale: "#d9efec",
  hit: "#d8622a",
  peach: "#f7c9a6",
  white: "#fbfefd",
  grey: "#a9bfc2",
  metal: "#cfd6d8",
};
export const mat = (color, o = {}) =>
  new T.MeshPhysicalMaterial({
    color,
    roughness: 0.42,
    metalness: 0,
    clearcoat: 0.25,
    clearcoatRoughness: 0.4,
    ...o,
  });
export const metal = (color = C.metal, o = {}) =>
  new T.MeshPhysicalMaterial({ color, roughness: 0.32, metalness: 0.85, ...o });
export const mesh = (g, m, x = 0, y = 0, z = 0) => {
  const o = new T.Mesh(g, m);
  o.position.set(x, y, z);
  o.castShadow = o.receiveShadow = true;
  return o;
};
export const box = (w, h, d, r, m, x, y, z) =>
  mesh(new RoundedBoxGeometry(w, h, d, 5, Math.min(r, w / 2, h / 2, d / 2)), m, x, y, z);
export const rr = (w, h, r) => {
  const s = new T.Shape(),
    x = -w / 2,
    y = -h / 2;
  s.moveTo(x + r, y);
  s.lineTo(x + w - r, y);
  s.quadraticCurveTo(x + w, y, x + w, y + r);
  s.lineTo(x + w, y + h - r);
  s.quadraticCurveTo(x + w, y + h, x + w - r, y + h);
  s.lineTo(x + r, y + h);
  s.quadraticCurveTo(x, y + h, x, y + h - r);
  s.lineTo(x, y + r);
  s.quadraticCurveTo(x, y, x + r, y);
  return s;
};
export const slab = (shape, d, m, b = 0.02) => {
  const g = new T.ExtrudeGeometry(shape, {
    depth: d,
    bevelEnabled: true,
    bevelSize: b,
    bevelThickness: b,
    bevelSegments: 5,
    curveSegments: 28,
  });
  g.translate(0, 0, -d / 2);
  return mesh(g, m);
};
export const face = (w, h, r, tex, glow = 0) => {
  const g = new T.ShapeGeometry(rr(w, h, r), 20),
    p = g.attributes.position,
    u = g.attributes.uv;
  for (let i = 0; i < p.count; i++) u.setXY(i, p.getX(i) / w + 0.5, p.getY(i) / h + 0.5);
  const m = glow
    ? new T.MeshBasicMaterial({ map: tex, toneMapped: false })
    : new T.MeshPhysicalMaterial({ map: tex, roughness: 0.5, clearcoat: 0.2 });
  const o = new T.Mesh(g, m);
  o.receiveShadow = !glow;
  return o;
};
export const draw = (w, h, fn) => {
  const c = document.createElement("canvas");
  c.width = w;
  c.height = h;
  const x = c.getContext("2d");
  fn(x, w, h);
  const t = new T.CanvasTexture(c);
  t.colorSpace = T.SRGBColorSpace;
  t.anisotropy = 16;
  return t;
};
export const R = (x, a, b, w, h, r, c) => {
  x.fillStyle = c;
  x.beginPath();
  x.roundRect(a, b, w, h, r);
  x.fill();
};
export const O = (x, a, b, r, c) => {
  x.fillStyle = c;
  x.beginPath();
  x.arc(a, b, r, 0, 7);
  x.fill();
};
export const L = (x, pts, c, w = 8) => {
  x.strokeStyle = c;
  x.lineWidth = w;
  x.lineCap = x.lineJoin = "round";
  x.beginPath();
  pts.forEach((p, i) => (i ? x.lineTo(...p) : x.moveTo(...p)));
  x.stroke();
};
export const W = (x, s, a, b, size, c, wt = 600) => {
  x.fillStyle = c;
  x.font = `${wt} ${size}px Archivo`;
  x.textBaseline = "middle";
  x.fillText(s, a, b);
};
/** A floating card with a drawn face. */
export const card = (w, h, fn, o = {}) => {
  const g = new T.Group();
  g.add(slab(rr(w, h, o.r ?? 0.14), 0.05, mat(o.c ?? C.white), 0.018));
  const f = face(w, h, o.r ?? 0.14, draw(Math.round(w * 420), Math.round(h * 420), fn));
  f.position.z = 0.0445;
  g.add(f);
  return g;
};
export const laptop = (tex) => {
  const g = new T.Group(),
    al = metal("#c4ccce");
  const base = slab(rr(3.7, 2.5, 0.16), 0.07, al, 0.03);
  base.rotation.x = -Math.PI / 2;
  base.position.y = 0.08;
  g.add(base);
  const keys = face(
    3.3,
    1.16,
    0.05,
    draw(1650, 580, (x, w, h) => {
      R(x, 0, 0, w, h, 24, "#aab3b5");
      for (let r = 0; r < 5; r++)
        for (let k = 0; k < 14; k++)
          if (!(r == 4 && k > 3 && k < 9))
            R(x, 14 + k * 116.5, 14 + r * 112, 106, 102, 14, "#1d2a2e");
      R(x, 14 + 4 * 116.5, 14 + 448, 5 * 116.5 - 10, 102, 14, "#1d2a2e");
    }),
  );
  keys.rotation.x = -Math.PI / 2;
  keys.position.set(0, 0.1475, -0.32);
  g.add(keys);
  const pad = face(
    1.25,
    0.72,
    0.05,
    draw(500, 288, (x, w, h) => {
      R(x, 0, 0, w, h, 20, "#9fa9ab");
      R(x, 4, 4, w - 8, h - 8, 18, "#bcc5c7");
    }),
  );
  pad.rotation.x = -Math.PI / 2;
  pad.position.set(0, 0.148, 0.72);
  g.add(pad);
  const lid = new T.Group();
  lid.position.set(0, 0.13, -1.24);
  lid.rotation.x = -0.24;
  g.add(lid);
  const shell = slab(rr(3.7, 2.42, 0.15), 0.05, al, 0.02);
  shell.position.set(0, 1.24, -0.03);
  lid.add(shell);
  const bez = slab(rr(3.64, 2.36, 0.13), 0.01, mat("#0b1114", { roughness: 0.2 }), 0.004);
  bez.position.set(0, 1.24, 0.012);
  lid.add(bez);
  const scr = face(3.46, 2.14, 0.06, tex, 1);
  scr.position.set(0, 1.26, 0.026);
  lid.add(scr);
  const hinge = mesh(new T.CylinderGeometry(0.05, 0.05, 3, 24), metal("#7f898b"));
  hinge.rotation.z = Math.PI / 2;
  hinge.position.set(0, 0.13, -1.22);
  g.add(hinge);
  g.lid = lid;
  return g;
};
export const phone = (tex) => {
  const g = new T.Group();
  g.add(slab(rr(1.62, 3.3, 0.27), 0.11, metal("#39484c", { roughness: 0.25 }), 0.035));
  const b = slab(rr(1.6, 3.28, 0.26), 0.01, mat("#081013", { roughness: 0.15 }), 0.004);
  b.position.z = 0.092;
  g.add(b);
  const f = face(1.5, 3.18, 0.21, tex, 1);
  f.position.z = 0.104;
  g.add(f);
  return g;
};
export const mug = (c = C.white, band = C.hit) => {
  const g = new T.Group(),
    p = [
      [0, 0],
      [0.36, 0],
      [0.4, 0.04],
      [0.42, 0.2],
      [0.42, 0.86],
      [0.4, 0.88],
      [0.37, 0.86],
      [0.37, 0.1],
      [0, 0.08],
    ].map((a) => new T.Vector2(...a));
  g.add(
    mesh(new T.LatheGeometry(p, 64), mat(c, { clearcoat: 1, roughness: 0.2, side: T.DoubleSide })),
  );
  const h = mesh(
    new T.TorusGeometry(0.24, 0.055, 20, 48, Math.PI * 1.1),
    mat(c, { clearcoat: 1, roughness: 0.2 }),
    0.41,
    0.46,
    0,
  );
  h.rotation.z = -Math.PI * 0.55;
  g.add(h);
  g.add(mesh(new T.CylinderGeometry(0.424, 0.424, 0.13, 64, 1, true), mat(band), 0, 0.3, 0));
  const k = mesh(new T.CircleGeometry(0.37, 48), mat("#4a2c1b", { roughness: 0.15 }), 0, 0.76, 0);
  k.rotation.x = -Math.PI / 2;
  g.add(k);
  return g;
};
export const plant = () => {
  const g = new T.Group();
  const p = [
    [0, 0],
    [0.36, 0],
    [0.4, 0.05],
    [0.5, 0.72],
    [0.5, 0.8],
    [0.44, 0.8],
    [0.42, 0.7],
    [0, 0.7],
  ].map((a) => new T.Vector2(...a));
  g.add(mesh(new T.LatheGeometry(p, 64), mat(C.white, { roughness: 0.6 })));
  const s = new T.Shape();
  s.moveTo(0, 0);
  s.bezierCurveTo(0.26, 0.25, 0.24, 0.8, 0, 1.2);
  s.bezierCurveTo(-0.24, 0.8, -0.26, 0.25, 0, 0);
  const lg = new T.ShapeGeometry(s, 16),
    q = lg.attributes.position;
  for (let i = 0; i < q.count; i++) {
    const y = q.getY(i),
      x = q.getX(i);
    q.setZ(i, -0.32 * y * y + Math.abs(x) * 0.5);
  }
  lg.computeVertexNormals();
  const greens = ["#2f7f6d", "#3f9a83", "#246a5c", "#57ad93"];
  for (let i = 0; i < 22; i++) {
    const o = mesh(lg, mat(greens[i % 4], { side: T.DoubleSide, roughness: 0.5 }), 0, 0.68, 0);
    const a = i * 2.4,
      lean = 0.15 + (i % 6) * 0.17;
    o.rotation.set(0, a, 0);
    o.rotateX(lean);
    const k = 0.85 + ((i * 7) % 5) * 0.14;
    o.scale.set(k * 0.9, k, k);
    g.add(o);
  }
  return g;
};
export const pencil = (c = C.hit) => {
  const g = new T.Group();
  g.add(mesh(new T.CylinderGeometry(0.075, 0.075, 1.9, 6), mat(c), 0, 0, 0));
  g.add(mesh(new T.CylinderGeometry(0.075, 0.018, 0.24, 24), mat("#ecc9a0"), 0, -1.07, 0));
  g.add(mesh(new T.ConeGeometry(0.02, 0.07, 16).rotateX(Math.PI), mat("#222"), 0, -1.22, 0));
  g.add(mesh(new T.CylinderGeometry(0.08, 0.08, 0.14, 24), metal(), 0, 1.0, 0));
  g.add(mesh(new T.CylinderGeometry(0.075, 0.075, 0.13, 24), mat(C.peach), 0, 1.12, 0));
  return g;
};
export const pin = (c = C.hit) => {
  const g = new T.Group(),
    pts = [],
    R0 = 0.47,
    cy = 1.03,
    a0 = Math.asin(R0 / cy);
  for (let i = 0; i <= 60; i++) {
    const a = -Math.PI / 2 + a0 + ((Math.PI - a0) * i) / 60;
    if (i == 0) pts.push(new T.Vector2(0.001, 0));
    pts.push(new T.Vector2(Math.max(0.001, R0 * Math.cos(a - 0)), cy + R0 * Math.sin(a)));
  }
  const k = pts.findIndex((v, i) => i && v.y > cy - R0 * Math.sin(a0));
  const body = [new T.Vector2(0.001, 0)];
  for (let i = 1; i <= 14; i++)
    body.push(new T.Vector2((R0 * Math.cos(a0) * i) / 14, ((cy - R0 * Math.sin(a0)) * i) / 14));
  g.add(
    mesh(
      new T.LatheGeometry([...body, ...pts.slice(k)], 72),
      mat(c, { clearcoat: 1, roughness: 0.22 }),
    ),
  );
  const d = mesh(new T.SphereGeometry(0.22, 40, 24), mat(C.white), 0, cy, 0.36);
  d.scale.z = 0.7;
  g.add(d);
  return g;
};
export const shop = (c = C.hit) => {
  const g = new T.Group();
  g.add(box(1.5, 1.1, 1, 0.04, mat(C.white), 0, 0.55, 0));
  g.add(box(1.62, 0.1, 1.12, 0.04, mat(C.ink), 0, 1.15, 0));
  for (let i = 0; i < 6; i++) {
    const a = box(0.262, 0.05, 0.52, 0.02, mat(i % 2 ? C.white : c), -0.655 + i * 0.262, 0.93, 0.7);
    a.rotation.x = 0.5;
    g.add(a);
  }
  g.add(box(0.36, 0.68, 0.04, 0.02, mat(C.ink), 0.42, 0.36, 0.51));
  g.add(mesh(new T.SphereGeometry(0.025), metal(), 0.3, 0.36, 0.545));
  g.add(
    box(
      0.74,
      0.48,
      0.04,
      0.02,
      mat("#bfe6e8", { roughness: 0.05, clearcoat: 1 }),
      -0.28,
      0.44,
      0.51,
    ),
  );
  const s = box(1, 0.26, 0.06, 0.05, mat(c), 0, 1.38, 0.3);
  g.add(s);
  return g;
};
export const badge = (fn, c = C.hit, s = 0.62) => {
  const g = new T.Group();
  g.add(slab(rr(s, s, (0.17 * s) / 0.62), 0.12, mat(c, { clearcoat: 1, roughness: 0.25 }), 0.045));
  const f = face(
    s,
    s,
    0.17,
    draw(300, 300, (x) => {
      x.fillStyle = c;
      x.fillRect(0, 0, 300, 300);
      fn(x);
    }),
  );
  f.position.z = 0.1065;
  g.add(f);
  return g;
};
export async function render(scene, setup, { n = 72, shift = 60 } = {}) {
  const w = 1600,
    h = 900,
    r = new T.WebGLRenderer({ antialias: true, alpha: true, preserveDrawingBuffer: true });
  r.setSize(w, h, false);
  r.setPixelRatio(1);
  r.shadowMap.enabled = true;
  r.shadowMap.type = T.PCFShadowMap;
  r.toneMapping = T.NeutralToneMapping;
  r.toneMappingExposure = 1.0;
  scene.environment = new T.PMREMGenerator(r).fromScene(new RoomEnvironment(), 0.04).texture;
  scene.environmentIntensity = 0.5;
  const cam = new T.PerspectiveCamera(26, w / h, 0.1, 60);
  cam.position.set(0, 3.1, 11.6);
  cam.lookAt(0, 1.45, 0);
  setup?.(cam);
  const floor = new T.Mesh(
    new T.PlaneGeometry(60, 60),
    new T.ShadowMaterial({ opacity: 0.42, color: "#0a3a44" }),
  );
  floor.rotation.x = -Math.PI / 2;
  floor.receiveShadow = true;
  scene.add(floor);
  const sun = new T.DirectionalLight("#fff4e6", 1.9);
  sun.castShadow = true;
  sun.shadow.mapSize.set(2048, 2048);
  Object.assign(sun.shadow.camera, { left: -7, right: 7, top: 7, bottom: -5, near: 1, far: 30 });
  sun.shadow.bias = -0.0004;
  sun.shadow.normalBias = 0.02;
  scene.add(sun, sun.target);
  sun.target.position.set(1, 1, 0);
  const gl = r.getContext(),
    buf = new Uint8Array(w * h * 4),
    sum = new Float32Array(w * h * 4);
  for (let i = 0; i < n; i++) {
    const a = i * 2.39996,
      q = Math.sqrt((i + 0.5) / n),
      wide = i % 3 == 0 ? 5 : 1.5;
    sun.position.set(-3.4 + Math.cos(a) * q * wide, 10, 4 + Math.sin(a) * q * wide);
    cam.setViewOffset(w, h, shift + ((i * 0.618) % 1) - 0.5, ((i * 0.755) % 1) - 0.5, w, h);
    r.render(scene, cam);
    gl.readPixels(0, 0, w, h, gl.RGBA, gl.UNSIGNED_BYTE, buf);
    for (let k = 0; k < buf.length; k++) sum[k] += buf[k];
  }
  const c = document.getElementById("c");
  c.width = w;
  c.height = h;
  const x = c.getContext("2d"),
    im = x.createImageData(w, h);
  for (let y = 0; y < h; y++)
    for (let k = 0; k < w; k++) {
      const s = ((h - 1 - y) * w + k) * 4,
        d = (y * w + k) * 4,
        al = sum[s + 3] / n;
      im.data[d + 3] = al;
      for (let q = 0; q < 3; q++)
        im.data[d + q] = al ? Math.min(255, ((sum[s + q] / n) * 255) / al) : 0;
    }
  x.putImageData(im, 0, 0);
  return gl.getParameter(
    gl.getExtension("WEBGL_debug_renderer_info")?.UNMASKED_RENDERER_WEBGL ?? gl.RENDERER,
  );
}
