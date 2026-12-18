"""VELORA database layer: schema, seed data, business rules (SQLite)."""
import os, sqlite3, math, secrets

BASE = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.environ.get("VELORA_DB", os.path.join(BASE, "data", "velora.db"))

FLOW = ["Reservation Received", "Supply Matching", "Collection", "Quality Control",
        "Confirmed", "Fulfillment", "Completed"]
ALT = ["Substitution Offered", "Cancelled", "Refund Simulated"]
ALL_STATUS = FLOW + ALT
GATED = FLOW[4:]  # statuses that require an approved Grade A QC result

# --- Business assumptions (from the finalized BMC) ---
GMV_BATCH = 3_600_000
OWNER_PCT, COMM_PCT = 65, 35
VAR_COSTS = [("Reconditioning", 450_000), ("Logistik", 300_000),
             ("QC & handling", 100_000), ("Pembayaran", 90_000)]
FIXED_MONTHLY = 8_000_000
AVG_PRICE = 150_000
KG_PER_BOUQUET = 0.35  # SIMULATED assumption, not a measurement
DELIVERY_FEE = 20_000

SCHEMA = """
CREATE TABLE IF NOT EXISTS products(id INTEGER PRIMARY KEY, slug TEXT UNIQUE NOT NULL, name TEXT NOT NULL,
 category TEXT NOT NULL, grade TEXT NOT NULL, price INTEGER NOT NULL, flower_type TEXT, description TEXT,
 condition_note TEXT, status TEXT NOT NULL, stock INTEGER DEFAULT 0, care TEXT, window TEXT, origin TEXT,
 created_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS partners(id INTEGER PRIMARY KEY, name TEXT UNIQUE NOT NULL, kind TEXT,
 active INTEGER DEFAULT 1, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS supply_batches(id INTEGER PRIMARY KEY, batch_code TEXT UNIQUE NOT NULL, sid TEXT,
 partner_id INTEGER REFERENCES partners(id), event_type TEXT, event_date TEXT, location TEXT, teardown_time TEXT,
 flower_type TEXT, volume TEXT, initial_condition TEXT, image TEXT, collect_window TEXT,
 consent INTEGER, agree_share INTEGER, status TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS reservations(id INTEGER PRIMARY KEY, code TEXT UNIQUE NOT NULL, sid TEXT, name TEXT,
 event_type TEXT, event_date TEXT, volume_label TEXT, bouquets INTEGER, preference TEXT, budget TEXT, area TEXT,
 deliver_date TEXT, deliver_window TEXT, method TEXT, substitution TEXT, notes TEXT, est_value INTEGER,
 status TEXT NOT NULL, availability TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS qc_results(id INTEGER PRIMARY KEY, batch_id INTEGER NOT NULL REFERENCES supply_batches(id),
 visual INTEGER, petal INTEGER, stem INTEGER, hydration INTEGER, clean INTEGER, score REAL, grade TEXT,
 rejected INTEGER DEFAULT 0, reject_reason TEXT, route TEXT, approved INTEGER DEFAULT 0, inspector TEXT,
 created_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS orders(id INTEGER PRIMARY KEY, code TEXT UNIQUE NOT NULL, sid TEXT, subtotal INTEGER,
 delivery_fee INTEGER, total INTEGER, status TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS order_items(id INTEGER PRIMARY KEY, order_id INTEGER NOT NULL REFERENCES orders(id),
 product_id INTEGER NOT NULL REFERENCES products(id), name TEXT, unit_price INTEGER, qty INTEGER);
CREATE TABLE IF NOT EXISTS transactions(id INTEGER PRIMARY KEY, code TEXT UNIQUE NOT NULL, ref_type TEXT NOT NULL,
 ref_id INTEGER NOT NULL, gmv INTEGER, owner_payout INTEGER, commission INTEGER, status TEXT NOT NULL,
 created_at TEXT DEFAULT CURRENT_TIMESTAMP, UNIQUE(ref_type, ref_id));
CREATE TABLE IF NOT EXISTS impact_records(id INTEGER PRIMARY KEY, ref_type TEXT NOT NULL, ref_id INTEGER NOT NULL,
 bouquets INTEGER, kg_simulated REAL, value INTEGER, created_at TEXT DEFAULT CURRENT_TIMESTAMP,
 UNIQUE(ref_type, ref_id));
"""

