from __future__ import annotations

import csv
import hashlib
import io
import json
import math
import re
import sqlite3
import unicodedata
import zipfile
from collections import Counter
from contextlib import closing
from datetime import date
from pathlib import Path

csv.field_size_limit(32 * 1024 * 1024)
VERSION = "competition-source-1"
JOB_COLUMNS = ["job_title", "skills", "description", "company", "region", "industry", "posted_at", "posted_year", "headcount", "salary_min", "salary_max", "salary_definition", "education", "experience", "category", "stock_code", "source_dataset", "source_file", "source_record", "source_group", "record_key"]
JOB_IMPORT_COLUMNS = [column for column in JOB_COLUMNS if column != "description"]


def write_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".partial")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")
    temporary.replace(path)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(8 * 1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def decoded_name(name: str) -> str:
    """Repair ZIP metadata only. Never apply this heuristic to source body text."""
    try:
        return name.encode("cp437").decode("utf-8")
    except UnicodeError:
        pass
    # Some Windows archives marked GBK-decoded UTF-8 names as UTF-8.
    try:
        return name.encode("gbk").decode("utf-8")
    except UnicodeError:
        return name


def ignored_member(name: str) -> bool:
    parts = name.replace("\\", "/").split("/")
    return "__MACOSX" in parts or any(p.startswith(".") for p in parts)


def inventory(root: Path) -> dict:
    files, archives = [], []
    for path in sorted(root.rglob("*")):
        if not path.is_file() or "AdaptLink-work" in path.relative_to(root).parts:
            continue
        stat = path.stat()
        entry = {"path": path.relative_to(root).as_posix(), "bytes": stat.st_size}
        files.append(entry)
        if path.suffix.lower() == ".zip":
            with zipfile.ZipFile(path) as archive:
                members = [{"name": decoded_name(i.filename), "stored_name": i.filename, "bytes": i.file_size, "compressed_bytes": i.compress_size, "crc32": f"{i.CRC:08x}"}
                           for i in archive.infolist() if not i.is_dir() and not ignored_member(i.filename)]
            archives.append({**entry, "members": members, "uncompressed_bytes": sum(i["bytes"] for i in members)})
    return {"version": VERSION, "source_root": str(root.resolve()), "files": files, "archives": archives,
            "note": "Archive listings are not row counts or full integrity tests. Raw ZIPs remain unchanged."}


def unpack_member(archive_path: Path, member_name: str, target: Path) -> dict:
    """Explicit destination avoids ZIP traversal and filename encoding collisions."""
    if target.resolve() == archive_path.resolve():
        raise ValueError("输出不能覆盖来源文件")
    target.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive_path) as archive:
        matches = [i for i in archive.infolist() if i.filename == member_name or decoded_name(i.filename) == member_name]
        if len(matches) != 1 or matches[0].is_dir():
            raise ValueError("压缩包成员不存在或名称不唯一")
        member = matches[0]
        part = target.with_suffix(target.suffix + ".partial")
        digest = hashlib.sha256()
        with archive.open(member) as stream, part.open("wb") as output:
            for block in iter(lambda: stream.read(8 * 1024 * 1024), b""):
                digest.update(block)
                output.write(block)
        part.replace(target)  # ZipExtFile has validated CRC at EOF.
    result = {"archive": str(archive_path.resolve()), "member": member.filename, "decoded_member": decoded_name(member.filename),
              "crc32": f"{member.CRC:08x}", "output": str(target.resolve()), "bytes": member.file_size, "sha256": digest.hexdigest()}
    write_json(target.with_suffix(target.suffix + ".source.json"), result)
    return result


def cleaned(value) -> str:
    return str(value or "").strip()


def identity(value: str) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKC", value)).strip()


def positive(value: str) -> float | None:
    try:
        number = float(value)
        return number if math.isfinite(number) and number > 0 else None
    except (ValueError, TypeError):
        return None


