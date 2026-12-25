import type { Metadata } from "next";
import {
  Archivo,
  Hedvig_Letters_Serif,
  Instrument_Sans,
  Martian_Mono,
  Mona_Sans,
  Wix_Madefor_Display,
} from "next/font/google";

import PublicLayout from "@/app/(public)/layout";
import Landing from "@/app/(public)/page";

import { Dashboard } from "./dashboard";
import { Frame } from "./frame";
import { Atlas, Porcelain, Vitrine } from "./landings";
import { GaugeField } from "./scenes";
import "./themes.css";
import "./atlas.css";
import "./vitrine.css";
import "./porcelain.css";
import { THEMES } from "./themes";

const archivo = Archivo({ subsets: ["latin"], axes: ["wdth"], variable: "--archivo" });
const martian = Martian_Mono({ subsets: ["latin"], variable: "--martian" });
const hedvig = Hedvig_Letters_Serif({ subsets: ["latin"], weight: "400", variable: "--hedvig" });
const instrument = Instrument_Sans({ subsets: ["latin"], variable: "--instrument" });
const mona = Mona_Sans({ subsets: ["latin"], variable: "--mona" });
const madefor = Wix_Madefor_Display({ subsets: ["latin"], variable: "--madefor" });
const FONTS = [archivo, martian, hedvig, instrument, mona, madefor];

export const metadata: Metadata = { title: "Theme preview · Kyro", robots: { index: false } };

const LANDINGS = { atlas: Atlas, vitrine: Vitrine, porcelain: Porcelain };

/** Four candidate themes on Kyro's own landing page and dashboard. Gauge keeps the product's layout;
 * the other three arrange the same parts in their own way. Removed when one is chosen. */
export default async function ThemePreview({
  searchParams,
}: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const params = await searchParams;
  const theme = THEMES.find((t) => t.id === params.theme) ?? THEMES[0];
  const screen = params.screen === "dashboard" ? "dashboard" : "home";
  const mode = params.mode === "light" || params.mode === "dark" ? params.mode : theme.home;
  // Vitrine can also be seen on the product's own layout.
  const original = theme.id === "gauge" || (theme.id === "vitrine" && params.layout === "original");
  const Own = theme.id === "gauge" || original ? null : LANDINGS[theme.id];
  return (
    <Frame theme={theme.id} screen={screen} mode={mode} bare={params.bare === "1"}>
      <div
        data-preview={theme.id}
        data-layout={original ? "original" : "own"}
        className={FONTS.map((font) => font.variable).join(" ")}
      >
        {screen === "home" ? (
          <PublicLayout>
            {Own ? (
              <Own />
            ) : (
              <>
                <Landing params={Promise.resolve({})} searchParams={Promise.resolve({})} />
                {theme.id === "gauge" && <GaugeField />}
              </>
            )}
          </PublicLayout>
        ) : (
          <Dashboard />
        )}
      </div>
    </Frame>
  );
}
