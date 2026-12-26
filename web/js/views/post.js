import { h, api, num, icon, plat, toast, empty, csrfToken, clock, ago, dateTime, sure, onPhone } from "../util.js";
import { openDialog, move } from "../motion.js";
import { accounts, go, refreshState, store, rerender } from "../app.js";
import { ask } from "../chat.js";

const KINDS = [["28", "Science & Technology"], ["2", "Autos & Vehicles"], ["19", "Travel & Events"], ["20", "Gaming"], ["27", "Education"], ["26", "Howto & Style"], ["24", "Entertainment"], ["22", "People & Blogs"], ["17", "Sports"], ["10", "Music"], ["1", "Film & Animation"]];
const SEEN = { public: "Public", unlisted: "Unlisted", private: "Private" };
let poll = 0;

export default async function post(id) {
  clearTimeout(poll);
  if (id === "new") { const r = await api("/api/post", { body: { targets: accounts().filter((a) => a.id === store.lastChannel && a.can_post).map((a) => a.id) } }); location.replace("#/post/" + r.id); return h("div"); }
  return id ? editor(id) : list();
}

const badge = (r) => ({ sending: "Sending " + Math.round((r.progress || 0) * 100) + "%", done: r.sample ? "Practice run" : "Posted", check: "Check it", failed: "Not posted" }[r.state] || "");
const nameOf = (id) => accounts().find((a) => a.id === id);
const titleOf = (p) => p.body.youtube.title || (p.body.instagram.caption || "").split("\n")[0] || p.media?.name || "Untitled draft";

async function list() {
  const { posts } = await api("/api/posts");
  if (posts.some((p) => p.state === "publishing")) poll = setTimeout(() => location.hash === "#/post" && rerender(), 1500);
  const row = (p) => h("li", null, h("a", { href: "#/post/" + p.id }, h("span", { class: "pt" }, h("b", null, titleOf(p)), h("small", null, p.author === "claude" ? "Written by Claude, " : "", p.state === "draft" ? "changed " + ago(p.updated_at) : dateTime(p.updated_at))),
    h("span", { class: "pp" }, p.body.targets.map((t) => nameOf(t) ? plat(nameOf(t).platform) : null)), h("span", { class: "ps" }, Object.values(p.results).map((r) => h("em", { class: r.state }, badge(r))), p.state === "draft" && !Object.keys(p.results).length ? h("em", null, p.media ? "Draft" : "Needs a video") : null)));
  const drafts = posts.filter((p) => p.state === "draft"), sent = posts.filter((p) => p.state !== "draft");
  return h("div", { class: "posting" }, h("header", { class: "page-head", "data-in": "" }, h("div", null, h("h1", null, "Post a video"), h("p", { class: "sub" }, onPhone ? "Write and edit drafts here. Posting them happens on your PC." : "Nothing goes out until you press the post button on the final check.")), h("a", { class: "btn primary", href: "#/post/new" }, icon("plus"), "New post")),
    posts.length ? null : empty("No drafts yet", "Start one yourself, or ask Claude to write the title and caption from what works on your channel.", h("a", { class: "btn primary", href: "#/post/new" }, "New post"), h("button", { class: "btn", onclick: () => ask("Write a draft post for my next video. Ask me what it's about first.") }, "Ask Claude to write one")),
    drafts.length ? h("section", { class: "sec", "data-in": "" }, h("h2", null, "Drafts"), h("ul", { class: "posts" }, drafts.map(row))) : null,
    sent.length ? h("section", { class: "sec", "data-in": "" }, h("h2", null, "Sent"), h("ul", { class: "posts" }, sent.map(row))) : null);
}

