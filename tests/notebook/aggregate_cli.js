// Reads {"payload": ..., "filters": [...]} from stdin; writes one compact aggregate per filter as JSON to stdout.
"use strict";
const path = require("path");
const { aggregate } = require(path.join(__dirname, "..", "..", "dashboard", "assets", "delivery_aggregate.js"));

function compact(a) {
  const k = a.kpis;
  const kpis = {};
  k.kpi.forEach((name, i) => {
    kpis[name] = { current: k.current[i], previous: k.previous[i] };
  });
  const d = a.daily;
  const daily = d.position.map((position, i) => ({
    position,
    events_current: d.events_current[i],
    events_previous: d.events_previous[i],
    max_mag_current: d.max_mag_current[i],
    max_mag_previous: d.max_mag_previous[i],
    strong_cum_current: d.strong_cum_current[i],
    strong_cum_previous: d.strong_cum_previous[i],
    sea_pct_current: d.sea_pct_current[i],
    sea_pct_previous: d.sea_pct_previous[i],
  }));
  const c = a.countries;
  const countries = c.country_id.map((country_id, i) => ({
    country_id,
    events_current: c.events_current[i],
    events_previous: c.events_previous[i],
  }));
  const h = a.magnitude_hist;
  const magnitude_hist = h.mag_bin.map((bin, i) => ({
    bin,
    events_current: h.events_current[i],
    events_previous: h.events_previous[i],
  }));
  const p = a.depth_bands;
  const depth_bands = p.depth_band.map((band, i) => ({
    band,
    events_current: p.events_current[i],
    events_previous: p.events_previous[i],
  }));
  return {
    kpis,
    daily,
    countries,
    sea: { current: a.sea.sea_current, previous: a.sea.sea_previous },
    magnitude_hist,
    depth_bands,
    missing: { no_depth_current: a.missing.no_depth_current, no_depth_previous: a.missing.no_depth_previous },
    map_points_count: a.map_points.magnitude.length,
  };
}

let raw = "";
process.stdin.setEncoding("utf8");
process.stdin.on("data", (chunk) => (raw += chunk));
process.stdin.on("end", () => {
  const input = JSON.parse(raw);
  const { aggregate: agg } = { aggregate };
  process.stdout.write(JSON.stringify(input.filters.map((f) => compact(agg(input.payload, f)))));
});
