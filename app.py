"""
app.py
======
Antarmuka web (Streamlit). File ini hanya mengatur TAMPILAN dan alur klik;
semua perhitungan dipanggil dari logika.py dan evaluasi.py.

Cara menjalankan (di terminal VS Code, dalam folder proyek):
    streamlit run app.py

Catatan penting tentang Streamlit: setiap kali pengguna menekan tombol atau
mengubah isian, seluruh file ini DIJALANKAN ULANG dari atas. Karena itu data yang
harus diingat (profil, menu terpilih, bobot belajar) disimpan di st.session_state.
"""

import json
import os

import pandas as pd
import streamlit as st

from data import muat_menu
from evaluasi import (
    EXTRA, SUS, interpretasi_sus, jalankan_uji, muat_responden, simpan_responden,
)
from logika import (
    DEFAULT_USER, NAMA_WAKTU, alasan, beri_umpan, evaluasi, hasil_rekom,
    hitung_profil, jumlahkan, skor_menu, status_imt,
)

FOLDER = os.path.dirname(os.path.abspath(__file__))
JALUR_BOBOT = os.path.join(FOLDER, "data", "bobot.json")

st.set_page_config(page_title="Menu Sehat Personal", page_icon="🥗", layout="wide")


# ---------------------------------------------------------------------------
# 1. DATA DAN STATE
# ---------------------------------------------------------------------------

@st.cache_resource
def ambil_menu():
    """Baca menu.csv sekali saja lalu simpan di memori (tidak dibaca ulang tiap klik)."""
    return muat_menu()


def muat_bobot():
    """Bobot hasil belajar dari umpan balik disimpan di data/bobot.json agar tidak hilang."""
    if os.path.exists(JALUR_BOBOT):
        try:
            with open(JALUR_BOBOT, encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError):
            return {}
    return {}


def simpan_bobot(bobot):
    os.makedirs(os.path.dirname(JALUR_BOBOT), exist_ok=True)
    with open(JALUR_BOBOT, "w", encoding="utf-8") as f:
        json.dump(bobot, f, ensure_ascii=False, indent=2)


MENU = ambil_menu()
ss = st.session_state
ss.setdefault("user", None)        # profil yang sudah disimpan
ss.setdefault("profil", None)      # hasil hitung IMT, BMR, TDEE, target
ss.setdefault("pilihan", {})       # menu yang dipilih per waktu makan
ss.setdefault("bobot", muat_bobot())
ss.setdefault("hasil_uji", None)

IKON = {"ok": "✅", "warn": "⚠️", "bad": "❌"}


# ---------------------------------------------------------------------------
# 2. FUNGSI PEMICU TOMBOL (callback)
# ---------------------------------------------------------------------------

def aksi_pilih(waktu, i, m, skor):
    """Simpan menu yang dipilih pengguna untuk satu waktu makan."""
    ss.pilihan[waktu] = {"i": i, "m": m, "skor": skor}


def aksi_umpan(i, arah):
    """Catat 'Suka' (+1) atau 'Kurang suka' (-1), simpan, lalu urutan otomatis berubah."""
    beri_umpan(ss.bobot, MENU[i], arah)
    simpan_bobot(ss.bobot)


def aksi_reset_bobot():
    ss.bobot = {}
    simpan_bobot({})


def fmt(x):
    """Tampilkan angka tanpa nol berlebih: 5.0 -> 5, 1.5 -> 1.5."""
    return f"{x:g}"


# ---------------------------------------------------------------------------
# 3. JUDUL
# ---------------------------------------------------------------------------

st.title("🥗 Menu Sehat Personal")
st.caption(
    "Sistem rekomendasi makanan sehat berbasis AI yang disesuaikan dengan pola makan, kondisi kesehatan, "
    "dan preferensi. Ini alat bantu, bukan pengganti konsultasi dokter atau ahli gizi."
)

tab_profil, tab_rekom, tab_rencana, tab_eval = st.tabs(
    ["1. Profil", "2. Rekomendasi", "3. Rencana makan", "4. Evaluasi sistem"]
)


# ---------------------------------------------------------------------------
# 4. TAB PROFIL
# ---------------------------------------------------------------------------

