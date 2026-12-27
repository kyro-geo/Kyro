import {
  T,
  C,
  mat,
  metal,
  mesh,
  box,
  rr,
  slab,
  face,
  draw,
  R,
  O,
  L,
  W,
  card,
  laptop,
  phone,
  mug,
  plant,
  pencil,
  pin,
  shop,
  badge,
} from "./lib.js";
import { robot } from "./robot.js";
const put = (s, o, x, y, z, rx = 0, ry = 0, rz = 0, k = 1) => {
  o.position.set(x, y, z);
  o.rotation.set(rx, ry, rz);
  o.scale.setScalar(k);
  s.add(o);
  return o;
};
const tick = (x, a, b, k = 1, c = "#fff") =>
  L(
    x,
    [
      [a - 14 * k, b],
      [a - 4 * k, b + 11 * k],
      [a + 15 * k, b - 12 * k],
    ],
    c,
    7 * k,
  );
const cross = (x, a, b, k = 1, c = "#fff") => {
  L(
    x,
    [
      [a - 11 * k, b - 11 * k],
      [a + 11 * k, b + 11 * k],
    ],
    c,
    7 * k,
  );
  L(
    x,
    [
      [a + 11 * k, b - 11 * k],
      [a - 11 * k, b + 11 * k],
    ],
    c,
    7 * k,
  );
};
const star = (x, a, b, r, c) => {
  x.fillStyle = c;
  x.beginPath();
  for (let i = 0; i < 8; i++) {
    const q = (i * Math.PI) / 4,
      d = i % 2 ? r * 0.28 : r;
    x.lineTo(a + Math.sin(q) * d, b - Math.cos(q) * d);
  }
  x.fill();
};
const bar = (x, a, b, w, c = "#cfe2e0", h = 20) => R(x, a, b, w, h, h / 2, c);
const chrome = (x, w, h, fn) => {
  x.fillStyle = "#f4fbfa";
  x.fillRect(0, 0, w, h);
  R(x, 0, 0, w, 92, 0, "#e2f1ef");
  [C.hit, C.mint, C.grey].forEach((c, i) => O(x, 54 + i * 44, 46, 14, c));
  R(x, w / 2 - 330, 22, 660, 48, 24, "#fff");
  fn(x, w, h);
};
const lap = (fn) => laptop(draw(1730, 1070, (x, w, h) => chrome(x, w, h, fn)));
const ph = (fn) =>
  phone(
    draw(750, 1590, (x, w, h) => {
      x.fillStyle = "#f4fbfa";
      x.fillRect(0, 0, w, h);
      R(x, w / 2 - 110, 34, 220, 50, 25, "#081013");
      fn(x, w, h);
    }),
  );
/** A browser window standing on its own. */
const win = (w, h, fn) =>
  card(
    w,
    h,
    (x, a, b) => {
      x.fillStyle = "#fbfefd";
      x.fillRect(0, 0, a, b);
      R(x, 0, 0, a, 84, 0, C.ink);
      [C.hit, C.mint, "#fff"].forEach((c, i) => O(x, 52 + i * 40, 42, 13, c));
      R(x, 190, 22, a - 250, 40, 20, "#2b6470");
      fn(x, a, b);
    },
    { r: 0.12 },
  );
/** A small card: a round mark, a name and two lines. */
const note = (t, m = "tick", c = C.hit, w = 1.75, dark) =>
  card(
    w,
    0.78,
    (x, a, h) => {
      x.fillStyle = dark ? C.ink : C.white;
      x.fillRect(0, 0, a, h);
      O(x, 92, h / 2, 48, c);
      m == "tick"
        ? tick(x, 92, h / 2, 2)
        : m == "x"
          ? cross(x, 92, h / 2, 1.9)
          : m == "star"
            ? star(x, 92, h / 2, 34, "#fff")
            : W(
                x,
                m,
                92 - ((x.font = "800 58px Archivo"), x.measureText(m).width / 2),
                h / 2 + 3,
                58,
                "#fff",
                800,
              );
      W(x, t, 168, h / 2 - 26, 54, dark ? "#fff" : C.deep, 720);
      bar(x, 168, h / 2 + 20, (a - 230) * 0.8, dark ? "#2b6470" : "#cfe2e0");
      bar(x, 168, h / 2 + 52, (a - 230) * 0.55, dark ? "#2b6470" : "#cfe2e0");
    },
    { c: dark ? C.ink : C.white },
  );