async function editor(id) {
  const p = await api("/api/post/" + id);
  store.screen = { post: id };
  if (p.state !== "draft") return sent(p);
  const b = p.body; let saving = null, dirty = false;
  const status = h("span", { class: "quiet" }, "Saved");
  const save = async () => { clearTimeout(saving); if (!dirty) return; dirty = false; status.textContent = "Saving…"; try { await api("/api/post", { id, body: b, media_id: p.media?.id || null }); status.textContent = "Saved"; } catch (e) { dirty = true; status.textContent = "Not saved"; toast(e.message, "bad"); throw e; } };
  const touch = () => { dirty = true; clearTimeout(saving); saving = setTimeout(() => save().catch(() => 0), 600); errs.replaceChildren(); capCheck(); };
  const errs = h("div");

  // --- video file
  const drop = h("div", { class: "drop" });
  const file = h("input", { type: "file", accept: "video/mp4,video/quicktime,.mp4,.mov,.m4v", class: "sr", id: "file", onchange: () => file.files[0] && upload(file.files[0]) });
  function drawFile(prog) {
    const m = p.media;
    drop.replaceChildren(...(prog !== undefined ? [h("div", { class: "drop-in" }, h("p", null, "Copying the video into the app"), h("progress", { value: prog, max: 1 }), h("b", { class: "fig" }, Math.round(prog * 100) + "%"))]
      : m ? [h("video", { src: "/media/" + m.id, controls: true, playsinline: true, preload: "metadata" }), h("p", null, h("b", null, m.name), h("small", null, `${m.info.width} by ${m.info.height}, ${clock(m.info.duration_s)}, ${(m.size / 1e6).toFixed(1)} MB`)), onPhone ? null : h("label", { class: "btn", for: "file" }, "Swap the video")].filter(Boolean)
        : onPhone ? [h("p", { class: "quiet" }, "Add the video on your PC. This draft will be there.")] : [h("label", { class: "drop-in", for: "file" }, h("span", { class: "off", "aria-hidden": "true" }, Array.from({ length: 14 }, () => h("i"))), h("b", null, "Drop the video here, or click to pick it"), h("small", null, "MP4 or MOV. It stays on this PC until you post it."))]), file);
  }
  function upload(f) {
    const x = new XMLHttpRequest(); x.open("PUT", "/api/media?name=" + encodeURIComponent(f.name)); x.setRequestHeader("X-CSRF", csrfToken);
    x.upload.onprogress = (e) => drawFile(e.loaded / e.total);
    x.onload = async () => { let d = {}; try { d = JSON.parse(x.responseText); } catch { /* not JSON */ } if (x.status !== 200) { toast(d.error?.message || "The video couldn't be added.", "bad"); drawFile(); return; } p.media = d; touch(); await save().catch(() => 0); drawFile(); };
    x.onerror = () => { toast("The video couldn't be added. Is Control Room still running?", "bad"); drawFile(); };
    drawFile(0); x.send(f);
  }
  if (!onPhone) for (const ev of ["dragover", "dragleave", "drop"]) drop.addEventListener(ev, (e) => { e.preventDefault(); drop.classList.toggle("over", ev === "dragover"); if (ev === "drop" && e.dataTransfer.files[0]) upload(e.dataTransfer.files[0]); });
  drawFile();

  // --- fields
  const counter = (max, get, bytes) => { const c = h("small", { class: "count" }), f = () => { const n = bytes ? new TextEncoder().encode(get() || "").length : [...(get() || "")].length; c.textContent = `${num(n)} of ${num(max)}`; c.classList.toggle("over", n > max); }; f(); return [c, f]; };
  const field = (label, o, k, { area, max, bytes, note, ph } = {}) => { const [c, f] = max ? counter(max, () => o[k], bytes) : [null, () => 0]; const fid = "f-" + label.replace(/\W/g, "");
    return h("div", { class: "field" }, h("label", { for: fid }, label, c), h(area ? "textarea" : "input", { id: fid, rows: area || null, type: area ? null : "text", value: o[k] || "", placeholder: ph || null, oninput: (e) => { o[k] = e.target.value; f(); touch(); } }), note ? h("small", null, note) : null); };
  const choice = (label, o, k, opts, note) => h("fieldset", { class: "field" }, h("legend", null, label), h("div", { class: "seg" }, opts.map(([v, l]) => h("label", null, h("input", { type: "radio", name: k, checked: o[k] === v, onchange: () => { o[k] = v; touch(); forms(); } }), h("span", null, l)))), note ? h("small", null, note) : null);
  const tick = (label, o, k, note, def) => h("label", { class: "tick" }, h("input", { type: "checkbox", checked: o[k] ?? def ?? false, onchange: (e) => { o[k] = e.target.checked; touch(); } }), h("span", null, label, note ? h("small", null, note) : null));

  const capBox = h("div", { class: "capbox" }); let capT = 0, capWas = null;
  const capCheck = () => { if (capWas === (b.instagram.caption || "")) return; capWas = b.instagram.caption || ""; clearTimeout(capT); capT = setTimeout(async () => { const k = await api("/api/caption", { text: capWas }).catch(() => null); if (!k) return; capBox.replaceChildren(...(k.empty ? [h("small", null, "Up to 5 hashtags. About 125 characters show before “more”.")] : [h("p", { class: "seen" }, k.visible, k.cut ? h("em", null, "… more") : null), k.checks.length ? h("ul", { class: "issues" }, k.checks.map((x) => h("li", { class: x.level }, h("b", null, x.title), " ", x.detail))) : h("p", { class: "clear" }, "The caption checks out.")])); }, 250); };
  const where = h("div", { class: "field" }), formBox = h("div");
  function forms() {
    where.replaceChildren(h("p", { class: "lab" }, "Where should it go?"), h("div", { class: "targets" }, accounts().map((a) => h("label", { class: a.can_post ? "" : "off" }, h("input", { type: "checkbox", checked: b.targets.includes(a.id), disabled: !a.can_post, onchange: (e) => { b.targets = e.target.checked ? [...b.targets, a.id] : b.targets.filter((x) => x !== a.id); touch(); forms(); } }), plat(a.platform), h("span", null, h("b", null, a.name), a.can_post ? null : h("small", null, "Connected for reading only")))),
      accounts().length ? null : h("p", null, "Connect a channel first. ", h("a", { href: "#/connect" }, "Open Connections"))));
    const ts = b.targets.map(nameOf).filter(Boolean), y = b.youtube, g = b.instagram, out = [];
    if (ts.some((a) => a.platform === "youtube")) {
      y.category ??= ts.find((a) => a.platform === "youtube").category || "28";
      const local = y.publish_at ? new Date(new Date(y.publish_at) - new Date(y.publish_at).getTimezoneOffset() * 60000).toISOString().slice(0, 16) : "";
      out.push(h("section", { class: "form" }, h("h2", null, plat("youtube"), "YouTube"), field("Title", y, "title", { max: 100 }), field("Description", y, "description", { area: 6, max: 5000, bytes: true }), field("Tags", y, "tags", { ph: "separate with commas" }),
        choice("Who can see it?", y, "privacy", Object.entries(SEEN), y.privacy === "unlisted" ? "Anyone with the link." : y.privacy === "private" ? "Only you." : null),
        y.privacy === "public" ? h("div", { class: "field" }, h("label", { for: "when" }, "Go public later"), h("div", { class: "row" }, h("input", { id: "when", type: "datetime-local", value: local, onchange: (e) => { y.publish_at = e.target.value ? new Date(e.target.value).toISOString() : null; touch(); forms(); } }), y.publish_at ? h("button", { class: "link", onclick: () => { y.publish_at = null; touch(); forms(); } }, "Post right away instead") : null), h("small", null, "Leave it empty to go public right away. YouTube holds it for you, so your PC can be off.")) : null,
        choice("Is it made for kids?", y, "made_for_kids", [[false, "No"], [true, "Yes"]], "YouTube requires your answer. Made for kids turns off comments and personalised ads."),
        h("div", { class: "field" }, h("label", { for: "cat" }, "Category"), h("select", { id: "cat", onchange: (e) => { y.category = e.target.value; touch(); } }, KINDS.map(([v, l]) => h("option", { value: v, selected: v === y.category }, l)))),
        tick("Show YouTube's altered or synthetic content label", y, "ai_label", "Needed when realistic scenes or voices were made or changed with AI.")));
    }
    const igs = ts.filter((a) => a.platform === "instagram");
    if (igs.length) out.push(h("section", { class: "form" }, h("h2", null, plat("instagram"), "Instagram Reel"), field("Caption", g, "caption", { area: 7, max: 2200 }), capBox,
      tick("Also show it in your feed", g, "share_to_feed", null, true), tick("Add Instagram's AI label", g, "ai_label"),
      h("div", { class: "field" }, h("label", { for: "cov" }, "Cover: second of the video to use"), h("input", { id: "cov", type: "number", min: 0, step: 0.1, value: g.cover_s ?? "", placeholder: "0", oninput: (e) => { g.cover_s = e.target.value === "" ? null : +e.target.value; touch(); } })),
      h("details", { open: igs.some((a) => a.login === "instagram") || !!g.public_url }, h("summary", null, "Send it from a public link instead"), field("Public link to the same video", g, "public_url", { ph: "https://", note: "Only needed if Meta refuses the direct upload, or for the older Instagram sign-in." })),
      h("small", null, "Instagram has no scheduling for apps, so a Reel goes out as soon as you confirm.")));
    const had = formBox.childElementCount; formBox.replaceChildren(...out);
    if (had && had !== out.length) [...formBox.children].forEach((e) => move(e, { opacity: [0.2, 1], transform: ["translateY(14px)", "none"] }, 420));
  }
  forms(); capCheck();
  const review = h("button", { class: "btn primary", onclick: async () => {
    review.disabled = true;
    try { dirty = true; await save(); const pv = await api(`/api/post/${id}/preview`, {}); if (pv.errors.length) { errs.replaceChildren(h("div", { class: "alert" }, h("b", null, pv.errors.length === 1 ? "One thing to fix" : pv.errors.length + " things to fix"), h("ul", null, pv.errors.map((e) => h("li", null, e[1]))))); move(errs.firstChild, { opacity: [0, 1], transform: ["translateY(14px)", "none"] }, 420); errs.scrollIntoView({ block: "nearest" }); } else confirm(p, pv); } catch (e) { toast(e.message, "bad"); }
    review.disabled = false; } }, "Check it before posting");
  return h("div", { class: "editor" }, h("a", { class: "back", href: "#/post" }, icon("back"), "All posts"),
    h("header", { class: "page-head", "data-in": "" }, h("div", null, h("h1", null, p.author === "claude" ? "Draft from Claude" : "New post"), h("p", { class: "sub" }, status)), h("button", { class: "btn", onclick: async () => { if (await sure("Delete this draft?", "The copy of the video inside the app goes too.", "Delete draft")) { await api(`/api/post/${id}/delete`, {}); await refreshState(); go("#/post"); } } }, "Delete draft")),
    Object.values(p.results).filter((r) => r.state === "failed").map((r) => h("div", { class: "alert" }, h("b", null, "Not posted to " + r.name), h("p", null, r.message))),
    h("div", { class: "edit-grid" }, h("div", { "data-in": "" }, drop), h("div", { "data-in": "" }, where, formBox, errs, h("div", { class: "row end" }, h("button", { class: "btn", onclick: () => ask("Improve the title and caption of this draft using what works on my channel.") }, "Ask Claude to improve it"), onPhone ? h("p", { class: "quiet" }, "Saved as you type. To post it, open Post a video on your PC and press Check it before posting.") : review))));
}