with tab_profil:
    u0 = ss.user or DEFAULT_USER
    st.subheader("Profil kamu")
    st.caption("Data hanya diproses di komputer ini dan tidak dikirim ke mana pun.")

    TUJUAN = {-500: "Menurunkan berat badan", 0: "Menjaga berat badan", 300: "Menaikkan berat badan"}
    AKTIF = {
        1.2: "Jarang bergerak (duduk seharian)",
        1.375: "Ringan (olahraga 1-3 kali/minggu)",
        1.55: "Sedang (olahraga 3-5 kali/minggu)",
        1.725: "Berat (olahraga hampir tiap hari)",
    }
    FREQ = {2: "2 kali", 3: "3 kali", 4: "3 kali + selingan"}
    ANGGARAN = {0: "Tidak dibatasi", 15: "Sampai Rp15.000", 25: "Sampai Rp25.000", 40: "Sampai Rp40.000"}
    WAKTU_PIL = list(NAMA_WAKTU.keys())

    with st.form("form_profil"):
        st.markdown("**Data tubuh**")
        c1, c2, c3 = st.columns(3)
        umur = c1.number_input("Umur (tahun)", 18, 90, int(u0["umur"]))
        tb = c2.number_input("Tinggi (cm)", 120, 220, int(u0["tb"]))
        bb = c3.number_input("Berat (kg)", 30, 200, int(u0["bb"]))
        c4, c5 = st.columns(2)
        jk = c4.selectbox("Jenis kelamin", ["L", "P"], index=["L", "P"].index(u0["jk"]),
                          format_func=lambda x: "Laki-laki" if x == "L" else "Perempuan")
        tujuan = c5.selectbox("Tujuan", list(TUJUAN), index=list(TUJUAN).index(u0["tujuan"]),
                              format_func=lambda x: TUJUAN[x])
        aktif = st.selectbox("Aktivitas harian", list(AKTIF), index=list(AKTIF).index(u0["aktif"]),
                             format_func=lambda x: AKTIF[x])

        st.markdown("**Kondisi kesehatan**")
        kondisi = st.multiselect("Kondisi yang kamu miliki", ["hipertensi", "diabetes", "pradiabetes"],
                                 default=u0["kondisi"], format_func=str.capitalize)
        alergi = st.multiselect("Alergi bahan pangan", ["seafood", "kacang", "telur", "susu"],
                                default=u0["alergi"], format_func=str.capitalize)

        st.markdown("**Pola makan harian**")
        c6, c7, c8 = st.columns(3)
        freq = c6.selectbox("Frekuensi makan per hari", list(FREQ), index=list(FREQ).index(u0["freq"]),
                            format_func=lambda x: FREQ[x])
        sayur_buah = c7.number_input("Sayur dan buah (porsi/hari)", 0, 15, int(u0["sayur_buah"]))
        manis = c8.number_input("Minuman manis (gelas/hari)", 0, 10, int(u0["manis"]))
        sudah_kkal = st.number_input("Kalori yang sudah kamu makan hari ini (kkal)", 0, 5000, int(u0["sudah_kkal"]),
                                     help="Isi 0 bila belum makan. Sisa target dibagi ke waktu makan yang tersisa.")
        sudah = st.multiselect("Waktu makan yang sudah lewat hari ini", WAKTU_PIL, default=u0["sudah"],
                               format_func=lambda x: NAMA_WAKTU[x])

        st.markdown("**Preferensi**")
        rasa = st.multiselect("Selera rasa", ["gurih", "manis", "pedas", "segar"], default=u0["rasa"],
                              format_func=str.capitalize)
        suka = st.multiselect("Bahan yang kamu suka",
                              ["ayam", "ikan", "telur", "tempe", "tahu", "sayur", "buah", "daging", "udang"],
                              default=u0["suka"], format_func=str.capitalize)
        pantangan = st.multiselect("Pantangan (keyakinan, budaya, atau pilihan pribadi)",
                                   ["daging", "ayam", "ikan", "udang"], default=u0["pantangan"],
                                   format_func=str.capitalize)
        anggaran = st.selectbox("Anggaran per porsi", list(ANGGARAN), index=list(ANGGARAN).index(u0["anggaran"]),
                                format_func=lambda x: ANGGARAN[x])

        kirim = st.form_submit_button("Simpan dan lihat rekomendasi", type="primary")

    if kirim:
        ss.user = {
            "umur": umur, "jk": jk, "tb": tb, "bb": bb, "aktif": aktif, "tujuan": tujuan,
            "kondisi": kondisi, "alergi": alergi, "pantangan": pantangan,
            "suka": suka, "rasa": rasa, "anggaran": anggaran,
            "freq": freq, "sayur_buah": sayur_buah, "manis": manis,
            "sudah_kkal": sudah_kkal, "sudah": sudah,
        }
        ss.profil = hitung_profil(ss.user)
        ss.pilihan = {}
        st.success("Profil tersimpan. Buka tab **2. Rekomendasi**.")

    if ss.profil:
        p = ss.profil
        st.markdown("**Kebutuhan harianmu**")
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("IMT", f"{p['imt']:.1f}", status_imt(p["imt"]), delta_color="off")
        m2.metric("BMR", f"{p['bmr']} kkal")
        m3.metric("TDEE", f"{p['tdee']} kkal")
        m4.metric("Target harian", f"{p['target']} kkal")


