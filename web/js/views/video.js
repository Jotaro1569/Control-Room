import { h, api, num, pct, secs, day, dateTime, times, clock, icon, plat, thumb, tableOf, toast } from "../util.js";
import { retention, bars, daily, holdStrip } from "../charts.js";
import { store } from "../app.js";
import { ask } from "../chat.js";
import { sourceRows, problem } from "./channel.js";

export default async function video(id) {
  const d = await api("/api/video/" + encodeURIComponent(id)), v = d.item, a = d.analysis, st = v.stats || {}, yt = v.platform === "youtube";
  store.screen = { video: v.id, channel: v.account_id };
  const sample = store.state.workspace === "sample";

  const player = h("div", { class: "player" }, thumb(v, "big"),
    yt && !sample ? h("button", { class: "play", onclick: () => seek(0), "aria-label": "Play the video here" }, icon("play")) : null);
  function seek(t) {
    if (sample) return toast("In your own channel, this plays the video from " + clock(t) + ".");
    if (!yt) return;
    player.replaceChildren(h("iframe", { src: `https://www.youtube-nocookie.com/embed/${v.ext_id}?autoplay=1&rel=0&playsinline=1&start=${Math.max(0, Math.floor(t))}`, title: v.title, allow: "autoplay; encrypted-media; picture-in-picture", referrerpolicy: "strict-origin-when-cross-origin" }));
    player.scrollIntoView({ block: "nearest", behavior: "smooth" });
  }

  let watch;
  if (d.curve.length && v.duration_s) {
    const holder = h("div"), u = a.usual.curve;
    const draw = (other, otherName) => holder.replaceChildren(retention({ main: d.curve, usual: u, other, otherName, dur: v.duration_s, leaks: a.leaks, replays: a.replays, onSeek: seek }));
    draw();
    const legend = h("ul", { class: "legend" }, h("li", null, h("i", { class: "sw hold" }), "This video"), a.leaks.length ? h("li", null, h("i", { class: "sw leak" }), "Biggest drops") : null, u.length ? h("li", null, h("i", { class: "sw usual" }), "Your usual") : null);
    watch = h("section", { class: "panel" }, h("div", { class: "panel-h" }, h("h3", null, "Who's still watching"),
      d.others.length ? h("label", { class: "pick" }, "Compare with", h("select", { onchange: async (e) => { legend.querySelector(".cmp")?.remove(); if (!e.target.value) return draw();
        const o = await api("/api/curve/" + encodeURIComponent(e.target.value)); draw(o.curve, o.title); legend.append(h("li", { class: "cmp" }, h("i", { class: "sw other" }), o.title)); } },
        h("option", { value: "" }, "Nothing"), d.others.map((o) => h("option", { value: o.id }, o.title)))) : null),
      legend, holder, h("p", { class: "quiet" }, "Click the graph to play the video from that second. " + (d.curve[0][1] > 1 ? "It can start above 100% because loops and replays count again." : "")),
      tableOf("Show as a table", ["Time", "Still watching"], d.curve.filter((_, i) => i % 5 === 4).map(([t, x]) => [clock(t), pct(x)])));
  } else if (!yt && st.skip_rate !== undefined) {
    watch = h("section", { class: "panel" }, h("h3", null, "How well it held people"), holdStrip({ skip: st.skip_rate, avg: st.avg_s, dur: v.duration_s, usualSkip: a.usual.n >= 3 && a.usual.hold3 !== null ? 1 - a.usual.hold3 : null, usualPct: a.usual.n >= 3 ? a.usual.avg_pct : null }),
      h("p", { class: "quiet" }, "Instagram doesn't give apps the second-by-second graph you see on your phone. These two numbers are what it shares."));
  } else {
    watch = h("section", { class: "panel" }, h("h3", null, yt ? "Who's still watching" : "How well it held people"), h("p", null, a.young ? (yt ? "YouTube sends this graph 2 to 3 days after a video goes up. It fills in here by itself." : "Instagram sends this within 2 days of posting. It fills in here by itself.")
      : v.format === "video" || yt ? "YouTube has no graph for this one. That usually means too few views." : "Instagram sent no watch data for this post."));
  }

  // Four questions in the order they matter. A dot shows this video, the tick shows your usual.
  const T = { hook: [pct, "stayed past 3 seconds"], middle: [pct, "of it watched on average"], sent: [(x) => (x * 1000).toFixed(1), yt ? "shares per 1,000 views" : "shares per 1,000 people reached"], followed: [(x) => (x * 1000).toFixed(1), "new subscribers per 1,000 views"] };
  const G = { better: "Better than your usual", worse: "Below your usual", usual: "Your usual" };
  const tests = a.tests.some((t) => t.value !== null) ? h("ol", { class: "tests" }, a.tests.map((t) => { const [f, unit] = T[t.key], top = Math.max(t.value ?? 0, t.usual ?? 0) * 1.25 || 1, max = t.key === "hook" || t.key === "middle" ? Math.max(1, top / 1.25) : top;
    return h("li", { class: t.grade || "none" }, h("h3", null, t.question), t.value === null ? h("p", { class: "quiet" }, t.key === "followed" && !yt ? "Instagram doesn't say this per Reel. Your channel page shows it for the whole account." : "No numbers for this yet.")
      : [h("b", null, f(t.value)), h("span", null, unit), h("div", { class: "tt" }, h("i", { style: { width: (t.value / max) * 100 + "%" } }), t.usual !== null ? h("em", { style: { left: (t.usual / max) * 100 + "%" } }) : null), h("small", null, t.grade ? G[t.grade] + (t.grade === "usual" ? "" : ", " + f(t.usual)) : "Not enough videos to compare")]); })) : null;

  const lvl = { bad: "Fix", good: "Keep", info: "Note" };
  const finds = h("section", { class: "panel" }, h("h3", null, "What the numbers say"),
    a.findings.length ? h("ul", { class: "finds" }, a.findings.map((f) => h("li", { class: f.level }, h("em", null, lvl[f.level]), h("div", null, h("b", null, f.title), h("p", null, f.detail), f.fix ? h("p", { class: "fix" }, f.fix) : null))))
      : h("p", null, a.young ? "Too new to judge. Give it two or three days." : "Nothing stands out. It behaved like your usual video."),
    h("p", { class: "quiet" }, { good: `Compared with ${a.usual.n} of your own videos.`, early: `Compared with only ${a.usual.n} of your own videos, so treat this as a first guess.`, thin: "There aren't enough of your own videos to compare with yet, so these are general rules of thumb." }[a.confidence] + " The advice is this app's reading, not YouTube's or Instagram's."));

  const cell = (l, x, note) => x === null || x === undefined || x === "–" ? null : h("div", { class: "stat" }, h("span", null, l), h("b", null, x), note ? h("small", null, note) : null);
  const n = (k) => (st[k] === undefined || st[k] === null ? null : num(st[k]));
  const stats = h("div", { class: "stats" }, cell("Views", num(v.views), a.index && !a.young ? times(a.index.value) + " your usual at this age" : null), cell("Likes", num(v.likes)), cell("Comments", num(v.comments)),
    cell("Average watch", st.avg_s ? secs(st.avg_s) : null, st.avg_pct ? pct(st.avg_pct) + " of the video" : null), cell("Shares", n("shares")), cell("Saves", n("saves")), cell("Accounts reached", n("reach")),
    cell(yt ? "Subscribers from it" : "Follows from it", n("follows")), cell("Engaged views", a.engaged !== null ? pct(a.engaged) : null, "of all views"), cell("Thumbnail clicks", st.ctr ? pct(st.ctr, 1) : null, st.impressions ? "of " + num(st.impressions) + " times shown" : null));

  const growth = d.snapshots.length > 3 && a.young ? h("section", { class: "panel" }, h("h3", null, "Views so far"), daily({ rows: d.snapshots.map(([t, x]) => [dateTime(t), x]), name: "views in total", height: 180 }), h("p", { class: "quiet" }, "Counted each time this app refreshed.")) :
    v.daily?.length > 1 ? h("section", { class: "panel" }, h("h3", null, "Views per day"), daily({ rows: v.daily.map(([x, y]) => [day(x), y]), name: "views", height: 180 }), tableOf("Show as a table", ["Day", "Views"], v.daily.map(([x, y]) => [day(x), num(y)]))) : null;

  return h("div", { class: "video" },
    h("a", { class: "back", href: "#/channel/" + v.account_id }, icon("back"), d.account.name), problem(d.account),
    h("header", { class: "v-head" }, player, h("div", null, h("p", { class: "sub" }, plat(v.platform), dateTime(v.published_at), v.duration_s ? ", " + clock(v.duration_s) + " long" : "", v.privacy && v.privacy !== "public" ? ", " + v.privacy : ""),
      h("h1", null, v.title), h("p", { class: "verdict" }, a.verdict), a.tier === "hit" ? h("p", { class: "hit" }, "A hit for this channel: " + times(a.index.value) + " your usual views at this age.") : null,
      d.script ? h("p", { class: "quiet" }, "Opened with “" + (d.script.hook || "no hook written") + "” ", h("a", { href: "#/write/" + d.script.id }, "See the script")) : null,
      h("div", { class: "row" }, h("button", { class: "btn primary", onclick: () => ask(d.curve.length || st.skip_rate !== undefined ? "Why did people leave this video, and what should I change next time?" : "What can you tell me about this video so far?") }, icon("chat"), "Ask Claude about it"),
        v.url ? h("a", { class: "btn", href: v.url, target: "_blank", rel: "noopener noreferrer" }, "Open on " + (yt ? "YouTube" : "Instagram"), icon("out")) : null,
        yt && !sample ? h("a", { class: "btn", href: `https://studio.youtube.com/video/${v.ext_id}/analytics/tab-reach_viewers/period-default`, target: "_blank", rel: "noopener noreferrer" }, "Open in Studio", icon("out")) : null))),
    stats, tests, h("div", { class: "two wide-l" }, watch, finds),
    h("div", { class: "two" }, growth, v.traffic && sourceRows(v.traffic).length ? h("section", { class: "panel" }, h("h3", null, "Where its views come from"), bars(sourceRows(v.traffic))) : null,
      v.comment_sample?.length ? h("section", { class: "panel" }, h("h3", null, "Newest comments"), h("ul", { class: "comments" }, v.comment_sample.slice(0, 8).map((c) => h("li", null, c.text)))) : null),
    yt ? h("p", { class: "quiet foot" }, "YouTube doesn't let apps read “viewed or swiped away”. Engaged views and the first 3 seconds are the closest it shares. The exact figure is in Studio.") : null);
}