function facts(p, a) {
  const y = p.body.youtube, g = p.body.instagram, dl = (rows) => h("dl", null, rows.filter(Boolean).map(([k, v]) => [h("dt", null, k), h("dd", null, v)]));
  return h("section", { class: "final" }, h("h3", null, plat(a.platform), a.name, h("small", null, a.handle)),
    a.platform === "youtube" ? dl([["Title", y.title], ["Description", y.description || "None"], y.tags ? ["Tags", y.tags] : null, ["Who can see it", y.publish_at ? "Private now, public on " + new Date(y.publish_at).toLocaleString(undefined, { dateStyle: "full", timeStyle: "short" }) : SEEN[y.privacy] + (y.privacy === "public" ? ", right away" : "")], ["Made for kids", y.made_for_kids ? "Yes" : "No"], ["Category", KINDS.find((k) => k[0] === y.category)?.[1]], ["Altered or synthetic label", y.ai_label ? "On" : "Off"]])
      : dl([["Caption", g.caption || "None"], ["Who can see it", "Everyone who can see your account, right away"], ["In your feed", g.share_to_feed === false ? "No" : "Yes"], ["Cover", g.cover_s ? clock(g.cover_s) : "First frame"], ["AI label", g.ai_label ? "On" : "Off"], g.public_url ? ["Fetched from", g.public_url] : null]));
}

