# K14_M2 - Sistem RAG dan Explanation (IF4070 Milestone 2)

Domain: margin dan likuidasi kontrak USDT Bybit + house rules komunitas CrazyMargin 41 (lanjutan Milestone 1 kelompok 14).
Dibangun di atas starter kit asisten (`wigaandini/IF4070-RAG-Starter-Kit`).

## Identitas Kelompok

| | |
| --- | --- |
| Nomor kelompok | 14 |
| Anggota | Salman Hanif (13523056), Ferdin Arsenarendra Purtadi (13523117) |
| Model Qwen | `qwen3:4b` (Qwen3, 4B parameter) melalui Ollama, temperature 0, mode berpikir dimatikan |
| Model embedding | `bge-m3` melalui Ollama (multibahasa; pertanyaan berbahasa Indonesia, S1-S6 berbahasa Inggris) |
| Tautan video | https://drive.google.com/file/d/1nLJ7iP1wszybVhO9oGZzTjlNyx2wnz4y/view?usp=sharing |
| Rilis | tag `v1.0-final` |

## Ringkasan sistem

- **Korpus** (`src/korpus.py`): S1-S7 dari folder sumber Milestone 1 dan S8 = daftar aturan final (`data/sumber/S8_daftar_aturan.md`, tanpa CQ/jawaban). PDF dibersihkan dari sisa navigasi web lalu dipecah ~900 karakter di batas kalimat dengan tumpang tindih satu baris; daftar aturan dipecah satu aturan per chunk. Setiap chunk diawali judul dokumennya. ID `Sx_cNN` stabil (urutan berkas dan isi deterministik). Hasilnya 59 chunk di `data/chunks.jsonl`.
- **Retrieval** (`ambil_chunk`): hibrida BM25 + kosinus embedding `bge-m3`, digabung Reciprocal Rank Fusion, 6 chunk teratas. Embedding chunk di-cache di `indeks/` (tidak masuk repositori, dibuat ulang otomatis).
- **Generation dan explanation** (`buat_jawaban`): setiap chunk diberi label `[ID] (sumber; aturan yang diturunkan dari sumber itu)`. Qwen diminta mengisi `langkah_penalaran` lebih dulu, lalu jawaban. Validitas dijamin dua lapis: (1) JSON schema Ollama membatasi `sitasi` ke ID chunk terambil dan `aturan` ke ID aturan yang tertelusur ke chunk terambil; (2) kode memeriksa ulang, membuang sitasi/aturan tidak valid, dan memaksa abstain jika tidak ada sitasi valid.
- **Abstain**: diminta melalui prompt, dan dipaksa oleh kode bila jawaban tidak didukung sitasi atau keluaran model tidak dapat diurai.

## Persiapan

