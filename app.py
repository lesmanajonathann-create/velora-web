"""VELORA Flask app: routes and request validation."""
import os, re, json, secrets, uuid
from datetime import datetime
from flask import (Flask, render_template, request, redirect, url_for, session, flash,
                   jsonify, abort, Response)
import database as D

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("VELORA_SECRET") or secrets.token_hex(16)
app.config["MAX_CONTENT_LENGTH"] = 3 * 1024 * 1024
os.makedirs(os.path.join(app.static_folder, "uploads"), exist_ok=True)
D.init_db()

EVENTS = ["Pernikahan", "Gala dinner", "Acara korporat", "Pameran / konferensi", "Lainnya"]
VOLS = {"1-10 buket": 5, "11-30 buket": 20, "31-60 buket": 45, ">60 buket": 60}
BUDGETS = ["< Rp500.000", "Rp500.000 - Rp1.500.000", "Rp1.500.000 - Rp5.000.000", "> Rp5.000.000"]
AREAS = ["Jakarta Selatan", "Jakarta Pusat", "Jakarta Barat", "Jakarta Timur", "Jakarta Utara"]
WINDOWS = ["08:00 - 12:00", "12:00 - 16:00", "16:00 - 20:00"]
METHODS = ["Pengiriman", "Ambil sendiri"]
SUBS = ["Boleh diganti bunga sejenis", "Tanyakan dulu", "Tidak, batalkan jika tidak tersedia"]
STATUS_RANK = {"Tersedia": 0, "Lolos QC": 1, "Direservasi": 2, "Menunggu QC": 3, "Estimasi Pasokan": 4, "Habis": 5}
BATCH_STATUSES = ["Menunggu Verifikasi", "Terverifikasi", "Collection", "Menunggu QC", "Ditolak"]
IMG_EXT = ("jpg", "jpeg", "png", "webp", "svg")

def find_img(name):
    for e in IMG_EXT:
        if os.path.exists(os.path.join(app.static_folder, "images", f"{name}.{e}")):
            return url_for("static", filename=f"images/{name}.{e}")
    return None

@app.before_request
def guard():
    session.setdefault("sid", uuid.uuid4().hex)
    session.setdefault("csrf", secrets.token_hex(16))
    if request.method == "POST":
        tok = request.form.get("csrf") or request.headers.get("X-CSRF")
        if not tok or not secrets.compare_digest(tok, session["csrf"]):
            abort(400, "Token keamanan tidak valid. Muat ulang halaman.")

@app.context_processor
def inject():
    return dict(csrf=session.get("csrf", ""), logo=find_img("logo"), hero=find_img("hero"),
                product_img=lambda slug: find_img(slug) or url_for("placeholder", slug=slug),
                FLOW=D.FLOW, ALT=D.ALT, is_operator=session.get("operator", False))

@app.template_filter("rp")
def rp(v):
    return "Rp" + f"{int(round(v or 0)):,}".replace(",", ".")

def need_operator():
    if not session.get("operator"): abort(403, "Akses operator demo diperlukan.")

# ---------- public pages ----------
@app.route("/")
def index():
    feat = D.q("SELECT * FROM products WHERE category!='Atelier' ORDER BY id LIMIT 4")
    return render_template("index.html", feat=feat, impact=D.impact())

@app.route("/marketplace")
def marketplace():
    cat = request.args.get("cat", "Semua"); qs = request.args.get("q", "").strip()[:60]
    sort = request.args.get("sort", "terbaru")
    sql, args = "SELECT * FROM products WHERE 1=1", []
    if cat in ("Buket", "Dekorasi", "Loose Flower", "Atelier"): sql += " AND category=?"; args.append(cat)
    if qs: sql += " AND (name LIKE ? OR flower_type LIKE ?)"; args += [f"%{qs}%"] * 2
    rows = [dict(r) for r in D.q(sql, args)]
    if sort == "termurah": rows.sort(key=lambda r: r["price"])
    elif sort == "termahal": rows.sort(key=lambda r: -r["price"])
    elif sort == "ketersediaan": rows.sort(key=lambda r: STATUS_RANK.get(r["status"], 9))
    else: rows.sort(key=lambda r: -r["id"])
    return render_template("marketplace.html", products=rows, cat=cat, q=qs, sort=sort,
                           cats=["Semua", "Buket", "Dekorasi", "Loose Flower", "Atelier"])