function confirm(p, pv) {
  const ts = pv.targets.map((t) => ({ ...t, a: nameOf(t.id) })), sample = store.state.workspace === "sample", y = p.body.youtube;
  const one = ts.length === 1 && ts[0].a, how = one && one.platform === "youtube" ? (y.publish_at ? "Schedule on " : { public: "Post publicly to ", unlisted: "Post unlisted to ", private: "Upload privately to " }[y.privacy]) : "Post to ";
  const btn = h("button", { class: "btn primary big", onclick: async () => { btn.disabled = true; btn.textContent = "Starting…"; let bad = null;
    for (const t of ts) try { await api(`/api/post/${p.id}/publish`, { target: t.id, fingerprint: t.fingerprint }); } catch (e) { bad = e.message; break; }
    await d.shut(); if (bad) toast(bad, "bad"); await refreshState(); go("#/post/" + p.id); } }, (sample ? "Practice: " : "") + (one ? how + one.name : `Post to ${ts.length} channels`));
  const d = h("dialog", { class: "confirm", "aria-labelledby": "ct" }, h("header", null, h("h2", { id: "ct" }, "This is exactly what goes out"), h("button", { class: "icon", "aria-label": "Close", onclick: () => d.shut() }, icon("close"))),
    h("div", { class: "confirm-b" }, h("div", { class: "cv" }, h("video", { src: "/media/" + p.media.id, controls: true, playsinline: true }), h("small", null, p.media.name)), h("div", null, pv.warnings.map((w) => h("p", { class: "note" }, w)), ts.map((t) => facts(p, t.a)))),
    h("footer", null, h("p", null, sample ? "This is sample data, so pressing it only runs a practice. Nothing is posted." : "This button sends it. You can delete the video on the platform later, but not from here."), h("button", { class: "btn", onclick: () => d.shut() }, "Go back"), btn));
  openDialog(d); d.querySelector("footer .btn").focus();
}