def normalize_job(raw: dict, dataset: str, source: str, record: int) -> tuple[dict, list[str]]:
    issues = []
    title, content = cleaned(raw.get("招聘岗位")), str(raw.get("职位描述") or "")
    posted, year = cleaned(raw.get("招聘发布日期")), ""
    raw_year = cleaned(raw.get("招聘发布年份"))
    if raw_year:
        try:
            n = float(raw_year)
            if not math.isfinite(n) or n != int(n) or not 1900 <= n <= 2100:
                raise ValueError()
            year = str(int(n))
        except ValueError:
            issues.append("invalid_year")
    if posted:
        try:
            posted = date.fromisoformat(posted).isoformat()
            if year and year != posted[:4]:
                issues.append("date_year_conflict")
            year = posted[:4]
        except ValueError:
            issues.append("invalid_date")
            posted = ""
    low, high = positive(raw.get("最低月薪")), positive(raw.get("最高月薪"))
    if low and high and low > high:
        issues.append("salary_order")
        low = high = None
    if not low and not high:
        issues.append("salary_unknown")
    number = cleaned(raw.get("招聘人数"))
    match = re.fullmatch(r"(\d+)(?:\.0)?\s*人?", number)
    headcount = int(match.group(1)) if match and int(match.group(1)) > 0 else None
    if headcount is None:
        issues.append("headcount_unknown")
    company, region = cleaned(raw.get("企业名称")), cleaned(raw.get("工作城市"))
    if not company:
        issues.append("company_missing")
    if not title:
        issues.append("title_missing")
    if not content.strip():
        issues.append("description_missing")
    if not region:
        issues.append("city_missing")
    if not year:
        issues.append("year_missing")
    code = cleaned(raw.get("关联股票代码"))
    if re.fullmatch(r"\d{1,6}(?:\.0)?", code):
        code = code.removesuffix(".0").zfill(6)
    key_parts = [identity(v) for v in (company, title, region, posted or year, content,
                 str(low), str(high), str(headcount), cleaned(raw.get("学历要求")), cleaned(raw.get("要求经验")))]
    # No company/day identity: do not collapse anonymous ads or unknown-date reposts.
    if not company or not posted:
        key_parts += [dataset, source, str(record)]
    key = hashlib.sha256(json.dumps(key_parts, ensure_ascii=False).encode("utf-8")).hexdigest()
    group = hashlib.sha256(identity(company).encode("utf-8")).hexdigest() if company else f"{dataset}:{source}:{record}"
    return dict(zip(JOB_COLUMNS, [title, content, content, company, region, cleaned(raw.get("上市公司行业")), posted, year,
                                 headcount, low, high, "人民币元/月；招聘声明区间，非毕业生实际起薪", cleaned(raw.get("学历要求")),
                                 cleaned(raw.get("要求经验")), cleaned(raw.get("招聘类别")), code, dataset, source, record, group, key])), issues


def iter_jobs(path: Path, dataset: str):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, strict=True)
        required = {"招聘岗位", "职位描述", "企业名称", "工作城市", "招聘发布日期", "招聘发布年份"}
        if not reader.fieldnames or len(reader.fieldnames) != len(set(reader.fieldnames)) or not required.issubset(reader.fieldnames):
            raise ValueError(f"{path.name}: 招聘表头缺失/重复；禁止按固定列序读取")
        for record, raw in enumerate(reader, 1):
            if None in raw or any(v is None for v in raw.values()):
                raise ValueError(f"{path.name}: 第 {record} 条 CSV 记录列数不符")
            job, issues = normalize_job(raw, dataset, path.name, record)
            yield job, issues


def profile_jobs(path: Path, dataset: str, output: Path, progress=None) -> dict:
    years, cities, industries, education, experience, issues = (Counter() for _ in range(6))
    rows, description_bytes = 0, 0
    for job, warnings in iter_jobs(path, dataset):
        rows += 1
        years[job["posted_year"] or "unknown"] += 1
        cities[job["region"] or "unknown"] += 1
        industries[job["industry"] or "unknown"] += 1
        education[job["education"] or "unknown"] += 1
        experience[job["experience"] or "unknown"] += 1
        issues.update(warnings)
        description_bytes += len(job["description"].encode("utf-8"))
        if progress and rows % 100000 == 0:
            progress(rows)
    result = {"version": VERSION, "source_file": str(path.resolve()), "sha256": sha256(path), "dataset": dataset, "records": rows,
              "counts_are": "全文件原始招聘记录，尚未跨源去重；不是职位存量或实际录用人数", "years": dict(sorted(years.items())),
              "cities": dict(cities.most_common()), "industries": dict(industries.most_common()), "education": dict(education.most_common()),
              "experience": dict(experience.most_common()), "issues": dict(issues), "description_bytes": description_bytes}
    write_json(output, result)
    return result


