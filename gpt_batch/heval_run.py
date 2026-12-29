"""Kode bersama untuk menjalankan model pada 75 screen (dipakai ketiga notebook).

Alur: baca screens.csv -> unduh & kecilkan gambar (aturan Farias: lebar maks. 1280 px) ->
susun prompt Farias (ZS/FS/CoT, varian murni atau + instrumen) -> panggil generate()
milik notebook -> simpan JSONL (bisa dilanjutkan kalau terputus) -> ringkas jadi label
per screen x heuristik.
"""
import csv
import glob
import io
import json
import os
import re
import time
import urllib.request

from PIL import Image

import prompts as P
from prompt_addon import INSTRUMENT_EN, INSTRUMENT_VERSION, context_card

WORK = "/kaggle/working" if os.path.isdir("/kaggle/working") else os.path.abspath("work")
OUT_DIR = os.path.join(WORK, "outputs")
IMG_DIR = os.path.join(WORK, "images")
MAX_WIDTH = 1280         # sama dengan redimensionar_imagem() di notebook Farias
HEURISTICS = [f"H{i}" for i in range(1, 11)]


def data_dir():
    hits = glob.glob("/kaggle/input/**/heval_run.py", recursive=True)
    return os.path.dirname(hits[0]) if hits else os.path.dirname(os.path.abspath(__file__))


