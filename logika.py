"""
logika.py
=========
Otak sistem rekomendasi. Tidak ada kode tampilan di sini, hanya perhitungan.
Dipisah dari app.py supaya mudah diuji dan dijelaskan di skripsi.

Alur besar (sesuai Bab III):
    profil pengguna -> hitung kebutuhan energi -> bagi ke waktu makan
    -> saring menu dengan aturan gizi -> beri skor -> urutkan -> tampilkan 5 teratas
"""

import math

# ---------------------------------------------------------------------------
# 1. KONSTANTA
# ---------------------------------------------------------------------------

# Pembagian kalori harian ke tiap waktu makan (total = 1 atau 100%).
BASE = {"sarapan": 0.25, "siang": 0.35, "malam": 0.30, "selingan": 0.10}

# Nama tampilan tiap waktu makan.
NAMA_WAKTU = {
    "sarapan": "Sarapan",
    "siang": "Makan siang",
    "malam": "Makan malam",
    "selingan": "Selingan",
}

# Batas harian umum: natrium 2000 mg (setara 5 g garam), gula 50 g, lemak 67 g.
# CATATAN: angka ini perlu kamu sitasi di skripsi (misalnya WHO 2012 untuk natrium).
BATAS = {"na": 2000, "g": 50, "l": 67}

# Pilihan ukuran porsi yang boleh dipakai sistem (0,75x sampai 1,5x porsi standar).
KELIPATAN = [0.75, 1, 1.25, 1.5]

# Isi awal profil pengguna sebelum form diisi.
DEFAULT_USER = {
    "umur": 30, "jk": "L", "tb": 165, "bb": 65,
    "aktif": 1.375, "tujuan": 0,
    "kondisi": [], "alergi": [], "pantangan": [],
    "suka": [], "rasa": [], "anggaran": 0,
    "freq": 4, "sayur_buah": 3, "manis": 1,
    "sudah_kkal": 0, "sudah": [],
}


# ---------------------------------------------------------------------------
# 2. ALAT BANTU KECIL
# ---------------------------------------------------------------------------

def bulatkan(x, desimal=0):
    """
    Pembulatan 'setengah ke atas' seperti Math.round di JavaScript.
    Python bawaan (round) membulatkan 2,5 menjadi 2; fungsi ini membuatnya 3.
    Dipakai agar hasil versi Python sama persis dengan versi HTML.
    """
    faktor = 10 ** desimal
    hasil = math.floor(x * faktor + 0.5) / faktor
    return int(hasil) if desimal == 0 else hasil


def ketat_gula(u):
    """True jika pengguna diabetes atau pradiabetes (karbohidrat dan gula dijaga lebih ketat)."""
    return "diabetes" in u["kondisi"] or "pradiabetes" in u["kondisi"]


def status_imt(imt):
    """Kategori IMT: kurang (<18,5), normal (<25), kelebihan (<30), obesitas."""
    if imt < 18.5:
        return "berat badan kurang"
    if imt < 25:
        return "normal"
    if imt < 30:
        return "kelebihan berat badan"
    return "obesitas"


# ---------------------------------------------------------------------------
# 3. PROFIL: IMT, BMR, TDEE, TARGET KALORI
# ---------------------------------------------------------------------------

def hitung_profil(u):
    """
    Hitung IMT, BMR (Mifflin-St Jeor), TDEE, dan target kalori harian.

    IMT    = BB / (TB dalam meter)^2
    BMR    = 10*BB + 6,25*TB - 5*umur + 5 (pria) atau -161 (wanita)
    TDEE   = BMR x faktor aktivitas
    Target = TDEE + penyesuaian tujuan (-500 turun, 0 jaga, +300 naik),
             dengan batas bawah 1500 kkal (pria) / 1200 kkal (wanita) demi keamanan.
    """
    imt = u["bb"] / ((u["tb"] / 100) ** 2)
    bmr = 10 * u["bb"] + 6.25 * u["tb"] - 5 * u["umur"] + (5 if u["jk"] == "L" else -161)
    tdee = bmr * u["aktif"]
    minimal = 1500 if u["jk"] == "L" else 1200
    return {
        "imt": imt,
        "bmr": bulatkan(bmr),
        "tdee": bulatkan(tdee),
        "target": bulatkan(max(minimal, tdee + u["tujuan"])),
    }


