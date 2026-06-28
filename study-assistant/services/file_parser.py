"""文件解析模块 - 支持 PDF / DOCX / PPTX / TXT / MD / 图片"""
import os
import re

# PDF 解析
try:
    import fitz  # PyMuPDF
    PYMUPDF_AVAILABLE = True
except ImportError:
    PYMUPDF_AVAILABLE = False

# DOCX 解析
try:
    from docx import Document
    DOCX_AVAILABLE = True
except ImportError:
    DOCX_AVAILABLE = False

# PPTX 解析（使用内置 zipfile + xml.etree，不依赖 python-pptx/lxml）
# PPTX 本质是 ZIP 压缩包，幻灯片存储在 ppt/slides/slideN.xml 中
try:
    import zipfile
    import xml.etree.ElementTree as ET
    # 尝试导入 python-pptx（优先使用）
    from pptx import Presentation
    PPTX_AVAILABLE = True
    PPTX_NATIVE = False
except Exception:
    # 回退到内置解析
    PPTX_AVAILABLE = False
    PPTX_NATIVE = True

# 图片 OCR
try:
    from PIL import Image
    import subprocess
    PILLOW_AVAILABLE = True
except ImportError:
    PILLOW_AVAILABLE = False


def allowed_file(filename):
    """检查文件类型是否允许"""
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    allowed = {"pdf", "docx", "pptx", "txt", "md", "jpg", "jpeg", "png", "bmp", "tiff"}
    return ext in allowed


def get_file_type(filename):
    """获取文件类型"""
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    type_map = {
        "pdf": "pdf", "docx": "docx", "pptx": "pptx",
        "txt": "text", "md": "markdown",
        "jpg": "image", "jpeg": "image", "png": "image",
        "bmp": "image", "tiff": "image",
    }
    return type_map.get(ext, "unknown")


def parse_file(filepath):
    """统一解析入口，返回标准结构"""
    filename = os.path.basename(filepath)
    file_type = get_file_type(filename)
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""

    result = {
        "filename": filename,
        "file_type": file_type,
        "total_chars": 0,
        "total_pages": 0,
        "chapters": [],
        "full_text": "",
        "error": None,
    }

    try:
        if ext == "pdf":
            _parse_pdf(filepath, result)
        elif ext == "docx":
            _parse_docx(filepath, result)
        elif ext == "pptx":
            _parse_pptx(filepath, result)
        elif ext in ("txt", "md"):
            _parse_text(filepath, result)
        elif ext in ("jpg", "jpeg", "png", "bmp", "tiff"):
            _parse_image(filepath, result)
        else:
            result["error"] = f"不支持的文件类型: {ext}"
    except Exception as e:
        result["error"] = f"解析失败: {str(e)}"

    result["total_chars"] = len(result["full_text"])
    return result


def _parse_pdf(filepath, result):
    """解析 PDF 文件"""
    if not PYMUPDF_AVAILABLE:
        result["error"] = "PyMuPDF 未安装，无法解析 PDF"
        return

    doc = fitz.open(filepath)
    result["total_pages"] = len(doc)
    full_text_parts = []
    current_chapter = None
    chapter_content = []

    for page_num in range(len(doc)):
        page = doc[page_num]
        text = page.get_text()
        full_text_parts.append(text)

        # 简单章节检测：匹配 "第X章"、"第X节" 或大标题
        lines = text.split("\n")
        for line in lines:
            line = line.strip()
            if re.match(r"^第[一二三四五六七八九十百千]+[章节篇]", line) or \
               re.match(r"^第\d+[章节篇]", line) or \
               (len(line) < 50 and line and not line.startswith((" ", "\t")) and
                any(kw in line for kw in ["章", "节", "篇", "Part", "Chapter"])):
                if current_chapter:
                    result["chapters"].append({
                        "title": current_chapter,
                        "content": "\n".join(chapter_content),
                        "page": page_num
                    })
                current_chapter = line[:80]
                chapter_content = []
                break

        if current_chapter:
            chapter_content.append(text)

    # 最后一个章节
    if current_chapter and chapter_content:
        result["chapters"].append({
            "title": current_chapter,
            "content": "\n".join(chapter_content),
            "page": len(doc)
        })

    result["full_text"] = "\n".join(full_text_parts)
    doc.close()


