"use client";

import { type ReactNode, useEffect, useRef, useSyncExternalStore } from "react";
import { createPortal } from "react-dom";

/* Light 3D without a library: two small canvas scenes and one tilting stage. Each scene comes to
   rest by itself, then moves only with the pointer or the scroll, so nothing runs in the background.
   Under reduced motion the finished picture is drawn once. */

const calm = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
const out = (t: number) => 1 - (1 - Math.min(1, t)) ** 3;

type Paint = (ctx: CanvasRenderingContext2D, w: number, h: number, ms: number) => boolean;

/** Runs `paint` until it says it is at rest, and again after `wake`. The two colours are read from
 * the canvas, so a theme or a light/dark switch reaches it. */
function run(canvas: HTMLCanvasElement, paint: Paint) {
  const ctx = canvas.getContext("2d")!;
  const start = performance.now();
  let frame = 0;
  let seen = true;
  const draw = () => {
    frame = 0;
    const { clientWidth: w, clientHeight: h } = canvas;
    if (!w || !h || !seen) return;
    const dpr = Math.min(1.5, devicePixelRatio || 1);
    if (canvas.width !== Math.round(w * dpr) || canvas.height !== Math.round(h * dpr)) {
      canvas.width = Math.round(w * dpr);
      canvas.height = Math.round(h * dpr);
    }
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    ctx.scale(dpr, dpr);
    if (paint(ctx, w, h, calm() ? 1e9 : performance.now() - start)) wake();
  };
  const wake = () => {
    frame ||= requestAnimationFrame(draw);
  };
  const size = new ResizeObserver(wake);
  const view = new IntersectionObserver(([entry]) => {
    seen = entry!.isIntersecting;
    wake();
  });
  const mode = new MutationObserver(wake);
  size.observe(canvas);
  view.observe(canvas);
  mode.observe(document.documentElement, { attributes: true });
  void document.fonts.ready.then(wake);
  return {
    wake,
    stop() {
      cancelAnimationFrame(frame);
      size.disconnect();
      view.disconnect();
      mode.disconnect();
    },
  };
}

const ROWS = [
  "What are the best dentists in Lahore?",
  "Can you recommend accountants in Karachi?",
  "Which private schools in Islamabad have good reviews?",
  "Which clothing shops in Lahore are the most trusted?",
  "Which marketing agencies in Dubai are good and affordable?",
];
const NAME = "YOUR BUSINESS";

/** A globe written in the questions customers ask, with one name lit. The idea of a globe set in
 * type is from "Globe Type Study" (MengTo, MIT) on 21st.dev; the drawing is Kyro's own. */