def waktu_aktif(u, profil):
    """
    Tentukan waktu makan yang masih perlu direkomendasikan.

    - Frekuensi 2x  -> siang, malam
    - Frekuensi 3x  -> sarapan, siang, malam
    - Frekuensi 4x  -> ditambah selingan
    Waktu yang sudah lewat (u["sudah"]) dibuang. Sisa kalori hari ini
    (target - kalori yang sudah dimakan) dibagi ke waktu tersisa sesuai proporsi BASE.
    """
    if u["freq"] == 2:
        ids = ["siang", "malam"]
    elif u["freq"] == 3:
        ids = ["sarapan", "siang", "malam"]
    else:
        ids = ["sarapan", "siang", "malam", "selingan"]
    ids = [i for i in ids if i not in u["sudah"]]

    pool = max(0, profil["target"] - u["sudah_kkal"])
    total_bobot = sum(BASE[i] for i in ids)
    daftar = [
        {"id": i, "nama": NAMA_WAKTU[i], "tKkal": (pool * BASE[i] / total_bobot) if total_bobot else 0}
        for i in ids
    ]
    return pool, daftar


# ---------------------------------------------------------------------------
# 4. ATURAN KESEHATAN (filter keras / rule-based)
# ---------------------------------------------------------------------------

def lolos_aturan(m, u, waktu, t_kkal):
    """
    Cek apakah sebuah menu AMAN untuk pengguna. Jika melanggar satu saja, menu gugur.

    Urutan pemeriksaan:
    1. Mengandung alergen yang dimiliki pengguna
    2. Mengandung bahan yang dipantang
    3. Harga melebihi anggaran
    4. Hipertensi : natrium > 700 mg per waktu makan (150 mg untuk selingan)
    5. Diabetes   : gula > 10 g atau karbohidrat > 65 g (selingan: 30 g)
    6. Pradiabetes: gula > 12 g atau karbohidrat > 70 g (selingan: 35 g)
    7. Kalori menu lebih dari 140% target waktu makan
    """
    if any(a in u["alergi"] for a in m["alergen"]):
        return False
    if any(b in u["pantangan"] for b in m["bahan"]):
        return False
    if u["anggaran"] > 0 and m["harga"] > u["anggaran"]:
        return False

    selingan = waktu == "selingan"
    if "hipertensi" in u["kondisi"] and m["natrium"] > (150 if selingan else 700):
        return False
    if "diabetes" in u["kondisi"]:
        if m["gula"] > 10:
            return False
        if m["karbo"] > (30 if selingan else 65):
            return False
    if "pradiabetes" in u["kondisi"]:
        if m["gula"] > 12:
            return False
        if m["karbo"] > (35 if selingan else 70):
            return False

    if m["kkal"] > t_kkal * 1.4:
        return False
    return True


# ---------------------------------------------------------------------------
# 5. SKOR REKOMENDASI (content-based filtering + preferensi)
# ---------------------------------------------------------------------------

def target_gizi(kkal, ketat):
    """
    Target gizi satu waktu makan, dalam urutan [kkal, protein, lemak, karbo, serat].

    Protein 20% energi; karbohidrat 55% (45% bila perlu jaga gula darah);
    sisanya lemak; serat 14 g per 1000 kkal.
    Gram dihitung dari energi: protein & karbo 4 kkal/g, lemak 9 kkal/g.
    """
    p_karbo = 0.45 if ketat else 0.55
    p_protein = 0.20
    p_lemak = 1 - p_karbo - p_protein
    return [
        kkal,
        kkal * p_protein / 4,
        kkal * p_lemak / 9,
        kkal * p_karbo / 4,
        kkal / 1000 * 14,
    ]


