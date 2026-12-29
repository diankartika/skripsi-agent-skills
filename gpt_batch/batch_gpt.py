"""Menjalankan GPT-5.4 lewat OpenAI Batch API dengan prompt yang identik dengan
ketiga MLLM open-weight (farias-en-v1.0 + instrumen v1.0).

Langkah:
    python3 batch_gpt.py siapkan [--uji 2] [--varian farias|farias_instrumen|semua] [--farias]
                                             # bawaan: 75 screen utama, varian farias
    python3 batch_gpt.py kirim               # unggah berkas dan buat batch
    python3 batch_gpt.py cek                 # lihat status (ulangi sampai completed)
    python3 batch_gpt.py ambil               # unduh hasil -> hasil/*.jsonl + ringkasan

Kunci API dibaca dari variabel lingkungan OPENAI_API_KEY. Jangan menulis kunci di berkas ini.
"""
import argparse
import base64
import csv
import io
import json
import os
import sys
import time
from collections import Counter, defaultdict

from PIL import Image

import prompts as P
from prompt_addon import INSTRUMENT_EN, INSTRUMENT_VERSION, context_card
from heval_run import parse_output

# ------------------------------------------------------------------ konfigurasi
MODEL = "gpt-5.4-2026-03-05"   # snapshot sama dengan pilot; dicatat di setiap baris hasil
MODEL_TAG = "gpt54"            # dipakai di nama berkas hasil
TEMPERATURE = 0
MAX_COMPLETION_TOKENS = P.MAX_NEW_TOKENS      # 2048
IMAGE_DETAIL = "high"
MAX_WIDTH = 1280
VARIANTS = ["farias", "farias_instrumen"]
STRATEGIES = ["zs", "fs", "cot"]
MAX_FILE_BYTES = 150 * 1024 * 1024           # batas aman (batas OpenAI 200 MB per berkas)
PRICE_IN, PRICE_OUT = 1.25, 7.50             # US$ per 1 juta token, tarif Batch API GPT-5.4
EST_IN = {"farias": 2400, "farias_instrumen": 3900}    # token input per permintaan (dari log pilot)
EST_OUT = {"farias": 600, "farias_instrumen": 650}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
REQ_DIR = os.path.join(HERE, "batch_input")
OUT_DIR = os.path.join(HERE, "hasil")
RAW_DIR = os.path.join(HERE, "batch_output")
STATE = os.path.join(HERE, "batch_state.json")