const lens = (c = C.hit) => {
  const g = new T.Group();
  g.add(mesh(new T.TorusGeometry(0.62, 0.1, 24, 72), mat(c, { clearcoat: 1, roughness: 0.25 })));
  const gl = new T.Mesh(
    new T.CircleGeometry(0.6, 64),
    new T.MeshPhysicalMaterial({
      color: "#dff6f4",
      transparent: true,
      opacity: 0.28,
      roughness: 0.05,
      clearcoat: 1,
    }),
  );
  g.add(gl);
  const h = mesh(
    new T.CapsuleGeometry(0.11, 0.85, 12, 32),
    mat(C.ink, { clearcoat: 1, roughness: 0.3 }),
    0.88,
    -0.88,
    0,
  );
  h.rotation.z = Math.PI / 4;
  g.add(h);
  const n = mesh(new T.CylinderGeometry(0.075, 0.075, 0.2, 32), metal(), 0.52, -0.52, 0);
  n.rotation.z = Math.PI / 4;
  g.add(n);
  return g;
};
const shield = (c = C.hit) => {
  const mk = (k) => {
    const s = new T.Shape();
    s.moveTo(0, 1.15 * k);
    s.bezierCurveTo(0.4 * k, 0.95 * k, 0.72 * k, 0.88 * k, 0.98 * k, 0.86 * k);
    s.bezierCurveTo(1.02 * k, -0.1 * k, 0.72 * k, -0.82 * k, 0, -1.2 * k);
    s.bezierCurveTo(-0.72 * k, -0.82 * k, -1.02 * k, -0.1 * k, -0.98 * k, 0.86 * k);
    s.bezierCurveTo(-0.72 * k, 0.88 * k, -0.4 * k, 0.95 * k, 0, 1.15 * k);
    return s;
  };
  const g = new T.Group();
  g.add(slab(mk(1), 0.2, mat(C.white, { clearcoat: 1 }), 0.05));
  const i = slab(mk(0.84), 0.1, mat(c, { clearcoat: 1, roughness: 0.28 }), 0.04);
  i.position.z = 0.14;
  g.add(i);
  const t = new T.Shape();
  [
    [-0.46, 0.02],
    [-0.3, 0.18],
    [-0.1, -0.03],
    [0.32, 0.4],
    [0.48, 0.24],
    [-0.1, -0.35],
  ].forEach((p, i) => (i ? t.lineTo(...p) : t.moveTo(...p)));
  t.closePath();
  const k = slab(t, 0.08, mat(C.white), 0.03);
  k.position.z = 0.27;
  g.add(k);
  return g;
};
const block = (txt, c, s = 1.3) => {
  const g = new T.Group();
  g.add(box(s, s, s, 0.14, mat(c, { clearcoat: 0.8, roughness: 0.3 }), 0, 0, 0));
  const f = face(
    s * 0.8,
    s * 0.62,
    0.08,
    draw(620, 480, (x, w, h) => {
      x.fillStyle = c;
      x.fillRect(0, 0, w, h);
      x.font = "850 250px Archivo";
      W(x, txt, (w - x.measureText(txt).width) / 2, h / 2 + 12, 250, "#fff", 850);
    }),
  );
  f.position.z = s / 2 + 0.004;
  g.add(f);
  return g;
};
const sheet = (w, h, fn) => {
  const g = new T.Group(),
    s = new T.Shape(),
    k = 0.42,
    x = -w / 2,
    y = -h / 2;
  s.moveTo(x, y);
  s.lineTo(x + w, y);
  s.lineTo(x + w, y + h - k);
  s.lineTo(x + w - k, y + h);
  s.lineTo(x, y + h);
  s.closePath();
  g.add(slab(s, 0.05, mat(C.white), 0.03));
  const t = draw(Math.round(w * 420), Math.round(h * 420), (c, a, b) => {
    c.fillStyle = "#fbfefd";
    c.fillRect(0, 0, a, b);
    fn(c, a, b);
  });
  const f = face(w * 0.94, h * 0.94 - k * 0.9, 0.03, t);
  f.position.set(0, -k * 0.45, 0.058);
  g.add(f);
  const d = new T.Shape();
  d.moveTo(x + w - k, y + h);
  d.lineTo(x + w - k, y + h - k);
  d.lineTo(x + w, y + h - k);
  d.closePath();
  const o = slab(d, 0.05, mat(C.hit), 0.02);
  o.position.z = 0.035;
  g.add(o);
  return g;
};
const plinth = (w, h, c) => box(w, h, 1.7, 0.09, mat(c, { roughness: 0.5 }), 0, h / 2, 0);
const wedge = (a, b, r0, r1, h, c) => {
  const p = new T.Shape();
  p.absarc(0, 0, r1, a, b, false);
  p.absarc(0, 0, r0, b, a, true);
  p.closePath();
  return slab(p, h, mat(c, { clearcoat: 0.7, roughness: 0.3 }), 0.05);
};
const bubble = (w, h, fn, c = "#fff") => {
  const g = card(w, h, fn, { r: h * 0.26, c });
  const t = new T.Shape();
  t.moveTo(-0.16, 0.1);
  t.lineTo(0.16, 0.1);
  t.lineTo(-0.12, -0.24);
  t.closePath();
  const q = slab(t, 0.05, mat(c), 0.018);
  q.position.set(-w * 0.26, -h / 2, 0);
  g.add(q);
  return g;
};
const glyph = (t, c = C.ink, size = 190) =>
  badge((x) => {
    x.font = `800 ${size}px Archivo`;
    W(x, t, 150 - x.measureText(t).width / 2, 156, size, "#fff", 800);
  }, c);
