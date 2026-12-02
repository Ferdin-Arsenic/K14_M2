import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import config
import korpus
import ontologi
from ask import jalankan
from evaluasi import muat_pertanyaan

PORT = 8000

HALAMAN = """<!doctype html>
<html lang="id"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>RAG K14 - Margin Bybit & CrazyMargin 41</title>
<style>
:root{--bg:#f6f7f9;--kartu:#fff;--teks:#1d2330;--redup:#5b6474;--garis:#dfe3ea;--aksen:#2457c5;--ok:#1d7a46;--buruk:#b3261e;--kuning:#8a5a00}
@media (prefers-color-scheme:dark){:root{--bg:#14171c;--kartu:#1d2128;--teks:#e6e9ef;--redup:#9aa3b2;--garis:#2e343e;--aksen:#7aa2ff;--ok:#5cc58a;--buruk:#ff8a80;--kuning:#f0b955}}
*{box-sizing:border-box}body{margin:0;font:15px/1.5 system-ui,sans-serif;background:var(--bg);color:var(--teks)}
header{padding:12px 20px;border-bottom:1px solid var(--garis);background:var(--kartu)}header h1{font-size:17px;margin:0}
header p{margin:2px 0 0;color:var(--redup);font-size:13px}
main{display:grid;grid-template-columns:minmax(0,1fr) 380px;gap:16px;padding:16px 20px;max-width:1400px;margin:auto}
@media (max-width:900px){main{grid-template-columns:1fr}}
.kartu{background:var(--kartu);border:1px solid var(--garis);border-radius:10px;padding:14px 16px;margin-bottom:12px}
.tanya{border-left:4px solid var(--aksen)}.label{font-size:12px;color:var(--redup);text-transform:uppercase;letter-spacing:.04em;margin:10px 0 4px}
.jawaban{font-size:16px;font-weight:600}ol{margin:4px 0;padding-left:22px}li{margin-bottom:6px}
.chip{font:12px ui-monospace,monospace;border:1px solid var(--garis);background:transparent;color:var(--aksen);border-radius:999px;padding:1px 8px;margin:2px 3px 2px 0;cursor:pointer}
.chip:hover,.chip:focus-visible{background:var(--aksen);color:var(--kartu);outline:none}.chip.redup{color:var(--redup)}
.aturan{font:12px ui-monospace,monospace;background:var(--garis);border-radius:4px;padding:1px 6px;margin-left:4px}
.lencana{display:inline-block;font-size:12px;font-weight:600;border-radius:4px;padding:2px 8px;margin-right:6px}
.ok{color:var(--ok);border:1px solid var(--ok)}.buruk{color:var(--buruk);border:1px solid var(--buruk)}.kuning{color:var(--kuning);border:1px solid var(--kuning)}
.peringatan{color:var(--buruk);font-size:13px}
form textarea{width:100%;min-height:70px;font:inherit;padding:8px;border-radius:8px;border:1px solid var(--garis);background:var(--bg);color:var(--teks)}
form .baris{display:flex;flex-wrap:wrap;gap:10px;align-items:center;margin-top:8px}
form input[type=text],select{font:inherit;padding:5px 8px;border-radius:6px;border:1px solid var(--garis);background:var(--bg);color:var(--teks)}
select{max-width:100%}button.kirim{font:inherit;font-weight:600;background:var(--aksen);color:#fff;border:0;border-radius:8px;padding:7px 18px;cursor:pointer}
button.kirim:disabled{opacity:.6;cursor:wait}aside{position:sticky;top:16px;align-self:start}
#isi-chunk{white-space:pre-wrap;font-size:14px;max-height:70vh;overflow:auto}.kecil{font-size:13px;color:var(--redup)}
</style></head><body>
<header><h1>Sistem RAG Kelompok 14</h1><p>Margin dan likuidasi Bybit (S1-S6), house rules CrazyMargin 41 (S7), daftar aturan R1-R20 (S8)</p></header>
<main><section>
<form id="form" class="kartu">
  <label for="contoh" class="label">Pertanyaan evaluasi (opsional)</label>
  <select id="contoh"><option value="">Pilih pertanyaan dari pertanyaan.json...</option></select>
  <label for="pertanyaan" class="label">Pertanyaan</label>
  <textarea id="pertanyaan" required></textarea>
  <div class="baris">
    <label><input type="checkbox" id="tanpa"> Tanpa retrieval</label>
    <label for="kecualikan">Kecualikan chunk</label><input type="text" id="kecualikan" placeholder="S1_c03 S7_c02">
    <button class="kirim" id="tombol">Tanya</button>
  </div>
</form>
<div id="percakapan" aria-live="polite"></div>
</section>
<aside class="kartu"><div class="label">Isi chunk</div><h2 id="judul-chunk" style="font-size:15px;margin:0 0 6px">Klik ID chunk untuk membuka isinya</h2>
<div id="isi-chunk" class="kecil">Sitasi dan chunk terambil pada setiap jawaban dapat diklik.</div></aside>
</main>
<script>
const $=id=>document.getElementById(id), el=(t,kelas,teks)=>{const e=document.createElement(t);if(kelas)e.className=kelas;if(teks!=null)e.textContent=teks;return e};
function chip(id,chunk,redup){const b=el('button','chip'+(redup?' redup':''),id);b.type='button';
  b.onclick=()=>{$('judul-chunk').textContent=id+(chunk[id]?' ('+chunk[id].sumber+')':'');$('isi-chunk').textContent=chunk[id]?chunk[id].teks:'Isi chunk tidak tersedia.'};return b}
function label(induk,teks){induk.appendChild(el('div','label',teks))}
function tampilkan(q,d){
  const k=el('div','kartu');const t=el('div','kartu tanya',q);$('percakapan').prepend(k);$('percakapan').prepend(t);
  if(d.galat){k.appendChild(el('div','peringatan','Gagal: '+d.galat));return}
  const o=d.keluaran;
  if(o.abstain===true)k.appendChild(el('span','lencana kuning','ABSTAIN'));
  if(d.verifikasi){const s=d.verifikasi.status,c={konsisten:'ok',bertentangan:'buruk'}[s]||'kuning';
    const v=el('span','lencana '+c,'Prolog: '+s);v.title=JSON.stringify(d.verifikasi);k.appendChild(v)}
  k.appendChild(el('div','jawaban',o.jawaban));
  if(o.langkah_penalaran&&o.langkah_penalaran.length){label(k,'Rantai penalaran');const ol=el('ol');
    o.langkah_penalaran.forEach(l=>{const li=el('li',null,l.klaim);if(l.aturan)li.appendChild(el('span','aturan',l.aturan));
      const s=el('div');(l.sitasi||[]).forEach(i=>s.appendChild(chip(i,d.chunk)));li.appendChild(s);ol.appendChild(li)});k.appendChild(ol)}
  if(o.sitasi&&o.sitasi.length){label(k,'Sitasi');const s=el('div');o.sitasi.forEach(i=>s.appendChild(chip(i,d.chunk)));k.appendChild(s)}
  if(o.chunk_terambil){label(k,'Chunk terambil');const s=el('div');o.chunk_terambil.forEach(i=>s.appendChild(chip(i,d.chunk,!(o.sitasi||[]).includes(i))));k.appendChild(s)}
  if(d.perluasan){label(k,'Perluasan kueri (ontologi)');k.appendChild(el('div','kecil','Konsep: '+(d.perluasan.konsep.join(', ')||'-')+' | istilah tambahan: '+(d.perluasan.istilah_tambahan.join(', ')||'-')))}
  (d.peringatan||[]).forEach(p=>k.appendChild(el('div','peringatan','Peringatan: '+p)));
}
fetch('/api/contoh').then(r=>r.json()).then(xs=>xs.forEach(q=>{const o=el('option',null,q.id+' ['+q.jenis+'] '+q.pertanyaan);o.value=q.pertanyaan;$('contoh').appendChild(o)}));
$('contoh').onchange=e=>{if(e.target.value)$('pertanyaan').value=e.target.value};
$('form').onsubmit=async e=>{e.preventDefault();const q=$('pertanyaan').value.trim();if(!q)return;$('tombol').disabled=true;$('tombol').textContent='Memproses...';
  try{const r=await fetch('/api/tanya',{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({pertanyaan:q,tanpa_retrieval:$('tanpa').checked,kecualikan:$('kecualikan').value.split(/[\\s,]+/).filter(Boolean)})});
    tampilkan(q,await r.json())}catch(err){tampilkan(q,{galat:String(err)})}
  $('tombol').disabled=false;$('tombol').textContent='Tanya'};
</script></body></html>"""


