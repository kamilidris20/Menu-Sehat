"""
evaluasi.py
===========
Bahan untuk Bab IV: (A) uji algoritma otomatis pada profil skenario,
(B) uji penerimaan pengguna dengan System Usability Scale (SUS).
"""

import csv
import os
from datetime import datetime

from logika import (
    DEFAULT_USER, BATAS, hitung_profil, hasil_rekom, jumlahkan, evaluasi,
)

FOLDER = os.path.dirname(os.path.abspath(__file__))
JALUR_RESPONDEN = os.path.join(FOLDER, "data", "sus_responden.csv")

# ---------------------------------------------------------------------------
# A. UJI ALGORITMA PADA SKENARIO
# ---------------------------------------------------------------------------

# Enam profil contoh. Hanya kolom yang berbeda dari DEFAULT_USER yang ditulis.
SKENARIO = [
    {"nama": "Dewasa sehat",
     "u": {"umur": 25, "jk": "L", "tb": 170, "bb": 65, "suka": ["ayam", "ikan"], "rasa": ["gurih"]}},
    {"nama": "Hipertensi",
     "u": {"umur": 45, "jk": "P", "tb": 160, "bb": 62, "kondisi": ["hipertensi"], "suka": ["sayur", "tempe"]}},
    {"nama": "Diabetes",
     "u": {"umur": 52, "jk": "L", "tb": 168, "bb": 78, "kondisi": ["diabetes"], "suka": ["ikan", "tahu"]}},
    {"nama": "Obesitas, alergi seafood",
     "u": {"umur": 35, "jk": "P", "tb": 158, "bb": 80, "tujuan": -500, "alergi": ["seafood"],
           "suka": ["ayam", "tempe"]}},
    {"nama": "Hipertensi + diabetes, anggaran 25 rb",
     "u": {"umur": 58, "jk": "L", "tb": 165, "bb": 82, "kondisi": ["hipertensi", "diabetes"],
           "anggaran": 25, "suka": ["sayur", "tahu"]}},
    {"nama": "Pradiabetes, 3 kali makan",
     "u": {"umur": 30, "jk": "P", "tb": 162, "bb": 70, "kondisi": ["pradiabetes"], "freq": 3,
           "suka": ["telur", "buah"], "rasa": ["manis"]}},
]


def audit_aman(m, u, t_kkal, target_harian):
    """
    Pemeriksaan KEAMANAN YANG TERPISAH dari filter di logika.lolos_aturan().

    Mengapa dipisah? Jika uji memakai fungsi filter yang sama, hasilnya pasti 100%
    (menu yang sudah disaring tentu lolos saringan yang sama) sehingga tidak
    membuktikan apa-apa. Di sini menu dinilai dengan standar BATAS HARIAN yang
    dibagi proporsional sesuai jatah kalori waktu makan itu:
        natrium <= 2000 mg x (jatah / target harian)    -> hanya untuk hipertensi
        gula    <= 50 g   x (jatah / target harian)     -> hanya untuk diabetes/pradiabetes
        tidak mengandung alergen atau bahan pantangan
        harga <= anggaran bila anggaran diisi
    """
    porsi = t_kkal / target_harian
    if set(m["alergen"]) & set(u["alergi"]) or set(m["bahan"]) & set(u["pantangan"]):
        return False
    if u["anggaran"] > 0 and m["harga"] > u["anggaran"]:
        return False
    if "hipertensi" in u["kondisi"] and m["natrium"] > BATAS["na"] * porsi:
        return False
    if ("diabetes" in u["kondisi"] or "pradiabetes" in u["kondisi"]) and m["gula"] > BATAS["g"] * porsi:
        return False
    return True