# slug, name, category, grade, price, flower, description, condition, status, stock, care, window, origin
PRODUCTS = [
 ("buket-hydrangea","Buket Hydrangea","Buket","A",185000,"Hydrangea","Buket hydrangea merah muda lembut hasil kurasi dari dekorasi pernikahan.","Segar, kelopak utuh, sudah direkondisi.","Tersedia",6,"Potong batang 2 cm, air bersih setiap hari, jauhkan dari panas.","Pengiriman 1-2 hari setelah QC","Dekorasi pernikahan"),
 ("buket-lily-putih","Buket Lily Putih","Buket","A",160000,"Lily","Buket lily putih elegan untuk meja resepsi atau hadiah.","Kuncup dan bunga mekar seimbang.","Lolos QC",4,"Lepaskan benang sari agar tidak mengotori kelopak.","Pengiriman 1-2 hari setelah QC","Dekorasi pernikahan"),
 ("buket-mawar-mix","Buket Mawar Mix","Buket","A",95000,"Mawar","Buket mawar warna persik dan krem, ukuran kecil.","Segar, ukuran lebih kecil dari buket standar.","Estimasi Pasokan",0,"Ganti air setiap hari dan potong batang miring.","Menunggu hasil QC acara","Acara korporat"),
 ("eucalyptus-dekorasi","Eucalyptus Dekorasi","Dekorasi","A",75000,"Eucalyptus","Ikatan eucalyptus untuk dekorasi meja atau vas.","Daun hijau segar, aroma khas.","Tersedia",10,"Tanpa air pun dapat mengering alami.","Pengiriman 1-2 hari setelah QC","Dekorasi pernikahan"),
 ("white-rose-arrangement","White Rose Arrangement","Dekorasi","A",175000,"Mawar putih","Rangkaian mawar putih untuk meja lobi atau resepsi kecil.","Menunggu pemeriksaan kualitas.","Menunggu QC",0,"Simpan di tempat sejuk, jauhkan dari buah matang.","Menunggu hasil QC acara","Gala dinner"),
 ("chrysanthemum-bundle","Chrysanthemum Bundle","Loose Flower","A",85000,"Krisan","Ikatan krisan lepas untuk kebutuhan florist atau dekor.","Estimasi dari acara mendatang.","Estimasi Pasokan",0,"Rendam batang, buang daun yang terendam.","Menunggu hasil QC acara","Wedding organizer"),
 ("dried-floral-arrangement","Dried Floral Arrangement","Atelier","B",85000,"Campuran kering","Rangkaian bunga kering kreatif dari bunga yang tidak lolos kriteria segar.","Produk kreatif, bukan bunga segar.","Tersedia",3,"Hindari lembap dan sinar matahari langsung.","Pengiriman 3-5 hari","Pemulihan kreatif (Grade B)"),
 ("pressed-flower-frame","Pressed Flower Frame","Atelier","B",125000,"Campuran press","Bingkai bunga press sebagai dekorasi dinding.","Produk kreatif, bukan bunga segar.","Habis",0,"Jauhkan dari sinar matahari langsung.","Pengiriman 3-5 hari","Pemulihan kreatif (Grade B)"),
]

def get_db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    c = sqlite3.connect(DB_PATH)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys=ON")
    return c

def q(sql, args=(), one=False):
    with get_db() as c:
        cur = c.execute(sql, args)
        return cur.fetchone() if one else cur.fetchall()

def ex(sql, args=()):
    with get_db() as c:
        return c.execute(sql, args).lastrowid

def new_code(prefix, table, col="code"):
    while True:
        code = f"{prefix}-{secrets.token_hex(3).upper()}"
        if not q(f"SELECT 1 FROM {table} WHERE {col}=?", (code,), one=True):
            return code

