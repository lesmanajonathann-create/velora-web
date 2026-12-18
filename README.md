# VELORA — Circular Floral Commerce (web prototype)
Prototype akademik untuk IEF 2026 (Tim Immunia, ITB). Flask + SQLite, tanpa API berbayar. Semua data bersifat sintetis. Bukan siap produksi.

## Jalankan lokal
    pip install -r requirements.txt
    python app.py            # http://localhost:5000
    python -m unittest discover -s tests -v

## Deploy di luar Colab
    export VELORA_SECRET="isi-string-acak-panjang"
    gunicorn app:app --bind 0.0.0.0:$PORT --workers 1
Gunakan 1 worker (SQLite + sesi demo). Gambar: taruh `logo.png`, `hero.jpg`, dan `<slug-produk>.jpg` di `static/images/`
(slug: buket-hydrangea, buket-lily-putih, buket-mawar-mix, eucalyptus-dekorasi, white-rose-arrangement,
chrysanthemum-bundle, dried-floral-arrangement, pressed-flower-frame). Tanpa gambar, placeholder SVG otomatis dipakai.

## Alur demo (±2 menit)
Marketplace → keranjang/Reservasi → `/demo` (operator) → QC batch SB-DEMO-001 (Grade A, setujui) → ubah status pesanan → Completed → Dashboard (bagi hasil) → Impact.

## Aturan penting
- Estimasi pasokan tidak pernah dianggap stok pasti; status Confirmed dst. memerlukan batch Grade A yang disetujui QC (quality gate).
- Penolakan (kontaminasi/jamur dll.) mengalahkan skor tinggi. Ambang Grade A≥80, B 60-79, C<60 = asumsi awal, perlu validasi.
- Pendapatan VELORA = komisi 35% saja; payout pemilik 65% bukan pendapatan. Atelier di luar break-even.
- Refund/batal menghapus catatan impact (tidak ada double counting). Berat dialihkan = SIMULASI 0,35 kg/buket.

## Catatan konflik asumsi (BMC vs mockup vs prompt)
1. Mockup: "1.240+ buket / ±742 kg / 63 mitra" → tidak dipakai; diganti angka dari transaksi demo (awal 0).
2. Mockup: "Prareservasi Terjamin" → diganti "Prareservasi Bersyarat" (BMC: estimasi ≠ stok pasti).
3. Mockup: Buket Mawar Mix Grade B; tabel prompt: Grade A → dipakai Grade A (prompt), perlu konfirmasi.
4. Mockup: 3 kategori + Loose Flower; prompt menambah Atelier (Grade B) → dipakai.
5. BMC: GMV/batch Rp3,6 jt = 24 buket × Rp150 rb; harga katalog bervariasi (Rp75-185 rb), jadi rata-rata katalog ≠ Rp150 rb. Reservasi memakai Rp150 rb/buket.
6. Biaya payment Rp90 rb = 2,5% GMV; pada simulasi sensitivitas dihitung proporsional terhadap GMV.

## Troubleshooting
- Port 5000 terpakai: `pkill -f "python app.py"`. Tunnel URL berubah tiap dijalankan. Ikon/grafik butuh internet (CDN Lucide & Chart.js).
