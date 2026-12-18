"""Smoke tests. Run: python -m unittest discover -s tests -v  (uses a temporary database)."""
import os, sys, tempfile, unittest
_tmp = tempfile.mkdtemp()
os.environ["VELORA_DB"] = os.path.join(_tmp, "t.db")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import database as D
from app import app

app.config["TESTING"] = True
RSV = dict(name="Budi", event_type="Pernikahan", event_date="2026-12-30", volume="11-30 buket", preference="lily",
           budget="Rp500.000 - Rp1.500.000", area="Jakarta Selatan", deliver_date="2026-12-31",
           deliver_window="08:00 - 12:00", method="Pengiriman", substitution="Tanyakan dulu", notes="", agree="on")

class T(unittest.TestCase):
    def setUp(self):
        D.reset_demo()
        self.c = app.test_client()
        self.c.get("/")
        with self.c.session_transaction() as s: self.tok = s["csrf"]
    def post(self, url, data=None, **kw):
        data = dict(data or {}); data["csrf"] = self.tok
        return self.c.post(url, data=data, **kw)
    def operator(self): self.c.get("/demo")
    def approve_batch(self):
        self.operator()
        b = D.q("SELECT id FROM supply_batches WHERE batch_code='SB-DEMO-001'", one=True)["id"]
        return self.post(f"/dashboard/qc/{b}", dict(visual=90, petal=85, stem=80, hydration=85, clean=90, approve="1", reason=""))

    def test_pages_load(self):
        for u in ["/", "/marketplace", "/reservasi", "/keranjang", "/jual", "/pesanan", "/impact", "/tentang",
                  "/produk/buket-hydrangea", "/placeholder/x.svg", "/api/health"]:
            self.assertEqual(self.c.get(u).status_code, 200, u)
        self.assertEqual(self.c.get("/produk/tidak-ada").status_code, 404)
    def test_filter_search_sort(self):
        h = self.c.get("/marketplace?cat=Buket").get_data(as_text=True)
        self.assertIn("Buket Hydrangea", h); self.assertNotIn("Chrysanthemum Bundle", h)
        self.assertIn("Dried Floral", self.c.get("/marketplace?cat=Atelier").get_data(as_text=True))
        self.assertIn("Tidak ada produk", self.c.get("/marketplace?q=zzzz").get_data(as_text=True))
        h = self.c.get("/marketplace?sort=termurah").get_data(as_text=True)
        self.assertLess(h.index("Rp75.000"), h.index("Rp185.000"))
    def test_csrf_required(self):
        self.assertEqual(self.c.post("/reservasi", data=RSV).status_code, 400)
    def test_reservation(self):
        r = self.post("/reservasi", RSV); self.assertEqual(r.status_code, 302)
        row = D.q("SELECT * FROM reservations", one=True)
        self.assertEqual((row["status"], row["availability"], row["est_value"]), ("Reservation Received", "Menunggu QC", 20 * 150000))
        self.assertIn(row["code"], self.c.get("/pesanan").get_data(as_text=True))
        bad = dict(RSV, name=""); self.assertEqual(self.post("/reservasi", bad).status_code, 400)
    def test_cart_checkout_server_prices(self):
        r = self.c.post("/api/checkout", json={"items": [{"id": 1, "qty": 2, "price": 1}, {"id": 4, "qty": 1}]}, headers={"X-CSRF": self.tok})
        d = r.get_json(); self.assertEqual(r.status_code, 200)
        self.assertEqual((d["subtotal"], d["total"]), (2 * 185000 + 75000, 2 * 185000 + 75000 + 20000))
        t = D.q("SELECT * FROM transactions", one=True)
        self.assertEqual((t["owner_payout"], t["commission"], t["status"]), (445000 * 65 // 100, 445000 - 445000 * 65 // 100, "Pending"))
        hab = D.q("SELECT id FROM products WHERE status='Habis'", one=True)["id"]
        self.assertEqual(self.c.post("/api/checkout", json={"items": [{"id": hab, "qty": 1}]}, headers={"X-CSRF": self.tok}).status_code, 400)
        self.assertEqual(self.c.post("/api/checkout", json={"items": []}, headers={"X-CSRF": self.tok}).status_code, 400)
    def test_supplier(self):
        data = dict(partner="Florist Uji", kind="Florist", event_type="Pernikahan", event_date="2026-12-25", location="Jakarta",
                    teardown="22:00", flowers="Mawar", volume="100", condition="Segar", window="22:00-23:00", consent="on", share="on")
        self.assertEqual(self.post("/jual", data).status_code, 302)
        b = D.q("SELECT * FROM supply_batches WHERE batch_code LIKE 'VLR-SB-%'", one=True)
        self.assertEqual(b["status"], "Menunggu Verifikasi")
        self.assertEqual(self.post("/jual", dict(data, consent="")).status_code, 400)
    def test_qc_rules(self):
        self.assertEqual(D.qc_score([80, 80, 80, 80, 80]), 80.0); self.assertEqual(D.qc_grade(80), "A")
        self.assertEqual(D.qc_grade(79.9), "B"); self.assertEqual(D.qc_grade(60), "B"); self.assertEqual(D.qc_grade(59.9), "C")
        self.assertEqual(D.qc_grade(99, rejected=True), "Rejected")  # critical override beats high score
        self.operator()
        b = D.q("SELECT id FROM supply_batches WHERE batch_code='SB-DEMO-002'", one=True)["id"]
        self.post(f"/dashboard/qc/{b}", dict(visual=70, petal=70, stem=70, hydration=70, clean=70, approve="1"))
        self.assertEqual(D.q("SELECT COUNT(*) c FROM qc_results", one=True)["c"], 0)  # Grade B cannot be approved
        self.post(f"/dashboard/qc/{b}", dict(visual=100, petal=100, stem=100, hydration=100, clean=100, rejected="on", reason="Jamur", approve="1"))
        self.assertEqual(D.q("SELECT COUNT(*) c FROM qc_results", one=True)["c"], 0)
        self.post(f"/dashboard/qc/{b}", dict(visual=100, petal=100, stem=100, hydration=100, clean=100, rejected="on", reason="Jamur", approve="0"))
        self.assertEqual(D.q("SELECT grade FROM qc_results", one=True)["grade"], "Rejected")
    def test_operator_required(self):
        self.assertEqual(self.post("/dashboard/reset").status_code, 403)
    def test_finance_numbers(self):
        f = D.finance()
        self.assertEqual((f["owner"], f["revenue"], f["var"], f["contrib"], f["bep"], f["margin"]), (2340000, 1260000, 940000, 320000, 25, 25.4))
        self.assertEqual([D.sensitivity(y) for y in (50, 60, 70)], [64, 25, 16])
    def test_full_flow_and_impact(self):
        self.post("/reservasi", RSV)
        self.c.post("/api/checkout", json={"items": [{"id": 1, "qty": 3}]}, headers={"X-CSRF": self.tok})
        self.operator()
        oid = D.q("SELECT id FROM orders", one=True)["id"]; rid = D.q("SELECT id FROM reservations", one=True)["id"]
        ok, msg = D.set_status("order", oid, "Confirmed"); self.assertFalse(ok)  # quality gate
        self.approve_batch(); self.assertEqual(D.q("SELECT status FROM supply_batches WHERE batch_code='SB-DEMO-001'", one=True)["status"], "Inventory Approved")
        self.assertTrue(D.set_status("order", oid, "Confirmed")[0]); self.assertTrue(D.set_status("order", oid, "Completed")[0])
        self.assertTrue(D.set_status("reservation", rid, "Completed")[0])
        t = D.q("SELECT * FROM transactions WHERE ref_type='order'", one=True); self.assertEqual(t["status"], "Completed")
        m = D.impact(); self.assertEqual((m["redistributions"], m["bouquets"]), (2, 3 + 20))
        self.assertEqual(D.metrics()["commission"], 555000 - 555000 * 65 // 100 + 3000000 - 3000000 * 65 // 100)
        self.assertTrue(D.set_status("order", oid, "Refund Simulated")[0])  # refund removes impact, no double count
        self.assertEqual(D.impact()["bouquets"], 20); self.assertEqual(D.q("SELECT status FROM transactions WHERE ref_type='order'", one=True)["status"], "Refunded")
        self.assertFalse(D.set_status("order", oid, "Completed")[0])
        self.assertIn("Completed", self.c.get("/pesanan").get_data(as_text=True))
    def test_cancel_not_counted_and_persistence(self):
        self.post("/reservasi", RSV); rid = D.q("SELECT id FROM reservations", one=True)["id"]
        self.assertTrue(D.set_status("reservation", rid, "Cancelled")[0])
        self.assertEqual(D.impact()["redistributions"], 0)
        self.assertEqual(D.q("SELECT availability FROM reservations", one=True)["availability"], "Dibatalkan")
        self.assertEqual(D.q("SELECT COUNT(*) c FROM reservations", one=True)["c"], 1)  # persisted in SQLite
    def test_seed_idempotent(self):
        n = D.q("SELECT COUNT(*) c FROM products", one=True)["c"]; D.init_db(); D.init_db()
        self.assertEqual((n, D.q("SELECT COUNT(*) c FROM products", one=True)["c"], D.q("SELECT COUNT(*) c FROM supply_batches", one=True)["c"]), (8, 8, 3))
    def test_dashboard_renders(self):
        self.assertIn("Masuk sebagai Operator", self.c.get("/dashboard").get_data(as_text=True))
        self.operator(); h = self.c.get("/dashboard"); self.assertEqual(h.status_code, 200); self.assertIn("Simulasi Keuangan", h.get_data(as_text=True))
        b = D.q("SELECT id FROM supply_batches", one=True)["id"]; self.assertEqual(self.c.get(f"/dashboard/qc/{b}").status_code, 200)

if __name__ == "__main__": unittest.main()