@app.route("/produk/<slug>")
def product(slug):
    p = D.q("SELECT * FROM products WHERE slug=?", (slug,), one=True)
    if not p: abort(404)
    return render_template("product.html", p=p)

@app.route("/placeholder/<slug>.svg")
def placeholder(slug):
    h = sum(ord(c) for c in slug)
    pal = [("#E9D9D3", "#C98F8F"), ("#E8EEE9", "#8FA99B"), ("#F1E6D6", "#D8C69B"), ("#E3EAD9", "#6D8059")][h % 4]
    petals = "".join(f'<ellipse cx="200" cy="105" rx="26" ry="52" fill="{pal[1]}" opacity=".{55 + i % 3 * 12}" '
                     f'transform="rotate({i * 40} 200 150)"/>' for i in range(9))
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 300"><rect width="400" height="300" fill="{pal[0]}"/>'
           f'{petals}<circle cx="200" cy="150" r="16" fill="#173B30" opacity=".75"/>'
           f'<text x="200" y="284" font-family="Georgia" font-size="13" fill="#173B30" text-anchor="middle" opacity=".6">'
           f'gambar demo - unggah foto asli</text></svg>')
    return Response(svg, mimetype="image/svg+xml")

@app.route("/tentang")
def about(): return render_template("about.html")

@app.route("/impact")
def impact_page(): return render_template("impact.html", m=D.impact())

# ---------- reservation ----------
def parse_date(s):
    try: return datetime.strptime(s, "%Y-%m-%d").strftime("%Y-%m-%d")
    except (ValueError, TypeError): return None

@app.route("/reservasi", methods=["GET", "POST"])
def reservation():
    ctx = dict(events=EVENTS, vols=VOLS, budgets=BUDGETS, areas=AREAS, windows=WINDOWS, methods=METHODS,
               subs=SUBS, v={}, errors=[])
    if request.method == "GET": return render_template("reservation.html", **ctx)
    f = {k: request.form.get(k, "").strip()[:200] for k in
         ["name", "event_type", "event_date", "volume", "preference", "budget", "area", "deliver_date",
          "deliver_window", "method", "substitution", "notes"]}
    errs = []
    if not (2 <= len(f["name"]) <= 80): errs.append("Nama pemesan wajib diisi (2-80 karakter).")
    if f["event_type"] not in EVENTS: errs.append("Pilih jenis acara.")
    if not parse_date(f["event_date"]): errs.append("Tanggal acara tidak valid.")
    if f["volume"] not in VOLS: errs.append("Pilih estimasi volume.")
    if f["budget"] not in BUDGETS: errs.append("Pilih rentang budget.")
    if f["area"] not in AREAS: errs.append("Pilih area pengiriman.")
    if not parse_date(f["deliver_date"]): errs.append("Tanggal pengiriman tidak valid.")
    if f["deliver_window"] not in WINDOWS: errs.append("Pilih jendela waktu.")
    if f["method"] not in METHODS: errs.append("Pilih pengiriman atau ambil sendiri.")
    if f["substitution"] not in SUBS: errs.append("Pilih preferensi substitusi.")
    if request.form.get("agree") != "on": errs.append("Centang persetujuan ketersediaan bersyarat.")
    if errs:
        ctx.update(v=f, errors=errs); return render_template("reservation.html", **ctx), 400
    bq = VOLS[f["volume"]]; est = bq * D.AVG_PRICE
    code = D.new_code("VLR-RSV", "reservations")
    D.ex("INSERT INTO reservations(code,sid,name,event_type,event_date,volume_label,bouquets,preference,budget,area,"
         "deliver_date,deliver_window,method,substitution,notes,est_value,status,availability) "
         "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
         (code, session["sid"], f["name"], f["event_type"], parse_date(f["event_date"]), f["volume"], bq, f["preference"],
          f["budget"], f["area"], parse_date(f["deliver_date"]), f["deliver_window"], f["method"], f["substitution"],
          f["notes"], est, "Reservation Received", "Menunggu QC"))
    return redirect(url_for("confirmation", code=code))

