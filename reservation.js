/* Three-step reservation form; data persists because all steps live in one form. */
(function () {
  const f = document.getElementById("rsv-form"), steps = [...f.querySelectorAll(".step")];
  const prev = document.getElementById("prev"), next = document.getElementById("next"), sub = document.getElementById("submit");
  const dots = [...document.querySelectorAll("#progress li")]; let cur = 0;
  function show(n) {
    cur = n; steps.forEach((s, i) => (s.hidden = i !== n));
    dots.forEach((d, i) => { d.classList.toggle("on", i === n); d.classList.toggle("done", i < n); });
    prev.hidden = n === 0; next.hidden = n === 2; sub.hidden = n !== 2; if (n === 2) summary(); window.scrollTo(0, 0);
  }
  function valid() { for (const el of steps[cur].querySelectorAll("[required]")) { if (!el.checkValidity()) { el.reportValidity(); return false; } } return true; }
  function summary() {
    const g = (n) => f.elements[n].value, box = document.getElementById("summary"), bq = window.VOLMAP[g("volume")] || 0;
    box.innerHTML = "";
    [["Pemesan", g("name")], ["Acara", g("event_type") + " · " + g("event_date")], ["Volume", g("volume") + " (≈" + bq + " buket)"],
     ["Pengiriman", g("method") + " · " + g("area") + " · " + g("deliver_date") + " " + g("deliver_window")],
     ["Substitusi", g("substitution")], ["Estimasi harga", "Rp" + (bq * window.AVG).toLocaleString("id-ID") + " (estimasi, bukan stok pasti)"]]
      .forEach(([k, v]) => { const p = document.createElement("p"); const b = document.createElement("b"); b.textContent = k + ": "; p.append(b, document.createTextNode(v)); box.append(p); });
  }
  next.onclick = () => valid() && show(cur + 1); prev.onclick = () => show(cur - 1);
  f.addEventListener("submit", (e) => { if (!valid()) e.preventDefault(); else { sub.disabled = true; sub.textContent = "Mengirim..."; } });
  if (document.querySelector(".flash.err")) show(0);
})();
