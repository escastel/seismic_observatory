// Screenshots and layout measures of the three panel pages (spec 021, T018).
//
//   PLAYWRIGHT_CORE=<folder of node_modules/playwright-core> CHROME=<path to chrome> \
//     node docs/evidence/021/capture.mjs http://localhost:8501 docs/evidence/021/screens [page ...]
//
// Uses playwright-core with the Chrome installed on the machine (never the Playwright Docker image).
// For every page and size it saves <page>-<width>x<height>.png and one measures.json with the scroll
// sizes of the document and of Streamlit's own scroll container (stMain), which is where the content
// overflows. No credentials or addresses other than the local URL given on the command line.
import { mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { pathToFileURL } from "node:url";

const [base = "http://localhost:8501", outDir = "docs/evidence/021/screens", ...only] = process.argv.slice(2);
const coreDir = process.env.PLAYWRIGHT_CORE;
if (!coreDir) throw new Error("PLAYWRIGHT_CORE must point to the playwright-core folder");
const { chromium } = await import(pathToFileURL(join(coreDir, "index.mjs")).href);
const chrome = process.env.CHROME || "C:/Program Files/Google/Chrome/Application/chrome.exe";

const PAGES = { fenomeno: "/", calidad: "/calidad", tuberia: "/tuberia" };
// 1920x950: the viewport a browser leaves on a 1920x1080 screen (tabs, address bar, taskbar).
const SIZES = [
  [1920, 1080],
  [1920, 950],
  [1024, 768],
  [390, 844],
];

mkdirSync(outDir, { recursive: true });
const browser = await chromium.launch({ executablePath: chrome, headless: true });
const measures = [];
try {
  for (const [name, path] of Object.entries(PAGES)) {
    if (only.length && !only.includes(name)) continue;
    for (const [width, height] of SIZES) {
      const context = await browser.newContext({ viewport: { width, height }, deviceScaleFactor: 1 });
      const page = await context.newPage();
      const errors = [];
      page.on("pageerror", (e) => errors.push(String(e)));
      const started = Date.now();
      await page.goto(base + path, { waitUntil: "networkidle", timeout: 120000 });
      // Streamlit renders after the websocket run finishes: wait until the "running" widget is gone
      // and the charts have stopped appearing.
      await page.waitForSelector('[data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"]', { timeout: 120000 });
      let last = -1;
      for (let i = 0; i < 60; i++) {
        const running = await page.locator('[data-testid="stStatusWidget"]').count();
        const charts = await page.locator(".js-plotly-plot").count();
        if (!running && charts === last) break;
        last = charts;
        await page.waitForTimeout(1000);
      }
      await page.waitForTimeout(1500);
      const loadMs = Date.now() - started;
      const m = await page.evaluate(() => {
        const doc = document.documentElement;
        const main = document.querySelector('[data-testid="stMain"]') || document.querySelector("section.main");
        const exc = document.querySelectorAll('[data-testid="stException"], .stException').length;
        return {
          innerWidth: window.innerWidth,
          innerHeight: window.innerHeight,
          docScrollWidth: doc.scrollWidth,
          docScrollHeight: doc.scrollHeight,
          mainScrollWidth: main ? main.scrollWidth : null,
          mainClientWidth: main ? main.clientWidth : null,
          mainScrollHeight: main ? main.scrollHeight : null,
          mainClientHeight: main ? main.clientHeight : null,
          charts: document.querySelectorAll(".js-plotly-plot").length,
          exceptions: exc,
        };
      });
      const file = `${name}-${width}x${height}.png`;
      await page.screenshot({ path: join(outDir, file), fullPage: false });
      const fitsHeight = m.mainScrollHeight !== null ? m.mainScrollHeight <= m.mainClientHeight : m.docScrollHeight <= m.innerHeight;
      const fitsWidth = Math.max(m.docScrollWidth, m.mainScrollWidth || 0) <= m.innerWidth;
      const row = { page: name, width, height, file, loadMs, fitsHeight, fitsWidth, pageErrors: errors, ...m };
      measures.push(row);
      console.log(`${name} ${width}x${height}: height ${fitsHeight ? "fits" : "scrolls"}, width ${fitsWidth ? "fits" : "overflows"}, charts ${m.charts}, exceptions ${m.exceptions}, ${loadMs} ms`);
      await context.close();
    }
  }
} finally {
  await browser.close();
}
writeFileSync(join(outDir, "measures.json"), JSON.stringify(measures, null, 2) + "\n");
