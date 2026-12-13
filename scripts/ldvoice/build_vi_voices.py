#!/usr/bin/env python3
"""Build LDVoice's bundled Vietnamese voice library from the ViMD dataset.

ViMD (huggingface.co/datasets/nguyendv02/ViMD_Dataset, EMNLP 2024) is
CC BY-NC-ND 4.0 and labels each utterance with province, region, gender,
speaker and transcript. For each region x gender we keep the cleanest speakers
and take one whole 6-15 s utterance each, unaltered apart from the format change
to 24 kHz mono 16-bit WAV (no excerpting, gain or effects: the licence allows
sharing, not adaptation). Output: <out>/voices.json + WAVs.

Usage: python build_vi_voices.py --out backend/assets/vi_voices [--per-group 4]
"""
import argparse, glob, hashlib, io, json, os, subprocess, sys
import numpy as np, pandas as pd
from huggingface_hub import snapshot_download

SR = 24000
DIALECT_VI = {"north": "Bắc", "central": "Trung", "south": "Nam"}
NAMES = {
    ("north", "female"): ["Hà My", "Ngọc Lan", "Thu Trang", "Minh Thư", "Bảo Ngọc", "Diệu Linh"],
    ("north", "male"): ["Quang Huy", "Đức Anh", "Tuấn Minh", "Hoàng Nam", "Việt Hùng", "Thành Long"],
    ("central", "female"): ["Hoài Thương", "Thanh Hương", "Phương Thảo", "Kim Ngân", "Mỹ Hạnh", "Hồng Nhung"],
    ("central", "male"): ["Văn Hiếu", "Công Phúc", "Hữu Thắng", "Đình Trọng", "Quốc Bảo", "Minh Khang"],
    ("south", "female"): ["Ngọc Hân", "Thùy Vân", "Cẩm Tú", "Bích Trâm", "Yến Nhi", "Tường Vy"],
    ("south", "male"): ["Gia Huy", "Tấn Phát", "Hoàng Phúc", "Thanh Tâm", "Trọng Nhân", "Khánh Duy"],
}


def decode(b):
    p = subprocess.run(["ffmpeg", "-v", "error", "-i", "pipe:0", "-ac", "1", "-ar", str(SR), "-f", "f32le", "pipe:1"],
                       input=b, capture_output=True, check=True)
    return np.frombuffer(p.stdout, dtype=np.float32).copy()


def trim(x, thr_db=-40):
    frame = 480
    n = len(x) // frame
    if n < 3:
        return x
    e = 20 * np.log10(np.sqrt((x[: n * frame].reshape(n, frame) ** 2).mean(1)) + 1e-9)
    peak = e.max()
    on = np.where(e > peak + thr_db)[0]
    if len(on) == 0:
        return x
    a, b = max(on[0] - 5, 0), min(on[-1] + 6, n)
    return x[a * frame: b * frame]


def quality(x):
    frame = 480
    n = len(x) // frame
    e = np.sqrt((x[: n * frame].reshape(n, frame) ** 2).mean(1)) + 1e-9
    db = 20 * np.log10(e)
    snr = np.percentile(db, 90) - np.percentile(db, 10)
    clip = float((np.abs(x) > 0.99).mean())
    speech_ratio = float((db > np.percentile(db, 90) - 25).mean())
    return snr - 200 * clip + 5 * min(speech_ratio, 0.85)


def norm(x, target_db=-20.0):
    rms = np.sqrt((x ** 2).mean()) + 1e-9
    y = x * (10 ** (target_db / 20) / rms)
    peak = np.abs(y).max()
    if peak > 0.95:
        y *= 0.95 / peak
    fade = int(0.02 * SR)
    y[:fade] *= np.linspace(0, 1, fade); y[-fade:] *= np.linspace(1, 0, fade)
    return y


