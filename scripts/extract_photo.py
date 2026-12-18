#!/usr/bin/env python3
"""从原始 DOCX 或 PDF 简历中无损提取个人照片原始字节。

用法示例:
    python extract_photo.py input.docx --out-dir ./extracted_photos
    python extract_photo.py input.pdf --out-dir ./extracted_photos
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import sys
import zipfile
from pathlib import Path

try:
    from PIL import Image
except ImportError:
    Image = None


MIN_PHOTO_SIDE = 60  # 过滤极小图标


def inspect_image_bytes(raw: bytes) -> tuple[int | None, int | None]:
    if Image is None:
        return None, None
    try:
        with Image.open(io.BytesIO(raw)) as img:
            return img.size
    except Exception:
        return None, None


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def extract_from_docx(docx_path: Path, out_dir: Path) -> list[dict]:
    results: list[dict] = []
    with zipfile.ZipFile(docx_path, "r") as zf:
        media_names = [
            n for n in zf.namelist()
            if n.startswith("word/media/") and not n.endswith("/")
        ]
        for idx, name in enumerate(sorted(media_names), start=1):
            raw = zf.read(name)
            ext = Path(name).suffix.lower() or ".bin"
            w, h = inspect_image_bytes(raw)
            if w is not None and h is not None and (w < MIN_PHOTO_SIDE or h < MIN_PHOTO_SIDE):
                continue
            out_file = out_dir / f"photo_{idx}{ext}"
            out_file.write_bytes(raw)
            results.append({
                "source": name,
                "saved_path": str(out_file.resolve()),
                "bytes": len(raw),
                "width": w,
                "height": h,
                "sha256": sha256_hex(raw),
            })
    return results


def extract_from_pdf(pdf_path: Path, out_dir: Path, first_page_only: bool = True) -> list[dict]:
    try:
        import pymupdf
    except ImportError:
        try:
            import fitz as pymupdf  # type: ignore
        except ImportError as exc:
            raise RuntimeError("提取 PDF 照片需要安装 pymupdf (pip install pymupdf)") from exc

    results: list[dict] = []
    seen_xrefs: set[int] = set()
    doc = pymupdf.open(str(pdf_path))
    try:
        page_indices = [0] if (first_page_only and len(doc) > 0) else list(range(len(doc)))
        idx = 0
        for pno in page_indices:
            page = doc[pno]
            for img_info in page.get_images(full=True):
                xref = img_info[0]
                if xref in seen_xrefs:
                    continue
                seen_xrefs.add(xref)
                base = doc.extract_image(xref)
                raw = base.get("image")
                ext = "." + str(base.get("ext", "bin")).lower()
                if not raw:
                    continue
                w = base.get("width")
                h = base.get("height")
                if w is not None and h is not None and (w < MIN_PHOTO_SIDE or h < MIN_PHOTO_SIDE):
                    continue
                idx += 1
                out_file = out_dir / f"photo_{idx}{ext}"
                out_file.write_bytes(raw)
                results.append({
                    "source": f"page_{pno + 1}_xref_{xref}",
                    "saved_path": str(out_file.resolve()),
                    "bytes": len(raw),
                    "width": w,
                    "height": h,
                    "sha256": sha256_hex(raw),
                })
    finally:
        doc.close()
    return results


def main() -> int:
    parser = argparse.ArgumentParser(description="无损提取 DOCX/PDF 简历中的个人照片")
    parser.add_argument("input_file", type=Path, help="输入简历文件路径 (.docx 或 .pdf)")
    parser.add_argument("--out-dir", type=Path, default=Path("extracted_photos"), help="输出目录")
    parser.add_argument("--all-pages", action="store_true", help="PDF 模式下扫描全部页面（默认仅第一页）")
    args = parser.parse_args()

    if not args.input_file.exists():
        print(json.dumps({"ok": False, "error": f"文件不存在: {args.input_file}"}, ensure_ascii=False))
        return 1

    args.out_dir.mkdir(parents=True, exist_ok=True)
    suffix = args.input_file.suffix.lower()

    try:
        if suffix == ".docx":
            photos = extract_from_docx(args.input_file, args.out_dir)
        elif suffix == ".pdf":
            photos = extract_from_pdf(args.input_file, args.out_dir, first_page_only=not args.all_pages)
        else:
            print(json.dumps({"ok": False, "error": f"不支持的文件格式: {suffix}"}, ensure_ascii=False))
            return 1
    except Exception as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False))
        return 1

    print(json.dumps({
        "ok": True,
        "input": str(args.input_file.resolve()),
        "photo_count": len(photos),
        "photos": photos,
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
