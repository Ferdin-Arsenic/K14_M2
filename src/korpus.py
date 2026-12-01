import json
import re
import sys

import config

POLA_ID_CHUNK = re.compile(r"^S\d+_c\d+$")
POLA_KODE_BERKAS = re.compile(r"^(S\d+)_")

MAKS_KARAKTER = 900      # target panjang chunk dokumen panjang (PDF)
BATAS_KERAS = 1400       # dipotong paksa walau belum ada akhir kalimat (tabel)
TUMPANG_TINDIH = 1       # jumlah baris terakhir yang diulang di awal chunk berikutnya

# Sisa navigasi halaman web Bybit yang ikut tercetak ke PDF dan tidak bermakna.
BARIS_SAMPAH = re.compile(
    r"^(Help Center\b.*|Last updated on .*|Ask Us Anything|Sign Up|.*•\s*|About|Services|Support|"
    r"Products|Terms of Service.*|© \d{4}.*|RUN >>|Copy)$"
)
PENANDA_AKHIR = ("Was it helpful?", "Related Articles")


def _baca_berkas(path):
    if path.suffix == ".pdf":
        from pypdf import PdfReader
        return "\n".join(h.extract_text() or "" for h in PdfReader(path).pages)
    if path.suffix == ".docx":
        import docx
        return "\n".join(p.text for p in docx.Document(path).paragraphs)
    return path.read_text(encoding="utf-8")


def _bersihkan(teks):
    baris = []
    for b in teks.splitlines():
        b = re.sub(r"\s+", " ", b).strip()
        if b in PENANDA_AKHIR:
            break
        if b and not BARIS_SAMPAH.match(b):
            baris.append(b)
    return baris


def _pecah_baris(baris):
    """Gabungkan baris menjadi chunk ~MAKS_KARAKTER, putus di akhir kalimat, dengan tumpang tindih."""
    hasil, kini = [], []
    for b in baris:
        kini.append(b)
        panjang = sum(len(x) + 1 for x in kini)
        akhir_kalimat = b.endswith((".", ":", "?", "!"))
        if (panjang >= MAKS_KARAKTER and akhir_kalimat) or panjang >= BATAS_KERAS:
            hasil.append(kini)
            kini = kini[-TUMPANG_TINDIH:]
    if len(kini) > TUMPANG_TINDIH or not hasil:
        hasil.append(kini)
    return [" ".join(c) for c in hasil]


def _pecah_paragraf(teks):
    """Berkas teks (.md/.txt): satu paragraf satu chunk, judul dipakai sebagai konteks."""
    paragraf = [re.sub(r"\s+", " ", p).strip() for p in re.split(r"\n\s*\n", teks)]
    return [p for p in paragraf if p and not p.startswith("#")]


def bangun_chunk(path_sumber):
    """
    Baca seluruh dokumen di folder data/sumber, lalu pecah menjadi chunk.

    Dokumen PDF/DOCX dipecah per ~900 karakter di batas kalimat dengan tumpang tindih satu baris.
    Berkas .md/.txt (daftar aturan) dipecah per paragraf sehingga satu aturan menjadi satu chunk.
    Setiap chunk diawali judul dokumennya agar chunk tetap bermakna saat berdiri sendiri.
    ID stabil karena urutan berkas dan isi deterministik: kode sumber dari nama berkas + nomor urut.
    """
    chunks = []
    terpakai = set()
    for path in sorted(path_sumber.iterdir(), key=lambda p: (int(p.name[1:].split("_")[0]) if POLA_KODE_BERKAS.match(p.name) else 0, p.name)):
        m = POLA_KODE_BERKAS.match(path.name)
        if not m or path.suffix not in (".pdf", ".docx", ".md", ".txt"):
            continue
        kode = m.group(1)
        if kode in terpakai:
            raise ValueError(f"Lebih dari satu berkas untuk kode {kode}; simpan satu berkas per kode sumber.")
        terpakai.add(kode)

        teks = _baca_berkas(path)
        if path.suffix in (".md", ".txt"):
            judul = next((b.lstrip("# ").strip() for b in teks.splitlines() if b.startswith("#")), path.stem)
            potongan = _pecah_paragraf(teks)
        else:
            baris = _bersihkan(teks)
            judul, potongan = baris[0], _pecah_baris(baris)

        for i, isi in enumerate(potongan, 1):
            teks_chunk = isi if isi.startswith(judul) else f"[{judul}] {isi}"
            chunks.append({"id": f"{kode}_c{i:02d}", "sumber": kode, "teks": teks_chunk})
    return chunks


def simpan_chunk(chunks, path=config.PATH_CHUNKS):
    validasi_chunk(chunks)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        for chunk in chunks:
            f.write(json.dumps(chunk, ensure_ascii=False) + "\n")


def muat_chunk(path=config.PATH_CHUNKS):
    if not path.exists():
        raise FileNotFoundError(f"{path} belum ada. Jalankan 'python src/korpus.py' terlebih dahulu.")
    with open(path, encoding="utf-8") as f:
        chunks = [json.loads(baris) for baris in f if baris.strip()]
    validasi_chunk(chunks)
    return chunks


def validasi_chunk(chunks):
    ids = set()
    for i, chunk in enumerate(chunks):
        for kolom in ("id", "sumber", "teks"):
            if kolom not in chunk:
                raise ValueError(f"Chunk ke-{i} tidak memiliki kolom '{kolom}'")
        if not POLA_ID_CHUNK.match(chunk["id"]):
            raise ValueError(f"ID chunk '{chunk['id']}' tidak sesuai format, contoh yang benar S1_c03")
        if not chunk["id"].startswith(chunk["sumber"] + "_"):
            raise ValueError(f"ID chunk '{chunk['id']}' tidak sesuai dengan sumber '{chunk['sumber']}'")
        if chunk["id"] in ids:
            raise ValueError(f"ID chunk '{chunk['id']}' muncul lebih dari sekali")
        ids.add(chunk["id"])


if __name__ == "__main__":
    chunks = bangun_chunk(config.PATH_SUMBER)
    simpan_chunk(chunks)
    print(f"{len(chunks)} chunk disimpan ke {config.PATH_CHUNKS}", file=sys.stderr)