# ---------------------------------------------------------------------------
# 5. TAB REKOMENDASI
# ---------------------------------------------------------------------------

with tab_rekom:
    if not ss.user:
        st.info("Isi profil dulu di tab **1. Profil**.")
    else:
        pool, daftar_waktu, kand = hasil_rekom(MENU, ss.user, ss.profil, ss.bobot)
        if not daftar_waktu or pool <= 0:
            st.warning("Tidak ada sisa kalori atau waktu makan yang perlu direkomendasikan. "
                       "Ubah isian kalori atau waktu makan yang sudah lewat di tab Profil.")
        else:
            st.subheader("Rekomendasi menu")
            st.caption(f"Sisa target hari ini {pool} kkal. Tekan **Pilih** untuk menyusun rencana makan, "
                       "atau **Suka / Kurang suka** agar sistem belajar dari seleramu.")

            for w in daftar_waktu:
                k = kand[w["id"]]
                st.markdown(f"### {w['nama']}  ·  jatah sekitar {round(w['tKkal'])} kkal")
                st.caption(f"{k['disaring']} menu digugurkan aturan kesehatan, alergi, pantangan, atau anggaran.")

                daftar = list(k["daftar"])
                dipilih = ss.pilihan.get(w["id"])
                # Jaga agar menu yang sudah dipilih tetap tampil walau turun dari 5 teratas.
                if dipilih and all(d["i"] != dipilih["i"] for d in daftar):
                    daftar.append({"i": dipilih["i"], "m": dipilih["m"],
                                   "s": skor_menu(dipilih["m"], ss.user, k["tKkal"], ss.bobot)})

                if not daftar:
                    st.error("Tidak ada menu yang aman untuk kombinasi profilmu pada waktu makan ini. "
                             "Coba longgarkan anggaran atau pantangan.")
                    continue

                for d in daftar:
                    m, s, i = d["m"], d["s"], d["i"]
                    terpilih = bool(dipilih) and dipilih["i"] == i
                    with st.container(border=True):
                        a, b = st.columns([4, 1])
                        porsi = f" (porsi ×{fmt(m['mult'])})" if m["mult"] != 1 else ""
                        a.markdown(f"**{m['nama']}**{porsi}" + ("  ✅ *dipilih*" if terpilih else ""))
                        b.markdown(f"Skor **{s['total'] * 100:.0f}**/100")
                        st.progress(float(s["total"]))
                        st.caption(
                            f"{fmt(m['kkal'])} kkal · Protein {fmt(m['protein'])} g · Lemak {fmt(m['lemak'])} g · "
                            f"Karbo {fmt(m['karbo'])} g · Serat {fmt(m['serat'])} g · "
                            f"Natrium {fmt(m['natrium'])} mg · Gula {fmt(m['gula'])} g · Rp{fmt(m['harga'])}.000"
                        )
                        for teks in alasan(m, ss.user, s):
                            st.markdown(f"- {teks}")
                        c1, c2, c3 = st.columns(3)
                        c1.button("Pilih menu ini", key=f"pilih_{w['id']}_{i}", on_click=aksi_pilih,
                                  args=(w["id"], i, m, s["total"]), disabled=terpilih)
                        c2.button("👍 Suka", key=f"suka_{w['id']}_{i}", on_click=aksi_umpan, args=(i, +1))
                        c3.button("👎 Kurang suka", key=f"kurang_{w['id']}_{i}", on_click=aksi_umpan, args=(i, -1))

            if ss.bobot:
                st.caption(f"Sistem sudah belajar dari umpan balikmu ({len(ss.bobot)} catatan bobot).")
                st.button("Hapus hasil belajar", on_click=aksi_reset_bobot)


# ---------------------------------------------------------------------------
# 6. TAB RENCANA
# ---------------------------------------------------------------------------