def _parse_docx(filepath, result):
    """解析 Word 文档"""
    if not DOCX_AVAILABLE:
        result["error"] = "python-docx 未安装，无法解析 DOCX"
        return

    doc = Document(filepath)
    paragraphs = []
    current_chapter = None
    chapter_content = []

    for para in doc.paragraphs:
        text = para.text.strip()
        if not text:
            continue
        paragraphs.append(text)

        # 检测标题（Heading 样式）
        if para.style.name.startswith("Heading") or \
           re.match(r"^第[一二三四五六七八九十百千]+[章节篇]", text) or \
           re.match(r"^第\d+[章节篇]", text):
            if current_chapter:
                result["chapters"].append({
                    "title": current_chapter,
                    "content": "\n".join(chapter_content)
                })
            current_chapter = text[:80]
            chapter_content = []

        if current_chapter:
            chapter_content.append(text)

    if current_chapter and chapter_content:
        result["chapters"].append({
            "title": current_chapter,
            "content": "\n".join(chapter_content)
        })

    # 提取表格文本
    table_texts = []
    for table in doc.tables:
        for row in table.rows:
            row_text = " | ".join(cell.text.strip() for cell in row.cells)
            table_texts.append(row_text)
    if table_texts:
        paragraphs.append("\n[表格数据]\n" + "\n".join(table_texts))

    result["total_pages"] = len(paragraphs) // 30 + 1
    result["full_text"] = "\n".join(paragraphs)


def _parse_pptx(filepath, result):
    """解析 PPT 文件（优先 python-pptx，回退内置解析器）"""
    if PPTX_AVAILABLE:
        try:
            _parse_pptx_pythonpptx(filepath, result)
            return
        except Exception as e:
            # python-pptx 失败了，回退到内置解析
            pass

    if PPTX_NATIVE:
        _parse_pptx_native(filepath, result)
    else:
        result["error"] = "python-pptx 未安装或 DLL 加载失败，无法解析 PPTX"


def _parse_pptx_pythonpptx(filepath, result):
    """使用 python-pptx 解析 PPT"""
    prs = Presentation(filepath)
    slide_texts = []
    current_chapter = None
    chapter_content = []

    for i, slide in enumerate(prs.slides):
        slide_parts = []
        for shape in slide.shapes:
            if shape.has_text_frame:
                for para in shape.text_frame.paragraphs:
                    text = para.text.strip()
                    if text:
                        slide_parts.append(text)

        slide_text = "\n".join(slide_parts)
        slide_texts.append(slide_text)

        # 检测章节标题
        first_text = slide_parts[0] if slide_parts else ""
        if re.match(r"^第[一二三四五六七八九十百千]+[章节篇]", first_text) or \
           re.match(r"^第\d+[章节篇]", first_text) or \
           (len(first_text) < 40 and any(kw in first_text for kw in ["章", "节", "篇", "Part"])):
            if current_chapter:
                result["chapters"].append({
                    "title": current_chapter,
                    "content": "\n".join(chapter_content),
                    "page": i + 1
                })
            current_chapter = first_text[:80]
            chapter_content = []

        if current_chapter:
            chapter_content.append(slide_text)

    if current_chapter and chapter_content:
        result["chapters"].append({
            "title": current_chapter,
            "content": "\n".join(chapter_content),
            "page": len(prs.slides)
        })

    result["total_pages"] = len(prs.slides)
    result["full_text"] = "\n\n".join(slide_texts)