def wav_bytes(x):
    import wave
    b = io.BytesIO()
    with wave.open(b, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())
    return b.getvalue()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--per-group", type=int, default=4)
    a = ap.parse_args()
    root = snapshot_download("nguyendv02/ViMD_Dataset", repo_type="dataset", allow_patterns=["data/test-*", "README.md"])
    files = sorted(glob.glob(os.path.join(root, "data", "*.parquet")))
    print("parquet files:", len(files), flush=True)
    df = pd.concat([pd.read_parquet(f) for f in files], ignore_index=True)
    print(df.columns.tolist(), len(df), flush=True)
    print(df.drop(columns=["audio"]).head(3).to_string(), flush=True)
    spk_col = "speakerID"
    df["dialect"] = df["region"].astype(str).str.lower().str.strip()
    df["gender"] = df["gender"].astype(str).str.lower().map(lambda g: "female" if g in ("female", "0", "nu", "nữ") else "male" if g in ("male", "1", "nam") else g)
    print(df.groupby(["dialect", "gender"])[spk_col].nunique(), flush=True)
    os.makedirs(a.out, exist_ok=True)
    items, chosen = [], []
    for (dialect, gender), names in NAMES.items():
        sub = df[(df.dialect == dialect) & (df.gender == gender)]
        cands = []
        for spk, g in sub.groupby(spk_col):
            best = None
            for _, row in g.iterrows():
                audio = row["audio"]
                try:
                    x = decode(audio["bytes"])
                except Exception:
                    continue
                d = len(x) / SR
                if d < 6 or d > 15:
                    continue
                q = quality(x)
                if best is None or q > best[0]:
                    best = (q, x, str(row.get("text") or ""), str(row.get("province_name") or ""))
            if best:
                cands.append((best[0], spk, best[1], best[2], best[3]))
        cands.sort(key=lambda c: -c[0])
        print(dialect, gender, "candidates", len(cands), [round(c[0], 1) for c in cands[:8]], flush=True)
        for i, (q, spk, x, text, province) in enumerate(cands[: a.per_group]):
            region = DIALECT_VI[dialect]
            name = f"{names[i]} - Miền {region}" + (f" ({province})" if province else "")
            vid = f"ldv_vi_{dialect}_{gender}_{i + 1}"
            data = wav_bytes(x)
            fn = f"{vid}.wav"
            open(os.path.join(a.out, fn), "wb").write(data)
            items.append({
                "id": vid, "type": "voice", "name": name, "use_case": "conversational",
                "language": "Vietnamese",
                "facets": {"gender": gender, "age": None, "pitch": None, "accent": None, "whisper": False,
                            "lang": "Vietnamese", "region": region, "province": province},
                "description": f"Giọng {'nữ' if gender == 'female' else 'nam'} miền {region}, mẫu thật từ bộ dữ liệu ViMD.",
                "audio": {"url": f"bundled:{fn}", "sha256": hashlib.sha256(data).hexdigest(), "ref_text": text},
                "author": f"ViMD speaker {spk}", "license": "CC-BY-ND-4.0", "source": "ldvoice",
                "added_at": "2026-12-13",
            })
            chosen.append((vid, spk, round(q, 1), round(len(x) / SR, 1)))
    manifest = {"schema_version": 1, "name": "LDVoice Vietnamese voices", "items": items, "packs": [
        {"id": "ldv_vi_regions", "name": "Giọng Việt 3 miền", "item_ids": [i["id"] for i in items]}]}
    json.dump(manifest, open(os.path.join(a.out, "voices.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    open(os.path.join(a.out, "ATTRIBUTION.md"), "w", encoding="utf-8").write(
        "Các mẫu giọng voices.json lấy nguyên câu từ bộ dữ liệu ViMD "
        "(Multi-Dialect Vietnamese, EMNLP 2024, https://huggingface.co/datasets/nguyendv02/ViMD_Dataset), "
        "giấy phép CC BY-NC-ND 4.0: chỉ dùng phi thương mại, không chỉnh sửa mẫu gốc "
        "(chỉ đổi định dạng sang WAV 24 kHz).\n")
    for c in chosen:
        print(*c)


if __name__ == "__main__":
    main()
