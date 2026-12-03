import functools
import hashlib
import json
import math
import re
from collections import Counter

import config
import korpus
import llm
import ontologi

RRF_K = 60
UKURAN_BATCH_EMBED = 16
TANPA_ATURAN = "-"
POLA_ATURAN_DAFTAR = ontologi.POLA_ATURAN_DAFTAR
POLA_ATURAN = re.compile(r"R\s*0*(\d+)", re.IGNORECASE)
ALASAN_TIDAK_CUKUP = "Bukti di korpus tidak cukup untuk menjawab pertanyaan ini."

PROMPT_SISTEM = """Kamu adalah sistem tanya-jawab untuk domain margin dan likuidasi kontrak USDT Bybit serta house rules komunitas trading CrazyMargin 41.

Aturan menjawab:
1. Gunakan HANYA informasi di KONTEKS. Jangan memakai pengetahuan umum yang tidak tertulis di konteks.
2. House rules CrazyMargin 41 (sumber S7) dan daftar aturan (sumber S8) adalah acuan resmi. Jika berbeda dengan kebiasaan umum, ikuti konteks.
3. Isi langkah_penalaran lebih dulu, berupa rangkaian klaim singkat dari bukti menuju jawaban. Untuk setiap klaim:
   - sitasi: ID chunk (misalnya S4_c03) yang benar-benar memuat bukti klaim tersebut;
   - aturan: ID aturan (R1 sampai R20) yang dipakai klaim itu, diambil dari label "aturan" pada konteks; isi "-" jika klaim tidak memakai aturan.
   Jika pertanyaan memuat angka, tuliskan perhitungannya langkah demi langkah di dalam klaim.
4. jawaban: jawaban akhir yang singkat dan langsung, misalnya "Ya, ...", "Tidak, ...", atau angka beserta satuannya.
5. sitasi: gabungan seluruh ID chunk yang dipakai di langkah_penalaran.
6. Jika konteks tidak memuat informasi yang cukup, isi abstain true, jawaban berisi alasan singkat mengapa tidak dapat dijawab, sitasi dan langkah_penalaran kosong. Jangan menebak.
Keluarkan hanya JSON sesuai skema."""


# ---------- retrieval ----------

def _token(teks):
    return re.findall(r"\w+", teks.lower())


def _bm25(kueri, dokumen, k1=1.5, b=0.75):
    n = len(dokumen)
    rata = sum(len(d) for d in dokumen) / n or 1
    df = Counter(t for d in dokumen for t in set(d))
    skor = []
    for d in dokumen:
        tf = Counter(d)
        s = 0.0
        for t in set(kueri):
            if t in tf:
                idf = math.log(1 + (n - df[t] + 0.5) / (df[t] + 0.5))
                s += idf * tf[t] * (k1 + 1) / (tf[t] + k1 * (1 - b + b * len(d) / rata))
        skor.append(s)
    return skor


def _kosinus(a, b):
    atas = sum(x * y for x, y in zip(a, b))
    bawah = math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))
    return atas / bawah if bawah else 0.0


def _vektor_chunk(chunks):
    """Embedding chunk dengan cache di indeks/ (di-.gitignore), kunci = hash teks chunk."""
    path = config.PATH_INDEKS
    cache = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    if cache.get("model") != config.MODEL_EMBEDDING:
        cache = {"model": config.MODEL_EMBEDDING, "vektor": {}}
    kunci = [hashlib.sha1(c["teks"].encode("utf-8")).hexdigest() for c in chunks]
    kurang = [(k, c["teks"]) for k, c in zip(kunci, chunks) if k not in cache["vektor"]]
    for i in range(0, len(kurang), UKURAN_BATCH_EMBED):
        batch = kurang[i:i + UKURAN_BATCH_EMBED]
        for (k, _), v in zip(batch, llm.embed([t for _, t in batch])):
            cache["vektor"][k] = v
    if kurang:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(cache), encoding="utf-8")
    return [cache["vektor"][k] for k in kunci]


def _urutan_rrf(daftar_skor, n):
    """Reciprocal Rank Fusion; skor 0 (tidak ada kata yang cocok) tidak memberi suara."""
    total = [0.0] * n
    for skor in daftar_skor:
        urut = sorted((i for i in range(n) if skor[i] > 0), key=lambda i: -skor[i])
        for peringkat, i in enumerate(urut, 1):
            total[i] += 1 / (RRF_K + peringkat)
    return sorted(range(n), key=lambda i: -total[i])


def ambil_chunk(pertanyaan, chunks, k=config.JUMLAH_CHUNK):
    """
    Retrieval hibrida: BM25 (kata kunci, kuat untuk istilah persis seperti "CrazyMargin" atau "IOC")
    dan kemiripan kosinus embedding bge-m3 (lintas bahasa Indonesia-Inggris), digabung dengan RRF.
    Bonus: kueri BM25 diperluas dengan ontologi, dan graf konsep -> aturan menjadi peringkat ketiga.
    """
    if not chunks:
        return []
    kueri_bm25 = pertanyaan
    if config.PERLUAS_KUERI:
        kueri_bm25 += " " + " ".join(ontologi.perluas_kueri(pertanyaan)["istilah_tambahan"])
    skor_bm25 = _bm25(_token(kueri_bm25), [_token(c["teks"]) for c in chunks])
    vektor_tanya = llm.embed(pertanyaan)[0]
    skor_embed = [_kosinus(vektor_tanya, v) for v in _vektor_chunk(chunks)]
    daftar = [skor_bm25, skor_embed]
    if config.RETRIEVAL_GRAF:
        daftar.append(ontologi.skor_graf(pertanyaan, chunks)[0])
    return [chunks[i] for i in _urutan_rrf(daftar, len(chunks))[:k]]


