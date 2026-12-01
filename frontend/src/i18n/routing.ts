import { defineRouting } from "next-intl/routing";

// EN/HI/MR (PRD P6). Public pages carry the locale in the URL (/hi/…, /mr/…); English has no
// prefix. Inside the app the profile's language will decide (SYSTEM_ARCHITECTURE §5.4).
export const routing = defineRouting({
  locales: ["en", "hi", "mr"],
  defaultLocale: "en",
  localePrefix: "as-needed",
});

export type Locale = (typeof routing.locales)[number];
