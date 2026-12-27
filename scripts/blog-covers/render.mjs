/**
 * Draws the covers of the blog (D-137) and writes them to apps/web/public/blog.
 * three.js is needed only here, so it is not a dependency of the project:
 *   npm install --prefix <a folder outside the repository> three
 *   THREE_DIR=<that folder>/node_modules/three node scripts/blog-covers/render.mjs [scene ...]
 * A new article needs a scene in scenes-more.js and a line in SLUGS.
 */
import fs from "node:fs";
import http from "node:http";
import path from "node:path";
import { createRequire } from "node:module";

const here = import.meta.dirname;
const web = path.join(here, "../../apps/web");
const { chromium } = createRequire(path.join(web, "package.json"))("@playwright/test");
const font = path.join(
  web,
  "node_modules/@fontsource-variable/archivo/files/archivo-latin-wdth-normal.woff2",
);
const three = process.env.THREE_DIR;
if (!three) throw new Error("Set THREE_DIR to the folder of the three package.");

const SLUGS = {
  geo: "what-is-generative-engine-optimization",
  sources: "how-ai-assistants-choose-their-sources",
  competitor: "why-ai-names-your-competitor-and-not-you",
  overviews: "how-to-appear-in-google-ai-overviews",
  local: "ai-search-for-local-businesses",
  checklist: "geo-audit-checklist",
  different: "why-each-ai-assistant-gives-a-different-answer",
  wrong: "what-to-do-when-ai-gets-your-business-wrong",
  three: "geo-vs-seo-vs-aeo",
  questions: "which-questions-should-you-track-choosing-ai-queries",
  faq: "write-faq-answers-an-assistant-can-quote",
  blocking: "let-ai-search-robots-read-your-website",
  visits: "track-ai-traffic-in-google-analytics",
  score: "how-to-read-an-ai-visibility-score-with",
  offsite: "off-site-mentions-where-ai-looks-besides-your",
  schema: "schema-markup-that-ai-can-actually-use-a",
  voice: "share-of-voice-in-ai-answers",
  guard: "the-fact-guard-how-kyro-stops-invented-numbers",
  zero: "zero-click-search-and-your-business",
  connect: "connecting-search-console-and-analytics-what-ai-traffic",
  llms: "llms-txt-do-you-need-it",
  ready: "readiness-checks-what-kyro-looks-at-before-any",
};

const TYPES = { ".js": "text/javascript", ".html": "text/html", ".woff2": "font/woff2" };
const server = http.createServer((request, response) => {
  const url = decodeURIComponent(request.url.split("?")[0]);
  const file = url.startsWith("/node_modules/three/")
    ? path.join(three, url.slice("/node_modules/three/".length))
    : url === "/archivo.woff2"
      ? font
      : path.join(here, path.basename(url));
  if (!fs.existsSync(file)) return response.writeHead(404).end();
  response.writeHead(200, { "content-type": TYPES[path.extname(file)] ?? "text/plain" });
  response.end(fs.readFileSync(file));
});
await new Promise((ready) => server.listen(0, "127.0.0.1", ready));

const browser = await chromium.launch({ args: ["--enable-gpu", "--ignore-gpu-blocklist"] });
const page = await browser.newPage({ viewport: { width: 1600, height: 900 } });
const names = process.argv.length > 2 ? process.argv.slice(2) : Object.keys(SLUGS);
for (const name of names) {
  await page.goto(`http://127.0.0.1:${server.address().port}/page.html?s=${name}`);
  await page.waitForFunction(() => window.done, null, { timeout: 60000 });
  const png = (await page.screenshot()).toString("base64");
  const webp = await page.evaluate(async (data) => {
    const image = new Image();
    image.src = `data:image/png;base64,${data}`;
    await image.decode();
    const canvas = document.createElement("canvas");
    canvas.width = 1600;
    canvas.height = 900;
    canvas.getContext("2d").drawImage(image, 0, 0);
    return canvas.toDataURL("image/webp", 0.86).split(",")[1];
  }, png);
  fs.writeFileSync(
    path.join(web, "public/blog", `${SLUGS[name]}.webp`),
    Buffer.from(webp, "base64"),
  );
  console.log(name);
}
await browser.close();
server.close();