def proses(data, chunks, pertanyaan_eval):
    q = str(data.get("pertanyaan", "")).strip()
    if not q:
        raise ValueError("Pertanyaan kosong")
    tanpa = bool(data.get("tanpa_retrieval"))
    keluaran, peringatan = jalankan(q, tanpa_retrieval=tanpa, kecualikan=data.get("kecualikan") or [], chunks=chunks)
    hasil = {"keluaran": keluaran, "peringatan": peringatan}
    if tanpa:
        return hasil
    hasil["chunk"] = {c["id"]: {"sumber": c["sumber"], "teks": c["teks"]} for c in chunks}
    hasil["perluasan"] = ontologi.perluas_kueri(q) if config.PERLUAS_KUERI else None
    spek = next((p.get("verifikasi") for p in pertanyaan_eval if p["pertanyaan"] == q), None)
    if spek:
        from verifikasi import verifikasi
        try:
            hasil["verifikasi"] = verifikasi(spek, keluaran)
        except Exception as e:
            hasil["verifikasi"] = {"status": "tidak_tersedia", "alasan": str(e)}
    return hasil


def buat_handler(chunks, pertanyaan_eval):
    class Handler(BaseHTTPRequestHandler):
        def _kirim(self, kode, isi, jenis="application/json"):
            badan = isi.encode("utf-8") if isinstance(isi, str) else json.dumps(isi, ensure_ascii=False).encode("utf-8")
            self.send_response(kode)
            self.send_header("Content-Type", f"{jenis}; charset=utf-8")
            self.send_header("Content-Length", str(len(badan)))
            self.end_headers()
            self.wfile.write(badan)

        def do_GET(self):
            if self.path == "/":
                self._kirim(200, HALAMAN, "text/html")
            elif self.path == "/api/contoh":
                self._kirim(200, [{k: p[k] for k in ("id", "jenis", "pertanyaan")} for p in pertanyaan_eval])
            else:
                self._kirim(404, {"galat": "tidak ditemukan"})

        def do_POST(self):
            if self.path != "/api/tanya":
                return self._kirim(404, {"galat": "tidak ditemukan"})
            try:
                data = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
                self._kirim(200, proses(data, chunks, pertanyaan_eval))
            except Exception as e:
                self._kirim(500, {"galat": str(e)})

        def log_message(self, *args):
            pass

    return Handler


def main():
    server = ThreadingHTTPServer(("127.0.0.1", PORT), buat_handler(korpus.muat_chunk(), muat_pertanyaan()))
    print(f"Buka http://127.0.0.1:{PORT} (Ctrl+C untuk berhenti)", file=sys.stderr)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