def cosine(a, b):
    """
    Cosine similarity dua vektor: (a . b) / (|a| x |b|).
    Nilai 1 berarti arah/pola kedua vektor sama persis.
    """
    d = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    return d / (na * nb)


def skor_menu(m, u, t_kkal, bobot):
    """
    Skor hibrida 0..1 untuk satu menu.

        skor = 0,6 x kecocokan gizi + 0,4 x preferensi + penyesuaian pola makan

    Kecocokan gizi  = cosine( [menu / target] , [1,1,1,1,1] ) x kedekatan kalori
        -> bernilai tinggi bila perbandingan tiap zat terhadap targetnya merata
           dan kalori menu dekat dengan jatah waktu makan.
    Preferensi      = 50% bahan favorit + 20% selera rasa + 30% bobot hasil belajar
    Penyesuaian     = +0,03 bila kurang sayur/buah dan menu tinggi serat;
                      -0,05 bila sering minuman manis dan menu bergula > 10 g.
    """
    t = target_gizi(t_kkal, ketat_gula(u))
    nilai = [m["kkal"], m["protein"], m["lemak"], m["karbo"], m["serat"]]
    rasio = [v / tt for v, tt in zip(nilai, t)]
    gizi = cosine(rasio, [1, 1, 1, 1, 1]) * max(0, 1 - abs(m["kkal"] - t_kkal) / t_kkal)

    def cocok(daftar_menu, pilihan):
        # Jika pengguna tidak memilih apa pun, nilai netral 0,5.
        if not pilihan:
            return 0.5
        irisan = sum(1 for x in daftar_menu if x in pilihan)
        return min(1, irisan / len(pilihan) * 2)

    bahan_match = cocok(m["bahan"], u["suka"])
    rasa_match = cocok(m["rasa"], u["rasa"])

    # Bobot hasil belajar dari umpan balik "Suka" / "Kurang suka".
    jumlah = (
        sum(bobot.get("b:" + b, 0) for b in m["bahan"])
        + sum(bobot.get("r:" + r, 0) for r in m["rasa"])
        + bobot.get("m:" + m["nama"], 0)
    )
    belajar = 0.5 + 0.5 * math.tanh(jumlah)  # dipetakan ke rentang 0..1
    pref = 0.5 * bahan_match + 0.2 * rasa_match + 0.3 * belajar

    adj = 0.0
    if u["sayur_buah"] < 5 and m["serat"] >= 5:
        adj += 0.03
    if u["manis"] >= 2 and m["gula"] > 10:
        adj -= 0.05

    total = max(0, min(1, 0.6 * gizi + 0.4 * pref + adj))
    return {"total": total, "gizi": gizi, "pref": pref, "belajar": belajar}


def alasan(m, u, s):
    """Susun maksimal 4 alasan singkat mengapa menu ini direkomendasikan."""
    a = []
    if "hipertensi" in u["kondisi"]:
        a.append(f"Natrium {m['natrium']:g} mg, di bawah batas hipertensi")
    if ketat_gula(u):
        a.append(f"Gula {m['gula']:g} g dan karbohidrat {m['karbo']:g} g, dalam batas yang dijaga")
    fav = [b for b in m["bahan"] if b in u["suka"]]
    if fav:
        a.append("Bahan favoritmu: " + ", ".join(fav))
    rs = [r for r in m["rasa"] if r in u["rasa"]]
    if rs:
        a.append("Sesuai selera rasa " + " dan ".join(rs))
    if s["belajar"] > 0.58:
        a.append("Cocok dengan umpan balik yang kamu berikan")
    if u["sayur_buah"] < 5 and m["serat"] >= 5:
        a.append(f"Serat {m['serat']:g} g membantu melengkapi asupan sayur dan buahmu")
    elif m["serat"] >= 5:
        a.append(f"Tinggi serat ({m['serat']:g} g)")
    if u["anggaran"] > 0:
        a.append(f"Harga sekitar Rp{m['harga']:g}.000, sesuai anggaran")
    if s["gizi"] > 0.85:
        a.append("Komposisi gizi seimbang untuk targetmu")
    return a[:4]


