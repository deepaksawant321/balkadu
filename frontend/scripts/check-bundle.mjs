// Bundle budget (NFR-01, SYSTEM_ARCHITECTURE §5.5): the JavaScript a pre-rendered page loads up
// front must stay within the budget, gzipped. Run after `next build`.
import { readFileSync, existsSync } from "node:fs";
import { gzipSync } from "node:zlib";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const BUDGET_KB = 250;
const PAGES = ["en", "hi", "mr"]; // grows as learner pages are added (F4)

let failed = false;
for (const page of PAGES) {
  const html = resolve(root, ".next/server/app", `${page}.html`);
  if (!existsSync(html)) {
    console.error(`missing ${page}.html: run next build first`);
    process.exit(1);
  }
  const srcs = [...new Set([...readFileSync(html, "utf8").matchAll(/<script src="\/_next\/([^"]+)"/g)].map((m) => m[1]))];
  const bytes = srcs.reduce((sum, src) => sum + gzipSync(readFileSync(resolve(root, ".next", src))).length, 0);
  const kb = bytes / 1024;
  const ok = kb <= BUDGET_KB;
  failed ||= !ok;
  console.log(`${ok ? "ok  " : "OVER"} /${page}: ${kb.toFixed(1)} KB gzipped JS in ${srcs.length} files (budget ${BUDGET_KB} KB)`);
}
process.exit(failed ? 1 : 0);
