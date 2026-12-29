# GPT-5.4 lewat Batch API (pembanding LLM proprietary)

Paket ini menjalankan GPT-5.4 (`gpt-5.4-2026-03-05`, snapshot yang sama dengan pilot) pada
75 screen data utama, dengan prompt yang **identik** dengan ketiga
MLLM open-weight: teks `farias-en-v1.0` (`prompts.py`), instrumen v1.0 (`prompt_addon.py`),
gambar RGB dengan lebar maks. 1.280 px, temperature 0, maks. 2.048 token, `detail: high`.

Bawaan: 75 screen × varian `farias` × 3 strategi = 225 permintaan (±112 MB), perkiraan ±US$1,7
dengan tarif Batch API. Varian `farias_instrumen` menambah ±US$2,2 (`--varian semua`), dan 12
antarmuka Farias bisa diikutkan dengan `--farias`. Hasil keluar paling lambat 24 jam.

## Persiapan (sekali)

```bash
cd gpt_batch
pip3 install openai pillow
export OPENAI_API_KEY='sk-...'   # ketik di Terminal, jangan simpan di berkas atau commit
```

## 1. Uji coba kecil (±US$0,05)

```bash
python3 batch_gpt.py siapkan --uji 2   # 2 screen × 3 strategi = 6 permintaan
python3 batch_gpt.py kirim
python3 batch_gpt.py cek               # ulangi beberapa menit sekali sampai "completed"
python3 batch_gpt.py ambil             # hasil di folder hasil/gpt54_uji_*.jsonl
```

Pastikan status `ok` dan biaya per permintaan masuk akal.

## 2. Run penuh

```bash
python3 batch_gpt.py siapkan
python3 batch_gpt.py kirim
python3 batch_gpt.py cek               # cek berkala; bisa sampai 24 jam
python3 batch_gpt.py ambil
```

Hasil: `hasil/gpt54_{farias|farias_instrumen}_{zs|fs|cot}.jsonl`, satu baris per screen,
dengan format yang sama dengan hasil Kaggle (ditambah kolom `kelompok`, token, dan
`model_returned`). Kirim folder `hasil/` (zip) untuk dianalisis.

Catatan:
- `batch_state.json` menyimpan ID batch. Jangan dihapus sebelum `ambil` selesai.
- Menjalankan `siapkan` lagi membuat batch baru (biaya baru). Jangan `kirim` dua kali tanpa alasan.
- Batas pengeluaran bisa diatur di dashboard OpenAI (Settings → Limits).
