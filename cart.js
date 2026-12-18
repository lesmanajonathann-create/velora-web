/* Cart page: render from localStorage, checkout via server-validated API. */
const fmt = (n) => "Rp" + Math.round(n).toLocaleString("id-ID");
function render() {
  const cart = load(VK).filter((i) => window.PRODS.find((p) => p.id === i.id));
  document.getElementById("cart-empty").hidden = cart.length > 0;
  document.getElementById("cart-box").hidden = cart.length === 0;
  const box = document.getElementById("cart-items"); box.innerHTML = ""; let sub = 0;
  cart.forEach((i) => {
    const p = window.PRODS.find((x) => x.id === i.id); sub += p.price * i.qty;
    const d = document.createElement("div"); d.className = "citem";
    const im = document.createElement("img"); im.src = p.img; im.alt = p.name;
    const m = document.createElement("div");
    const n = document.createElement("b"); n.textContent = p.name;
    const pr = document.createElement("div"); pr.className = "muted small"; pr.textContent = fmt(p.price) + " · " + p.status;
    const qc = document.createElement("div"); qc.className = "qty";
    [["−", -1], [String(i.qty), 0], ["+", 1]].forEach(([t, dl]) => {
      if (dl === 0) { const s = document.createElement("input"); s.value = t; s.readOnly = true; s.setAttribute("aria-label", "Jumlah"); qc.append(s); return; }
      const b = document.createElement("button"); b.type = "button"; b.textContent = t; b.setAttribute("aria-label", dl < 0 ? "Kurangi" : "Tambah");
      b.onclick = () => { i.qty = Math.max(1, Math.min(20, i.qty + dl)); save(VK, cart); updateBadge(); render(); }; qc.append(b);
    });
    m.append(n, pr, qc);
    const rm = document.createElement("button"); rm.className = "btn sm"; rm.textContent = "Hapus"; rm.setAttribute("aria-label", "Hapus " + p.name);
    rm.onclick = () => { if (confirm("Hapus " + p.name + " dari keranjang?")) { save(VK, cart.filter((x) => x !== i)); updateBadge(); render(); } };
    d.append(im, m, rm); box.append(d);
  });
  document.getElementById("t-sub").textContent = fmt(sub);
  document.getElementById("t-fee").textContent = fmt(sub ? window.FEE : 0);
  document.getElementById("t-tot").textContent = fmt(sub ? sub + window.FEE : 0);
}
document.getElementById("checkout").addEventListener("click", async (e) => {
  const btn = e.currentTarget, err = document.getElementById("cart-err"); err.textContent = "";
  btn.disabled = true; btn.textContent = "Memproses...";
  try {
    const r = await fetch("/api/checkout", { method: "POST", headers: { "Content-Type": "application/json", "X-CSRF": document.querySelector('meta[name=csrf]').content }, body: JSON.stringify({ items: load(VK) }) });
    const d = await r.json();
    if (!r.ok) throw new Error(d.error || "Gagal checkout.");
    save(VK, []); updateBadge(); location.href = d.redirect;
  } catch (x) { err.textContent = x.message; btn.disabled = false; btn.textContent = "Selesaikan Simulasi Checkout"; }
});
render();
