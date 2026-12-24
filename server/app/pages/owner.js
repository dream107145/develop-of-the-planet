"use strict";
// The session is only kept in this variable: closing or reloading the page forgets it.
let token = "", data = null, timer = 0;
const $ = (id) => document.getElementById(id);
const GROUPS = [["players", "Players"], ["computers", "Computer-run"]];

function make(tag, props = {}, ...children) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) e[k] = v;
  e.append(...children);
  return e;
}
function draw(tag, attributes, text) {
  const e = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [k, v] of Object.entries(attributes)) e.setAttribute(k, v);
  if (text !== undefined) e.textContent = text;
  return e;
}
const full = (n) => Math.round(n).toLocaleString("en");
const short = (n) => new Intl.NumberFormat("en", { notation: "compact", maximumFractionDigits: 1 }).format(n);
const time = (iso) => new Date(iso).toLocaleString([], { dateStyle: "medium", timeStyle: "short" });

async function ask(path, options = {}) {
  const headers = { "Content-Type": "application/json" };
  if (token) headers.Authorization = "Bearer " + token;
  const reply = await fetch("/api/v1/" + path, { ...options, headers });
  const body = reply.status === 204 ? {} : await reply.json().catch(() => ({}));
  if (!reply.ok) {
    const error = new Error(body.error ? body.error.message : "The server does not answer.");
    error.status = reply.status;
    throw error;
  }
  return body;
}

function leave(why = "") {
  clearInterval(timer);
  token = "";
  data = null;
  $("page").hidden = $("leave").hidden = true;
  $("enter").hidden = false;
  $("refused").textContent = why;
  $("when").textContent = "";
  $("body").replaceChildren();
}

$("enter").addEventListener("submit", async (event) => {
  event.preventDefault();
  $("refused").textContent = "";
  try {
    const body = { email: $("email").value, password: $("password").value, digits: $("digits").value };
    token = (await ask("auth/login", { method: "POST", body: JSON.stringify(body) })).token;
    $("password").value = $("digits").value = "";
    data = await ask("admin/overview");
  } catch (error) {
    if (token) ask("auth/logout", { method: "POST" }).catch(() => {});
    return leave(error.message);
  }
  $("enter").hidden = true;
  $("page").hidden = $("leave").hidden = false;
  show();
  timer = setInterval(refresh, 60000);
});
$("leave").addEventListener("click", () => {
  ask("auth/logout", { method: "POST" }).catch(() => {});
  leave();
});
$("planet").addEventListener("change", showPlanet);
$("range").addEventListener("change", showPlanet);

async function refresh() {
  try {
    const fresh = await ask("admin/overview");
    if (!token) return;
    data = fresh;
    show();
  } catch (error) {
    if (error.status === 401 || error.status === 403) return leave("Please sign in again.");
    $("when").textContent = "Old numbers from " + time(data.now) + ". " + error.message;
  }
}

function show() {
  $("when").textContent = "As of " + time(data.now);
  const w = data.watch, lines = [], waits = data.waiting;
  const line = (good, text) =>
    lines.push(make("li", {}, make("span", { className: "mark " + (good ? "good" : "bad"),
      textContent: good ? "✓" : "✕" }), text));
  if (!w || !w.running) line(false, "The watcher does not run, so nobody checks this server.");
  const problems = w ? Object.entries(w.problems).filter(([kind]) => kind !== "waiting") : [];
  for (const [, text] of problems) line(false, text);
  if (w && w.running && !problems.length) line(true, "The server, the clock, the sums and the backups are fine.");
  if (waits.reports + waits.appeals + waits.trades)
    line(false, `Waiting for your decision: ${waits.reports} reported names, ${waits.appeals} appeals, ` +
      `${waits.trades} unusual trades.`);
  const f = w ? w.facts : {}, facts = [];
  if (f.newest_backup) facts.push(`Newest backup: ${time(f.newest_backup)}, ${full(f.backups)} kept.`);
  if (f.drill) facts.push(`Last restore drill: ${time(f.drill.at)}, ${f.drill.what.seconds} s.`);
  if (f.second_place === false) facts.push("Backups are only on this computer.");
  $("health").replaceChildren(make("h2", { textContent: "Server" }), make("ul", {}, ...lines),
    make("p", { className: "facts", textContent: facts.join(" ") }));

  const chosen = $("planet").value;
  $("planet").replaceChildren(...data.planets.map((p, n) => make("option", { value: n, textContent: p.name })));
  if (chosen && data.planets[chosen]) $("planet").value = chosen;
  $("controls").hidden = !data.planets.length;
  showPlanet();
}

