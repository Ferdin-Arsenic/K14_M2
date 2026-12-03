import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import config
import korpus
import llm
import rag
from ask import jalankan

config.PATH_INDEKS = Path(tempfile.mkdtemp()) / "embedding.json"


def embed_tiruan(teks):
    teks = [teks] if isinstance(teks, str) else teks
    return [[t.lower().count(k) + 0.01 for k in ("crazy", "margin", "tier", "likuidasi", "liquidation")] for t in teks]


llm.embed = embed_tiruan

chunks = korpus.muat_chunk()
assert chunks == korpus.bangun_chunk(config.PATH_SUMBER), "chunks.jsonl tidak sinkron, jalankan python src/korpus.py"
assert sorted(rag._peta_aturan(), key=lambda a: int(a[1:])) == [f"R{i}" for i in range(1, 21)]

q = "Kapan posisi anggota CrazyMargin 41 berstatus Crazy?"
terambil = rag.ambil_chunk(q, chunks)
assert len(terambil) == config.JUMLAH_CHUNK
assert "S8_c20" in [c["id"] for c in terambil], [c["id"] for c in terambil]

def chat_tiruan(sistem, pesan, format_json=False):
    assert isinstance(format_json, dict) and "S8_c20" in pesan
    return json.dumps({
        "langkah_penalaran": [
            {"klaim": "Crazy jika selisih IM dan MM < 64,14% IM.", "sitasi": ["S8_c20", "S9_c99"], "aturan": "r19"},
            {"klaim": "Klaim dengan aturan asing.", "sitasi": ["S8_c20"], "aturan": "R99"},
        ],
        "jawaban": "Jika selisih IM dan MM kurang dari 64,14% IM.", "abstain": False, "sitasi": ["S1_c77"],
    })


llm.chat = chat_tiruan
keluaran, peringatan = jalankan(q, chunks=chunks)
assert peringatan == [], peringatan
assert keluaran["sitasi"] == ["S8_c20"] and keluaran["langkah_penalaran"][0]["aturan"] == "R19"
assert keluaran["langkah_penalaran"][1]["aturan"] is None

llm.chat = lambda *a, **k: json.dumps({"langkah_penalaran": [], "jawaban": "Ya.", "abstain": False, "sitasi": ["S8_c20"]})
keluaran, peringatan = jalankan(q, kecualikan=["S8_c20"], chunks=chunks)
assert "S8_c20" not in keluaran["chunk_terambil"] and keluaran["abstain"] is True and peringatan == []

llm.chat = lambda *a, **k: "bukan json"
assert jalankan(q, chunks=chunks)[0]["abstain"] is True

import ontologi

p = ontologi.perluas_kueri("Berapa anggota baru yang boleh didampingi seorang senior?")
assert {"AnggotaBaru", "AnggotaSenior", "memilikiMentor"} <= set(p["konsep"]) and "anggota komunitas" in p["istilah_tambahan"]
skor, aturan = ontologi.skor_graf("Last Traded Price menyentuh liquidation price tapi Mark Price belum", chunks)
assert max(aturan, key=aturan.get) == "R11"
assert chunks[skor.index(max(skor))]["id"] == "S8_c12"
assert "MERGE" in ontologi.ke_cypher(chunks[:3])

import shutil

import verifikasi

assert verifikasi.ambil_angka("Total 9.750 USDT") == 9750 and verifikasi.ambil_angka("12,5%") == 12.5
assert verifikasi.ambil_polaritas("Tidak, ...") is False and verifikasi.ambil_polaritas("Ya.") is True
assert verifikasi.ambil_polaritas("Mungkin") is None
if shutil.which("swipl"):
    assert verifikasi.verifikasi({"kasus": "CQ3", "klaim": "klaim_total_mm"},
                                 {"abstain": False, "jawaban": "4.500 USDT"})["status"] == "bertentangan"
    assert verifikasi.verifikasi({"kasus": "CQ12", "ya_jika": True},
                                 {"abstain": False, "jawaban": "Tidak, Mark Price."})["status"] == "konsisten"

import threading
import urllib.request
from http.server import ThreadingHTTPServer

import antarmuka

llm.chat = chat_tiruan
server = ThreadingHTTPServer(("127.0.0.1", 0), antarmuka.buat_handler(chunks, [{"id": "Q", "jenis": "cq", "pertanyaan": q}]))
threading.Thread(target=server.serve_forever, daemon=True).start()
url = f"http://127.0.0.1:{server.server_address[1]}"
assert "Sistem RAG" in urllib.request.urlopen(url + "/").read().decode("utf-8")
req = urllib.request.Request(url + "/api/tanya", data=json.dumps({"pertanyaan": q}).encode(),
                             headers={"Content-Type": "application/json"})
d = json.loads(urllib.request.urlopen(req).read())
assert d["keluaran"]["sitasi"] == ["S8_c20"] and "S8_c20" in d["chunk"] and d["peringatan"] == []
server.shutdown()

print("OK: seluruh uji offline lolos")
