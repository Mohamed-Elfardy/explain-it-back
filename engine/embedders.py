"""Optional local multilingual sentence-embedding backend.

Design rule for this project: a missing model is a normal state, not an error.
`load_embedder()` returns None and the engine keeps working on its lexical
matcher.

The shipped backend is a quantised int8 ONNX build of
`sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` (118 MB), run
with onnxruntime. It is free, open-weight, needs no API key and no account, and
after the one-time download it runs fully offline on a laptop CPU.

    python scripts/fetch_model.py      # one-time download (~118 MB)
    python app.py --embedder auto      # uses it if present, else falls back

Nothing here is required for the app to start.
"""
from __future__ import annotations

import math
import os
from typing import Optional

HF_REPO = "Xenova/paraphrase-multilingual-MiniLM-L12-v2"
HF_FILES = ("tokenizer.json", "onnx/model_quantized.onnx")
MAX_TOKENS = 256


def _l2(v: list[float]) -> list[float]:
    n = math.sqrt(sum(x * x for x in v)) or 1.0
    return [x / n for x in v]


def dot(a: list[float], b: list[float]) -> float:
    if not a or not b:
        return 0.0
    return sum(x * y for x, y in zip(a, b))


class Embedder:
    """Wraps a backend with a per-process cache keyed on the text itself."""

    name = "base"
    model_id = ""

    def __init__(self) -> None:
        self._cache: dict[str, list[float]] = {}

    def _encode_raw(self, texts: list[str]) -> list[list[float]]:
        raise NotImplementedError

    def encode(self, texts: list[str], cache_key: str | None = None) -> list[list[float]]:
        prefix = cache_key or ""
        missing = [t for t in texts if f"{prefix}{t}" not in self._cache]
        if missing:
            for text, vec in zip(missing, self._encode_raw(missing)):
                self._cache[f"{prefix}{text}"] = _l2(vec)
        return [self._cache[f"{prefix}{t}"] for t in texts]


class OnnxMiniLM(Embedder):
    """int8 ONNX multilingual MiniLM: 384-dim sentence embeddings on CPU."""

    name = "onnx"
    model_id = f"{HF_REPO} (int8 ONNX)"

    def __init__(self, local_files_only: bool = True, threads: int = 2) -> None:
        super().__init__()
        import numpy as np  # noqa: F401  (onnxruntime needs it anyway)
        import onnxruntime as ort
        from huggingface_hub import hf_hub_download
        from tokenizers import Tokenizer

        paths = {f: hf_hub_download(HF_REPO, f, local_files_only=local_files_only)
                 for f in HF_FILES}
        self._tok = Tokenizer.from_file(paths["tokenizer.json"])
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = threads
        opts.log_severity_level = 3
        self._sess = ort.InferenceSession(paths["onnx/model_quantized.onnx"], opts,
                                          providers=["CPUExecutionProvider"])
        self._input_names = {i.name for i in self._sess.get_inputs()}

    def _encode_raw(self, texts: list[str]) -> list[list[float]]:
        import numpy as np

        out: list[list[float]] = []
        for text in texts:
            enc = self._tok.encode(text)
            ids = enc.ids[:MAX_TOKENS] or [0]
            mask = [1] * len(ids)
            feed = {
                "input_ids": np.array([ids], dtype=np.int64),
                "attention_mask": np.array([mask], dtype=np.int64),
            }
            if "token_type_ids" in self._input_names:
                feed["token_type_ids"] = np.zeros((1, len(ids)), dtype=np.int64)
            hidden = self._sess.run(None, feed)[0][0]              # [tokens, 384]
            m = np.array(mask, dtype=np.float32)[:, None]
            vec = (hidden * m).sum(axis=0) / m.sum()               # mean pooling
            out.append([float(x) for x in vec])
        return out


def load_embedder(kind: str = "auto", allow_download: bool = False,
                  verbose: bool = True) -> Optional[Embedder]:
    """kind: "auto" | "onnx" | "lexical"."""
    if kind in ("lexical", "none", ""):
        return None
    if not allow_download:
        os.environ.setdefault("HF_HUB_OFFLINE", "1")
    try:
        emb = OnnxMiniLM(local_files_only=not allow_download)
        if verbose:
            print(f"[engine] embedding backend: {emb.model_id}", flush=True)
        return emb
    except Exception as exc:  # noqa: BLE001 - any failure means "no model here"
        if verbose:
            reason = f"{type(exc).__name__}: {str(exc)[:140]}"
            print(f"[engine] no local embedding model ({reason}) -> lexical matcher", flush=True)
        return None


def describe_engine(emb: Optional[Embedder]) -> dict:
    if emb is None:
        return {"backend": "lexical", "model_id": None,
                "label_ar": "مطابقة بدون موديل (حروف وكلمات)"}
    return {"backend": emb.name, "model_id": emb.model_id,
            "label_ar": "إمبيدينج محلي (ميندي إل إم متعدد اللغات، int8)"}