1. Python 3.10+, Ollama (https://ollama.com/download), dan untuk eksperimen Prolog SWI-Prolog 9+.
2. Jalankan `ollama serve`, lalu di terminal lain:
   ```bash
   ollama pull qwen3:4b
   ollama pull bge-m3
   ```
   `qwen3:4b` membutuhkan RAM sekitar 4 sampai 6 GB. Berkas model dan cache `indeks/` tidak masuk repositori.
3. Dependensi:
   ```bash
   python -m venv .venv
   source .venv/bin/activate        # Windows: .venv\Scripts\activate
   pip install -r requirements.txt
   ```
4. Uji koneksi: `python src/llm.py` dan `python src/ask.py "Apa itu ontologi?" --tanpa-retrieval`.

## Menjalankan

```bash
python src/korpus.py                          # bangun data/chunks.jsonl
python src/ask.py "pertanyaan"                # RAG
python src/ask.py "pertanyaan" --tanpa-retrieval
python src/ask.py "pertanyaan" --kecualikan S8_c20 S7_c05
python tests/test_offline.py                  # uji tanpa Ollama (LLM dan embedding ditiru)
python src/antarmuka.py                       # antarmuka percakapan di http://127.0.0.1:8000
```

`ask.py` mencetak keluaran JSON; jika format tidak sesuai (misalnya sitasi merujuk chunk yang tidak terambil) peringatan ditampilkan.

## Alur eksperimen

```bash
python src/evaluasi.py               # RAG + tanpa retrieval untuk 25 pertanyaan (tambah --lanjut untuk melanjutkan)
#   isi manual benar_rag, benar_tanpa_retrieval, kategori_kesalahan, catatan di eval/hasil_evaluasi.json
python src/eksperimen_prolog.py      # cq + parafrase via classify/2 (butuh SWI-Prolog 9+)
python src/uji_faithfulness.py       # ulang jawaban benar dengan --kecualikan seluruh sitasinya
#   isi manual faithfulness.jawaban_berubah untuk yang tidak abstain
python src/verifikasi.py             # bonus: periksa jawaban klasifikasi RAG dengan Prolog
python src/rekap.py                  # tabel akurasi, faithfulness, dan kategori kesalahan
```

`evaluasi.py` menyimpan hasil setelah setiap pertanyaan dan mempertahankan nilai manual yang sudah diisi. `--lanjut` melewati pertanyaan yang sudah punya jawaban RAG dan tanpa retrieval. Di CPU dengan RAM 8 GB satu pertanyaan (RAG + tanpa retrieval) memakan sekitar 7,5 menit, sehingga timeout LLM di `src/config.py` dinaikkan ke 900 detik.

## Hasil evaluasi

25 pertanyaan di `eval/pertanyaan.json` (12 cq, 3 parafrase, 4 twist, 3 tak_terjawab, 3 multi_sumber). Benar jika jawaban akhir benar dan dasar penalarannya tidak salah. Penilaian manual tersimpan di `eval/hasil_evaluasi.json`; `python src/rekap.py` mencetak ulang tabel ini.

| Jenis | Prolog | Qwen tanpa retrieval | RAG |
| --- | --- | --- | --- |
| cq (12) | 12/12 | 1/12 | 6/12 |
| parafrase (3) | 3/3 | 1/3 | 3/3 |
| twist (4) | tidak diuji | 0/4 | 4/4 |
| tak_terjawab (3) | tidak diuji | 2/3 | 1/3 |
| multi_sumber (3) | tidak diuji | 0/3 | 2/3 |
| **Total (25)** | 15/15 | **4/25** | **16/25** |

- **Faithfulness**: dari 15 jawaban RAG benar yang bersitasi, 3 berubah saat seluruh chunk yang dikutip dikecualikan (Q16, Q17, Q25); 12 tetap sama karena isi S7 (house rules) dan S8 (daftar aturan) saling tumpang tindih sehingga bukti setara masih terambil. Ini batas desain korpus dan dicatat sebagai keterbatasan.
- **Verifikasi neuro-simbolik**: dari 12 jawaban klasifikasi yang diperiksa, 9 konsisten dan 3 bertentangan dengan Prolog (Q02, Q03, Q07). Ketiganya memang salah; Q01 dan Q09 juga salah tetapi lolos karena hanya keputusan akhirnya yang diperiksa.
- **Kesalahan RAG**: retrieval_gagal 3 (Q03, Q07, Q24), konteks_diabaikan 2 (Q01, Q08), penalaran_salah 2 (Q02, Q09), gagal_abstain 2 (Q20, Q22).

## Bonus

| Bonus | Berkas | Ringkasan |
| --- | --- | --- |
| Verifikasi neuro-simbolik | `src/verifikasi.py` | Kolom `verifikasi` di `pertanyaan.json` memetakan pertanyaan klasifikasi ke kasus `classify/2`. Jawaban Ya/Tidak RAG dibandingkan dengan hasil Prolog; jawaban numerik (CQ3, CQ7) dimasukkan sebagai fakta klaim lalu diperiksa `classify(_, klaim_..._benar)`. Status `konsisten` / `bertentangan` / `tidak_terekstrak` / `abstain` disimpan ke `verifikasi_prolog`. |
| Perluasan kueri dengan ontologi | `src/ontologi.py` | Konsep TBox M1 (`data/ontologi/`) dideteksi di pertanyaan lewat nama kelas/properti dan sinonim Indonesia-Inggris, lalu istilah konsep, superkelas, dan subkelasnya ditambahkan ke kueri BM25. |
| Graf pengetahuan | `src/ontologi.py` | Graf konsep -> aturan (`k14:aturanDasar`) -> chunk S8 menjadi peringkat ketiga di RRF, di samping BM25 dan embedding. `python src/ontologi.py --cypher > graf.cypher` mengekspornya ke Neo4j (opsional). |
| Antarmuka percakapan | `src/antarmuka.py` | Menampilkan jawaban, rantai penalaran beserta ID aturan, sitasi yang dapat diklik untuk membuka isi chunk, perluasan kueri, dan lencana verifikasi Prolog. Tanpa pustaka tambahan. |

Perluasan kueri dan graf dapat dimatikan lewat `PERLUAS_KUERI` dan `RETRIEVAL_GRAF` di `src/config.py` untuk perbandingan (ablation). `python src/ontologi.py "pertanyaan"` menampilkan konsep terdeteksi, istilah tambahan, dan skor graf per aturan.

Kategori kesalahan yang dipakai: `retrieval_gagal`, `konteks_diabaikan`, `penalaran_salah`, `halusinasi`, `gagal_abstain`.
Kolom `kueri_prolog` di `eval/pertanyaan.json` adalah terjemahan manual pertanyaan ke kasus `classify/2` di `src/prolog/kasus_cq.json` (kasus CQ Milestone 1); `src/prolog/kb.pl` adalah basis pengetahuan Milestone 1.

## Struktur

```
src/
  config.py            konfigurasi model, path, dan jumlah chunk
  llm.py               koneksi ke Ollama, fungsi chat() dan embed()
  korpus.py            pembentukan dan pemuatan chunks.jsonl
  rag.py               retrieval dan pembentukan jawaban
  ontologi.py          perluasan kueri dan graf pengetahuan (bonus)
  verifikasi.py        verifikasi jawaban dengan Prolog (bonus)
  antarmuka.py         antarmuka percakapan (bonus)
  format_keluaran.py   validasi format keluaran
  ask.py               antarmuka command line
  evaluasi.py          menjalankan seluruh pertanyaan evaluasi
  eksperimen_prolog.py baseline Prolog untuk cq dan parafrase
  uji_faithfulness.py  uji faithfulness
  rekap.py             tabel hasil
  prolog/              kb.pl, kasus_cq.json, jalankan_kueri.pl (Milestone 1)
data/
  sumber/              S1-S7 (PDF) dan S8 (daftar aturan)
  ontologi/            TBox Milestone 1
  chunks.jsonl         dihasilkan oleh src/korpus.py
eval/
  pertanyaan.json      25 pertanyaan evaluasi
  hasil_evaluasi.json  hasil dan penilaian manual
tests/
  test_offline.py      uji alur tanpa Ollama
doc/                   laporan
contoh/                contoh format chunks.jsonl
```

## Catatan

- Jangan memasukkan berkas model atau indeks vektor ke repositori.
- Mode berpikir Qwen dimatikan lewat opsi `think`; bagian `<think>` yang masih muncul dibuang otomatis.
- Pada mesin dengan RAM terbatas, jalankan Ollama dengan `OLLAMA_FLASH_ATTENTION=1`, `OLLAMA_KV_CACHE_TYPE=q8_0`, `OLLAMA_CONTEXT_LENGTH=4096`, `OLLAMA_MAX_LOADED_MODELS=1`, dan `OLLAMA_NUM_PARALLEL=1`, lalu tutup aplikasi lain (browser) selama evaluasi.
- Rilis final: `git tag v1.0-final` lalu `git push origin v1.0-final`, kemudian buat release dari tag tersebut di GitHub.
