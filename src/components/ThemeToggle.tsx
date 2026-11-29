"use client";
import { useEffect, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { Moon, Sun } from "lucide-react";
import { cn } from "@/components/ui/primitives";

export type Theme = "dark" | "light";
export const THEME_KEY = "kyro-theme";

/** Runs in <head> before paint so the saved theme never flashes. Dark is the default. */
export const themeScript = `(function(){try{var t=localStorage.getItem("${THEME_KEY}");if(t!=="light")t="dark";var c=document.documentElement.classList;c.remove("dark","light");c.add(t);}catch(e){document.documentElement.classList.add("dark");}})();`;

export function ThemeToggle({ className }: { className?: string }) {
  const [theme, setTheme] = useState<Theme>("dark");
  useEffect(() => setTheme(document.documentElement.classList.contains("light") ? "light" : "dark"), []);

  const flip = () => {
    const next: Theme = theme === "dark" ? "light" : "dark";
    const c = document.documentElement.classList;
    c.remove("dark", "light");
    c.add(next);
    try { localStorage.setItem(THEME_KEY, next); } catch {}
    setTheme(next);
  };

  return (
    <button onClick={flip} aria-label={theme === "dark" ? "Switch to light theme" : "Switch to dark theme"} title={theme === "dark" ? "Light theme" : "Dark theme"}
      className={cn("relative grid h-9 w-9 place-items-center overflow-hidden rounded-lg text-mist-400 transition-colors hover:bg-white/[0.06] hover:text-white", className)}>
      <AnimatePresence mode="wait" initial={false}>
        <motion.span key={theme} initial={{ y: 14, opacity: 0, rotate: -60 }} animate={{ y: 0, opacity: 1, rotate: 0 }} exit={{ y: -14, opacity: 0, rotate: 60 }} transition={{ duration: 0.3, ease: [0.16, 1, 0.3, 1] }}>
          {theme === "dark" ? <Sun className="h-[18px] w-[18px]" /> : <Moon className="h-[18px] w-[18px]" />}
        </motion.span>
      </AnimatePresence>
    </button>
  );
}