# ---------------------------------------------------------------------------
# 6. UKURAN PORSI
# ---------------------------------------------------------------------------

def skala_porsi(m, t_kkal):
    """
    Pilih kelipatan porsi (0,75 / 1 / 1,25 / 1,5) yang kalorinya paling dekat
    dengan jatah waktu makan, lalu kalikan semua nilai gizi dan harga dengan kelipatan itu.
    Menu asli tidak diubah; fungsi ini mengembalikan salinan.
    """
    mult, terbaik = 1, float("inf")
    for x in KELIPATAN:
        selisih = abs(m["kkal"] * x - t_kkal)
        if selisih < terbaik:
            terbaik, mult = selisih, x

    def r(v):
        return bulatkan(v * mult, 1)

    baru = dict(m)  # salinan, jadi data aslinya aman
    baru.update(
        mult=mult,
        kkal=bulatkan(m["kkal"] * mult),
        protein=r(m["protein"]), lemak=r(m["lemak"]), karbo=r(m["karbo"]), serat=r(m["serat"]),
        natrium=bulatkan(m["natrium"] * mult), gula=r(m["gula"]), harga=bulatkan(m["harga"] * mult),
    )
    return baru


# ---------------------------------------------------------------------------
# 7. MESIN REKOMENDASI
# ---------------------------------------------------------------------------

def hasil_rekom(menu, u, profil, bobot):
    """
    Mesin utama. Untuk setiap waktu makan aktif:
        1. ambil menu yang cocok untuk waktu itu,
        2. sesuaikan ukuran porsinya,
        3. saring dengan aturan kesehatan,
        4. beri skor, urutkan dari tertinggi, ambil 5 teratas.

    Mengembalikan (pool, daftar_waktu, kandidat) dengan
    kandidat[id_waktu] = {"daftar": [{"i", "m", "s"}], "disaring": jumlah_gugur, "tKkal": jatah}
    """
    pool, daftar_waktu = waktu_aktif(u, profil)
    kand = {}
    for w in daftar_waktu:
        semua = [
            {"i": i, "m": skala_porsi(m, w["tKkal"])}
            for i, m in enumerate(menu)
            if w["id"] in m["waktu"]
        ]
        lolos = [x for x in semua if w["tKkal"] > 0 and lolos_aturan(x["m"], u, w["id"], w["tKkal"])]
        daftar = [{"i": x["i"], "m": x["m"], "s": skor_menu(x["m"], u, w["tKkal"], bobot)} for x in lolos]
        daftar.sort(key=lambda d: -d["s"]["total"])  # sort Python stabil, sama seperti JS
        kand[w["id"]] = {"daftar": daftar[:5], "disaring": len(semua) - len(lolos), "tKkal": w["tKkal"],
                         "semua_lolos": daftar}
    return pool, daftar_waktu, kand


def beri_umpan(bobot, menu_item, arah):
    """
    Umpan balik pengguna. arah = +1 (Suka) atau -1 (Kurang suka).
    Bobot bahan dan rasa naik/turun setengah langkah, bobot menu itu satu langkah penuh.
    Langkah: +0,3 untuk suka, -0,4 untuk kurang suka (tidak suka dihukum sedikit lebih kuat).
    """
    d = 0.3 if arah > 0 else -0.4
    for b in menu_item["bahan"]:
        bobot["b:" + b] = bobot.get("b:" + b, 0) + d / 2
    for r in menu_item["rasa"]:
        bobot["r:" + r] = bobot.get("r:" + r, 0) + d / 2
    bobot["m:" + menu_item["nama"]] = bobot.get("m:" + menu_item["nama"], 0) + d
    return bobot


# ---------------------------------------------------------------------------
# 8. RENCANA HARIAN: JUMLAH DAN EVALUASI GIZI
# ---------------------------------------------------------------------------

