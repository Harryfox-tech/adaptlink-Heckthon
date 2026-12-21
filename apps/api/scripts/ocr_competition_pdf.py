"""Optional local OCR for PDFs with unusable font maps. Does not approve numeric cells."""
from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import importlib.metadata
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.competition.prepare import sha256, write_json

_engine = None
_provider = "cpu"


def initialize(provider="cpu", device_id=0):
    from rapidocr_onnxruntime import RapidOCR
    import onnxruntime
    global _engine, _provider
    _engine = RapidOCR(intra_op_num_threads=1, inter_op_num_threads=1)
    _provider = provider
    if provider == "directml":
        if "DmlExecutionProvider" not in onnxruntime.get_available_providers():
            raise RuntimeError("本环境没有 DirectML；请使用独立 DirectML 环境或显式选择 cpu")
        for session in (_engine.text_det.infer.session, _engine.text_rec.session.session):
            session.set_providers([("DmlExecutionProvider", {"device_id": device_id}), "CPUExecutionProvider"])
            if session.get_providers()[0] != "DmlExecutionProvider":
                raise RuntimeError("DirectML 未实际启用，不冒充 GPU 识别结果")


def page_ocr(args):
    import fitz
    import numpy as np

    path, page_number, max_side = args
    with fitz.open(path) as document:
        page = document[page_number - 1]
        scale = max_side / max(page.rect.width, page.rect.height)
        pixmap = page.get_pixmap(matrix=fitz.Matrix(scale, scale), colorspace=fitz.csRGB, alpha=False)
        rgb = np.frombuffer(pixmap.samples, dtype=np.uint8).reshape(pixmap.height, pixmap.width, 3)
        result, timings = _engine(rgb[:, :, ::-1].copy(), use_cls=False)
        lines = [{"box": [[float(x), float(y)] for x, y in r[0]], "text": r[1], "confidence": float(r[2])} for r in result or []]
        return {"page": page_number, "width": pixmap.width, "height": pixmap.height, "lines": lines,
                "text": "\n".join(r["text"] for r in lines), "timings": timings, "provider": _provider,
                "review_status": "unreviewed_ocr_not_approved_numeric_data"}


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    import fitz
    import rapidocr_onnxruntime

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--workers", type=int, choices=range(1, 9), default=4)
    parser.add_argument("--max-side", type=int, default=1800)
    parser.add_argument("--pages", type=int, nargs="+")
    parser.add_argument("--provider", choices=["cpu", "directml"], default="cpu")
    parser.add_argument("--device-id", type=int, default=0)
    args = parser.parse_args()
    fingerprint = sha256(args.pdf)
    models = Path(rapidocr_onnxruntime.__file__).parent / "models"
    config = {"source": str(args.pdf.resolve()), "sha256": fingerprint, "engine": "rapidocr-onnxruntime",
              "version": importlib.metadata.version("rapidocr-onnxruntime"), "max_side": args.max_side,
              "model_hashes": {p.name: sha256(p) for p in models.glob("*.onnx")}, "use_cls": False, "cpu_threads_per_worker": 1}
    if args.provider != "cpu":
        config.update(provider=args.provider, device_id=args.device_id)
    signature = hashlib.sha256(json.dumps(config, sort_keys=True).encode()).hexdigest()
    args.output.mkdir(parents=True, exist_ok=True)
    with fitz.open(args.pdf) as document:
        total_pages = len(document)
    selected = sorted(set(args.pages or range(1, total_pages + 1)))
    if any(p < 1 or p > total_pages for p in selected):
        parser.error("页码超出文件范围")
    completed, pending = [], []
    for page in selected:
        cached = args.output / f"page-{page:04}.json"
        if cached.exists():
            value = json.loads(cached.read_text(encoding="utf-8"))
            if value.get("signature") == signature:
                completed.append(page)
                continue
        pending.append(page)
    write_json(args.output / "source.json", {**config, "signature": signature})
    with concurrent.futures.ProcessPoolExecutor(max_workers=args.workers, initializer=initialize, initargs=(args.provider, args.device_id)) as executor:
        futures = {executor.submit(page_ocr, (str(args.pdf), page, args.max_side)): page for page in pending}
        for future in concurrent.futures.as_completed(futures):
            page = futures[future]
            result = future.result()
            result["signature"] = signature
            write_json(args.output / f"page-{page:04}.json", result)
            completed.append(page)
            print(f"OCR {len(completed)}/{len(selected)} page={page}", flush=True)
    available = []
    for path in args.output.glob("page-*.json"):
        value = json.loads(path.read_text(encoding="utf-8"))
        if value.get("signature") == signature:
            available.append(value["page"])
    write_json(args.output / "manifest.json", {**config, "signature": signature, "source_pages": total_pages,
               "selected_pages": selected, "completed_pages": sorted(completed), "all_selected_completed": len(completed) == len(selected),
               "available_pages": sorted(set(available)), "all_source_pages_available": set(available) == set(range(1, total_pages + 1)),
               "note": "OCR 含坐标和置信度，表格重建与数字/单位/届别仍需人工复核，不覆盖原 PDF 或原始提取文本。"})


if __name__ == "__main__":
    main()
