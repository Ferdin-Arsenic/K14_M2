"""
Bonus: ontologi Milestone 1 untuk (a) perluasan kueri dan (b) graf pengetahuan sebagai tambahan retrieval.

Graf: konsep -[subkelas_dari]-> konsep, konsep -[dasar_aturan]-> aturan (anotasi k14:aturanDasar di TBox),
aturan -[bersumber]-> sumber, aturan -[dinyatakan_di]-> chunk S8. Retrieval graf berjalan dari konsep yang
terdeteksi di pertanyaan ke aturan lalu ke chunk aturan. Graf disimpan di memori; --cypher mengekspornya ke Neo4j.

    python src/ontologi.py "pertanyaan"     tampilkan konsep, perluasan kueri, dan skor graf
    python src/ontologi.py --cypher         cetak skrip Cypher untuk diimpor ke Neo4j
"""
import functools
import re
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict

import config

NS = {
    "rdf": "http://www.w3.org/1999/02/22-rdf-syntax-ns#",
    "rdfs": "http://www.w3.org/2000/01/rdf-schema#",
    "k14": "https://example.org/k14/bybit-komunitas#",
}
RDF = "{%s}" % NS["rdf"]
JENIS_DIPAKAI = {"Class", "ObjectProperty", "DatatypeProperty"}
POLA_ATURAN_DAFTAR = re.compile(r"\b(R\d+) \(sumber (S\d+)")
MAKS_SUBKELAS_DIPERLUAS = 3   # kelas umum seperti Posisi (banyak subkelas) tidak diperluas ke bawah

# Aturan non-OWL yang konsepnya hanya ada di basis pengetahuan Prolog M1, bukan di TBox.
KONSEP_TAMBAHAN = {
    "PosisiCrazy": {"super": ["Posisi"], "aturan": ["R19"]},
    "initialMargin": {"super": [], "aturan": ["R5"]},
}

# Istilah yang dipakai pengguna (Indonesia/Inggris) untuk konsep ontologi.
SINONIM = {
    "AnggotaBaru": ["new member", "baru bergabung"],
    "AnggotaJunior": ["junior"],
    "AnggotaSenior": ["senior"],
    "memilikiMentor": ["mentor", "didampingi", "mendampingi", "pendampingan"],
    "LastTradedPrice": ["harga transaksi terakhir", "ltp"],
    "liquidationPrice": ["harga likuidasi"],
    "ProsesLikuidasi": ["likuidasi", "liquidation", "dilikuidasi"],
    "IndexPrice": ["harga indeks"],
    "BankruptcyPrice": ["harga kebangkrutan"],
    "OrderIOC": ["ioc", "immediate or cancel", "partial close", "penutupan sebagian"],
    "OrderTerbuka": ["open order", "unfilled order", "belum terisi"],
    "KontrakUSDTExpiry": ["expiry", "kedaluwarsa", "settlement", "penyelesaian"],
    "KonfigurasiHedge": ["hedge mode", "hedge"],
    "KonfigurasiOneWay": ["one way"],
    "PengaturanCoin": ["settlecoin", "level coin"],
    "PengaturanSymbol": ["level symbol"],
    "takerFeeRate": ["fee to close", "biaya penutupan", "taker fee"],
    "TierRisiko": ["risk limit", "tier"],
    "maintenanceMarginRate": ["maintenance margin", "mmr"],
    "ekuitasAkun": ["ekuitas", "equity"],
    "IzinTertulis": ["written permission"],
    "PosisiCrazy": ["crazy"],
    "initialMargin": ["margin awal"],
}


def normal(teks):
    return " " + " ".join(re.findall(r"[a-z0-9]+", teks.lower())) + " "


def _pecah_nama(nama):
    return re.sub(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])|(?<=[a-zA-Z])(?=[0-9])", " ", nama).lower()


@functools.lru_cache(maxsize=1)
def muat_konsep(path=config.PATH_ONTOLOGI):
    """{nama: {"jenis", "super", "aturan", "istilah"}} dari TBox ditambah KONSEP_TAMBAHAN."""
    konsep = {}
    for d in ET.parse(path).getroot().findall("rdf:Description", NS):
        about = d.get(RDF + "about") or ""
        if "#" not in about:
            continue
        nama = about.split("#")[1]
        jenis = {t.get(RDF + "resource", "").split("#")[-1] for t in d.findall("rdf:type", NS)} & JENIS_DIPAKAI
        if not jenis or nama.endswith("Input"):
            continue
        konsep[nama] = {
            "jenis": sorted(jenis)[0],
            "super": [s.get(RDF + "resource").split("#")[1] for s in d.findall("rdfs:subClassOf", NS)
                      if s.get(RDF + "resource")],
            "aturan": sorted({a.text.strip() for a in d.findall("k14:aturanDasar", NS)}, key=lambda a: int(a[1:])),
        }
    for nama, isi in KONSEP_TAMBAHAN.items():
        konsep[nama] = {"jenis": "Class", **isi}
    for nama, isi in konsep.items():
        isi["istilah"] = sorted({normal(t).strip() for t in [_pecah_nama(nama), *SINONIM.get(nama, [])]})
    return konsep