const YB = (x, a, y, w, h, t = "Your business") => {
  R(x, a - 10, y - 10, w + 20, h + 20, 34, C.hit);
  R(x, a, y, w, h, 26, "#fff3ea");
  R(x, a + 28, y + h / 2 - 46, 92, 92, 24, C.hit);
  tick(x, a + 74, y + h / 2, 1.8);
  W(x, t, a + 150, y + h / 2 - 22, 44, "#8f3d12", 750);
  bar(x, a + 150, y + h / 2 + 18, (w - 190) * 0.8, "#f2c3a3", 18);
};
const row = (x, a, y, w, h, t, c = "#cfe2e0") => {
  R(x, a, y, w, h, 26, "#fff");
  R(x, a + 28, y + h / 2 - 46, 92, 92, 24, c);
  O(x, a + 74, y + h / 2, 20, "#fff");
  W(x, t, a + 150, y + h / 2 - 22, 44, C.ink, 620);
  bar(x, a + 150, y + h / 2 + 18, (w - 190) * 0.7, "#d6e6e4", 18);
};
export const more = {
  sources: {
    title: ["How AI", "picks its", "sources"],
    size: 96,
    sub: "What makes a page easy to use",
    bg: 1,
    make(s) {
      put(
        s,
        ph((x, w, h) => {
          R(x, 170, 130, 530, 120, 46, C.ink);
          W(x, "Best clinic near me?", 206, 192, 46, "#fff", 640);
          O(x, 92, 330, 38, C.hit);
          star(x, 92, 330, 26, "#fff");
          [560, 520, 420].forEach((q, i) => bar(x, 156, 304 + i * 44, q, "#c7dcda", 22));
          W(x, "Sources", 60, 520, 54, C.deep, 760);
          YB(x, 60, 580, 630, 190, "Your page");
          ["Directory", "Review site", "News article"].forEach((t, i) =>
            row(x, 60, 810 + i * 220, 630, 180, t),
          );
        }),
        2.05,
        1.78,
        0.1,
        -0.03,
        -0.34,
        0.03,
        1.12,
      );
      put(
        s,
        sheet(1.35, 1.75, (x, w, h) => {
          W(x, "Your page", 44, 70, 62, C.deep, 760);
          [400, 440, 360, 420, 300].forEach((q, i) => bar(x, 44, 140 + i * 52, q));
          R(x, 44, h - 190, w - 90, 110, 24, "#fff3ea");
          tick(x, 100, h - 135, 1.8, C.hit);
          bar(x, 150, h - 146, 240, "#f2c3a3");
        }),
        0.1,
        1.3,
        0.95,
        -0.05,
        0.32,
        0.06,
        1.0,
      );
      put(s, note("Named source", "tick", C.hit, 1.8), 3.5, 2.95, 0.9, 0, -0.35, 0.04, 0.92);
      put(s, plant(), 4.05, 0, -0.9, 0, 0, 0, 0.95);
      put(s, lens(), 0.12, 3.3, 0.5, 0, 0.2, 0.1, 0.6);
    },
  },
  competitor: {
    title: ["Why AI", "names your", "competitor"],
    size: 88,
    sub: "And how to become the answer",
    bg: 2,
    make(s) {
      const a = new T.Group();
      a.add(plinth(2.0, 1.1, C.ink));
      const sa = shop("#5f8d92");
      sa.position.set(0, 1.1, -0.05);
      a.add(sa);
      put(s, a, 1.0, 0, -0.7, 0, 0.12, 0, 1.0);
      const b = new T.Group();
      b.add(plinth(2.0, 0.4, C.peach));
      const sb = shop();
      sb.position.set(0, 0.4, -0.05);
      b.add(sb);
      put(s, b, 3.35, 0, 0.35, 0, -0.2, 0, 1.0);
      put(
        s,
        bubble(1.8, 0.82, (x, w, h) => {
          x.fillStyle = "#fff";
          x.fillRect(0, 0, w, h);
          O(x, 100, h / 2, 50, C.ink);
          tick(x, 100, h / 2, 2);
          W(x, "I suggest them", 180, h / 2 - 26, 54, C.deep, 720);
          bar(x, 180, h / 2 + 20, 400);
          bar(x, 180, h / 2 + 52, 270);
        }),
        1.25,
        3.3,
        0.15,
        0,
        0.05,
        -0.02,
        1.05,
      );
      put(
        s,
        bubble(
          1.0,
          0.74,
          (x, w, h) => {
            x.fillStyle = C.hit;
            x.fillRect(0, 0, w, h);
            x.font = "850 210px Archivo";
            W(x, "?", w / 2 - x.measureText("?").width / 2, h / 2 + 8, 210, "#fff", 850);
          },
          C.hit,
        ),
        3.6,
        2.68,
        0.7,
        0,
        -0.25,
        0.05,
        0.92,
      );
    },
  },
  overviews: {
    title: ["Get into", "Google AI", "Overviews"],
    size: 88,
    sub: "What Google says, and what to ignore",
    bg: 0,
    make(s) {
      put(
        s,
        lap((x, w, h) => {
          R(x, 120, 130, 1080, 86, 43, "#fff");
          O(x, 176, 173, 18, C.grey);
          W(x, "school admissions in my city", 220, 176, 42, C.ink, 560);
          R(x, 1230, 130, 86, 86, 43, C.hit);
          R(x, 120, 256, 1000, 470, 36, "#fff3ea");
          star(x, 178, 320, 28, C.hit);
          W(x, "AI overview", 226, 322, 48, "#8f3d12", 760);
          [860, 900, 780, 880, 560].forEach((q, i) => bar(x, 160, 392 + i * 52, q, "#f2c3a3", 22));
          R(x, 1160, 256, 450, 470, 36, "#fff");
          [0, 1, 2].forEach((i) => {
            R(x, 1190, 290 + i * 142, 110, 110, 24, i == 0 ? C.hit : "#cfe2e0");
            i == 0 && tick(x, 1245, 345, 2);
            bar(x, 1326, 312 + i * 142, 240, "#d6e6e4");
            bar(x, 1326, 352 + i * 142, 170, "#e2eeec");
          });
          [0, 1].forEach((i) => {
            bar(x, 120, 790 + i * 136, 620, "#9fc3c0", 26);
            bar(x, 120, 836 + i * 136, 960);
            bar(x, 120, 870 + i * 136, 820, "#e2eeec");
          });
        }),
        1.75,
        0,
        -0.1,
        0,
        -0.36,
        0,
        1.12,
      );
      put(s, lens(), 0.22, 1.3, 1.5, -0.05, 0.25, -0.12, 0.78);
      put(s, note("Your page", "tick", C.hit, 1.6), 3.4, 3.42, 0.2, 0, -0.3, 0.04, 0.9);
      put(s, mug(C.ink), 3.72, 0, 1.5, 0, -0.5, 0, 0.76);
    },
  },
  different: {
    title: ["Four", "assistants,", "four answers"],
    size: 74,
    sub: "Why each one says something else",
    bg: 1,
    make(s) {
      const P = [
        ["#0f5563", [0, 1, 2]],
        ["#d8622a", [2, 0, 1]],
        ["#3b7f8b", [1, 2, 3]],
        ["#083d48", [3, 1, 0]],
      ];
      P.forEach(([c, o], i) => {
        put(
          s,
          ph((x, w, h) => {
            x.fillStyle = "#f4fbfa";
            x.fillRect(0, 0, w, h);
            R(x, 0, 0, w, 300, 0, c);
            R(x, w / 2 - 110, 34, 220, 50, 25, "#081013");
            O(x, 110, 200, 54, "#fff");
            star(x, 110, 200, 36, c);
            bar(x, 196, 176, 340, "#ffffff99", 24);
            bar(x, 196, 218, 220, "#ffffff66", 20);
            o.forEach((n, k) => {
              const y = 370 + k * 270;
              n == 0
                ? YB(x, 50, y, 650, 220, "You")
                : row(
                    x,
                    50,
                    y,
                    650,
                    220,
                    ["", "Business A", "Business B", "Business C"][n],
                    ["", "#9fd8d1", "#cfe2e0", "#f7c9a6"][n],
                  );
            });
            bar(x, 60, 1230, 600, "#d6e6e4", 22);
            bar(x, 60, 1276, 460, "#d6e6e4", 22);
          }),
          0.15 + i * 1.24,
          1.62 + (i % 2 ? 0.22 : 0),
          0.75 - i * 0.35,
          -0.02,
          -0.3,
          0,
          0.86,
        );
      });
      put(
        s,
        bubble(1.75, 0.66, (x, w, h) => {
          x.fillStyle = C.white;
          x.fillRect(0, 0, w, h);
          W(x, "Same question", 66, h / 2 + 3, 74, C.deep, 760);
        }),
        1.35,
        3.62,
        0.5,
        0,
        -0.12,
        0,
        0.98,
      );
    },
  },
  wrong: {
    title: ["When AI", "gets you", "wrong"],
    size: 104,
    sub: "Find it, fix it, check again",
    bg: 2,
    make(s) {
      put(
        s,
        ph((x, w, h) => {
          R(x, 200, 130, 500, 116, 46, C.ink);
          W(x, "Are they open Sunday?", 228, 190, 42, "#fff", 640);
          O(x, 92, 330, 38, "#5f8d92");
          star(x, 92, 330, 26, "#fff");
          bar(x, 156, 304, 540, "#c7dcda", 22);
          bar(x, 156, 348, 420, "#c7dcda", 22);
          R(x, 50, 440, 650, 300, 34, "#b3261e");
          R(x, 60, 450, 630, 280, 28, "#fdeceb");
          O(x, 140, 530, 42, "#b3261e");
          cross(x, 140, 530, 1.7);
          W(x, "Closed on Sunday", 208, 532, 48, "#8c1d18", 740);
          bar(x, 100, 610, 520, "#efb9b5", 22);
          bar(x, 100, 656, 380, "#efb9b5", 22);
          [560, 600, 480].forEach((q, i) => bar(x, 60, 810 + i * 48, q, "#d6e6e4", 22));
          R(x, 50, 1010, 650, 300, 28, "#fff");
          [500, 540, 360].forEach((q, i) => bar(x, 96, 1070 + i * 56, q, "#d6e6e4", 22));
        }),
        1.75,
        1.8,
        0.1,
        -0.03,
        -0.28,
        0.02,
        1.14,
      );
      const t = new T.Shape();
      t.moveTo(0, 0.62);
      t.lineTo(0.68, -0.5);
      t.lineTo(-0.68, -0.5);
      t.closePath();
      const tr = new T.Group();
      const o = slab(t, 0.16, mat(C.hit, { clearcoat: 1, roughness: 0.25 }), 0.1);
      tr.add(
        o,
        box(0.13, 0.42, 0.08, 0.05, mat("#fff"), 0, 0.08, 0.2),
        mesh(new T.SphereGeometry(0.08, 32, 24), mat("#fff"), 0, -0.3, 0.2),
      );
      put(s, tr, 0.05, 2.95, 0.7, 0, 0.25, -0.1, 0.88);
      put(s, note("Open on Sunday", "tick", C.ink, 2.0), 3.3, 2.05, 1.15, 0, -0.36, 0.04, 0.92);
      put(s, note("From your website", "tick", C.hit, 2.0), 3.2, 1.1, 1.35, 0, -0.36, 0.04, 0.86);
      put(s, pencil(), 0.35, 0.98, 1.2, 0.1, 0, 0.5, 0.86);
    },
  },
  three: {
    title: ["GEO, SEO", "or AEO?"],
    size: 100,
    sub: "What is different, and do you need all three",
    bg: 0,
    make(s) {
      put(s, block("SEO", C.ink, 1.5), 0.75, 0.78, -0.1, 0, 0.22, 0);
      put(s, block("AEO", "#3b8f94", 1.5), 2.6, 0.78, -0.5, 0, -0.05, 0);
      put(s, block("GEO", C.hit, 1.5), 1.75, 2.33, -0.35, 0, -0.2, 0);
      put(s, lens(C.mint), 3.55, 1.35, 1.0, 0, -0.35, 0, 0.82);
      put(s, note("Get named", "star", C.hit, 1.6), 3.55, 3.4, 0.2, 0, -0.3, 0.05, 0.95);
      put(s, mug(), -0.35, 0, 1.45, 0, 2.6, 0, 0.72);
      put(s, plant(), 4.5, 0, -1.7, 0, 0, 0, 1.05);
    },
  },
  questions: {
    title: ["Which", "questions", "to track"],
    size: 100,
    sub: "Pick the ones real buyers ask",
    bg: 1,
    make(s) {
      const q = (t, on, c) =>
        bubble(
          2.35,
          0.72,
          (x, w, h) => {
            x.fillStyle = c;
            x.fillRect(0, 0, w, h);
            const f = c == C.white ? C.deep : "#fff";
            R(x, 48, h / 2 - 44, 88, 88, 24, on ? C.hit : "#cfe2e0");
            on && tick(x, 92, h / 2, 1.8);
            W(x, t, 170, h / 2 + 3, 56, f, 680);
          },
          c,
        );
      put(s, q("Best dentist for kids?", 1, C.white), 1.6, 3.35, -0.2, 0, -0.12, 0, 1.12);
      put(s, q("Who does tax returns?", 1, C.ink), 2.55, 2.4, 0.25, 0, -0.2, 0, 1.12);
      put(s, q("How do teeth grow?", 0, C.white), 1.2, 1.5, 0.6, 0, 0.05, 0, 1.06);
      put(s, q("Which school is near?", 1, C.white), 2.7, 0.68, 1.1, 0, -0.22, 0, 1.05);
      put(s, lens(), 3.65, 3.45, 0.6, 0, -0.35, 0.1, 0.56);
      put(s, pencil(), 3.98, 1.3, 0.4, 0.1, 0, -0.35, 0.95);
    },
  },
  faq: {
    title: ["FAQ answers", "AI can quote"],
    size: 84,
    sub: "Short, true and easy to lift",
    bg: 2,
    make(s) {
      put(
        s,
        lap((x, w, h) => {
          W(x, "Questions people ask", 120, 176, 72, C.deep, 780);
          const it = ["How much does it cost?", "Do I need an appointment?", "Where are you?"];
          R(x, 110, 250, 1500, 360, 34, C.hit);
          R(x, 120, 260, 1480, 340, 28, "#fff3ea");
          W(x, it[0], 170, 326, 54, "#8f3d12", 740);
          [1240, 1300, 900].forEach((q, i) => bar(x, 170, 398 + i * 56, q, "#f2c3a3", 24));
          [1, 2].forEach((i) => {
            R(x, 120, 656 + (i - 1) * 180, 1480, 140, 28, "#fff");
            W(x, it[i], 170, 728 + (i - 1) * 180, 52, C.ink, 640);
            L(
              x,
              [
                [1500, 712 + (i - 1) * 180],
                [1522, 736 + (i - 1) * 180],
                [1544, 712 + (i - 1) * 180],
              ],
              C.ink,
              10,
            );
          });
        }),
        1.75,
        0,
        -0.1,
        0,
        -0.36,
        0,
        1.12,
      );
      put(
        s,
        badge((x) => {
          x.fillStyle = "#fff";
          for (const a of [62, 162]) {
            x.beginPath();
            x.roundRect(a, 96, 76, 76, 24);
            x.fill();
            x.beginPath();
            x.moveTo(a + 76, 130);
            x.quadraticCurveTo(a + 80, 205, a + 18, 218);
            x.lineTo(a + 14, 190);
            x.quadraticCurveTo(a + 44, 180, a + 42, 150);
            x.fill();
          }
        }, C.hit),
        -0.35,
        2.75,
        0.7,
        0,
        0.2,
        -0.08,
        1.15,
      );
      put(
        s,
        note("Quoted word for word", "tick", C.ink, 2.25),
        0.15,
        0.62,
        1.75,
        -0.04,
        0.22,
        -0.02,
        0.86,
      );
      put(s, plant(), 4.75, 0, -2.7, 0, 0, 0, 1.15);
    },
  },
  blocking: {
    title: ["Is your website", "blocking AI?"],
    size: 80,
    sub: "robots.txt in plain words",
    bg: 0,
    make(s) {
      put(
        s,
        win(2.7, 2.15, (x, w, h) => {
          W(x, "robots.txt", 70, 160, 70, C.deep, 780);
          [
            ["Search robot", 1],
            ["AI assistant", 0],
            ["Other robot", 1],
          ].forEach(([t, on], i) => {
            const y = 230 + i * 200;
            R(x, 60, y, w - 120, 164, 28, on ? "#eaf5f3" : "#fdeceb");
            O(x, 136, y + 82, 42, on ? C.ink : "#b3261e");
            on ? tick(x, 136, y + 82, 1.7) : cross(x, 136, y + 82, 1.6);
            W(x, t, 206, y + 60, 54, on ? C.deep : "#8c1d18", 720);
            W(x, on ? "Allowed" : "Blocked", 206, y + 118, 42, on ? "#3c575d" : "#8c1d18", 560);
          });
        }),
        2.75,
        1.85,
        -0.6,
        0,
        -0.24,
        0,
        1.3,
      );
      put(s, robot(C.hit, "#fff1c9"), 0.35, 0, 1.1, 0, 0.35, 0, 1.2);
      const g = new T.Group();
      [0, 1, 2, 3, 4].forEach((i) =>
        g.add(box(0.36, 0.17, 0.1, 0.03, mat(i % 2 ? "#fff" : "#b3261e"), -0.72 + i * 0.36, 0, 0)),
      );
      g.add(box(0.1, 0.95, 0.1, 0.03, mat(C.ink), -0.98, -0.35, 0));
      put(s, g, 0.62, 0.95, 2.0, 0, 0.1, 0, 0.95);
      put(s, mug(), 3.72, 0, 1.3, 0, -0.5, 0, 0.76);
    },
  },
  visits: {
    title: ["See visits", "from ChatGPT"],
    size: 84,
    sub: "In your own Google Analytics",
    bg: 1,
    make(s) {
      put(
        s,
        lap((x, w, h) => {
          R(x, 0, 92, 260, h, 0, C.ink);
          [0, 1, 2, 3, 4].forEach((i) =>
            bar(x, 40, 170 + i * 76, i == 1 ? 180 : 140, i == 1 ? C.hit : "#2b6470", 24),
          );
          W(x, "Visits by source", 320, 176, 64, C.deep, 780);
          R(x, 310, 240, 840, 520, 32, "#fff");
          [
            [
              "#cfe2e0",
              [
                [350, 520],
                [500, 470],
                [650, 500],
                [800, 440],
                [950, 460],
                [1110, 420],
              ],
            ],
            [
              C.hit,
              [
                [350, 700],
                [500, 690],
                [650, 650],
                [800, 620],
                [950, 540],
                [1110, 470],
              ],
            ],
          ].forEach(([c, p]) => L(x, p, c, 16));
          O(x, 1110, 470, 20, C.hit);
          R(x, 1190, 240, 430, 520, 32, "#fff");
          [
            ["AI assistants", C.hit, 300],
            ["Search", "#5f8d92", 330],
            ["Direct", "#cfe2e0", 220],
          ].forEach(([t, c, q], i) => {
            W(x, t, 1226, 300 + i * 156, 44, C.ink, 660);
            bar(x, 1226, 340 + i * 156, q, c, 34);
          });
          [0, 1, 2].forEach((i) => {
            R(x, 310 + i * 446, 800, 420, 190, 28, i == 0 ? "#fff3ea" : "#fff");
            bar(x, 344 + i * 446, 850, 240, i == 0 ? C.hit : "#9fc3c0", 30);
            bar(x, 344 + i * 446, 910, 320);
          });
        }),
        1.75,
        0,
        -0.1,
        0,
        -0.36,
        0,
        1.12,
      );
      put(
        s,
        bubble(
          1.75,
          0.78,
          (x, w, h) => {
            x.fillStyle = C.ink;
            x.fillRect(0, 0, w, h);
            star(x, 104, h / 2, 46, C.peach);
            W(x, "From an", 180, h / 2 - 32, 50, "#cfe2e0", 560);
            W(x, "AI assistant", 180, h / 2 + 30, 60, "#fff", 760);
          },
          C.ink,
        ),
        -0.2,
        2.85,
        0.6,
        0,
        0.2,
        -0.03,
        1.0,
      );
      const ar = new T.Shape();
      [
        [0, 0.42],
        [0.34, 0.08],
        [0.13, 0.08],
        [0.13, -0.4],
        [-0.13, -0.4],
        [-0.13, 0.08],
        [-0.34, 0.08],
      ].forEach((p, i) => (i ? ar.lineTo(...p) : ar.moveTo(...p)));
      ar.closePath();
      const o = slab(ar, 0.14, mat(C.hit, { clearcoat: 1 }), 0.05);
      put(s, o, 0.02, 1.05, 1.55, 0, 0.25, -0.95, 0.95);
      put(s, mug(C.white), 3.72, 0, 1.5, 0, -0.5, 0, 0.76);
    },
  },
  score: {
    title: ["How to read", "your score"],
    size: 90,
    sub: "What the confidence band means",
    bg: 2,
    make(s) {
      const g = new T.Group(),
        A = (a, b, c, r0 = 1.25, r1 = 1.75, h = 0.26) => g.add(wedge(a, b, r0, r1, h, c));
      const P = Math.PI;
      A(P * 0.02, P * 0.3, "#d6e6e4");
      A(P * 0.32, P * 0.62, C.hit);
      A(P * 0.64, P * 0.98, "#8fcfc8");
      const nd = new T.Group();
      nd.add(
        slab(
          (() => {
            const t = new T.Shape();
            t.moveTo(-0.09, 0);
            t.lineTo(0, 1.5);
            t.lineTo(0.09, 0);
            t.closePath();
            return t;
          })(),
          0.08,
          mat(C.ink, { clearcoat: 1 }),
          0.03,
        ),
      );
      nd.position.z = 0.32;
      nd.rotation.z = -0.06 * P + 0.03;
      g.add(nd);
      const hb = mesh(
        new T.CylinderGeometry(0.24, 0.24, 0.26, 48),
        mat(C.ink, { clearcoat: 1 }),
        0,
        0,
        0.3,
      );
      hb.rotation.x = P / 2;
      g.add(hb);
      g.add(box(4.0, 0.3, 1.0, 0.12, mat(C.ink), 0, -0.42, 0.05));
      put(s, g, 2.0, 1.15, -0.1, -0.06, -0.24, 0, 1.12);
      put(s, note("Likely range", "tick", C.hit, 1.75), 3.35, 3.35, 0.4, 0, -0.3, 0.04, 0.95);
      put(s, note("Two weeks, same band", "=", C.ink, 2.3), 1.0, 0.42, 1.95, -0.04, 0.05, 0, 0.82);
      put(s, plant(), 4.65, 0, -1.9, 0, 0, 0, 1.05);
    },
  },
  offsite: {
    title: ["Where AI looks", "besides", "your website"],
    size: 70,
    sub: "Listings, reviews and articles",
    bg: 0,
    make(s) {
      const gl = new T.Group();
      gl.add(
        mesh(new T.SphereGeometry(1.12, 64, 48), mat("#bfe3de", { clearcoat: 1, roughness: 0.3 })),
      );
      for (let i = 0; i < 4; i++) {
        const m = mesh(new T.TorusGeometry(1.13, 0.022, 12, 96), mat(C.ink));
        m.rotation.y = (i * Math.PI) / 4;
        gl.add(m);
      }
      for (const y of [-0.6, 0, 0.6]) {
        const r = Math.sqrt(1.13 * 1.13 - y * y);
        const m = mesh(new T.TorusGeometry(r, 0.022, 12, 96), mat(C.ink), 0, y, 0);
        m.rotation.x = Math.PI / 2;
        gl.add(m);
      }
      put(s, gl, 2.0, 1.75, -0.3, 0.2, 0.3, 0.12, 1.15);
      put(s, pin(), 2.2, 2.72, 0.45, 0.12, 0, -0.08, 0.72);
      put(s, note("Directory", "tick", C.ink, 1.65), 0.5, 3.0, 0.75, 0, 0.22, -0.03, 0.9);
      put(s, note("Reviews", "star", C.hit, 1.6), 3.75, 2.75, 0.75, 0, -0.32, 0.04, 0.95);
      put(s, note("News article", "N", C.ink, 1.85), 0.55, 0.85, 1.35, 0, 0.2, -0.02, 0.92);
      put(s, note("Local list", "tick", C.hit, 1.65), 3.55, 0.88, 1.25, 0, -0.3, 0.03, 0.95);
    },
  },
  schema: {
    title: ["Schema AI", "can use"],
    size: 88,
    sub: "A plain checklist",
    bg: 1,
    make(s) {
      put(
        s,
        laptop(
          draw(1730, 1070, (x, w, h) => {
            x.fillStyle = "#0a2f39";
            x.fillRect(0, 0, w, h);
            R(x, 0, 0, w, 92, 0, "#0e4250");
            [C.hit, C.mint, C.grey].forEach((c, i) => O(x, 54 + i * 44, 46, 14, c));
            const ln = [
              ["{", ""],
              ['"@type":', '"LocalBusiness"'],
              ['"name":', '"Your business"'],
              ['"openingHours":', '"Mo-Sa"'],
              ['"telephone":', '"your number"'],
              ['"address":', '"your street"'],
              ["}", ""],
            ];
            x.font = "620 62px Archivo";
            ln.forEach(([a, b], i) => {
              const y = 190 + i * 124;
              W(x, String(i + 1), 60, y, 42, "#4d7f89", 560);
              const p = i == 0 || i == 6 ? 150 : 220;
              W(x, a, p, y, 62, "#a6efe8", 620);
              x.font = "620 62px Archivo";
              const q = x.measureText(a).width;
              W(x, b, p + q + 24, y, 62, "#f7b98a", 620);
            });
          }),
        ),
        1.75,
        0,
        -0.1,
        0,
        -0.36,
        0,
        1.12,
      );
      put(s, glyph("{ }", C.hit, 150), -0.25, 2.8, 0.7, 0, 0.2, -0.08, 1.2);
      const cl = card(1.75, 1.12, (x, w, h) => {
        x.fillStyle = C.white;
        x.fillRect(0, 0, w, h);
        ["Who you are", "Where you are", "When you open"].forEach((t, i) => {
          const y = 92 + i * 142;
          R(x, 48, y - 38, 76, 76, 20, i < 2 ? C.ink : C.hit);
          tick(x, 86, y, 1.5);
          W(x, t, 152, y + 2, 54, C.deep, 680);
        });
      });
      put(s, cl, 0.12, 0.82, 1.7, -0.04, 0.24, -0.02, 0.95);
      put(s, mug(), 3.72, 0, 1.5, 0, -0.5, 0, 0.76);
    },
  },
  voice: {
    title: ["Share", "of voice"],
    size: 112,
    sub: "How much of the answer is yours",
    bg: 2,
    make(s) {
      const g = new T.Group(),
        P = Math.PI,
        q = (a, b, c, d = 0) => {
          const o = wedge(a, b, 0.72, 1.6, 0.42, c),
            m = (a + b) / 2;
          o.position.set(Math.cos(m) * d, Math.sin(m) * d, d * 0.5);
          g.add(o);
        };
      q(P * 0.02, P * 0.5, C.hit, 0.3);
      q(P * 0.52, P * 1.1, C.ink);
      q(P * 1.12, P * 1.62, "#8fcfc8");
      q(P * 1.64, P * 1.98, "#d6e6e4");
      put(s, g, 1.75, 1.88, -0.1, -0.22, -0.32, 0, 1.06);
      put(s, note("Your business", "tick", C.hit, 1.95), 3.55, 3.3, 0.75, 0, -0.32, 0.04, 0.95);
      put(s, note("Competitor A", "A", C.ink, 1.8), 0.0, 3.0, 0.7, 0, 0.2, -0.03, 0.86);
      put(s, note("Competitor B", "B", "#4fa59d", 1.8), 0.35, 0.55, 1.55, -0.03, 0.18, -0.02, 0.86);
      put(s, plant(), 4.4, 0, -1.2, 0, 0, 0, 1.05);
    },
  },
  guard: {
    title: ["No invented", "numbers"],
    size: 88,
    sub: "How Kyro's fact guard works",
    bg: 0,
    make(s) {
      put(
        s,
        sheet(2.5, 3.3, (x, w, h) => {
          W(x, "Draft page", 70, 90, 84, C.deep, 780);
          [860, 900, 760].forEach((q, i) => bar(x, 70, 190 + i * 58, q, "#cfe2e0", 26));
          R(x, 60, 390, w - 120, 190, 28, "#fff3ea");
          x.setLineDash([22, 16]);
          x.strokeStyle = C.hit;
          x.lineWidth = 8;
          x.beginPath();
          x.roundRect(60, 390, w - 120, 190, 28);
          x.stroke();
          x.setLineDash([]);
          W(x, "[ADD VERIFIED STAT]", 110, 488, 68, "#8f3d12", 760);
          [880, 820, 900, 600].forEach((q, i) => bar(x, 70, 650 + i * 58, q, "#cfe2e0", 26));
          R(x, 70, 920, w - 140, 130, 28, "#eaf5f3");
          O(x, 140, 985, 38, C.ink);
          tick(x, 140, 985, 1.6);
          W(x, "Fact with its source", 206, 988, 56, C.deep, 680);
        }),
        1.3,
        1.8,
        -0.35,
        -0.06,
        0.2,
        0,
        1.06,
      );
      put(s, shield(), 3.45, 1.95, 0.55, 0, -0.3, 0, 1.05);
      put(s, mug(C.ink), 0.05, 0, 1.6, 0, 2.7, 0, 0.7);
    },
  },
  zero: {
    title: ["Zero-click", "search"],
    size: 96,
    sub: "When customers never open your site",
    bg: 1,
    make(s) {
      put(
        s,
        ph((x, w, h) => {
          R(x, 50, 130, 650, 110, 55, "#fff");
          O(x, 110, 185, 18, C.grey);
          W(x, "clinic opening hours", 150, 188, 44, C.ink, 560);
          R(x, 50, 290, 650, 560, 34, "#fff3ea");
          star(x, 110, 360, 30, C.hit);
          W(x, "Answer", 160, 362, 52, "#8f3d12", 760);
          W(x, "Your business", 96, 470, 64, C.deep, 780);
          [520, 540, 440].forEach((q, i) => bar(x, 96, 540 + i * 50, q, "#f2c3a3", 24));
          R(x, 96, 720, 250, 84, 42, C.hit);
          W(x, "Call", 176, 764, 46, "#fff", 720);
          R(x, 370, 720, 250, 84, 42, "#fff");
          W(x, "Map", 444, 764, 46, "#8f3d12", 720);
          [0, 1, 2].forEach((i) => {
            bar(x, 60, 920 + i * 180, 420, "#b9d3d0", 26);
            bar(x, 60, 966 + i * 180, 590, "#dce9e7", 22);
            bar(x, 60, 1004 + i * 180, 500, "#dce9e7", 22);
          });
        }),
        2.1,
        1.82,
        0.1,
        -0.03,
        -0.28,
        0.02,
        1.15,
      );
      const c = new T.Shape();
      [
        [0, 0.8],
        [0.56, 0.16],
        [0.27, 0.14],
        [0.44, -0.24],
        [0.25, -0.33],
        [0.09, 0.05],
        [-0.12, -0.14],
      ].forEach((p, i) => (i ? c.lineTo(...p) : c.moveTo(...p)));
      c.closePath();
      const cu = slab(c, 0.16, mat(C.ink, { clearcoat: 1, roughness: 0.25 }), 0.05);
      put(s, cu, 0.22, 0.95, 1.35, 0, 0.25, 0.25, 1.3);
      put(s, note("Answer read", "tick", C.hit, 1.7), 0.35, 3.0, 0.75, 0, 0.2, -0.03, 0.95);
      put(s, note("No visit", "x", C.ink, 1.5), 3.75, 2.6, 0.85, 0, -0.34, 0.04, 0.95);
      put(s, plant(), 4.15, 0, -0.9, 0, 0, 0, 1.0);
    },
  },
  connect: {
    title: ["Connect", "your Google", "data"],
    size: 78,
    sub: "What AI traffic can and cannot show",
    bg: 2,
    make(s) {
      const pn = (t, c, k) =>
        win(2.0, 1.6, (x, w, h) => {
          W(x, t, 56, 150, 60, C.deep, 780);
          if (k)
            [150, 230, 190, 300, 260, 360].forEach((q, i) =>
              R(x, 64 + i * 124, 590 - q, 84, q, 16, i == 5 ? c : "#b9dcd7"),
            );
          else {
            L(
              x,
              [
                [64, 520],
                [200, 440],
                [330, 470],
                [470, 350],
                [600, 380],
                [770, 240],
              ],
              c,
              18,
            );
            O(x, 770, 240, 22, c);
          }
          bar(x, 60, 620, 680, "#d6e6e4", 14);
        });
      put(s, pn("Search Console", C.hit, 0), 0.85, 2.75, -0.3, 0, 0.18, 0, 1.0);
      put(s, pn("Analytics", C.hit, 1), 3.45, 2.9, -0.5, 0, -0.26, 0, 1.05);
      const hub = new T.Group();
      hub.add(box(1.5, 0.55, 1.1, 0.16, mat(C.ink, { clearcoat: 1 }), 0, 0.3, 0));
      const f = face(
        1.2,
        0.34,
        0.06,
        draw(500, 140, (x) => {
          x.fillStyle = C.ink;
          x.fillRect(0, 0, 500, 140);
          x.font = "800 92px Archivo";
          W(x, "Kyro", 250 - x.measureText("Kyro").width / 2, 74, 92, "#fff", 800);
        }),
      );
      f.position.set(0, 0.3, 0.556);
      hub.add(f);
      put(s, hub, 2.05, 0, 1.2, 0, -0.08, 0, 1.15);
      const tube = (a, b, c) =>
        s.add(
          mesh(
            new T.TubeGeometry(
              new T.CatmullRomCurve3([a, b].flat().map((p) => new T.Vector3(...p))),
              64,
              0.05,
              16,
            ),
            mat(c, { clearcoat: 1 }),
          ),
        );
      tube(
        [
          [0.7, 1.95, -0.25],
          [0.62, 1.2, 0.2],
        ],
        [
          [0.85, 0.45, 0.9],
          [1.3, 0.36, 1.15],
        ],
        C.hit,
      );
      tube(
        [
          [3.5, 2.05, -0.45],
          [3.65, 1.2, 0.1],
        ],
        [
          [3.35, 0.45, 0.85],
          [2.8, 0.36, 1.2],
        ],
        C.mint,
      );
      put(s, mug(), 3.72, 0, 1.3, 0, -0.4, 0, 0.72);
    },
  },
  llms: {
    title: ["Do you need", "llms.txt?"],
    size: 88,
    sub: "What we know so far",
    bg: 0,
    make(s) {
      put(
        s,
        sheet(2.35, 3.1, (x, w, h) => {
          W(x, "llms.txt", 70, 100, 110, C.deep, 800);
          R(x, 70, 190, 260, 16, 8, C.hit);
          [
            [1, 520],
            [0, 760],
            [0, 680],
            [1, 460],
            [0, 720],
            [0, 780],
            [0, 560],
            [1, 500],
            [0, 700],
          ].forEach(([a, q], i) =>
            bar(x, a ? 70 : 120, 270 + i * 88, q, a ? "#5f8d92" : "#cfe2e0", a ? 34 : 26),
          );
        }),
        2.95,
        1.7,
        -0.45,
        -0.06,
        -0.24,
        0,
        1.1,
      );
      put(s, robot(C.ink, "#bff0ea"), 1.0, 0, 0.85, 0, 0.45, 0, 1.35);
      const q = bubble(
        0.95,
        0.78,
        (x, w, h) => {
          x.fillStyle = C.hit;
          x.fillRect(0, 0, w, h);
          x.font = "850 220px Archivo";
          W(x, "?", w / 2 - x.measureText("?").width / 2, h / 2 + 8, 220, "#fff", 850);
        },
        C.hit,
      );
      put(s, q, 1.05, 2.95, 0.7, 0, 0.12, -0.03, 1.05);
      put(s, plant(), 4.7, 0, -1.6, 0, 0, 0, 0.95);
      put(s, mug(C.white), 3.72, 0, 1.4, 0, -0.5, 0, 0.72);
    },
  },
  ready: {
    title: ["Is your page", "ready for AI?"],
    size: 80,
    sub: "What Kyro checks first",
    bg: 1,
    make(s) {
      put(
        s,
        win(3.1, 2.35, (x, w, h) => {
          R(x, 60, 130, 540, 330, 28, "#cfe2e0");
          O(x, 200, 250, 46, "#fff");
          x.fillStyle = "#8fcfc8";
          x.beginPath();
          x.moveTo(90, 440);
          x.lineTo(280, 300);
          x.lineTo(400, 390);
          x.lineTo(480, 330);
          x.lineTo(580, 440);
          x.fill();
          W(x, "Your page", 650, 180, 76, C.deep, 780);
          [520, 560, 440, 500].forEach((q, i) => bar(x, 650, 250 + i * 56, q, "#cfe2e0", 26));
          [0, 1, 2].forEach((i) => {
            R(x, 60 + i * 400, 520, 370, 380, 28, "#eaf5f3");
            bar(x, 96 + i * 400, 570, 220, "#9fc3c0", 28);
            [290, 300, 250, 280].forEach((q, k) =>
              bar(x, 96 + i * 400, 630 + k * 52, q, "#cfe2e0", 22),
            );
          });
        }),
        2.0,
        2.05,
        -0.6,
        -0.03,
        -0.2,
        0,
        1.24,
      );
      put(s, lens(), 2.35, 1.75, 1.0, 0, -0.2, 0, 1.1);
      put(s, note("Can be read", "tick", C.ink, 1.75), 0.1, 2.7, 0.6, 0, 0.18, -0.03, 0.9);
      put(s, note("Clear facts", "tick", C.ink, 1.7), 0.2, 0.85, 1.45, -0.03, 0.2, -0.02, 0.92);
      put(s, note("Missing hours", "!", C.hit, 1.9), 3.55, 3.72, 0.4, 0, -0.32, 0.04, 0.86);
    },
  },
};
