// Filter timing and persistence across pages (spec 021, T017: scenarios P6 and P7).
//
//   PLAYWRIGHT_CORE=<folder of playwright-core> node docs/evidence/021/filters.mjs http://localhost:8501
//
// Changes the period, the area and the magnitude (keyboard on the slider) in «Fenómeno», measures the time until the title has
// changed and Streamlit has stopped running, switches to «Calidad del dato» and back, checks the
// filters are kept and that «No aplica en esta página» appears, and finally presses «Quitar filtros».
// Prints one JSON object. Uses the Chrome installed on the machine (never the Playwright Docker image).
import { join } from "node:path";
import { pathToFileURL } from "node:url";

const base = process.argv[2] || "http://localhost:8501";
const { chromium } = await import(pathToFileURL(join(process.env.PLAYWRIGHT_CORE, "index.mjs")).href);
const chrome = process.env.CHROME || "C:/Program Files/Google/Chrome/Application/chrome.exe";

const browser = await chromium.launch({ executablePath: chrome, headless: true });
const page = await (await browser.newContext({ viewport: { width: 1920, height: 1080 } })).newPage();
const out = { steps: [] };

async function settled() {
  await page.waitForTimeout(300);
  for (let i = 0; i < 120; i++) {
    if ((await page.locator('[data-testid="stStatusWidget"]').count()) === 0) return;
    await page.waitForTimeout(100);
  }
}
const title = () => page.locator("h1").first().innerText();
const exceptions = () => page.locator('[data-testid="stException"]').count();

async function choose(label, option) {
  const box = page.locator('[data-testid="stSelectbox"]').filter({ hasText: label });
  const combo = box.getByRole("combobox");
  await ((await combo.count()) ? combo.first() : box).click();
  await page.getByRole("option", { name: option, exact: true }).first().click();
}

async function step(name, action) {
  const before = await title();
  const t0 = Date.now();
  await action();
  await page.waitForFunction((b) => document.querySelector("h1")?.innerText !== b, before, { timeout: 30000 });
  await settled();
  const ms = Date.now() - t0;
  out.steps.push({ step: name, ms, title: await title(), exceptions: await exceptions() });
}

try {
  await page.goto(base + "/", { waitUntil: "networkidle", timeout: 120000 });
  await page.waitForSelector("h1", { timeout: 120000 });
  await settled();
  out.initialTitle = await title();

  await step("periodo = 2025", () => choose("Periodo", "2025"));
  await step("país o mar = En el mar", () => choose("País o mar", "En el mar (sin país)"));
  await step("magnitud desde 6,0 (teclado)", async () => {
    await page.locator('[data-testid="stSlider"] input[type=range]').first().focus();
    for (let i = 0; i < 4; i++) await page.keyboard.press("ArrowRight");
  });

  // Page switch: filters must be kept.
  await page.locator('[data-testid="stSidebarNav"] a').filter({ hasText: "Calidad del dato" }).click();
  await page.waitForFunction(() => document.querySelector("h1")?.innerText.startsWith("Calidad"), null, { timeout: 30000 });
  await settled();
  out.qualityTitle = await title();
  out.notApplicable = await page.getByText("No aplica en esta página").count();
  await page.locator('[data-testid="stSidebarNav"] a').filter({ hasText: "Fenómeno" }).click();
  await page.waitForFunction(() => document.querySelector("h1")?.innerText.startsWith("Terremotos"), null, { timeout: 30000 });
  await settled();
  out.backTitle = await title();
  out.sliderAfterPages = await page.locator('[data-testid="stSlider"] input[type=range]').evaluateAll((t) => t.map((x) => x.getAttribute("aria-valuetext")));

  await step("Quitar filtros", () => page.getByRole("button", { name: "Quitar filtros" }).click());
  out.sliderAfterClear = await page.locator('[data-testid="stSlider"] input[type=range]').evaluateAll((t) => t.map((x) => x.getAttribute("aria-valuetext")));
  out.maxStepMs = Math.max(...out.steps.map((s) => s.ms));
} finally {
  await browser.close();
}
console.log(JSON.stringify(out, null, 2));
