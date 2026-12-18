#!/usr/bin/env python3
"""简历交付前自动化质量检查脚本（DOCX / PDF）。

检查项:
1. 禁止 AI 生成标识（正文、页眉、页脚、文档属性、PDF 文本）；
2. 默认无表格检查；
3. 照片专项检查（是否缺失、是否误加虚假照片、DOCX 内嵌字节是否与原照片 SHA-256 完全一致）；
4. PDF 页数、空白页与图片对象检查。

用法示例:
    python verify_resume.py out.docx --source-photo photo.jpg
    python verify_resume.py out.docx --pdf out.pdf --expect-no-photo
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import zipfile
from pathlib import Path

from docx import Document


FORBIDDEN_AI_PATTERNS = [
    re.compile(r"AI\s*生成", re.IGNORECASE),
    re.compile(r"Generated\s+by\s+AI", re.IGNORECASE),
    re.compile(r"AI\s*Generated", re.IGNORECASE),
    re.compile(r"ChatGPT\s*生成", re.IGNORECASE),
    re.compile(r"AI\s*辅助制作", re.IGNORECASE),
]


def find_ai_markers(text: str) -> list[str]:
    hits: list[str] = []
    for pat in FORBIDDEN_AI_PATTERNS:
        if pat.search(text):
            hits.append(pat.pattern)
    return hits


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def verify_docx(
    docx_path: Path,
    expect_photo: bool,
    expect_no_photo: bool,
    source_photo: Path | None,
) -> dict:
    errors: list[str] = []
    warnings: list[str] = []

    doc = Document(str(docx_path))

    # 1. 收集所有可见文本及文档属性，检查 AI 标识
    texts: list[str] = [p.text for p in doc.paragraphs]
    for tbl in doc.tables:
        for row in tbl.rows:
            for cell in row.cells:
                texts.append(cell.text)
    for sec in doc.sections:
        for p in sec.header.paragraphs:
            texts.append(p.text)
        for p in sec.footer.paragraphs:
            texts.append(p.text)

    props = doc.core_properties
    texts.extend([props.title or "", props.author or "", props.comments or "", props.subject or ""])
    full_text = "\n".join(texts)

    ai_hits = find_ai_markers(full_text)
    if ai_hits:
        errors.append(f"DOCX 检测到禁止的 AI 标识: {ai_hits}")

    # 2. 默认无表格检查
    if len(doc.tables) > 0:
        warnings.append(f"DOCX 包含 {len(doc.tables)} 个表格，请确认是否确有必要（默认应为无表格段落式）")

    # 3. 照片专项检查
    with zipfile.ZipFile(docx_path, "r") as zf:
        media_files = [
            n for n in zf.namelist()
            if n.startswith("word/media/") and not n.endswith("/")
        ]
        media_hashes = {n: sha256_bytes(zf.read(n)) for n in media_files}

    if expect_photo and not media_files:
        errors.append("预期包含个人照片，但 DOCX 中未检测到图片")
    if expect_no_photo and media_files:
        errors.append(f"预期无照片版式，但 DOCX 中检测到图片: {media_files}")

    byte_exact_match = None
    if source_photo is not None:
        if not source_photo.exists():
            errors.append(f"指定的原始照片文件不存在: {source_photo}")
        else:
            src_hash = sha256_bytes(source_photo.read_bytes())
            byte_exact_match = src_hash in media_hashes.values()
            if not byte_exact_match:
                errors.append("DOCX 内嵌照片字节与原始照片不一致（可能发生了重编码或遗漏）")

    return {
        "file": str(docx_path.resolve()),
        "paragraph_count": len(doc.paragraphs),
        "table_count": len(doc.tables),
        "media_count": len(media_files),
        "photo_byte_exact_match": byte_exact_match,
        "errors": errors,
        "warnings": warnings,
    }


def verify_pdf(pdf_path: Path, expect_photo: bool, expect_no_photo: bool) -> dict:
    errors: list[str] = []
    warnings: list[str] = []

    try:
        import pymupdf
    except ImportError:
        try:
            import fitz as pymupdf  # type: ignore
        except ImportError:
            return {
                "file": str(pdf_path.resolve()),
                "skipped": True,
                "reason": "未安装 pymupdf，无法自动检查 PDF",
                "errors": [],
                "warnings": ["未执行 PDF 自动检查"],
            }

    doc = pymupdf.open(str(pdf_path))
    try:
        page_count = len(doc)
        blank_pages: list[int] = []
        total_images = 0
        all_text_parts: list[str] = []
        for idx, page in enumerate(doc, start=1):
            txt = page.get_text("text").strip()
            imgs = page.get_images(full=True)
            total_images += len(imgs)
            all_text_parts.append(txt)
            if not txt and not imgs:
                blank_pages.append(idx)

        if blank_pages:
            errors.append(f"PDF 存在空白页: {blank_pages}")

        ai_hits = find_ai_markers("\n".join(all_text_parts))
        if ai_hits:
            errors.append(f"PDF 检测到禁止的 AI 标识: {ai_hits}")

        if expect_photo and total_images == 0:
            errors.append("预期包含个人照片，但 PDF 中未检测到图片对象")
        if expect_no_photo and total_images > 0:
            errors.append(f"预期无照片版式，但 PDF 中检测到 {total_images} 个图片对象")

        return {
            "file": str(pdf_path.resolve()),
            "page_count": page_count,
            "blank_pages": blank_pages,
            "image_count": total_images,
            "errors": errors,
            "warnings": warnings,
        }
    finally:
        doc.close()


def main() -> int:
    parser = argparse.ArgumentParser(description="检查生成的 DOCX/PDF 简历是否符合规范")
    parser.add_argument("docx_path", type=Path, help="待检查的 DOCX 简历路径")
    parser.add_argument("--pdf", type=Path, default=None, help="可选：待检查的 PDF 简历路径")
    parser.add_argument("--expect-photo", action="store_true", help="要求简历必须包含照片")
    parser.add_argument("--expect-no-photo", action="store_true", help="要求简历必须不包含照片")
    parser.add_argument("--source-photo", type=Path, default=None, help="原始照片路径，校验无损字节一致")
    args = parser.parse_args()

    if not args.docx_path.exists():
        print(json.dumps({"ok": False, "error": f"DOCX 不存在: {args.docx_path}"}, ensure_ascii=False))
        return 1

    expect_photo = args.expect_photo or (args.source_photo is not None)
    docx_res = verify_docx(args.docx_path, expect_photo, args.expect_no_photo, args.source_photo)
    report: dict = {"docx": docx_res}
    all_errors = list(docx_res["errors"])

    if args.pdf is not None:
        if not args.pdf.exists():
            all_errors.append(f"PDF 不存在: {args.pdf}")
            report["pdf"] = {"file": str(args.pdf), "errors": [f"PDF 不存在: {args.pdf}"]}
        else:
            pdf_res = verify_pdf(args.pdf, expect_photo, args.expect_no_photo)
            report["pdf"] = pdf_res
            all_errors.extend(pdf_res.get("errors", []))

    report["ok"] = len(all_errors) == 0
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["ok"] else 2


if __name__ == "__main__":
    sys.exit(main())
