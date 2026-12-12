/*
 * Pure aggregation for the delivery dashboard (no DOM).
 * Same keys and rules as the pandas `aggregate` in specs/020-delivery-notebook/data-model.md section 5.
 * Node: module.exports. Browser: window.DeliveryAggregate.
 *
 * Output convention: every table is columnar ({column: [values]}); missing values are null (ND).
 */
(function (root, factory) {
  if (typeof module === "object" && module.exports) {
    module.exports = factory();
  } else {
    root.DeliveryAggregate = factory();
  }
})(typeof self !== "undefined" ? self : this, function () {
  "use strict";

  var DAY = 86400;
  var MONTHS = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"];
  var MINUS = "−";
  var BAND_LABELS = ["< 70 km", "70–300 km", "> 300 km"];

  /** Spanish number format: comma decimal, dot thousands, ND when missing. */
  function fmt(x, decimals) {
    if (x === null || x === undefined || !isFinite(x)) return "ND";
    var d = decimals || 0;
    var s = Math.abs(x).toFixed(d);
    var parts = s.split(".");
    var whole = parts[0].replace(/\B(?=(\d{3})+(?!\d))/g, ".");
    var neg = x < 0 && Number(s) !== 0;
    return (neg ? MINUS : "") + whole + (parts[1] ? "," + parts[1] : "");
  }

  function signed(x, decimals) {
    var s = fmt(x, decimals);
    if (s === "ND") return s;
    if (s.charAt(0) === MINUS) return s;
    return Number(Math.abs(x).toFixed(decimals || 0)) === 0 ? s : "+" + s;
  }

  function shiftYear(sec) {
    var d = new Date(sec * 1000);
    var day = d.getUTCDate();
    if (d.getUTCMonth() === 1 && day === 29) day = 28; // same clamp as pandas DateOffset(years=1)
    return (
      Date.UTC(d.getUTCFullYear() - 1, d.getUTCMonth(), day, d.getUTCHours(), d.getUTCMinutes(), d.getUTCSeconds()) / 1000
    );
  }

  /** Bounds [start, end) in Unix seconds of the chosen period and of its reference (one year earlier). */
  function periodBounds(payload, id) {
    var p = null;
    for (var i = 0; i < payload.periods.length; i++) {
      if (payload.periods[i].id === id) p = payload.periods[i];
    }
    if (!p) throw new Error("Unknown period: " + id);
    var start = Date.parse(p.start) / 1000;
    var end = Date.parse(p.end) / 1000;
    return { start: start, end: end, rstart: shiftYear(start), rend: shiftYear(end) };
  }

  function isoDay(sec) {
    return new Date(sec * 1000).toISOString().slice(0, 10);
  }

  function isoTime(sec) {
    return new Date(sec * 1000).toISOString().slice(0, 19) + "Z";
  }

  function areaIndex(payload, area) {
    if (area === "all") return null;
    if (area === "sea") return -1;
    for (var i = 0; i < payload.countries.length; i++) {
      if (payload.countries[i][0] === area) return i;
    }
    return -2; // unknown country: matches nothing
  }

  /** Indices of the events inside [start, end) that pass the magnitude and area filters. */
  function select(payload, filters, start, end) {
    var ev = payload.events;
    var lo = filters.mag_lo;
    var hi = filters.mag_hi;
    var area = areaIndex(payload, filters.area);
    var out = [];
    for (var i = 0; i < ev.t.length; i++) {
      var t = ev.t[i];
      if (t < start || t >= end) continue;
      var m = ev.m[i];
      if (m === null || m === undefined || m < 4) continue; // dashboard scope
      if (m < lo) continue;
      if (hi < 9 && m >= hi) continue; // hi = 9.0 includes 9.0 and above
      if (area !== null && ev.c[i] !== area) continue;
      out.push(i);
    }
    return out;
  }

  function dailySeries(payload, idx, start, end) {
    var ev = payload.events;
    var n = Math.round((end - start) / DAY);
    var counts = [], maxMag = [], strongCum = [], seaCount = [], days = [];
    var k;
    for (k = 0; k < n; k++) {
      counts.push(0);
      maxMag.push(null);
      seaCount.push(0);
      days.push(isoDay(start + k * DAY));
    }
    var strong = [];
    for (k = 0; k < n; k++) strong.push(0);
    for (var j = 0; j < idx.length; j++) {
      var i = idx[j];
      var d = Math.floor((ev.t[i] - start) / DAY);
      if (d < 0 || d >= n) continue;
      counts[d] += 1;
      if (maxMag[d] === null || ev.m[i] > maxMag[d]) maxMag[d] = ev.m[i];
      if (ev.m[i] >= 6) strong[d] += 1;
      if (ev.c[i] === -1) seaCount[d] += 1;
    }
    var run = 0;
    var seaPct = [];
    for (k = 0; k < n; k++) {
      run += strong[k];
      strongCum.push(run);
      seaPct.push(counts[k] > 0 ? (seaCount[k] / counts[k]) * 100 : null);
    }
    return { n: n, days: days, counts: counts, maxMag: maxMag, strongCum: strongCum, seaPct: seaPct };
  }

  function summary(payload, idx) {
    var ev = payload.events;
    var strong = 0, sea = 0, max = null, noDepth = 0;
    for (var j = 0; j < idx.length; j++) {
      var i = idx[j];
      if (ev.m[i] >= 6) strong += 1;
      if (ev.c[i] === -1) sea += 1;
      if (max === null || ev.m[i] > max) max = ev.m[i];
      if (ev.d[i] === null || ev.d[i] === undefined) noDepth += 1;
    }
    return {
      events: idx.length,
      strong: strong,
      max_magnitude: max,
      sea: sea,
      sea_pct: idx.length > 0 ? (sea / idx.length) * 100 : null,
      no_depth: noDepth,
    };
  }

  function change(kind, cur, prev) {
    if (cur === null || prev === null) return null;
    if (kind === "pct") return prev === 0 ? null : ((cur - prev) / prev) * 100;
    return cur - prev;
  }

  function display(kind, kpi, value) {
    if (value === null) return "ND";
    if (kind === "pct") return signed(value, 1) + " %";
    if (kind === "pp") return signed(value, 1) + " pp";
    return signed(value, kpi === "max_magnitude" ? 1 : 0);
  }

  function depthBand(d) {
    if (d < 70) return 0;
    if (d <= 300) return 1;
    return 2;
  }

  function binLabel(b) {
    return fmt(b, 1) + "–" + fmt(b + 0.5, 1);
  }

  /** aggregate(payload, filters) -> object; see the header for the shape. */
  function aggregate(payload, filters) {
    var ev = payload.events;
    var pb = periodBounds(payload, filters.period);
    var cur = select(payload, filters, pb.start, pb.end);
    var prev = select(payload, filters, pb.rstart, pb.rend);
    var sc = summary(payload, cur);
    var sp = summary(payload, prev);
    var j, i, k;

    // kpis
    var spec = [
      ["events", "pct"],
      ["strong", "abs"],
      ["max_magnitude", "abs"],
      ["sea_pct", "pp"],
    ];
    var kpis = { kpi: [], current: [], previous: [], change: [], change_kind: [], change_display: [] };
    spec.forEach(function (s) {
      var ch = change(s[1], sc[s[0]], sp[s[0]]);
      kpis.kpi.push(s[0]);
      kpis.current.push(sc[s[0]]);
      kpis.previous.push(sp[s[0]]);
      kpis.change.push(ch);
      kpis.change_kind.push(s[1]);
      kpis.change_display.push(display(s[1], s[0], ch));
    });

    // daily (aligned by position; the shorter period is padded with null)
    var dc = dailySeries(payload, cur, pb.start, pb.end);
    var dp = dailySeries(payload, prev, pb.rstart, pb.rend);
    var len = Math.max(dc.n, dp.n);
    var daily = {
      position: [],
      day_current: [], events_current: [], max_mag_current: [], strong_cum_current: [], sea_pct_current: [],
      day_previous: [], events_previous: [], max_mag_previous: [], strong_cum_previous: [], sea_pct_previous: [],
    };
    function pad(a, n, k2) {
      return k2 < n ? a[k2] : null;
    }
    for (k = 0; k < len; k++) {
      daily.position.push(k + 1);
      daily.day_current.push(pad(dc.days, dc.n, k));
      daily.events_current.push(pad(dc.counts, dc.n, k));
      daily.max_mag_current.push(pad(dc.maxMag, dc.n, k));
      daily.strong_cum_current.push(pad(dc.strongCum, dc.n, k));
      daily.sea_pct_current.push(pad(dc.seaPct, dc.n, k));
      daily.day_previous.push(pad(dp.days, dp.n, k));
      daily.events_previous.push(pad(dp.counts, dp.n, k));
      daily.max_mag_previous.push(pad(dp.maxMag, dp.n, k));
      daily.strong_cum_previous.push(pad(dp.strongCum, dp.n, k));
      daily.sea_pct_previous.push(pad(dp.seaPct, dp.n, k));
    }

    // map_points (current period only, payload order)
    var points = {
      longitude: [], latitude: [], magnitude: [], depth_km: [], place: [], event_time: [], is_strong: [],
    };
    for (j = 0; j < cur.length; j++) {
      i = cur[j];
      points.longitude.push(ev.lon[i]);
      points.latitude.push(ev.lat[i]);
      points.magnitude.push(ev.m[i]);
      points.depth_km.push(ev.d[i] === undefined ? null : ev.d[i]);
      points.place.push(ev.p[i] || "");
      points.event_time.push(isoTime(ev.t[i]));
      points.is_strong.push(ev.m[i] >= 6);
    }

    // countries: non-sea, current > 0, sorted by current desc then country_id ASCII asc, top 8
    var cc = {}, cp = {};
    cur.forEach(function (x) { if (ev.c[x] >= 0) cc[ev.c[x]] = (cc[ev.c[x]] || 0) + 1; });
    prev.forEach(function (x) { if (ev.c[x] >= 0) cp[ev.c[x]] = (cp[ev.c[x]] || 0) + 1; });
    var rows = Object.keys(cc).map(function (key) {
      var c = payload.countries[Number(key)];
      return { id: c[0], label: c[1], cur: cc[key], prev: cp[key] || 0 };
    });
    rows.sort(function (a, b) {
      if (b.cur !== a.cur) return b.cur - a.cur;
      return a.id < b.id ? -1 : a.id > b.id ? 1 : 0;
    });
    rows = rows.slice(0, 8);
    var countries = { country_id: [], country_label: [], events_current: [], events_previous: [], rank: [] };
    rows.forEach(function (r, n) {
      countries.country_id.push(r.id);
      countries.country_label.push(r.label);
      countries.events_current.push(r.cur);
      countries.events_previous.push(r.prev);
      countries.rank.push(n + 1);
    });

    // magnitude_hist: bins mag_lo, mag_lo+0.5, ... while b < mag_hi and b <= 8.0; events above 8.5 fall in the 8.0 bin
    var binsC = {}, binsP = {};
    function bin(m) {
      return Math.min(Math.floor(m * 2) / 2, 8);
    }
    cur.forEach(function (x) { var b = bin(ev.m[x]); binsC[b] = (binsC[b] || 0) + 1; });
    prev.forEach(function (x) { var b = bin(ev.m[x]); binsP[b] = (binsP[b] || 0) + 1; });
    var hist = { mag_bin: [], label: [], events_current: [], events_previous: [] };
    for (var b = filters.mag_lo; b < filters.mag_hi && b <= 8.0; b += 0.5) {
      hist.mag_bin.push(b);
      hist.label.push(binLabel(b));
      hist.events_current.push(binsC[b] || 0);
      hist.events_previous.push(binsP[b] || 0);
    }

    // depth_bands (events without depth are not counted; see missing)
    var bandsC = [0, 0, 0], bandsP = [0, 0, 0];
    cur.forEach(function (x) { if (ev.d[x] !== null && ev.d[x] !== undefined) bandsC[depthBand(ev.d[x])] += 1; });
    prev.forEach(function (x) { if (ev.d[x] !== null && ev.d[x] !== undefined) bandsP[depthBand(ev.d[x])] += 1; });
    var depth = { depth_band: BAND_LABELS.slice(), events_current: bandsC, events_previous: bandsP };

    return {
      kpis: kpis,
      daily: daily,
      map_points: points,
      countries: countries,
      sea: { sea_current: sc.sea, sea_previous: sp.sea },
      magnitude_hist: hist,
      depth_bands: depth,
      missing: {
        no_depth_current: sc.no_depth,
        no_depth_previous: sp.no_depth,
        out_of_scope: payload.out_of_scope || 0,
      },
      meta: {
        start: isoTime(pb.start),
        end: isoTime(pb.end),
        ref_start: isoTime(pb.rstart),
        ref_end: isoTime(pb.rend),
        days_current: dc.n,
        days_previous: dp.n,
      },
    };
  }

  return { aggregate: aggregate, periodBounds: periodBounds, fmt: fmt, signed: signed, MONTHS: MONTHS };
});
