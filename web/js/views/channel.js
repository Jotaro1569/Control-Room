import { h, api, num, pct, secs, day, ago, times, icon, plat, thumb, empty, tableOf, toast, clock, fig, asks } from "../util.js";
import { wall, hundred, daily, bars, leakMap, spark } from "../charts.js";
import { seen, move, mood, BOTH } from "../motion.js";
import { refreshState, store } from "../app.js";
import { ask } from "../chat.js";

export const SOURCES = { SHORTS: "Shorts feed", YT_SEARCH: "YouTube search", YT_CHANNEL: "Your channel page", SUBSCRIBER: "Home and subscriptions", RELATED_VIDEO: "Suggested videos",
  EXT_URL: "Other websites and apps", NOTIFICATION: "Notifications", PLAYLIST: "Playlists", YT_OTHER_PAGE: "Other YouTube pages", NO_LINK_OTHER: "Direct or unknown", END_SCREEN: "End screens",
  SOUND_PAGE: "Sound pages", HASHTAGS: "Hashtag pages", VIDEO_REMIXES: "Remixes", SHORTS_CONTENT_LINKS: "Links in Shorts", ADVERTISING: "Ads", LIVE_REDIRECT: "Live redirects" };
export const sourceRows = (t) => Object.entries(t || {}).map(([k, v]) => [SOURCES[k] || k.toLowerCase().replaceAll("_", " "), v]).filter((r) => r[1] > 0).sort((a, b) => b[1] - a[1]).slice(0, 7);
const country = (c) => { try { return new Intl.DisplayNames(["en"], { type: "region" }).of(c); } catch { return c; } };
let range = 28, sort = "newest";

export const problem = (a) => a.sync_error ? h("div", { class: "alert", "data-in": "" }, h("b", null, a.sync_state === "quota" ? "Paused for now" : "Not up to date"), h("p", null, a.sync_error),
  ["expired", "scope", "disabled"].includes(a.sync_state) ? h("a", { class: "btn", href: "#/connect" }, "Fix it in Connections") : null) : null;