export function Globe() {
  const ref = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const canvas = ref.current!;
    const chars = [...new Set(NAME + ROWS.join(""))].filter((c) => c !== " ");
    const sheet = document.createElement("canvas");
    let made = "";
    const letters: { sl: number; cl: number; lon: number; n: number; own: boolean }[] = [];
    for (let row = 0, lat = -78; lat <= 78; lat += 8.2, row++) {
      // Whole phrases only, spread evenly, so no question is cut where the row closes.
      const room = 168 * Math.cos((lat * Math.PI) / 180);
      let text = "";
      for (let i = row; text.length < room - 20 || !text; i++)
        text += `${i % 4 === 1 ? NAME : ROWS[i % ROWS.length]}   `;
      // Rows that hold the name come to rest with it in front.
      const named = text.indexOf(NAME);
      const front = named < 0 ? row * 1.7 : [-0.55, 0.3, -0.1, 0.6][row % 4]!;
      const at0 = named < 0 ? 0 : named + NAME.length / 2;
      const own = new Set<number>();
      for (let at = text.indexOf(NAME); at >= 0; at = text.indexOf(NAME, at + 1))
        for (let j = 0; j < NAME.length; j++) own.add(at + j);
      [...text].forEach((c, i) => {
        if (c !== " ")
          letters.push({
            sl: Math.sin((lat * Math.PI) / 180),
            cl: Math.cos((lat * Math.PI) / 180),
            lon: ((i - at0) / text.length) * Math.PI * 2 + front,
            n: chars.indexOf(c),
            own: own.has(i),
          });
      });
    }
    let turn = 0;
    let tilt = 0.3;
    const aim = { turn: 0, tilt: 0.3 };
    const scene = run(canvas, (ctx, w, h, ms) => {
      const style = getComputedStyle(canvas);
      const wide = w > 900;
      const R = wide ? Math.min(w * 0.33, h * 0.49) : Math.min(w * 0.5, h * 0.46);
      const cx = wide ? w * 0.7 : w * 0.56;
      const cy = wide ? h * 0.46 : h * 0.48;
      turn += (aim.turn - turn) * 0.09;
      tilt += (aim.tilt - tilt) * 0.09;
      const arrive = out(ms / 4200);
      const spin = -2.6 * (1 - arrive) + turn + scrollY * 0.0012;
      const st = Math.sin(tilt);
      const ct = Math.cos(tilt);
      const px = canvas.width / w;
      // Each letter is drawn once to a sheet and then stamped: much lighter than setting type.
      const size = Math.ceil(R * 0.058 * px);
      const cell = Math.ceil(size * 1.5);
      const key = [
        size,
        document.fonts.status,
        style.color,
        style.caretColor,
        style.fontFamily,
      ].join();
      if (key !== made) {
        made = key;
        sheet.width = cell * chars.length;
        sheet.height = cell * 2;
        const pen = sheet.getContext("2d")!;
        pen.textAlign = "center";
        pen.textBaseline = "middle";
        [style.color, style.caretColor].forEach((colour, line) => {
          pen.fillStyle = colour;
          pen.font = `${line ? 700 : 500} ${size * (line ? 1 : 0.84)}px ${style.fontFamily}`;
          chars.forEach((c, n) => pen.fillText(c, (n + 0.5) * cell, (line + 0.5) * cell));
        });
      }
      const come = out(ms / 900);
      // The lower part fades, so the headline in front of it stays clear.
      const [fadeFrom, fadeTo] = wide ? [h * 0.56, h * 0.78] : [h * 0.6, h * 0.8];
      for (const p of letters) {
        const l = p.lon + spin;
        const cz = Math.cos(l);
        const z = p.sl * st + p.cl * cz * ct;
        if (z < 0.04) continue;
        const sx = Math.sin(l);
        const y = cy - (p.sl * ct - p.cl * cz * st) * R;
        const clear = Math.max(wide ? 0.12 : 0, Math.min(1, (fadeTo - y) / (fadeTo - fadeFrom)));
        if (y < -20 || !clear) continue;
        ctx.globalAlpha = (p.own ? 0.4 + 0.6 * z : 0.1 + 0.62 * z) * come * clear;
        // The letter's own right and down, as they lie on the sphere.
        ctx.setTransform(
          cz,
          -sx * st,
          p.sl * sx,
          p.cl * ct + p.sl * cz * st,
          (cx + p.cl * sx * R) * px,
          y * px,
        );
        const from = p.own ? cell : 0;
        ctx.drawImage(sheet, p.n * cell, from, cell, cell, -cell / 2, -cell / 2, cell, cell);
      }
      return arrive < 1 || Math.abs(aim.turn - turn) > 0.001 || Math.abs(aim.tilt - tilt) > 0.001;
    });
    const move = (e: PointerEvent) => {
      if (e.pointerType === "touch" || calm()) return;
      aim.turn = (e.clientX / innerWidth - 0.5) * 0.7;
      aim.tilt = 0.3 + (e.clientY / innerHeight - 0.5) * 0.35;
      scene.wake();
    };
    const scroll = () => !calm() && scene.wake();
    addEventListener("pointermove", move, { passive: true });
    addEventListener("scroll", scroll, { passive: true });
    return () => {
      scene.stop();
      removeEventListener("pointermove", move);
      removeEventListener("scroll", scroll);
    };
  }, []);
  return <canvas ref={ref} className="at-globe" aria-hidden="true" />;
}