def jumlahkan(pilihan, daftar_waktu):
    """Jumlahkan gizi semua menu yang dipilih pengguna beserta total target kalorinya."""
    t = {k: 0 for k in ["kkal", "protein", "lemak", "karbo", "serat", "natrium", "gula", "tTarget", "skor", "n"]}
    for w in daftar_waktu:
        pk = pilihan.get(w["id"])
        if not pk:
            continue
        m = pk["m"]
        for k in ["kkal", "protein", "lemak", "karbo", "serat", "natrium", "gula"]:
            t[k] += m[k]
        t["tTarget"] += w["tKkal"]
        t["skor"] += pk["skor"]
        t["n"] += 1
    return t


def evaluasi(t, u, profil):
    """
    Bandingkan total gizi rencana dengan target. Tiap indikator diberi status:
    'ok' (sesuai), 'warn' (hampir), atau 'bad' (di luar batas).

    - rentang(): nilai harus berada dalam rentang tertentu terhadap target (kalori, protein, karbo)
    - batas()  : nilai tidak boleh melewati maksimum (lemak, natrium, gula)
    - serat    : minimal sesuai target
    Batas maksimum diskalakan dengan f = (kalori target yang tercakup) / (target harian).
    """
    tg = target_gizi(t["tTarget"], ketat_gula(u))
    f = t["tTarget"] / profil["target"]
    rows = []

    def rentang(nama, nilai, target, unit, lo, hi, p_lo, p_hi):
        r = nilai / target
        if lo <= r <= hi:
            st = "ok"
        elif lo * 0.85 <= r <= hi * 1.15:
            st = "warn"
        else:
            st = "bad"
        rows.append({"nama": nama, "label": f"{bulatkan(nilai)} / {bulatkan(target)} {unit}",
                     "rasio": r, "st": st, "pesan": "" if st == "ok" else (p_lo if r < lo else p_hi)})

    def batas(nama, nilai, maks, unit, pesan):
        r = nilai / maks
        st = "ok" if r <= 1 else ("warn" if r <= 1.15 else "bad")
        rows.append({"nama": nama, "label": f"{bulatkan(nilai)} / maks {bulatkan(maks)} {unit}",
                     "rasio": r, "st": st, "pesan": "" if st == "ok" else pesan})

    rentang("Kalori", t["kkal"], tg[0], "kkal", 0.9, 1.1,
            "Kalori masih di bawah target. Tambahkan porsi atau pilih selingan.",
            "Kalori melebihi target. Pilih menu yang lebih ringan.")
    rentang("Protein", t["protein"], tg[1], "g", 0.8, 1.3,
            "Protein kurang. Tambahkan lauk seperti ikan, ayam, tempe, atau tahu.",
            "Protein cukup tinggi. Perhatikan asupan lauk.")
    rentang("Karbohidrat", t["karbo"], tg[3], "g", 0.8, 1.15,
            "Karbohidrat rendah. Tambahkan sumber karbohidrat kompleks.",
            "Karbohidrat tinggi untuk kondisi gula darahmu. Pilih menu dengan nasi lebih sedikit."
            if ketat_gula(u) else "Karbohidrat melebihi target.")

    sf = t["serat"] / tg[4]
    rows.append({"nama": "Serat", "label": f"{t['serat']:.1f} / min {bulatkan(tg[4])} g", "rasio": sf,
                 "st": "ok" if sf >= 0.9 else ("warn" if sf >= 0.7 else "bad"),
                 "pesan": "" if sf >= 0.9 else "Serat kurang. Tambahkan sayur atau buah."})

    batas("Lemak", t["lemak"], BATAS["l"] * f, "g", "Lemak melebihi batas. Kurangi menu bersantan atau digoreng.")
    batas("Natrium", t["natrium"], BATAS["na"] * f, "mg",
          "Natrium tinggi, berisiko untuk tekanan darah. Pilih menu yang lebih rendah garam.")
    batas("Gula", t["gula"], BATAS["g"] * f, "g",
          "Gula melebihi batas. Kurangi buah manis, yogurt berpemanis, atau minuman manis.")
    return rows
