import { h, s, showTip, hideTip, pct, num, clock } from "./util.js";
import { move, seen, mood, calm, OUT, BOTH } from "./motion.js";

function nice(max, n = 3) {
  if (!(max > 0)) return [0, 1];
  const raw = max / n, p = 10 ** Math.floor(Math.log10(raw)), step = [1, 2, 2.5, 5, 10].map((k) => k * p).find((k) => k >= raw);
  const out = [];
  for (let v = 0; v < max + step * 0.999; v += step) out.push(+v.toPrecision(12));
  return out;
}
/** Draw at the real pixel width, so text never scales and lines stay crisp. `first` is true only when it should arrive. */
export function responsive(draw, cls = "") {
  const box = h("div", { class: "chart " + cls });
  let last = 0, first = true, quiet = null;
  new ResizeObserver(([e]) => {
    const w = Math.floor(e.contentRect.width); quiet ??= mood.quiet;
    if (w > 120 && w !== last) { last = w; box.replaceChildren(draw(w, first && !quiet && !calm())); first = false; }
  }).observe(box);
  return box;
}
const path = (pts) => pts.map((p, i) => (i ? "L" : "M") + p[0].toFixed(1) + " " + p[1].toFixed(1)).join("");
const lerp = (pts, t) => {
  if (!pts?.length) return null;
  if (t <= pts[0][0]) return pts[0][1];
  for (let i = 1; i < pts.length; i++) if (t <= pts[i][0]) { const [a, x] = pts[i - 1], [b, y] = pts[i]; return x + (y - x) * (b > a ? (t - a) / (b - a) : 0); }
  return pts.at(-1)[1];
};

/** The wall. Every strip starts as a full audience and falls to who is still there; the hot part is who just left.
 *  `pts` is [[second, share]]. `marks` are losses: {from_s, to_s, lost, name, fade}. */
