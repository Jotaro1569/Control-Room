// Small helpers. Text always goes in as text, never as HTML, because titles and comments come from outside.
import { move, leave, openDialog, settle } from "./motion.js";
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
/** True on a paired phone. The server decides what a phone may do; this only decides what to show. */
export const onPhone = document.querySelector("meta[name=place]").content === "phone";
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
  } catch { throw new Fail("offline", onPhone ? "Can't reach your PC. It may be asleep, or one of you is on a different Wi-Fi." : "Control Room isn't running. Double-click Start Control Room to open it again."); }
  const d = await r.json().catch(() => ({}));
  if (d.error?.kind === "unpaired") location.reload();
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
  const t = h("div", { class: "toast " + kind }, text), box = document.getElementById("toasts"); box.append(t);
  move(t, { opacity: [0, 1], transform: ["translateY(24px)", "none"] }, 420);
  const go = async () => { if (t.going) return; t.going = true; await leave(t, { opacity: 0, transform: "translateY(12px)" }, 200); t.remove(); };
  t.addEventListener("click", go); setTimeout(go, 6500);
}
/** Ask before something that can't be undone. Opens from the button that was pressed. */
export function sure(title, text, yes) {
  return new Promise((done) => {
    const d = h("dialog", { class: "sure", "aria-labelledby": "sure-t" }, h("h2", { id: "sure-t" }, title), h("p", null, text),
      h("div", { class: "row end" }, h("button", { class: "btn", onclick: () => d.shut("no") }, "Keep it"), h("button", { class: "btn hot", onclick: () => d.shut("yes") }, yes)));
    d.addEventListener("close", () => done(d.returnValue === "yes")); openDialog(d); d.querySelector(".btn").focus();
  });
}
// Drawn for this app on a 20 px grid: straight cuts, no round ends.
const ICONS = {
  refresh: "M16.500 10a6.500 6.500 0 1 1-2-4.700M16.500 2.500v3.500H13", close: "M4.500 4.500l11 11M15.500 4.500l-11 11", plus: "M10 3.500v13M3.500 10h13",
  light: "M10 6.500a3.500 3.500 0 1 0 0 7 3.500 3.500 0 0 0 0-7ZM10 1.500v2M10 16.500v2M1.500 10h2M16.500 10h2M4 4l1.400 1.400M14.600 14.600 16 16M16 4l-1.400 1.400M5.400 14.600 4 16", bars: "M4 3v14M8 7v10M12 9.500v7.500M16 12v5", pen: "M4 16l.800-3.400L13.600 3.800l2.600 2.600L7.400 15.200 4 16ZM11.700 5.700l2.600 2.600", send: "M10 13V4M6 7.800 10 3.800l4 4M4 12.500V16h12v-3.500", talk: "M3.500 4h13v9.500H9L5.500 16.500v-3h-2Z", plug: "M7 3v4M13 3v4M5 7h10v2.500a5 5 0 0 1-10 0ZM10 14.500V18", phone: "M6 2.500h8v15H6ZM9 15h2", go: "M3 10h13M11 4.800 16.200 10 11 15.200", back: "M17 10H4M9 4.800 3.800 10 9 15.200", up: "M10 17V4M4.800 9.200 10 4l5.200 5.200", out: "M6 14 14.500 5.500M7.500 5H15v7.500", trash: "M3.500 5.500h13M7.500 5.500V3h5v2.500M5 5.500l.800 11.500h8.400L15 5.500M8.300 9v4.500M11.700 9v4.500",
};
const SOLID = { yt: "M1.500 6.200C1.700 4.700 2.600 3.900 4 3.800c4-.3 8-.3 12 0 1.400.1 2.300.9 2.500 2.400.3 2.500.3 5.100 0 7.600-.2 1.500-1.100 2.300-2.500 2.400-4 .3-8 .3-12 0-1.400-.1-2.300-.9-2.500-2.400-.3-2.500-.3-5.100 0-7.600ZM8.200 7v6l5-3Z",
  ig: "M6 2h8a4 4 0 0 1 4 4v8a4 4 0 0 1-4 4H6a4 4 0 0 1-4-4V6a4 4 0 0 1 4-4Zm0 1.700A2.300 2.300 0 0 0 3.700 6v8A2.300 2.300 0 0 0 6 16.300h8a2.300 2.300 0 0 0 2.300-2.300V6A2.300 2.300 0 0 0 14 3.700ZM10 6a4 4 0 1 1 0 8 4 4 0 0 1 0-8Zm0 1.700a2.300 2.300 0 1 0 0 4.600 2.300 2.300 0 0 0 0-4.600ZM14.300 4.700a1 1 0 1 1 0 2 1 1 0 0 1 0-2Z",
  play: "M5 3v14l12-7Z", stop: "M5 4h3.500v12H5ZM11.500 4H15v12h-3.500Z" };