def seed():
    """Idempotent seed: INSERT OR IGNORE on unique keys."""
    with get_db() as c:
        for p in PRODUCTS:
            c.execute("INSERT OR IGNORE INTO products(slug,name,category,grade,price,flower_type,description,"
                      "condition_note,status,stock,care,window,origin) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)", p)
        for n, k in [("Florist Demo Kemang","Florist"),("WO Demo Senopati","Wedding organizer"),("Venue Demo SCBD","Venue")]:
            c.execute("INSERT OR IGNORE INTO partners(name,kind) VALUES(?,?)", (n, k))
        demo = [("SB-DEMO-001","Florist Demo Kemang","Pernikahan","Hydrangea, lily","±300 tangkai"),
                ("SB-DEMO-002","WO Demo Senopati","Gala dinner","Mawar putih","±200 tangkai"),
                ("SB-DEMO-003","Venue Demo SCBD","Acara korporat","Krisan, eucalyptus","±250 tangkai")]
        for code, pn, ev, fl, vol in demo:
            pid = c.execute("SELECT id FROM partners WHERE name=?", (pn,)).fetchone()[0]
            c.execute("INSERT OR IGNORE INTO supply_batches(batch_code,sid,partner_id,event_type,event_date,location,"
                      "teardown_time,flower_type,volume,initial_condition,collect_window,consent,agree_share,status) "
                      "VALUES(?,?,?,?,?,?,?,?,?,?,?,1,1,'Menunggu QC')",
                      (code,"demo",pid,ev,"2026-12-20","Jakarta (data simulasi)","23:00",fl,vol,"Segar (data simulasi)","23:00-01:00"))

def init_db():
    with get_db() as c:
        c.executescript(SCHEMA)
    seed()

def reset_demo():
    with get_db() as c:
        for t in ["impact_records","transactions","order_items","orders","qc_results",
                  "reservations","supply_batches","partners","products"]:
            c.execute(f"DELETE FROM {t}")
    seed()

# ---------------- Rules ----------------
def split_gmv(gmv):
    owner = gmv * OWNER_PCT // 100
    return owner, gmv - owner

def qc_score(scores):
    """Equal weighting of five indicators (0-100). Thresholds are PRELIMINARY assumptions."""
    return round(sum(scores) / 5, 1)

def qc_grade(score, rejected=False):
    if rejected: return "Rejected"
    return "A" if score >= 80 else "B" if score >= 60 else "C"

def qc_route(grade):
    return {"A": "Redistribusi bunga segar komersial",
            "B": "Pemulihan kreatif / Atelier",
            "C": "Penilaian pemulihan organik atau pembuangan yang sesuai (tidak otomatis layak kompos)",
            "Rejected": "Material ditolak: pembuangan sesuai prosedur"}[grade]

def finance():
    owner, rev = split_gmv(GMV_BATCH)
    var = sum(v for _, v in VAR_COSTS)
    contrib = rev - var
    return dict(gmv=GMV_BATCH, owner=owner, revenue=rev, var=var, contrib=contrib, fixed=FIXED_MONTHLY,
                bep=math.ceil(FIXED_MONTHLY / contrib), margin=round(contrib / rev * 100, 1))

def sensitivity(yield_pct):
    """Scale GMV by yield/60%; payment fee 2.5% of GMV; other variable costs fixed per batch."""
    gmv = GMV_BATCH * yield_pct / 60
    rev = gmv * COMM_PCT / 100
    other = sum(v for n, v in VAR_COSTS if n != "Pembayaran")
    contrib = rev - gmv * 0.025 - other
    return math.ceil(FIXED_MONTHLY / contrib) if contrib > 0 else None

def qc_approved_exists(c):
    return c.execute("SELECT 1 FROM qc_results WHERE approved=1 AND rejected=0 AND grade='A' LIMIT 1").fetchone() is not None

