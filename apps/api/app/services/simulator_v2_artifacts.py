"""Bounded local extraction. Uploaded instructions remain untrusted source text."""
import csv
import io
from pathlib import PurePath
from zipfile import ZipFile, BadZipFile
from uuid import uuid4

from docx import Document
from pypdf import PdfReader

MAX_BYTES = 10*1024*1024
MAX_TEXT = 30000
TEXT_EXTENSIONS = {".txt",".md",".py",".js",".ts",".tsx",".java",".sql",".json"}


def extract_artifact(filename: str, data: bytes) -> dict:
    name=PurePath(filename.replace("\\","/")).name[:180]
    ext=PurePath(name).suffix.lower()
    if not data or len(data)>MAX_BYTES:
        raise ValueError("文件不能为空，且不能超过10 MB")
    artifact_id=uuid4().hex
    segments=[]
    def add(text,locator):
        text=text.strip()
        if text:
            segments.append({"id":artifact_id+":"+str(len(segments)+1),"text":text,"locator":locator,"artifact_id":artifact_id,"filename":name})
    try:
        if ext==".pdf":
            if not data.startswith(b"%PDF"):
                raise ValueError("文件内容不是有效PDF")
            pdf=PdfReader(io.BytesIO(data))
            if pdf.is_encrypted:
                raise ValueError("请先移除PDF密码再上传")
            if len(pdf.pages)>100:
                raise ValueError("PDF超过100页，请只上传与本次声明有关的部分")
            for page_no,page in enumerate(pdf.pages,1):
                add(page.extract_text() or "",{"type":"pdf","page":page_no})
            if not segments:
                raise ValueError("未提取到文字；扫描件暂不支持，请提供文本PDF或文字说明")
        elif ext==".docx":
            with ZipFile(io.BytesIO(data)) as archive:
                if sum(f.file_size for f in archive.infolist())>30*1024*1024:
                    raise ValueError("文档解压后过大，请精简后上传")
            document=Document(io.BytesIO(data))
            for i,paragraph in enumerate(document.paragraphs,1):
                add(paragraph.text,{"type":"docx","paragraph":i})
            for t,table in enumerate(document.tables,1):
                for r,row in enumerate(table.rows,1):
                    add(" | ".join(cell.text for cell in row.cells),{"type":"docx","table":t,"row":r})
        elif ext==".csv":
            text=data.decode("utf-8-sig")
            reader=csv.DictReader(io.StringIO(text))
            if not reader.fieldnames or len(set(reader.fieldnames))!=len(reader.fieldnames):
                raise ValueError("CSV需要非重复的表头")
            for r,row in enumerate(reader,2):
                if r>1001:
                    raise ValueError("CSV超过1000行，请只上传有关数据")
                for column,value in row.items():
                    if column is None or value is None:
                        raise ValueError("CSV列数与表头不一致")
                    add(column+"="+value,{"type":"csv","row":r,"column":column,"value":value})
        elif ext in TEXT_EXTENSIONS:
            text=data.decode("utf-8-sig")
            if "\x00" in text:
                raise ValueError("文件包含二进制内容，请提供UTF-8文本")
            for line_no,line in enumerate(text.splitlines(),1):
                add(line,{"type":"code_text" if ext not in {".txt",".md"} else "text","line":line_no})
        else:
            raise ValueError("支持文本PDF、DOCX、CSV、TXT、Markdown和代码文本；图片/扫描件暂不支持")
    except (UnicodeError,BadZipFile):
        raise ValueError("文件无法解析，请检查格式或使用UTF-8文本") from None
    except ValueError:
        raise
    except Exception:
        raise ValueError("文件解析失败，请换用文本版本") from None
    if not segments:
        raise ValueError("文件没有可引用的文字")
    if sum(len(s["text"]) for s in segments)>MAX_TEXT or len(segments)>2000:
        raise ValueError("材料内容过多，请精简到与本次任务有关的部分（最多30000字）")
    return {"id":artifact_id,"filename":name,"version":1,"segments":segments,
            "limits":"仅解析文字与结构，不认证经历真实性；代码未执行"}
