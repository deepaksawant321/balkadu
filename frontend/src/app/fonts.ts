import { Anek_Devanagari, Anek_Latin, Baloo_2, Mukta } from "next/font/google";

// Self-hosted at build time by next/font: no request to Google from the learner's browser.
// Latin + Devanagari subsets only (EN/HI/MR). Exposed as CSS variables used by tokens.css.
export const mukta = Mukta({
  subsets: ["latin", "devanagari"],
  weight: ["400", "500", "600", "700"],
  variable: "--font-mukta",
  display: "swap",
});
export const anekLatin = Anek_Latin({ subsets: ["latin"], variable: "--font-anek-latin", display: "swap", preload: false });
export const anekDevanagari = Anek_Devanagari({
  subsets: ["devanagari"],
  variable: "--font-anek-devanagari",
  display: "swap",
  preload: false,
});
export const baloo = Baloo_2({ subsets: ["latin", "devanagari"], variable: "--font-baloo", display: "swap", preload: false });

export const fontVariables = [mukta, anekLatin, anekDevanagari, baloo].map((f) => f.variable).join(" ");