export const icon = (n, cls = "") => s("svg", { class: "ico i-" + n + " " + cls, viewBox: "0 0 20 20", "aria-hidden": "true" }, SOLID[n] ? s("path", { d: SOLID[n], fill: "currentColor", "fill-rule": "evenodd" }) : s("path", { d: ICONS[n], fill: "none", stroke: "currentColor", "stroke-width": 1.6 }));
export const plat = (p) => { const i = icon(p === "youtube" ? "yt" : "ig", "plat"); i.removeAttribute("aria-hidden"); i.setAttribute("role", "img"); i.setAttribute("aria-label", p === "youtube" ? "YouTube" : "Instagram"); return i; };

const tip = document.getElementById("tip");
export function showTip(ev, head, rows) {
  tip.replaceChildren(h("div", { class: "tip-h" }, head), ...rows.map(([v, l]) => h("div", { class: "tip-r" }, h("b", { class: "fig" }, v), h("span", null, l))));
  const r = tip.getBoundingClientRect(), x = ev.clientX, y = ev.clientY;
  const X = Math.max(8, Math.min(innerWidth - r.width - 8, x + 14 + r.width > innerWidth ? x - r.width - 14 : x + 14)), Y = Math.max(8, Math.min(innerHeight - r.height - 8, y - r.height - 12 < 8 ? y + 18 : y - r.height - 12));
  if (!tip.classList.contains("on")) { tip.style.transition = "none"; tip.style.transform = `translate(${X}px,${Y}px)`; tip.offsetWidth; tip.style.transition = ""; }
  tip.classList.add("on"); tip.style.transform = `translate(${X}px,${Y}px)`;
}
export const hideTip = () => tip.classList.remove("on");
export const thumb = (it, cls = "") => {
  const im = h("img", { class: "thumb " + cls, src: "/thumb/" + encodeURIComponent(it.id), alt: "", loading: "lazy" });
  im.addEventListener("error", () => im.replaceWith(h("span", { class: "thumb none " + cls })));
  return im;
};
export function empty(title, text, ...actions) {
  return h("div", { class: "empty", "data-in": "" }, h("div", { class: "off", "aria-hidden": "true" }, Array.from({ length: 24 }, () => h("i"))), h("h2", null, title), h("p", null, text), actions.length ? h("div", { class: "row" }, actions) : null);
}
export const tableOf = (label, heads, rows) => h("details", { class: "astable" }, h("summary", null, label),
  h("div", { class: "scroll" }, h("table", null, h("thead", null, h("tr", null, heads.map((x) => h("th", null, x)))),
    h("tbody", null, rows.map((r) => h("tr", null, r.map((c) => h("td", null, c))))))));

/** A big number that settles into place. `key` names it, so a new value moves from the old one. */
export const fig = (key, value, fmt = num, cls = "", tween = false) => { const b = h("b", { class: "fig " + cls }); if (tween) b.dataset.tween = "1"; return settle(b, key, value, fmt); };
/** A question that goes to Claude: a line of text, not a button shape. */
export const asks = (list, ask, label = "Ask Claude") => h("div", { class: "asks" }, label ? h("span", null, label) : null, list.map((q) => h("button", { class: "ask-l", onclick: () => ask(q) }, h("span", null, q), icon("go"))));