# ---------- cart ----------
@app.route("/keranjang")
def cart():
    prods = [dict(id=r["id"], slug=r["slug"], name=r["name"], price=r["price"], status=r["status"],
                  img=find_img(r["slug"]) or url_for("placeholder", slug=r["slug"]))
             for r in D.q("SELECT * FROM products")]
    return render_template("cart.html", prods=prods, fee=D.DELIVERY_FEE)

@app.route("/api/checkout", methods=["POST"])
def checkout():
    data = request.get_json(silent=True) or {}
    items, subtotal, rows = data.get("items"), 0, []
    if not isinstance(items, list) or not items or len(items) > 20:
        return jsonify(error="Keranjang kosong."), 400
    for it in items:
        try: pid, qty = int(it["id"]), int(it["qty"])
        except (KeyError, TypeError, ValueError): return jsonify(error="Data keranjang tidak valid."), 400
        p = D.q("SELECT * FROM products WHERE id=?", (pid,), one=True)
        if not p or not (1 <= qty <= 20): return jsonify(error="Produk atau jumlah tidak valid."), 400
        if p["status"] == "Habis": return jsonify(error=f"{p['name']} sedang habis."), 400
        subtotal += p["price"] * qty; rows.append((p, qty))
    total = subtotal + D.DELIVERY_FEE  # server-side price: client prices are ignored
    code = D.new_code("VLR-ORD", "orders")
    with D.get_db() as c:
        oid = c.execute("INSERT INTO orders(code,sid,subtotal,delivery_fee,total,status) VALUES(?,?,?,?,?,'Reservation Received')",
                        (code, session["sid"], subtotal, D.DELIVERY_FEE, total)).lastrowid
        for p, qty in rows:
            c.execute("INSERT INTO order_items(order_id,product_id,name,unit_price,qty) VALUES(?,?,?,?,?)",
                      (oid, p["id"], p["name"], p["price"], qty))
        o, m = D.split_gmv(subtotal)
        c.execute("INSERT INTO transactions(code,ref_type,ref_id,gmv,owner_payout,commission,status) VALUES(?,?,?,?,?,?,'Pending')",
                  (D.new_code("VLR-TRX", "transactions"), "order", oid, subtotal, o, m))
    return jsonify(code=code, subtotal=subtotal, total=total, redirect=url_for("confirmation", code=code))

# ---------- supplier ----------
def image_ok(head, ext):
    return (ext in ("jpg", "jpeg") and head[:3] == b"\xff\xd8\xff") or (ext == "png" and head[:8] == b"\x89PNG\r\n\x1a\n") \
        or (ext == "webp" and head[:4] == b"RIFF" and head[8:12] == b"WEBP")