def jalankan_uji(menu):
    """
    Jalankan algoritma pada setiap skenario dan hitung:
      - patuh   : % rekomendasi (3 teratas tiap waktu makan) yang lolos audit_aman
      - gizi    : rata-rata kecocokan gizi (cosine) x 100
      - dev     : rata-rata deviasi kalori menu terhadap jatah (MAPE, dalam %)
      - hit     : % rekomendasi yang memuat minimal satu bahan favorit
      - p5      : precision@5 = % dari 5 teratas yang relevan (memuat bahan favorit)
      - base    : precision acak = rata-rata relevansi seluruh menu yang lolos (pembanding)
      - ok      : jumlah indikator gizi yang berstatus 'ok' pada rencana dari menu peringkat 1
      - tersaring: jumlah menu yang digugurkan aturan (bukti filter bekerja)
    """
    hasil = []
    for sk in SKENARIO:
        u = {**DEFAULT_USER, **sk["u"]}
        pr = hitung_profil(u)
        _, daftar_waktu, kand = hasil_rekom(menu, u, pr, {})

        tot = aman = 0
        gizi = dev = 0.0
        hit = hit_n = 0
        rel_top = rel_top_n = 0
        base_vals = []
        tersaring = 0
        pilihan = {}

        for w in daftar_waktu:
            k = kand[w["id"]]
            tersaring += k["disaring"]
            for d in k["daftar"][:3]:
                tot += 1
                if audit_aman(d["m"], u, w["tKkal"], pr["target"]):
                    aman += 1
                gizi += d["s"]["gizi"]
                dev += abs(d["m"]["kkal"] - w["tKkal"]) / w["tKkal"]
                if u["suka"]:
                    hit_n += 1
                    if any(b in u["suka"] for b in d["m"]["bahan"]):
                        hit += 1
            if u["suka"] and k["daftar"]:
                for d in k["daftar"]:
                    rel_top_n += 1
                    if any(b in u["suka"] for b in d["m"]["bahan"]):
                        rel_top += 1
                semua = k["semua_lolos"]
                base_vals.append(sum(1 for d in semua if any(b in u["suka"] for b in d["m"]["bahan"])) / len(semua))
            if k["daftar"]:
                d0 = k["daftar"][0]
                pilihan[w["id"]] = {"i": d0["i"], "m": d0["m"], "skor": d0["s"]["total"]}

        t = jumlahkan(pilihan, daftar_waktu)
        rows = evaluasi(t, u, pr) if t["n"] else []

        hasil.append({
            "Skenario": sk["nama"],
            "Jumlah rekomendasi": tot,
            "Kepatuhan (%)": round(aman / tot * 100, 1) if tot else 0,
            "Kecocokan gizi (%)": round(gizi / tot * 100, 1) if tot else 0,
            "Deviasi kalori (%)": round(dev / tot * 100, 1) if tot else 0,
            "Hit preferensi (%)": round(hit / hit_n * 100, 1) if hit_n else None,
            "Precision@5 (%)": round(rel_top / rel_top_n * 100, 1) if rel_top_n else None,
            "Pembanding acak (%)": round(sum(base_vals) / len(base_vals) * 100, 1) if base_vals else None,
            "Indikator sesuai": f"{sum(1 for r in rows if r['st'] == 'ok')}/{len(rows)}",
            "Menu tersaring": tersaring,
        })
    return hasil


# ---------------------------------------------------------------------------
# B. UJI PENERIMAAN PENGGUNA (SUS)
# ---------------------------------------------------------------------------

# Sepuluh pernyataan SUS baku (ganjil = positif, genap = negatif).
SUS = [
    "Saya pikir saya akan sering menggunakan sistem ini.",
    "Saya merasa sistem ini rumit tanpa perlu.",
    "Saya merasa sistem ini mudah digunakan.",
    "Saya perlu bantuan orang teknis untuk dapat menggunakan sistem ini.",
    "Saya merasa fitur-fitur dalam sistem ini terintegrasi dengan baik.",
    "Saya merasa ada terlalu banyak ketidakkonsistenan dalam sistem ini.",
    "Saya membayangkan kebanyakan orang akan belajar menggunakan sistem ini dengan cepat.",
    "Saya merasa sistem ini sangat merepotkan untuk digunakan.",
    "Saya merasa sangat percaya diri menggunakan sistem ini.",
    "Saya perlu belajar banyak hal sebelum dapat menggunakan sistem ini.",
]

# Tiga pertanyaan tambahan khusus aplikasi ini (tidak ikut dihitung dalam skor SUS).
EXTRA = [
    "Penjelasan alasan pada setiap rekomendasi membantu saya memahami pilihan menu.",
    "Rekomendasi menu sesuai dengan selera saya.",
    "Rekomendasi terasa aman untuk kondisi kesehatan saya.",
]


def skor_sus(jawaban):
    """
    Skor SUS 0-100 dari 10 jawaban (skala 1-5).
    Butir ganjil (1,3,5,7,9) dihitung (nilai - 1); butir genap (2,4,6,8,10) dihitung (5 - nilai).
    Jumlahnya dikali 2,5.
    """
    s = 0
    for i, v in enumerate(jawaban):
        s += (v - 1) if i % 2 == 0 else (5 - v)
    return s * 2.5


def interpretasi_sus(x):
    """Kategori kata untuk skor SUS (batas umum: 68 = rata-rata)."""
    if x >= 80.3:
        return "sangat baik"
    if x >= 68:
        return "di atas rata-rata (dapat diterima)"
    if x >= 51:
        return "di bawah rata-rata"
    return "kurang"


def _kolom():
    return (["responden", "waktu"] + [f"Q{i + 1}" for i in range(len(SUS))]
            + [f"T{i + 1}" for i in range(len(EXTRA))] + ["skor_SUS"])


def muat_responden():
    """Baca semua jawaban responden dari CSV (list of dict). Kosong bila belum ada."""
    if not os.path.exists(JALUR_RESPONDEN):
        return []
    with open(JALUR_RESPONDEN, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def simpan_responden(jawaban, extra):
    """
    Simpan satu responden ke data/sus_responden.csv dan kembalikan skor SUS-nya.
    Data anonim: hanya nomor urut responden, waktu, jawaban, dan skor.
    """
    os.makedirs(os.path.dirname(JALUR_RESPONDEN), exist_ok=True)
    ada = os.path.exists(JALUR_RESPONDEN)
    nomor = len(muat_responden()) + 1
    skor = skor_sus(jawaban)
    baris = [f"R{nomor}", datetime.now().strftime("%Y-%m-%d %H:%M")] + list(jawaban) + list(extra) + [skor]
    with open(JALUR_RESPONDEN, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if not ada:
            w.writerow(_kolom())
        w.writerow(baris)
    return skor
