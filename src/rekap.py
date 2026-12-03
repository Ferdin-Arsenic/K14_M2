from collections import Counter

from evaluasi import muat_hasil_lama, muat_pertanyaan

URUTAN_JENIS = ("cq", "parafrase", "twist", "tak_terjawab", "multi_sumber")
KATEGORI = ("retrieval_gagal", "konteks_diabaikan", "penalaran_salah", "halusinasi", "gagal_abstain")


def skor(baris, kolom):
    dinilai = [h[kolom] for h in baris if h.get(kolom) is not None]
    if not dinilai:
        return "belum dinilai"
    teks = f"{sum(dinilai)}/{len(baris)}"
    return teks if len(dinilai) == len(baris) else f"{teks} ({len(baris) - len(dinilai)} belum)"


def main():
    hasil = muat_hasil_lama()
    baris = [hasil[q["id"]] for q in muat_pertanyaan() if q["id"] in hasil]

    print("## Perbandingan tiga sistem\n")
    print("| Jenis | Jumlah | Prolog | Qwen tanpa retrieval | RAG |\n|---|---|---|---|---|")
    for jenis in URUTAN_JENIS:
        b = [h for h in baris if h["jenis"] == jenis]
        if b:
            prolog = skor(b, "benar_prolog") if jenis in ("cq", "parafrase") else "Tidak diuji"
            print(f"| {jenis} | {len(b)} | {prolog} | {skor(b, 'benar_tanpa_retrieval')} | {skor(b, 'benar_rag')} |")

    berlabel = [h for h in baris if h.get("sumber_terkait") and h.get("rag")]
    lengkap = [h for h in berlabel
               if set(h["sumber_terkait"]) <= {c.split("_")[0] for c in h["rag"]["chunk_terambil"]}]
    print(f"\nRecall sumber retrieval: {len(lengkap)}/{len(berlabel)} pertanyaan memperoleh seluruh sumber_terkait.")

    print("\n## Uji faithfulness\n")
    uji = [h for h in baris if h.get("faithfulness")]
    terbukti = [h for h in uji if h["faithfulness"]["abstain_setelah_dikecualikan"] or h["faithfulness"].get("jawaban_berubah")]
    belum = [h["id"] for h in uji if not h["faithfulness"]["abstain_setelah_dikecualikan"]
             and h["faithfulness"].get("jawaban_berubah") is None]
    print(f"Sitasi terbukti dipakai: {len(terbukti)}/{len(uji)}" + (f" (belum dinilai: {', '.join(belum)})" if belum else ""))
    for h in uji:
        f = h["faithfulness"]
        status = "abstain" if f["abstain_setelah_dikecualikan"] else {True: "berubah", False: "tetap", None: "?"}[f.get("jawaban_berubah")]
        print(f"- {h['id']}: kecualikan {', '.join(f['dikecualikan'])} -> {status}: {f['keluaran']['jawaban']}")

    print("\n## Verifikasi neuro-simbolik (bonus)\n")
    ver = [h for h in baris if h.get("verifikasi_prolog")]
    status = Counter(h["verifikasi_prolog"]["status"] for h in ver)
    print(f"Diperiksa {len(ver)}: " + ", ".join(f"{k} {v}" for k, v in sorted(status.items())))
    for h in ver:
        if h["verifikasi_prolog"]["status"] == "bertentangan":
            print(f"- {h['id']} BERTENTANGAN dengan Prolog: RAG \"{h['rag']['jawaban']}\" vs {h['verifikasi_prolog']}")

    print("\n## Analisis kesalahan RAG\n")
    salah = [h for h in baris if h.get("benar_rag") is False]
    hitung = Counter(h.get("kategori_kesalahan") or "belum_dikategorikan" for h in salah)
    print("| Kategori | Jumlah | Contoh |\n|---|---|---|")
    for k in (*KATEGORI, "belum_dikategorikan"):
        if hitung[k] or k in KATEGORI:
            contoh = ", ".join(h["id"] for h in salah if (h.get("kategori_kesalahan") or "belum_dikategorikan") == k)
            print(f"| {k} | {hitung[k]} | {contoh or '-'} |")
    asing = set(hitung) - set(KATEGORI) - {"belum_dikategorikan"}
    if asing:
        print(f"\n[PERINGATAN] kategori tidak dikenal: {', '.join(sorted(asing))}")


if __name__ == "__main__":
    main()
