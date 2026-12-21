"""Prepare student-owned practice inputs without creating sessions or scores."""
from __future__ import annotations

import io
import re
import threading
from functools import lru_cache
from pathlib import PurePosixPath
from zipfile import BadZipFile, ZipFile

from app.core.config import get_settings
from app.services.application_service import get_open_job_for_application, get_resume_draft
from app.services.simulator_v2_artifacts import MAX_BYTES, extract_artifact
from app.services.simulator_v2_context import learning_context
from app.services.simulator_v2_repository import StoreError, repository

FORMATS = {".pdf", ".md", ".txt", ".png"}
TOPICS = {
    "project": ("平衡课程与项目进度", "根据任务和截止时间安排优先级，说明哪些任务需要协商调整。",
                (("任务与目标", r"任务|项目|课程|负责|目标|交付"), ("截止与安排", r"截止|下周|今天|周[一二三四五六日]|计划|进度|时间"),
                 ("冲突与卡点", r"冲突|困难|风险|延期|缺少|问题|来不及"))),
    "mentor": ("向导师汇报进度", "先说明已完成事项，再汇报卡点和需要导师确认的下一步。",
               (("已完成事项", r"完成|已做|结果|阶段|验证"), ("问题与卡点", r"问题|困难|风险|卡住|未完成|失败"),
                ("计划与请求", r"下一步|计划|打算|需要|请|希望"))),
    "team": ("小组讨论与分工", "根据记录中的不同意见，先确认共识，再请成员一起决定分工和下一次检查点。",
             (("明确分歧", r"反对|不同意|分歧|担心|但是|不过|不太"), ("提出方案", r"建议|可以|我认为|要不|分工"),
              ("确认行动", r"同意|确认|负责|交付|进度|截止"))),
}
OCR_LOCK = threading.Lock()


@lru_cache(maxsize=1)
def _ocr_engine():
    from rapidocr_onnxruntime import RapidOCR
    return RapidOCR(intra_op_num_threads=1, inter_op_num_threads=1)


def _png_lines(content: bytes) -> list[str]:
    from PIL import Image
    try:
        with Image.open(io.BytesIO(content), formats=["PNG"]) as image:
            if image.width * image.height > 8_000_000:
                raise ValueError("截图像素过多，请裁剪到需要练习的区域")
            import numpy as np
            with OCR_LOCK:
                results, _ = _ocr_engine()(np.asarray(image.convert("RGB"))[:, :, ::-1].copy())
    except ImportError as exc:
        raise ValueError("图片文字识别暂不可用，可先粘贴相关文字或上传 Markdown") from exc
    except (OSError, SyntaxError, Image.DecompressionBombError) as exc:
        raise ValueError("图片无法读取，请重新导出 PNG") from exc
    if not results:
        raise ValueError("未识别到截图文字，请上传清晰截图或粘贴文字")
    return [str(row[1]) for row in results if len(row) >= 3 and row[2] >= .55]


def _source_segments(filename: str, content: bytes) -> list[dict]:
    path = PurePosixPath(filename.replace("\\", "/"))
    if path.suffix.lower() == ".png":
        return [{"file": path.name, "location": f"图片识别第 {i} 行", "text": line}
                for i, line in enumerate(_png_lines(content), 1) if line.strip()]
    artifact = extract_artifact(path.name, content)
    return [
        {"file": path.name, "location": (f"第 {segment['locator']['page']} 页" if "page" in segment["locator"]
                                       else f"第 {segment['locator']['line']} 行"), "text": segment["text"]}
        for segment in artifact["segments"]
    ]


def _unpack(filename: str, content: bytes) -> tuple[list[dict], list[str]]:
    if not content or len(content) > MAX_BYTES:
        raise ValueError("文件须在 10 MB 以内，并且包含内容")
    extension = PurePosixPath(filename).suffix.lower()
    if extension in FORMATS:
        return _source_segments(filename, content), []
    if extension != ".zip":
        raise ValueError("请选择 PDF、Markdown、TXT、PNG 或 ZIP")
    segments, skipped = [], []
    try:
        with ZipFile(io.BytesIO(content)) as archive:
            files = [item for item in archive.infolist() if not item.is_dir()]
            if len(files) > 12 or sum(f.file_size for f in files) > 15 * 1024 * 1024:
                raise ValueError("ZIP 内文件过多或解压后过大，请只保留本次练习用的材料")
            for item in files:
                path = PurePosixPath(item.filename.replace("\\", "/"))
                if path.suffix.lower() not in FORMATS:
                    skipped.append(path.name)
                    continue
                if item.file_size > MAX_BYTES or item.flag_bits & 1:
                    skipped.append(path.name)
                    continue
                try:
                    with archive.open(item) as entry:
                        segments.extend(_source_segments(path.name, entry.read(MAX_BYTES + 1)))
                except (ValueError, BadZipFile, RuntimeError):
                    skipped.append(path.name)
    except BadZipFile as exc:
        raise ValueError("ZIP 无法读取，请重新打包") from exc
    return segments, skipped


