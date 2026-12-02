import json
import re
import sys
import tempfile
from pathlib import Path

from eksperimen_prolog import PATH_PROLOG, jalankan_prolog
from evaluasi import muat_hasil_lama, muat_pertanyaan, simpan_hasil


def ambil_polaritas(jawaban):
    m = re.match(r"\W*(ya|tidak|bukan)\b", jawaban.lower())
    return None if not m else m.group(1) == "ya"


def ambil_angka(jawaban):
    m = re.search(r"\d[\d.,]*\d|\d", jawaban)
    if not m:
        return None
    s = m.group(0)
    if "." in s and "," in s:
        desimal = "," if s.rfind(",") > s.rfind(".") else "."
        s = s.replace("." if desimal == "," else ",", "").replace(",", ".")
    elif re.fullmatch(r"\d{1,3}([.,]\d{3})+", s):
        s = re.sub(r"[.,]", "", s)
    else:
        s = s.replace(",", ".")
    return float(s)


def _kasus(id_kasus):
    with open(PATH_PROLOG / "kasus_cq.json", encoding="utf-8") as f:
        return next(k for k in json.load(f) if k["id"] == id_kasus)


def verifikasi(spek, keluaran):
    hasil = {"kasus": spek["kasus"]}
    if keluaran.get("abstain"):
        return {**hasil, "status": "abstain"}
    jawaban = keluaran.get("jawaban") or ""
    kasus = _kasus(spek["kasus"])

    if "klaim" in spek:
        angka = ambil_angka(jawaban)
        if angka is None:
            return {**hasil, "status": "tidak_terekstrak"}
        nilai = str(int(angka)) if angka.is_integer() else str(angka)
        kasus["fakta"] = [f for f in kasus["fakta"] if f[1] != spek["klaim"]]
        subjek = kasus["kueri"]["individu"]
        kasus["fakta"].append([subjek, spek["klaim"], nilai])
        with tempfile.TemporaryDirectory() as d:
            berkas = Path(d) / "kasus.json"
            berkas.write_text(json.dumps([kasus]), encoding="utf-8")
            prolog = jalankan_prolog([kasus["id"]], berkas)[0]
        return {**hasil, "kueri": prolog["kueri"], "klaim_rag": nilai, "hasil_prolog": prolog["hasil"],
                "status": "konsisten" if prolog["hasil"] else "bertentangan"}

    polar = ambil_polaritas(jawaban)
    prolog = jalankan_prolog([kasus["id"]])[0]
    ya_prolog = prolog["hasil"] == spek["ya_jika"]
    hasil.update(kueri=prolog["kueri"], hasil_prolog=prolog["hasil"], jawaban_prolog="Ya" if ya_prolog else "Tidak")
    if polar is None:
        return {**hasil, "status": "tidak_terekstrak"}
    return {**hasil, "jawaban_rag": "Ya" if polar else "Tidak",
            "status": "konsisten" if polar == ya_prolog else "bertentangan"}


def main():
    daftar = muat_pertanyaan()
    hasil = muat_hasil_lama()
    for q in daftar:
        h = hasil.get(q["id"])
        if not q.get("verifikasi") or not h or not h.get("rag"):
            continue
        h["verifikasi_prolog"] = verifikasi(q["verifikasi"], h["rag"])
        print(f"{q['id']} {h['verifikasi_prolog']['status']}", file=sys.stderr)
    simpan_hasil([hasil[q["id"]] for q in daftar if q["id"] in hasil])


if __name__ == "__main__":
    main()
