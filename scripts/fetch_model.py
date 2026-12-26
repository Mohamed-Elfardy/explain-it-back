#!/usr/bin/env python3
"""One-time download of the local embedding model (~118 MB, free, open weights).

    python scripts/fetch_model.py

After this finishes, `python app.py --embedder auto` runs fully offline.
Nothing in the app requires this step: without the model it uses the lexical matcher.
"""
from huggingface_hub import hf_hub_download

REPO = "Xenova/paraphrase-multilingual-MiniLM-L12-v2"
FILES = ("tokenizer.json", "onnx/model_quantized.onnx", "config.json")

if __name__ == "__main__":
    for f in FILES:
        path = hf_hub_download(REPO, f)
        print(f"ok  {f}  ->  {path}")
    print("\ndone. now run:  python app.py --embedder auto")