@app.route("/jual", methods=["GET", "POST"])
def sell():
    ctx = dict(events=EVENTS, v={}, errors=[])
    if request.method == "GET": return render_template("sell.html", **ctx)
    f = {k: request.form.get(k, "").strip()[:150] for k in
         ["partner", "kind", "event_type", "event_date", "location", "teardown", "flowers", "volume", "condition", "window"]}
    errs = []
    if len(f["partner"]) < 2: errs.append("Nama mitra wajib diisi.")
    if f["kind"] not in ("Florist", "Wedding organizer", "Event organizer", "Venue"): errs.append("Pilih jenis mitra.")
    if f["event_type"] not in EVENTS: errs.append("Pilih jenis acara.")
    if not parse_date(f["event_date"]): errs.append("Tanggal acara tidak valid.")
    for k, lbl in [("location", "Lokasi"), ("teardown", "Waktu pembongkaran"), ("flowers", "Jenis bunga"),
                   ("volume", "Estimasi volume"), ("condition", "Kondisi awal"), ("window", "Collection window")]:
        if not f[k]: errs.append(f"{lbl} wajib diisi.")
    if request.form.get("consent") != "on": errs.append("Persetujuan redistribusi wajib dicentang.")
    if request.form.get("share") != "on": errs.append("Persetujuan skema bagi hasil wajib dicentang.")
    img = None; up = request.files.get("image")
    if up and up.filename:
        ext = up.filename.rsplit(".", 1)[-1].lower()
        head = up.stream.read(12); up.stream.seek(0)
        if ext not in ("jpg", "jpeg", "png", "webp") or not image_ok(head, ext): errs.append("Gambar harus JPG/PNG/WEBP yang valid (maks 3 MB).")
        else:
            img = f"{secrets.token_hex(8)}.{ext}"
    if errs:
        ctx.update(v=f, errors=errs); return render_template("sell.html", **ctx), 400
    if img: up.save(os.path.join(app.static_folder, "uploads", img))
    D.ex("INSERT OR IGNORE INTO partners(name,kind) VALUES(?,?)", (f["partner"], f["kind"]))
    pid = D.q("SELECT id FROM partners WHERE name=?", (f["partner"],), one=True)["id"]
    code = D.new_code("VLR-SB", "supply_batches", "batch_code")
    D.ex("INSERT INTO supply_batches(batch_code,sid,partner_id,event_type,event_date,location,teardown_time,flower_type,"
         "volume,initial_condition,image,collect_window,consent,agree_share,status) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,1,1,'Menunggu Verifikasi')",
         (code, session["sid"], pid, f["event_type"], parse_date(f["event_date"]), f["location"], f["teardown"],
          f["flowers"], f["volume"], f["condition"], img, f["window"]))
    return redirect(url_for("confirmation", code=code))

# ---------- orders / confirmation ----------
@app.route("/pesanan")
def orders():
    sid = session["sid"]
    os_ = [dict(o, items=D.q("SELECT * FROM order_items WHERE order_id=?", (o["id"],)))
           for o in D.q("SELECT * FROM orders WHERE sid=? ORDER BY id DESC", (sid,))]
    rs = D.q("SELECT * FROM reservations WHERE sid=? ORDER BY id DESC", (sid,))
    bs = D.q("SELECT * FROM supply_batches WHERE sid=? ORDER BY id DESC", (sid,))
    return render_template("orders.html", orders=os_, reservations=rs, batches=bs)

@app.route("/konfirmasi/<code>")
def confirmation(code):
    sid = session["sid"]
    for tbl, col in (("orders", "code"), ("reservations", "code"), ("supply_batches", "batch_code")):
        r = D.q(f"SELECT * FROM {tbl} WHERE {col}=? AND sid=?", (code, sid), one=True)
        if r: return render_template("confirmation.html", r=r, kind=tbl, code=code)
    abort(404)

# ---------- operator dashboard ----------
@app.route("/demo")
def demo_operator():
    session["operator"] = True
    return redirect(url_for("dashboard"))

