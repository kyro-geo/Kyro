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
export const scenes = {
  geo: {
    title: ["What is GEO?"],
    sub: "Be one of the names in the answer",
    make(s) {
      const scr = draw(1730, 1070, (x, w, h) => {
        x.fillStyle = "#f4fbfa";
        x.fillRect(0, 0, w, h);
        R(x, 0, 0, w, 92, 0, "#e2f1ef");
        [C.hit, C.mint, C.grey].forEach((c, i) => O(x, 54 + i * 44, 46, 14, c));
        R(x, w / 2 - 330, 22, 660, 48, 24, "#fff");
        R(x, 0, 92, 300, h, 0, "#eaf5f3");
        R(x, 36, 130, 228, 54, 16, C.ink);
        for (let i = 0; i < 5; i++)
          R(x, 36, 222 + i * 62, [200, 160, 220, 140, 180][i], 20, 10, "#bfd8d6");
        R(x, 820, 136, 840, 112, 40, C.ink);
        W(x, "Who is a good dentist near me?", 868, 193, 47, "#fff", 600);
        O(x, 378, 318, 34, C.hit);
        star(x, 378, 318, 24, "#fff");
        R(x, 440, 288, 1080, 24, 12, "#c7dcda");
        R(x, 440, 330, 820, 24, 12, "#c7dcda");
        [
          ["Clinic one", C.grey],
          ["Your business", C.hit],
          ["Clinic two", C.grey],
        ].forEach(([t, c], i) => {
          const y = 396 + i * 204,
            on = i == 1;
          if (on) R(x, 428, y - 10, 1244, 188, 34, C.hit);
          R(x, 438, y, 1224, 168, 26, on ? "#fff3ea" : "#fff");
          R(x, 470, y + 32, 104, 104, 26, on ? C.hit : "#cfe2e0");
          on ? tick(x, 522, y + 84, 2) : O(x, 522, y + 84, 24, "#fff");
          W(x, t, 612, y + 58, 46, on ? "#8f3d12" : C.ink, on ? 750 : 600);
          R(x, 612, y + 98, on ? 760 : 620, 20, 10, on ? "#f2c3a3" : "#d6e6e4");
          R(x, 612, y + 128, on ? 520 : 430, 16, 8, on ? "#f7d8c3" : "#e2eeec");
        });
      });
      put(s, laptop(scr), 1.75, 0, -0.1, 0, -0.36, 0, 1.12);
      put(
        s,
        card(1.75, 0.82, (x, w, h) => {
          x.fillStyle = C.white;
          x.fillRect(0, 0, w, h);
          O(x, 92, h / 2, 48, C.hit);
          tick(x, 92, h / 2, 2);
          W(x, "You are named", 168, h / 2 - 30, 58, C.deep, 720);
          R(x, 168, h / 2 + 18, 390, 20, 10, "#cfe2e0");
          R(x, 168, h / 2 + 52, 280, 20, 10, "#cfe2e0");
        }),
        -0.15,
        0.62,
        1.75,
        -0.04,
        0.24,
        -0.03,
        0.92,
      );
      put(
        s,
        badge((x) => {
          x.fillStyle = "#fff";
          x.beginPath();
          x.roundRect(55, 70, 190, 125, 38);
          x.fill();
          x.beginPath();
          x.moveTo(95, 180);
          x.lineTo(95, 242);
          x.lineTo(155, 186);
          x.fill();
          [105, 150, 195].forEach((a) => O(x, a, 132, 13, C.ink));
        }, C.ink),
        -0.35,
        2.9,
        0.6,
        0,
        0.2,
        -0.08,
        1.1,
      );
      put(s, mug(), 3.95, 0, 1.55, 0, -0.5, 0, 0.78);
      put(s, plant(), 4.75, 0, -2.7, 0, 0, 0, 1.15);
    },
  },
  checklist: {
    title: ["The GEO", "checklist"],
    sub: "15 checks, in the right order",
    make(s) {
      const g = new T.Group();
      g.add(slab(rr(2.7, 3.7, 0.16), 0.09, mat("#a9663b", { roughness: 0.6 }), 0.03));
      const paper = face(
        2.42,
        3.3,
        0.05,
        draw(1210, 1650, (x, w, h) => {
          x.fillStyle = "#fdfffe";
          x.fillRect(0, 0, w, h);
          W(x, "Website checks", 90, 170, 92, C.deep, 780);
          R(x, 90, 240, 330, 16, 8, C.hit);
          [
            "Robots can read it",
            "Clear who you are",
            "Questions answered",
            "Facts with proof",
            "Listed elsewhere",
          ].forEach((t, i) => {
            const y = 370 + i * 232,
              d = i < 4;
            R(x, 90, y - 52, 104, 104, 26, d ? C.ink : C.hit);
            if (d) tick(x, 142, y, 1.9);
            else R(x, 102, y - 40, 80, 80, 18, "#fff");
            W(x, t, 240, y - 14, 66, d ? C.deep : "#8f3d12", 640);
            R(x, 240, y + 36, [560, 480, 620, 430, 520][i], 16, 8, "#d6e6e4");
          });
        }),
      );
      paper.position.set(0, -0.08, 0.1);
      const ps = slab(rr(2.42, 3.3, 0.05), 0.01, mat("#fff"), 0.004);
      ps.position.set(0, -0.08, 0.074);
      g.add(ps, paper);
      const clip = box(1.05, 0.34, 0.16, 0.07, metal("#d5dcde"), 0, 1.74, 0.14);
      g.add(clip);
      const ring = mesh(new T.TorusGeometry(0.15, 0.045, 16, 40), metal("#d5dcde"), 0, 1.95, 0.12);
      g.add(ring);
      put(s, g, 1.55, 1.93, 0.1, -0.16, -0.3, 0, 1.0);
      put(s, pencil(), 3.35, 1.3, 1.35, 0.12, 0, -0.5, 1.05);
      put(s, plant(), 4.1, 0, -1.1, 0, 0.4, 0, 1.12);
      put(
        s,
        card(
          1.5,
          0.98,
          (x, w, h) => {
            x.fillStyle = C.ink;
            x.fillRect(0, 0, w, h);
            W(x, "Next to fix", 56, 82, 56, "#fff", 700);
            [
              [0.8, C.mint],
              [0.55, C.mint],
              [0.32, C.hit],
            ].forEach(([p, c], i) => {
              R(x, 56, 150 + i * 72, 518, 30, 15, "#2b6470");
              R(x, 56, 150 + i * 72, 518 * p, 30, 15, c);
            });
          },
          { c: C.ink },
        ),
        -0.42,
        0.72,
        1.75,
        -0.05,
        0.3,
        -0.03,
        0.9,
      );
      put(s, mug(C.ink, C.hit), 3.3, 0, 2.35, 0, -0.7, 0, 0.74);
    },
  },
  local: {
    title: ["Get found", "in your city"],
    sub: "AI search for local businesses",
    make(s) {
      const plate = slab(rr(6, 4.4, 0.3), 0.16, mat("#e9f4f2"), 0.05);
      plate.rotation.x = -Math.PI / 2;
      const map = face(
        5.9,
        4.3,
        0.26,
        draw(2360, 1720, (x, w, h) => {
          x.fillStyle = "#f6fbfa";
          x.fillRect(0, 0, w, h);
          const col = ["#d3e8e4", "#bcdcd6", "#c9e2de"];
          for (let i = 0; i < 7; i++)
            for (let j = 0; j < 5; j++)
              R(
                x,
                i * 350 - 20,
                j * 360 - 30,
                300,
                300,
                26,
                (i * 3 + j) % 7 == 2 ? "#8fcfa9" : col[(i + j * 2) % 3],
              );
          L(
            x,
            [
              [-20, 1010],
              [900, 1010],
              [1500, 600],
              [2400, 600],
            ],
            "#fff",
            84,
          );
          L(
            x,
            [
              [700, -20],
              [700, 1800],
            ],
            "#fff",
            60,
          );
        }),
      );
      map.rotation.x = -Math.PI / 2;
      map.position.y = 0.131;
      const g = new T.Group();
      g.add(plate, map);
      [
        [-2.2, -1.4, 0.7, 0.7, 0.55],
        [-1.2, -1.5, 0.6, 0.6, 0.95],
        [1.9, -1.5, 0.8, 0.6, 1.15],
        [2.4, -0.3, 0.6, 0.7, 0.6],
        [-2.3, 0.2, 0.6, 0.7, 0.7],
        [-2.2, 1.4, 0.8, 0.6, 0.45],
        [0.3, 1.55, 0.9, 0.6, 0.4],
        [2.3, 1.4, 0.7, 0.7, 0.75],
        [0.2, -1.55, 0.6, 0.6, 0.6],
      ].forEach(([x, z, w, d, h], i) => {
        g.add(box(w, h, d, 0.05, mat([C.white, C.mint, "#c9e2df"][i % 3]), x, 0.13 + h / 2, z));
      });
      const sh = shop();
      sh.position.set(0.8, 0.13, -0.05);
      sh.rotation.y = -0.12;
      sh.scale.setScalar(0.92);
      g.add(sh);
      const p = pin();
      p.position.set(0.8, 1.72, -0.05);
      p.scale.setScalar(0.95);
      g.add(p);
      [
        [-1.2, -1.5, 1.13],
        [2.3, 1.4, 0.93],
        [-2.3, 0.2, 0.88],
      ].forEach(([x, z, y]) => {
        const q = pin(C.ink);
        q.position.set(x, y, z);
        q.scale.setScalar(0.4);
        g.add(q);
      });
      put(s, g, 1.95, 0.05, -0.2, 0, -0.42, 0, 0.9);
      put(
        s,
        card(1.75, 0.86, (x, w, h) => {
          x.fillStyle = C.white;
          x.fillRect(0, 0, w, h);
          W(x, "Your business", 56, 84, 62, C.deep, 740);
          R(x, 56, 140, 238, 72, 36, C.hit);
          W(x, "Near you", 84, 178, 42, "#fff", 680);
          R(x, 56, 246, 430, 20, 10, "#cfe2e0");
          R(x, 56, 284, 300, 20, 10, "#cfe2e0");
        }),
        3.15,
        3.0,
        0.2,
        0,
        -0.3,
        0.04,
        0.88,
      );
    },
    cam(c) {
      c.position.set(0, 5.4, 11);
      c.lookAt(0, 1.15, 0);
    },
    shift: 15,
  },
};
