import { h, api, num, pct, secs, day, ago, times, icon, plat, thumb, empty, tableOf, toast, clock } from "../util.js";
import { daily, bars, split, leakMap, spark } from "../charts.js";
import { refreshState, store } from "../app.js";
import { ask } from "../chat.js";

export const SOURCES = { SHORTS: "Shorts feed", YT_SEARCH: "YouTube search", YT_CHANNEL: "Your channel page", SUBSCRIBER: "Home and subscriptions", RELATED_VIDEO: "Suggested videos",
  EXT_URL: "Other websites and apps", NOTIFICATION: "Notifications", PLAYLIST: "Playlists", YT_OTHER_PAGE: "Other YouTube pages", NO_LINK_OTHER: "Direct or unknown", END_SCREEN: "End screens",
  SOUND_PAGE: "Sound pages", HASHTAGS: "Hashtag pages", VIDEO_REMIXES: "Remixes", SHORTS_CONTENT_LINKS: "Links in Shorts", ADVERTISING: "Ads", LIVE_REDIRECT: "Live redirects" };
export const sourceRows = (t) => Object.entries(t || {}).map(([k, v]) => [SOURCES[k] || k.toLowerCase().replaceAll("_", " "), v]).filter((r) => r[1] > 0).sort((a, b) => b[1] - a[1]).slice(0, 7);
const country = (c) => { try { return new Intl.DisplayNames(["en"], { type: "region" }).of(c); } catch { return c; } };
let range = 28, sort = "newest";

export const problem = (a) => a.sync_error ? h("div", { class: "alert" }, h("b", null, a.sync_state === "quota" ? "Paused for now" : "Not up to date"), h("p", null, a.sync_error),
  ["expired", "scope", "disabled"].includes(a.sync_state) ? h("a", { class: "btn", href: "#/connect" }, "Fix it in Connections") : null) : null;

