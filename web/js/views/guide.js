import { h, api, icon } from "../util.js";

const ext = (href, ...kids) => h("a", { href, target: "_blank", rel: "noopener noreferrer" }, ...kids, icon("out"));

/** Bold, code, italics, links and pictures. Everything else goes in as plain text. */
function words(text) {
  const out = []; let last = 0;
  for (const m of text.matchAll(/!\[([^\]]*)\]\(pictures\/([\w-]+\.svg)\)|\*\*(.+?)\*\*|`([^`]+)`|\[([^\]]+)\]\((https:\/\/[^)\s]+)\)|\*([^*]+)\*/g)) {
    out.push(text.slice(last, m.index)); last = m.index + m[0].length;
    out.push(m[2] ? h("img", { src: "/pictures/" + m[2], alt: m[1], loading: "lazy" }) : m[3] ? h("b", null, words(m[3])) : m[4] ? h("code", null, m[4]) : m[5] ? ext(m[6], m[5]) : h("em", null, m[7]));
  }
  out.push(text.slice(last)); return out;
}
/** Just the pieces our own guides use: headings, paragraphs, numbered steps, bullets, and anything indented under them. */
export function blocks(lines) {
  const out = [];
  for (let i = 0; i < lines.length;) {
    const l = lines[i], li = /^(\d+\.|-) (.*)/.exec(l);
    if (!l.trim()) { i++; continue; }
    if (/^#+ /.test(l)) { const n = l.indexOf(" "); out.push(h("h" + n, null, words(l.slice(n + 1)))); i++; continue; }
    if (li) {
      const num = li[1] !== "-", list = h(num ? "ol" : "ul"), pad = num ? "   " : "  ";
      while (i < lines.length) {
        const m = /^(\d+\.|-) (.*)/.exec(lines[i]); if (!m || (m[1] !== "-") !== num) break;
        const own = []; i++;
        while (i < lines.length && (lines[i].startsWith(pad) || (!lines[i].trim() && lines[i + 1]?.startsWith(pad)))) own.push(lines[i++].slice(pad.length));
        while (i < lines.length && !lines[i].trim() && /^(\d+\.|-) /.test(lines[i + 1] || "")) i++;
        list.append(h("li", null, h("p", null, words(m[2])), blocks(own)));
      }
      out.push(list); continue;
    }
    const pic = l.startsWith("!["), see = /^\*You should see\*/.test(l);
    out.push(pic ? h("figure", null, words(l)) : h("p", { class: see ? "see" : null }, words(l))); i++;
  }
  return out;
}

const NAMES = { instagram: "Instagram", youtube: "YouTube", phone: "Your phone" };
export default async function guide(name) {
  const g = await api("/api/guide/" + encodeURIComponent(name)), all = g.text.replace(/\r/g, "").split("\n"), top = all.shift().replace(/^# /, "");
  const parts = [[]]; for (const l of all) { if (l.startsWith("## ")) parts.push([l]); else parts.at(-1).push(l); }
  const secs = parts.slice(1).map((p) => h("section", { class: /if you see this/i.test(p[0]) ? "trouble-s" : null, "data-in": "" }, blocks(p)));
  const jump = (i) => secs[i].scrollIntoView({ behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
  return h("article", { class: "guide" },
    h("a", { class: "back", href: "#/connect" }, icon("back"), "Connections"),
    h("header", { class: "page-head", "data-in": "" }, h("h1", null, top)),
    h("div", { class: "g-body" },
      h("nav", { class: "g-toc", "aria-label": "On this page", "data-in": "" }, h("ol", null, secs.map((s, i) => h("li", null, h("button", { class: "link", onclick: () => jump(i) }, s.querySelector("h2").textContent)))),
        h("p", { class: "quiet" }, "The same page is ", ext(g.link, "on GitHub"), "."), h("p", { class: "quiet" }, "Other guides: ", Object.keys(NAMES).filter((k) => k !== name).map((k, i) => [i ? ", " : "", h("a", { href: "#/guide/" + k }, NAMES[k])]), ".")),
      h("div", { class: "g-text" }, h("div", { class: "g-lead", "data-in": "" }, blocks(parts[0])), secs)));
}
