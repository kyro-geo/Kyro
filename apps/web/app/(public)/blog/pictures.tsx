import type { ReactNode } from "react";

import styles from "../public.module.css";

/**
 * One drawing for each article (D-136), on a 400 x 200 canvas. They are decoration: hidden from
 * screen readers, with no numbers and no words. The colour "hit" always means the reader's own
 * business. The top left corner stays empty for the category label.
 */
const { ink, soft, paper, hit, line, softLine, hitLine, paperLine, dashed } = styles;

const Box = (p: { x: number; y: number; w: number; h: number; c?: string; r?: number }) => (
  <rect x={p.x} y={p.y} width={p.w} height={p.h} rx={p.r ?? 3} className={p.c ?? soft} />
);

/** A web page with lines of text; `at` is the line about the reader's business. */
function Page({ x, y, w = 60, h = 78, at }: Spot & { w?: number; h?: number; at?: number }) {
  const rows = Math.floor((h - 26) / 12);
  return (
    <g>
      <Box x={x} y={y} w={w} h={h} c={paper} r={5} />
      <Box x={x + 8} y={y + 9} w={w * 0.45} h={7} c={ink} />
      {Array.from({ length: rows }, (_, i) => (
        <Box
          key={i}
          x={x + 8}
          y={y + 24 + i * 12}
          w={(w - 16) * (i % 2 ? 0.72 : 1)}
          h={5}
          c={i === at ? hit : soft}
        />
      ))}
    </g>
  );
}
type Spot = { x: number; y: number };

/** A speech bubble; the tail points down on the left, or on the right. */
const Bubble = (p: Spot & { w: number; h: number; c?: string; right?: boolean }) => {
  const tail = p.right ? p.x + p.w - 30 : p.x + 14;
  return (
    <g className={p.c ?? paper}>
      <rect x={p.x} y={p.y} width={p.w} height={p.h} rx={10} />
      <path d={`M${tail} ${p.y + p.h - 2}h16l${p.right ? 2 : -18} 14z`} />
    </g>
  );
};

const Question = ({ x, y, c = paperLine }: Spot & { c?: string }) => (
  <g className={c}>
    <path d={`M${x - 7} ${y - 6}a7.5 7.5 0 1 1 11 7q-4 2.500-4 6.500`} />
    <path d={`M${x} ${y + 15}v.5`} />
  </g>
);

const Tick = ({ x, y, c = paperLine }: Spot & { c?: string }) => (
  <path d={`M${x - 6} ${y}l4.500 5 8-10`} className={c} />
);

const Robot = ({ x, y, c = ink }: Spot & { c?: string }) => (
  <g>
    <path d={`M${x + 22} ${y}v-9`} className={line} />
    <circle cx={x + 22} cy={y - 11} r={4} className={c} />
    <Box x={x} y={y} w={44} h={33} c={c} r={9} />
    <circle cx={x + 14} cy={y + 15} r={4.5} className={paper} />
    <circle cx={x + 30} cy={y + 15} r={4.5} className={paper} />
    <Box x={x + 8} y={y + 37} w={28} h={20} c={c} r={5} />
  </g>
);

const Shop = ({ x, y, c = hit }: Spot & { c?: string }) => (
  <g>
    <Box x={x + 5} y={y + 16} w={60} h={42} c={paper} />
    <path d={`M${x + 6} ${y}h58l8 20h-74z`} className={c} />
    <Box x={x + 13} y={y + 30} w={20} h={16} c={soft} r={2} />
    <Box x={x + 41} y={y + 30} w={15} h={28} c={ink} r={2} />
  </g>
);

const Pin = ({ x, y, c = hit, s = 1 }: Spot & { c?: string; s?: number }) => (
  <g transform={`translate(${x} ${y}) scale(${s})`}>
    <path d="M0 0c-9-15-19-23-19-36a19 19 0 0 1 38 0c0 13-10 21-19 36z" className={c} />
    <circle cy={-36} r={7} className={paper} />
  </g>
);

