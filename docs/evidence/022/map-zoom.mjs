// Map zoom, pan and reset on the Fenómeno page (spec 022, M4).
import { join } from "node:path"; import { pathToFileURL } from "node:url"; import { writeFileSync } from "node:fs";
const [url, out] = process.argv.slice(2);
const { chromium } = await import(pathToFileURL(join(process.env.PLAYWRIGHT_CORE, "index.mjs")).href);
const b = await chromium.launch({ executablePath: "C:/Program Files/Google/Chrome/Application/chrome.exe", headless: true });
const p = await (await b.newContext({ viewport: { width: 1920, height: 950 } })).newPage();
await p.goto(url, { waitUntil: "networkidle" }); await p.waitForSelector(".st-key-map .js-plotly-plot, [class*='st-key-map'] .js-plotly-plot", { timeout: 60000 }).catch(() => {});
await p.waitForTimeout(4000);
const map = p.locator(".js-plotly-plot").filter({ has: p.locator(".modebar-btn") }).first();
const ranges = () => map.evaluate((el) => ({ x: el._fullLayout.xaxis.range.map((v) => +v.toFixed(1)), y: el._fullLayout.yaxis.range.map((v) => +v.toFixed(1)),
  points: el._fullData.filter((t) => t.mode === "markers").reduce((n, t) => n + t.x.length, 0), lat: el._fullData.filter((t) => t.mode === "markers").flatMap((t) => t.y),
  buttons: [...el.querySelectorAll(".modebar-btn")].map((x) => x.getAttribute("data-title")) }));
const r0 = await ranges(); const box = await map.boundingBox();
await p.mouse.move(box.x + box.width / 2, box.y + box.height / 2); await p.mouse.wheel(0, -600); await p.waitForTimeout(800);
const r1 = await ranges();
await p.mouse.move(box.x + box.width / 2, box.y + box.height / 2); await p.mouse.down(); await p.mouse.move(box.x + box.width / 2 + 120, box.y + box.height / 2 + 40, { steps: 8 }); await p.mouse.up(); await p.waitForTimeout(800);
const r2 = await ranges(); await p.screenshot({ path: join(out, "map-zoomed.png") });
await map.locator('.modebar-btn[data-title*="eset"]').first().click({ force: true }); await p.waitForTimeout(800);
const r3 = await ranges();
const latMin = Math.min(...r0.lat), latMax = Math.max(...r0.lat);
const res = { initial: { x: r0.x, y: r0.y }, buttons: r0.buttons, points: r0.points, latMin, latMax,
  allInside: latMin >= r0.y[0] && latMax <= r0.y[1], afterWheel: { x: r1.x, y: r1.y }, afterDrag: { x: r2.x, y: r2.y }, afterReset: { x: r3.x, y: r3.y },
  zoomed: r1.x[1] - r1.x[0] < r0.x[1] - r0.x[0], panned: r2.x[0] !== r1.x[0], reset: JSON.stringify(r3.x) === JSON.stringify(r0.x) && JSON.stringify(r3.y) === JSON.stringify(r0.y) };
writeFileSync(join(out, "map-zoom.json"), JSON.stringify(res, null, 2) + "\n"); console.log(JSON.stringify(res)); await b.close();