def deteksi_konsep(pertanyaan):
    teks = normal(pertanyaan)
    return [n for n, k in muat_konsep().items() if any(f" {t} " in teks for t in k["istilah"])]


def perluas_kueri(pertanyaan):
    """Istilah tambahan untuk BM25: istilah konsep terdeteksi, superkelasnya, dan subkelasnya (jika sedikit)."""
    konsep = muat_konsep()
    terdeteksi = deteksi_konsep(pertanyaan)
    anak = defaultdict(list)
    for n, k in konsep.items():
        for s in k["super"]:
            anak[s].append(n)
    terkait = set(terdeteksi)
    for n in terdeteksi:
        terkait.update(s for s in konsep[n]["super"] if s in konsep)
        if len(anak[n]) <= MAKS_SUBKELAS_DIPERLUAS:
            terkait.update(anak[n])
    sudah = normal(pertanyaan)
    istilah = sorted({t for n in terkait for t in konsep[n]["istilah"] if f" {t} " not in sudah})
    return {"konsep": terdeteksi, "istilah_tambahan": istilah}


# ---------- graf pengetahuan ----------

def bangun_graf(chunks):
    """Daftar sisi (asal, relasi, tujuan) dari ontologi dan chunk daftar aturan yang tersedia."""
    sisi = []
    for n, k in muat_konsep().items():
        sisi += [(n, "subkelas_dari", s) for s in k["super"]]
        sisi += [(n, "dasar_aturan", a) for a in k["aturan"]]
    for c in chunks:
        for aturan, sumber in POLA_ATURAN_DAFTAR.findall(c["teks"]):
            sisi += [(aturan, "bersumber", sumber), (aturan, "dinyatakan_di", c["id"])]
    return sisi


def skor_graf(pertanyaan, chunks):
    """
    Skor per chunk: konsep terdeteksi (bobot 1) dan superkelasnya (bobot 0,5) menyebar ke aturan dasarnya,
    dibagi jumlah aturan konsep itu (konsep umum seperti Posisi menyebar tipis), lalu ke chunk aturan.
    """
    sisi = bangun_graf(chunks)
    keluar = defaultdict(list)
    for a, r, b in sisi:
        keluar[(a, r)].append(b)
    bobot_konsep = defaultdict(float)
    for n in deteksi_konsep(pertanyaan):
        bobot_konsep[n] = max(bobot_konsep[n], 1.0)
        for s in keluar[(n, "subkelas_dari")]:
            bobot_konsep[s] = max(bobot_konsep[s], 0.5)
    bobot_aturan = defaultdict(float)
    for n, w in bobot_konsep.items():
        aturan = keluar[(n, "dasar_aturan")]
        for a in aturan:
            bobot_aturan[a] += w / len(aturan)
    skor_chunk = defaultdict(float)
    for a, w in bobot_aturan.items():
        for c in keluar[(a, "dinyatakan_di")]:
            skor_chunk[c] += w
    return [skor_chunk[c["id"]] for c in chunks], dict(bobot_aturan)


def ke_cypher(chunks):
    def lit(x):
        return "'" + x.replace("\\", "\\\\").replace("'", "\\'") + "'"
    label = {"subkelas_dari": ("Konsep", "Konsep"), "dasar_aturan": ("Konsep", "Aturan"),
             "bersumber": ("Aturan", "Sumber"), "dinyatakan_di": ("Aturan", "Chunk")}
    baris = []
    for c in chunks:
        baris.append(f"MERGE (n:Chunk {{id: {lit(c['id'])}}}) SET n.teks = {lit(c['teks'])};")
    for a, r, b in bangun_graf(chunks):
        la, lb = label[r]
        baris.append(f"MERGE (a:{la} {{id: {lit(a)}}}) MERGE (b:{lb} {{id: {lit(b)}}}) MERGE (a)-[:{r.upper()}]->(b);")
    return "\n".join(baris)


if __name__ == "__main__":
    import korpus
    chunks = korpus.muat_chunk()
    if sys.argv[1:] == ["--cypher"]:
        print(ke_cypher(chunks))
    elif len(sys.argv) == 2:
        print(perluas_kueri(sys.argv[1]))
        skor, aturan = skor_graf(sys.argv[1], chunks)
        print("aturan:", {a: round(w, 3) for a, w in sorted(aturan.items(), key=lambda x: -x[1])})
        print("chunk:", sorted(((round(s, 3), c["id"]) for s, c in zip(skor, chunks) if s), reverse=True))
    else:
        sys.exit(__doc__)
