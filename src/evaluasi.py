import json
import sys

import config
import korpus
from ask import jalankan

JENIS_VALID = {"cq", "parafrase", "twist", "tak_terjawab", "multi_sumber"}
KOLOM_WAJIB = ("id", "jenis", "pertanyaan", "jawaban_benar", "aturan_terkait", "sumber_terkait")


def muat_pertanyaan(path=config.PATH_PERTANYAAN):
    with open(path, encoding="utf-8") as f:
        daftar = json.load(f)
    ids = set()
    for i, q in enumerate(daftar):
        for kolom in KOLOM_WAJIB:
            if kolom not in q:
                raise ValueError(f"Pertanyaan ke-{i} tidak memiliki kolom '{kolom}'")
        if q["jenis"] not in JENIS_VALID:
            raise ValueError(f"Pertanyaan {q['id']} memiliki jenis '{q['jenis']}' yang tidak valid")
        if q["id"] in ids:
            raise ValueError(f"ID pertanyaan '{q['id']}' muncul lebih dari sekali")
        ids.add(q["id"])
    return daftar


KOLOM_DIPERTAHANKAN = ("benar_rag", "benar_tanpa_retrieval", "kategori_kesalahan", "catatan",
                       "prolog", "benar_prolog", "faithfulness", "verifikasi_prolog")


def muat_hasil_lama(path=config.PATH_HASIL):
    if not path.exists():
        return {}
    with open(path, encoding="utf-8") as f:
        return {h["id"]: h for h in json.load(f)}


def simpan_hasil(hasil, path=config.PATH_HASIL):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(hasil, f, ensure_ascii=False, indent=2)


def main():
    daftar = muat_pertanyaan()
    chunks = korpus.muat_chunk()
    hasil_lama = muat_hasil_lama()
    lanjut = "--lanjut" in sys.argv
    hasil = []

    for q in daftar:
        lama = hasil_lama.get(q["id"], {})
        if lanjut and lama.get("rag") and lama.get("tanpa_retrieval") is not None:
            hasil.append({**q, **lama})
            continue
        print(f"Menjalankan {q['id']}", file=sys.stderr)
        keluaran_rag, peringatan = jalankan(q["pertanyaan"], chunks=chunks)
        keluaran_tanpa, _ = jalankan(q["pertanyaan"], tanpa_retrieval=True)
        hasil.append({
            **q,
            "rag": keluaran_rag,
            "peringatan_rag": peringatan,
            "tanpa_retrieval": keluaran_tanpa["jawaban"],
            **{k: lama.get(k) for k in KOLOM_DIPERTAHANKAN},
        })
        sisa = [hasil_lama[r["id"]] for r in daftar[len(hasil):] if r["id"] in hasil_lama]
        simpan_hasil(hasil + sisa)

    simpan_hasil(hasil)
    print(f"Hasil disimpan ke {config.PATH_HASIL}. Isi kolom benar_rag, benar_tanpa_retrieval, "
          "dan kategori_kesalahan secara manual.", file=sys.stderr)


if __name__ == "__main__":
    main()
