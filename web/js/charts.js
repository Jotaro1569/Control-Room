import { h, s, showTip, hideTip, pct, num, clock } from "./util.js";

function nice(max, n = 4) {
  if (!(max > 0)) return [0, 1];
  const raw = max / n, p = 10 ** Math.floor(Math.log10(raw)), step = [1, 2, 2.5, 5, 10].map((k) => k * p).find((k) => k >= raw);
  const out = [];
  for (let v = 0; v < max + step * 0.999; v += step) out.push(+v.toPrecision(12));
  return out;
}
/** Draw at the real pixel width, so text never scales and lines stay crisp. Redraws when the box changes. */
export function responsive(draw, cls = "") {
  const box = h("div", { class: "chart " + cls });
  let last = 0;
  new ResizeObserver(([e]) => {
    const w = Math.floor(e.contentRect.width);
    if (w > 120 && w !== last) { last = w; box.replaceChildren(draw(w)); }
  }).observe(box);
  return box;
}
const path = (pts) => pts.map((p, i) => (i ? "L" : "M") + p[0].toFixed(1) + " " + p[1].toFixed(1)).join("");

/** Where viewers leave. `main` and `others` are [[second, share]]; drops are marked under the curve they belong to. */
export function retention({ main, usual, other, otherName, dur, leaks, replays, onSeek }) {
  return responsive((W) => {
    const H = W < 520 ? 270 : 340, L = 44, R = 14, T = 26, B = 46, iw = W - L - R, ih = H - T - B;
    const top = Math.max(1, ...main.map((p) => p[1]), ...(other || []).map((p) => p[1] )), ymax = top > 1.02 ? Math.ceil(top * 10) / 10 : 1;
    const x = (t) => L + (t / dur) * iw, y = (v) => T + ih - (Math.min(v, ymax) / ymax) * ih;
    const step = [1, 2, 5, 10, 15, 30, 60, 120, 300, 600].find((k) => (dur / k) * 46 <= iw) || 900;
    const xt = []; for (let t = 0; t <= dur + 0.01; t += step) xt.push(t);
    const val = (pts, t) => { if (!pts?.length) return null; let b = pts[0]; for (const p of pts) if (Math.abs(p[0] - t) < Math.abs(b[0] - t)) b = p; return b[1]; };
    const P = main.map((p) => [x(p[0]), y(p[1])]);
    const cross = s("line", { class: "cross", y1: T, y2: T + ih, visibility: "hidden" }), dot = s("circle", { class: "dot hold", r: 5, visibility: "hidden" });
    const svg = s("svg", { width: W, height: H, viewBox: `0 0 ${W} ${H}`, role: "img", tabindex: "0",
      "aria-label": `Share of viewers still watching, second by second. ${pct(val(main, 3))} at 3 seconds, ${pct(main.at(-1)[1])} at the end.` },
      [0, 0.25, 0.5, 0.75, 1].map((v) => [s("line", { class: v ? "grid" : "axis", x1: L, x2: W - R, y1: y(v), y2: y(v) }),
        s("text", { class: "tick", x: L - 8, y: y(v) + 4, "text-anchor": "end" }, pct(v))]),
      xt.map((t) => s("text", { class: "tick", x: x(t), y: H - B + 20, "text-anchor": t === 0 ? "start" : x(t) > W - 24 ? "end" : "middle" }, clock(t))),
      s("text", { class: "axis-name", x: L, y: H - 6 }, "Time in the video"),
      s("path", { class: "area hold", d: path(P) + `L${x(dur)} ${y(0)}L${P[0][0]} ${y(0)}Z` }),
      leaks.map((l) => {
        const seg = main.filter((p) => p[0] >= l.from_s - dur / 200 && p[0] <= l.to_s + dur / 200).map((p) => [x(p[0]), y(p[1])]);
        return seg.length > 1 ? s("path", { class: "area leak", d: path(seg) + `L${seg.at(-1)[0]} ${y(0)}L${seg[0][0]} ${y(0)}Z` }) : null;
      }),
      usual?.length ? s("path", { class: "line usual", d: path(usual.map(([f, v]) => [x(f * dur), y(v)])) }) : null,
      other?.length ? s("path", { class: "line other", d: path(other.filter((p) => p[0] <= dur).map((p) => [x(p[0]), y(p[1])])) }) : null,
      s("path", { class: "line hold", d: path(P) }),
      leaks.map((l) => {
        const seg = main.filter((p) => p[0] >= l.from_s - dur / 200 && p[0] <= l.to_s + dur / 200).map((p) => [x(p[0]), y(p[1])]);
        const cx = x((l.from_s + l.to_s) / 2), cy = y(val(main, l.from_s));
        return [s("path", { class: "line leak", d: path(seg) }),
          s("text", { class: "mark", x: Math.min(Math.max(cx + 8, L + 4), W - R - 58), y: Math.max(cy - 6, T - 8) }, "−" + pct(l.lost))];
      }),
      replays.map((r) => s("text", { class: "mark soft", x: x(r.at_s), y: y(val(main, r.at_s)) - 10, "text-anchor": "middle" }, "rewatched")),
      cross, dot,
      s("rect", { x: L, y: T, width: iw, height: ih, fill: "transparent", class: onSeek ? "seek" : "",
        onpointermove: (e) => move(e, ((e.clientX - svg.getBoundingClientRect().left - L) / iw) * dur),
        onpointerleave: off, onclick: (e) => onSeek?.(((e.clientX - svg.getBoundingClientRect().left - L) / iw) * dur) }));
    let at = 0;
    function move(ev, t) {
      at = Math.max(0, Math.min(dur, t));
      const p = main.reduce((b, q) => (Math.abs(q[0] - at) < Math.abs(b[0] - at) ? q : b));
      for (const [k, v] of [["x1", x(p[0])], ["x2", x(p[0])], ["visibility", "visible"]]) cross.setAttribute(k, v);
      dot.setAttribute("cx", x(p[0])); dot.setAttribute("cy", y(p[1])); dot.setAttribute("visibility", "visible");
      const rows = [[pct(p[1]), "still watching", "hold"]];
      if (usual?.length) rows.push([pct(usual.reduce((b, q) => (Math.abs(q[0] * dur - at) < Math.abs(b[0] * dur - at) ? q : b))[1]), "your usual", "usual"]);
      if (other?.length && at <= other.at(-1)[0]) rows.push([pct(val(other, at)), otherName, "other"]);
      showTip(ev, clock(p[0]), rows);
    }
    function off() { hideTip(); cross.setAttribute("visibility", "hidden"); dot.setAttribute("visibility", "hidden"); }
    svg.addEventListener("keydown", (e) => {
      if (!["ArrowLeft", "ArrowRight", "Enter"].includes(e.key)) return;
      e.preventDefault();
      if (e.key === "Enter") return onSeek?.(at);
      const r = svg.getBoundingClientRect(), t = at + (e.key === "ArrowRight" ? 1 : -1) * Math.max(dur / 50, 0.5);
      move({ clientX: r.left + x(Math.max(0, Math.min(dur, t))), clientY: r.top + T + 30 }, t);
    });
    svg.addEventListener("blur", off);
    return svg;
  });
}