function tile(label, value, note = "") {
  return make("div", { className: "card tile" }, make("div", { className: "label", textContent: label }),
    make("div", { className: "value", textContent: value }), make("p", { className: "note", textContent: note }));
}
function table(head, rows, className = "") {
  return make("table", { className }, make("thead", {}, make("tr", {}, ...head.map((h) =>
    make("th", { textContent: h, scope: "col" })))), make("tbody", {}, ...rows.map((r) =>
    make("tr", {}, ...r.map((c) => make("td", { textContent: c ?? "–" }))))));
}

function showPlanet() {
  const p = data.planets[$("planet").value || 0];
  if (!p) return $("body").replaceChildren(make("p", { textContent: "There is no planet yet." }));
  const days = p.days.slice(-Number($("range").value)), last = p.days[p.days.length - 1];
  const everyone = p.countries.players + p.countries.computers, m = p.money;
  const all = Object.values(m).reduce((a, b) => a + b, 0);
  const percent = (n) => (all ? Math.round((100 * (n || 0)) / all) : 0) + "%";
  const series = (key) => GROUPS.map(([g]) => [g, days.map((d) => [d.day, d[g] ? d[g][key] : null])]);
  const parts = [
    make("div", { className: "tiles" },
      tile("Planet time", `Day ${p.day}, ${String(p.hour).padStart(2, "0")}:00`,
        `${p.speed} planet hours in a real hour` + (p.minutes_late > 2 ? `, ${full(p.minutes_late)} minutes late` : "")),
      tile("Countries", full(everyone),
        `${p.countries.players} players, ${p.countries.computers} computer-run, ${p.countries.free} free`),
      tile("Players who decided something", full(p.active_players.day),
        `in the last 24 hours; ${full(p.active_players.week)} in 7 days`),
      tile("Traded on the last full day", last ? full(last.lots) + " lots" : "–", ""),
      tile("Money on the planet", short(all) + " C",
        `treasuries ${percent(m.gov)}, companies ${percent(m.firm)}, households ${percent(m.home)}, ` +
        `for free countries ${percent(m.free)}, reserve and market ${percent(m.other)}`)),
    make("div", { className: "card wide" }, make("h2", { textContent: "Countries in trouble" }), p.trouble.length
      ? table(["Country", "Run by", "On the last full day"], p.trouble.map((t) =>
        [t.country, t.computer ? "computer" : "player", t.why.join("; ")]), "words")
      : make("p", { className: "note", textContent: last ? "None on the last full day." :
        "The first full day is not over yet." })),
  ];
  if (days.length) {
    parts.push(
      make("div", { className: "legend" }, ...GROUPS.map(([g, name]) =>
        make("span", {}, make("span", { className: "key " + g }), name))),
      make("div", { className: "charts" },
        chart("Solvent countries", "Can pay the next day, %", series("solvent"), 100),
        chart("Supplied countries", "Food, water, power and homes at 90% or more, %", series("supplied"), 100),
        chart("Development score", "Middle country, 0 to 100", series("score"), 100),
        chart("Welfare", "Middle country, 0 to 100", series("welfare"), 100),
        chart("Money of treasury and companies", "Middle country, C", series("money")),
        chart("Traded goods", "All countries together, lots a day",
          [["all", days.map((d) => [d.day, d.lots])]], 0, "All")),
    );
  }
  parts.push(
    make("div", { className: "card wide" }, make("h2", { textContent: "Prices inside the countries" }),
      make("p", { className: "note", textContent: "In % of the reference price. The rules allow 50 to 200." }),
      table(["Good", "Lowest", "Middle", "Highest", "Lots traded in 7 days"], p.prices.map((r) =>
        [r.good.replaceAll("_", " "), r.low, r.middle, r.high, full(r.lots_week)]))));
  if (days.length) {
    const cell = (d, g, k) => (d[g] ? (d[g][k] === null ? null : full(d[g][k])) : null);
    const keys = [["solvent", "solvent %"], ["supplied", "supplied %"], ["score", "score"], ["welfare", "welfare"],
      ["money", "money C"]];
    parts.push(make("details", { className: "card wide" }, make("summary", { textContent: "The charts as a table" }),
      table(["Day", "Lots", ...GROUPS.flatMap(([, name]) => keys.map(([, k]) => `${name}: ${k}`))],
        [...days].reverse().map((d) => [d.day, full(d.lots),
          ...GROUPS.flatMap(([g]) => keys.map(([k]) => cell(d, g, k)))]))));
  }
  const open = document.querySelector("#body details");
  $("body").replaceChildren(...parts);
  if (open && open.open) document.querySelector("#body details").open = true;
}

function niceTop(n) {
  if (n <= 0) return 1;
  const unit = 10 ** Math.floor(Math.log10(n));
  return [1, 2, 4, 5, 10].map((k) => k * unit).find((t) => t >= n);
}