@app.route("/dashboard")
def dashboard():
    if not session.get("operator"): return render_template("dashboard.html", locked=True)
    fin = D.finance()
    sens = [(y, D.sensitivity(y)) for y in (50, 60, 70)]
    return render_template("dashboard.html", locked=False, m=D.metrics(), fin=fin, sens=sens, var=D.VAR_COSTS,
        batches=D.q("SELECT b.*, p.name AS partner FROM supply_batches b JOIN partners p ON p.id=b.partner_id ORDER BY b.id DESC"),
        reservations=D.q("SELECT * FROM reservations ORDER BY id DESC"),
        orders=D.q("SELECT o.*, (SELECT group_concat(name||' x'||qty, ', ') FROM order_items WHERE order_id=o.id) AS items FROM orders o ORDER BY id DESC"),
        qcs=D.q("SELECT q.*, b.batch_code FROM qc_results q JOIN supply_batches b ON b.id=q.batch_id ORDER BY q.id DESC"),
        txs=D.q("SELECT * FROM transactions ORDER BY id DESC"), batch_statuses=D.BATCH_STATUSES if hasattr(D, "BATCH_STATUSES") else BATCH_STATUSES)

@app.route("/dashboard/status", methods=["POST"])
def update_status():
    need_operator()
    try: rid = int(request.form["id"])
    except (KeyError, ValueError): abort(400)
    ok, msg = D.set_status(request.form.get("kind", ""), rid, request.form.get("status", ""))
    flash(msg, "ok" if ok else "err")
    return redirect(url_for("dashboard") + "#" + request.form.get("kind", "") + "s")

@app.route("/dashboard/batch-status", methods=["POST"])
def batch_status():
    need_operator()
    st = request.form.get("status", "")
    if st not in BATCH_STATUSES: abort(400)
    D.ex("UPDATE supply_batches SET status=? WHERE id=? AND status!='Inventory Approved'", (st, request.form.get("id", 0)))
    flash("Status batch diperbarui.", "ok")
    return redirect(url_for("dashboard") + "#batches")

@app.route("/dashboard/qc/<int:bid>", methods=["GET", "POST"])
def quality(bid):
    need_operator()
    b = D.q("SELECT b.*, p.name AS partner FROM supply_batches b JOIN partners p ON p.id=b.partner_id WHERE b.id=?", (bid,), one=True)
    if not b: abort(404)
    if request.method == "POST":
        try:
            sc = [int(request.form[k]) for k in ("visual", "petal", "stem", "hydration", "clean")]
            if any(not 0 <= s <= 100 for s in sc): raise ValueError
        except (KeyError, ValueError):
            flash("Semua skor harus angka 0-100.", "err"); return redirect(request.url)
        rej = request.form.get("rejected") == "on"
        reason = request.form.get("reason", "")[:120] if rej else ""
        if rej and not reason: flash("Pilih alasan penolakan.", "err"); return redirect(request.url)
        score = D.qc_score(sc); grade = D.qc_grade(score, rej)
        approve = request.form.get("approve") == "1"
        if approve and grade != "A":
            flash("Hanya Grade A (tanpa penolakan) yang dapat disetujui sebagai inventori segar.", "err"); return redirect(request.url)
        D.ex("INSERT INTO qc_results(batch_id,visual,petal,stem,hydration,clean,score,grade,rejected,reject_reason,route,approved,inspector) "
             "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)", (bid, *sc, score, grade, int(rej), reason, D.qc_route(grade), int(approve),
             request.form.get("inspector", "Operator demo")[:60]))
        D.ex("UPDATE supply_batches SET status=? WHERE id=?", ("Inventory Approved" if approve else "Ditolak" if rej else "QC Selesai", bid))
        flash(f"QC tersimpan: skor {score}, Grade {grade}.", "ok")
        return redirect(url_for("dashboard") + "#qc")
    hist = D.q("SELECT * FROM qc_results WHERE batch_id=? ORDER BY id DESC", (bid,))
    return render_template("quality.html", b=b, hist=hist)

@app.route("/dashboard/reset", methods=["POST"])
def reset():
    need_operator(); D.reset_demo(); flash("Data demo direset.", "ok")
    return redirect(url_for("dashboard"))

@app.route("/api/health")
def health(): return jsonify(status="ok")

@app.errorhandler(400)
@app.errorhandler(403)
@app.errorhandler(404)
@app.errorhandler(413)
def err(e):
    return render_template("error.html", e=e), e.code

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=False, use_reloader=False)
