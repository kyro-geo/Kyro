"use client";

import { useEffect, useRef } from "react";

import styles from "./landing.module.css";
import { QUESTIONS, SAMPLE } from "./sample";

type Point = [number, number];
type Pair = [string, string];
type Look = { top: string; left: Pair; right: Pair; mark: string; flat: string; rim: string };

const LIGHT = {
  plate: "#a9d3d1",
  edge: ["#86b8b8", "#6fa4a6"] as Pair,
  flat: "#eaf6f4",
  rim: "#8fbcbc",
  top: "#0f5f6e",
  left: ["#0a4956", "#06343e"] as Pair,
  right: ["#083d48", "#042931"] as Pair,
  mark: "#ffffff",
  shade: "rgb(4 52 62 / 26%)",
  text: "#0b4450",
};
const DARK: typeof LIGHT = {
  plate: "#1b525c",
  edge: ["#123f48", "#0c313a"],
  flat: "#2a6974",
  rim: "#103b44",
  top: "#a6efe8",
  left: ["#74c4be", "#4a9490"],
  right: ["#5fb0ab", "#3a7f7c"],
  mark: "#07323a",
  shade: "rgb(0 10 14 / 42%)",
  text: "#d5f3f0",
};
/** The block under the pointer. */
const LIT: Look = {
  top: "#ffd057",
  left: ["#e9a92c", "#c07f12"],
  right: ["#d8961d", "#a96c0b"],
  mark: "#3a2500",
  flat: "#ffd977",
  rim: "#cf962c",
};
const ENGINES = SAMPLE.length;
const HIGH = 1.02;
const FONT = "600 22px 'Archivo Variable', system-ui, sans-serif";

const mix = (a: string, b: string, t: number) => {
  if (t <= 0) return a;
  const part = (hex: string, i: number) => parseInt(hex.slice(i, i + 2), 16);
  return `rgb(${[1, 3, 5].map((i) => Math.round(part(a, i) + (part(b, i) - part(a, i)) * t)).join()})`;
};
const mixPair = (a: Pair, b: Pair, t: number): Pair => [mix(a[0], b[0], t), mix(a[1], b[1], t)];

function inside([px, py]: Point, shape: Point[]) {
  let on = false;
  shape.forEach(([x, y], i) => {
    const [u, v] = shape.at(i - 1)!;
    if (y > py !== v > py && px < ((u - x) * (py - y)) / (v - y) + x) on = !on;
  });
  return on;
}

/**
 * The signature of the landing page: six questions by four engines. A raised block is an answer
 * that names the business. It is drawn as shapes at the full resolution of the screen, so it stays
 * sharp while it turns a few degrees towards the pointer.
 */
export function Board() {
  const ref = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const canvas = ref.current!;
    const pen = canvas.getContext("2d");
    if (!pen || !("ResizeObserver" in window)) return;
    return start(canvas, pen);
  }, []);
  const named = SAMPLE.reduce((sum, e) => sum + e.named.filter(Boolean).length, 0);
  return (
    <div className={styles.stage}>
      <canvas
        ref={ref}
        role="img"
        aria-label={`Sample board: ${QUESTIONS} questions by ${ENGINES} assistants. ${named} of the ${QUESTIONS * ENGINES} answers name the business.`}
      />
    </div>
  );
}

