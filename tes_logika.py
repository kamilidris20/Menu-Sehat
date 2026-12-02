"""
tes_logika.py
=============
Uji cepat TANPA tampilan web. Jalankan di terminal:
    python tes_logika.py
Jika semua baris berakhir "LULUS", logika perhitungan berjalan benar.
"""

from data import muat_menu
from logika import DEFAULT_USER, hitung_profil, hasil_rekom, bulatkan
from evaluasi import skor_sus, jalankan_uji

menu = muat_menu()
print(f"[1] Menu terbaca: {len(menu)} menu ... LULUS")

# --- Hitung manual: pria 30 th, 165 cm, 65 kg, aktivitas ringan (1,375)
#     BMR = 10*65 + 6,25*165 - 5*30 + 5 = 1536,25  -> 1536
#     TDEE = 1536,25 * 1,375 = 2112,3 -> 2112
p = hitung_profil(DEFAULT_USER)
assert p["bmr"] == 1536 and p["tdee"] == 2112 and p["target"] == 2112, p
print(f"[2] BMR {p['bmr']}, TDEE {p['tdee']}, target {p['target']} sesuai hitungan manual ... LULUS")

# --- Aturan hipertensi: tidak boleh ada menu bernatrium > 700 mg (selingan 150 mg)
u = {**DEFAULT_USER, "kondisi": ["hipertensi"]}
_, wk, kand = hasil_rekom(menu, u, hitung_profil(u), {})
for w in wk:
    batas = 150 if w["id"] == "selingan" else 700
    assert all(d["m"]["natrium"] <= batas for d in kand[w["id"]]["daftar"]), w["id"]
print("[3] Hipertensi: tidak ada rekomendasi dengan natrium di atas batas ... LULUS")

# --- Alergi: menu berisi alergen harus gugur
u = {**DEFAULT_USER, "alergi": ["telur", "susu"]}
_, wk, kand = hasil_rekom(menu, u, hitung_profil(u), {})
for w in wk:
    for d in kand[w["id"]]["daftar"]:
        assert not set(d["m"]["alergen"]) & {"telur", "susu"}
print("[4] Alergi telur dan susu: tidak ada menu mengandung alergen ... LULUS")

# --- SUS: jawaban 4 pada butir ganjil dan 2 pada butir genap -> skor 75
assert skor_sus([4, 2] * 5) == 75.0
print("[5] Skor SUS dihitung benar (contoh 75) ... LULUS")

# --- Pembulatan setengah ke atas seperti JavaScript
assert bulatkan(2.5) == 3 and bulatkan(0.5) == 1
print("[6] Pembulatan setengah ke atas ... LULUS")

print("\n[7] Hasil uji enam skenario:")
for baris in jalankan_uji(menu):
    print("   ", baris["Skenario"], "| patuh", baris["Kepatuhan (%)"], "% | p@5", baris["Precision@5 (%)"],
          "% | acak", baris["Pembanding acak (%)"], "%")
print("\nSelesai.")
