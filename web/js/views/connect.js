import { h, api, icon, plat, toast, ago, dateTime, sure, onPhone } from "../util.js";
import { store, refreshState, rerender, setWorkspace } from "../app.js";
import phone, { thisPhone } from "./phone.js";

const ext = (href, text) => h("a", { href, target: "_blank", rel: "noopener noreferrer" }, text, icon("out"));

const every = (name) => h("a", { class: "btn", href: "#/guide/" + name }, "Show me every click", icon("go"));

export default async function connect() {
  if (onPhone) return thisPhone();
  const st = store.state, mine = st.workspace === "mine", cl = await api("/api/claude").catch(() => ({ state: "unknown" }));
  const list = mine ? st.accounts : [];

  const connected = list.length ? h("section", { class: "sec", "data-in": "" }, h("h2", null, "Connected"), h("ul", { class: "conns" }, list.map((a) => h("li", null, plat(a.platform), h("div", null, h("b", null, a.name), " ", h("small", null, a.handle),
    h("p", { class: a.sync_error ? "warn" : "quiet" }, a.sync_error || (a.busy ? a.busy + "…" : "Updated " + ago(a.synced_at) + (a.can_post ? ". Posting is on." : ". Reading only."))),
    a.token_expires_at ? h("p", { class: "quiet" }, "The token lasts until " + dateTime(a.token_expires_at) + ". The app renews it when you open it before then.") : null,
    a.platform === "youtube" ? (a.reach_state ? h("p", { class: "quiet" }, a.reach_state === "ready" ? "Thumbnail numbers are on." : "Thumbnail numbers are on. YouTube sends the first ones after a day or two.")
      : h("p", { class: "quiet" }, "Want thumbnail impressions and clicks too? ", h("button", { class: "link", onclick: (e) => act(e, () => api(`/api/account/${a.id}/reach`, {}), "Turned on. The first numbers come after a day or two.") }, "Turn them on"))) : null),
    h("button", { class: "btn", onclick: async (e) => { const b = e.currentTarget; if (!await sure(`Disconnect ${a.name}?`, "The app deletes its sign-in and every number it stored for it. Your channel isn't touched.", "Disconnect")) return; await act({ target: b }, async () => { const r = await api(`/api/account/${a.id}/disconnect`, {}); if (r.message) toast(r.message); await refreshState(); rerender(); }); } }, "Disconnect"))))) : null;

  // YouTube
  const posting = h("input", { type: "checkbox", checked: true });
  const pick = h("input", { type: "file", accept: ".json,application/json", class: "sr", id: "gfile", onchange: async () => { const f = pick.files[0]; if (!f) return; try { await api("/api/google/client", await f.text()); toast("Google file added. You can delete the downloaded copy now."); await refreshState(); rerender(); } catch (e) { toast(e.message, "bad"); } } });
  const yt = h("section", { "data-in": "" }, h("h2", null, plat("youtube"), "YouTube"),
    h("ol", { class: "steps" },
      h("li", { class: st.google_client ? "ok" : "" }, h("b", null, "Make your own free Google sign-in"), h("p", null, "On ", ext("https://console.cloud.google.com/auth/overview/personal", "Google's personal app page"), ", with the account that owns your channel. Pick Desktop app and download the JSON file.")),
      h("li", null, h("b", null, "Turn on YouTube for it"), h("p", null, "Press Enable on ", ext("https://console.cloud.google.com/apis/library/youtube.googleapis.com", "YouTube Data API v3"), ", ", ext("https://console.cloud.google.com/apis/library/youtubeanalytics.googleapis.com", "YouTube Analytics API"), " and ", ext("https://console.cloud.google.com/apis/library/youtubereporting.googleapis.com", "YouTube Reporting API"), ".")),
      h("li", { class: st.google_client ? "ok" : "" }, h("b", null, "Give the file to this app"), h("p", null, h("label", { class: "btn", for: "gfile" }, st.google_client ? "Replace the file" : "Choose the JSON file"), pick, st.google_client ? " Added." : null)),
      h("li", null, h("b", null, "Sign in"), h("p", null, "Do this once per channel. Google asks which channel you mean each time."), h("label", { class: "tick" }, posting, h("span", null, "Also let me post from here", h("small", null, "Adds upload permission. Untick it to connect for reading only."))),
        h("button", { class: "btn primary", disabled: !st.google_client, onclick: (e) => act(e, async () => { const r = await api("/api/google/start", { posting: posting.checked }); window.open(r.url, "_blank", "noopener"); }) }, "Sign in with Google"))),
    every("youtube"), h("p", { class: "quiet" }, "Your videos' numbers go from YouTube to this PC. No other company sits in between."));

  // Instagram
  const tok = h("input", { type: "password", id: "igt", autocomplete: "off", spellcheck: false, placeholder: "Paste the token" });
  const ig = h("section", { "data-in": "" }, h("h2", null, plat("instagram"), "Instagram"),
    h("ol", { class: "steps" },
      h("li", null, h("b", null, "Make the account professional"), h("p", null, "In the Instagram app: Account type and tools. Then add it to a ", ext("https://business.facebook.com", "business portfolio"), ".")),
      h("li", null, h("b", null, "Make a free Meta app"), h("p", null, "On ", ext("https://developers.facebook.com/apps", "Meta's app page"), ". Give it four permissions: basic, insights, comments and content publish. Meta leaves insights out, so add that one yourself.")),
      h("li", null, h("b", null, "Generate a token"), h("p", null, "On the app's Unified login page. The last screen has to mention insights.")),
      h("li", null, h("b", null, "Paste it here"), h("form", { class: "row", onsubmit: (e) => { e.preventDefault(); const b = e.target.querySelector("button"); act({ target: b }, async () => { await api("/api/instagram/connect", { token: tok.value }); tok.value = ""; toast("Instagram is connected. Your numbers are loading."); await refreshState(); rerender(); }); } }, h("label", { class: "sr", for: "igt" }, "Instagram token"), tok, h("button", { class: "btn primary" }, "Connect")),
        h("p", { class: "quiet" }, "Treat the token like a password: paste it only here, never in a chat."))), every("instagram"));

  // Claude
  const says = { ready: ["Ready", "Signed in on this PC. The chat uses your own Claude plan and its normal limits, not a paid API key."], missing: ["Not installed", "The chat needs Claude Code on this PC."], signed_out: ["Signed out", "Open a terminal, type claude, and sign in once in the browser window it opens."], unknown: ["Not checked", "Send a message to find out if it works."] }[cl.state];
  const cmd = h("pre", null, h("code", null, "Loading…"));
  const claude = h("section", { "data-in": "" }, h("h2", null, "Claude"), h("p", { class: "big-s " + cl.state }, h("b", null, says[0] + ". "), says[1], " ", cl.state === "missing" ? ext("https://code.claude.com/docs/en/setup", "How to install it") : null),
    h("p", { class: "quiet" }, "The chat starts Claude Code on your PC with everything off except reading these numbers and writing drafts. It can't post, run programs, open your files or browse the web. The numbers it reads go to Anthropic, like anything you type to Claude."),
    h("div", { class: "row" }, h("button", { class: "btn", onclick: (e) => act(e, async () => { await api("/api/claude?fresh=1"); rerender(); }) }, "Check again")),
    h("details", { ontoggle: async (e) => { if (e.target.open) cmd.firstChild.textContent = (await api("/api/mcp")).command; } }, h("summary", null, "Use these numbers in Claude Code too"), h("p", null, "Paste this once in a terminal. After that, any Claude Code chat on this PC can read your channels and write drafts, even when this app is closed."), cmd, h("button", { class: "btn", onclick: async () => { await navigator.clipboard.writeText(cmd.textContent); toast("Copied"); } }, "Copy")));

  const data = h("section", { "data-in": "" }, h("h2", null, "Your data"), h("ul", { class: "plain" }, h("li", null, "Sign-ins: " + st.secrets + "."), h("li", null, "Numbers, drafts and chats are in the ControlRoom folder in your Windows app data, not in the app's own folder."), h("li", null, "Only this PC can open the app, plus any phone you pair."), h("li", null, "YouTube's rules limit how long its data is kept, so copies older than 30 days are refreshed or deleted.")),
    h("div", { class: "row" }, mine ? h("button", { class: "btn", onclick: () => setWorkspace("sample") }, "Look at the sample data") : st.real_accounts ? h("button", { class: "btn", onclick: () => setWorkspace("mine") }, "Show my channels") : null,
      h("button", { class: "btn", onclick: async () => { await api("/api/quit", {}); document.body.replaceChildren(h("div", { class: "empty full" }, h("h2", null, "Control Room is closed"), h("p", null, "Double-click Start Control Room to open it again."))); } }, "Close Control Room")));

  return h("div", { class: "connect" }, h("header", { class: "page-head", "data-in": "" }, h("div", null, h("h1", null, "Connections"), h("p", { class: "sub" }, "You sign in with Google and Meta directly. Passwords never pass through this app."))),
    connected, h("div", { class: "sec duo" }, yt, ig), await phone(), h("div", { class: "sec duo low" }, claude, data), h("p", { class: "quiet foot" }, "Uses YouTube API Services. ", ext("https://www.youtube.com/t/terms", "YouTube Terms"), " ", ext("https://policies.google.com/privacy", "Google Privacy Policy"), " ", ext("https://myaccount.google.com/permissions", "Remove access at Google"), " The hook shapes and writing checks are adapted from ", ext("https://github.com/Jakeschincariol/instagram-agent-skill", "instagram-agent-skill"), " by Jake Schincariol, under the MIT License. The way the screens move follows notes from ", ext("https://motionsites.ai", "MotionSites"), ", also MIT."));
}

async function act(e, fn, done) {
  const b = e.target; b.disabled = true;
  try { await fn(); if (done) { toast(done); await refreshState(); rerender(); } } catch (x) { toast(x.message, "bad"); }
  b.disabled = false;
}