function start(canvas: HTMLCanvasElement, pen: CanvasRenderingContext2D) {
  const off = new AbortController();
  const calm = matchMedia("(prefers-reduced-motion: reduce)");
  const lit: number[] = Array(QUESTIONS * ENGINES).fill(0);
  let zones: { tile: number; shapes: Point[][] }[] = [];
  const shadow = document.createElement("canvas"); // The soft shadow on the ground, drawn once.
  let shadowKey = "";
  const tilt = { x: 0, y: 0, toX: 0, toY: 0 };
  let over = -1;
  let mouse: Point | null = null;
  let [W, H] = [0, 0];
  let seen = false;
  let began = 0;
  let frame = 0;

  const ask = () => {
    frame ||= requestAnimationFrame(draw);
  };

  function draw(time: number) {
    frame = 0;
    if (!seen || !W || !H) return;
    began ||= time;
    const now = calm.matches ? 9 : (time - began) / 1000;
    const look = getComputedStyle(document.documentElement).colorScheme === "dark" ? DARK : LIGHT;
    tilt.x += (tilt.toX - tilt.x) * 0.09;
    tilt.y += (tilt.toY - tilt.y) * 0.09;
    let busy = Math.abs(tilt.toX - tilt.x) + Math.abs(tilt.toY - tilt.y) > 0.002;

    // Questions run along x, engines along z, and y is up.
    const yaw = -0.95 + tilt.x * 0.12;
    const tip = 0.72 - tilt.y * 0.08;
    const raw = (x: number, y: number, z: number): Point => {
      const [a, b] = [x - QUESTIONS / 2, z - ENGINES / 2];
      return [
        a * Math.cos(yaw) - b * Math.sin(yaw),
        -a * Math.sin(tip) * Math.sin(yaw) + y * Math.cos(tip) - b * Math.sin(tip) * Math.cos(yaw),
      ];
    };
    const ends = [
      raw(-0.75, -0.3, -0.15),
      raw(QUESTIONS + 0.15, -0.3, -0.15),
      raw(-0.75, -0.3, ENGINES + 0.15),
      raw(QUESTIONS + 0.15, -0.3, ENGINES + 0.15),
      raw(QUESTIONS, HIGH, 0),
      raw(0, HIGH, ENGINES),
    ];
    const [x0, x1] = [Math.min(...ends.map((p) => p[0])), Math.max(...ends.map((p) => p[0]))];
    const [y0, y1] = [Math.min(...ends.map((p) => p[1])), Math.max(...ends.map((p) => p[1]))];
    const k = Math.min((W - 40) / (x1 - x0), (H - 34) / (y1 - y0));
    const at = (x: number, y: number, z: number): Point => {
      const [u, v] = raw(x, y, z);
      return [W / 2 + (u - (x0 + x1) / 2) * k, H / 2 - (v - (y0 + y1) / 2) * k];
    };

    const path = (on: CanvasRenderingContext2D, shape: Point[]) => {
      shape.forEach((p, i) => (i ? on.lineTo(...p) : on.moveTo(...p)));
      on.closePath();
    };
    const face = (shape: Point[], fill: string | CanvasGradient, round: number) => {
      pen.beginPath();
      path(pen, shape);
      pen.fillStyle = pen.strokeStyle = fill;
      pen.lineWidth = round;
      pen.lineJoin = "round";
      pen.fill();
      pen.stroke();
    };
    const fade = (from: number, to: number, [a, b]: Pair) => {
      const paint = pen.createLinearGradient(0, from, 0, to);
      paint.addColorStop(0, a);
      paint.addColorStop(1, b);
      return paint;
    };
    type Box = [x0: number, x1: number, z0: number, z1: number];
    const box = (b: Box, low: number, high: number, c: Pick<Look, "top" | "left" | "right">) => {
      const e = round / k / 2;
      const [l, r, n, f] = [b[0] + e, b[1] - e, b[2] + e, b[3] - e];
      const ring = (y: number): [Point, Point, Point, Point] => [
        at(l, y, n),
        at(r, y, n),
        at(r, y, f),
        at(l, y, f),
      ];
      const [top, foot] = [ring(high - e * 0.6), ring(low)];
      const left = [top[0], top[3], foot[3], foot[0]];
      const right = [top[3], top[2], foot[2], foot[3]];
      face(left, fade(top[3][1], foot[3][1], c.left), round);
      face(right, fade(top[3][1], foot[3][1], c.right), round);
      face(top, c.top, round);
      return [top, left, right];
    };
    // A shadow: the outline of a block and of the same block moved along the light.
    const cast = ([l, r, n, f]: Box, h: number, y: number): Point[] => {
      const [dx, dz] = [0.34 * h, 0.55 * h];
      return [
        at(l, y, n),
        at(r, y, n),
        at(r + dx, y, n + dz),
        at(r + dx, y, f + dz),
        at(l + dx, y, f + dz),
        at(l, y, f),
      ];
    };

    lit.forEach((value, i) => {
      const goal = i === over ? 1 : 0;
      const next =
        calm.matches || Math.abs(goal - value) < 0.02 ? goal : value + (goal - value) * 0.24;
      if (next !== goal) busy = true;
      lit[i] = next;
    });

    const d = Math.min(3, devicePixelRatio || 1);
    pen.setTransform(d, 0, 0, d, 0, 0);
    pen.clearRect(0, 0, W, H);
    const plate: Box = [-0.72, QUESTIONS + 0.12, -0.12, ENGINES + 0.12];
    const round = k * 0.09;

    const key = [W, H, look.shade].join();
    const soft = shadow.getContext("2d");
    if (soft && shadowKey !== key) {
      shadowKey = key;
      shadow.width = Math.ceil(W / 2);
      shadow.height = Math.ceil(H / 2);
      soft.scale(0.5, 0.5);
      soft.filter = "blur(5px)";
      soft.fillStyle = look.shade;
      soft.beginPath();
      path(soft, cast(plate, 0.4, -0.32));
      soft.fill();
    }
    pen.drawImage(shadow, 0, 0, W, H);
    box(plate, -0.32, 0, { top: look.plate, left: look.edge, right: look.edge });

    const tiles = Array.from({ length: QUESTIONS * ENGINES }, (_, i) => {
      const [q, e] = [Math.floor(i / ENGINES), i % ENGINES];
      const grown = Math.min(1, Math.max(0, (now - 0.15 - q * 0.07 - e * 0.1) / 0.55));
      return {
        i,
        q,
        e,
        area: [q + 0.07, q + 0.93, e + 0.07, e + 0.93] as Box,
        h: SAMPLE[e]!.named[q] ? 1 - (1 - grown) ** 3 : 0,
      };
    });
    zones = [];
    for (const { i, area, h } of tiles) {
      const ring = (y: number): Point[] => [
        at(area[0] + 0.036, y, area[2] + 0.036),
        at(area[1] - 0.036, y, area[2] + 0.036),
        at(area[1] - 0.036, y, area[3] - 0.036),
        at(area[0] + 0.036, y, area[3] - 0.036),
      ];
      face(ring(0), mix(look.rim, LIT.rim, lit[i]!), round * 0.8);
      face(ring(0.07), mix(look.flat, LIT.flat, lit[i]!), round * 0.8);
      if (!h) zones.push({ tile: i, shapes: [ring(0.07)] });
    }
    pen.save();
    pen.beginPath();
    path(pen, [
      at(plate[0], 0, plate[2]),
      at(plate[1], 0, plate[2]),
      at(plate[1], 0, plate[3]),
      at(plate[0], 0, plate[3]),
    ]);
    pen.clip();
    pen.beginPath();
    for (const { area, h } of tiles) if (h) path(pen, cast(area, h * HIGH, 0.07));
    pen.fillStyle = look.shade;
    pen.fill();
    pen.restore();

    // From the back to the front.
    for (const { i, q, e, area, h } of [...tiles].sort((a, b) => b.q - a.q || a.e - b.e)) {
      if (!h) continue;
      const glow = lit[i]!;
      const y = 0.07 + h * (HIGH - 0.07) + glow * 0.1;
      const colours = {
        top: mix(look.top, LIT.top, glow),
        left: mixPair(look.left, LIT.left, glow),
        right: mixPair(look.right, LIT.right, glow),
      };
      zones.push({ tile: i, shapes: box(area, 0.04, y, colours) });
      const part = Math.max(0, (h - 0.8) / 0.2);
      if (!part) continue;
      const [a, b, c] = [
        at(q + 0.5, y, e + 0.3),
        at(q + 0.36, y, e + 0.45),
        at(q + 0.66, y, e + 0.72),
      ];
      pen.beginPath();
      pen.moveTo(...a);
      pen.lineTo(...b);
      pen.lineTo(b[0] + (c[0] - b[0]) * part, b[1] + (c[1] - b[1]) * part);
      pen.strokeStyle = mix(look.mark, LIT.mark, glow);
      pen.lineWidth = k * 0.085;
      pen.lineCap = pen.lineJoin = "round";
      pen.stroke();
    }

    // The engines' names lie on the edge of the board.
    const [o, u, w] = [at(0, 0, 0), at(0, 0, 1), at(-1, 0, 0)];
    pen.fillStyle = look.text;
    pen.font = FONT;
    pen.textBaseline = "middle";
    pen.textAlign = "center";
    SAMPLE.forEach(({ name }, i) => {
      const [x, y] = at(-0.36, 0, i + 0.5);
      pen.save();
      pen.transform(
        (u[0] - o[0]) / 100,
        (u[1] - o[1]) / 100,
        (w[0] - o[0]) / 100,
        (w[1] - o[1]) / 100,
        x,
        y,
      );
      pen.scale(Math.min(0.78, 88 / pen.measureText(name).width), 0.86);
      pen.fillText(name, 0, 0);
      pen.restore();
    });

    const point = mouse;
    const hit = point
      ? (zones.findLast(({ shapes }) => shapes.some((s) => inside(point, s)))?.tile ?? -1)
      : -1;
    if (hit !== over) {
      over = hit;
      busy = true;
    }
    if (now < 1.9 || busy) ask();
  }

  const size = () => {
    const d = Math.min(3, devicePixelRatio || 1);
    [W, H] = [canvas.clientWidth, canvas.clientHeight];
    canvas.width = Math.round(W * d);
    canvas.height = Math.round(H * d);
    // At once, so that the canvas is never shown empty.
    cancelAnimationFrame(frame);
    draw(performance.now());
  };
  const point = (e: PointerEvent) => {
    const area = canvas.getBoundingClientRect();
    mouse = [e.clientX - area.left, e.clientY - area.top];
    ask();
  };
  const options = { signal: off.signal, passive: true };
  canvas.addEventListener("pointermove", point, options);
  canvas.addEventListener("pointerdown", point, options);
  canvas.addEventListener("pointerleave", () => ((mouse = null), ask()), options);
  addEventListener("resize", size, options);
  addEventListener(
    "pointermove",
    (e) => {
      if (e.pointerType === "touch" || calm.matches) return;
      tilt.toX = e.clientX / innerWidth - 0.5;
      tilt.toY = e.clientY / innerHeight - 0.5;
      ask();
    },
    options,
  );
  matchMedia("(prefers-color-scheme: dark)").addEventListener("change", ask, options);
  const theme = new MutationObserver(ask);
  theme.observe(document.documentElement, { attributeFilter: ["data-theme"] });
  const sizes = new ResizeObserver(size);
  sizes.observe(canvas);
  const sight = new IntersectionObserver(([entry]) => {
    seen = Boolean(entry?.isIntersecting);
    if (seen) ask();
  });
  sight.observe(canvas);
  void document.fonts?.load(FONT).then(ask);
  return () => {
    off.abort();
    theme.disconnect();
    sizes.disconnect();
    sight.disconnect();
    cancelAnimationFrame(frame);
  };
}