export default async function channel(id) {
  const d = await api("/api/channel/" + encodeURIComponent(id)), a = d.account, yt = a.platform === "youtube", p = d.pattern;
  const measure = yt ? "views" : "reach", rows = d.days.filter((x) => x[measure] !== undefined && x[measure] !== null);
  const fresh = !a.synced_at && a.busy;

  const head = h("header", { class: "page-head" },
    h("div", null, h("h1", null, a.name), h("p", { class: "sub" }, plat(a.platform), a.handle, a.followers !== null ? [" ", h("b", null, num(a.followers)), yt ? " subscribers" : " followers"] : null)),
    h("div", { class: "row" }, h("span", { class: "quiet" }, a.busy ? a.busy + "…" : "Updated " + ago(a.synced_at)),
      h("button", { class: "btn", disabled: !!a.busy, onclick: async (e) => { e.target.disabled = true; try { const r = await api("/api/refresh", { account: a.id }); if (r.message) toast(r.message); await refreshState(); } catch (x) { toast(x.message, "bad"); } e.target.disabled = false; } }, icon("refresh"), "Refresh")));

  if (fresh) return h("div", null, head, empty("Your numbers are on their way", "The first read goes through every video, so it takes longer than later ones. This page fills in by itself."));
  if (!d.items.length) return h("div", null, head, problem(a), empty("No videos here yet", "When this channel has a video, its numbers show up here.", h("a", { class: "btn primary", href: "#/post" }, "Post a video")));

  // The answer first: where this channel loses people.
  let hero;
  if (p.curve_n >= 3) {
    const [x, y, z] = p.phases.map((q) => q.lost), rest = Math.max(0, 1 - x - y - z);
    hero = h("section", { class: "hero" }, h("h2", null, p.headline),
      split([{ name: "Gone within 3 seconds", v: x, cls: "l3" }, { name: "Gone before halfway", v: y, cls: "l2" }, { name: "Gone in the second half", v: z, cls: "l1" }, { name: "Still watching at the end", v: rest, cls: "hold" }]),
      h("p", { class: "quiet" }, `The middle value of your last ${p.curve_n} videos with watch data. Worked out by this app from YouTube's retention numbers.`));
  } else if (p.skip_n >= 3) {
    hero = h("section", { class: "hero" }, h("h2", null, p.headline),
      split([{ name: "Skipped in the first 3 seconds", v: p.skip, cls: "l3" }, { name: "Stayed past 3 seconds", v: 1 - p.skip, cls: "hold" }]),
      h("p", { class: "quiet" }, `The middle value of ${p.skip_n} Reels. Instagram gives apps the skip rate and average watch time, but not the second-by-second graph.`));
  } else {
    hero = h("section", { class: "hero" }, h("h2", null, yt ? "Not enough watch data yet to say where people leave." : "Not enough Reels with watch data yet to see a pattern."),
      h("p", { class: "quiet" }, yt ? "YouTube sends watch data 2 to 3 days after a video goes up. The pattern shows once three videos have it." : "Instagram sends it within 2 days of posting. The pattern shows once three Reels have it."));
  }
  hero.append(h("div", { class: "row asks" }, ["Why do people leave my videos?", "What should I make next?"].map((q) => h("button", { class: "chip", onclick: () => ask(q) }, q))));

  const body = h("div");
  const drawRange = () => {
    const now = rows.slice(-range), prev = rows.slice(-range * 2, -range), sum = (r, k) => r.reduce((t, x) => t + (x[k] || 0), 0);
    const stat = (label, v, k, goodUp = true) => { const b = prev.length === range ? sum(prev, k) : null, n = sum(now, k), c = b ? n / b - 1 : null;
      return h("div", { class: "stat" }, h("span", null, label), h("b", null, v ?? num(n)), c !== null && Number.isFinite(c) ? h("small", { class: (c >= 0) === goodUp ? "up" : "down" }, (c >= 0 ? "▲ " : "▼ ") + pct(Math.abs(c)) + " vs the " + range + " days before") : null); };
    const last = now.at(-1)?.day;
    body.replaceChildren(
      h("div", { class: "filter", role: "group", "aria-label": "Time range" }, [7, 28, 56].map((n) => h("button", { class: n === range ? "on" : "", "aria-pressed": String(n === range), onclick: () => { range = n; drawRange(); } }, n + " days"))),
      h("div", { class: "stats" }, yt ? [stat("Views", null, "views"), stat("Hours watched", num(sum(now, "estimatedMinutesWatched") / 60), "estimatedMinutesWatched"),
        stat("Subscribers gained", null, "subscribersGained")] : [stat("Accounts reached, added up by day", null, "reach")],
        h("div", { class: "stat" }, h("span", null, "Typical share watched"), h("b", null, pct(p.avg_pct)), h("small", null, p.avg_s ? secs(p.avg_s) + " on average" : "")),
        a.total_views !== null ? h("div", { class: "stat" }, h("span", null, "Views, all time"), h("b", null, num(a.total_views))) : null),
      h("div", { class: "two" },
        h("section", { class: "panel" }, h("h3", null, yt ? "Views per day" : "Accounts reached per day"),
          now.length > 1 ? daily({ rows: now.map((r) => [day(r.day), r[measure]]), name: yt ? "views" : "accounts" }) : h("p", { class: "quiet" }, yt ? "Daily numbers start 2 to 3 days after your first views." : "Instagram hasn't sent daily reach for this account yet."),
          now.length > 1 ? h("p", { class: "quiet" }, yt ? `Up to ${day(last)}. YouTube finishes counting a day 2 to 3 days later.` : `Up to ${day(last)}. Instagram's numbers can run 2 days behind.`) : null,
          now.length > 1 ? tableOf("Show as a table", ["Day", yt ? "Views" : "Accounts reached"], now.map((r) => [day(r.day), num(r[measure])])) : null),
        yt ? h("section", { class: "panel" }, h("h3", null, "Where views come from"), sourceRows(d.traffic).length ? bars(sourceRows(d.traffic)) : h("p", { class: "quiet" }, "No sources reported in the last 28 days."),
          d.countries?.length ? h("p", { class: "quiet" }, "Top countries: " + d.countries.slice(0, 4).map(([c]) => country(c)).join(", ") + ". Last 28 days.") : null) : null));
  };
  drawRange();

  // What separates the hits from the misses, and whether the page turns views into followers.
  const w = d.works, pg = d.page, W = { hold3: ["Stayed past 3 seconds", pct], avg_pct: ["Share watched", pct], send_rate: [yt ? "Shares per 1,000 views" : "Shares per 1,000 reached", (x) => (x * 1000).toFixed(1)] };
  const vlist = (label, xs, cls) => h("div", null, h("h4", null, label), h("ul", { class: "wk-v" }, xs.map((x) => h("li", null, h("a", { href: "#/video/" + x.id }, x.title), h("b", { class: cls }, times(x.x))))));
  const works = w.k ? h("section", { class: "panel wk" }, h("h3", null, "What your best videos do differently"), w.headline ? h("p", { class: "wk-h" }, w.headline) : null,
    h("div", { class: "wk-g" }, w.gaps.map((g) => { const [l, f] = W[g.key], max = Math.max(g.best, g.weakest) * 1.12, lo = Math.min(g.best, g.weakest) / max * 100, hi = Math.max(g.best, g.weakest) / max * 100;
      return h("div", { class: "wk-r" }, h("span", null, l), h("div", { class: "db", role: "img", "aria-label": `Best ${f(g.best)}, weakest ${f(g.weakest)}` }, h("i", { style: { left: lo + "%", width: hi - lo + "%" } }), h("u", { class: "lo", style: { left: (g.weakest / max) * 100 + "%" } }), h("u", { class: "hi", style: { left: (g.best / max) * 100 + "%" } })), h("small", null, h("b", null, f(g.best)), " against " + f(g.weakest))); })),
    h("ul", { class: "legend" }, h("li", null, h("i", { class: "sw dot-hi" }), `Best ${w.k}`), h("li", null, h("i", { class: "sw dot-lo" }), `Weakest ${w.k}`)),
    h("div", { class: "wk-l" }, vlist("Best against your usual", w.best, "up"), vlist("Weakest", w.weakest, "down")),
    w.lengths.length > 1 ? h("p", { class: "quiet" }, "Typical result by length: " + w.lengths.map((x) => `${x.name.toLowerCase()} gets ${times(x.typical)} your usual (${x.n} video${x.n === 1 ? "" : "s"})`).join(", ") + ".") : null,
    h("p", { class: "quiet" }, w.sure === "weak" ? `Only ${w.n} videos to go on, so treat this as a hunch.` : w.sure === "early" ? `From ${w.n} videos, so it's a first guess.` : `From ${w.n} videos.`),
    h("div", { class: "row" }, h("button", { class: "btn", onclick: () => ask("Give me 3 ideas for my next video based on my best ones, with a hook for each.") }, icon("chat"), "Get ideas from these"))) : null;
  const pageBox = h("section", { class: "panel pg" }, h("h3", null, yt ? "Does your page win subscribers?" : "Does your page win followers?"),
    pg.rate !== null ? h("p", { class: "pg-n" }, h("b", null, pg.rate >= 100 ? num(pg.rate) : pg.rate.toFixed(1)), (yt ? " subscribers" : " followers") + " per 1,000 views") : null, pg.basis ? h("p", { class: "quiet" }, pg.basis, pg.since ? " " + pg.since : "") : null,
    pg.problem ? h("p", { class: "pg-p" }, h("b", null, "People watch and don't follow."), " That points at the page, not the videos. Fix it before you change your hooks.") : null,
    pg.checks.length ? h("ul", { class: "pg-c" }, pg.checks.map((x) => h("li", { class: x.state }, h("b", null, x.title), h("span", null, x.detail)))) : h("p", null, "Press Refresh once to read your page's name and bio."),
    pg.unseen ? h("p", { class: "quiet" }, pg.unseen, " Under 1 per 1,000 is this app's own warning line, not a platform rule.") : null,
    h("div", { class: "row" }, h("button", { class: "btn", onclick: () => ask("Look at my page and rewrite the name and the first line of the bio. Give me three options for each.") }, icon("chat"), "Rewrite it with Claude")));

  const list = h("div");
  const drawList = () => {
    const xs = [...d.items], f = { newest: (x) => -x.published_at, views: (x) => -(x.views ?? -1), best: (x) => -(x.index?.value ?? -1), leaks: (x) => x.hold3 ?? 9 }[sort];
    xs.sort((m, n) => f(m) - f(n));
    list.replaceChildren(h("ul", { class: "vids" + (yt ? "" : " ig") }, h("li", { class: "vh", "aria-hidden": "true" }, h("span", null, "Video"), h("span", null, "Views"), h("span", null, "Against your usual"), h("span", null, yt ? "Gone by 3\u00a0s" : "Skipped in 3\u00a0s"), h("span", null, "Share watched"), yt ? h("span", null, "Watching, start to end") : null),
      xs.map((v) => h("li", null, h("a", { href: "#/video/" + v.id }, thumb(v), h("span", { class: "vt" }, h("b", null, v.title), h("small", null, day(v.published_at) + (v.duration_s ? ", " + clock(v.duration_s) : "") + (v.privacy && v.privacy !== "public" ? ", " + v.privacy : ""))),
        h("span", { class: "vn", "data-l": "Views" }, num(v.views)),
        h("span", { class: "vn", "data-l": "Against usual" }, v.young ? h("small", null, "New") : v.index ? h("span", { class: "idx " + (v.index.value >= 1.4 ? "up" : v.index.value < 0.6 ? "down" : "") }, times(v.index.value), v.tier === "hit" ? h("small", { class: "hit-s" }, "Hit") : null) : "–"),
        h("span", { class: "vn", "data-l": yt ? "Gone by 3\u00a0s" : "Skipped" }, v.hold3 === null ? "–" : pct(Math.max(0, 1 - v.hold3))),
        h("span", { class: "vn", "data-l": "Watched" }, pct(v.stats?.avg_pct)), yt ? h("span", { class: "vs" }, v.curve ? spark(v.curve) : h("small", null, v.young ? "In 2 to 3 days" : "No data")) : null)))));
  };
  drawList();

  return h("div", null, head, problem(a),
    Object.entries(d.notes).filter(([k]) => k === "analytics").map(([, n]) => h("div", { class: "alert" }, h("b", null, "Watch data didn't load"), h("p", null, n.kind === "disabled" ? "Turn on the YouTube Analytics API in your Google project, then refresh." : n.message))),
    hero, h("div", { class: "two" }, works, pageBox), body,
    d.leak_map.length > 1 ? h("section", { class: "panel" }, h("h3", null, "When people leave, video by video"), h("p", { class: "quiet" }, "Each row runs from the first second to the last. The brighter a block, the more viewers quit there."), leakMap(d.leak_map)) : null,
    h("section", { class: "panel" }, h("div", { class: "panel-h" }, h("h3", null, d.items.length + (d.items.length === 1 ? " video" : " videos")),
      h("label", { class: "pick" }, "Sort by", h("select", { onchange: (e) => { sort = e.target.value; drawList(); } }, [["newest", "Newest"], ["views", "Most views"], ["best", "Best against your usual"], ["leaks", "Weakest opening"]].map(([v, l]) => h("option", { value: v, selected: v === sort }, l))))), list,
      h("p", { class: "quiet" }, "“Against your usual” is this app's own comparison: views next to what your other videos had at the same age. It isn't a YouTube or Instagram number.")));
}
