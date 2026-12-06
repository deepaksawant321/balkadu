// Renders public/icons/icon.svg to the PNG sizes an installable app needs. Run: node scripts/make-icons.mjs
// Uses the Chrome already on the machine, so nothing is downloaded.
import { readFileSync } from "node:fs";
import { chromium } from "@playwright/test";

const svg = readFileSync(new URL("../public/icons/icon.svg", import.meta.url), "utf8");
const browser = await chromium.launch({ channel: "chrome" });
for (const size of [192, 512]) {
  const page = await browser.newPage({ viewport: { width: size, height: size } });
  await page.setContent(`<body style="margin:0">${svg.replace("<svg ", `<svg width="${size}" height="${size}" `)}</body>`);
  await page.screenshot({ path: new URL(`../public/icons/icon-${size}.png`, import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, "$1"), omitBackground: true });
  await page.close();
}
await browser.close();
console.log("wrote icon-192.png and icon-512.png");
