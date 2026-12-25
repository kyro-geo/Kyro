import type { Metadata } from "next";
import {
  Archivo,
  Hanken_Grotesk,
  Lalezar,
  Literata,
  Martian_Mono,
  Readex_Pro,
  Sofia_Sans,
  Sofia_Sans_Extra_Condensed,
} from "next/font/google";

import PublicLayout from "@/app/(public)/layout";
import Landing from "@/app/(public)/page";

import { Dashboard } from "./dashboard";
import { Frame } from "./frame";
import "./themes.css";
import { THEMES } from "./themes";

const archivo = Archivo({ subsets: ["latin"], axes: ["wdth"], variable: "--archivo" });
const martian = Martian_Mono({ subsets: ["latin"], variable: "--martian" });
const condensed = Sofia_Sans_Extra_Condensed({ subsets: ["latin"], variable: "--condensed" });
const sofia = Sofia_Sans({ subsets: ["latin"], variable: "--sofia" });
const literata = Literata({ subsets: ["latin"], variable: "--literata" });
const hanken = Hanken_Grotesk({ subsets: ["latin"], variable: "--hanken" });
const lalezar = Lalezar({ subsets: ["latin"], weight: "400", variable: "--lalezar" });
const readex = Readex_Pro({ subsets: ["latin"], variable: "--readex" });
const FONTS = [archivo, martian, condensed, sofia, literata, hanken, lalezar, readex];

export const metadata: Metadata = { title: "Theme preview · Kyro", robots: { index: false } };

/** Four candidate themes on Kyro's own landing page and dashboard. The layout is the product's:
 * a theme sets colours, type, corners and motion only. Removed when one is chosen. */
export default async function ThemePreview({
  searchParams,
}: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const params = await searchParams;
  const theme = THEMES.find((t) => t.id === params.theme) ?? THEMES[0];
  const screen = params.screen === "dashboard" ? "dashboard" : "home";
  const mode = params.mode === "light" || params.mode === "dark" ? params.mode : theme.home;
  return (
    <Frame theme={theme.id} screen={screen} mode={mode}>
      <div data-preview={theme.id} className={FONTS.map((font) => font.variable).join(" ")}>
        {screen === "home" ? (
          <PublicLayout>
            <Landing params={Promise.resolve({})} searchParams={Promise.resolve({})} />
          </PublicLayout>
        ) : (
          <Dashboard />
        )}
      </div>
    </Frame>
  );
}