export function wall({ pts, dur, usual, other, otherName, marks = [], replays = [], onSeek, tall = 380, label, rest }) {
  const rT = h("span", { class: "rd-t" }), rN = h("b", { class: "fig" }), rX = h("span", { class: "rd-x" });
  const idle = () => { rT.textContent = rest || "Still watching at the end"; rN.textContent = rest ? "" : pct(pts.at(-1)[1]); rX.replaceChildren(); };
  idle();
  let focus = () => 0;
  const chart = responsive((W, first) => {
    const phone = W < 520, H = phone ? Math.min(tall, 260) : tall, R = 40, T = 24, B = 30, iw = W - R, ih = H - T - B, gap = phone ? 6 : W < 800 ? 7 : 9, n = Math.floor(iw / gap), pitch = iw / n, bw = Math.max(3, pitch - (phone ? 2 : 3));
    const top = Math.max(1, ...pts.map((p) => p[1]), ...(other || []).map((p) => p[1])), ymax = top > 1.02 ? Math.ceil(top * 10) / 10 : 1;
    const y = (v) => T + ih - (Math.min(v, ymax) / ymax) * ih, x = (t) => (t / dur) * iw, tm = (i) => ((i + 0.5) / n) * dur;
    const step = [1, 2, 5, 10, 15, 30, 60, 120, 300, 600].find((k) => (dur / k) * 52 <= iw) || 900, xt = [];
    for (let t = 0; t <= dur + 0.01; t += step) xt.push(t);
    const at0 = marks.map((m) => [lerp(pts, m.from_s), lerp(pts, m.to_s)]), lit = [], hot = [];
    const slats = Array.from({ length: n }, (_, i) => {
      const t = tm(i), v = lerp(pts, t), X = i * pitch, u = usual?.length ? lerp(usual, t / dur) : null, g = s("g", { class: "sl" });
      g.append(s("rect", { class: "sl-0", x: X, y: y(1), width: bw, height: y(0) - y(1) }));
      const l = s("rect", { class: "sl-1", x: X, y: y(v), width: bw, height: Math.max(1, y(0) - y(v)) }); lit.push([l, v]); g.append(l);
      marks.forEach((m, k) => {
        if (t < m.from_s - dur / n) return;
        const hi = at0[k][0], lo = t <= m.to_s ? Math.min(hi, v) : at0[k][1], past = Math.max(0, t - m.to_s) / dur, o = past ? Math.max(m.fade ?? 0, 0.62 - past * 2.6) : 1;
        if (hi - lo < 0.004 || o <= 0) return;
        const r = s("rect", { class: "sl-2", x: X, y: y(hi), width: bw, height: y(lo) - y(hi), "fill-opacity": o.toFixed(2) }); hot.push([r, i]); g.append(r);
      });
      if (u !== null) g.append(s("rect", { class: "sl-u " + (u < v ? "in" : ""), x: X - 0.5, y: y(u) - 1, width: bw + 1, height: 2 }));
      return g;
    });
    const line = other?.length ? path(Array.from({ length: n }, (_, i) => [x(tm(i)), y(lerp(other, tm(i)))]).filter((_, i) => tm(i) <= other.at(-1)[0] + dur / n)) : null;
    const svg = s("svg", { width: W, height: H, viewBox: `0 0 ${W} ${H}`, role: "img", tabindex: "0", "aria-label": label || `Share of viewers still watching, second by second. ${pct(lerp(pts, 3))} at 3 seconds, ${pct(pts.at(-1)[1])} at the end.` },
      slats, line ? [s("path", { class: "ln-case", d: line }), s("path", { class: "ln-other", d: line, pathLength: 1 })] : null,
      [1, 0.5, 0].map((v) => s("text", { class: "tick", x: W, y: y(v) + (v ? 9 : 0), "text-anchor": "end" }, pct(v))),
      xt.map((t) => s("text", { class: "tick", x: Math.min(x(t), iw), y: H - 8, "text-anchor": t === 0 ? "start" : x(t) > iw - 20 ? "end" : "middle" }, clock(t))),
      marks.map((m, k) => m.name === null ? null : s("text", { class: "mark", x: Math.min(x(m.from_s) + 2, iw - 60), y: Math.max(y(at0[k][0]) - 8, 13) }, "−" + pct(m.lost))),
      replays.map((r) => s("text", { class: "mark soft", x: x(r.at_s), y: y(lerp(pts, r.at_s)) - 8, "text-anchor": "middle" }, "rewatched")));
    const area = s("rect", { x: 0, y: 0, width: iw, height: H - B, fill: "transparent", class: onSeek ? "seek" : "" }); svg.append(area);

    if (first) seen(svg, () => {
      const ms = 820 * mood.pace, lag = 520 * mood.pace;
      lit.forEach(([r, v], i) => move(r, { transform: [`scaleY(${1 / Math.max(v, 0.01)})`, "none"] }, ms, { delay: (i / n) * lag, easing: BOTH }));
      hot.forEach(([r, i]) => move(r, { opacity: [0, 1] }, ms * 0.7, { delay: (i / n) * lag + ms * 0.45 }));
      svg.querySelectorAll(".sl-u,.mark,.ln-case").forEach((e) => move(e, { opacity: [0, 1] }, 500, { delay: lag + ms * 0.6 }));
    });
    const ln = svg.querySelector(".ln-other"); if (ln && !calm()) move(ln, { strokeDashoffset: [1, 0] }, 900, { easing: BOTH });

    let at = 0, on = null;
    const near = (i) => { slats.forEach((g, k) => { const d = Math.abs(k - i); g.setAttribute("class", "sl" + (d === 0 ? " at" : d < 4 ? " by" : "")); }); };
    function probe(t) {
      at = Math.max(0, Math.min(dur, t)); const i = Math.max(0, Math.min(n - 1, Math.floor((at / dur) * n))); svg.classList.add("probing");
      if (i !== on) { on = i; near(i); }
      rT.textContent = "Still watching at " + clock(at); rN.textContent = pct(lerp(pts, tm(i)));
      rX.replaceChildren(...[usual?.length ? h("span", null, "Your usual ", h("b", null, pct(lerp(usual, tm(i) / dur)))) : null, other?.length && tm(i) <= other.at(-1)[0] ? h("span", null, otherName + " ", h("b", null, pct(lerp(other, tm(i))))) : null].filter(Boolean));
    }
    const off = () => { svg.classList.remove("probing"); on = null; near(-9); idle(); };
    focus = (a, b) => { if (a === undefined) return off(); svg.classList.add("probing"); on = null; slats.forEach((g, k) => g.setAttribute("class", "sl" + (tm(k) >= a && tm(k) <= b ? " at" : ""))); };
    const t = (e) => ((e.clientX - svg.getBoundingClientRect().left) / iw) * dur;
    area.addEventListener("pointermove", (e) => probe(t(e))); area.addEventListener("pointerleave", off); area.addEventListener("click", (e) => onSeek?.(t(e)));
    svg.addEventListener("keydown", (e) => {
      if (!["ArrowLeft", "ArrowRight", "Enter"].includes(e.key)) return;
      e.preventDefault(); if (e.key === "Enter") return onSeek?.(at);
      probe(at + (e.key === "ArrowRight" ? 1 : -1) * Math.max(dur / n, 0.25));
    });
    svg.addEventListener("blur", off);
    return svg;
  }, "wall-c");
  const el = h("figure", { class: "wall" }, h("figcaption", { class: "readout", "aria-live": "off" }, rN, h("span", { class: "rd" }, rT, rX)), chart);
  el.focusOn = (a, b) => focus(a, b);
  return el;
}

