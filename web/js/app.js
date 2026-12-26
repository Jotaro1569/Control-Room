import { h, api, icon, plat, ago, toast, empty, onPhone } from "./util.js";
import { mood, enter, leave, move, calm, BOTH } from "./motion.js";
import channel from "./views/channel.js";
import video from "./views/video.js";
import post from "./views/post.js";
import write from "./views/write.js";
import connect from "./views/connect.js";
import guide from "./views/guide.js";
import { mountChat, toggleChat, chatOpen } from "./chat.js";

export const store = { state: null, screen: {}, lastChannel: null };
const main = document.getElementById("main"), nav = document.getElementById("nav"), strip = document.getElementById("strip");
let turn = 0, seen = "";

export const accounts = () => store.state?.accounts || [];
export const go = (to) => { if (location.hash === to) render(); else location.hash = to; };

export async function refreshState() {
  const st = await api("/api/state");
  const before = store.state;
  store.state = st;
  drawNav();
  const key = JSON.stringify([st.workspace, st.accounts.map((a) => [a.id, a.synced_at, a.sync_state])]);
  if (before && key !== seen && !/^#\/(post|write|connect)/.test(location.hash)) render(true);
  else if (before && key !== seen && location.hash.startsWith("#/connect")) render(true);
  seen = key;
  return st;
}
export async function setWorkspace(w) {
  await api("/api/workspace", { workspace: w });
  store.lastChannel = null;
  await refreshState();
  document.dispatchEvent(new Event("workspace"));
  go("#/");
}

// ---- the bar across the top. It is drawn once per change, and the marker under it slides to where you are.
const marker = h("i", { class: "nav-mark", "aria-hidden": "true" });
let bar = null, drawn = "", chatB = null;
// the room light: three settings, kept in this browser
const root = document.documentElement, lights = h("div", { id: "lights", popover: "auto", role: "group", "aria-label": "Room light" },
  [["day", "Bright", "Dark text on a light page"], ["soft", "Soft", "Easy to read, day or night"], ["dim", "Dim", "Near black, for a dark room"]].map(([id, name, what]) =>
    h("button", { "data-set": id, onclick: () => setLight(id) }, h("i", { class: "lt-" + id }), h("span", null, h("b", null, name), h("small", null, what)))));
document.body.append(lights);
const lit = () => lights.querySelectorAll("button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.set === root.dataset.light)));
lit();
function setLight(id) {
  const turnTo = () => { root.dataset.light = id; localStorage.setItem("light", id); lit(); };
  if (document.startViewTransition && !calm()) document.startViewTransition(turnTo); else turnTo();
}
function drawNav() {
  const st = store.state, hash = location.hash, on = store.screen.channel;
  const key = JSON.stringify([st.workspace, st.real_accounts, st.scripts, st.drafts, accounts().map((a) => [a.id, a.name, a.sync_error, a.busy])]);
  if (key !== drawn) {
    drawn = key;
    const link = (id, to, label, n) => h("a", { class: "nav-i", href: to, "data-to": id }, label, n ? h("sup", null, n) : null);
    chatB = h("button", { class: "chat-open", "aria-controls": "chat", onclick: () => toggleChat() }, "Ask Claude");
    bar = h("nav", { "aria-label": "Main" },
      h("div", { class: "nav-ch", role: "group", "aria-label": st.workspace === "sample" ? "Sample channels" : "Your channels" },
        accounts().map((a) => h("a", { class: "nav-i", href: "#/channel/" + a.id, "data-to": a.id, title: a.busy ? a.busy : a.sync_error ? "Needs attention" : "Updated " + ago(a.synced_at) },
          plat(a.platform), h("span", null, a.name), a.busy ? h("i", { class: "busy" }, h("span", { class: "sr" }, a.busy)) : a.sync_error ? h("i", { class: "trouble" }, h("span", { class: "sr" }, "Needs attention")) : null))),
      h("div", { class: "nav-do" }, link("write", "#/write", "Write a script", st.scripts), link("post", "#/post", "Post a video", st.drafts), link("connect", "#/connect", "Connections")), marker);
    bar.addEventListener("scroll", () => bar.classList.toggle("more", bar.scrollWidth - bar.clientWidth - bar.scrollLeft > 8), { passive: true });
    nav.replaceChildren(h("a", { class: "brand", href: "#/", "aria-label": "Control Room, home" }, h("span", { class: "logo", "aria-hidden": "true" }, h("i"), h("i"), h("i"), h("i"), h("i")), h("span", null, "Control Room")), bar,
      h("button", { class: "icon light-b", popovertarget: "lights", "aria-label": "Room light", title: "Room light" }, icon("light")), chatB);
    strip.replaceChildren(...(st.workspace === "sample" ? [h("div", { class: "sample" }, h("b", null, "Sample data."),
      h("span", null, onPhone ? "These channels are invented." : "These channels are invented so you can look around."),
      st.real_accounts ? h("button", { class: "link", onclick: () => setWorkspace("mine") }, "Show my channels")
        : onPhone ? null : h("a", { href: "#/connect" }, "Connect your channels"))] : []));
  }
  drawTabs(hash);
  chatB.setAttribute("aria-expanded", String(chatOpen()));
  let cur = null; const does = /^#\/(write|post|connect)/.exec(hash)?.[1];
  bar.querySelectorAll(".nav-i").forEach((a) => { const me = a.dataset.to === (does || on); a.classList.toggle("on", me); me ? a.setAttribute("aria-current", "page") : a.removeAttribute("aria-current"); if (me) cur = a; });
  mark(cur);
}
// ---- on a small screen the pages sit at the bottom, under your thumb
const tabs = document.getElementById("tabs");
function drawTabs(hash) {
  const st = store.state, at = /^#\/(write|post|connect|guide)/.exec(hash)?.[1]?.replace("guide", "connect") || "home", open = chatOpen();
  if (!tabs.childElementCount) tabs.append(...[["home", "#/", "bars", "Numbers"], ["write", "#/write", "pen", "Write"], ["post", "#/post", "send", "Posts"], ["chat", null, "talk", "Claude"], ["connect", "#/connect", onPhone ? "phone" : "plug", onPhone ? "This phone" : "Connect"]]
    .map(([id, to, ic, name]) => h(to ? "a" : "button", { "data-tab": id, href: to, onclick: () => { if (!to) toggleChat(true); } }, icon(ic), h("span", null, name), h("sup"))));
  for (const t of tabs.children) { const id = t.dataset.tab, on = id === "chat" ? open : id === at && !open; t.classList.toggle("on", on); on ? t.setAttribute("aria-current", "page") : t.removeAttribute("aria-current"); t.lastChild.textContent = { write: st.scripts, post: st.drafts }[id] || ""; }
}
// the on-screen keyboard: keep the message box above it and get the tabs out of the way
const seenBox = visualViewport, small = matchMedia("(max-width:760px)");
const typing = (e) => /^(TEXTAREA|SELECT)$/.test(e?.tagName) || (e?.tagName === "INPUT" && !/^(checkbox|radio|file)$/.test(e.type));
const fit = () => { root.style.setProperty("--seen", Math.round(seenBox.height) + "px"); root.style.setProperty("--shift", Math.round(seenBox.offsetTop) + "px"); };
if (seenBox) { fit(); seenBox.addEventListener("resize", fit); seenBox.addEventListener("scroll", fit); }
for (const ev of ["focusin", "focusout"]) addEventListener(ev, () => setTimeout(() => document.body.classList.toggle("typing", small.matches && matchMedia("(pointer:coarse)").matches && typing(document.activeElement)), 60));

function mark(cur) {
  if (!cur) { marker.style.opacity = 0; return; }
  const first = marker.style.opacity !== "1"; if (first) marker.style.transition = "none";
  marker.style.width = cur.offsetWidth + "px"; marker.style.transform = `translateX(${cur.offsetLeft}px)`; marker.style.opacity = 1;
  if (first) { marker.offsetWidth; marker.style.transition = ""; }
  const l = cur.offsetLeft - 24, r = cur.offsetLeft + cur.offsetWidth + 24 - bar.clientWidth;
  if (bar.scrollLeft > l) bar.scrollTo({ left: l, behavior: calm() ? "auto" : "smooth" }); else if (bar.scrollLeft < r) bar.scrollTo({ left: r, behavior: calm() ? "auto" : "smooth" });
}
addEventListener("resize", () => { const c = nav.querySelector(".nav-i.on"); if (c) { marker.style.transition = "none"; mark(c); marker.offsetWidth; marker.style.transition = ""; } });
document.fonts?.ready.then(() => { const c = nav.querySelector(".nav-i.on"); if (c) mark(c); });

// ---- a video's cover travels from the list to its own page, and back
let hand = null;
const coverId = (el) => el?.getAttribute("src")?.replace("/thumb/", "") || null;
addEventListener("click", (e) => {
  const a = e.target.closest?.("#main a[href^='#/']"); if (!a || calm() || e.ctrlKey || e.metaKey || e.shiftKey) return;
  const im = a.querySelector("img.thumb") || (a.classList.contains("back") ? main.querySelector(".player img.thumb") : null), r = im?.getBoundingClientRect();
  if (!r?.width || r.bottom < 0 || r.top > innerHeight) return;
  hand?.fly.remove();
  const fly = h("img", { class: "fly", src: im.src, alt: "", style: { left: r.left + "px", top: r.top + "px", width: r.width + "px", height: r.height + "px" } });
  document.body.append(fly); im.style.visibility = "hidden"; hand = { id: coverId(im), fly, r }; setTimeout(() => fly.remove(), 4000);
}, true);
function land() {
  if (!hand) return; const { id, fly, r } = hand; hand = null;
  const to = [...main.querySelectorAll("img.thumb")].find((x) => coverId(x) === id && x.getBoundingClientRect().bottom > 0 && x.getBoundingClientRect().top < innerHeight), q = to?.getBoundingClientRect();
  if (!q?.width) return leave(fly, { opacity: 0 }, 160).then(() => fly.remove());
  to.style.visibility = "hidden";
  const show = () => { to.style.visibility = ""; fly.remove(); };
  move(fly, { left: [r.left + "px", q.left + "px"], top: [r.top + "px", q.top + "px"], width: [r.width + "px", q.width + "px"], height: [r.height + "px", q.height + "px"] }, 620, { easing: "cubic-bezier(.32,.72,0,1)", fill: "forwards" }).then(show);
}

// ---- screens hand over: the old one lifts away while the new one loads, then the new one arrives
const been = new Set(), spots = new Map(); let forward = false, here = location.hash;
addEventListener("click", (e) => { const a = e.target.closest?.("a[href^='#/']"); if (a) forward = !a.classList.contains("back"); }, true);

async function render(keep = false) {
  if (!store.state) return;
  const me = ++turn, [, page, ...rest] = location.hash.split("/"), id = decodeURIComponent(rest.join("/"));
  store.screen = {}; root.dataset.room = page || "channel";
  const views = { channel, video, post, write, connect, guide };
  let view = views[page], arg = id;
  if (!view) {
    const a = accounts().find((x) => x.id === store.lastChannel) || accounts()[0];
    [view, arg] = a ? [channel, a.id] : [connect, ""];
  }
  if (view === channel) { store.screen = { channel: arg }; store.lastChannel = arg; }
  drawNav();
  const top = scrollY, kind = view === channel || view === video ? page + id : page || "home";
  mood.quiet = keep; mood.pace = been.has(kind) ? 0.6 : 1;
  let gone = null, slow = 0;
  if (!keep) {
    hideStray(); const old = main.firstElementChild;
    if (old && !old.classList.contains("wait")) { main.inert = true; gone = leave(old, { opacity: 0, transform: "translateY(-10px)" }, 150); }
    slow = setTimeout(() => me === turn && main.replaceChildren(h("div", { class: "wait", role: "status" }, h("span", { class: "sr" }, "Loading"), Array.from({ length: 40 }, (_, i) => h("i", { style: { "--i": i } })))), 380);
  }
  let el;
  try { [el] = await Promise.all([view(arg), gone]); } catch (e) {
    if (me !== turn) return clearTimeout(slow);
    el = empty(e.kind === "offline" || e.kind === "session" ? "The app was closed" : "That didn't load", e.message, h("button", { class: "btn", onclick: () => render() }, "Try again"));
  }
  clearTimeout(slow);
  if (me !== turn) return;
  mood.quiet = keep; main.inert = false; main.replaceChildren(el); been.add(kind);
  if (keep) scrollTo(0, top); else { scrollTo(0, forward ? 0 : spots.get(location.hash) || 0); main.focus({ preventScroll: true }); land(); enter(el); }
  requestAnimationFrame(() => requestAnimationFrame(() => { if (me === turn) mood.quiet = false; }));
  drawNav();
  document.dispatchEvent(new Event("screen"));
}
const hideStray = () => document.getElementById("tip").classList.remove("on");
export const rerender = () => render(true);

addEventListener("scroll", () => { if (!main.inert) spots.set(here, scrollY); nav.classList.toggle("lift", scrollY > 8); }, { passive: true });
history.scrollRestoration = "manual";
addEventListener("hashchange", () => { here = location.hash; render().then(() => { forward = false; }); });
addEventListener("keydown", (e) => { if (e.key === "Escape" && !document.querySelector("dialog[open]")) document.dispatchEvent(new Event("escape")); });
document.addEventListener("chat", () => { if (store.state && tabs.childElementCount) drawTabs(location.hash); });
document.addEventListener("chat", () => chatB?.setAttribute("aria-expanded", String(chatOpen())));
(async () => {
  try { await refreshState(); } catch (e) { main.replaceChildren(empty("The app isn't open", e.message)); return; }
  mountChat(document.getElementById("chat"));
  forward = true; render().then(() => { forward = false; });
  let fails = 0, next = 0;
  const lost = h("p", { id: "lost", role: "status", hidden: true }); document.body.append(lost);
  const tick = async () => {
    clearTimeout(next);
    try { await refreshState(); if (fails > 1) { lost.hidden = true; toast(onPhone ? "Back in touch with your PC." : "Control Room is open again."); } fails = 0; } catch (e) { if (++fails === 2) { lost.textContent = e.message + (onPhone ? " Trying again by itself." : ""); lost.hidden = false; } }
    next = setTimeout(tick, accounts().some((a) => a.busy) ? 1500 : fails ? 4000 : 20000);
  };
  next = setTimeout(tick, 1500);
  document.addEventListener("visibilitychange", () => { if (!document.hidden) tick(); });
})();