/** One measure over days. */
export function daily({ rows, name, height = 210 }) {
  return responsive((W) => {
    const H = height, L = 46, R = 12, T = 12, B = 28, iw = W - L - R, ih = H - T - B, yt = nice(Math.max(...rows.map((r) => r[1])));
    const x = (i) => L + (rows.length < 2 ? iw / 2 : (i / (rows.length - 1)) * iw), y = (v) => T + ih - (v / yt.at(-1)) * ih;
    const P = rows.map((r, i) => [x(i), y(r[1])]), every = Math.max(1, Math.ceil(rows.length / Math.floor(iw / 74)));
    const cross = s("line", { class: "cross", y1: T, y2: T + ih, visibility: "hidden" }), dot = s("circle", { class: "dot hold", r: 4.5, visibility: "hidden" });
    let at = rows.length - 1;
    const show = (ev, i) => { at = Math.max(0, Math.min(rows.length - 1, i)); const [a, b] = P[at];
      cross.setAttribute("x1", a); cross.setAttribute("x2", a); dot.setAttribute("cx", a); dot.setAttribute("cy", b);
      cross.setAttribute("visibility", "visible"); dot.setAttribute("visibility", "visible"); showTip(ev, rows[at][0], [[num(rows[at][1]), name, "hold"]]); };
    const off = () => { hideTip(); cross.setAttribute("visibility", "hidden"); dot.setAttribute("visibility", "hidden"); };
    const svg = s("svg", { width: W, height: H, viewBox: `0 0 ${W} ${H}`, role: "img", tabindex: "0", "aria-label": `${name} per day, ${rows.length} days` },
      yt.map((v) => [s("line", { class: v ? "grid" : "axis", x1: L, x2: W - R, y1: y(v), y2: y(v) }), s("text", { class: "tick", x: L - 8, y: y(v) + 4, "text-anchor": "end" }, yt.at(-1) >= 10000 ? (v ? (v / 1000) + "K" : "0") : num(v))]),
      rows.map((r, i) => (i % every === 0 ? s("text", { class: "tick", x: x(i), y: H - 8, "text-anchor": i === 0 ? "start" : x(i) > W - 40 ? "end" : "middle" }, r[0]) : null)),
      s("path", { class: "area hold", d: path(P) + `L${P.at(-1)[0]} ${y(0)}L${P[0][0]} ${y(0)}Z` }), s("path", { class: "line hold", d: path(P) }), cross, dot,
      s("rect", { x: L, y: T, width: iw, height: ih, fill: "transparent", onpointerleave: off,
        onpointermove: (e) => show(e, Math.round(((e.clientX - svg.getBoundingClientRect().left - L) / iw) * (rows.length - 1))) }));
    svg.addEventListener("keydown", (e) => { if (!["ArrowLeft", "ArrowRight"].includes(e.key)) return; e.preventDefault();
      const i = Math.max(0, Math.min(rows.length - 1, at + (e.key === "ArrowRight" ? 1 : -1))), r = svg.getBoundingClientRect(); show({ clientX: r.left + P[i][0], clientY: r.top + P[i][1] }, i); });
    svg.addEventListener("blur", off);
    return svg;
  });
}

