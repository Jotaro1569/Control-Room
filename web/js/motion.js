// How things move here. Everything rests in its finished state, so if an animation can't run nothing is ever hidden.
// The easing curves and the "visible at rest" idea come from the MotionSites notes (MIT, see licenses/).
const still = matchMedia("(prefers-reduced-motion: reduce)");
export const calm = () => still.matches || document.hidden;
export const OUT = "cubic-bezier(.22,1,.36,1)", BOTH = "cubic-bezier(.65,0,.35,1)", AWAY = "cubic-bezier(.5,0,.75,0)";
export const mood = { quiet: false, pace: 1 };      // quiet: a background refresh, so nothing re-enters

/** Animate and resolve when done. Never throws, never leaves a style behind. */
export function move(el, frames, ms = 500, o = {}) {
  if (!el || calm() || !el.animate) return Promise.resolve();
  return el.animate(frames, { duration: ms, easing: OUT, fill: "backwards", ...o }).finished.catch(() => 0);
}
/** Fade something out the way it came in, then hand it back. */
export const leave = (el, frames, ms = 180, o) => move(el, frames || { opacity: 0, transform: "translateY(6px)" }, ms, { easing: AWAY, fill: "forwards", ...o });

/** Run once, when the element first scrolls into view. */
const waiting = new WeakMap(), io = new IntersectionObserver((es) => { for (const e of es) if (e.isIntersecting) { io.unobserve(e.target); waiting.get(e.target)?.(); waiting.delete(e.target); } }, { rootMargin: "0px 0px -4% 0px" });
export const seen = (el, fn) => { if (calm()) return; waiting.set(el, fn); io.observe(el); };

/** Bring a new screen in: what you can see arrives in reading order, the rest when you reach it. */
export function enter(root) {
  if (calm() || mood.quiet) return;
  let i = 0;
  for (const el of root.querySelectorAll("[data-in]")) {
    const go = (d) => move(el, el.dataset.in === "fade" ? { opacity: [0, 1] } : { opacity: [0, 1], transform: ["translateY(22px)", "none"] }, 760 * mood.pace, { delay: d });
    const r = el.getBoundingClientRect();
    if (r.top < innerHeight) go(Math.min(i++, 7) * 60 * mood.pace); else seen(el, () => go(0));
  }
}

/** Numbers settle: from zero on a new screen, from the old value when only the value changed. */
const was = new Map();
export function settle(el, key, to, fmt) {
  const from = was.get(key); was.set(key, to); el.textContent = fmt(to);
  if (typeof to !== "number" || calm() || (mood.quiet && (from === undefined || from === to))) return el;
  const a = mood.quiet || el.dataset.tween ? from ?? 0 : 0, ms = 900 * mood.pace;
  if (a === to) return el;
  el.setAttribute("aria-label", fmt(to));
  const run = () => { let t0 = 0; const step = (t) => { t0 ||= t; const k = Math.min(1, (t - t0) / ms), e = k === 1 ? 1 : 1 - 2 ** (-10 * k); el.textContent = fmt(k === 1 ? to : a + (to - a) * e); if (k < 1 && el.isConnected) requestAnimationFrame(step); else el.textContent = fmt(to); }; requestAnimationFrame(step); };
  seen(el, run); return el;
}

/** Where the last press was, so panels and dialogs can open from it. */
export const press = { x: innerWidth / 2, y: innerHeight / 2 };
addEventListener("pointerdown", (e) => { press.x = e.clientX; press.y = e.clientY; }, true);
addEventListener("keydown", (e) => { if (e.key !== "Enter" && e.key !== " ") return; const r = document.activeElement?.getBoundingClientRect(); if (r?.width) { press.x = r.left + r.width / 2; press.y = r.top + r.height / 2; } }, true);

/** Open a dialog out of the button that was pressed, and close it back into it. */
export function openDialog(d) {
  const from = { ...press }; document.body.append(d); d.showModal();
  const r = d.getBoundingClientRect(), dx = (from.x - r.left - r.width / 2) * 0.16, dy = (from.y - r.top - r.height / 2) * 0.16;
  const far = `translate(${dx}px,${dy}px) scale(.94)`;
  move(d, { opacity: [0, 1], transform: [far, "none"] }, 480); move(d, { opacity: [0, 1] }, 320, { pseudoElement: "::backdrop" });
  let going = false;
  d.shut = async (value) => {
    if (going) return; going = true; d.style.pointerEvents = "none";
    leave(d, { opacity: 0 }, 210, { pseudoElement: "::backdrop" }); await leave(d, { opacity: 0, transform: far }, 210); d.close(value);
  };
  d.addEventListener("cancel", (e) => { e.preventDefault(); d.shut(); });
  d.addEventListener("click", (e) => e.target === d && d.shut());
  d.addEventListener("close", () => d.remove());
}
/** Open and close a row's height, so what's below slides instead of jumping. */
export async function unfold(el, open = true) {
  const hgt = el.offsetHeight, a = { height: "0px", opacity: 0, paddingBlock: "0px", overflow: "clip" }, b = { height: hgt + "px", opacity: 1, overflow: "clip" };
  return open ? move(el, [a, b], 300) : leave(el, [b, a], 200, { easing: BOTH });
}
