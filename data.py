"""
data.py
=======
Membaca daftar menu dari file data/menu.csv.

Kenapa CSV? Karena saat data TKPI sudah siap, kamu cukup mengganti isi
data/menu.csv (atau menambah baris) TANPA mengubah satu pun kode Python.

Format kolom (satu baris = satu menu, nilai gizi PER PORSI):
    nama, waktu, kkal, protein, lemak, karbo, serat, natrium, gula, harga, rasa, bahan, alergen
Kolom yang berisi banyak nilai (waktu, rasa, bahan, alergen) dipisah titik koma, misalnya: siang;malam
"""

import os
import pandas as pd

FOLDER = os.path.dirname(os.path.abspath(__file__))
JALUR_MENU = os.path.join(FOLDER, "data", "menu.csv")

KOLOM_ANGKA = ["kkal", "protein", "lemak", "karbo", "serat", "natrium", "gula", "harga"]
KOLOM_LIST = ["waktu", "rasa", "bahan", "alergen"]
WAKTU_SAH = {"sarapan", "siang", "malam", "selingan"}


def _ke_list(sel):
    """Ubah teks 'siang;malam' menjadi ['siang', 'malam'] (sel kosong -> list kosong)."""
    if pd.isna(sel) or str(sel).strip() == "":
        return []
    return [x.strip() for x in str(sel).split(";") if x.strip()]


def muat_menu(jalur=JALUR_MENU):
    """
    Baca CSV menjadi list of dict, siap dipakai logika.py.
    Sekaligus memeriksa data supaya kesalahan input ketahuan sejak awal.
    """
    df = pd.read_csv(jalur, encoding="utf-8")

    kurang = [k for k in ["nama"] + KOLOM_ANGKA + KOLOM_LIST if k not in df.columns]
    if kurang:
        raise ValueError(f"Kolom berikut tidak ada di {jalur}: {kurang}")

    for k in KOLOM_ANGKA:
        df[k] = pd.to_numeric(df[k], errors="raise")
    for k in KOLOM_LIST:
        df[k] = df[k].apply(_ke_list)

    menu = df.to_dict(orient="records")
    for m in menu:
        salah = set(m["waktu"]) - WAKTU_SAH
        if salah:
            raise ValueError(f"Waktu makan tidak dikenal pada menu '{m['nama']}': {salah}")
        if m["kkal"] <= 0:
            raise ValueError(f"Kalori harus > 0 pada menu '{m['nama']}'")
    return menu


if __name__ == "__main__":
    daftar = muat_menu()
    print(f"{len(daftar)} menu berhasil dibaca. Contoh:")
    print(daftar[0])
