import { h, api, icon, toast, csrfToken, ago, asks } from "./util.js";
import { move, leave } from "./motion.js";
import { store, refreshState, accounts, rerender } from "./app.js";

let box, log, input, sendBtn, chatId = null, busy = false, panel;
const key = () => "chat:" + store.state.workspace;

/** Markdown, small and safe: builds nodes, never HTML. Only links inside this app work. */
function inline(t) {
  const out = [], rx = /(\*\*[^*\n]+\*\*|`[^`\n]+`|\[[^\]\n]+\]\(#\/(?:video|post|channel|write)\/[\w:.\-]+\)|\*[^*\n]+\*)/g; let i = 0;
  for (const m of t.matchAll(rx)) {
    out.push(t.slice(i, m.index)); const x = m[0]; i = m.index + x.length;
    if (x.startsWith("**")) out.push(h("strong", null, inline(x.slice(2, -2))));
    else if (x[0] === "`") out.push(h("code", null, x.slice(1, -1)));
    else if (x[0] === "[") { const [, l, u] = x.match(/^\[(.+)\]\((.+)\)$/); out.push(h("a", { href: u }, l)); }
    else out.push(h("em", null, x.slice(1, -1)));
  }
  out.push(t.slice(i)); return out;
}
function markdown(src) {
  const out = []; let list = null, table = null;
  for (const raw of src.split("\n")) {
    const l = raw.trimEnd(), b = l.match(/^\s*(?:[-*•]|(\d+)[.)])\s+(.*)/);
    if (/^\s*\|.*\|\s*$/.test(l)) { const c = l.trim().slice(1, -1).split("|").map((x) => x.trim()); if (c.every((x) => /^:?-+:?$/.test(x))) continue; if (!table) { table = h("table"); out.push(h("div", { class: "scroll" }, table)); table.append(h("tr", null, c.map((x) => h("th", null, inline(x))))); } else table.append(h("tr", null, c.map((x) => h("td", null, inline(x))))); list = null; continue; }
    table = null;
    if (b) { const tag = b[1] ? "ol" : "ul"; if (!list || list.tagName.toLowerCase() !== tag) { list = h(tag, b[1] ? { start: +b[1] } : null); out.push(list); } list.append(h("li", null, inline(b[2]))); continue; }
    if (!l.trim()) { continue; }
    list = null;
    const hd = l.match(/^#{1,4}\s+(.*)/); out.push(hd ? h("h4", null, inline(hd[1])) : h("p", null, inline(l)));
  }
  return out;
}

export function mountChat(el) {
  panel = el;
  log = h("div", { class: "log", tabindex: "0", "aria-label": "Conversation" });
  input = h("textarea", { rows: 1, placeholder: "Ask about your numbers", "aria-label": "Message to Claude", oninput: grow, onkeydown: (e) => { if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); submit(); } } });
  sendBtn = h("button", { class: "send", type: "submit", "aria-label": "Send" }, icon("up"));
  box = h("form", { class: "ask", onsubmit: (e) => { e.preventDefault(); busy ? stop() : submit(); } }, input, sendBtn);
  const old = h("select", { "aria-label": "Earlier chats", onfocus: () => fillChats(old), onchange: () => open(old.value || null) }, h("option", { value: "" }, "New chat"));
  el.replaceChildren(h("header", null, h("h2", null, "Claude"), old, h("button", { class: "icon chat-close", "aria-label": "Close the chat", onclick: () => toggleChat(false) }, icon("close"))), log, h("p", { class: "ctx" }), box);
  fillChats(old).then(() => open(localStorage.getItem(key())));
  document.addEventListener("workspace", () => { chatId = null; fillChats(old).then(() => open(localStorage.getItem(key()))); });
  document.addEventListener("screen", context);
  document.addEventListener("escape", () => !wide() && chatOpen() && toggleChat(false));
  panel.fill = () => fillChats(old);
  if (localStorage.getItem("chat-shut") === "1") document.body.classList.add("chat-shut");
  const scrim = h("div", { class: "scrim", onclick: () => toggleChat(false) }); el.after(scrim); settleChat();
  addEventListener("resize", settleChat);
  addEventListener("popstate", () => { if (!wide() && document.body.classList.contains("chat-on")) toggleChat(false); });
}
const wide = () => innerWidth >= 1240;
export const chatOpen = () => (wide() ? !document.body.classList.contains("chat-shut") : document.body.classList.contains("chat-on"));
const settleChat = () => { panel.inert = !chatOpen(); document.dispatchEvent(new Event("chat")); };
async function fillChats(sel) {
  const { chats } = await api("/api/chats").catch(() => ({ chats: [] }));
  sel.replaceChildren(h("option", { value: "" }, "New chat"), ...chats.map((c) => h("option", { value: c.id, selected: c.id === chatId }, c.title + " (" + ago(c.updated_at) + ")")));
}
const grow = () => { input.style.height = "auto"; input.style.height = Math.min(160, input.scrollHeight) + "px"; };
function context() {
  const p = panel.querySelector(".ctx"), a = accounts().find((x) => x.id === store.screen.channel), t = document.querySelector("#main .v-head h1");
  p.textContent = store.screen.video && t ? "Looking at: " + t.textContent : store.screen.post ? "Looking at this draft" : store.screen.script ? "Looking at this script" : a ? "Looking at: " + a.name : "Looking at all your channels";
}
export function toggleChat(on) {
  const cur = chatOpen(), next = on ?? !cur, had = panel.contains(document.activeElement);
  if (wide()) { document.body.classList.toggle("chat-shut", !next); localStorage.setItem("chat-shut", next ? "0" : "1"); } else document.body.classList.toggle("chat-on", next);
  if (!wide() && next !== cur) { if (next) history.pushState({ chat: 1 }, ""); else if (history.state?.chat) history.back(); }   // the phone's back gesture closes the chat
  settleChat();
  if (next && !(matchMedia("(pointer:coarse)").matches && !wide())) input.focus({ preventScroll: true }); else if (had) document.querySelector(".chat-open")?.focus({ preventScroll: true });
}
export function ask(text) { toggleChat(true); input.value = text; grow(); if (!busy) submit(); }

