/* Dashboard charts + QC live scoring (mirrors server rules; server is authoritative). */
(function () {
  if (window.CH && window.Chart) {
    const C = ["#173B30", "#8FA99B", "#D8C69B", "#6D8059"], o = { responsive: true, maintainAspectRatio: false };
    new Chart(document.getElementById("ch-split"), { type: "doughnut", data: { labels: ["Payout pemilik 65%", "Komisi VELORA 35%"], datasets: [{ data: window.CH.split, backgroundColor: [C[1], C[0]] }] }, options: { ...o, plugins: { title: { display: true, text: "Bagi hasil per batch (GMV Rp3,6 jt)" } } } });
    new Chart(document.getElementById("ch-cost"), { type: "bar", data: { labels: window.CH.cost.map((c) => c[0]), datasets: [{ data: window.CH.cost.map((c) => c[1]), backgroundColor: C }] }, options: { ...o, indexAxis: "y", plugins: { legend: { display: false }, title: { display: true, text: "Biaya variabel / batch (Rp940 rb)" } } } });
    new Chart(document.getElementById("ch-bep"), { type: "bar", data: { labels: window.CH.bep.map((b) => "Yield " + b[0] + "%"), datasets: [{ data: window.CH.bep.map((b) => b[1]), backgroundColor: [C[1], C[0], C[2]] }] }, options: { ...o, plugins: { legend: { display: false }, title: { display: true, text: "Sensitivitas BEP (batch/bulan)" } } } });
  }
  const form = document.getElementById("qc-form"); if (!form) return;
  const route = { A: "Redistribusi bunga segar komersial", B: "Pemulihan kreatif / Atelier", C: "Penilaian pemulihan organik atau pembuangan yang sesuai (tidak otomatis layak kompos)", R: "Material ditolak: pembuangan sesuai prosedur" };
  function calc() {
    const v = [...form.querySelectorAll("[data-qc]")].map((i) => { document.getElementById("o-" + i.name).textContent = i.value; return +i.value; });
    const s = Math.round((v.reduce((a, b) => a + b, 0) / 5) * 10) / 10, rej = document.getElementById("rej").checked;
    const g = rej ? "R" : s >= 80 ? "A" : s >= 60 ? "B" : "C";
    document.getElementById("qc-score").textContent = s; document.getElementById("qc-grade").textContent = rej ? "Rejected" : g;
    document.getElementById("qc-route").textContent = route[g]; document.getElementById("rej-reason").hidden = !rej;
    document.getElementById("approve-btn").disabled = g !== "A";
  }
  form.addEventListener("input", calc); calc();
})();
