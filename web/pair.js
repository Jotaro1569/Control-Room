// Runs on a phone that isn't paired yet. It knows nothing about the app: it only sends the code.
const $ = (id) => document.getElementById(id), form = $("f"), code = $("code"), btn = form.querySelector("button");
async function pair(value) {
  btn.disabled = true; $("err").textContent = "";
  try {
    const r = await fetch("/pair", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ code: value }) });
    const d = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(d.error?.message || "That didn't work. Try again.");
    $("say").textContent = "Paired. Opening Control Room…"; form.hidden = true; location.replace("/");
  } catch (e) {
    $("err").textContent = e instanceof TypeError ? "Can't reach your PC. Check that both are on the same Wi-Fi and that the PC is awake." : e.message;
    btn.disabled = false; code.value = ""; form.hidden = false; code.focus();
  }
}
form.addEventListener("submit", (e) => { e.preventDefault(); const v = code.value.replace(/\D/g, ""); if (v.length === 6) pair(v); else $("err").textContent = "It's six numbers."; });
code.addEventListener("input", () => { const v = code.value.replace(/\D/g, "").slice(0, 6); code.value = v.length > 3 ? v.slice(0, 3) + " " + v.slice(3) : v; if (v.length === 6) pair(v); });
const scanned = location.hash.slice(1);
if (scanned) { history.replaceState(null, "", "/"); $("say").textContent = "Pairing…"; form.hidden = true; pair(scanned); }