def prepare_material(filename: str, content: bytes, mode: str) -> dict:
    title, exercise, categories = TOPICS[mode]
    segments, skipped = _unpack(filename, content)
    if not segments:
        raise ValueError("材料中没有可读取的内容，请检查 PDF 是否含文本或补充清晰截图")
    lines = [
        {"file": s["file"], "location": s["location"], "quote": line.strip()[:180]}
        for s in segments for line in s["text"].splitlines() if len(line.strip()) >= 4
    ]
    if not lines:
        raise ValueError("材料文字太少，请补充与本次练习有关的内容")
    observations = []
    used: set[str] = set()
    for label, pattern in categories:
        for source in lines:
            if source["quote"] not in used and re.search(pattern, source["quote"]):
                observations.append({"label": label, **source})
                used.add(source["quote"])
                break
    for source in lines:
        if len(observations) >= 3:
            break
        if source["quote"] not in used:
            observations.append({"label": "可用线索", **source})
            used.add(source["quote"])
    patterns = {"询问": r"怎么|为什么|是否|能否|[？?]", "提议": r"建议|要不|我认为|可以", "确认": r"同意|确认|我负责|交付"}
    speakers: dict[str, tuple[str, set[str]]] = {}
    if mode == "team":
        for source in lines:
            hit = re.match(r"^([^：:\s]{1,16})[：:]\s*(.{2,})$", source["quote"])
            if not hit:
                continue
            name, message = hit.groups()
            if name not in speakers:
                speakers[name] = (f"成员 {len(speakers)+1}", set())
            speakers[name][1].update(label for label, pattern in patterns.items() if re.search(pattern, message))
    interaction = [
        {"speaker": alias, "acts": [label for label in patterns if label in acts]}
        for alias, acts in speakers.values() if acts
    ][:5]
    return {
        "title": title,
        "observations": observations,
        "suggested_situation": "\n".join([title + "。" + exercise, "",
            *[f"{item['label']}：{item['quote']}" for item in observations],
            *[f"{row['speaker']}在记录中有{'、'.join(row['acts'])}类发言。" for row in interaction]]),
        "interaction": interaction,
        "skipped": skipped,
        "ocr": any(s["location"].startswith("图片识别") for s in segments),
    }


def practice_focus(student_id: str, job_id: str | None = None) -> dict:
    """Use recorded work and explicit resume mentions to suggest what to rehearse."""
    items = []
    if get_settings().simulator_v2_enabled:
        try:
            reports = learning_context(repository.list_sessions(student_id))["reports"]
        except StoreError:
            reports = []
        if reports:
            report = reports[0]
            for criterion in report["criteria"]:
                level = criterion["independent_level"]
                if (level is not None and level <= 2) or (level is None and criterion["assisted_level"] is not None):
                    label = criterion["label"]
                    items.append({"skill": label, "reason": "上次报告提示适合再做一次独立练习。",
                                  "kind": "observation", "source": report["url"]})
    try:
        draft = get_resume_draft(student_id)
    except ValueError:
        draft = None
    if draft:
        from app.competition.research import SKILLS
        lines = draft.resume_text.splitlines()
        for _, label, pattern in SKILLS:
            matching = [line for line in lines if re.search(pattern, line, re.I | re.ASCII)]
            if matching and not any(re.search(r"负责|实现|开发了|参与|分析了|构建|交付|上线|提升|降低|完成|设计了", line)
                                    for line in matching):
                items.append({"skill": label, "reason": "简历提到了这项技能，相关行可补一个具体任务、个人行动或结果。",
                              "kind": "resume", "source": "/student/overview#resume"})
    job = None
    if job_id:
        try:
            job = get_open_job_for_application(job_id)
        except ValueError:
            pass
    job_items = [
        {"skill": skill, "reason": f"{job.company}的在招岗位列出了这项技能。",
         "kind": "job", "source": "/student/recommendations"}
        for skill in dict.fromkeys(job.required_skills if job else []) if skill.strip()
    ][:2]
    return {"target_job": job.title if job else draft.analysis.target_job if draft else None,
            "items": [*job_items, *[i for i in items if i["kind"] == "observation"][:2],
                      *[i for i in items if i["kind"] == "resume"][:2]]}
