/*
 * Delivery dashboard: builds the DOM inside <div class="dlv-root" id="dlv-UID"> and redraws every chart with
 * Plotly.react on any filter change. Expects the global `Plotly` and `DeliveryAggregate`.
 * Text that comes from data is always inserted with textContent (or escaped for Plotly hover text).
 */
(function (global) {
  "use strict";

  var BLUE = "#1f4e79";
  var GRAY = "#aeb4bc";
  var ORANGE = "#d97a1c";
  var INK = "#3a3f47";
  var FONT = '"Inter","Segoe UI",system-ui,-apple-system,Roboto,Arial,sans-serif';
  var CONFIG = { displayModeBar: false, responsive: true };
  var EMPTY_MSG = "Sin eventos con estos filtros";

  function agg() {
    return global.DeliveryAggregate;
  }
  function fmt(x, d) {
    return agg().fmt(x, d);
  }

  function el(tag, cls, text, parent) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text !== undefined && text !== null) e.textContent = text;
    if (parent) parent.appendChild(e);
    return e;
  }

  function pad2(n) {
    return n < 10 ? "0" + n : String(n);
  }

  function shortDate(iso) {
    var d = new Date(iso);
    return d.getUTCDate() + " " + agg().MONTHS[d.getUTCMonth()];
  }

  function dateTime(iso) {
    var d = new Date(iso);
    return (
      d.getUTCDate() + " " + agg().MONTHS[d.getUTCMonth()] + " " + d.getUTCFullYear() + ", " +
      pad2(d.getUTCHours()) + ":" + pad2(d.getUTCMinutes()) + " UTC"
    );
  }

  /** "1–31 oct 2026" or "1 ene – 12 dic 2026"; `endIso` is exclusive. */
  function rangeLabel(startIso, endIso) {
    var s = new Date(startIso);
    var e = new Date(new Date(endIso).getTime() - 86400000);
    var m = agg().MONTHS;
    if (s.getUTCFullYear() === e.getUTCFullYear() && s.getUTCMonth() === e.getUTCMonth()) {
      return s.getUTCDate() + "–" + e.getUTCDate() + " " + m[e.getUTCMonth()] + " " + e.getUTCFullYear();
    }
    return (
      s.getUTCDate() + " " + m[s.getUTCMonth()] + (s.getUTCFullYear() !== e.getUTCFullYear() ? " " + s.getUTCFullYear() : "") +
      " – " + e.getUTCDate() + " " + m[e.getUTCMonth()] + " " + e.getUTCFullYear()
    );
  }

  function refLabel(label) {
    return label.replace(/\d{4}/, function (y) {
      return String(Number(y) - 1);
    });
  }

  function esc(s) {
    return String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  }

  function baseLayout(extra) {
    var l = {
      paper_bgcolor: "rgba(0,0,0,0)",
      plot_bgcolor: "rgba(0,0,0,0)",
      font: { family: FONT, size: 13, color: INK },
      margin: { l: 10, r: 10, t: 6, b: 6 },
      showlegend: false,
      hoverlabel: { font: { family: FONT, size: 13 } },
    };
    Object.keys(extra || {}).forEach(function (k) {
      l[k] = extra[k];
    });
    return l;
  }

  function emptyLayout() {
    return baseLayout({
      xaxis: { visible: false },
      yaxis: { visible: false },
      annotations: [
        { text: EMPTY_MSG, showarrow: false, xref: "paper", yref: "paper", x: 0.5, y: 0.5, font: { size: 14, color: "#6b7280" } },
      ],
    });
  }

  var pending = [];
  function draw(div, data, layout) {
    var r = global.Plotly.react(div, data, layout, CONFIG);
    if (r && r.then) pending.push(r);
  }

  function drawEmpty(div) {
    draw(div, [], emptyLayout());
  }

  // ---- Chart builders ---------------------------------------------------------------------------------

  function drawSpark(div, cur, prev, color, rangemode) {
    draw(
      div,
      [
        { type: "scatter", mode: "lines", x: prev.map(function (_, i) { return i; }), y: prev, line: { color: GRAY, width: 1.5 }, hoverinfo: "skip", connectgaps: false },
        { type: "scatter", mode: "lines", x: cur.map(function (_, i) { return i; }), y: cur, line: { color: color, width: 2 }, hoverinfo: "skip", connectgaps: false },
      ],
      baseLayout({
        margin: { l: 0, r: 0, t: 2, b: 2 },
        xaxis: { visible: false },
        yaxis: { visible: false, rangemode: rangemode },
      })
    );
  }

  function drawMap(div, a, outline) {
    var p = a.map_points;
    if (!p.magnitude.length) return drawEmpty(div);
    var normal = { x: [], y: [], s: [], t: [] };
    var strong = { x: [], y: [], s: [], t: [] };
    for (var i = 0; i < p.magnitude.length; i++) {
      var tgt = p.is_strong[i] ? strong : normal;
      tgt.x.push(p.longitude[i]);
      tgt.y.push(p.latitude[i]);
      tgt.s.push(Math.max(4, 3 + (p.magnitude[i] - 3.5) * 3.2));
      tgt.t.push(
        "<b>" + esc(p.place[i] || "Sin lugar") + "</b><br>" + dateTime(p.event_time[i]) +
        "<br>Magnitud " + fmt(p.magnitude[i], 1) + " · Profundidad " +
        (p.depth_km[i] === null ? "ND" : fmt(p.depth_km[i], 1) + " km")
      );
    }
    var traces = [];
    if (outline && outline.lon) {
      traces.push({
        type: "scatter", mode: "lines", x: outline.lon, y: outline.lat,
        line: { color: "#c9ced6", width: 0.8 }, hoverinfo: "skip", connectgaps: false,
      });
    }
    function pts(t, color, opacity) {
      return {
        type: "scattergl", mode: "markers", x: t.x, y: t.y, text: t.t, hoverinfo: "text",
        cliponaxis: false, marker: { color: color, size: t.s, opacity: opacity, line: { width: 0 } },
      };
    }
    traces.push(pts(normal, BLUE, 0.5));
    traces.push(pts(strong, ORANGE, 0.9));
    draw(
      div,
      traces,
      baseLayout({
        xaxis: { range: [-183, 183], visible: false, fixedrange: true },
        yaxis: { range: [-60, 85], visible: false, fixedrange: true },
        hovermode: "closest",
      })
    );
  }

  function drawDaily(div, a) {
    var d = a.daily;
    var total = a.kpis.current[0];
    if (!total) return drawEmpty(div);
    var pos = d.position;
    var n = a.meta.days_current;
    var step = n <= 35 ? 7 : Math.ceil(n / 6);
    var tickvals = [], ticktext = [];
    for (var i = 0; i < n; i += step) {
      tickvals.push(i + 1);
      ticktext.push(shortDate(d.day_current[i]));
    }
    var maxC = Math.max.apply(null, d.events_current.filter(function (v) { return v !== null; }));
    var maxP = Math.max.apply(null, d.events_previous.filter(function (v) { return v !== null; }).concat([0]));
    var top = Math.max(maxC, maxP) * 1.18 || 1;
    var peak = d.events_current.indexOf(maxC);
    var rough = top / 4, mag10 = Math.pow(10, Math.floor(Math.log(rough) / Math.LN10));
    var ystep = [1, 2, 2.5, 5, 10].map(function (f) { return f * mag10; }).filter(function (v) { return v >= rough; })[0];
    var yticks = [];
    ystep = Math.max(1, Math.round(ystep));
    for (var yv = ystep; yv <= top; yv += ystep) yticks.push(yv);
    draw(
      div,
      [
        {
          type: "scatter", mode: "lines", x: pos, y: d.events_previous, customdata: d.day_previous.map(function (s) { return s ? shortDate(s) : ""; }),
          line: { color: GRAY, width: 2 }, hovertemplate: "%{customdata}: %{y}<extra>Año anterior</extra>",
        },
        {
          type: "scatter", mode: "lines", x: pos, y: d.events_current, customdata: d.day_current.map(function (s) { return s ? shortDate(s) : ""; }),
          line: { color: BLUE, width: 2.5 }, hovertemplate: "%{customdata}: %{y}<extra>Periodo</extra>",
        },
      ],
      baseLayout({
        margin: { l: 36, r: 12, t: 10, b: 28 },
        hovermode: "x unified",
        xaxis: { tickvals: tickvals, ticktext: ticktext, range: [0.5, pos.length + 0.5], showgrid: false, zeroline: false, ticks: "", fixedrange: true, showline: true, linecolor: "#c9ced6" },
        yaxis: { range: [0, top], tickvals: yticks, tickformat: ",d", gridcolor: "#e8ebef", zeroline: false, ticks: "", fixedrange: true },
        annotations: [
          {
            x: pos[peak], y: maxC, text: "<b>" + shortDate(d.day_current[peak]) + ": " + fmt(maxC, 0) + "</b>",
            showarrow: false, yshift: 12, xanchor: peak > pos.length * 0.85 ? "right" : "center", font: { color: BLUE, size: 13 },
          },
        ],
      })
    );
  }

  /** Horizontal grouped bars from zero: period above, previous year (gray) below. */
  function drawBarsH(div, labels, cur, prev) {
    if (!labels.length) return drawEmpty(div);
    var max = Math.max.apply(null, cur.concat(prev));
    function txt(arr) {
      return arr.map(function (v) { return fmt(v, 0); });
    }
    draw(
      div,
      [
        {
          type: "bar", orientation: "h", y: labels, x: cur, text: txt(cur), textposition: "outside", constraintext: "none", cliponaxis: false,
          marker: { color: BLUE }, textfont: { color: INK, size: 14 }, hovertemplate: "%{y}: %{x}<extra>Periodo</extra>",
        },
        {
          type: "bar", orientation: "h", y: labels, x: prev, text: txt(prev), textposition: "outside", constraintext: "none", cliponaxis: false,
          marker: { color: GRAY }, textfont: { color: "#6b7280", size: 13 }, hovertemplate: "%{y}: %{x}<extra>Año anterior</extra>",
        },
      ],
      baseLayout({
        margin: { l: 10, r: 40, t: 6, b: 6 },
        barmode: "group", bargap: 0.25, bargroupgap: 0.04,
        xaxis: { visible: false, range: [0, (max || 1) * 1.18], fixedrange: true },
        yaxis: { autorange: "reversed", automargin: true, ticks: "", fixedrange: true, tickfont: { size: 14 } },
      })
    );
  }

  function drawCountries(div, a) {
    var c = a.countries;
    if (!a.kpis.current[0]) return drawEmpty(div);
    var n = Math.min(8, c.country_label.length);
    drawBarsH(div, c.country_label.slice(0, n), c.events_current.slice(0, n), c.events_previous.slice(0, n));
  }

  function drawHist(div, a) {
    var h = a.magnitude_hist;
    if (!a.kpis.current[0] || !h.mag_bin.length) return drawEmpty(div);
    var cx = h.mag_bin.map(function (b) { return b + 0.25; });
    var sx = h.mag_bin.concat([h.mag_bin[h.mag_bin.length - 1] + 0.5]);
    var sy = h.events_previous.concat([h.events_previous[h.events_previous.length - 1]]);
    var max = Math.max.apply(null, h.events_current.concat(h.events_previous));
    draw(
      div,
      [
        {
          type: "bar", x: cx, y: h.events_current, width: h.mag_bin.map(function () { return 0.5; }), customdata: h.label,
          text: h.events_current.map(function (v) { return fmt(v, 0); }), textposition: "outside", constraintext: "none", cliponaxis: false,
          marker: { color: BLUE, line: { color: "#ffffff", width: 1 } }, textfont: { color: INK, size: 13 },
          hovertemplate: "M %{customdata}: %{y}<extra>Periodo</extra>",
        },
        {
          type: "scatter", mode: "lines", x: sx, y: sy, line: { color: GRAY, width: 2, shape: "hv" },
          hoverinfo: "skip",
        },
      ],
      baseLayout({
        margin: { l: 10, r: 10, t: 18, b: 28 },
        xaxis: {
          tickvals: h.mag_bin, ticktext: h.mag_bin.map(function (b) { return fmt(b, b % 1 === 0 ? 0 : 1); }),
          showgrid: false, zeroline: false, ticks: "", fixedrange: true, tickfont: { size: 13 },
        },
        yaxis: { visible: false, range: [0, (max || 1) * 1.15], fixedrange: true },
      })
    );
  }

  function drawDepth(div, a) {
    var d = a.depth_bands;
    if (!a.kpis.current[0]) return drawEmpty(div);
    drawBarsH(div, d.depth_band, d.events_current, d.events_previous);
  }

  // ---- Mount ------------------------------------------------------------------------------------------

  function readJson(id) {
    var node = document.getElementById(id);
    return node ? JSON.parse(node.textContent) : null;
  }

  function option(select, value, text) {
    var o = document.createElement("option");
    o.value = String(value);
    o.textContent = text;
    select.appendChild(o);
  }

  function field(parent, label, id) {
    var wrap = el("div", "dlv-field", null, parent);
    var lab = el("label", "dlv-label", label, wrap);
    lab.setAttribute("for", id);
    return wrap;
  }

  function mount(uid) {
    var root = document.getElementById("dlv-root-" + uid);
    var payload = readJson("dlv-data-" + uid);
    var outline = readJson("dlv-outline-" + uid);
    if (!root || !payload) return;
    root.textContent = "";

    var state = JSON.parse(JSON.stringify(payload.default));

    // The grid lives on an inner shell: container queries on .dlv-root can only restyle its descendants.
    var shell = el("div", "dlv-shell", null, root);

    // Sidebar
    var side = el("aside", "dlv-side", null, shell);
    el("h2", "dlv-side-title", "Filtros", side);
    var fPeriod = field(side, "Periodo (UTC)", "dlv-period-" + uid);
    var selPeriod = el("select", "dlv-select", null, fPeriod);
    selPeriod.id = "dlv-period-" + uid;
    payload.periods.forEach(function (p) { option(selPeriod, p.id, p.label); });
    var fLo = field(side, "Magnitud desde", "dlv-lo-" + uid);
    var selLo = el("select", "dlv-select", null, fLo);
    selLo.id = "dlv-lo-" + uid;
    for (var v = 4; v <= 8.5; v += 0.5) option(selLo, v, fmt(v, 1));
    var fHi = field(side, "Magnitud hasta", "dlv-hi-" + uid);
    var selHi = el("select", "dlv-select", null, fHi);
    selHi.id = "dlv-hi-" + uid;
    for (var w = 4.5; w <= 9; w += 0.5) option(selHi, w, fmt(w, 1));
    var fArea = field(side, "País o mar", "dlv-area-" + uid);
    var selArea = el("select", "dlv-select", null, fArea);
    selArea.id = "dlv-area-" + uid;
    option(selArea, "all", "Todos");
    option(selArea, "sea", "En el mar (sin país)");
    var used = {};
    payload.events.c.forEach(function (c) { if (c >= 0) used[c] = true; });
    Object.keys(used)
      .map(function (k) { return payload.countries[Number(k)]; })
      .sort(function (x, y) { return x[1].localeCompare(y[1], "es"); })
      .forEach(function (c) { option(selArea, c[0], c[1]); });
    var reset = el("button", "dlv-reset", "Quitar filtros", side);
    reset.type = "button";
    var foot = el("div", "dlv-foot", null, side);
    var when = dateTime(payload.reference_time);
    el("p", null, payload.origin === "snapshot" ? "Datos: instantánea pública del " + when + "." : "Datos: base del observatorio, consultada el " + when + ".", foot);
    el("p", null, "Fuente: USGS · Natural Earth.", foot);

    // Main
    var main = el("main", "dlv-main", null, shell);
    var head = el("div", "dlv-head", null, main);
    var titleBox = el("div", null, null, head);
    var title = el("h1", "dlv-title", "", titleBox);
    var legend = el("div", "dlv-legend", null, head);
    var legCur = el("span", "dlv-leg-cur", "", legend);
    var legPrev = el("span", "dlv-leg-prev", "", legend);
    var decl = el("p", "dlv-decl", "", main);
    el("p", "dlv-note", "El periodo reciente puede estar incompleto. Datos descriptivos: no es una predicción ni una evaluación de riesgo.", main);

    var kpiRow = el("section", "dlv-kpis", null, main);
    var kpiDefs = [
      { key: "events", label: "Terremotos", color: BLUE, dec: 0, suffix: "", spark: "events", sub: "por día", mode: "tozero" },
      { key: "strong", label: "Fuertes (M ≥ 6)", color: ORANGE, dec: 0, suffix: "", spark: "strong_cum", sub: "acumulado del periodo", mode: "tozero" },
      { key: "max_magnitude", label: "Magnitud máxima", color: BLUE, dec: 1, suffix: "", spark: "max_mag", sub: "máximo por día", mode: "normal" },
      { key: "sea_pct", label: "En el mar (sin país)", color: BLUE, dec: 1, suffix: " %", spark: "sea_pct", sub: "por día", mode: "tozero" },
    ];
    kpiDefs.forEach(function (k) {
      var tile = el("div", "dlv-kpi", null, kpiRow);
      el("div", "dlv-kpi-label", k.label, tile);
      k.value = el("div", "dlv-kpi-value", "", tile);
      k.value.style.color = k.color;
      k.delta = el("div", "dlv-kpi-delta", "", tile);
      k.sparkDiv = el("div", "dlv-spark", null, tile);
      el("div", "dlv-kpi-sub", k.sub, tile);
    });

    var center = el("section", "dlv-center", null, main);
    var cMap = el("div", "dlv-card", null, center);
    el("h3", "dlv-card-title", "Dónde: cada terremoto en el mapa", cMap);
    var mapDiv = el("div", "dlv-plot dlv-plot-map", null, cMap);
    var mapNote = el("p", "dlv-cap", "", cMap);
    var cDay = el("div", "dlv-card", null, center);
    el("h3", "dlv-card-title", "Cuándo: terremotos por día", cDay);
    var dayDiv = el("div", "dlv-plot dlv-plot-day", null, cDay);

    var detail = el("section", "dlv-detail", null, main);
    var cCty = el("div", "dlv-card", null, detail);
    el("h3", "dlv-card-title", "Países con más terremotos", cCty);
    var ctyDiv = el("div", "dlv-plot dlv-plot-bars", null, cCty);
    var ctyNote = el("p", "dlv-cap", "", cCty);
    var cHist = el("div", "dlv-card", null, detail);
    el("h3", "dlv-card-title", "Magnitud (histograma)", cHist);
    var histCap = el("p", "dlv-cap dlv-cap-top", "", cHist);
    var histDiv = el("div", "dlv-plot dlv-plot-bars", null, cHist);
    var cDep = el("div", "dlv-card", null, detail);
    el("h3", "dlv-card-title", "Profundidad", cDep);
    var depDiv = el("div", "dlv-plot dlv-plot-depth", null, cDep);
    var depNote = el("p", "dlv-cap", "", cDep);

    function sync() {
      selPeriod.value = state.period;
      selLo.value = String(state.mag_lo);
      selHi.value = String(state.mag_hi);
      selArea.value = state.area;
    }

    function update() {
      var t0 = performance.now();
      pending = [];
      var a = agg().aggregate(payload, state);
      var period = payload.periods.filter(function (p) { return p.id === state.period; })[0];
      var ref = period.ref_label || refLabel(period.label); // ref_label since spec 022
      var n = a.kpis.current[0];

      title.textContent =
        "Terremotos de magnitud " + (state.mag_hi >= 9 ? "≥ " + fmt(state.mag_lo, 1) : fmt(state.mag_lo, 1) + " a " + fmt(state.mag_hi, 1)) +
        " · " + period.label;
      legCur.textContent = period.label;
      legPrev.textContent = ref;
      var areaText = selArea.options[selArea.selectedIndex].textContent;
      var days = a.meta.days_current !== a.meta.days_previous ? " (" + a.meta.days_current + " frente a " + a.meta.days_previous + " días)" : "";
      decl.textContent =
        rangeLabel(a.meta.start, a.meta.end) + " (UTC) · " + fmt(n, 0) + " eventos · comparados con " +
        rangeLabel(a.meta.ref_start, a.meta.ref_end) + days + " · " + (state.area === "all" ? "todo el mundo" : areaText) +
        " · unidad: terremotos · sin valor: " + fmt(a.missing.no_depth_current, 0) + " sin profundidad (ND)";

      kpiDefs.forEach(function (k, i) {
        var cur = a.kpis.current[i];
        var prev = a.kpis.previous[i];
        k.value.textContent = cur === null ? "ND" : fmt(cur, k.dec) + k.suffix;
        var kind = a.kpis.change_kind[i];
        var ch = a.kpis.change[i];
        var arrow = ch === null || ch === 0 ? "" : ch > 0 ? "▲ " : "▼ ";
        k.delta.textContent = "";
        el("span", "dlv-delta-main", arrow + a.kpis.change_display[i], k.delta);
        el("span", "dlv-delta-prev", " · " + (prev === null ? "ND" : fmt(prev, k.dec) + k.suffix) + " en " + ref, k.delta);
        drawSpark(k.sparkDiv, a.daily[k.spark + "_current"], a.daily[k.spark + "_previous"], k.color, k.mode);
        void kind;
      });

      drawMap(mapDiv, a, outline);
      mapNote.textContent =
        "En el mar (sin país): " + fmt(a.sea.sea_current, 0) + " eventos, " + fmt(a.kpis.current[3], 1) + " % del total · un punto por terremoto; naranja = M ≥ 6";
      drawDaily(dayDiv, a);
      drawCountries(ctyDiv, a);
      ctyNote.textContent = "Además, " + fmt(a.sea.sea_current, 0) + " en el mar (año anterior: " + fmt(a.sea.sea_previous, 0) + ").";
      drawHist(histDiv, a);
      histCap.textContent = "línea gris: " + ref;
      drawDepth(depDiv, a);
      depNote.textContent = "Sin profundidad (ND): " + fmt(a.missing.no_depth_current, 0) + " eventos. Barras grises: " + ref + ".";
      global.__dlvLastRenderMs = performance.now() - t0;
      Promise.all(pending).then(function () {
        global.__dlvLastRenderMs = performance.now() - t0;
      });
    }

    selPeriod.addEventListener("change", function () { state.period = selPeriod.value; update(); });
    selLo.addEventListener("change", function () {
      state.mag_lo = Number(selLo.value);
      if (state.mag_hi <= state.mag_lo) state.mag_hi = state.mag_lo + 0.5;
      sync();
      update();
    });
    selHi.addEventListener("change", function () {
      state.mag_hi = Number(selHi.value);
      if (state.mag_lo >= state.mag_hi) state.mag_lo = state.mag_hi - 0.5;
      sync();
      update();
    });
    selArea.addEventListener("change", function () { state.area = selArea.value; update(); });
    reset.addEventListener("click", function () {
      state = JSON.parse(JSON.stringify(payload.default));
      sync();
      update();
    });

    sync();
    update();
  }

  function mountAll() {
    var roots = document.querySelectorAll(".dlv-root");
    for (var i = 0; i < roots.length; i++) {
      var r = roots[i];
      if (r.getAttribute("data-mounted")) continue;
      r.setAttribute("data-mounted", "1");
      mount(r.getAttribute("data-uid"));
    }
  }

  global.DeliveryDashboard = { mount: mount, mountAll: mountAll };
  mountAll();
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", mountAll);
})(window);