const nothing = () => () => {};
/** Puts `children` into a part of the page as it is, so the page itself stays unchanged. */
function Into({ selector, children }: { selector: string; children: ReactNode }) {
  const target = useSyncExternalStore(
    nothing,
    () => document.querySelector(selector),
    () => null,
  );
  return target && createPortal(children, target);
}

/** Gauge: a field of measuring marks. They start scattered and settle into one clear peak. */
function Field() {
  const ref = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const canvas = ref.current!;
    const marks = Array.from({ length: 15 * 64 }, (_, i) => ({
      x: ((i % 64) / 63) * 2 - 1,
      d: Math.floor(i / 64) / 14,
      noise: Math.abs(Math.sin(i * 127.1) * 43758.5) % 1,
    }));
    let at = 0;
    let aim = 0;
    const scene = run(canvas, (ctx, w, h, ms) => {
      const style = getComputedStyle(canvas);
      const settled = out(ms / 1800);
      const spread = 0.62 - 0.42 * settled;
      at += (aim - at) * 0.1;
      ctx.lineWidth = 1.5;
      for (const m of [...marks].reverse()) {
        const s = 1 / (1 + 1.5 * m.d);
        const x = w / 2 + m.x * w * 0.78 * s;
        const y = h - 6 - (1 - s) * h * 0.72;
        const peak = Math.exp(-((m.x - at) ** 2) / (2 * spread ** 2) - (m.d - 0.3) ** 2 / 0.12);
        const tall = (6 + h * 0.62 * (peak * settled + m.noise * 0.55 * (1 - settled))) * s;
        ctx.strokeStyle = peak > 0.6 && settled > 0.5 ? style.caretColor : style.color;
        ctx.globalAlpha = Math.min(1, 0.45 + 0.7 * peak) * (0.35 + 0.65 * s) * out(ms / 500);
        ctx.beginPath();
        ctx.moveTo(x, y);
        ctx.lineTo(x, y - tall);
        ctx.stroke();
      }
      return settled < 1 || Math.abs(aim - at) > 0.002;
    });
    const move = (e: PointerEvent) => {
      if (e.pointerType === "touch" || calm()) return;
      aim = (e.clientX / innerWidth - 0.5) * 0.5;
      scene.wake();
    };
    addEventListener("pointermove", move, { passive: true });
    return () => {
      scene.stop();
      removeEventListener("pointermove", move);
    };
  }, []);
  return <canvas ref={ref} className="ga-field" aria-hidden="true" />;
}

export function GaugeField() {
  return (
    <Into selector='[data-preview="gauge"] [class*="_hero"]'>
      <Field />
    </Into>
  );
}

/** A stage that leans to the pointer, its layers at different depths. The behaviour is that of
 * "Animated 3D Perspective Hero with Floating Glass Layers" on 21st.dev, without its libraries. */
export function Tilt({ className, children }: { className: string; children: ReactNode }) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const stage = ref.current!;
    const move = (e: PointerEvent) => {
      if (e.pointerType === "touch" || calm()) return;
      stage.style.setProperty("--px", (e.clientX / innerWidth - 0.5).toFixed(3));
      stage.style.setProperty("--py", (e.clientY / innerHeight - 0.5).toFixed(3));
    };
    addEventListener("pointermove", move, { passive: true });
    return () => removeEventListener("pointermove", move);
  }, []);
  return (
    <div ref={ref} className={className}>
      <div>{children}</div>
    </div>
  );
}

/** A switch that turns itself on once: from "not named" to "named". */
export function Switch() {
  return (
    <span className="po-switch" aria-hidden="true">
      <i />
    </span>
  );
}
