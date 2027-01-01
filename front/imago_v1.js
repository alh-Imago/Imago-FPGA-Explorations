/* imago.js: puts the values of the design into your page. In the page:
     <script src="/imago.js"></script>
     <span data-imago="pressure"></span>            the value, as set on page 2
     <span data-imago="pressure.unit"></span>       also .label .at .raw .why
     <meter data-imago="pressure"></meter>          a bar; its ends are the sensor's range
   Each box gets data-state: ok, outside, old, none, unknown, gone. Style it: [data-state=old]{color:#999}
   A value that is not fresh is never shown as if it were: the box says -- and its title says why.
   If the card holds another design than the one this page belongs to, no box gets a value and a note at the foot of the page says so.
   For your own script:  imago.on(values => { if (values.pressure.ok) draw(values.pressure.value) })   */
(() => {
  const m = location.pathname.match(/^\/(?:pages|d)\/([^/]+)\//), base = m ? "/d/" + m[1] : "";     // the design this page belongs to
  const calls = []; let names = null, last = {}, good = true, note = "";
  const state = v => !v ? "unknown" : v.ok ? (v.outside ? "outside" : "ok") : v.last ? "old" : "none";
  function fill(all, gone) {
    for (const e of document.querySelectorAll("[data-imago]")) {
      const [n, part] = e.dataset.imago.split("."), v = all[n], d = (names || {})[n] || {}, s = gone ? "gone" : state(v);
      if (e.dataset.state !== s) e.dataset.state = s;
      e.title = gone ? "the program does not answer" : !v ? "no value is called " + n : v.why || "";
      if (part === "unit" || part === "label") { put(e, d[part] ?? "?"); continue }
      if (part) { put(e, gone || !v ? "--" : String(v[part] ?? "")); continue }
      if ("value" in e && e.tagName !== "LI") {
        if (d.least != null) { e.min = Math.min(d.least, d.most); e.max = Math.max(d.least, d.most) }
        e.value = !gone && v && v.ok ? v.value : e.tagName === "INPUT" ? "" : (d.least ?? 0);
      } else put(e, gone ? "--" : !v ? n + "?" : v.text);
    }
    const t = gone ? "The program does not answer" : Object.values(all).some(v => v.played) ? "Made-up values, no card" : good ? "" : note; let b = document.getElementById("imago-note");
    if (t && !b) { b = document.createElement("div"); b.id = "imago-note"; b.setAttribute("role", "status"); b.style.cssText = "position:fixed;right:0;bottom:0;padding:.3rem .7rem;background:#7a5200;color:#fff;font:14px system-ui,sans-serif;z-index:9999"; document.body.append(b) }
    if (!t && b) b.remove(); else if (b) put(b, t[0].toUpperCase() + t.slice(1));
  }
  const put = (e, t) => { if (e.textContent !== t) e.textContent = t };
  async function get(p) { const r = await fetch(p, { cache: "no-store" }); if (!r.ok) throw Error(r.status); if (r.headers.has("X-Imago-Good")) { good = r.headers.get("X-Imago-Good") === "1"; note = decodeURIComponent(r.headers.get("X-Imago-State") || "") } return r.json() }
  let timer = 0;
  async function round(n) {
    clearTimeout(timer); if (document.hidden) { timer = setTimeout(round, 1000, n); return }                 // a page nobody sees does not keep the card busy
    try { if (!names || n % 10 === 0) names = await get(base + "/names"); last = await get(base + "/values"); fill(last, false); for (const f of calls) try { f(last, names) } catch (e) { console.error(e) } }
    catch (e) { names = null; fill(last, true) }
    clearTimeout(timer); timer = setTimeout(round, 1000, n + 1);
  }
  window.imago = { on: f => calls.push(f), get values() { return last } };
  document.addEventListener("visibilitychange", () => { if (!document.hidden && names !== undefined) round(0) });
  document.readyState === "loading" ? addEventListener("DOMContentLoaded", () => round(0)) : round(0);
})();