class CsvParts:
    """Files fit the existing 10 MiB / 20,000-record importer without truncation."""
    def __init__(self, root: Path, prefix: str, columns: list[str], max_bytes=9_000_000, max_rows=19000):
        self.root, self.prefix, self.columns = root, prefix, columns
        self.max_bytes, self.max_rows = max_bytes, max_rows
        self.files, self.stream = [], None
        self.size, self.rows, self.total = 0, 0, 0
        self.root.mkdir(parents=True, exist_ok=True)

    def encoded(self, row):
        text = io.StringIO(newline="")
        csv.writer(text, lineterminator="\n").writerow(row)
        return text.getvalue().encode("utf-8")

    def append(self, row: dict):
        data = self.encoded([row.get(c, "") if row.get(c) is not None else "" for c in self.columns])
        header = b"\xef\xbb\xbf" + self.encoded(self.columns)
        if len(header) + len(data) > self.max_bytes:
            raise ValueError("单条原文超过导入文件上限；需显式分段并保留段落来源，不能静默截断")
        if self.stream is None or self.size + len(data) > self.max_bytes or self.rows >= self.max_rows:
            self.close_part()
            path = self.root / f"{self.prefix}-{len(self.files)+1:04}.csv"
            self.stream = path.with_suffix(".partial").open("wb")
            self.stream.write(header)
            self.files.append({"file": path.name})
            self.size, self.rows = len(header), 0
        self.stream.write(data)
        self.size += len(data)
        self.rows += 1
        self.total += 1

    def close_part(self):
        if self.stream is None:
            return
        self.stream.close()
        target = self.root / self.files[-1]["file"]
        target.with_suffix(".partial").replace(target)
        self.files[-1].update(bytes=self.size, records=self.rows, sha256=sha256(target))
        self.stream = None

    def close(self):
        self.close_part()
        return self.files