async function open(id) {
  chatId = id || null; log.replaceChildren();
  if (chatId) { localStorage.setItem(key(), chatId); const d = await api("/api/chat/" + chatId).catch(() => ({ messages: [] }));
    if (d.messages.length) { for (const m of d.messages) add(m.role, m.text, m.meta?.drafts, m.meta?.scripts); log.scrollTop = log.scrollHeight; return; } chatId = null; }
  localStorage.removeItem(key());
  log.append(h("div", { class: "hello" }, h("p", null, "I can read every number here and tell you where people leave and what worked. I write hooks, scripts and captions from your best videos. Posting stays with you."),
    asks(["Which video held people best, and why?", "Where do I lose viewers most?", "Give me 3 ideas with hooks, based on what worked"], ask, null)));
}
function add(role, text, drafts, scripts) {
  const m = h("div", { class: "msg " + role }, role === "you" ? h("p", null, text) : markdown(text), (drafts || []).map(draftCard), (scripts || []).map(scriptCard)); log.append(m); return m;
}
const openIt = () => { if (!wide()) { history.replaceState(null, ""); toggleChat(false); } };       // going somewhere, so there is nothing to step back to
const draftCard = (id) => h("a", { class: "draft", href: "#/post/" + id, onclick: openIt }, h("span", null, h("b", null, "Draft ready to check"), h("small", null, "Not posted. Open it to add the video.")), icon("go"));

const scriptCard = (id) => h("a", { class: "draft", href: "#/write/" + id, onclick: openIt }, h("span", null, h("b", null, "Script saved"), h("small", null, "Open it to edit and read it through.")), icon("go"));

const pop = (m, el) => { m.append(el); move(el, { opacity: [0, 1], transform: ["translateY(16px)", "none"] }, 520); };
const stop = () => chatId && api(`/api/chat/${chatId}/stop`, {}).catch(() => 0);
async function submit() {
  const text = input.value.trim(); if (!text || busy) return;
  busy = true; input.value = ""; grow(); const hi = log.querySelector(".hello"); if (hi) { await leave(hi, { opacity: 0, transform: "translateY(-14px)" }, 160); hi.remove(); }
  sendBtn.replaceChildren(icon("stop")); sendBtn.setAttribute("aria-label", "Stop");
  move(add("you", text), { opacity: [0, 1], transform: ["translateY(26px)", "none"] }, 460);
  const body = h("div"), workT = h("span", null, "Thinking"), work = h("p", { class: "work" }, h("i"), h("i"), h("i"), h("i"), h("i"), workT), m = h("div", { class: "msg claude" }, body, work); log.append(m); move(m, { opacity: [0, 1] }, 400, { delay: 160 });
  let full = "", near = true, frame = 0;
  const down = () => { if (near) log.scrollTop = log.scrollHeight; };
  log.onscroll = () => { near = log.scrollHeight - log.scrollTop - log.clientHeight < 90; };
  const paint = () => { frame = 0; body.replaceChildren(...markdown(full)); down(); };
  log.scrollTop = log.scrollHeight;
  try {
    const r = await fetch("/api/chat", { method: "POST", headers: { "X-CSRF": csrfToken, "Content-Type": "application/json" }, body: JSON.stringify({ chat: chatId, text, screen: store.screen }) });
    if (!r.ok) throw new Error((await r.json().catch(() => ({}))).error?.message || "The chat couldn't start.");
    const rd = r.body.getReader(), dec = new TextDecoder(); let buf = "";
    for (;;) {
      const { done, value } = await rd.read(); if (done) break;
      buf += dec.decode(value, { stream: true }); let i;
      while ((i = buf.indexOf("\n\n")) >= 0) {
        const ev = JSON.parse(buf.slice(6, i)); buf = buf.slice(i + 2);
        if (ev.type === "start") { chatId = ev.chat; localStorage.setItem(key(), chatId); }
        else if (ev.type === "text") { full += ev.text; workT.textContent = "Writing"; frame ||= requestAnimationFrame(paint); }
        else if (ev.type === "tool") { workT.textContent = ev.label; down(); }
        else if (ev.type === "draft") { pop(m, draftCard(ev.id)); refreshState(); down(); }
        else if (ev.type === "script") { pop(m, scriptCard(ev.id)); refreshState(); if (location.hash === "#/write/" + ev.id) rerender(); down(); }
        else if (ev.type === "error") m.append(h("div", { class: "alert" }, h("p", null, ev.text), ["missing", "signed_out"].includes(ev.kind) ? h("a", { class: "btn", href: "#/connect" }, "Open Connections") : null));
      }
    }
  } catch (e) { m.append(h("div", { class: "alert" }, h("p", null, e.name === "TypeError" ? "Control Room stopped answering. Is it still running?" : e.message))); }
  if (frame) cancelAnimationFrame(frame);
  if (full) paint(); work.remove(); busy = false;
  sendBtn.replaceChildren(icon("up")); sendBtn.setAttribute("aria-label", "Send"); down(); panel.fill();
}