function sent(p) {
  if (p.state === "publishing") poll = setTimeout(() => location.hash === "#/post/" + p.id && rerender(), 900);
  const head = { publishing: "Sending it now", sent: Object.values(p.results).every((r) => r.state === "done") ? (Object.values(p.results)[0].sample ? "Practice run finished" : "It's up") : "Finished, with something to check" }[p.state];
  return h("div", { class: "editor" }, h("a", { class: "back", href: "#/post" }, icon("back"), "All posts"), h("header", { class: "page-head", "data-in": "" }, h("div", null, h("h1", null, head), h("p", { class: "sub" }, titleOf(p)))),
    Object.entries(p.results).map(([id, r]) => h("section", { class: "result " + r.state, "data-in": "" }, h("h3", null, nameOf(id) ? plat(nameOf(id).platform) : null, r.name, h("em", { class: r.state }, badge(r))),
      r.state === "sending" ? [h("progress", { value: r.progress || 0, max: 1 }), h("p", { class: "quiet" }, "Keep Control Room open until this finishes.")] : null, r.message ? h("p", null, r.message) : null,
      r.url ? h("a", { class: "btn", href: r.url, target: "_blank", rel: "noopener noreferrer" }, "See it", icon("out")) : null)),
    p.media ? h("div", { class: "cv", "data-in": "" }, h("video", { src: "/media/" + p.media.id, controls: true, playsinline: true })) : null);
}