def export_jobs(sources: list[tuple[str, Path]], output: Path, *, years: set[str], cities: set[str], title_pattern: str | None = None, progress=None) -> dict:
    if not years or not cities:
        raise ValueError("导出必须明确年份和城市范围，禁止暗中选择全国样本")
    if output.exists() and any(output.iterdir()):
        raise ValueError("导出目录必须为空，避免混入上次结果")
    output.mkdir(parents=True, exist_ok=True)
    regex = re.compile(title_pattern) if title_pattern else None
    # The mandatory skills field already contains the verbatim job description.
    # Do not duplicate it into a second large field / model input.
    parts = CsvParts(output, "jobs", JOB_IMPORT_COLUMNS)
    rejected, counts = Counter(), Counter()
    with closing(sqlite3.connect(output / "dedup.sqlite3")) as connection, closing(parts):
        connection.execute("create table seen (record_key text primary key, source_dataset text, source_file text, source_record integer)")
        with (output / "duplicate-references.csv").open("w", encoding="utf-8-sig", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(["record_key", "duplicate_dataset", "duplicate_file", "duplicate_record", "kept_dataset", "kept_file", "kept_record"])
            for dataset, path in sources:
                for job, issues in iter_jobs(path, dataset):
                    counts["scanned"] += 1
                    if progress and counts["scanned"] % 100000 == 0:
                        progress(dict(counts))
                    if job["posted_year"] not in years or job["region"] not in cities or (regex and not regex.search(job["job_title"])):
                        continue
                    counts["in_scope"] += 1
                    if {"title_missing", "description_missing", "invalid_date", "invalid_year", "date_year_conflict", "year_missing"}.intersection(issues):
                        rejected.update(issues)
                        counts["rejected"] += 1
                        continue
                    cursor = connection.execute("insert or ignore into seen values (?,?,?,?)", (job["record_key"], dataset, path.name, job["source_record"]))
                    if cursor.rowcount == 0:
                        counts["duplicate"] += 1
                        kept = connection.execute("select source_dataset,source_file,source_record from seen where record_key=?", (job["record_key"],)).fetchone()
                        writer.writerow([job["record_key"], dataset, path.name, job["source_record"], *kept])
                    else:
                        parts.append(job)
                        counts["exported"] += 1
                connection.commit()
    files = parts.close()
    total_bytes = sum(f["bytes"] for f in files)
    result = {"version": VERSION, "scope": {"years": sorted(years), "cities": sorted(cities), "title_regex": title_pattern},
              "sources": [{"dataset": d, "path": str(p.resolve()), "sha256": sha256(p)} for d, p in sources], "counts": dict(counts),
              "rejections": dict(rejected), "files": files, "total_import_bytes": total_bytes, "workspace_quota_bytes": 40 * 1024 * 1024,
              "jobs_fit_empty_workspace_quota": total_bytes <= 40 * 1024 * 1024,
              "notes": ["skills 字段保留职位描述原文，不表示已完成技能抽取。", "企业、岗位、城市、发布日期、原文、薪资、人数、学历及经验均相同的标准化键精确去重；近似重发未自动合并。",
                        "不是随机样本；包含所声明范围内的全部合格记录。40 MiB 为六类资料累计上限，现有其他资料也占用容量；超过时须缩小明确范围，不能默默抽样。",
                        "训练/评测按 source_group（企业）及时间隔离；不得随机拆分近重复岗位。"]}
    write_json(output / "manifest.json", result)
    return result


def business_summary(archive_path: Path, output: Path) -> dict:
    provinces, industries, years, statuses = (Counter() for _ in range(4))
    rows = subjects = 0
    with zipfile.ZipFile(archive_path) as archive:
        matches = [i for i in archive.infolist() if not ignored_member(i.filename) and i.filename.endswith("04_agg_prov_year_industry_status.csv")]
        if len(matches) != 1:
            raise ValueError("未找到唯一的全量工商聚合表")
        member = matches[0]
        with io.TextIOWrapper(archive.open(member), encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream, strict=True)
            for row in reader:
                count = int(row["主体数"])
                if count < 0:
                    raise ValueError("工商主体数量不能为负数")
                rows += 1
                subjects += count
                provinces[row["省份"]] += count
                industries[row["行业一级"]] += count
                years[row["成立年份"]] += count
                statuses[row["登记状态"]] += count
    result = {"version": VERSION, "archive": str(archive_path.resolve()), "member": member.filename, "crc32": f"{member.CRC:08x}",
              "aggregate_rows": rows, "sum_subjects": subjects, "provinces": dict(provinces.most_common()), "industries": dict(industries.most_common()),
              "establishment_years": dict(sorted(years.items())), "snapshot_statuses": dict(statuses.most_common()),
              "definition": "全量来源按成立年份、地区、行业及导出时点状态的聚合；不是各年企业存量、历史存活率或岗位需求量。",
              "requires_review": "来源字典声明主体数和去重口径，不通过 UID 推导新去重规则；注册资本不是实缴资本或岗位数。"}
    write_json(output, result)
    return result


def prepare_documents(paths: list[Path], output: Path, progress=None) -> dict:
    from docx import Document
    from pypdf import PdfReader

    if output.exists() and (output / "manifest.json").exists():
        raise ValueError("文档输出目录已有完成清单，请使用新目录")
    output.mkdir(parents=True, exist_ok=True)
    seen, entries, failures = {}, [], []
    for path in paths:
        try:
            fingerprint = sha256(path)
        except OSError as exc:
            failures.append({"source": str(path), "reason": f"{type(exc).__name__}: {str(exc)[:300]}"})
            continue
        if fingerprint in seen:
            seen[fingerprint]["duplicates"].append(str(path.resolve()))
            continue
        try:
            if path.suffix.lower() == ".pdf":
                pages = [{"page": i+1, "text": page.extract_text() or ""} for i, page in enumerate(PdfReader(path).pages)]
            elif path.suffix.lower() == ".docx":
                doc = Document(path)
                pages = [{"section": "paragraphs", "text": "\n".join(p.text for p in doc.paragraphs)},
                         *[{"section": f"table-{i+1}", "text": "\n".join("\t".join(c.text for c in row.cells) for row in table.rows)} for i, table in enumerate(doc.tables)]]
            else:
                failures.append({"source": str(path), "reason": "不支持旧 .doc；保留原件，需显式转换后再提取"})
                continue
            target = output / f"{fingerprint}.json"
            write_json(target, {"source": str(path.resolve()), "sha256": fingerprint, "sections": pages})
            item = {"source": str(path.resolve()), "sha256": fingerprint, "text_file": target.name, "sections": len(pages),
                    "empty_sections": [p.get("page", p.get("section")) for p in pages if not p["text"].strip()],
                    "characters": sum(len(p["text"]) for p in pages), "duplicates": [], "table_review": "原文提取不代表表格数值/单位已校对"}
            seen[fingerprint] = item
            entries.append(item)
        except Exception as exc:
            failures.append({"source": str(path), "reason": f"{type(exc).__name__}: {str(exc)[:300]}"})
        if progress:
            progress(len(entries), len(failures))
    result = {"version": VERSION, "documents": entries, "failures": failures,
              "note": "页码为 PDF 物理页。出版年份不等于毕业届别；毕业去向落实率不等于受雇就业率；毕业半年后月收入不等于招聘起薪。"}
    write_json(output / "manifest.json", result)
    audit_document_text(output)
    return result


def text_quality(text: str) -> dict:
    controls = sum(unicodedata.category(c) == "Cc" and c not in "\n\r\t" for c in text)
    replacements = text.count("\ufffd")
    denominator = max(1, len(text))
    return {"characters": len(text), "invalid_controls": controls, "replacement_characters": replacements,
            "needs_encoding_or_ocr_review": controls / denominator > 0.005 or replacements / denominator > 0.005}


def audit_document_text(output: Path) -> dict:
    manifest = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
    tables = []
    for entry in manifest["documents"]:
        source = json.loads((output / entry["text_file"]).read_text(encoding="utf-8"))
        suspect = []
        for section in source["sections"]:
            quality = text_quality(section["text"])
            page = section.get("page", section.get("section"))
            if quality["needs_encoding_or_ocr_review"]:
                suspect.append({"section": page, **quality})
                continue
            # Keep candidate coordinates, not unverified numeric cells.
            for line in section["text"].splitlines():
                if re.match(r"^\s*表\s*\d+\s*[-－—]\s*\d+", line):
                    tables.append({"source": entry["source"], "sha256": entry["sha256"], "section": page,
                                   "heading": line.strip(), "status": "candidate_requires_cell_unit_cohort_review"})
        entry["suspect_text_sections"] = suspect
        mostly_empty = entry["source"].lower().endswith(".pdf") and len(entry["empty_sections"]) > max(3, entry["sections"] / 2)
        entry["mostly_empty_requires_image_review"] = mostly_empty
        entry["text_status"] = "encoding_or_ocr_review_required" if suspect or mostly_empty else "extracted_requires_content_review"
    write_json(output / "manifest.json", manifest)
    write_json(output / "table-candidates.json", tables)
    return {"documents": len(manifest["documents"]), "suspect_documents": sum(d["text_status"] == "encoding_or_ocr_review_required" for d in manifest["documents"]), "table_candidates": len(tables)}


def link_ocr_evidence(output: Path, roots: list[Path]) -> dict:
    """Join completed OCR runs by source SHA; CPU/GPU partial runs retain their own signatures."""
    runs = {}
    for root in roots:
        candidates = ([root / "manifest.json"] if (root / "manifest.json").exists() else []) + list(root.glob("*/manifest.json"))
        for path in candidates:
            metadata = json.loads(path.read_text(encoding="utf-8"))
            if metadata.get("engine") != "rapidocr-onnxruntime" or not metadata.get("all_selected_completed"):
                continue
            pages = []
            for page in metadata["completed_pages"]:
                value = json.loads((path.parent / f"page-{page:04}.json").read_text(encoding="utf-8"))
                if value.get("signature") != metadata.get("signature") or value.get("page") != page:
                    raise ValueError(f"OCR 页签名或页码不一致：{path.parent.name}/{page}")
                pages.append(page)
            runs.setdefault(metadata["sha256"], []).append({"directory": str(path.parent.resolve()), "signature": metadata["signature"],
                         "provider": metadata.get("provider", "cpu"), "pages": sorted(pages)})
    manifest = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
    flagged, covered, total_pages = 0, 0, 0
    for entry in manifest["documents"]:
        found = runs.get(entry["sha256"], [])
        available = {page for run in found for page in run["pages"]}
        required = set(range(1, entry["sections"] + 1)) if entry.get("mostly_empty_requires_image_review") else {s["section"] for s in entry.get("suspect_text_sections", [])}
        missing = required - available
        entry.update(ocr_runs=found, ocr_covered_pages=sorted(available), ocr_missing_flagged_pages=sorted(missing),
                     ocr_status=("missing_flagged_pages" if missing else "covered_requires_content_review") if required else "not_flagged")
        total_pages += len(available)
        if required:
            flagged += 1
            covered += int(not missing)
    write_json(output / "manifest.json", manifest)
    result = {"flagged_documents": flagged, "flagged_documents_covered": covered, "ocr_pages": total_pages,
              "all_flagged_covered": covered == flagged, "note": "覆盖只证明标记页已有 OCR，数字、单位、届别和语义仍待复核；一般空白页另保留供检查。"}
    write_json(output / "ocr-index.json", result)
    return result