/** Ranked bars, as real text rows. */
export function bars(rows, fmt = num) {
  const max = Math.max(...rows.map((r) => r[1]), 1), total = rows.reduce((a, r) => a + r[1], 0) || 1;
  return h("ul", { class: "bars" }, rows.map(([l, v]) => h("li", { tabindex: "0", onpointermove: (e) => showTip(e, l, [[fmt(v), pct(v / total) + " of the total", "hold"]]), onpointerleave: hideTip },
    h("span", { class: "bl" }, l), h("span", { class: "bt" }, h("i", { style: { width: Math.max(1.5, (v / max) * 100) + "%" } })), h("b", null, fmt(v)))));
}

/** One audience split into where it left. Four parts, one whole. */
export function split(parts) {
  return h("div", { class: "split" },
    h("div", { class: "split-bar", role: "img", "aria-label": parts.map((p) => `${p.name}: ${pct(p.v)}`).join(", ") },
      parts.filter((p) => p.v > 0.004).map((p) => h("i", { class: p.cls, style: { "flex-grow": p.v }, onpointermove: (e) => showTip(e, p.name, [[pct(p.v), "of viewers", p.cls]]), onpointerleave: hideTip },
        p.v >= 0.09 ? pct(p.v) : null))),
    h("ul", { class: "legend" }, parts.map((p) => h("li", null, h("i", { class: "sw " + p.cls }), p.name, p.v < 0.09 ? h("b", null, pct(p.v)) : null))));
}

/** Each row is a video from first to last second. Brighter means more people left there. */
export function leakMap(rows) {
  const top = Math.max(0.05, ...rows.flatMap((r) => r.lost.slice(0)).sort((a, b) => b - a).slice(2, 3));
  const level = (v) => Math.min(6, Math.ceil((v / top) * 6 - 0.35));
  return h("div", { class: "leakmap" }, rows.map((r) => h("a", { class: "lm-row", href: "#/video/" + r.id },
    h("span", { class: "lm-t" }, r.title),
    h("span", { class: "lm-c" }, r.lost.map((v, i) => h("i", { class: "q" + Math.max(0, level(v)), onpointerleave: hideTip,
      onpointermove: (e) => showTip(e, `${clock((i / 24) * r.duration_s)} to ${clock(((i + 1) / 24) * r.duration_s)}`, [[pct(v, v < 0.1 ? 1 : 0), "of viewers quit", "leak"]]) }))))),
    h("div", { class: "lm-row lm-axis" }, h("span", { class: "lm-t" }), h("span", null, h("em", null, "Start"), h("em", null, "Halfway"), h("em", null, "End"))),
    h("div", { class: "ramp" }, "Few quit", [0, 1, 2, 3, 4, 5, 6].map((q) => h("i", { class: "q" + q })), "Many quit"));
}

export function spark(c) {
  const max = Math.max(1, ...c), P = c.map((v, i) => [2 + (i / (c.length - 1)) * 92, 30 - (v / max) * 27]);
  return s("svg", { class: "spark", viewBox: "0 0 96 32", "aria-hidden": "true" }, s("path", { class: "area hold", d: path(P) + "L94 31L2 31Z" }), s("path", { class: "line hold", d: path(P) }));
}

/** Instagram gives two facts, not a curve. Show the two facts. */
export function holdStrip({ skip, avg, dur, usualSkip, usualPct }) {
  const row = (label, v, note, cls, mark) => h("div", { class: "hs-row" }, h("div", { class: "hs-l" }, h("b", null, pct(v)), h("span", null, label)),
    h("div", { class: "hs-track" }, h("i", { class: cls, style: { width: Math.min(100, v * 100) + "%" } }), mark ? h("em", { style: { left: Math.min(100, mark * 100) + "%" }, title: "Your usual" }) : null), h("p", null, note));
  return h("div", { class: "holdstrip" },
    skip !== undefined && skip !== null ? row("skipped in the first 3 seconds", skip, usualSkip ? `Your usual is ${pct(usualSkip)}.` : "This is Instagram's own skip rate.", "leak", usualSkip) : null,
    avg && dur ? row("of it watched on average", avg / dur, `${avg.toFixed(1)} of ${Math.round(dur)} seconds.` + (usualPct ? ` Your usual is ${pct(usualPct)}.` : ""), "hold", usualPct) : null);
}
