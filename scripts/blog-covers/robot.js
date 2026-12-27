import { T, mesh, box, metal } from "./lib.js";
const m = (c, o = {}) =>
  new T.MeshStandardMaterial({ color: c, roughness: 0.72, metalness: 0, ...o });
const glow = (c, i = 1) =>
  new T.MeshBasicMaterial({ color: new T.Color(c).multiplyScalar(i), toneMapped: true });
const cyl = (a, b, h, mt, x = 0, y = 0, z = 0, n = 40) =>
  mesh(new T.CylinderGeometry(a, b, h, n), mt, x, y, z);
const ball = (r, mt, x = 0, y = 0, z = 0) => mesh(new T.SphereGeometry(r, 40, 28), mt, x, y, z);
export const robot = (c = "#0f5563", eye = "#ffd9a0") => {
  const g = new T.Group(),
    M = m(c, { roughness: 0.35 }),
    k = m("#07242b", { roughness: 0.25 });
  g.add(box(0.62, 0.48, 0.46, 0.14, M, 0, 1.04, 0));
  g.add(box(0.5, 0.3, 0.05, 0.1, k, 0, 1.04, 0.225));
  for (const s of [-1, 1]) {
    const e = ball(0.052, glow(eye, 1.3), s * 0.12, 1.05, 0.25);
    e.scale.z = 0.4;
    g.add(e);
    g.add(cyl(0.07, 0.07, 0.06, m("#cfe0de"), s * 0.335, 1.04, 0).rotateZ(Math.PI / 2));
    const a = mesh(new T.CapsuleGeometry(0.055, 0.24, 8, 20), M, s * 0.33, 0.56, 0.04);
    a.rotation.z = s * 0.28;
    g.add(a);
    g.add(cyl(0.11, 0.13, 0.12, k, s * 0.14, 0.1, 0.02));
    g.add(cyl(0.05, 0.05, 0.16, k, s * 0.14, 0.2, 0));
  }
  g.add(box(0.48, 0.46, 0.36, 0.12, M, 0, 0.52, 0));
  g.add(cyl(0.07, 0.07, 0.02, m("#cfe0de"), 0, 0.56, 0.185).rotateX(Math.PI / 2));
  g.add(cyl(0.05, 0.05, 0.06, k, 0, 0.78, 0));
  g.add(cyl(0.012, 0.012, 0.16, k, 0, 1.36, 0));
  g.add(ball(0.045, glow(eye, 1.1), 0, 1.46, 0));
  return g;
};