export default async function channel(id) {
  const d = await api("/api/channel/" + encodeURIComponent(id)), a = d.account, yt = a.platform === "youtube", p = d.pattern;
  const measure = yt ? "views" : "reach", rows = d.days.filter((x) => x[measure] !== undefined && x[measure] !== null);
  const fresh = !a.synced_at && a.busy, K = (k) => id + ":" + k;

  const head = h("header", { class: "page-head ch-head", "data-in": "fade" },
    h("h1", null, a.name), h("p", { class: "sub" }, plat(a.platform), a.handle, a.followers !== null ? h("span", null, h("b", null, num(a.followers)), yt ? " subscribers" : " followers") : null),
    h("div", { class: "row fresh" }, h("span", { class: "quiet" }, a.busy ? a.busy + "…" : "Updated " + ago(a.synced_at)),
      h("button", { class: "btn small" + (a.busy ? " spin" : ""), disabled: !!a.busy, onclick: async (e) => { const b = e.currentTarget; b.disabled = true; b.classList.add("spin"); try { const r = await api("/api/refresh", { account: a.id }); if (r.message) toast(r.message); await refreshState(); } catch (x) { toast(x.message, "bad"); } b.disabled = false; b.classList.remove("spin"); } }, icon("refresh"), "Refresh")));

  if (fresh) return h("div", null, head, empty("Your numbers are on their way", "The first read goes through every video, so it takes longer than later ones. This page fills in by itself."));
  if (!d.items.length) return h("div", null, head, problem(a), empty("No videos here yet", "When this channel has a video, its numbers show up here.", h("a", { class: "btn primary", href: "#/post" }, "Post a video")));

  // The answer first: where this channel loses people. One number, one sentence, and the audience itself.
  const say = (n, text, small) => h("div", { class: "say" }, n === null ? null : fig(K("lead"), n, pct, "lead"), h("div", null, h("h2", null, text), small ? h("p", { class: "quiet" }, small) : null));
  let hero;
  if (p.curve_n >= 3 && d.typical) {
    const [x, y, z] = p.phases.map((q) => q.lost), rest = d.typical.curve.at(-1)[1], len = d.typical.length, half = Math.max(3, len / 2);
    const P = [[x, "left in the first 3 seconds", "in the first 3 seconds", 0, 3], [y, "left before halfway", "between 3 seconds and halfway", 3, half], [z, "left in the second half", "in the second half", half, len]], w = P.reduce((m, q) => (q[0] > m[0] ? q : m));
    const at = (t) => { const c = d.typical.curve, f = t / len; let k = c.findIndex((q) => q[0] >= f); if (k < 1) k = Math.max(0, k); return c[k]?.[1] ?? 0; };
    const g = wall({ pts: d.typical.curve.map(([f, v]) => [f * len, v]), dur: len, tall: 330, rest: "Each strip is a moment in the video. Move across them to read any second.", marks: [{ from_s: w[3], to_s: w[4], lost: at(w[3]) - at(w[4]), name: null, fade: 0.2 }],
      label: `Your usual video, second by second: ${pct(x)} leave in the first 3 seconds, ${pct(y)} before halfway, ${pct(z)} in the second half, ${pct(rest)} stay to the end.` });
    const ph = [...P, [rest, "still there at the end", "", len * 0.97, len + 1]].map((q) => h("li", { class: q === w ? "hot" : "", onpointerenter: () => g.focusOn(q[3], q[4]), onpointerleave: () => g.focusOn() }, fig(K("ph" + q[1]), q[0], pct), h("span", null, q[1])));
    hero = h("section", { class: "hero" }, h("div", { "data-in": "" }, say(w[0], `of viewers leave ${w[2]} of a typical video.`, `That's where you lose the most. It's the middle value of your last ${p.curve_n} videos with watch data, worked out by this app from YouTube's retention numbers.`)), h("div", { "data-in": "fade" }, g), h("ul", { class: "phases", "data-in": "" }, ph));
  } else if (p.skip_n >= 3) {
    hero = h("section", { class: "hero" }, h("div", { "data-in": "" }, say(p.skip, "of people skip a typical Reel in its first 3 seconds.", (p.avg_pct ? `People see ${pct(p.avg_pct)} of it on average. ` : "") + `The middle value of ${p.skip_n} Reels. Instagram gives apps the skip rate and average watch time, but not the second-by-second graph.`)),
      h("div", { "data-in": "fade" }, hundred(p.skip)), h("ul", { class: "phases two-up", "data-in": "" }, h("li", { class: "hot" }, h("b", { class: "fig" }, pct(p.skip)), h("span", null, "skipped in the first 3 seconds")), h("li", null, h("b", { class: "fig" }, pct(1 - p.skip)), h("span", null, "stayed past 3 seconds"))));
  } else {
    hero = h("section", { class: "hero none" }, h("div", { "data-in": "" }, say(null, yt ? "Not enough watch data yet to say where people leave." : "Not enough Reels with watch data yet to see a pattern.",
      yt ? "YouTube sends watch data 2 to 3 days after a video goes up. The pattern shows once three videos have it." : "Instagram sends it within 2 days of posting. The pattern shows once three Reels have it.")));
  }
  hero.append(h("div", { "data-in": "" }, asks(["Why do people leave my videos?", "What should I make next?"], ask)));

  // The numbers, for the range you pick. The figures and the line move from the old range to the new one.
  const figs = h("div", { class: "stats" }), plot = h("div", { class: "plot" }), under = h("div"), seg = h("div", { class: "filter", role: "group", "aria-label": "Time range" }, h("i", { "aria-hidden": "true" }), [7, 28, 56].map((n) => h("button", { onclick: () => { if (range !== n) { range = n; drawRange(true); } } }, n + " days")));
  let shape = null;
  const drawRange = (again) => {
    const now = rows.slice(-range), prev = rows.slice(-range * 2, -range), sum = (r, k) => r.reduce((t, x) => t + (x[k] || 0), 0);
    const stat = (label, v, k, cls = "", f = num) => { const b = prev.length === range ? sum(prev, k) : null, n = sum(now, k), c = b ? n / b - 1 : null;
      return h("div", { class: "stat " + cls }, fig(K(k), v ?? n, f, "", again), h("span", null, label), c !== null && Number.isFinite(c) ? h("small", { class: c >= 0 ? "up" : "down" }, (c >= 0 ? "▲ " : "▼ ") + pct(Math.abs(c)) + " vs the " + range + " days before") : null); };
    const last = now.at(-1)?.day;
    [...seg.querySelectorAll("button")].forEach((b, i) => { const on = [7, 28, 56][i] === range; b.setAttribute("aria-pressed", String(on)); if (on) seg.style.setProperty("--at", i); });
    figs.replaceChildren(...[...(yt ? [stat("views", null, "views", "main"), stat("hours watched", sum(now, "estimatedMinutesWatched") / 60, "estimatedMinutesWatched"), stat("subscribers gained", null, "subscribersGained")] : [stat("accounts reached, added up by day", null, "reach", "main")]),
      h("div", { class: "stat" }, fig(K("avgp"), p.avg_pct, pct, "", again), h("span", null, "typical share watched"), p.avg_s ? h("small", null, secs(p.avg_s) + " on average") : null),
      a.total_views !== null ? h("div", { class: "stat" }, fig(K("all"), a.total_views, num, "", again), h("span", null, "views, all time")) : null].filter(Boolean));
    if (now.length > 1) { const c = daily({ rows: now.map((r) => [day(r.day), r[measure]]), name: yt ? "views" : "accounts", from: again ? shape : null }); shape = c.shape; plot.replaceChildren(c); }
    under.replaceChildren(now.length > 1 ? h("p", { class: "quiet" }, yt ? `${yt ? "Views" : "Accounts reached"} per day, up to ${day(last)}. YouTube finishes counting a day 2 to 3 days later.` : `Accounts reached per day, up to ${day(last)}. Instagram's numbers can run 2 days behind.`) : h("p", { class: "quiet" }, yt ? "Daily numbers start 2 to 3 days after your first views." : "Instagram hasn't sent daily reach for this account yet."),
      ...(now.length > 1 ? [tableOf("Show as a table", ["Day", yt ? "Views" : "Accounts reached"], now.map((r) => [day(r.day), num(r[measure])]))] : []));
  };
  drawRange();
  const src = yt ? h("section", { class: "src", "data-in": "" }, h("h3", null, "Where views come from"), sourceRows(d.traffic).length ? bars(sourceRows(d.traffic)) : h("p", { class: "quiet" }, "No sources reported in the last 28 days."),
    d.countries?.length ? h("p", { class: "quiet" }, "Top countries: " + d.countries.slice(0, 4).map(([c]) => country(c)).join(", ") + ". Last 28 days.") : null) : null;
  const flow = h("section", { class: "sec flow" }, h("div", { class: "sec-h", "data-in": "" }, h("h2", null, "Lately"), seg), h("div", { class: "flow-g" + (src ? "" : " one") }, h("div", { "data-in": "" }, figs, plot, under), src));

  // What separates the hits from the misses, shown with the videos themselves.
  const w = d.works, pg = d.page, W = { hold3: ["stayed past 3 seconds", pct], avg_pct: ["share watched", pct], send_rate: [yt ? "shares per 1,000 views" : "shares per 1,000 reached", (x) => (x * 1000).toFixed(1)] };
  const vlist = (label, xs, cls) => h("div", { class: "wk-v " + cls }, h("h3", null, label), h("ol", { style: { "--n": xs.length } }, xs.map((x) => h("li", null, h("a", { href: "#/video/" + x.id }, h("span", { class: "cov" }, thumb(x)), h("span", { class: "wk-t" }, h("b", { class: "fig" }, times(x.x)), h("span", null, x.title)))))));
  const works = w.k ? h("section", { class: "sec wk" }, h("div", { class: "sec-h", "data-in": "" }, h("h2", null, w.headline || "What your best videos do differently")),
    h("div", { class: "wk-l" }, h("div", { "data-in": "" }, vlist("Best against your usual", w.best, "hi")), h("div", { "data-in": "" }, vlist("Weakest", w.weakest, "lo"))),
    h("div", { class: "wk-g", "data-in": "" }, w.gaps.map((g) => { const [l, f] = W[g.key], max = Math.max(g.best, g.weakest) * 1.06, x = (v) => (v / max) * 100;
      const bar = h("div", { class: "db", role: "img", "aria-label": `Best ${f(g.best)}, weakest ${f(g.weakest)}` }, h("i", { style: { left: Math.min(x(g.best), x(g.weakest)) + "%", width: Math.abs(x(g.best) - x(g.weakest)) + "%" } }), h("u", { class: "lo", style: { left: x(g.weakest) + "%" } }), h("u", { class: "hi", style: { left: x(g.best) + "%" } }));
      if (!mood.quiet) seen(bar, () => { move(bar.children[0], { transform: ["scaleX(0)", "none"] }, 700, { easing: BOTH }); move(bar.children[2], { left: [x(g.weakest) + "%", x(g.best) + "%"] }, 700, { easing: BOTH }); });
      return h("div", { class: "wk-r" }, h("span", null, l), bar, h("span", { class: "wk-n" }, h("b", { class: "fig" }, f(g.best)), h("small", null, "against " + f(g.weakest)))); }),
      h("p", { class: "quiet" }, `The plain mark is your best ${w.k}, the orange one your weakest ${w.k}. `, w.lengths.length > 1 ? "By length, " + w.lengths.map((x) => `${x.name.toLowerCase()} gets ${times(x.typical)} your usual (${x.n} video${x.n === 1 ? "" : "s"})`).join(", ") + ". " : "",
        w.sure === "weak" ? `Only ${w.n} videos to go on, so treat this as a hunch.` : w.sure === "early" ? `From ${w.n} videos, so it's a first guess.` : `From ${w.n} videos.`)),
    h("div", { "data-in": "" }, asks(["Give me 3 ideas for my next video based on my best ones, with a hook for each."], ask))) : null;
  const pageBox = h("section", { class: "sec pg" }, h("div", { class: "pg-l", "data-in": "" }, h("h2", null, yt ? "Does your page win subscribers?" : "Does your page win followers?"),
      pg.rate !== null ? h("p", { class: "pg-n" }, fig(K("rate"), pg.rate, (x) => (pg.rate >= 100 ? num(x) : x.toFixed(1))), h("span", null, (yt ? "subscribers" : "followers") + " per 1,000 views")) : null, pg.basis ? h("p", { class: "quiet" }, pg.basis, pg.since ? " " + pg.since : "") : null,
      pg.problem ? h("p", { class: "pg-p" }, h("b", null, "People watch and don't follow."), " That points at the page, not the videos. Fix it before you change your hooks.") : null),
    h("div", { "data-in": "" }, pg.checks.length ? h("ul", { class: "pg-c" }, pg.checks.map((x) => h("li", { class: x.state }, h("em", null, { ok: "Good", read: "Check", look: "Look", fix: "Fix" }[x.state] || ""), h("div", null, h("b", null, x.title), h("p", null, x.detail))))) : h("p", null, "Press Refresh once to read your page's name and bio."),
      pg.unseen ? h("p", { class: "quiet" }, pg.unseen, " Under 1 per 1,000 is this app's own warning line, not a platform rule.") : null,
      asks(["Look at my page and rewrite the name and the first line of the bio. Give me three options for each."], ask)));

  const list = h("div");
  const drawList = () => {
    const xs = [...d.items], f = { newest: (x) => -x.published_at, views: (x) => -(x.views ?? -1), best: (x) => -(x.index?.value ?? -1), leaks: (x) => x.hold3 ?? 9 }[sort];
    xs.sort((m, n) => f(m) - f(n));
    const old = new Map([...list.querySelectorAll("li[data-id]")].map((e) => [e.dataset.id, e.getBoundingClientRect().top]));
    list.replaceChildren(h("ul", { class: "vids" + (yt ? "" : " ig") }, h("li", { class: "vh", "aria-hidden": "true" }, h("span", null, "Video"), h("span", null, "Views"), h("span", null, "Against your usual"), h("span", null, yt ? "Gone by 3\u00a0s" : "Skipped in 3\u00a0s"), h("span", null, "Share watched"), yt ? h("span", null, "Watching, start to end") : null),
      xs.map((v) => h("li", { "data-id": v.id }, h("a", { href: "#/video/" + v.id }, h("span", { class: "cov" }, thumb(v)), h("span", { class: "vt" }, h("b", null, v.title), h("small", null, day(v.published_at) + (v.duration_s ? ", " + clock(v.duration_s) : "") + (v.privacy && v.privacy !== "public" ? ", " + v.privacy : ""))),
        h("span", { class: "vn", "data-l": "Views" }, num(v.views)),
        h("span", { class: "vn idx " + (v.index && !v.young && v.index.value < 0.6 ? "down" : v.tier === "hit" ? "top" : ""), "data-l": "Against usual" }, v.young ? h("small", null, "New") : v.index ? [times(v.index.value), v.tier === "hit" ? h("small", { class: "hit-s" }, "Hit") : null] : "–"),
        h("span", { class: "vn", "data-l": yt ? "Gone by 3\u00a0s" : "Skipped" }, v.hold3 === null ? "–" : pct(Math.max(0, 1 - v.hold3))),
        h("span", { class: "vn", "data-l": "Watched" }, pct(v.stats?.avg_pct)), yt ? h("span", { class: "vs" }, v.curve ? spark(v.curve) : h("small", null, v.young ? "In 2 to 3 days" : "No data")) : null)))));
    // the rows travel to their new places
    if (old.size) list.querySelectorAll("li[data-id]").forEach((e) => { const dy = old.get(e.dataset.id) - e.getBoundingClientRect().top; if (dy) move(e, { transform: [`translateY(${dy}px)`, "none"] }, 620, { easing: BOTH }); });
  };
  drawList();

  return h("div", { class: "channel" }, head, problem(a),
    Object.entries(d.notes).filter(([k]) => k === "analytics").map(([, n]) => h("div", { class: "alert" }, h("b", null, "Watch data didn't load"), h("p", null, n.kind === "disabled" ? "Turn on the YouTube Analytics API in your Google project, then refresh." : n.message))),
    hero, works, pageBox, flow,
    d.leak_map.length > 1 ? h("section", { class: "sec heat" }, h("div", { class: "sec-h", "data-in": "" }, h("h2", null, "When people leave, video by video"), h("p", { class: "quiet" }, "Each row runs from the first second to the last. The hotter a block, the more viewers quit there.")), h("div", { "data-in": "fade" }, leakMap(d.leak_map))) : null,
    h("section", { class: "sec" }, h("div", { class: "sec-h", "data-in": "" }, h("h2", null, d.items.length + (d.items.length === 1 ? " video" : " videos")),
      h("label", { class: "pick" }, "Sort by", h("select", { onchange: (e) => { sort = e.target.value; drawList(); } }, [["newest", "Newest"], ["views", "Most views"], ["best", "Best against your usual"], ["leaks", "Weakest opening"]].map(([v, l]) => h("option", { value: v, selected: v === sort }, l))))), h("div", { "data-in": "fade" }, list),
      h("p", { class: "quiet foot" }, "“Against your usual” is this app's own comparison: views next to what your other videos had at the same age. It isn't a YouTube or Instagram number.")));
}
