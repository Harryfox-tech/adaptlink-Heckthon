"""Offline extraction of ruled scanned course tables, with explicit cell review."""
from __future__ import annotations

import json
import re
from pathlib import Path

from .prepare import sha256, write_json


def line_centers(values):
    groups = []
    for i in values:
        if not groups or i > groups[-1][-1] + 2:
            groups.append([])
        groups[-1].append(i)
    return [sum(g) / len(g) for g in groups]


def extract_scanned(pdf: Path, ocr: Path, review: dict, output: Path) -> dict:
    import cv2
    import fitz
    import numpy as np
    from rapidocr_onnxruntime import RapidOCR

    signature = sha256(pdf)
    provenance = json.loads((ocr / "source.json").read_text(encoding="utf-8"))
    if provenance["sha256"] != signature or review["sha256"] != signature:
        raise ValueError("扫描件、OCR 或单元格复核记录不是同一份原件")
    engine = None
    courses, uncoded, pages = [], [], []
    with fitz.open(pdf) as doc:
        for n in range(1, len(doc) + 1):
            data = json.loads((ocr / f"page-{n:04}.json").read_text(encoding="utf-8"))
            if data["signature"] != provenance["signature"]:
                raise ValueError("OCR 页签名不一致")
            pages.append({"page": n, "text": data["text"], "method": "ocr_unreviewed"})
            if n not in review["course_pages"]:
                continue
            page = doc[n - 1]
            scale = provenance["max_side"] / max(page.rect.width, page.rect.height)
            pix = page.get_pixmap(matrix=fitz.Matrix(scale, scale), colorspace=fitz.csRGB, alpha=False)
            rgb = np.frombuffer(pix.samples, np.uint8).reshape(pix.height, pix.width, 3)
            gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
            _, binary = cv2.threshold(gray, 185, 255, cv2.THRESH_BINARY_INV)
            vertical = cv2.morphologyEx(binary, cv2.MORPH_OPEN, np.ones((100, 1), np.uint8))
            horizontal = cv2.morphologyEx(binary, cv2.MORPH_OPEN, np.ones((1, 180), np.uint8))
            xs = line_centers(np.where((vertical > 0).sum(axis=0) > pix.height * .27)[0])
            ys = line_centers(np.where((horizontal > 0).sum(axis=1) > pix.width * .65)[0])
            if len(xs) != 16 or len(ys) < 10:
                raise ValueError(f"第 {n} 页课程表网格改变，需检查列位置")
            for top, bottom in zip(ys[:-1], ys[1:]):
                cells = []
                for left, right in zip(xs[:-1], xs[1:]):
                    found = []
                    for line in data["lines"]:
                        x = sum(p[0] for p in line["box"]) / 4
                        y = sum(p[1] for p in line["box"]) / 4
                        if left < x < right and top < y < bottom:
                            found.append((y, line["text"]))
                    cells.append(" ".join(s for _, s in sorted(found)).strip())
                if not cells[3] or "课程名称" in cells[3] or bottom - top >= 200:
                    continue
                original = cells.copy()
                code = cells[2]
                if not re.fullmatch(r"[BT][A-Z0-9]{9}", code):
                    uncoded.append({"page": n, "cells": cells, "note": "非独立编码要求，不强配课程代码或缺失学分"})
                    continue
                numeric = re.compile(r"\d+(?:\.\d+)?")
                patches = review.get("cell_corrections", {}).get(code, {})
                inferred = []
                for k in range(4, 9):
                    if str(k) in patches:
                        cells[k] = str(patches[str(k)])
                    elif not numeric.fullmatch(cells[k]):
                        if engine is None:
                            engine = RapidOCR(intra_op_num_threads=1, inter_op_num_threads=1)
                        crop = rgb[int(top) + 3:int(bottom) - 2, int(xs[k]) + 3:int(xs[k + 1]) - 2, ::-1].copy()
                        crop = cv2.copyMakeBorder(crop, 5, 5, 10, 10, cv2.BORDER_CONSTANT, value=(255, 255, 255))
                        recognized, _ = engine.text_rec([crop])
                        candidate = recognized[0][0].strip()
                        if numeric.fullmatch(candidate):
                            cells[k] = candidate
                            inferred.append(k)
                    if not numeric.fullmatch(cells[k]):
                        raise ValueError(f"{code} 第 {n} 页第 {k} 列数字仍需复核，不能自动补零")
                if "3" in patches:
                    cells[3] = patches["3"]
                credits, hours, theory, experiment, practice = map(float, cells[4:9])
                if hours != theory + experiment + practice:
                    raise ValueError(f"{code} 学时不守恒，需复核扫描数字")
                courses.append({"course_id": code, "name": cells[3], "credits": credits, "hours": int(hours),
                                "theory_hours": int(theory), "experiment_hours": int(experiment), "practice_hours": int(practice),
                                "version": 2024, "source_id": signature[:24], "page": n, "sha256": signature,
                                "quote": " | ".join(original), "extraction_method": "ocr_grid_with_recorded_cell_review",
                                "reviewed_fields": sorted(patches), "recovered_numeric_columns": inferred,
                                "requirement": cells[11] or "合并单元格，见原表", "year_raw": cells[9], "term_raw": cells[10],
                                "bbox": [xs[2], top, xs[-1], bottom], "image_size": [pix.width, pix.height],
                                "credit_scope": "包括选修可选项；不把全部记录学分相加作为毕业要求"})
    if len({c["course_id"] for c in courses}) != len(courses):
        raise ValueError("扫描课程表出现重复代码")
    result = {"sha256": signature, "pages": pages, "courses": courses, "uncoded_requirements": uncoded,
              "review": review, "ocr_signature": provenance["signature"], "format": "reviewed-scan-curriculum-1"}
    write_json(output, result)
    return result
