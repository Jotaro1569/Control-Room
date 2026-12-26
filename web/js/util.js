// Small helpers. Text always goes in as text, never as HTML, because titles and comments come from outside.
const SVG = "http://www.w3.org/2000/svg";
function fill(el, props, kids) {
  for (const [k, v] of Object.entries(props || {})) {
    if (v === null || v === undefined || v === false) continue;
    if (k === "class") el.setAttribute("class", v);
    else if (k === "style") for (const [p, x] of Object.entries(v)) el.style.setProperty(p, x);
    else if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else if (k in el && !(el instanceof SVGElement) && typeof v !== "string") el[k] = v;
    else if (k === "value") el.value = v;
    else el.setAttribute(k, v === true ? "" : v);
  }
  el.append(...kids.flat(9).filter((c) => c !== null && c !== undefined && c !== false));
  return el;
}
export const h = (tag, props, ...kids) => fill(document.createElement(tag), props, kids);
export const s = (tag, props, ...kids) => fill(document.createElementNS(SVG, tag), props, kids);

const csrf = document.querySelector("meta[name=csrf]").content;
export class Fail extends Error { constructor(kind, message) { super(message); this.kind = kind; } }
export async function api(path, body, method) {
  let r;
  try {
    r = await fetch(path, body === undefined && !method ? {} : {
      method: method || "POST", headers: { "X-CSRF": csrf, "Content-Type": "application/json" },
      body: typeof body === "string" ? body : JSON.stringify(body || {}) });
  } catch { throw new Fail("offline", "Control Room isn't running. Double-click Start Control Room to open it again."); }
  const d = await r.json().catch(() => ({}));
  if (!r.ok) throw new Fail(d.error?.kind || "bad", d.error?.message || "That didn't work. Try again.");
  return d;
}
export const csrfToken = csrf;

const nf = new Intl.NumberFormat("en-IN");
const nfc = new Intl.NumberFormat("en", { notation: "compact", maximumFractionDigits: 1 });
export const num = (n) => (n === null || n === undefined ? "–" : Math.abs(n) >= 100000 ? nfc.format(n) : new Intl.NumberFormat("en").format(Math.round(n)));
export const pct = (x, d = 0) => (x === null || x === undefined ? "–" : (x * 100).toFixed(d) + "%");
export const clock = (t) => `${Math.floor(Math.max(0, Math.round(t)) / 60)}:${String(Math.max(0, Math.round(t)) % 60).padStart(2, "0")}`;
export const secs = (t) => (t === null || t === undefined ? "–" : t < 10 ? t.toFixed(1) + " s" : Math.round(t) + " s");
export const day = (t) => new Date(typeof t === "number" ? t * 1000 : t + "T12:00:00").toLocaleDateString(undefined, { day: "numeric", month: "short" });
export const dateTime = (t) => new Date(t * 1000).toLocaleString(undefined, { day: "numeric", month: "short", hour: "numeric", minute: "2-digit" });
export function ago(t) {
  if (!t) return "never";
  const m = Math.round((Date.now() / 1000 - t) / 60);
  if (m < 1) return "just now";
  if (m < 60) return m + " min ago";
  if (m < 60 * 36) return Math.round(m / 60) + " h ago";
  return Math.round(m / 1440) + " days ago";
}
export const times = (x) => (x >= 10 ? Math.round(x) : x.toFixed(1)) + "x";

