import { h, api, icon, plat, ago, toast, empty } from "./util.js";
import channel from "./views/channel.js";
import video from "./views/video.js";
import post from "./views/post.js";
import write from "./views/write.js";
import connect from "./views/connect.js";
import { mountChat, toggleChat } from "./chat.js";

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

function drawNav() {
  const st = store.state, hash = location.hash, on = store.screen.channel;
  nav.replaceChildren(
    h("a", { class: "brand", href: "#/" }, h("img", { src: "/icon.svg", alt: "", width: 26, height: 26 }), "Control Room"),
    h("nav", { "aria-label": "Main" },
      h("div", { class: "nav-group" }, h("p", null, st.workspace === "sample" ? "Sample channels" : "Your channels"),
        accounts().map((a) => h("a", { class: "nav-i" + (on === a.id ? " on" : ""), href: "#/channel/" + a.id, "aria-current": on === a.id ? "page" : null },
          plat(a.platform), h("span", null, h("b", null, a.name), h("small", { class: a.sync_error && !a.busy ? "warn" : "" }, a.busy ? a.busy + "…" : a.sync_error ? "Needs attention" : "Updated " + ago(a.synced_at))))),
        accounts().length ? null : h("p", { class: "none" }, "None yet")),
      h("div", { class: "nav-group" },
        h("a", { class: "nav-i" + (hash.startsWith("#/write") ? " on" : ""), href: "#/write" }, icon("pen"), h("span", null, h("b", null, "Write a script")), st.scripts ? h("em", null, st.scripts) : null),
        h("a", { class: "nav-i" + (hash.startsWith("#/post") ? " on" : ""), href: "#/post" }, icon("post"), h("span", null, h("b", null, "Post a video")), st.drafts ? h("em", null, st.drafts) : null),
        h("a", { class: "nav-i" + (hash.startsWith("#/connect") ? " on" : ""), href: "#/connect" }, icon("plug"), h("span", null, h("b", null, "Connections"))))),
    h("button", { class: "btn chat-open", onclick: () => toggleChat() }, icon("chat"), "Ask Claude"));
  strip.replaceChildren(...(st.workspace === "sample" ? [h("div", { class: "sample" }, h("b", null, "Sample data."),
    h("span", null, "These channels are invented so you can look around."),
    st.real_accounts ? h("button", { class: "link", onclick: () => setWorkspace("mine") }, "Show my channels")
      : h("a", { href: "#/connect" }, "Connect your channels"))] : []));
}

async function render(keep = false) {
  if (!store.state) return;
  const me = ++turn, [, page, ...rest] = location.hash.split("/"), id = decodeURIComponent(rest.join("/"));
  store.screen = {};
  const views = { channel, video, post, write, connect };
  let view = views[page], arg = id;
  if (!view) {
    const a = accounts().find((x) => x.id === store.lastChannel) || accounts()[0];
    [view, arg] = a ? [channel, a.id] : [connect, ""];
  }
  if (view === channel) { store.screen = { channel: arg }; store.lastChannel = arg; }
  drawNav();
  const top = scrollY;
  main.classList.add("loading");
  if (!keep) main.replaceChildren(h("div", { class: "wait", "aria-label": "Loading" }, h("i"), h("i"), h("i")));
  try {
    const el = await view(arg);
    if (me !== turn) return;
    main.replaceChildren(el);
    if (keep) scrollTo(0, top); else { scrollTo(0, 0); main.focus({ preventScroll: true }); }
  } catch (e) {
    if (me !== turn) return;
    main.replaceChildren(empty(e.kind === "offline" || e.kind === "session" ? "The app was closed" : "That didn't load", e.message,
      h("button", { class: "btn", onclick: () => render() }, "Try again")));
  }
  main.classList.remove("loading");
  drawNav();
  document.dispatchEvent(new Event("screen"));
}
export const rerender = () => render(true);

addEventListener("hashchange", () => render());
addEventListener("keydown", (e) => { if (e.key === "Escape") document.dispatchEvent(new Event("escape")); });
(async () => {
  try { await refreshState(); } catch (e) { main.replaceChildren(empty("The app isn't open", e.message)); return; }
  mountChat(document.getElementById("chat"));
  render();
  let fails = 0;
  const tick = async () => {
    try { await refreshState(); fails = 0; } catch (e) { if (++fails === 2) toast(e.message, "bad"); }
    setTimeout(tick, accounts().some((a) => a.busy) ? 1500 : fails ? 8000 : 20000);
  };
  setTimeout(tick, 1500);
})();