export const PICTURES: Record<string, ReactNode> = {
  // A question, and an answer that names the business.
  "what-is-generative-engine-optimization": (
    <>
      <Bubble x={62} y={62} w={92} h={56} c={ink} />
      <Question x={108} y={86} />
      <Bubble x={176} y={30} w={164} h={112} right />
      <Box x={194} y={49} w={128} h={8} />
      <Box x={194} y={67} w={96} h={8} />
      <Box x={194} y={85} w={74} h={18} c={hit} r={5} />
      <Box x={274} y={90} w={44} h={8} />
      <Box x={194} y={115} w={110} h={8} />
    </>
  ),
  // One question becomes several searches; one page is chosen.
  "how-ai-assistants-choose-their-sources": (
    <>
      <path d="M200 52C200 84 92 68 92 100M200 52C200 84 164 72 164 100" className={softLine} />
      <path d="M200 52C200 84 308 68 308 100" className={softLine} />
      <path d="M200 52C200 84 236 72 236 100" className={hitLine} />
      <circle cx={200} cy={40} r={21} className={ink} />
      <Question x={200} y={37} />
      <Page x={64} y={102} w={56} />
      <Page x={136} y={102} w={56} />
      <Box x={203} y={97} w={66} h={88} c={hit} r={8} />
      <Page x={208} y={102} w={56} at={1} />
      <Page x={280} y={102} w={56} />
    </>
  ),
  // The answer names two others; the reader's business waits outside.
  "why-ai-names-your-competitor-and-not-you": (
    <>
      <Bubble x={132} y={28} w={150} h={122} />
      <Box x={150} y={46} w={114} h={8} />
      <circle cx={164} cy={82} r={13} className={ink} />
      <Tick x={164} y={82} />
      <Box x={186} y={78} w={74} h={9} c={ink} />
      <circle cx={164} cy={119} r={13} className={ink} />
      <Tick x={164} y={119} />
      <Box x={186} y={115} w={58} h={9} c={ink} />
      <rect x={300} y={92} width={58} height={58} rx={10} className={dashed} />
      <Question x={329} y={118} c={hitLine} />
    </>
  ),
  // A results page with a summary on top that links to the business.
  "how-to-appear-in-google-ai-overviews": (
    <>
      <Box x={130} y={22} w={190} h={164} c={paper} r={8} />
      <rect x={144} y={34} width={162} height={18} rx={9} className={softLine} />
      <circle cx={156} cy={43} r={4} className={line} />
      <Box x={144} y={62} w={162} h={58} c={ink} r={7} />
      <path
        d="M160 72l3.500 8.500 8.500 3.500-8.500 3.500-3.500 8.500-3.500-8.500-8.500-3.500 8.500-3.500z"
        className={paper}
      />
      <Box x={182} y={76} w={108} h={6} />
      <Box x={182} y={89} w={84} h={6} />
      <Box x={182} y={102} w={52} h={9} c={hit} />
      <Box x={144} y={132} w={92} h={7} c={ink} />
      <Box x={144} y={144} w={150} h={5} />
      <Box x={144} y={160} w={76} h={7} c={ink} />
      <Box x={144} y={172} w={132} h={5} />
    </>
  ),
  // A town map with one pin that stands out.
  "ai-search-for-local-businesses": (
    <>
      <Box x={62} y={64} w={84} h={44} />
      <Box x={62} y={124} w={52} h={54} />
      <Box x={130} y={124} w={76} h={54} />
      <Box x={162} y={24} w={44} h={84} />
      <Box x={222} y={24} w={54} h={44} />
      <Box x={222} y={84} w={54} h={94} c={paper} />
      <Box x={292} y={24} w={48} h={72} />
      <Box x={292} y={112} w={48} h={66} />
      <Pin x={102} y={100} c={ink} s={0.62} />
      <Pin x={318} y={84} c={ink} s={0.62} />
      <Pin x={168} y={166} c={ink} s={0.62} />
      <Pin x={249} y={136} s={1.35} />
    </>
  ),
  // A clipboard: some checks done, the next one is the reader's.
  "geo-audit-checklist": (
    <>
      <Box x={138} y={26} w={128} h={160} c={ink} r={10} />
      <Box x={147} y={38} w={110} h={139} c={paper} r={5} />
      <Box x={178} y={17} w={48} h={22} c={soft} r={6} />
      {[56, 86, 116].map((y) => (
        <g key={y}>
          <Box x={157} y={y} w={20} h={20} c={ink} r={5} />
          <Tick x={167} y={y + 10} />
          <Box x={186} y={y + 6} w={y === 86 ? 44 : 60} h={7} />
        </g>
      ))}
      <Box x={157} y={146} w={20} h={20} c={hit} r={5} />
      <Box x={186} y={152} w={52} h={7} c={hit} />
      <path d="M262 164l44-58 13 10-44 58-17 7z" className={hit} />
      <path d="M306 106l7-9 13 10-7 9z" className={ink} />
    </>
  ),
  // Four assistants, four lists.
  "why-each-ai-assistant-gives-a-different-answer": (
    <>
      {[
        { x: 146, y: 24, at: 0 },
        { x: 250, y: 24, at: -1 },
        { x: 146, y: 108, at: 2 },
        { x: 250, y: 108, at: 1 },
      ].map(({ x, y, at }, n) => (
        <g key={n}>
          <Bubble x={x} y={y} w={92} h={62} right={n % 2 === 1} />
          {[0, 1, 2].map((i) => (
            <g key={i}>
              <circle cx={x + 16} cy={y + 15 + i * 16} r={4.5} className={i === at ? hit : ink} />
              <Box
                x={x + 28}
                y={y + 11 + i * 16}
                w={[50, 36, 44][(i + n) % 3] ?? 40}
                h={8}
                c={i === at ? hit : soft}
              />
            </g>
          ))}
        </g>
      ))}
    </>
  ),
  // A wrong line is crossed out and corrected.
  "what-to-do-when-ai-gets-your-business-wrong": (
    <>
      <Bubble x={132} y={26} w={166} h={128} />
      <Box x={150} y={45} w={112} h={8} />
      <Box x={150} y={66} w={86} h={10} />
      <path d="M144 71h98" className={line} />
      <Box x={150} y={88} w={104} h={14} c={hit} r={4} />
      <Box x={150} y={114} w={128} h={8} />
      <Box x={150} y={132} w={70} h={8} />
      <path d="M262 98l56-56 14 14-56 56-19 5z" className={ink} />
      <path d="M318 42l8-8 14 14-8 8z" className={hit} />
    </>
  ),
  // Three circles with most of the work in common.
  "geo-vs-seo-vs-aeo": (
    <>
      <circle cx={172} cy={121} r={56} className={softLine} />
      <circle cx={236} cy={121} r={56} className={softLine} />
      <circle cx={204} cy={74} r={56} className={softLine} />
      <g className={styles.sheer}>
        <circle cx={172} cy={121} r={56} className={ink} />
        <circle cx={236} cy={121} r={56} className={ink} />
        <circle cx={204} cy={74} r={56} className={ink} />
      </g>
      <circle cx={204} cy={105} r={17} className={hit} />
      <Tick x={204} y={105} />
    </>
  ),
  // Many possible questions; a few are picked.
  "which-questions-should-you-track-choosing-ai-queries": (
    <>
      <Bubble x={64} y={66} w={74} h={42} c={soft} />
      <Question x={101} y={84} />
      <Bubble x={278} y={30} w={74} h={42} c={soft} right />
      <Question x={315} y={48} />
      <Bubble x={84} y={130} w={74} h={40} c={soft} />
      <Question x={121} y={147} />
      <Bubble x={270} y={118} w={74} h={42} c={ink} right />
      <Question x={307} y={136} />
      <Bubble x={152} y={52} w={104} h={62} c={hit} />
      <Question x={204} y={80} />
      <circle cx={256} cy={54} r={14} className={ink} />
      <Tick x={256} y={54} />
    </>
  ),
  // Questions as headings, with one answer open and ready to quote.
  "write-faq-answers-an-assistant-can-quote": (
    <>
      <Box x={128} y={24} w={196} h={28} c={paper} r={6} />
      <Box x={142} y={34} w={104} h={8} c={ink} />
      <path d="M298 38h12M304 32v12" className={line} />
      <Box x={128} y={60} w={196} h={82} c={paper} r={6} />
      <Box x={142} y={71} w={124} h={8} c={ink} />
      <path d="M298 75h12" className={line} />
      <Box x={142} y={91} w={5} h={38} c={hit} r={2} />
      <Box x={156} y={92} w={150} h={8} c={hit} />
      <Box x={156} y={107} w={132} h={7} />
      <Box x={156} y={121} w={96} h={7} />
      <Box x={128} y={150} w={196} h={28} c={paper} r={6} />
      <Box x={142} y={160} w={84} h={8} c={ink} />
      <path d="M298 164h12M304 158v12" className={line} />
    </>
  ),
  // A gate: one robot may read the site, the other is stopped.
  "let-ai-search-robots-read-your-website": (
    <>
      <path d="M62 180h276" className={line} />
      <Box x={184} y={26} w={12} h={154} c={ink} />
      <Page x={246} y={44} w={92} h={110} at={2} />
      <path d="M196 60h34M222 52l9 8-9 8" className={hitLine} />
      <Robot x={118} y={48} c={hit} />
      <Robot x={74} y={121} />
      <Box x={134} y={138} w={54} h={13} c={soft} />
      <path d="M146 138l-8 13M162 138l-8 13M178 138l-8 13" className={line} />
    </>
  ),
  // Visits over time, with the ones from assistants on top.
  "track-ai-traffic-in-google-analytics": (
    <g transform="translate(26 0)">
      <Box x={128} y={24} w={210} h={156} c={paper} r={8} />
      <path d="M146 60h174M146 95h174M146 130h174" className={softLine} />
      <path d="M146 162h174" className={line} />
      <path d="M150 112l34-16 32 12 34-24 32 8 34-22" className={line} />
      <path d="M150 150l34-4 32-3 34-14 32-9 34-18" className={hitLine} />
      <circle cx={316} cy={102} r={6} className={hit} />
      <Bubble x={64} y={92} w={50} h={36} c={hit} />
      <path d="M77 110h23M92 102l9 8-9 8" className={paperLine} />
    </g>
  ),
  // Each score is a point with a range around it.
  "how-to-read-an-ai-visibility-score-with": (
    <>
      <path d="M64 176h276" className={line} />
      {[
        [92, 128, 34],
        [148, 112, 30],
        [204, 118, 25],
        [260, 86, 21],
        [316, 78, 17],
      ].map(([x = 0, y = 0, r = 0]) => (
        <g key={x}>
          <Box x={x - 13} y={y - r} w={26} h={r * 2} r={7} />
          <path d={`M${x - 13} ${y - r}h26M${x - 13} ${y + r}h26`} className={line} />
        </g>
      ))}
      <path d="M92 128l56-16 56 6 56-32 56-8" className={hitLine} />
      {[
        [92, 128],
        [148, 112],
        [204, 118],
        [260, 86],
        [316, 78],
      ].map(([x, y]) => (
        <circle key={x} cx={x} cy={y} r={6} className={hit} />
      ))}
    </>
  ),
  // The website in the middle, with the other places that speak about it.
  "off-site-mentions-where-ai-looks-besides-your": (
    <>
      <path d="M204 108L108 92M204 108L296 52M204 108L302 146M204 108L116 160" className={line} />
      <Shop x={169} y={74} />
      <circle cx={106} cy={92} r={23} className={ink} />
      <path
        d="M106 78l4.500 9 10 1.500-7.200 7 1.700 10-9-4.700-9 4.700 1.700-10-7.200-7 10-1.500z"
        className={paper}
      />
      <Bubble x={274} y={26} w={56} h={38} c={ink} right />
      <Box x={286} y={37} w={32} h={5} c={paper} />
      <Box x={286} y={47} w={22} h={5} c={paper} />
      <Page x={280} y={112} w={54} h={66} at={1} />
      <circle cx={116} cy={158} r={21} className={paper} />
      <Pin x={116} y={173} c={ink} s={0.52} />
    </>
  ),
  // Braces around the facts of a business: labels on the left, values on the right.
  "schema-markup-that-ai-can-actually-use-a": (
    <>
      <path
        d="M146 34c-20 0-20 8-20 22v24c0 12-4 20-16 22 12 2 16 10 16 22v24c0 14 0 22 20 22"
        className={line}
      />
      <path
        d="M264 34c20 0 20 8 20 22v24c0 12 4 20 16 22-12 2-16 10-16 22v24c0 14 0 22-20 22"
        className={line}
      />
      {[52, 78, 104, 130].map((y, i) => (
        <g key={y}>
          <Box x={148} y={y} w={36} h={15} c={ink} r={4} />
          <Box x={191} y={y} w={[70, 52, 64, 44][i] ?? 50} h={15} c={i === 0 ? hit : paper} r={4} />
        </g>
      ))}
    </>
  ),
  // One ring of mentions, with the reader's part pulled out.
  "share-of-voice-in-ai-answers": (
    <g transform="translate(14 12)">
      <path d="M182 104V34a70 70 0 1 0 70 70z" className={ink} />
      <path d="M182 104H112a70 70 0 0 1 70-70z" className={soft} />
      <path d="M193 93V23a70 70 0 0 1 70 70z" className={hit} />
      <circle cx={182} cy={104} r={30} className={paper} />
      <circle cx={290} cy={118} r={7} className={hit} />
      <Box x={304} y={114} w={38} h={8} c={hit} />
      <circle cx={290} cy={140} r={7} className={ink} />
      <Box x={304} y={136} w={30} h={8} />
      <circle cx={290} cy={162} r={7} className={soft} />
      <Box x={304} y={158} w={34} h={8} />
    </g>
  ),
  // A shield over a text: supported lines pass, one gap is left open for the owner.
  "the-fact-guard-how-kyro-stops-invented-numbers": (
    <>
      <Box x={128} y={28} w={150} h={152} c={paper} r={8} />
      <Box x={144} y={46} w={76} h={9} c={ink} />
      <Box x={144} y={68} w={114} h={7} />
      <Box x={144} y={84} w={96} h={7} />
      <rect x={144} y={101} width={72} height={20} rx={5} className={dashed} />
      <Box x={144} y={133} w={60} h={7} />
      <Box x={144} y={149} w={74} h={7} />
      <path d="M276 74l44 14v30c0 28-18 46-44 56-26-10-44-28-44-56V88z" className={ink} />
      <path d="M258 122l13 14 24-29" className={styles.bold} />
    </>
  ),
  // The answer sends a customer straight to the shop, past the website.
  "zero-click-search-and-your-business": (
    <>
      <Bubble x={62} y={66} w={98} h={66} />
      <Box x={76} y={80} w={68} h={7} />
      <Box x={76} y={95} w={46} h={11} c={hit} />
      <Box x={76} y={114} w={58} h={6} />
      <Page x={176} y={94} w={62} h={84} />
      <path d="M142 58C170 14 250 14 288 74" className={dashed} />
      <path d="M277 68l12 9 6-14" className={hitLine} />
      <Shop x={260} y={96} />
      <path d="M62 180h276" className={line} />
    </>
  ),
  // A short list of pages in one file, beside a robot.
  "llms-txt-do-you-need-it": (
    <>
      <path d="M150 24h82l30 30v126H150z" className={paper} />
      <path d="M232 24v30h30z" className={soft} />
      <Box x={166} y={44} w={48} h={9} c={ink} />
      {[72, 94, 116, 138].map((y, i) => (
        <g key={y}>
          <circle cx={170} cy={y + 4} r={4} className={i === 1 ? hit : ink} />
          <Box x={182} y={y} w={[60, 48, 64, 40][i] ?? 50} h={8} c={i === 1 ? hit : soft} />
        </g>
      ))}
      <Robot x={284} y={118} />
      <path d="M274 180h66" className={line} />
    </>
  ),
  // Two reports that are connected.
  "connecting-search-console-and-analytics-what-ai-traffic": (
    <>
      <Box x={62} y={62} w={112} h={104} c={paper} r={8} />
      <Box x={78} y={122} w={16} h={28} />
      <Box x={100} y={106} w={16} h={44} />
      <Box x={122} y={114} w={16} h={36} />
      <Box x={144} y={90} w={16} h={60} c={ink} />
      <Box x={78} y={76} w={42} h={8} c={ink} />
      <Box x={230} y={62} w={112} h={104} c={paper} r={8} />
      <Box x={246} y={76} w={50} h={8} c={ink} />
      <path d="M246 146l22-18 20 8 36-36" className={line} />
      <path d="M174 114h56" className={hitLine} />
      <circle cx={202} cy={114} r={18} className={hit} />
      <path
        d="M198 108h-3a6 6 0 0 0 0 12h3M206 108h3a6 6 0 0 1 0 12h-3M197 114h10"
        className={paperLine}
      />
    </>
  ),
  // Five parts of one check.
  "readiness-checks-what-kyro-looks-at-before-any": (
    <>
      <Box x={128} y={24} w={196} h={156} c={paper} r={8} />
      {[0.86, 0.6, 0.74, 0.38, 0.92].map((part, i) => (
        <g key={part}>
          <circle cx={150} cy={46 + i * 28} r={8} className={part < 0.5 ? hit : ink} />
          <Box x={170} y={41 + i * 28} w={138} h={10} r={5} />
          <Box x={170} y={41 + i * 28} w={138 * part} h={10} c={part < 0.5 ? hit : ink} r={5} />
        </g>
      ))}
      <circle cx={318} cy={150} r={25} className={softLine} />
      <circle cx={318} cy={150} r={24} className={styles.lens} />
      <path d="M335 168l14 14" className={styles.handle} />
    </>
  ),
};

export const Picture = ({ slug }: { slug: string }) => (
  <svg viewBox="0 0 400 200" aria-hidden="true" focusable="false">
    {PICTURES[slug]}
  </svg>
);
