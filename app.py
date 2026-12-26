#!/usr/bin/env python3
"""قولها بكلامك - a local, offline, Arabic-first "explain it back" diagnostic.

    python app.py                      # lexical fallback, no model, no download
    python app.py --embedder auto      # uses the local ONNX model if present
    python app.py --embedder onnx --download   # first run: fetch the model once

Standard library only for the server. The embedding backend is optional.
"""
from __future__ import annotations

import argparse
import json
import mimetypes
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from engine import Engine, compare_attempts, describe_engine, load_embedder

ROOT = Path(__file__).resolve().parent
WEB = ROOT / "web"

STATE: dict = {}


def meta() -> dict:
    eng: Engine = STATE["engine"]
    return {
        "concepts": [
            {
                "id": c.id,
                "title_ar": c.title_ar,
                "subject_ar": c.subject_ar,
                "summary_ar": c.summary_ar,
                "misconceptions": [
                    {"id": m.id, "label_ar": m.label_ar, "wrong_idea_ar": m.wrong_idea_ar,
                     "probe_ar": m.probe_ar}
                    for m in c.misconceptions
                ],
            }
            for c in eng.library.concepts
        ],
        "engine": describe_engine(eng.embedder),
        "thresholds": {"tau": eng.tau, "tau_correct": eng.tau_correct, "margin": eng.margin},
        "library": eng.library.stats(),
    }


class Handler(BaseHTTPRequestHandler):
    server_version = "QolhaBekalamak/1.0"

    def log_message(self, fmt, *args):  # keep the console quiet during a demo
        pass

    # -- helpers ---------------------------------------------------------
    def _send(self, code: int, body: bytes, ctype: str) -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, obj, code: int = 200) -> None:
        self._send(code, json.dumps(obj, ensure_ascii=False).encode("utf-8"),
                   "application/json; charset=utf-8")

    def _body(self) -> dict:
        n = int(self.headers.get("Content-Length") or 0)
        if not n:
            return {}
        try:
            return json.loads(self.rfile.read(n).decode("utf-8"))
        except json.JSONDecodeError:
            return {}

    # -- routes -----------------------------------------------------------
    def do_GET(self) -> None:  # noqa: N802
        path = self.path.split("?", 1)[0]
        if path == "/api/meta":
            self._json(meta())
            return
        if path == "/api/health":
            self._json({"ok": True})
            return
        if path in ("/", "/index.html"):
            path = "/index.html"
        target = (WEB / path.lstrip("/")).resolve()
        if not str(target).startswith(str(WEB)) or not target.is_file():
            self._send(404, b"not found", "text/plain; charset=utf-8")
            return
        ctype = mimetypes.guess_type(str(target))[0] or "application/octet-stream"
        if target.suffix == ".js":
            ctype = "application/javascript; charset=utf-8"
        elif target.suffix in (".html", ".css"):
            ctype += "; charset=utf-8"
        self._send(200, target.read_bytes(), ctype)

    def do_POST(self) -> None:  # noqa: N802
        eng: Engine = STATE["engine"]
        data = self._body()
        try:
            if self.path == "/api/diagnose":
                concept_id = data.get("concept_id", "")
                text = (data.get("text") or "").strip()
                if not concept_id or not text:
                    self._json({"error": "concept_id and text are required"}, 400)
                    return
                d = eng.diagnose(concept_id, text)
                self._json({"diagnosis": d.to_dict(), "engine": describe_engine(eng.embedder)})
                return
            if self.path == "/api/compare":
                concept_id = data.get("concept_id", "")
                first = (data.get("first") or "").strip()
                second = (data.get("second") or "").strip()
                if not (concept_id and first and second):
                    self._json({"error": "concept_id, first and second are required"}, 400)
                    return
                b = eng.diagnose(concept_id, first)
                a = eng.diagnose(concept_id, second)
                self._json({"before": b.to_dict(), "after": a.to_dict(),
                            "compare": compare_attempts(b, a)})
                return
        except KeyError as exc:
            self._json({"error": f"unknown concept {exc}"}, 404)
            return
        self._json({"error": "not found"}, 404)


def main() -> None:
    ap = argparse.ArgumentParser(description="قولها بكلامك - explain it back, Arabic first")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--embedder", default="auto", choices=["auto", "onnx", "lexical"])
    ap.add_argument("--download", action="store_true",
                    help="allow the one-time download of the local embedding model")
    ap.add_argument("--open", action="store_true", help="open the browser on start")
    args = ap.parse_args()

    embedder = load_embedder(args.embedder, allow_download=args.download)
    engine = Engine(embedder=embedder)
    STATE["engine"] = engine

    url = f"http://{args.host}:{args.port}/"
    print(f"[app] {url}")
    print(f"[app] engine: {engine.engine_name} | tau={engine.tau} "
          f"tau_correct={engine.tau_correct} margin={engine.margin}")
    print(f"[app] library: {engine.library.stats()}")
    if args.open:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    ThreadingHTTPServer((args.host, args.port), Handler).serve_forever()


if __name__ == "__main__":
    main()
