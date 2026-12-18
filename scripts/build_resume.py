#!/usr/bin/env python3
"""按 Resume Copilot 纯黑白段落式规范生成 DOCX（及可选 PDF）简历。

核心特性:
- A4 纵向、纯黑白、无表格段落式排版；
- 一级模块标题下方贯穿版心长黑线（段落下边框）+ 防止孤行标题；
- 公司/学校/项目名称左对齐，日期右对齐（右对齐制表位）；
- 4 种动态模块排序模式: education / project / work / balanced；
- 照片使用原始字节无损嵌入，锁定纵横比等比缩放，锚定在第一页右上角且不遮挡文字；
- 不主动写入任何 AI 生成标识。

用法示例:
    python build_resume.py resume_data.json --output out.docx --mode project --photo photo.jpg
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

from docx import Document
from docx.enum.text import WD_TAB_ALIGNMENT
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Cm, Pt, RGBColor
from PIL import Image


def _patch_docx_headerless_jpeg() -> None:
    """部分 PDF 内嵌 JPEG 无 JFIF/EXIF 头（FFD8FFDB 开头），python-docx 默认无法识别；
    此处仅放宽识别逻辑，仍然原样写入字节，不做任何重编码。"""
    import docx.image.image as _img
    from docx.image.jpeg import Jpeg

    original = _img._ImageHeaderFactory

    def patched(stream):
        try:
            return original(stream)
        except _img.UnrecognizedImageError:
            stream.seek(0)
            if stream.read(3) == b"\xff\xd8\xff":
                stream.seek(0)
                with Image.open(stream) as im:
                    w, h = im.size
                stream.seek(0)
                return Jpeg(w, h, 72, 72)
            raise

    _img._ImageHeaderFactory = patched


_patch_docx_headerless_jpeg()

BLACK = RGBColor(0, 0, 0)
SECTION_ORDER_MODES: dict[str, list[str]] = {
    "education": ["education", "publications", "certificates_and_awards", "skills", "work_experience", "projects", "campus_practice"],
    "project": ["skills", "projects", "work_experience", "campus_practice", "education", "publications", "certificates_and_awards"],
    "work": ["work_experience", "projects", "skills", "campus_practice", "education", "publications", "certificates_and_awards"],
    "balanced": ["skills", "work_experience", "projects", "campus_practice", "education", "publications", "certificates_and_awards"],
}

SECTION_TITLES = {
    "zh": {
        "education": "教育背景",
        "work_experience": "工作 / 实习经历",
        "projects": "项目经历",
        "campus_practice": "校园实践与社会实践",
        "publications": "科研成果与论文 / 专利",
        "skills": "专业技能",
        "certificates_and_awards": "荣誉与证书",
    },
    "en": {
        "education": "EDUCATION",
        "work_experience": "EXPERIENCE",
        "projects": "PROJECTS",
        "campus_practice": "CAMPUS & EXTRACURRICULAR ACTIVITIES",
        "publications": "PUBLICATIONS & RESEARCH",
        "skills": "SKILLS",
        "certificates_and_awards": "HONORS & CERTIFICATIONS",
    },
}


def set_run_font(run, font_name: str, size_pt: float, bold: bool = False) -> None:
    run.font.name = font_name
    run.font.size = Pt(size_pt)
    run.font.bold = bold
    run.font.color.rgb = BLACK
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.insert(0, rfonts)
    rfonts.set(qn("w:eastAsia"), font_name)
    rfonts.set(qn("w:ascii"), font_name)
    rfonts.set(qn("w:hAnsi"), font_name)


def add_bottom_border(paragraph, color_hex: str = "000000", sz: str = "8") -> None:
    ppr = paragraph._p.get_or_add_pPr()
    pbdr = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), sz)
    bottom.set(qn("w:space"), "3")
    bottom.set(qn("w:color"), color_hex)
    pbdr.append(bottom)
    ppr.append(pbdr)


def add_floating_photo_top_right(
    paragraph,
    photo_path: Path,
    max_width_cm: float = 2.6,
    max_height_cm: float = 3.6,
) -> tuple[float, float]:
    """将原始照片字节无损嵌入 DOCX，锁定纵横比等比缩放并锚定在右上角页边距处。"""
    with Image.open(photo_path) as img:
        orig_w, orig_h = img.size
    if orig_w <= 0 or orig_h <= 0:
        raise ValueError(f"无效图片尺寸: {photo_path}")

    aspect = orig_w / orig_h
    target_w_cm = max_width_cm
    target_h_cm = target_w_cm / aspect
    if target_h_cm > max_height_cm:
        target_h_cm = max_height_cm
        target_w_cm = target_h_cm * aspect

    cx = int(Cm(target_w_cm))
    cy = int(Cm(target_h_cm))

    # 使用 add_picture 让 python-docx 原样打包原始文件字节，再将 inline 转为右上角 anchor
    run = paragraph.add_run()
    inline_shape = run.add_picture(str(photo_path), width=Cm(target_w_cm), height=Cm(target_h_cm))
    blip = inline_shape._inline.graphic.graphicData.pic.blipFill.blip
    r_embed = blip.get(qn("r:embed"))

    # 移除原 inline drawing，替换为右上角锚定 drawing
    drawing_el = run._r.find(qn("w:drawing"))
    if drawing_el is not None:
        run._r.remove(drawing_el)

    anchor_xml = f"""
    <w:drawing {nsdecls('w', 'wp', 'a', 'pic', 'r')}>
      <wp:anchor distT="0" distB="0" distL="114300" distR="0"
                 simplePos="0" relativeHeight="251658240" behindDoc="0"
                 locked="0" layoutInCell="1" allowOverlap="1">
        <wp:simplePos x="0" y="0"/>
        <wp:positionH relativeFrom="margin">
          <wp:align>right</wp:align>
        </wp:positionH>
        <wp:positionV relativeFrom="margin">
          <wp:align>top</wp:align>
        </wp:positionV>
        <wp:extent cx="{cx}" cy="{cy}"/>
        <wp:effectExtent l="0" t="0" r="0" b="0"/>
        <wp:wrapNone/>
        <wp:docPr id="1" name="CandidatePhoto"/>
        <wp:cNvGraphicFramePr>
          <a:graphicFrameLocks noChangeAspect="1"/>
        </wp:cNvGraphicFramePr>
        <a:graphic>
          <a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture">
            <pic:pic>
              <pic:nvPicPr>
                <pic:cNvPr id="0" name="{photo_path.name}"/>
                <pic:cNvPicPr>
                  <a:picLocks noChangeAspect="1"/>
                </pic:cNvPicPr>
              </pic:nvPicPr>
              <pic:blipFill>
                <a:blip r:embed="{r_embed}"/>
                <a:stretch><a:fillRect/></a:stretch>
              </pic:blipFill>
              <pic:spPr>
                <a:xfrm>
                  <a:off x="0" y="0"/>
                  <a:ext cx="{cx}" cy="{cy}"/>
                </a:xfrm>
                <a:prstGeom prst="rect"><a:avLst/></a:prstGeom>
              </pic:spPr>
            </pic:pic>
          </a:graphicData>
        </a:graphic>
      </wp:anchor>
    </w:drawing>
    """
    run._r.append(parse_xml(anchor_xml))
    return round(target_w_cm, 2), round(target_h_cm, 2)


def add_section_heading(doc: Document, title: str, font_name: str) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(10)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.keep_with_next = True
    run = p.add_run(title)
    set_run_font(run, font_name, 11.5, bold=True)
    add_bottom_border(p, color_hex="000000", sz="8")


def add_left_right_line(
    doc: Document,
    left_text: str,
    right_text: str,
    font_name: str,
    content_width_cm: float,
    bold_left: bool = True,
    keep_with_next: bool = True,
) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.keep_with_next = keep_with_next
    p.paragraph_format.tab_stops.add_tab_stop(Cm(content_width_cm), WD_TAB_ALIGNMENT.RIGHT)

    r_left = p.add_run(left_text)
    set_run_font(r_left, font_name, 10.5, bold=bold_left)
    if right_text:
        r_tab = p.add_run("\t" + right_text)
        set_run_font(r_tab, font_name, 10, bold=False)


def add_bullet(doc: Document, text: str, font_name: str, label: str = "") -> None:
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Cm(0.45)
    p.paragraph_format.first_line_indent = Cm(-0.28)
    p.paragraph_format.space_before = Pt(1)
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.line_spacing = 1.18

    r_dot = p.add_run("• ")
    set_run_font(r_dot, font_name, 10, bold=False)
    if label:
        r_lbl = p.add_run(label)
        set_run_font(r_lbl, font_name, 10, bold=True)
    r_txt = p.add_run(text)
    set_run_font(r_txt, font_name, 10, bold=False)


def build_docx(
    data: dict,
    output_docx: Path,
    mode: str = "balanced",
    lang: str = "zh",
    style: str = "standard",
    photo_path: Path | None = None,
) -> dict:
    doc = Document()

    # 清空文档属性，避免携带无关或 AI 标识元数据
    doc.core_properties.author = ""
    doc.core_properties.comments = ""
    doc.core_properties.title = ""

    section = doc.sections[0]
    section.page_width = Cm(21.0)
    section.page_height = Cm(29.7)
    section.top_margin = Cm(1.5)
    section.bottom_margin = Cm(1.5)
    section.left_margin = Cm(1.6)
    section.right_margin = Cm(1.6)
    content_width_cm = 21.0 - 1.6 - 1.6

    font_name = "Microsoft YaHei" if lang == "zh" else "Calibri"
    titles = SECTION_TITLES[lang]

    basic = data.get("basic_info", {})
    goal = data.get("career_goal", {})
    has_photo = photo_path is not None and photo_path.exists()
    header_right_indent = Cm(3.2) if has_photo else Cm(0)

    # 顶部个人信息区
    p_name = doc.add_paragraph()
    p_name.paragraph_format.space_before = Pt(0)
    p_name.paragraph_format.space_after = Pt(4)
    p_name.paragraph_format.right_indent = header_right_indent
    r_name = p_name.add_run(basic.get("name") or ("姓名待补充" if lang == "zh" else "NAME"))
    set_run_font(r_name, font_name, 18, bold=True)

    photo_meta = None
    if has_photo and photo_path is not None:
        w_cm, h_cm = add_floating_photo_top_right(p_name, photo_path)
        photo_meta = {"path": str(photo_path.resolve()), "width_cm": w_cm, "height_cm": h_cm}

    contact_items = [
        basic.get("phone"),
        basic.get("email"),
        basic.get("city"),
        basic.get("portfolio_url"),
    ]
    if style == "public":
        extra_public = [
            f"政治面貌：{basic['political_status']}" if basic.get("political_status") else None,
            f"籍贯：{basic['hometown']}" if basic.get("hometown") else None,
            f"出生年月：{basic['birth_ym']}" if basic.get("birth_ym") else None,
        ]
        contact_items.extend(extra_public)
    contact_line = " | ".join([str(x).strip() for x in contact_items if x and str(x).strip()])
    if contact_line:
        p_contact = doc.add_paragraph()
        p_contact.paragraph_format.space_before = Pt(0)
        p_contact.paragraph_format.space_after = Pt(2)
        p_contact.paragraph_format.right_indent = header_right_indent
        r_c = p_contact.add_run(contact_line)
        set_run_font(r_c, font_name, 9.5, bold=False)

    target_roles = goal.get("target_roles") or []
    if target_roles:
        role_prefix = "求职意向：" if lang == "zh" else "Target Role: "
        p_goal = doc.add_paragraph()
        p_goal.paragraph_format.space_before = Pt(0)
        p_goal.paragraph_format.space_after = Pt(6 if has_photo else 4)
        p_goal.paragraph_format.right_indent = header_right_indent
        r_g = p_goal.add_run(role_prefix + " / ".join(target_roles))
        set_run_font(r_g, font_name, 10, bold=False)

    # 合并工作与实习经历（按数据存在与否渲染）
    experiences = list(data.get("work_experience") or []) + list(data.get("internships") or [])

    order = list(SECTION_ORDER_MODES.get(mode, SECTION_ORDER_MODES["balanced"]))
    if style == "academic":
        order = ["education", "publications", "projects", "work_experience", "skills", "certificates_and_awards", "campus_practice"]
    rendered_sections: list[str] = []

    for sec_key in order:
        if sec_key == "education":
            items = data.get("education") or []
            if not items:
                continue
            rendered_sections.append(sec_key)
            add_section_heading(doc, titles[sec_key], font_name)
            for edu in items:
                school = edu.get("school", "")
                major = edu.get("major", "")
                degree = edu.get("degree", "")
                left = "  ".join([x for x in [school, major, degree] if x])
                add_left_right_line(doc, left, edu.get("period", ""), font_name, content_width_cm, keep_with_next=bool(edu.get("highlights")))
                for hl in edu.get("highlights") or []:
                    add_bullet(doc, str(hl), font_name)

        elif sec_key == "work_experience":
            if not experiences:
                continue
            rendered_sections.append(sec_key)
            add_section_heading(doc, titles[sec_key], font_name)
            for exp in experiences:
                company = exp.get("company", "")
                role = exp.get("role", "")
                left = f"{company}  {role}".strip()
                add_left_right_line(doc, left, exp.get("period", ""), font_name, content_width_cm)
                for b in exp.get("bullets") or []:
                    add_bullet(doc, str(b), font_name)

        elif sec_key == "projects":
            items = data.get("projects") or []
            if not items:
                continue
            rendered_sections.append(sec_key)
            add_section_heading(doc, titles[sec_key], font_name)
            for proj in items:
                name = proj.get("name", "")
                role = proj.get("role", "")
                left = f"{name}｜{role}" if (name and role) else (name or role)
                add_left_right_line(doc, left, proj.get("period", ""), font_name, content_width_cm)
                for b in proj.get("bullets") or []:
                    if isinstance(b, dict):
                        add_bullet(doc, str(b.get("text", "")), font_name, label=str(b.get("label", "")))
                    else:
                        add_bullet(doc, str(b), font_name)

        elif sec_key == "campus_practice":
            items = data.get("campus_practice") or []
            if not items:
                continue
            rendered_sections.append(sec_key)
            add_section_heading(doc, titles[sec_key], font_name)
            for cp in items:
                org = cp.get("organization") or cp.get("name") or ""
                role = cp.get("role", "")
                left = f"{org}｜{role}" if (org and role) else (org or role)
                add_left_right_line(doc, left, cp.get("period", ""), font_name, content_width_cm)
                for b in cp.get("bullets") or []:
                    add_bullet(doc, str(b), font_name)

        elif sec_key == "publications":
            items = data.get("publications") or []
            if not items:
                continue
            rendered_sections.append(sec_key)
            add_section_heading(doc, titles[sec_key], font_name)
            for pub in items:
                if isinstance(pub, dict):
                    title_txt = pub.get("title", "")
                    venue = pub.get("venue", "")
                    author_role = pub.get("author_role", "")
                    status = pub.get("status", "")
                    meta = " · ".join([x for x in [venue, author_role, status] if x])
                    line = f"{title_txt}（{meta}）" if meta else title_txt
                    add_bullet(doc, line, font_name)
                else:
                    add_bullet(doc, str(pub), font_name)

        elif sec_key == "skills":
            items = data.get("skills") or []
            if not items:
                continue
            rendered_sections.append(sec_key)
            add_section_heading(doc, titles[sec_key], font_name)
            for sk in items:
                if isinstance(sk, dict) and "category" in sk:
                    add_bullet(doc, str(sk.get("items", "")), font_name, label=f"{sk['category']}：")
                elif isinstance(sk, dict) and "name" in sk:
                    lvl = f"（{sk['level']}）" if sk.get("level") else ""
                    add_bullet(doc, f"{sk['name']}{lvl}", font_name)
                else:
                    add_bullet(doc, str(sk), font_name)

        elif sec_key == "certificates_and_awards":
            items = data.get("certificates_and_awards") or []
            if not items:
                continue
            rendered_sections.append(sec_key)
            add_section_heading(doc, titles[sec_key], font_name)
            for aw in items:
                if isinstance(aw, dict):
                    add_left_right_line(
                        doc,
                        str(aw.get("name", "")),
                        str(aw.get("date", "")),
                        font_name,
                        content_width_cm,
                        bold_left=False,
                        keep_with_next=False,
                    )
                else:
                    add_bullet(doc, str(aw), font_name)

    output_docx.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(output_docx))
    return {
        "docx": str(output_docx.resolve()),
        "mode": mode,
        "style": style,
        "lang": lang,
        "sections": rendered_sections,
        "photo": photo_meta,
    }


def _export_pdf_windows_com(docx_path: Path, pdf_path: Path) -> tuple[bool, str]:
    """Windows 环境下通过本机 Word 或 WPS COM 接口静默导出 PDF。"""
    if sys.platform != "win32":
        return False, "非 Windows 环境"

    ps = shutil.which("powershell") or shutil.which("pwsh")
    if not ps:
        return False, "未找到 PowerShell"

    src = str(docx_path.resolve()).replace("'", "''")
    dst = str(pdf_path.resolve()).replace("'", "''")
    pdf_path.parent.mkdir(parents=True, exist_ok=True)

    ps_script = f"""