def load_screens():
    with open(os.path.join(DATA, "screens.csv"), newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def image_data_url(row, cache={}):
    """Aturan sama dengan notebook Kaggle: RGB, lebar maks. 1280 px, PNG."""
    if row["id"] in cache:
        return cache[row["id"]]
    im = Image.open(os.path.join(DATA, row["image_url"])).convert("RGB")
    if im.width > MAX_WIDTH:
        im = im.resize((MAX_WIDTH, int(im.height * MAX_WIDTH / im.width)), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    url = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()
    cache[row["id"]] = url
    return url


def user_text(row, strategy, variant):
    extra = None
    if variant == "farias_instrumen":
        extra = ("## " + context_card(row) +
                 "\n\n## Detailed guidance (same as the human annotators):\n" + INSTRUMENT_EN)
    return P.build_user_text(strategy, extra)


def request_line(row, strategy, variant):
    body = {
        "model": MODEL,
        "temperature": TEMPERATURE,
        "max_completion_tokens": MAX_COMPLETION_TOKENS,
        "messages": [
            {"role": "system", "content": P.SYSTEM_PROMPT},
            {"role": "user", "content": [
                {"type": "text", "text": user_text(row, strategy, variant)},
                {"type": "image_url", "image_url": {"url": image_data_url(row), "detail": IMAGE_DETAIL}},
            ]},
        ],
    }
    return {"custom_id": f"{row['id']}__{variant}__{strategy}", "method": "POST",
            "url": "/v1/chat/completions", "body": body}


# ------------------------------------------------------------------ perintah
def cmd_siapkan(args):
    screens = [r for r in load_screens() if args.farias or r["kelompok"] == "utama"]
    variants = VARIANTS if args.varian == "semua" else [args.varian]
    if args.uji:
        screens = screens[:args.uji]
        print(f"Mode uji: {len(screens)} screen saja.")
    os.makedirs(REQ_DIR, exist_ok=True)
    for f in os.listdir(REQ_DIR):
        os.remove(os.path.join(REQ_DIR, f))
    files, n_req, per_var = [], 0, Counter()
    for variant in variants:
        part, size, fh = 0, 0, None
        for row in screens:
            for strategy in STRATEGIES:
                line = json.dumps(request_line(row, strategy, variant), ensure_ascii=False) + "\n"
                b = len(line.encode())
                if fh is None or size + b > MAX_FILE_BYTES:
                    if fh:
                        fh.close()
                    part += 1
                    path = os.path.join(REQ_DIR, f"{variant}_bagian{part}.jsonl")
                    fh, size = open(path, "w", encoding="utf-8"), 0
                    files.append(path)
                fh.write(line)
                size += b
                n_req += 1
                per_var[variant] += 1
        fh.close()
    for p in files:
        print(f"  {os.path.basename(p)}: {os.path.getsize(p) / 1e6:.1f} MB")
    est = sum(n_req_v * (EST_IN[v] * PRICE_IN + EST_OUT[v] * PRICE_OUT) / 1e6 for v, n_req_v in per_var.items())
    print(f"Total {n_req} permintaan dalam {len(files)} berkas, perkiraan biaya ±US${est:.2f}. "
          "Lanjut: python3 batch_gpt.py kirim")
    json.dump({"uji": bool(args.uji), "files": [os.path.basename(f) for f in files], "batches": []},
              open(STATE, "w"), indent=2)


def client():
    if not os.environ.get("OPENAI_API_KEY"):
        sys.exit("OPENAI_API_KEY belum diatur. Jalankan: export OPENAI_API_KEY='sk-...'")
    from openai import OpenAI
    return OpenAI()


def cmd_kirim(args):
    state = json.load(open(STATE))
    if state["batches"]:
        sys.exit("Batch untuk berkas ini sudah dikirim (lihat batch_state.json). Jalankan 'siapkan' lagi untuk batch baru.")
    c = client()
    for name in state["files"]:
        with open(os.path.join(REQ_DIR, name), "rb") as fh:
            up = c.files.create(file=fh, purpose="batch")
        b = c.batches.create(input_file_id=up.id, endpoint="/v1/chat/completions",
                             completion_window="24h",
                             metadata={"proyek": "skripsi-heval", "berkas": name})
        state["batches"].append({"file": name, "input_file_id": up.id, "batch_id": b.id})
        print(f"  {name} -> {b.id} ({b.status})")
        json.dump(state, open(STATE, "w"), indent=2)
    print("Terkirim. Cek status berkala dengan: python3 batch_gpt.py cek")


def cmd_cek(args):
    state = json.load(open(STATE))
    c = client()
    for item in state["batches"]:
        b = c.batches.retrieve(item["batch_id"])
        rc = b.request_counts
        print(f"  {item['file']}: {b.status}  selesai {rc.completed}/{rc.total}, gagal {rc.failed}")
        item["status"] = b.status
        item["output_file_id"] = b.output_file_id
        item["error_file_id"] = b.error_file_id
    json.dump(state, open(STATE, "w"), indent=2)
    if all(i.get("status") == "completed" for i in state["batches"]):
        print("Semua selesai. Lanjut: python3 batch_gpt.py ambil")


def cmd_ambil(args):
    state = json.load(open(STATE))
    c = client()
    os.makedirs(RAW_DIR, exist_ok=True)
    lines = []
    for item in state["batches"]:
        b = c.batches.retrieve(item["batch_id"])
        if b.status != "completed":
            print(f"  {item['file']} belum selesai ({b.status}); dilewati.")
            continue
        for kind, fid in (("output", b.output_file_id), ("error", b.error_file_id)):
            if not fid:
                continue
            text = c.files.content(fid).text
            path = os.path.join(RAW_DIR, f"{os.path.splitext(item['file'])[0]}_{kind}.jsonl")
            open(path, "w", encoding="utf-8").write(text)
            lines += [json.loads(l) for l in text.splitlines() if l.strip()]
    convert(lines, state.get("uji", False))


def convert(lines, uji=False):
    """Ubah keluaran Batch API ke format JSONL yang sama dengan run Kaggle."""
    screens = {r["id"]: r for r in load_screens()}
    os.makedirs(OUT_DIR, exist_ok=True)
    groups, tok_in, tok_out, status = defaultdict(list), 0, 0, Counter()
    for l in lines:
        sid, variant, strategy = l["custom_id"].split("__")
        resp, err = l.get("response") or {}, l.get("error")
        body = resp.get("body") or {}
        text, finish, model_ret, usage = "", None, None, body.get("usage") or {}
        if resp.get("status_code") == 200 and body.get("choices"):
            ch = body["choices"][0]
            text = ch["message"].get("content") or ""
            finish = ch.get("finish_reason")
            model_ret = body.get("model")
        else:
            err = err or body.get("error") or f"status {resp.get('status_code')}"
        violations, ok = parse_output(text) if text else ([], False)
        tok_in += usage.get("prompt_tokens", 0)
        tok_out += usage.get("completion_tokens", 0)
        status["ok" if ok else ("error" if err else "gagal_urai")] += 1
        groups[(variant, strategy)].append({
            "screen_id": sid, "kelompok": screens[sid]["kelompok"], "model": MODEL_TAG,
            "model_returned": model_ret, "variant": variant, "strategy": strategy,
            "prompt_version": P.PROMPT_VERSION,
            "instrument_version": INSTRUMENT_VERSION if variant == "farias_instrumen" else None,
            "max_width": MAX_WIDTH, "temperature": TEMPERATURE, "image_detail": IMAGE_DETAIL,
            "api": "batch/chat.completions", "seconds": None,
            "prompt_tokens": usage.get("prompt_tokens"), "completion_tokens": usage.get("completion_tokens"),
            "finish_reason": finish, "parse_ok": ok, "error": json.dumps(err) if err else None,
            "violations": violations, "raw_output": text,
        })
    order = {r: i for i, r in enumerate(screens)}
    for (variant, strategy), rows in sorted(groups.items()):
        rows.sort(key=lambda r: order[r["screen_id"]])
        path = os.path.join(OUT_DIR, f"{MODEL_TAG}{'_uji' if uji else ''}_{variant}_{strategy}.jsonl")
        with open(path, "w", encoding="utf-8") as fh:
            for r in rows:
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")
        n_v = sum(len(r["violations"]) for r in rows)
        print(f"  {os.path.basename(path)}: {len(rows)} baris, rata-rata {n_v / max(len(rows), 1):.2f} pelanggaran")
    cost = tok_in / 1e6 * PRICE_IN + tok_out / 1e6 * PRICE_OUT
    print(f"Status: {dict(status)}")
    print(f"Token: {tok_in:,} input, {tok_out:,} output -> perkiraan biaya US${cost:.2f} (tarif batch)")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("siapkan")
    s.add_argument("--uji", type=int, default=0, help="hanya N screen pertama (uji coba murah)")
    s.add_argument("--varian", choices=["farias", "farias_instrumen", "semua"], default="farias",
                   help="varian prompt (bawaan: farias saja)")
    s.add_argument("--farias", action="store_true",
                   help="ikut sertakan 12 antarmuka Farias (bawaan: hanya 75 screen utama)")
    sub.add_parser("kirim"); sub.add_parser("cek"); sub.add_parser("ambil")
    a = ap.parse_args()
    {"siapkan": cmd_siapkan, "kirim": cmd_kirim, "cek": cmd_cek, "ambil": cmd_ambil}[a.cmd](a)