function chart(title, unit, series, top = 0, only = "") {
  const W = 420, H = 190, L = 44, R = 14, T = 10, B = 24;
  // The last values in words: where both groups are equal, one line hides the other.
  const named = (g) => only || GROUPS.find(([k]) => k === g)[1];
  const latest = series.map(([g, points]) => [named(g), points[points.length - 1][1]])
    .map(([name, v]) => `${name}: ${v === null ? "–" : v < 10000 ? v.toLocaleString("en") : short(v)}`);
  const card = make("div", { className: "card" }, make("h2", { textContent: title }),
    make("p", { className: "note", textContent: unit }),
    make("p", { className: "note", textContent: "Last day: " + latest.join(", ") }));
  const seen = series.map(([g, points]) => [g, points.filter(([, v]) => v !== null)]).filter(([, v]) => v.length);
  const days = series[0][1].map(([d]) => d), first = days[0], end = days[days.length - 1];
  top = top || niceTop(Math.max(...seen.flatMap(([, v]) => v.map(([, y]) => y)), 0));
  const x = (d) => (end === first ? (L + W - R) / 2 : L + ((d - first) / (end - first)) * (W - L - R));
  const y = (v) => H - B - (v / top) * (H - B - T);
  const svg = draw("svg", { viewBox: `0 0 ${W} ${H}`, tabindex: 0, role: "img",
    "aria-label": `${title}, day ${first} to ${end}. The table below has every value.` });
  for (const share of [0, 0.5, 1]) {
    svg.append(draw("line", { class: "grid", x1: L, x2: W - R, y1: y(top * share), y2: y(top * share) }),
      draw("text", { x: L - 8, y: y(top * share) + 4, "text-anchor": "end" },
        top < 10000 ? (top * share).toLocaleString("en") : short(top * share)));
  }
  for (const d of new Set([first, end]))
    svg.append(draw("text", { x: x(d), y: H - 5, "text-anchor": first === end ? "middle" : d === first ? "start" : "end" },
      "Day " + d));
  for (const [g, points] of seen) {
    let path = "", before = null;
    for (const [d, v] of points) {
      path += (before !== null && d === before + 1 ? "L" : "M") + x(d).toFixed(1) + " " + y(v).toFixed(1);
      before = d;
    }
    const [d, v] = points[points.length - 1];
    svg.append(draw("path", { class: g, d: path }), draw("circle", { class: g, cx: x(d), cy: y(v), r: 4 }));
  }
  if (!seen.length) svg.append(draw("text", { x: W / 2, y: H / 2, "text-anchor": "middle" }, "No values yet"));
  const cross = draw("line", { class: "cross", y1: T, y2: H - B, visibility: "hidden" });
  const tip = make("div", { className: "tip", hidden: true });
  let at = days.length - 1;
  function point(n) {
    at = Math.max(0, Math.min(days.length - 1, n));
    const d = days[at], here = x(d);
    cross.setAttribute("x1", here);
    cross.setAttribute("x2", here);
    cross.setAttribute("visibility", "visible");
    tip.replaceChildren(make("div", { textContent: "Day " + d }), ...series.map(([g, points]) =>
      make("div", {}, make("span", { className: "key " + g }),
        make("strong", { textContent: points[at][1] === null ? "–" : points[at][1].toLocaleString("en") }),
        named(g))));
    tip.hidden = false;
    const box = svg.getBoundingClientRect(), outer = card.getBoundingClientRect();
    const scale = Math.min(box.width / W, box.height / H);
    const left = box.left - outer.left + (box.width - W * scale) / 2 + here * scale;
    // Set from the script, which the page's rules allow; style attributes in the text are not.
    tip.style.top = box.top - outer.top + "px";
    tip.style.left = (left + 12 + tip.offsetWidth > outer.width ? left - 12 - tip.offsetWidth : left + 12) + "px";
  }
  function away() {
    tip.hidden = true;
    cross.setAttribute("visibility", "hidden");
  }
  svg.addEventListener("pointermove", (event) => {
    const p = new DOMPoint(event.clientX, event.clientY).matrixTransform(svg.getScreenCTM().inverse());
    point(end === first ? 0 : Math.round(((p.x - L) / (W - L - R)) * (days.length - 1)));
  });
  svg.addEventListener("pointerleave", away);
  svg.addEventListener("focus", () => point(at));
  svg.addEventListener("blur", away);
  svg.addEventListener("keydown", (event) => {
    if (event.key === "ArrowLeft") point(at - 1);
    else if (event.key === "ArrowRight") point(at + 1);
    else return;
    event.preventDefault();
  });
  svg.append(cross);
  card.append(svg, tip);
  return card;
}