# ---------- generation dan explanation ----------

@functools.lru_cache(maxsize=1)
def _peta_aturan():
    """{ID aturan: kode sumber} dibaca dari chunk daftar aturan (S8) di korpus lengkap."""
    peta = {}
    for c in korpus.muat_chunk():
        for id_aturan, sumber in POLA_ATURAN_DAFTAR.findall(c["teks"]):
            peta[id_aturan] = sumber
    return peta


def _aturan_boleh(chunk_terambil):
    """ID aturan yang dapat ditelusuri ke chunk terambil: aturannya sendiri terambil (S8) atau sumbernya terambil."""
    peta = _peta_aturan()
    sumber = {c["sumber"] for c in chunk_terambil}
    boleh = {a for a, s in peta.items() if s in sumber}
    for c in chunk_terambil:
        boleh.update(a for a, _ in POLA_ATURAN_DAFTAR.findall(c["teks"]))
    return sorted(boleh, key=lambda a: int(a[1:]))


def _susun_konteks(chunk_terambil):
    peta = _peta_aturan()
    bagian = []
    for c in chunk_terambil:
        aturan = [a for a, s in peta.items() if s == c["sumber"]]
        label = f"sumber {c['sumber']}; aturan: {', '.join(aturan) if aturan else '-'}"
        bagian.append(f"[{c['id']}] ({label})\n{c['teks']}")
    return "\n\n".join(bagian)


def _skema(id_chunk, aturan):
    """JSON schema untuk structured output Ollama: sitasi dan aturan hanya boleh dari daftar tertutup."""
    sitasi = {"type": "array", "items": {"type": "string", "enum": id_chunk}}
    return {
        "type": "object",
        "properties": {
            "langkah_penalaran": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "klaim": {"type": "string"},
                        "sitasi": sitasi,
                        "aturan": {"type": "string", "enum": aturan + [TANPA_ATURAN]},
                    },
                    "required": ["klaim", "sitasi", "aturan"],
                },
            },
            "jawaban": {"type": "string"},
            "abstain": {"type": "boolean"},
            "sitasi": sitasi,
        },
        "required": ["langkah_penalaran", "jawaban", "abstain", "sitasi"],
    }


def _urai_json(teks):
    try:
        return json.loads(teks)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", teks, re.DOTALL)
        if m:
            try:
                return json.loads(m.group(0))
            except json.JSONDecodeError:
                pass
    return None


def _normal_aturan(nilai, aturan_boleh):
    if isinstance(nilai, list):
        nilai = nilai[0] if nilai else None
    m = POLA_ATURAN.search(str(nilai or ""))
    id_aturan = f"R{int(m.group(1))}" if m else None
    return id_aturan if id_aturan in aturan_boleh else None


def _rapikan(data, chunk_terambil, aturan_boleh):
    """
    Validasi berlapis setelah generation (cadangan jika skema tidak dipatuhi):
    sitasi di luar chunk terambil dibuang, ID aturan yang tidak tertelusur dikosongkan,
    sitasi tingkat atas = gabungan sitasi langkah, dan jawaban tanpa sitasi valid dipaksa abstain.
    """
    if not isinstance(data, dict):
        return {"jawaban": "Keluaran model tidak dapat diurai.", "abstain": True, "sitasi": [], "langkah_penalaran": []}

    id_valid = [c["id"] for c in chunk_terambil]

    def saring(xs):
        hasil = []
        for x in xs if isinstance(xs, list) else []:
            x = str(x).strip(" []")
            if x in id_valid and x not in hasil:
                hasil.append(x)
        return hasil

    langkah = []
    for l in data.get("langkah_penalaran") or []:
        if isinstance(l, dict) and str(l.get("klaim", "")).strip():
            langkah.append({
                "klaim": str(l["klaim"]).strip(),
                "sitasi": saring(l.get("sitasi")),
                "aturan": _normal_aturan(l.get("aturan"), aturan_boleh),
            })

    sitasi = saring(list(data.get("sitasi") or []) + [s for l in langkah for s in l["sitasi"]])
    jawaban = str(data.get("jawaban") or "").strip()
    abstain = data.get("abstain") is True

    if abstain or not jawaban or not sitasi:
        return {"jawaban": jawaban if abstain and len(jawaban.split()) >= 3 else ALASAN_TIDAK_CUKUP,
                "abstain": True, "sitasi": [], "langkah_penalaran": []}
    return {"jawaban": jawaban, "abstain": False, "sitasi": sitasi, "langkah_penalaran": langkah}


def buat_jawaban(pertanyaan, chunk_terambil):
    """
    Explanation dijamin valid di dua lapis:
    1. decoding: JSON schema Ollama membatasi sitasi ke ID chunk terambil dan aturan ke ID yang tertelusur;
    2. kode: _rapikan memeriksa ulang dan memaksa abstain bila tidak ada sitasi valid.
    """
    if not chunk_terambil:
        return {"jawaban": ALASAN_TIDAK_CUKUP, "abstain": True, "sitasi": [], "langkah_penalaran": []}
    aturan_boleh = _aturan_boleh(chunk_terambil)
    pesan = f"KONTEKS:\n{_susun_konteks(chunk_terambil)}\n\nPERTANYAAN: {pertanyaan}"
    skema = _skema([c["id"] for c in chunk_terambil], aturan_boleh)
    return _rapikan(_urai_json(llm.chat(PROMPT_SISTEM, pesan, format_json=skema)), chunk_terambil, aturan_boleh)


def jawab_tanpa_retrieval(pertanyaan):
    return llm.chat(
        "Jawab pertanyaan berikut dengan singkat dan jelas dalam bahasa Indonesia.",
        pertanyaan,
    )