/** Instagram has no curve. One hundred strips, one for each viewer in a hundred, and the ones who skipped drop out. */
export function hundred(skip) {
  const n = Math.round(skip * 100), box = h("div", { class: "hundred", role: "img", "aria-label": `Out of 100 people, ${n} skip in the first 3 seconds and ${100 - n} stay.` },
    Array.from({ length: 100 }, (_, i) => h("i", { class: i < n ? "gone" : "" })));
  if (!mood.quiet) seen(box, () => [...box.children].forEach((e, i) => move(e, i < n ? { transform: ["scaleY(4.5)", "none"], backgroundColor: ["var(--ink)", "var(--hot)"] } : { transform: ["scaleY(0)", "none"] }, 760 * mood.pace, { delay: (i < n ? 300 + i * 9 : i * 4) * mood.pace, easing: i < n ? BOTH : OUT })));
  return box;
}

/** One measure over days: a single line, its peak named. Changing the range bends the old line into the new one. */
export function daily({ rows, name, height = 250, from }) {
  const top = Math.max(...rows.map((r) => r[1])), yt = nice(top), shape = Array.from({ length: 57 }, (_, i) => lerp(rows.map((r, k) => [k / Math.max(1, rows.length - 1), r[1] / yt.at(-1)]), i / 56));
  const box = responsive((W, first) => {
    const H = height, L = 6, R = 44, T = 30, B = 30, iw = W - L - R, ih = H - T - B;
    const x = (i) => L + (rows.length < 2 ? iw / 2 : (i / (rows.length - 1)) * iw), y = (v) => T + ih - (v / yt.at(-1)) * ih;
    const P = rows.map((r, i) => [x(i), y(r[1])]), every = Math.max(1, Math.ceil(rows.length / Math.floor(iw / 84))), pk = rows.findIndex((r) => r[1] === top);
    const cross = s("line", { class: "cross", y1: T, y2: T + ih, visibility: "hidden" }), dot = s("circle", { class: "dot", r: 5, visibility: "hidden" });
    const l = s("path", { class: "ln", d: path(P), pathLength: 1 }), name0 = s("text", { class: "mark", x: P[pk][0], y: P[pk][1] - 12, "text-anchor": pk < rows.length * 0.12 ? "start" : pk > rows.length * 0.9 ? "end" : "middle" }, num(top)), end = s("circle", { class: "dot", cx: P[pk][0], cy: P[pk][1], r: 4 });
    let at = rows.length - 1;
    const show = (ev, i) => { at = Math.max(0, Math.min(rows.length - 1, i)); const [a, b] = P[at];
      cross.setAttribute("x1", a); cross.setAttribute("x2", a); dot.setAttribute("cx", a); dot.setAttribute("cy", b);
      cross.setAttribute("visibility", "visible"); dot.setAttribute("visibility", "visible"); showTip(ev, rows[at][0], [[num(rows[at][1]), name]]); };
    const off = () => { hideTip(); cross.setAttribute("visibility", "hidden"); dot.setAttribute("visibility", "hidden"); };
    const svg = s("svg", { width: W, height: H, viewBox: `0 0 ${W} ${H}`, role: "img", tabindex: "0", "aria-label": `${name} per day, ${rows.length} days. The most was ${num(top)} on ${rows[pk][0]}.` },
      yt.map((v) => [s("line", { class: v ? "grid" : "axis", x1: 0, x2: W, y1: y(v), y2: y(v) }), v ? s("text", { class: "tick", x: W, y: y(v) - 6, "text-anchor": "end" }, yt.at(-1) >= 10000 ? v / 1000 + "K" : num(v)) : null]),
      rows.map((r, i) => (i % every === 0 && x(i) < W - 60 ? s("text", { class: "tick", x: x(i), y: H - 8, "text-anchor": i === 0 ? "start" : "middle" }, r[0]) : null)),
      l, end, name0, cross, dot,
      s("rect", { x: L, y: T, width: iw, height: ih, fill: "transparent", onpointerleave: off,
        onpointermove: (e) => show(e, Math.round(((e.clientX - svg.getBoundingClientRect().left - L) / iw) * (rows.length - 1))) }));
    svg.addEventListener("keydown", (e) => { if (!["ArrowLeft", "ArrowRight"].includes(e.key)) return; e.preventDefault();
      const i = Math.max(0, Math.min(rows.length - 1, at + (e.key === "ArrowRight" ? 1 : -1))), r = svg.getBoundingClientRect(); show({ clientX: r.left + P[i][0], clientY: r.top + P[i][1] }, i); });
    svg.addEventListener("blur", off);
    if (first) seen(svg, () => {
      if (from) { const t0 = performance.now(), tick = (t) => { const k = Math.min(1, Math.max(0, t - t0) / 620), e = k < 0.5 ? 4 * k ** 3 : 1 - (-2 * k + 2) ** 3 / 2; l.setAttribute("d", k === 1 ? path(P) : path(shape.map((v, i) => [L + (i / 56) * iw, T + ih - (from[i] + (v - from[i]) * e) * ih]))); if (k < 1 && l.isConnected) requestAnimationFrame(tick); }; tick(t0); }
      else move(l, { strokeDashoffset: [1, 0] }, 1100 * mood.pace, { easing: BOTH });
      for (const e of [end, name0]) move(e, { opacity: [0, 1] }, 400, { delay: from ? 480 : 800 * mood.pace });
    });
    return svg;
  });
  box.shape = shape; return box;
}

