from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

OLLAMA_URL = "http://localhost:11434"
MODEL_LLM = "qwen3:4b"
MODEL_EMBEDDING = "bge-m3"  # multibahasa: pertanyaan berbahasa Indonesia, S1-S6 berbahasa Inggris
TEMPERATURE = 0
TIMEOUT_DETIK = 900

JUMLAH_CHUNK = 6

PATH_SUMBER = ROOT / "data" / "sumber"
PATH_CHUNKS = ROOT / "data" / "chunks.jsonl"
PATH_PERTANYAAN = ROOT / "eval" / "pertanyaan.json"
PATH_HASIL = ROOT / "eval" / "hasil_evaluasi.json"
PATH_INDEKS = ROOT / "indeks" / "embedding.json"
PATH_ONTOLOGI = ROOT / "data" / "ontologi" / "K14_M1P1_TBox.owl"

# Bonus: dapat dimatikan untuk eksperimen ablation
PERLUAS_KUERI = True     # perluasan kueri dengan sinonim, superkelas, dan subkelas dari ontologi M1
RETRIEVAL_GRAF = True    # graf pengetahuan konsep -> aturan -> chunk S8 sebagai peringkat ketiga di RRF