$ErrorActionPreference = 'Stop'
$src = '{src}'
$dst = '{dst}'
$used = $null
foreach ($progId in @('Word.Application', 'KWPS.Application')) {{
    $app = $null
    $doc = $null
    try {{
        if (-not [Type]::GetTypeFromProgID($progId)) {{ continue }}
        $app = New-Object -ComObject $progId
        $app.Visible = $false
        try {{ $app.DisplayAlerts = 0 }} catch {{}}
        $doc = $app.Documents.Open($src, $false, $true)
        try {{
            $doc.ExportAsFixedFormat($dst, 17)
        }} catch {{
            $doc.SaveAs([ref]$dst, [ref]17)
        }}
        $used = $progId
        break
    }} catch {{
        # 尝试下一个 COM 引擎
    }} finally {{
        if ($doc -ne $null) {{ try {{ $doc.Close($false) }} catch {{}} }}
        if ($app -ne $null) {{ try {{ $app.Quit() }} catch {{}} }}
    }}
}}
if ($used -and (Test-Path -LiteralPath $dst)) {{
    Write-Output "OK:$used"
    exit 0
}}
Write-Error "NO_COM_ENGINE_SUCCEEDED"
exit 1
"""
    try:
        proc = subprocess.run(
            [ps, "-NoProfile", "-NonInteractive", "-Command", ps_script],
            capture_output=True,
            text=True,
            timeout=60,
        )
        if proc.returncode == 0 and pdf_path.exists():
            engine = proc.stdout.strip().splitlines()[-1] if proc.stdout.strip() else "windows-com"
            return True, engine.replace("OK:", "com:")
        err = (proc.stderr or proc.stdout).strip()
        return False, f"Windows COM 导出失败: {err[:200]}"
    except subprocess.TimeoutExpired:
        return False, "Windows COM 导出超时（60s）"
    except Exception as exc:
        return False, f"Windows COM 导出异常: {exc}"


def export_pdf(docx_path: Path, pdf_path: Path) -> tuple[bool, str]:
    """依次尝试 LibreOffice、docx2pdf、Windows Word/WPS COM 导出 PDF，不可用时如实返回原因。"""
    soffice = shutil.which("soffice") or shutil.which("libreoffice")
    if soffice:
        pdf_path.parent.mkdir(parents=True, exist_ok=True)
        cmd = [soffice, "--headless", "--convert-to", "pdf", "--outdir", str(pdf_path.parent), str(docx_path)]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        generated = pdf_path.parent / (docx_path.stem + ".pdf")
        if proc.returncode == 0 and generated.exists():
            if generated.resolve() != pdf_path.resolve():
                generated.replace(pdf_path)
            return True, "libreoffice"
        return False, f"LibreOffice 转换失败: {proc.stderr.strip()}"

    try:
        from docx2pdf import convert  # type: ignore

        pdf_path.parent.mkdir(parents=True, exist_ok=True)
        convert(str(docx_path), str(pdf_path))
        if pdf_path.exists():
            return True, "docx2pdf"
    except ImportError:
        pass
    except Exception:
        pass

    ok_com, com_detail = _export_pdf_windows_com(docx_path, pdf_path)
    if ok_com:
        return True, com_detail

    return False, f"当前环境未安装 LibreOffice/docx2pdf，且 {com_detail}"


def main() -> int:
    parser = argparse.ArgumentParser(description="生成纯黑白段落式 DOCX/PDF 简历")
    parser.add_argument("data_json", type=Path, help="简历结构化 JSON 路径")
    parser.add_argument("--output", "-o", type=Path, required=True, help="输出 DOCX 路径")
    parser.add_argument("--pdf", type=Path, default=None, help="可选：同时导出 PDF 路径")
    parser.add_argument("--mode", choices=list(SECTION_ORDER_MODES.keys()), default="balanced", help="动态模块排序模式")
    parser.add_argument("--style", choices=["standard", "public", "academic"], default="standard", help="校招版式形态 (standard/public/academic)")
    parser.add_argument("--lang", choices=["zh", "en"], default="zh", help="简历语言")
    parser.add_argument("--photo", type=Path, default=None, help="可选：个人照片原始文件路径")
    args = parser.parse_args()

    if not args.data_json.exists():
        print(json.dumps({"ok": False, "error": f"JSON 文件不存在: {args.data_json}"}, ensure_ascii=False))
        return 1

    data = json.loads(args.data_json.read_text(encoding="utf-8"))
    result = build_docx(data, args.output, mode=args.mode, lang=args.lang, style=args.style, photo_path=args.photo)
    result["ok"] = True

    if args.pdf is not None:
        ok_pdf, detail = export_pdf(args.output, args.pdf)
        result["pdf_exported"] = ok_pdf
        result["pdf_detail"] = detail
        if ok_pdf:
            result["pdf"] = str(args.pdf.resolve())

    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