with tab_rencana:
    if not ss.user:
        st.info("Isi profil dulu di tab **1. Profil**.")
    elif not ss.pilihan:
        st.info("Belum ada menu yang dipilih. Pilih satu menu per waktu makan di tab **2. Rekomendasi**.")
    else:
        pool, daftar_waktu, _ = hasil_rekom(MENU, ss.user, ss.profil, ss.bobot)
        pilihan = {k: v for k, v in ss.pilihan.items() if any(w["id"] == k for w in daftar_waktu)}
        st.subheader("Rencana makanmu")
        baris = []
        for w in daftar_waktu:
            if w["id"] in pilihan:
                m = pilihan[w["id"]]["m"]
                baris.append({"Waktu": w["nama"], "Menu": m["nama"], "Porsi": f"×{fmt(m['mult'])}",
                              "kkal": m["kkal"], "Protein (g)": m["protein"], "Lemak (g)": m["lemak"],
                              "Karbo (g)": m["karbo"], "Serat (g)": m["serat"],
                              "Natrium (mg)": m["natrium"], "Gula (g)": m["gula"], "Harga (rb)": m["harga"]})
        df = pd.DataFrame(baris)
        st.dataframe(df, hide_index=True, width="stretch")

        t = jumlahkan(pilihan, daftar_waktu)
        if t["n"]:
            st.markdown(f"**Evaluasi gizi terhadap target** ({t['n']} dari {len(daftar_waktu)} waktu makan terisi)")
            rows = evaluasi(t, ss.user, ss.profil)
            tabel = pd.DataFrame([{"": IKON[r["st"]], "Indikator": r["nama"], "Nilai": r["label"],
                                   "Saran": r["pesan"]} for r in rows])
            st.dataframe(tabel, hide_index=True, width="stretch")
            n_ok = sum(1 for r in rows if r["st"] == "ok")
            st.caption(f"{n_ok} dari {len(rows)} indikator sesuai target.")
            st.download_button("Unduh rencana (CSV)", df.to_csv(index=False).encode("utf-8"),
                               file_name="rencana_makan.csv", mime="text/csv")


# ---------------------------------------------------------------------------
# 7. TAB EVALUASI (bahan Bab IV)
# ---------------------------------------------------------------------------

with tab_eval:
    st.subheader("Evaluasi sistem")
    st.caption("Halaman ini menghasilkan angka untuk Bab IV: uji algoritma pada skenario pengguna "
               "dan uji penerimaan pengguna (SUS).")

    st.markdown("### A. Uji performa algoritma")
    st.caption(
        "Kepatuhan diaudit dengan fungsi terpisah dari filter (batas harian proporsional), jadi bukan pengulangan aturan yang sama. "
        "Precision@5 dibandingkan dengan pembanding acak untuk melihat apakah pemeringkatan memberi manfaat."
    )
    if st.button("Jalankan uji skenario"):
        ss.hasil_uji = pd.DataFrame(jalankan_uji(MENU))
    if ss.hasil_uji is not None:
        st.dataframe(ss.hasil_uji, hide_index=True, width="stretch")
        st.download_button("Unduh hasil uji (CSV)", ss.hasil_uji.to_csv(index=False).encode("utf-8"),
                           file_name="hasil_uji_skenario.csv", mime="text/csv")

    st.markdown("### B. Uji penerimaan pengguna (SUS)")
    st.caption("Responden mencoba sistem lebih dulu, lalu mengisi 10 pernyataan SUS dan 3 pertanyaan tambahan. "
               "Skala: 1 = sangat tidak setuju, 5 = sangat setuju.")
    with st.form("form_sus", clear_on_submit=True):
        jawab = []
        for i, q in enumerate(SUS):
            jawab.append(st.radio(f"{i + 1}. {q}", [1, 2, 3, 4, 5], index=None, horizontal=True, key=f"sus_{i}"))
        st.markdown("**Pertanyaan tambahan**")
        ekstra = []
        for i, q in enumerate(EXTRA):
            ekstra.append(st.radio(f"T{i + 1}. {q}", [1, 2, 3, 4, 5], index=None, horizontal=True, key=f"ex_{i}"))
        kirim_sus = st.form_submit_button("Kirim jawaban", type="primary")

    if kirim_sus:
        if None in jawab or None in ekstra:
            st.error("Masih ada pernyataan yang belum dijawab.")
        else:
            skor = simpan_responden(jawab, ekstra)
            st.success(f"Jawaban tersimpan. Skor SUS responden ini: {skor:.1f} ({interpretasi_sus(skor)}).")

    resp = muat_responden()
    if resp:
        skor_semua = [float(r["skor_SUS"]) for r in resp]
        rata = sum(skor_semua) / len(skor_semua)
        c1, c2, c3 = st.columns(3)
        c1.metric("Jumlah responden", len(resp))
        c2.metric("Rata-rata skor SUS", f"{rata:.1f}")
        c3.metric("Kategori", interpretasi_sus(rata))
        rata_extra = [sum(float(r[f"T{j + 1}"]) for r in resp) / len(resp) for j in range(len(EXTRA))]
        st.dataframe(pd.DataFrame({"Pertanyaan tambahan": EXTRA, "Rata-rata (1-5)": [round(x, 2) for x in rata_extra]}),
                     hide_index=True, width="stretch")
        st.download_button("Unduh data responden (CSV)", pd.DataFrame(resp).to_csv(index=False).encode("utf-8"),
                           file_name="sus_responden.csv", mime="text/csv")
