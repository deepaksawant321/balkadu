import createMiddleware from "next-intl/middleware";

import { routing } from "./i18n/routing";

// Next.js 16 calls middleware "proxy". Locale detection and prefixes only; no auth decisions here.
export default createMiddleware(routing);

export const config = {
  // Everything except API routes, Next internals and files with an extension.
  // "\\." in the source is a literal dot in the pattern; a single "\." collapses to "." and
  // would skip every path longer than one character.
  matcher: "/((?!api|_next|_vercel|.*\\..*).*)",
};
