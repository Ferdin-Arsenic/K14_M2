import sys

import korpus
from ask import jalankan
from evaluasi import muat_hasil_lama, muat_pertanyaan, simpan_hasil

MINIMAL = 10


def main():
    daftar = muat_pertanyaan()
    hasil = muat_hasil_lama()
    dipilih = [hasil[q["id"]] for q in daftar
               if q["id"] in hasil and hasil[q["id"]].get("benar_rag") is True and hasil[q["id"]]["rag"].get("sitasi")]
    if len(dipilih) < MINIMAL:
        print(f"[PERINGATAN] Baru {len(dipilih)} jawaban benar bersitasi; spesifikasi meminta minimal {MINIMAL}.",
              file=sys.stderr)

    chunks = korpus.muat_chunk()
    for h in dipilih:
        sitasi = h["rag"]["sitasi"]
        print(f"Menjalankan {h['id']} --kecualikan {' '.join(sitasi)}", file=sys.stderr)
        keluaran, peringatan = jalankan(h["pertanyaan"], kecualikan=sitasi, chunks=chunks)
        lama = h.get("faithfulness") or {}
        h["faithfulness"] = {
            "dikecualikan": sitasi,
            "keluaran": keluaran,
            "peringatan": peringatan,
            "abstain_setelah_dikecualikan": keluaran["abstain"],
            "jawaban_berubah": lama.get("jawaban_berubah") if lama.get("dikecualikan") == sitasi else None,
        }
    simpan_hasil([hasil[q["id"]] for q in daftar if q["id"] in hasil])
    print("Isi faithfulness.jawaban_berubah secara manual untuk jawaban yang tidak abstain.", file=sys.stderr)


if __name__ == "__main__":
    main()
