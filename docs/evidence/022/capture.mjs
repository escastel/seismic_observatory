// Screenshots, layout measures and sidebar-button checks of the panel pages (spec 022, T002).
//
//   PLAYWRIGHT_CORE=<folder of node_modules/playwright-core> CHROME=<path to chrome> \
//     node docs/evidence/022/capture.mjs <url> <outDir> [label] [pages...]
//
//   label  optional word (e.g. before, after) added to the screenshot names; not a page name.
//   pages  any of fenomeno, calidad, tuberia (default: all three) and/or sidebar (sidebar test only).
//
// Uses playwright-core with the Chrome installed on the machine (never the Playwright Docker image).
// Page mode writes <outDir>/<page>[-<label>]-<width>x<height>.png for each size and one measures.json
// (one row per page and size, shape of data-model.md section 4).
// Sidebar mode writes <outDir>/sidebar[-<label>]-<size>-<phase>.png and <outDir>/sidebar.json
// (one row per size and phase, shape of data-model.md section 5). Only the local URL given on the
// command line is opened; no credentials or other addresses are used.
import { mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { pathToFileURL } from "node:url";

const [base = "http://localhost:8501", outDir = "docs/evidence/022/screens", ...rest] = process.argv.slice(2);
const coreDir = process.env.PLAYWRIGHT_CORE;
if (!coreDir) throw new Error("PLAYWRIGHT_CORE must point to the playwright-core folder");
const { chromium } = await import(pathToFileURL(join(coreDir, "index.mjs")).href);
const chrome = process.env.CHROME || "C:/Program Files/Google/Chrome/Application/chrome.exe";

const PAGES = { fenomeno: "/", calidad: "/calidad", tuberia: "/tuberia" };
// Seven viewports: 1920x1080 and 1920x950 (browser on a 1080p screen), laptops, tablet portrait, phone.
const SIZES = [
  [1920, 1080],
  [1920, 950],
  [1536, 730],
  [1366, 768],
  [1024, 768],
  [768, 1024],
  [390, 844],
];
// Sidebar test: 1920x950 and 390x844 only.
const SIDEBAR_SIZES = [
  [1920, 950],
  [390, 844],
];
const COLLAPSE = '[data-testid="stSidebarCollapseButton"]';
const EXPAND = '[data-testid="stExpandSidebarButton"]';
const SIDEBAR = '[data-testid="stSidebar"]';
const MAIN = '[data-testid="stMain"]';

// An optional label is the first argument after outDir that is not a page name.
let label = "";
if (rest.length && !Object.hasOwn(PAGES, rest[0]) && rest[0] !== "sidebar") label = rest.shift();
const only = rest;
const labelPart = label ? `-${label}` : "";
const runPages = only.length === 0 || only.some((p) => Object.hasOwn(PAGES, p));
const runSidebar = only.includes("sidebar");

// Waits until Streamlit has finished its run and the charts have stopped appearing.
async function settle(page) {
  await page.waitForSelector(`${SIDEBAR}, ${COLLAPSE}, ${EXPAND}`, { timeout: 120000 });
  let last = -1;
  for (let i = 0; i < 60; i++) {
    const running = await page.locator('[data-testid="stStatusWidget"]').count();
    const charts = await page.locator(".js-plotly-plot").count();
    if (!running && charts === last) break;
    last = charts;
    await page.waitForTimeout(1000);
  }
  await page.waitForTimeout(1500);
}

// Sidebar state as seen in the page. Visible means a non-empty box that is not hidden by CSS.
async function sidebarState(page) {
  return page.evaluate(
    ({ COLLAPSE, EXPAND, SIDEBAR, MAIN }) => {
      const visible = (el) => {
        if (!el) return false;
        const r = el.getBoundingClientRect();
        const s = getComputedStyle(el);
        return r.width > 0 && r.height > 0 && s.visibility !== "hidden" && s.display !== "none";
      };
      const collapse = document.querySelector(COLLAPSE);
      const expand = document.querySelector(EXPAND);
      const sidebar = document.querySelector(SIDEBAR);
      // Streamlit keeps the folded sidebar in the DOM (moved off screen) and sets aria-expanded.
      const aria = sidebar ? sidebar.getAttribute("aria-expanded") : null;
      const box = sidebar ? sidebar.getBoundingClientRect() : null;
      const sidebarOpen = aria !== null ? aria === "true" : visible(sidebar) && box.right > 100;
      // The collapse button only shows on hover: "offered" means present and not removed by CSS.
      const collapseOffered = !!collapse && getComputedStyle(collapse).display !== "none";
      const expandButtonVisible = visible(expand);
      const expandButtonBox = expandButtonVisible
        ? (({ x, y, width, height }) => ({ x, y, width, height }))(expand.getBoundingClientRect())
        : null;

      // Text elements inside stMain under the expand button: corners and centre of its box.
      let overlapsText = [];
      if (expandButtonBox) {
        const main = document.querySelector(MAIN) || document.querySelector("section.main");
        const { x, y, width, height } = expandButtonBox;
        const points = [
          [x + 1, y + 1],
          [x + width - 1, y + 1],
          [x + 1, y + height - 1],
          [x + width - 1, y + height - 1],
          [x + width / 2, y + height / 2],
        ];
        const found = new Set();
        for (const [px, py] of points) {
          for (const el of document.elementsFromPoint(px, py)) {
            if (expand.contains(el)) continue;
            // Elements are listed top first: anything under an opaque header band is not visible.
            const header = el.closest('header[data-testid="stHeader"]');
            if (header) {
              const bg = getComputedStyle(header).backgroundColor;
              if (bg && bg !== "transparent" && !bg.endsWith(", 0)")) break;
              continue;
            }
            if (!main || !main.contains(el)) continue;
            const ownText = [...el.childNodes]
              .filter((n) => n.nodeType === Node.TEXT_NODE)
              .map((n) => n.textContent.trim())
              .join(" ")
              .trim();
            if (ownText) found.add(`${el.tagName.toLowerCase()}: ${ownText.slice(0, 60)}`);
          }
        }
        overlapsText = [...found];
      }
      return {
        collapseButtonVisible: visible(collapse),
        collapseButtonOffered: collapseOffered,
        expandButtonVisible,
        expandButtonBox,
        overlapsText,
        sidebarOpen,
      };
    },
    { COLLAPSE, EXPAND, SIDEBAR, MAIN },
  );
}

// Folds the sidebar if it is open and the collapse button is there.
async function fold(page) {
  const s = await sidebarState(page);
  if (s.sidebarOpen && s.collapseButtonOffered) {
    await page.locator(SIDEBAR).hover(); // the button appears on hover
    await page.waitForTimeout(300);
    await page.locator(COLLAPSE).first().click({ timeout: 10000, force: true });
    await page.waitForTimeout(800);
  }
}

mkdirSync(outDir, { recursive: true });
const browser = await chromium.launch({ executablePath: chrome, headless: true });
try {
  if (runPages) {
    const measures = [];
    for (const [name, path] of Object.entries(PAGES)) {
      if (only.length && !only.includes(name)) continue;
      for (const [width, height] of SIZES) {
        const context = await browser.newContext({ viewport: { width, height }, deviceScaleFactor: 1 });
        const page = await context.newPage();
        const errors = [];
        page.on("pageerror", (e) => errors.push(String(e)));
        const started = Date.now();
        await page.goto(base + path, { waitUntil: "networkidle", timeout: 120000 });
        await settle(page);
        const loadMs = Date.now() - started;
        const m = await page.evaluate(() => {
          const doc = document.documentElement;
          const main = document.querySelector('[data-testid="stMain"]') || document.querySelector("section.main");
          return {
            innerWidth: window.innerWidth,
            innerHeight: window.innerHeight,
            docScrollWidth: doc.scrollWidth,
            docScrollHeight: doc.scrollHeight,
            mainScrollHeight: main ? main.scrollHeight : null,
            mainClientHeight: main ? main.clientHeight : null,
            charts: document.querySelectorAll(".js-plotly-plot").length,
            exceptions: document.querySelectorAll('[data-testid="stException"]').length,
          };
        });
        const file = `${name}${labelPart}-${width}x${height}.png`;
        await page.screenshot({ path: join(outDir, file), fullPage: false });
        const fitsHeight =
          m.mainScrollHeight !== null ? m.mainScrollHeight <= m.mainClientHeight : m.docScrollHeight <= m.innerHeight;
        const fitsWidth = m.docScrollWidth <= m.innerWidth;
        const row = {
          page: name,
          label,
          width,
          height,
          file,
          loadMs,
          mainScrollHeight: m.mainScrollHeight,
          mainClientHeight: m.mainClientHeight,
          fitsHeight,
          docScrollWidth: m.docScrollWidth,
          innerWidth: m.innerWidth,
          fitsWidth,
          charts: m.charts,
          exceptions: m.exceptions,
          pageErrors: errors,
        };
        measures.push(row);
        console.log(
          `${name} ${width}x${height}: height ${fitsHeight ? "fits" : "scrolls"}, width ${fitsWidth ? "fits" : "overflows"}, charts ${m.charts}, exceptions ${m.exceptions}, ${loadMs} ms`,
        );
        await context.close();
      }
    }
    writeFileSync(join(outDir, "measures.json"), JSON.stringify(measures, null, 2) + "\n");
  }

  if (runSidebar) {
    const rows = [];
    for (const [width, height] of SIDEBAR_SIZES) {
      const tag = `sidebar${labelPart}-${width}x${height}`;
      const context = await browser.newContext({ viewport: { width, height }, deviceScaleFactor: 1 });
      const page = await context.newPage();
      const errors = [];
      page.on("pageerror", (e) => errors.push(String(e)));
      await page.goto(base + "/", { waitUntil: "networkidle", timeout: 120000 });
      await settle(page);

      // Records the state, then takes the screenshot for this phase.
      const record = async (phase, extra = {}) => {
        const state = await sidebarState(page);
        const file = `${tag}-${phase}.png`;
        await page.screenshot({ path: join(outDir, file), fullPage: false });
        rows.push({ width, height, label, phase, ...extra, ...state, file, pageErrors: errors.length });
        console.log(`${width}x${height} ${phase}: open ${state.sidebarOpen}, collapse offered ${state.collapseButtonOffered}, expand ${state.expandButtonVisible}`);
      };
      // Records the state before an expand click, clicks if possible, then takes the screenshot.
      const clickExpand = async (phase, extra = {}) => {
        const pre = await sidebarState(page);
        const clicked = pre.expandButtonVisible;
        if (clicked) {
          await page.locator(EXPAND).first().click({ timeout: 10000 });
          await page.waitForTimeout(800);
        }
        const post = await sidebarState(page);
        const file = `${tag}-${phase}.png`;
        await page.screenshot({ path: join(outDir, file), fullPage: false });
        rows.push({
          width,
          height,
          label,
          phase,
          ...extra,
          ...pre,
          clicked,
          sidebarOpenAfterClick: post.sidebarOpen,
          file,
          pageErrors: errors.length,
        });
        console.log(`${width}x${height} ${phase}: clicked ${clicked}, open after click ${post.sidebarOpen}`);
      };

      // inicial: state on load.
      await record("inicial");

      // tras-scroll: fold if possible, then scroll the main container by 600 px.
      await fold(page);
      await page.evaluate(
        ({ MAIN }) => {
          const main = document.querySelector(MAIN) || document.querySelector("section.main");
          if (main) main.scrollTop = 600;
        },
        { MAIN },
      );
      await page.waitForTimeout(500);
      await record("tras-scroll", {
        mainScrollTop: await page.evaluate(
          ({ MAIN }) => {
            const main = document.querySelector(MAIN) || document.querySelector("section.main");
            return main ? main.scrollTop : null;
          },
          { MAIN },
        ),
      });

      // tras-abrir: press the expand button (if it is there) and check that the sidebar opens.
      await clickExpand("tras-abrir");

      // tras-recargar-plegado: fold, reload and check the state, twice.
      for (let cycle = 1; cycle <= 2; cycle++) {
        await fold(page);
        await page.reload({ waitUntil: "networkidle", timeout: 120000 });
        await settle(page);
        await record("tras-recargar-plegado", { cycle });
      }

      // tras-ensanchar (only from 390x844): with the sidebar folded, widen to 1920x950 and open it.
      if (width === 390) {
        await fold(page);
        await page.setViewportSize({ width: 1920, height: 950 });
        await page.waitForTimeout(1000);
        await clickExpand("tras-ensanchar", { viewportWidened: 1920, viewportHeightWidened: 950 });
      }
      await context.close();
    }
    writeFileSync(join(outDir, "sidebar.json"), JSON.stringify(rows, null, 2) + "\n");
  }
} finally {
  await browser.close();
}
