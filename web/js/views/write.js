import { h, s, api, pct, icon, plat, toast, empty, clock, ago, sure } from "../util.js";
import { move, unfold, BOTH } from "../motion.js";
import { accounts, go, refreshState, store, rerender } from "../app.js";
import { ask } from "../chat.js";

const nameOf = (id) => accounts().find((a) => a.id === id);
let formulas = null, tested = "", halt = () => 0;
addEventListener("hashchange", () => halt());

export default async function write(id) {
  halt();
  if (id === "new") { const r = await api("/api/script", { account: store.lastChannel || accounts()[0]?.id, body: {} }); await refreshState(); location.replace("#/write/" + r.id); return h("div"); }
  return id ? desk(id) : list();
}

async function list() {
  const { scripts } = await api("/api/scripts");
  return h("div", { class: "writing" }, h("header", { class: "page-head", "data-in": "" }, h("div", null, h("h1", null, "Write a script"), h("p", { class: "sub" }, "Get the first line right and time it out loud before you render anything.")), h("a", { class: "btn primary", href: "#/write/new" }, icon("plus"), "New script")),
    scripts.length ? h("ul", { class: "scripts" }, scripts.map((x) => h("li", { "data-in": "" }, h("a", { href: "#/write/" + x.id }, h("span", { class: "sc-h" }, x.hook || x.title || "No hook yet"),
      h("span", { class: "sc-m" }, nameOf(x.account_id) ? plat(nameOf(x.account_id).platform) : null, h("b", null, x.title || "Untitled"), h("small", null, [clock(x.seconds), x.author === "claude" ? "by Claude" : null, x.posted ? "posted" : null, ago(x.updated_at)].filter(Boolean).join(", ")))))))
      : empty("No scripts yet", "Start one yourself, or let Claude pitch ideas from the videos that worked for you.", h("a", { class: "btn primary", href: "#/write/new" }, "New script"), h("button", { class: "btn", onclick: () => ask("Give me 3 ideas for my next video, with a hook for each.") }, "Ask Claude for ideas")));
}

const issues = (ps) => ps.length ? h("ul", { class: "issues" }, ps.map((p) => h("li", { class: p.level }, h("b", null, p.title), " ", p.detail))) : null;
const field = (label, el, note) => h("div", { class: "field" }, h("label", { for: el.id }, label), el, note ? h("small", null, note) : null);
const fits = window.CSS?.supports?.("field-sizing", "content");
const grow = (t) => { if (fits || !t.isConnected) return; t.style.height = "auto"; t.style.height = t.scrollHeight + 2 + "px"; };