/** Ranked list. The bar is the rule under each row. */
export function bars(rows, fmt = num) {
  const max = Math.max(...rows.map((r) => r[1]), 1), total = rows.reduce((a, r) => a + r[1], 0) || 1;
  const ul = h("ul", { class: "bars" }, rows.map(([l, v]) => h("li", { onpointermove: (e) => showTip(e, l, [[pct(v / total), "of the total"]]), onpointerleave: hideTip },
    h("span", null, l), h("b", null, fmt(v)), h("i", { style: { width: Math.max(0.6, (v / max) * 100) + "%" } }))));
  if (!mood.quiet) seen(ul, () => ul.querySelectorAll("i").forEach((e, i) => move(e, { transform: ["scaleX(0)", "none"] }, 800 * mood.pace, { delay: i * 50 })));
  return ul;
}

/** Each row is a video from first to last second. Hotter means more people left there. */
export function leakMap(rows) {
  const top = Math.max(0.05, ...rows.flatMap((r) => r.lost.slice(0)).sort((a, b) => b - a).slice(2, 3));
  const level = (v) => Math.min(6, Math.ceil((v / top) * 6 - 0.35));
  const el = h("div", { class: "leakmap" }, rows.map((r) => h("a", { class: "lm-row", href: "#/video/" + r.id },
    h("span", { class: "lm-t" }, r.title),
    h("span", { class: "lm-c" }, r.lost.map((v, i) => h("i", { class: "q" + Math.max(0, level(v)), onpointerleave: hideTip,
      onpointermove: (e) => showTip(e, `${clock((i / 24) * r.duration_s)} to ${clock(((i + 1) / 24) * r.duration_s)}`, [[pct(v, v < 0.1 ? 1 : 0), "of viewers quit"]]) }))))),
    h("div", { class: "lm-row lm-axis" }, h("span", { class: "ramp" }, "Few quit", [0, 1, 2, 3, 4, 5, 6].map((q) => h("i", { class: "q" + q })), "Many"), h("span", null, h("em", null, "Start"), h("em", null, "Halfway"), h("em", null, "End"))));
  if (!mood.quiet) seen(el, () => el.querySelectorAll(".lm-c").forEach((e, i) => move(e, { clipPath: ["inset(0 100% 0 0)", "inset(0 0 0 0)"] }, 900 * mood.pace, { delay: i * 45 * mood.pace, easing: BOTH })));
  return el;
}

/** The wall again, small enough for a table row. */
export function spark(c) {
  const n = 24, max = Math.max(1, ...c), v = Array.from({ length: n }, (_, i) => lerp(c.map((q, k) => [k / (c.length - 1), q]), i / (n - 1)) / max);
  return s("svg", { class: "spark", viewBox: "0 0 96 32", "aria-hidden": "true" }, v.map((q, i) => s("rect", { x: i * 4, y: 32 - q * 32, width: 2.5, height: q * 32 })));
}

/** Instagram gives two facts, not a curve. Show the two facts. */
export function holdStrip({ skip, avg, dur, usualSkip, usualPct }) {
  const row = (label, v, note, cls, mark) => h("div", { class: "hs-row " + cls }, h("b", { class: "fig" }, pct(v)), h("div", null, h("p", { class: "hs-l" }, label),
    h("div", { class: "hs-track" }, h("i", { style: { width: Math.min(100, v * 100) + "%" } }), mark ? h("em", { style: { left: Math.min(100, mark * 100) + "%" } }) : null), h("p", { class: "quiet" }, note)));
  const el = h("div", { class: "holdstrip" },
    skip !== undefined && skip !== null ? row("skipped in the first 3 seconds", skip, usualSkip ? `Your usual is ${pct(usualSkip)}.` : "This is Instagram's own skip rate.", "leak", usualSkip) : null,
    avg && dur ? row("of it watched on average", avg / dur, `${avg.toFixed(1)} of ${Math.round(dur)} seconds.` + (usualPct ? ` Your usual is ${pct(usualPct)}.` : ""), "hold", usualPct) : null);
  if (!mood.quiet) seen(el, () => el.querySelectorAll(".hs-track i").forEach((e, i) => move(e, { transform: ["scaleX(0)", "none"] }, 900 * mood.pace, { delay: i * 120 })));
  return el;
}