# ------------------------------------------------------------------ data & gambar
def load_screens():
    with open(os.path.join(data_dir(), "screens.csv"), newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def prepare_image(url, name):
    """Unduh sekali, simpan versi yang sudah dikecilkan, kembalikan path lokal."""
    os.makedirs(IMG_DIR, exist_ok=True)
    path = os.path.join(IMG_DIR, f"{name}.png")
    if os.path.exists(path):
        return path
    if url.startswith("http"):
        for attempt in range(4):
            try:
                with urllib.request.urlopen(url, timeout=60) as r:
                    raw = r.read()
                break
            except Exception as e:  # noqa: BLE001
                if attempt == 3:
                    raise RuntimeError(f"Gagal unduh {url}: {e}") from e
                time.sleep(3 * (attempt + 1))
        im = Image.open(io.BytesIO(raw))
    else:
        im = Image.open(os.path.join(data_dir(), url))
    im = im.convert("RGB")
    if im.width > MAX_WIDTH:
        im = im.resize((MAX_WIDTH, int(im.height * MAX_WIDTH / im.width)), Image.LANCZOS)
    im.save(path)
    return path


# ------------------------------------------------------------------ prompt
def build_messages(row, strategy, variant):
    """Pesan generik: [{'role','content':[{'type':'text'|'image', ...}]}].
    Urutan isi user mengikuti Farias: teks dulu, lalu gambar."""
    extra = None
    if variant == "farias_instrumen":
        extra = "## " + context_card(row) + "\n\n## Detailed guidance (same as the human annotators):\n" + INSTRUMENT_EN
    img = prepare_image(row["image_url"], row["id"])
    return [
        {"role": "system", "content": [{"type": "text", "text": P.SYSTEM_PROMPT}]},
        {"role": "user", "content": [{"type": "text", "text": P.build_user_text(strategy, extra)},
                                     {"type": "image", "image": img}]},
    ]


# ------------------------------------------------------------------ parsing
def _norm_h(v):
    m = re.search(r"H\s*0*(\d+)", str(v), re.I) or re.search(r"(\d+)", str(v))
    return f"H{int(m.group(1))}" if m and 1 <= int(m.group(1)) <= 10 else None


def _pick(d, *keys):
    for k in keys:
        if k in d:
            return d[k]
    return None


def _candidates(text):
    """Semua blok [..] dan {..} tingkat atas, dari belakang ke depan."""
    text = re.sub(r"```(?:json)?", "", text)
    out, stack, start = [], [], None
    for i, ch in enumerate(text):
        if ch in "[{":
            if not stack:
                start = i
            stack.append(ch)
        elif ch in "]}" and stack:
            stack.pop()
            if not stack:
                out.append(text[start:i + 1])
    return reversed(out)


def parse_output(text):
    """Kembalikan (daftar_pelanggaran, ok). Menerima array JSON (format Farias),
    objek {"violations": [...]}, kunci Inggris atau Portugis, dan teks di sekitar JSON."""
    if text.strip() in ("[]", ""):
        return [], text.strip() == "[]"
    for raw in _candidates(text):
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            continue
        if isinstance(data, dict):
            data = data.get("violations", data.get("violacoes"))
        if not isinstance(data, list):
            continue
        out = []
        for v in data:
            if not isinstance(v, dict):
                continue
            h = _norm_h(_pick(v, "violated_heuristic", "heuristica_violada", "heuristic"))
            if h:
                out.append({
                    "heuristic": h,
                    "element": _pick(v, "interface_element", "elemento_da_interface", "element") or "",
                    "justification": _pick(v, "justification", "justificativa", "description") or "",
                    "suggestion": _pick(v, "improvement_suggestion", "sugestao_de_melhoria") or "",
                    "severity": _pick(v, "severity", "severidade"),
                })
        if out or data == []:
            return out, True
    return [], False


# ------------------------------------------------------------------ loop utama
def run(model_name, generate, strategies=("zs", "fs", "cot"), variants=P.VARIANTS, limit=None):
    """generate(messages, max_new_tokens) -> str, didefinisikan di notebook."""
    os.makedirs(OUT_DIR, exist_ok=True)
    screens = load_screens()[:limit] if limit else load_screens()
    for variant in variants:
        for strategy in strategies:
            out_path = os.path.join(OUT_DIR, f"{model_name}_{variant}_{strategy}.jsonl")
            done = set()
            if os.path.exists(out_path):
                with open(out_path, encoding="utf-8") as fh:
                    done = {json.loads(l)["screen_id"] for l in fh if l.strip()}
            todo = [r for r in screens if r["id"] not in done]
            print(f"== {model_name} / {variant} / {strategy}: {len(done)} selesai, {len(todo)} tersisa")
            for k, row in enumerate(todo, 1):
                msgs = build_messages(row, strategy, variant)
                t0 = time.time()
                try:
                    text, err = generate(msgs, P.MAX_NEW_TOKENS), None
                except Exception as e:  # noqa: BLE001
                    text, err = "", repr(e)
                violations, ok = parse_output(text)
                rec = {"screen_id": row["id"], "model": model_name, "variant": variant,
                       "strategy": strategy, "prompt_version": P.PROMPT_VERSION,
                       "instrument_version": INSTRUMENT_VERSION if variant == "farias_instrumen" else None,
                       "max_width": MAX_WIDTH, "seconds": round(time.time() - t0, 1),
                       "parse_ok": ok, "error": err, "violations": violations, "raw_output": text}
                with open(out_path, "a", encoding="utf-8") as fh:
                    fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
                print(f"  [{k}/{len(todo)}] {row['id']} {rec['seconds']}s "
                      f"{'ok' if ok else 'GAGAL PARSE'} · {len(violations)} pelanggaran"
                      + (f" · {err}" if err else ""))


def summarize():
    """Gabungkan semua JSONL -> labels_long.csv dan violations.csv di folder outputs."""
    labels, viols = [], []
    for path in sorted(glob.glob(os.path.join(OUT_DIR, "*.jsonl"))):
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                r = json.loads(line)
                hit = {v["heuristic"] for v in r["violations"]}
                key = {"screen_id": r["screen_id"], "model": r["model"],
                       "variant": r["variant"], "strategy": r["strategy"]}
                for h in HEURISTICS:
                    status = ("parse_error" if not r["parse_ok"]
                              else "ada_masalah" if h in hit else "aman")
                    labels.append({**key, "heuristic": h, "status": status,
                                   "n_violations": sum(v["heuristic"] == h for v in r["violations"]),
                                   "prompt_version": r["prompt_version"]})
                for v in r["violations"]:
                    viols.append({**key, **v})
    for name, rows in (("labels_long.csv", labels), ("violations.csv", viols)):
        if rows:
            with open(os.path.join(OUT_DIR, name), "w", newline="", encoding="utf-8") as fh:
                w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
                w.writeheader()
                w.writerows(rows)
    n_err = sum(1 for l in labels if l["status"] == "parse_error") // 10
    print(f"{len(labels) // 10} output diringkas, {n_err} gagal parse -> {OUT_DIR}")
