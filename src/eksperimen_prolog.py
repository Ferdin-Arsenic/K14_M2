import json
import shutil
import subprocess
import sys

import config
from evaluasi import muat_hasil_lama, muat_pertanyaan, simpan_hasil

PATH_PROLOG = config.ROOT / "src" / "prolog"


def jalankan_prolog(id_kasus, berkas="kasus_cq.json"):
    swipl = shutil.which("swipl")
    if not swipl:
        raise FileNotFoundError("swipl tidak ditemukan di PATH. Pasang SWI-Prolog 9 atau lebih baru.")
    keluaran = subprocess.run([swipl, "jalankan_kueri.pl", str(berkas), *id_kasus],
                              cwd=PATH_PROLOG, capture_output=True, text=True, check=True).stdout
    return [json.loads(b) for b in keluaran.splitlines() if b.strip()]


def main():
    daftar = muat_pertanyaan()
    hasil = muat_hasil_lama()
    for q in daftar:
        if q["jenis"] not in ("cq", "parafrase"):
            continue
        kasus = jalankan_prolog(q.get("kueri_prolog", []))
        h = hasil.setdefault(q["id"], dict(q))
        h["prolog"] = kasus
        h["benar_prolog"] = bool(kasus) and len(kasus) == len(q["kueri_prolog"]) and all(
            k["hasil"] == k["harapan"] for k in kasus)
        print(f"{q['id']} {'benar' if h['benar_prolog'] else 'SALAH'} {[k['kueri'] for k in kasus]}", file=sys.stderr)
    simpan_hasil([hasil[q["id"]] for q in daftar if q["id"] in hasil])


if __name__ == "__main__":
    main()
