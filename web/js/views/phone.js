import { h, s, api, icon, toast, ago, day, sure } from "../util.js";
import { store, setWorkspace } from "../app.js";
import { move } from "../motion.js";

function qr(rows) {
  const n = rows.length; let d = "";
  rows.forEach((row, y) => { for (const m of row.matchAll(/1+/g)) d += `M${m.index} ${y}h${m[0].length}v1h-${m[0].length}z`; });
  return s("svg", { class: "qr", viewBox: `-3 -3 ${n + 6} ${n + 6}`, role: "img", "aria-label": "Square code to scan with your phone", "shape-rendering": "crispEdges" }, s("path", { d }));
}

/** The PC's switch, the pairing code and the list of phones. */
export default async function phone() {
  const box = h("section", { class: "sec ph", id: "phone", "data-in": "" }); let st = await api("/api/phone"), timer = 0, was = st.phones.length;
  const run = async (e, what, body) => { const b = e?.currentTarget; if (b) b.disabled = true; try { st = await api("/api/phone/" + what, body || {}); draw(); } catch (x) { toast(x.message, "bad"); } if (b) b.disabled = false; };
  const left = h("b"), knock = h("p", { class: "quiet" });
  const tell = () => { left.textContent = `${Math.floor(st.code.seconds / 60)}:${String(st.code.seconds % 60).padStart(2, "0")}`; knock.textContent = st.knocked ? "A device reached this PC. If it's your phone, accept its warning and it pairs by itself." : "Waiting for your phone. If nothing opens within half a minute, the guide has the three usual reasons."; };
  async function poll() {
    clearTimeout(timer); if (!box.isConnected && timer) return;
    timer = setTimeout(async () => {
      if (!box.isConnected) return;
      const had = !!st.code, old = JSON.stringify([st.on, st.paused, st.note, st.phones.map((p) => p.id), st.address]);
      try { st = await api("/api/phone"); } catch { return poll(); }
      if (st.phones.length > was) toast("Your phone is paired.");
      if (had !== !!st.code || old !== JSON.stringify([st.on, st.paused, st.note, st.phones.map((p) => p.id), st.address])) draw(); else if (st.code) tell();
      was = st.phones.length; poll();
    }, st.code ? 1000 : 6000);
  }
  function draw() {
    const on = st.on, c = st.code;
    const list = st.phones.length ? h("ul", { class: "ph-list" }, st.phones.map((p) => h("li", null, icon("phone"), h("div", null, h("b", null, p.name), h("small", null, `Paired ${day(p.added)}, last used ${ago(p.seen)}`)),
      h("button", { class: "btn small", onclick: async (e) => { if (await sure("Remove this phone?", "It stops working right away. You can pair it again any time.", "Remove")) run(null, "remove/" + p.id); } }, "Remove")))) : null;
    const show = c ? h("div", { class: "ph-code" }, qr(c.qr), h("div", null, h("h3", null, "Scan this with your phone's camera"), h("p", { class: "quiet" }, "Your phone will warn that the connection isn't private. That's expected: your PC made its own certificate. Accept it only for this address."),
      h("dl", null, h("dt", null, "Or type this address"), h("dd", null, h("code", null, st.url)), h("dt", null, "and these numbers"), h("dd", { class: "fig" }, c.short.slice(0, 3) + " " + c.short.slice(3))), h("p", { class: "quiet" }, "Works once, for ", left, "."), knock, h("button", { class: "link", onclick: () => run(null, "cancel") }, "Cancel"))) : null;
    const pick = on && st.addresses.length > 1 ? h("label", { class: "pick" }, "This PC's address", h("select", { onchange: (e) => run(null, "on", { address: e.target.value }) }, st.addresses.map((a) => h("option", { value: a, selected: a === st.address }, a)))) : null;
    box.replaceChildren(...[h("div", { class: "ph-l" }, h("h2", null, "Your phone"),
      h("p", { class: "big-s" }, h("b", null, on ? "Phone access is on. " : st.paused ? "Paused. " : "Off. "), on ? "Phones you've paired can open this app on the same Wi-Fi." : "Turn it on to open this app on your phone, over your own Wi-Fi."),
      st.note ? h("p", { class: "alert" }, st.note) : null,
      h("div", { class: "row" }, on ? h("button", { class: "btn primary", onclick: (e) => run(e, "code") }, icon("phone"), st.code ? "New code" : "Pair a phone") : h("button", { class: "btn primary", onclick: (e) => run(e, "on") }, "Turn on phone access"),
        on || st.paused ? h("button", { class: "btn", onclick: (e) => run(e, "off") }, "Turn it off") : null, h("a", { class: "btn", href: "#/guide/phone" }, "How it works", icon("go"))), pick,
      h("p", { class: "quiet" }, "Use it at home or on your own hotspot, not on hostel, college or café Wi-Fi. A phone can read, write scripts and talk to Claude. Posting and connecting accounts stay on this PC.")), h("div", { class: "ph-r" }, show || (st.phones.length ? null : h("img", { class: "ph-pic", src: "/pictures/phone-pairing.svg", alt: "" })), list)].filter(Boolean));
    if (c) { tell(); move(show, { opacity: [0, 1], transform: ["translateY(14px)", "none"] }, 480); }
  }
  draw(); poll();
  return box;
}

/** What a phone sees in place of Connections. */
export function thisPhone() {
  const st = store.state;
  return h("div", { class: "connect mine" }, h("header", { class: "page-head", "data-in": "" }, h("div", null, h("h1", null, "This phone"), h("p", { class: "sub" }, "Paired with Control Room on your PC."))),
    h("section", { class: "sec", "data-in": "" }, h("h2", null, "What stays on your PC"), h("ul", { class: "plain" }, h("li", null, "Posting a video, and adding the video file."), h("li", null, "Connecting or disconnecting channels."), h("li", null, "Pairing another phone."))),
    h("section", { class: "sec", "data-in": "" }, h("h2", null, "Keep it private"), h("ul", { class: "plain" }, h("li", null, "Use this on your own Wi-Fi or hotspot, not on a hostel, college or café network."), h("li", null, "Lost this phone? Remove it in Connections on your PC, and it stops working at once."))),
    h("div", { class: "sec row" }, st.workspace === "mine" ? h("button", { class: "btn", onclick: () => setWorkspace("sample") }, "Look at the sample data") : st.real_accounts ? h("button", { class: "btn", onclick: () => setWorkspace("mine") }, "Show my channels") : null, h("a", { class: "btn", href: "#/guide/phone" }, "How it works", icon("go")),
      h("button", { class: "btn", onclick: async () => { if (await sure("Unpair this phone?", "You'll need a new code from your PC to use it again.", "Unpair")) { await api("/api/phone/forget-me", {}); location.reload(); } } }, "Unpair this phone")));
}