def set_status(kind, rid, status):
    """Update order/reservation status and keep transactions + impact consistent."""
    table = {"order": "orders", "reservation": "reservations"}.get(kind)
    if not table or status not in ALL_STATUS: return False, "Permintaan tidak valid."
    with get_db() as c:
        row = c.execute(f"SELECT * FROM {table} WHERE id=?", (rid,)).fetchone()
        if not row: return False, "Data tidak ditemukan."
        cur = row["status"]
        if cur in ("Cancelled", "Refund Simulated"): return False, "Status akhir tidak dapat diubah."
        if cur == "Completed" and status != "Refund Simulated": return False, "Transaksi selesai hanya dapat direfund (simulasi)."
        if status in GATED and not qc_approved_exists(c):
            return False, "Quality gate: belum ada batch Grade A yang disetujui QC."
        c.execute(f"UPDATE {table} SET status=? WHERE id=?", (status, rid))
        if kind == "reservation":
            av = "Lolos QC" if status in GATED else ("Dibatalkan" if status in ("Cancelled", "Refund Simulated") else row["availability"])
            c.execute("UPDATE reservations SET availability=? WHERE id=?", (av, rid))
        if status == "Completed":
            if kind == "order":
                gmv = row["subtotal"]; bq = c.execute("SELECT COALESCE(SUM(qty),0) FROM order_items WHERE order_id=?", (rid,)).fetchone()[0]
                c.execute("UPDATE transactions SET status='Completed' WHERE ref_type='order' AND ref_id=?", (rid,))
            else:
                gmv = row["est_value"]; bq = row["bouquets"]
                o, m = split_gmv(gmv)
                c.execute("INSERT OR IGNORE INTO transactions(code,ref_type,ref_id,gmv,owner_payout,commission,status) "
                          "VALUES(?,?,?,?,?,?,'Completed')", (new_code("VLR-TRX", "transactions"), "reservation", rid, gmv, o, m))
            c.execute("INSERT OR IGNORE INTO impact_records(ref_type,ref_id,bouquets,kg_simulated,value) VALUES(?,?,?,?,?)",
                      (kind, rid, bq, round(bq * KG_PER_BOUQUET, 1), gmv))
        elif status in ("Cancelled", "Refund Simulated"):
            c.execute("UPDATE transactions SET status=? WHERE ref_type=? AND ref_id=?",
                      ("Cancelled" if status == "Cancelled" else "Refunded", kind, rid))
            c.execute("DELETE FROM impact_records WHERE ref_type=? AND ref_id=?", (kind, rid))
    return True, "Status diperbarui."

def metrics():
    with get_db() as c:
        one = lambda s: c.execute(s).fetchone()[0]
        fin = "('Completed','Cancelled','Refund Simulated')"
        return dict(
            supply=one("SELECT COUNT(*) FROM supply_batches"),
            pending_qc=one("SELECT COUNT(*) FROM supply_batches WHERE status='Menunggu QC'"),
            approved=one("SELECT COUNT(*) FROM supply_batches WHERE status='Inventory Approved'"),
            active=one(f"SELECT (SELECT COUNT(*) FROM orders WHERE status NOT IN {fin})+(SELECT COUNT(*) FROM reservations WHERE status NOT IN {fin})"),
            completed=one("SELECT COUNT(*) FROM transactions WHERE status='Completed'"),
            gmv=one("SELECT COALESCE(SUM(gmv),0) FROM transactions WHERE status='Completed'"),
            owner=one("SELECT COALESCE(SUM(owner_payout),0) FROM transactions WHERE status='Completed'"),
            commission=one("SELECT COALESCE(SUM(commission),0) FROM transactions WHERE status='Completed'"))

def impact():
    with get_db() as c:
        one = lambda s: c.execute(s).fetchone()[0]
        est = one("SELECT COALESCE(SUM(bouquets),0) FROM reservations WHERE status NOT IN ('Completed','Cancelled','Refund Simulated')") + \
              one("SELECT COALESCE(SUM(qty),0) FROM order_items oi JOIN orders o ON o.id=oi.order_id WHERE o.status NOT IN ('Completed','Cancelled','Refund Simulated')")
        return dict(redistributions=one("SELECT COUNT(*) FROM impact_records"),
                    bouquets=one("SELECT COALESCE(SUM(bouquets),0) FROM impact_records"),
                    kg=round(one("SELECT COALESCE(SUM(kg_simulated),0) FROM impact_records"), 1),
                    value=one("SELECT COALESCE(SUM(value),0) FROM impact_records"),
                    payouts=one("SELECT COALESCE(SUM(owner_payout),0) FROM transactions WHERE status='Completed'"),
                    partners=one("SELECT COUNT(*) FROM partners WHERE active=1"), est_bouquets=est)