async function desk(id) {
  const d = await api("/api/script/" + id), b = d.body; let c = d.check, usual = d.usual, timer = null, dirty = false, seq = 0;
  if (!formulas) ({ hooks: formulas, tested } = await api("/api/hooks"));
  store.screen = { script: id, channel: d.account_id };
  let acc = d.account_id, item = d.item_id;
  const status = h("span", { class: "quiet" }, "Saved");
  const whole = () => [{ say: b.hooks[b.pick].say, card: b.hooks[b.pick].card, shot: "" }, ...b.beats];

  async function save(extra) {
    clearTimeout(timer); dirty = false; const me = ++seq; status.textContent = "Saving…";
    try { const r = await api("/api/script/" + id, { body: b, account: acc, seen: d.updated_at, ...extra }); d.updated_at = r.updated_at; if (me !== seq) return; c = r.check; usual = r.usual; status.textContent = "Saved"; paint(); }
    catch (e) { if (e.kind === "newer") { toast(e.message); return rerender(); } dirty = true; status.textContent = "Not saved"; toast(e.message, "bad"); }
  }
  const touch = () => { dirty = true; status.textContent = "Saving…"; clearTimeout(timer); timer = setTimeout(save, 350); show(at); };
  const flush = async () => { if (dirty) await save(); };
  const askSaved = (q) => async () => { await flush(); ask(q); };

  // ---- the phone: plays the words at your pace, so you can feel where it drags
  let at = 0, playing = 0, from = 0, shown = 0;
  const card = h("p", { class: "ph-card" }), line = h("p", { class: "ph-line" }), bar = h("i"), time = h("span", null, "0:00"), shot = h("p", { class: "ph-shot" });
  const playB = h("button", { class: "ph-play", onclick: () => (playing ? pause() : play()), "aria-label": "Read it through" }, icon("play"));
  const phone = h("div", { class: "phone" }, h("div", { class: "ph-screen" }, h("div", { class: "ph-bar" }, bar), card, line, h("div", { class: "ph-rail", "aria-hidden": "true" }, h("u"), h("u"), h("u")), h("div", { class: "ph-foot", "aria-hidden": "true" }, h("u"), h("u")), playB), h("div", { class: "ph-under" }, h("b", { class: "fig" }, time), shot));
  function show(t) {
    at = t; const rows = c.script.beats, all = whole(), tot = c.script.seconds || 0.1;
    let i = rows.findIndex((r) => r.s > 0 && t < r.start + r.s); if (i < 0) i = Math.max(0, rows.findLastIndex((r) => r.s > 0));
    const x = all[i] || {}, r = rows[i] || { start: 0, s: 1 }, said = (x.say || "").replace(/\[[^\]]*\]/g, "").trim(), ws = said.split(/\s+/).filter(Boolean), k = playing || t > 0 ? Math.min(ws.length, Math.floor(((t - r.start) / r.s) * ws.length) + 1) : 0;
    const words = x.card || (all.some((y) => y.say || y.card) ? "" : "YOUR ON-SCREEN LINE"), arrive = playing && i !== shown; shown = i;
    if (card.textContent !== words) {
      card.replaceChildren(...words.split(/(\s+)/).map((w) => (w.trim() ? h("span", null, w) : w))); card.classList.toggle("ghost", !x.card); card.style.setProperty("--n", Math.max(7, ...words.split(/\s+/).map((w) => w.length)));
      if (arrive) card.querySelectorAll("span").forEach((e, j) => move(e, { opacity: [0, 1], transform: ["translateY(.5em)", "none"] }, 420, { delay: j * 70 }));
    }
    if (line.said !== said) { line.said = said; line.replaceChildren(...ws.flatMap((w) => [h("span", null, w), " "])); if (arrive) move(line, { opacity: [0, 1] }, 260); }
    [...line.children].forEach((e, j) => e.classList.toggle("on", j < k));
    shot.textContent = x.shot || ""; time.textContent = clock(t) + " of " + clock(tot); bar.style.width = Math.min(100, (t / tot) * 100) + "%";
    head.style.left = Math.min(100, (t / tot) * 100) + "%";
    beatBox.querySelectorAll(".beat").forEach((el) => el.classList.toggle("now", !!playing && +el.dataset.i === i - 1));
  }
  const tick = () => { const t = (performance.now() - from) / 1000; if (t >= c.script.seconds) { pause(); show(0); return; } show(t); playing = requestAnimationFrame(tick); };
  function play() { if (!c.script.seconds) return toast("Write a hook first."); from = performance.now() - at * 1000; playing = requestAnimationFrame(tick); playB.replaceChildren(icon("stop")); playB.classList.add("on"); }
  function pause() { cancelAnimationFrame(playing); playing = 0; playB.replaceChildren(icon("play")); playB.classList.remove("on"); }
  halt = () => { cancelAnimationFrame(playing); playing = 0; if (dirty) save(); halt = () => 0; };

  // ---- the timeline: each line as wide as it takes to say
  const head = h("i", { class: "tl-head" }), tl = h("div", { class: "tl" });
  function drawLine() {
    const tot = c.script.seconds, rows = c.script.beats, seek = (t) => { const on = playing; pause(); show(t); if (on) play(); };
    if (!tot) return tl.replaceChildren(h("p", { class: "quiet" }, "Your lines show up here as you write, each as wide as it takes to say."));
    const was = [...tl.querySelectorAll(".tl-b")].map((e) => e.style.flexGrow), step = [2, 5, 10, 15, 30].find((k) => tot / k <= 9) || 60, ticks = []; for (let t = 0; t < tot - step * 0.35; t += step) ticks.push(t);
    const lv = usual.leave_s && usual.leave_s < tot ? usual.leave_s : null, cv = usual.curve;
    tl.replaceChildren(...[
      cv.length ? h("div", { class: "tl-curve" }, s("svg", { viewBox: "0 0 100 100", preserveAspectRatio: "none", role: "img", "aria-label": "Your channel's usual retention curve" }, cv.map(([x, y], q) => s("rect", { x: q * (100 / cv.length), y: 100 - Math.min(1, y) * 100, width: 60 / cv.length, height: Math.min(1, y) * 100 })))) : null,
      h("div", { class: "tl-row" }, rows.map((r, i) => r.s > 0 ? h("button", { class: "tl-b" + (i === 0 ? " hook" : "") + (r.flags.length ? " flag" : ""), style: { "flex-grow": r.s }, onclick: () => seek(r.start), title: `${clock(r.start)}, ${r.s.toFixed(1)} seconds`, "aria-label": `Line ${i + 1}, ${r.s.toFixed(1)} seconds. Play from here.` }, r.s / tot > 0.05 ? i + 1 : "") : null), head,
        lv ? h("i", { class: "tl-leave", style: { left: (lv / tot) * 100 + "%" } }) : null),
      h("div", { class: "tl-x", "aria-hidden": "true" }, ticks.map((t) => h("span", { style: { left: (t / tot) * 100 + "%" } }, clock(t)))),
      lv ? h("p", { class: "tl-note" }, h("i", { class: "sw lv" }), `Your average viewer leaves around ${clock(lv)}. Land the best part by line ${c.script.average_hears_beat}.`)
        : cv.length ? h("p", { class: "tl-note" }, "Behind it: how your viewers usually drop off.") : h("p", { class: "tl-note" }, usual.leave_s ? "It ends before your average viewer leaves." : "Once three videos have watch data, this shows where your viewers usually leave.")].filter(Boolean));
    [...tl.querySelectorAll(".tl-b")].forEach((e, i) => { if (was[i] && was[i] !== e.style.flexGrow) move(e, { flexGrow: [was[i], e.style.flexGrow] }, 420, { easing: BOTH }); });
    show(Math.min(at, tot));
  }

  // ---- hooks
  const hookBox = h("div", { class: "hooks" }), hookIssues = [];
  const groups = () => [["Good for explaining things", (f) => f.fits_explainers], ["Need your own story", (f) => f.needs_their_own_story], ["Others", (f) => !f.fits_explainers && !f.needs_their_own_story]];
  function drawHooks() {
    hookBox.replaceChildren(...b.hooks.map((x, i) => {
      const tip = h("p", { class: "shape" }), out = hookIssues[i] = h("div"), f = () => { const y = formulas.find((k) => k.id === x.formula); tip.replaceChildren(...(y ? [h("span", null, y.shape), h("small", null, " Like: “" + y.example + "”")] : [])); };
      const say = h("textarea", { id: "say" + i, rows: 1, value: x.say, placeholder: "What you say first", oninput: (e) => { x.say = e.target.value; grow(e.target); touch(); } });
      const el = h("div", { class: "hook" + (b.pick === i ? " on" : "") },
        h("label", { class: "hk-pick" }, h("input", { type: "radio", name: "pick", checked: b.pick === i, onchange: () => { b.pick = i; hookBox.querySelectorAll(".hook").forEach((n, j) => n.classList.toggle("on", j === i)); at = 0; touch(); } }), h("span", null, b.pick === i ? "Using this one" : "Use this one")),
        h("select", { "aria-label": "Shape of hook " + (i + 1), onchange: (e) => { x.formula = +e.target.value || null; f(); touch(); } }, h("option", { value: "" }, "Pick a shape"), groups().map(([l, t]) => h("optgroup", { label: l }, formulas.filter(t).map((k) => h("option", { value: k.id, selected: k.id === x.formula }, k.name))))),
        tip, h("div", { class: "hk-say" }, h("label", { class: "sr", for: "say" + i }, "Spoken line"), say),
        h("div", { class: "hk-card" }, h("label", { for: "card" + i }, "On screen"), h("input", { id: "card" + i, type: "text", value: x.card, placeholder: "SIX WORDS OR FEWER", oninput: (e) => { x.card = e.target.value; touch(); } })), out);
      f(); requestAnimationFrame(() => grow(say)); return el;
    }));
  }

  // ---- the lines
  const beatBox = h("ol", { class: "beats" }), beatOut = []; let beatN = 0;
  function drawBeats(focus) {
    beatOut.length = 0;
    beatBox.replaceChildren(...b.beats.map((x, i) => {
      const t = h("span", { class: "bt-t" }), out = h("div"); beatOut.push([t, out]);
      const say = h("textarea", { rows: 1, value: x.say, "aria-label": `Line ${i + 2}, spoken`, placeholder: i ? "Next line" : "Why it matters to them",
        oninput: (e) => { x.say = e.target.value; grow(e.target); touch(); },
        onkeydown: (e) => {
          if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); const p = e.target.selectionStart, rest = x.say.slice(p).trim(); x.say = x.say.slice(0, p).trim(); b.beats.splice(i + 1, 0, { say: rest, card: "", shot: "" }); drawBeats(i + 1); touch(); }
          else if (e.key === "Backspace" && !e.target.selectionEnd && i && !x.card && !x.shot) { e.preventDefault(); const n = b.beats[i - 1].say.length; b.beats[i - 1].say = (b.beats[i - 1].say + " " + x.say).trim(); b.beats.splice(i, 1); drawBeats(i - 1, n); touch(); } },
        onpaste: (e) => { const ls = e.clipboardData.getData("text").split(/\r?\n/).map((q) => q.trim()).filter(Boolean); if (ls.length < 2) return; e.preventDefault(); const [a, ...more] = ls; x.say = (x.say.slice(0, e.target.selectionStart) + a + x.say.slice(e.target.selectionEnd)).trim(); b.beats.splice(i + 1, 0, ...more.map((q) => ({ say: q, card: "", shot: "" }))); drawBeats(i + more.length); touch(); } });
      const sub = (k, label, ph) => h("input", { type: "text", value: x[k], placeholder: ph, "aria-label": `Line ${i + 2}, ${label}`, oninput: (e) => { x[k] = e.target.value; touch(); } });
      requestAnimationFrame(() => { grow(say); if (focus === i) { say.focus(); say.setSelectionRange(0, 0); } });
      return h("li", { class: "beat", "data-i": i }, t, h("div", { class: "bt-b" }, say, h("div", { class: "bt-s" }, sub("card", "on screen", "On screen"), sub("shot", "picture", "What we see")), out),
        h("button", { class: "icon", "aria-label": "Remove line " + (i + 2), onclick: async (e) => { await unfold(e.currentTarget.closest("li"), false); b.beats.splice(i, 1); if (!b.beats.length) b.beats.push({ say: "", card: "", shot: "" }); drawBeats(); touch(); } }, icon("trash")));
    }));
    paintBeats(); if (beatBox.isConnected && beatBox.children.length > beatN && focus !== undefined) unfold(beatBox.children[focus]); beatN = b.beats.length;
  }
  function paintBeats() { beatOut.forEach(([t, out], i) => { const r = c.script.beats[i + 1]; t.textContent = r ? clock(r.start) : ""; out.replaceChildren(...[r && issues(r.flags)].filter(Boolean)); }); }

  // ---- everything that depends on the check
  const total = h("span", { class: "tot" }), notes = h("div"), capSeen = h("div"), capIssues = h("div"), same = h("div"), used = h("p", { class: "first" });
  function paint() {
    c.hooks.forEach((x, i) => { const el = hookIssues[i]; if (!el) return; el.replaceChildren(...(x.empty ? [] : [x.problems.length ? issues(x.problems) : h("p", { class: "clear" }, "No common mistakes. " + x.seconds.toFixed(1) + " seconds.")])); el.parentNode.querySelector(".hk-pick span").textContent = b.pick === i ? "Using this one" : "Use this one"; });
    same.replaceChildren(...(c.same_shape ? [issues([{ level: "look", title: "All three are the same shape", detail: "Try different ones, so you have a real choice." }])] : []));
    const h0 = b.hooks[b.pick].say; used.replaceChildren(h("span", { class: "bt-t" }, "0:00"), h("b", null, h0 || "The hook you pick goes here"));
    total.textContent = c.script.seconds ? `${Math.round(c.script.seconds)} seconds, ${c.script.words} words` : "";
    paintBeats(); drawLine(); notes.replaceChildren(...[issues(c.script.notes)].filter(Boolean));
    const k = c.caption; capSeen.replaceChildren(...(k.empty ? [] : [h("p", { class: "seen" }, k.visible, k.cut ? h("em", null, "… more") : null), h("small", { class: "quiet" }, k.cut ? "About this much shows before people tap." : "All of it shows without a tap.")]));
    capIssues.replaceChildren(...(k.empty ? [] : [issues(k.checks) || h("p", { class: "clear" }, "The caption checks out.")]));
  }
  const box = (k, o = {}) => h(o.area ? "textarea" : "input", { id: "w-" + k, rows: o.area || null, type: o.area ? null : o.type || "text", min: o.min, max: o.max, value: b[k] ?? "", placeholder: o.ph || null, oninput: (e) => { b[k] = o.type === "number" ? +e.target.value : e.target.value; touch(); } });

  // ---- voice notes, shared by every script on the channel
  const v = d.voice || {}, vf = (k, l, ph) => field(l, h("input", { id: "v-" + k, type: "text", value: v[k] || "", placeholder: ph, onchange: async (e) => { v[k] = e.target.value; try { await api("/api/voice/" + acc, v); toast("Saved for this channel."); } catch (x) { toast(x.message, "bad"); } } }));
  const voice = acc ? h("details", { class: "voice" }, h("summary", null, "How this channel sounds"), h("p", { class: "quiet" }, "Claude reads this before it writes anything for you. It's the same for every script on this channel."),
    vf("sounds", "The voice", "Calm narrator, dry humour, short sentences"), vf("watching", "Who's watching", "People who like tech but don't work in it"), vf("never", "Never say", "Smash that like button"), vf("signoff", "Usual last line", "Follow for more")) : null;

  const link = h("select", { id: "w-item", onchange: async (e) => { item = e.target.value || null; await save({ item }); toast(item ? "Linked. Its results now teach the next hooks." : "Unlinked."); } }, h("option", { value: "" }, "Not posted yet"), d.videos.map((q) => h("option", { value: q.id, selected: q.id === item }, q.title)));
  const copy = async () => { await flush(); try { await navigator.clipboard.writeText((await api(`/api/script/${id}/text`)).text); toast("Copied: the lines, the pictures with their times, and the caption."); } catch (e) { toast(e.message, "bad"); } };

  const title = h("textarea", { class: "dk-title", rows: 1, value: b.title, placeholder: "Name this video", "aria-label": "Title", oninput: (e) => { b.title = e.target.value.replace(/\n/g, " "); grow(e.target); touch(); }, onkeydown: (e) => e.key === "Enter" && e.preventDefault() });
  const el = h("div", { class: "desk" }, h("a", { class: "back", href: "#/write" }, icon("back"), "All scripts"),
    h("header", { class: "dk-head", "data-in": "" }, title,
      h("div", { class: "row" }, status, d.has_previous ? h("button", { class: "link", onclick: async () => { await api(`/api/script/${id}/undo`, {}); dirty = false; rerender(); } }, "Undo Claude's changes") : null, h("button", { class: "btn", onclick: copy }, "Copy script"), h("button", { class: "icon", "aria-label": "Delete this script", onclick: async () => { if (!await sure("Delete this script?", "The hooks, lines and caption go with it.", "Delete script")) return; clearTimeout(timer); dirty = false; await api(`/api/script/${id}/delete`, {}); await refreshState(); go("#/write"); } }, icon("trash")))),
    h("div", { class: "dk" }, h("div", { class: "dk-main" },
      h("section", { class: "dk-top", "data-in": "" }, field("What's it about?", box("idea", { area: 2, ph: "One idea, in a sentence" })), field("The fact it rests on", box("fact", { area: 2, ph: "The number or claim, and where you checked it" })),
        h("div", { class: "dk-nums" }, field("Channel", h("select", { id: "w-acc", onchange: async (e) => { acc = e.target.value; item = null; await save({ item: null }); rerender(); } }, accounts().map((a) => h("option", { value: a.id, selected: a.id === acc }, a.name)))), field("Target seconds", box("target", { type: "number", min: 5, max: 180 })), field("Words a minute", box("pace", { type: "number", min: 90, max: 240 })))),
      h("section", { class: "dk-sec", "data-in": "" }, h("div", { class: "sec-h" }, h("h2", null, "The first line"), h("button", { class: "btn", onclick: askSaved("Give me three hooks for this script, each a different shape, based on what worked on this channel.") }, "Get hooks from Claude")), hookBox, same, h("p", { class: "quiet" }, tested)),
      h("section", { class: "dk-sec", "data-in": "" }, h("div", { class: "sec-h" }, h("h2", null, "The script"), total, h("button", { class: "btn", onclick: askSaved("Write the rest of this script from the hook I picked, and save it here.") }, "Write it with Claude")), tl, used, beatBox,
        h("button", { class: "btn add", onclick: () => { b.beats.push({ say: "", card: "", shot: "" }); drawBeats(b.beats.length - 1); touch(); } }, icon("plus"), "Add a line"), notes, h("p", { class: "quiet" }, "Enter starts a new line. Paste a whole script and each line gets its own row. Directions in [brackets] aren't counted as words.")),
      h("section", { class: "dk-sec", "data-in": "" }, h("h2", null, "The caption"), nameOf(acc)?.platform === "youtube" ? h("p", { class: "quiet" }, "YouTube uses this as the description. The check is for Instagram.") : null, h("div", { class: "cap" }, h("div", null, h("textarea", { id: "w-caption", rows: 7, "aria-label": "Caption", value: b.caption, oninput: (e) => { b.caption = e.target.value; touch(); } }), field("Words people would search", box("search", { ph: "how a fridge works, why is my fridge hot" }))), h("div", null, capSeen, capIssues))),
      h("section", { class: "dk-sec", "data-in": "" }, h("h2", null, "After you post it"), field("Which video did it become?", link, "Linking it shows which hooks work for you, and Claude uses that for the next one."), voice,
        h("div", { class: "row" }, h("button", { class: "btn primary", onclick: async () => { await flush(); const r = await api(`/api/script/${id}/post`, {}); await refreshState(); go("#/post/" + r.id); } }, "Start a post with this"), h("small", null, "Fills in the title and caption. Nothing goes out.")))),
      phone));
  drawHooks(); drawBeats(); paint(); show(0);
  document.addEventListener("screen", () => el.querySelectorAll(".dk-title,.dk-top textarea,.hk-say textarea,.bt-b textarea").forEach(grow), { once: true });
  return el;
}
