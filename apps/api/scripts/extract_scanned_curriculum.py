import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.competition.scanned import extract_scanned

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="扫描培养方案网格提取，保留OCR原值和单元格复核记录")
    for arg in ("pdf", "ocr", "review", "output"):
        parser.add_argument(arg, type=Path)
    args = parser.parse_args()
    result = extract_scanned(args.pdf, args.ocr, json.loads(args.review.read_text(encoding="utf-8")), args.output)
    print("coded_courses", len(result["courses"]), "uncoded_requirements", len(result["uncoded_requirements"]))
