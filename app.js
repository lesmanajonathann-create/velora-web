/* Shared: cart storage, toast, nav, bookmarks, add-to-cart. */
const VK = "velora_cart", BK = "velora_bm";
const load = (k) => { try { return JSON.parse(localStorage.getItem(k)) || []; } catch (e) { return []; } };
const save = (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) {} };
function toast(msg) { const t = document.getElementById("toast"); if (!t) return; t.textContent = msg; t.hidden = false; clearTimeout(t._h); t._h = setTimeout(() => (t.hidden = true), 2200); }
function cartCount() { return load(VK).reduce((a, i) => a + i.qty, 0); }
function updateBadge() { const b = document.getElementById("cart-badge"); if (!b) return; const n = cartCount(); b.textContent = n; b.hidden = n === 0; }
function addToCart(id, qty) {
  const c = load(VK), it = c.find((i) => i.id === id);
  if (it) it.qty = Math.min(20, it.qty + qty); else c.push({ id, qty });
  save(VK, c); updateBadge(); toast("Ditambahkan ke keranjang");
}
document.addEventListener("click", (e) => {
  const add = e.target.closest("[data-add]");
  if (add && !add.disabled) { const q = document.getElementById("qty"); addToCart(+add.dataset.add, q ? +q.value : 1); }
  const bm = e.target.closest("[data-bm]");
  if (bm) { let l = load(BK); const id = +bm.dataset.bm; l = l.includes(id) ? l.filter((x) => x !== id) : [...l, id]; save(BK, l); bm.classList.toggle("on"); toast("Daftar simpan diperbarui"); }
  const q = e.target.closest("[data-q]");
  if (q) { const i = document.getElementById("qty"); i.value = Math.max(1, Math.min(20, +i.value + +q.dataset.q)); }
});
document.addEventListener("DOMContentLoaded", () => {
  updateBadge();
  const mb = document.getElementById("menu-btn"), mm = document.getElementById("mob-menu");
  if (mb) mb.addEventListener("click", () => { mm.hidden = !mm.hidden; mb.setAttribute("aria-expanded", String(!mm.hidden)); });
  const bms = load(BK); document.querySelectorAll("[data-bm]").forEach((b) => { if (bms.includes(+b.dataset.bm)) b.classList.add("on"); });
  if (window.lucide) lucide.createIcons();
});
window.addEventListener("load", () => window.lucide && lucide.createIcons());