export function toast(text, kind = "") {
  const t = h("div", { class: "toast " + kind }, text);
  document.getElementById("toasts").append(t);
  setTimeout(() => t.remove(), 6500);
}
const ICONS = {
  yt: "M3 6.500c0-1.500 1-2.500 2.500-2.700C8 3.500 16 3.500 18.500 3.800 20 4 21 5 21 6.500c.300 3 .300 6 0 9-.2 1.500-1 2.500-2.500 2.700-3.500.300-9.500.300-13 0C4 18 3 17 3 15.500c-.300-3-.300-6 0-9ZM10 7.800v6.400l5.500-3.200Z",
  ig: "M7.500 3h9A4.500 4.500 0 0 1 21 7.500v9a4.500 4.500 0 0 1-4.500 4.500h-9A4.500 4.500 0 0 1 3 16.500v-9A4.500 4.500 0 0 1 7.500 3Zm0 2A2.500 2.500 0 0 0 5 7.500v9A2.500 2.500 0 0 0 7.500 19h9a2.500 2.500 0 0 0 2.500-2.500v-9A2.500 2.500 0 0 0 16.500 5ZM12 7.500a4.500 4.500 0 1 1 0 9 4.500 4.500 0 0 1 0-9Zm0 2a2.500 2.500 0 1 0 0 5 2.500 2.500 0 0 0 0-5Zm4.800-3.300a1 1 0 1 1 0 2 1 1 0 0 1 0-2Z",
  post: "M12 4l5.500 5.500-1.500 1.500-3-3V16h-2V8l-3 3-1.500-1.500ZM4 15h2v4h12v-4h2v6H4Z",
  pen: "M4 16.200 15.300 4.900a1.800 1.800 0 0 1 2.500 0l1.300 1.300a1.800 1.800 0 0 1 0 2.500L7.800 20H4Zm2 .800V18h1l8-8-1-1ZM13 18h7v2h-7Z",
  plug: "M8 3h2v5h4V3h2v5h2v4a6 6 0 0 1-5 5.900V21h-2v-3.100A6 6 0 0 1 6 12V8h2Zm0 7v2a4 4 0 0 0 8 0v-2Z",
  chat: "M4 4h16v12H9.500L5 20v-4H4Zm2 2v8h1v1.700L8.800 14H18V6Z",
  close: "M6.400 5 12 10.600 17.600 5 19 6.400 13.400 12 19 17.600 17.600 19 12 13.400 6.400 19 5 17.600 10.600 12 5 6.400Z",
  refresh: "M12 5a7 7 0 0 1 5.700 3H15v2h6V4h-2v2.400A9 9 0 1 0 21 12h-2a7 7 0 1 1-7-7Z",
  play: "M8 5v14l11-7Z", send: "M12 5l6 6-1.400 1.400L13 8.800V19h-2V8.800l-3.600 3.600L6 11Z", stop: "M7 7h10v10H7Z",
  plus: "M11 5h2v6h6v2h-6v6h-2v-6H5v-2h6Z", back: "M10.800 6 5 12l5.800 6 1.400-1.400L8.700 13H19v-2H8.700l3.500-3.600Z",
  out: "M13 4h7v7h-2V7.400l-8.300 8.300-1.400-1.400L16.600 6H13ZM5 6h5v2H6v10h10v-4h2v6H4V6Z", trash: "M9 3h6v2h5v2H4V5h5ZM6 9h12l-1 12H7Zm2.200 2 .6 8h6.400l.6-8Z",
};
export const icon = (n, cls = "") => s("svg", { class: "ico " + cls, viewBox: "0 0 24 24", "aria-hidden": "true" }, s("path", { d: ICONS[n], fill: "currentColor", "fill-rule": "evenodd" }));
export const plat = (p) => icon(p === "youtube" ? "yt" : "ig", p);

const tip = document.getElementById("tip");
export function showTip(ev, head, rows) {
  tip.replaceChildren(h("div", { class: "tip-h" }, head), ...rows.map(([v, l, c]) => h("div", { class: "tip-r" },
    c ? h("i", { class: "key " + c }) : null, h("b", null, v), h("span", null, l))));
  tip.hidden = false;
  const r = tip.getBoundingClientRect(), x = ev.clientX, y = ev.clientY;
  tip.style.left = Math.max(8, Math.min(innerWidth - r.width - 8, x + 14 + r.width > innerWidth ? x - r.width - 14 : x + 14)) + "px";
  tip.style.top = Math.max(8, Math.min(innerHeight - r.height - 8, y - r.height - 12 < 8 ? y + 18 : y - r.height - 12)) + "px";
}
export const hideTip = () => { tip.hidden = true; };
export const thumb = (it, cls = "") => {
  const im = h("img", { class: "thumb " + cls, src: "/thumb/" + encodeURIComponent(it.id), alt: "", loading: "lazy" });
  im.addEventListener("error", () => im.replaceWith(h("span", { class: "thumb none " + cls })));
  return im;
};
export function empty(title, text, ...actions) {
  return h("div", { class: "empty" }, h("h3", null, title), h("p", null, text), actions.length ? h("div", { class: "row" }, actions) : null);
}
export const tableOf = (label, heads, rows) => h("details", { class: "astable" }, h("summary", null, label),
  h("div", { class: "scroll" }, h("table", null, h("thead", null, h("tr", null, heads.map((x) => h("th", null, x)))),
    h("tbody", null, rows.map((r) => h("tr", null, r.map((c) => h("td", null, c))))))));