def _parse_pptx_native(filepath, result):
    """使用内置 zipfile + xml.etree 解析 PPTX（不依赖 lxml）"""
    PPTX_NS = {
        "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
        "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
        "p": "http://schemas.openxmlformats.org/presentationml/2006/main",
    }

    slide_texts = []
    current_chapter = None
    chapter_content = []

    try:
        with zipfile.ZipFile(filepath, "r") as z:
            # 获取所有幻灯片文件
            slide_files = sorted(
                [f for f in z.namelist() if f.startswith("ppt/slides/slide") and f.endswith(".xml")],
                key=lambda x: int(re.search(r"slide(\d+)", x).group(1))
            )

            for idx, slide_file in enumerate(slide_files):
                try:
                    xml_content = z.read(slide_file)
                    root = ET.fromstring(xml_content)

                    # 提取所有文本（<a:t> 标签）
                    slide_parts = []
                    for t_elem in root.iter("{http://schemas.openxmlformats.org/drawingml/2006/main}t"):
                        text = (t_elem.text or "").strip()
                        if text:
                            slide_parts.append(text)

                    slide_text = "\n".join(slide_parts)
                    slide_texts.append(slide_text)

                    # 检测章节标题
                    first_text = slide_parts[0] if slide_parts else ""
                    if re.match(r"^第[一二三四五六七八九十百千]+[章节篇]", first_text) or \
                       re.match(r"^第\d+[章节篇]", first_text) or \
                       (len(first_text) < 40 and any(kw in first_text for kw in ["章", "节", "篇", "Part"])):
                        if current_chapter:
                            result["chapters"].append({
                                "title": current_chapter,
                                "content": "\n".join(chapter_content),
                                "page": idx + 1
                            })
                        current_chapter = first_text[:80]
                        chapter_content = []

                    if current_chapter:
                        chapter_content.append(slide_text)

                except Exception:
                    # 单张幻灯片解析失败，继续下一张
                    slide_texts.append(f"[幻灯片 {idx+1} 解析失败]")
                    continue

        if current_chapter and chapter_content:
            result["chapters"].append({
                "title": current_chapter,
                "content": "\n".join(chapter_content),
                "page": len(slide_files)
            })

        result["total_pages"] = len(slide_files)
        result["full_text"] = "\n\n".join(slide_texts)

    except zipfile.BadZipFile:
        result["error"] = "文件不是有效的 PPTX（不是 ZIP 格式）"
    except Exception as e:
        result["error"] = f"PPTX 解析失败: {str(e)}"


def _parse_text(filepath, result):
    """解析纯文本 / Markdown 文件"""
    with open(filepath, "r", encoding="utf-8", errors="replace") as f:
        content = f.read()

    lines = content.split("\n")
    current_chapter = None
    chapter_content = []

    for line in lines:
        stripped = line.strip()
        # 检测 Markdown 标题或章节标记
        if re.match(r"^#{1,3}\s+", stripped) or \
           re.match(r"^第[一二三四五六七八九十百千]+[章节篇]", stripped) or \
           re.match(r"^第\d+[章节篇]", stripped):
            if current_chapter:
                result["chapters"].append({
                    "title": current_chapter,
                    "content": "\n".join(chapter_content)
                })
            current_chapter = re.sub(r"^#+\s*", "", stripped)[:80]
            chapter_content = []

        if current_chapter:
            chapter_content.append(line)

    if current_chapter and chapter_content:
        result["chapters"].append({
            "title": current_chapter,
            "content": "\n".join(chapter_content)
        })

    result["total_pages"] = len(lines) // 40 + 1
    result["full_text"] = content


def _parse_image(filepath, result):
    """解析图片文件（OCR）"""
    if not PILLOW_AVAILABLE:
        result["error"] = "Pillow 未安装，无法处理图片"
        return

    try:
        # 尝试使用 pytesseract
        import pytesseract
        img = Image.open(filepath)
        text = pytesseract.image_to_string(img, lang="chi_sim+eng")
        if text.strip():
            result["full_text"] = text
            result["total_pages"] = 1
            result["chapters"].append({
                "title": os.path.basename(filepath),
                "content": text,
                "page": 1
            })
            return
    except ImportError:
        pass
    except Exception:
        pass

    result["error"] = "图片 OCR 需要安装 Tesseract OCR 引擎和 pytesseract 包"
