"""Convert REPORT_DRAFT.md into a formatted Word document with live hyperlinks.

Handles the markdown subset used in the draft: ATX headings, pipe tables,
blockquotes, bullet/ordered lists, horizontal rules, and inline bold /
italic / code / links / images.

Usage:
    python final_report/md_to_docx.py
"""
import os
import re

import docx
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt, Inches, RGBColor

SRC = "/class/groups/jail_mh2/final_report/REPORT_DRAFT.md"
OUT = "/class/groups/jail_mh2/final_report/Jail_MH2_Final_Report_DRAFT.docx"

# Palette
CMU_RED    = RGBColor(0xA6, 0x19, 0x2E)
INK        = RGBColor(0x1A, 0x1A, 0x1A)
SLATE      = RGBColor(0x44, 0x4A, 0x52)
LINK_BLUE  = RGBColor(0x1A, 0x56, 0xA0)
GREEN      = RGBColor(0x1E, 0x7A, 0x3C)
RED        = RGBColor(0xC0, 0x28, 0x28)
AMBER      = RGBColor(0xB5, 0x7A, 0x00)
CODE_INK   = RGBColor(0x30, 0x36, 0x3D)

HDR_SHADE  = "F0F1F3"
ALT_SHADE  = "FAFAFB"

BODY_FONT  = "Calibri"
MONO_FONT  = "Consolas"

# Status markers get colour-coded wherever they appear
MARKERS = {
    "✅": GREEN,
    "🔴": RED,
    "🟡": AMBER,
    "⚠️": AMBER,
    "☐": SLATE,
}

INLINE_RE = re.compile(
    r"(!?\[[^\]]*\]\([^)]+\))"      # links and images
    r"|(\*\*[^*]+\*\*)"             # bold
    r"|(`[^`]+`)"                   # code
    r"|(\*[^*]+\*)"                 # italic
)
LINK_RE = re.compile(r"^(!?)\[([^\]]*)\]\(([^)]+)\)$")


# --------------------------------------------------------------------------
# low-level helpers
# --------------------------------------------------------------------------

def add_hyperlink(paragraph, url, text, bold=False, italic=False, mono=False):
    """Insert a real clickable hyperlink (python-docx has no high-level API)."""
    part = paragraph.part
    r_id = part.relate_to(
        url,
        docx.opc.constants.RELATIONSHIP_TYPE.HYPERLINK,
        is_external=True,
    )
    link = OxmlElement("w:hyperlink")
    link.set(qn("r:id"), r_id)

    run = OxmlElement("w:r")
    rPr = OxmlElement("w:rPr")

    rFonts = OxmlElement("w:rFonts")
    face = MONO_FONT if mono else BODY_FONT
    rFonts.set(qn("w:ascii"), face)
    rFonts.set(qn("w:hAnsi"), face)
    rPr.append(rFonts)

    color = OxmlElement("w:color")
    color.set(qn("w:val"), "1A56A0")
    rPr.append(color)

    u = OxmlElement("w:u")
    u.set(qn("w:val"), "single")
    rPr.append(u)

    sz = OxmlElement("w:sz")
    sz.set(qn("w:val"), "19" if mono else "21")
    rPr.append(sz)

    if bold:
        rPr.append(OxmlElement("w:b"))
    if italic:
        rPr.append(OxmlElement("w:i"))

    run.append(rPr)
    t = OxmlElement("w:t")
    t.set(qn("xml:space"), "preserve")
    t.text = text
    run.append(t)
    link.append(run)
    paragraph._p.append(link)


def shade_cell(cell, hex_fill):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_fill)
    tcPr.append(shd)


def set_cell_margins(cell, top=60, bottom=60, left=100, right=100):
    tcPr = cell._tc.get_or_add_tcPr()
    mar = OxmlElement("w:tcMar")
    for tag, val in (("top", top), ("bottom", bottom), ("left", left), ("right", right)):
        node = OxmlElement(f"w:{tag}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        mar.append(node)
    tcPr.append(mar)


def para_bottom_border(paragraph, color="C9CDD2", size=6):
    pPr = paragraph._p.get_or_add_pPr()
    borders = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), str(size))
    bottom.set(qn("w:space"), "4")
    bottom.set(qn("w:color"), color)
    borders.append(bottom)
    pPr.append(borders)


def style_run(run, *, size=10.5, bold=False, italic=False, color=INK, mono=False):
    run.font.name = MONO_FONT if mono else BODY_FONT
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.italic = italic
    run.font.color.rgb = color
    if mono:
        rPr = run._element.get_or_add_rPr()
        rFonts = rPr.get_or_add_rFonts()
        rFonts.set(qn("w:eastAsia"), MONO_FONT)


def emit_marker_runs(paragraph, text, *, size, bold, italic, color):
    """Split plain text on status markers so each marker gets its own colour."""
    if not text:
        return
    pattern = "(" + "|".join(re.escape(m) for m in MARKERS) + ")"
    for chunk in re.split(pattern, text):
        if not chunk:
            continue
        run = paragraph.add_run(chunk)
        if chunk in MARKERS:
            style_run(run, size=size, bold=True, italic=italic, color=MARKERS[chunk])
        else:
            style_run(run, size=size, bold=bold, italic=italic, color=color)


def render_inline(paragraph, text, *, size=10.5, base_bold=False,
                  base_italic=False, color=INK):
    """Render a markdown inline string into runs on an existing paragraph."""
    pos = 0
    for m in INLINE_RE.finditer(text):
        if m.start() > pos:
            emit_marker_runs(paragraph, text[pos:m.start()],
                             size=size, bold=base_bold, italic=base_italic, color=color)
        token = m.group(0)

        link_m = LINK_RE.match(token)
        if link_m:
            bang, label, url = link_m.groups()
            label = label.strip() or url
            if bang:                       # image -> show as a labelled link
                label = f"[figure] {label}"
            add_hyperlink(paragraph, url, label,
                          bold=base_bold, italic=base_italic)
        elif token.startswith("**"):
            # recurse so links/code nested inside bold still render
            render_inline(paragraph, token[2:-2], size=size,
                          base_bold=True, base_italic=base_italic, color=color)
        elif token.startswith("`"):
            run = paragraph.add_run(token[1:-1])
            style_run(run, size=size - 0.5, bold=base_bold, color=CODE_INK, mono=True)
        elif token.startswith("*"):
            render_inline(paragraph, token[1:-1], size=size,
                          base_bold=base_bold, base_italic=True, color=color)
        pos = m.end()

    if pos < len(text):
        emit_marker_runs(paragraph, text[pos:],
                         size=size, bold=base_bold, italic=base_italic, color=color)


# --------------------------------------------------------------------------
# block builders
# --------------------------------------------------------------------------

HEADING_SPEC = {
    1: dict(size=17, color=CMU_RED, before=22, after=8, rule=True),
    2: dict(size=13.5, color=CMU_RED, before=16, after=6, rule=False),
    3: dict(size=11.5, color=SLATE, before=12, after=4, rule=False),
    4: dict(size=10.5, color=SLATE, before=10, after=4, rule=False),
}


def add_heading(doc, level, text):
    spec = HEADING_SPEC.get(level, HEADING_SPEC[4])
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(spec["before"])
    p.paragraph_format.space_after = Pt(spec["after"])
    p.paragraph_format.keep_with_next = True
    render_inline(p, text, size=spec["size"], base_bold=True, color=spec["color"])
    if spec["rule"]:
        para_bottom_border(p)
    return p


def add_body(doc, text, *, indent=0.0, size=10.5, italic=False, color=INK,
             space_after=5):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.left_indent = Inches(indent)
    p.paragraph_format.line_spacing = 1.12
    render_inline(p, text, size=size, base_italic=italic, color=color)
    return p


def add_bullet(doc, text, *, level=0, ordered=False, number=None):
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Inches(0.26 + 0.24 * level)
    p.paragraph_format.first_line_indent = Inches(-0.18)
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.line_spacing = 1.1
    marker = f"{number}. " if ordered else "• "
    run = p.add_run(marker)
    style_run(run, size=10.5, bold=ordered, color=SLATE)
    render_inline(p, text, size=10.5)
    return p


def add_quote(doc, lines):
    for i, line in enumerate(lines):
        p = doc.add_paragraph()
        p.paragraph_format.left_indent = Inches(0.3)
        p.paragraph_format.space_after = Pt(3 if i < len(lines) - 1 else 7)
        p.paragraph_format.line_spacing = 1.12
        pPr = p._p.get_or_add_pPr()
        borders = OxmlElement("w:pBdr")
        left = OxmlElement("w:left")
        left.set(qn("w:val"), "single")
        left.set(qn("w:sz"), "18")
        left.set(qn("w:space"), "8")
        left.set(qn("w:color"), "C9CDD2")
        borders.append(left)
        pPr.append(borders)
        render_inline(p, line, size=10, color=SLATE)


def add_table(doc, rows, page_width_dxa):
    header, body = rows[0], rows[1:]
    ncols = len(header)
    table = doc.add_table(rows=1, cols=ncols)
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False

    # Even split unless the first column is clearly a narrow index column
    if ncols >= 3 and len(header[0]) <= 3:
        first = int(page_width_dxa * 0.07)
        rest = (page_width_dxa - first) // (ncols - 1)
        widths = [first] + [rest] * (ncols - 1)
    else:
        w = page_width_dxa // ncols
        widths = [w] * ncols
    widths[-1] += page_width_dxa - sum(widths)
    table.columns and None
    for idx, width in enumerate(widths):
        table.columns[idx].width = width

    hdr = table.rows[0]
    for i, cell_text in enumerate(header):
        cell = hdr.cells[i]
        cell.width = widths[i]
        shade_cell(cell, HDR_SHADE)
        set_cell_margins(cell)
        p = cell.paragraphs[0]
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.space_before = Pt(0)
        render_inline(p, cell_text, size=9.5, base_bold=True, color=INK)

    for r, row in enumerate(body):
        cells = table.add_row().cells
        for i in range(ncols):
            cell = cells[i]
            cell.width = widths[i]
            if r % 2 == 1:
                shade_cell(cell, ALT_SHADE)
            set_cell_margins(cell)
            p = cell.paragraphs[0]
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.line_spacing = 1.06
            render_inline(p, row[i] if i < len(row) else "", size=9.5)

    doc.add_paragraph().paragraph_format.space_after = Pt(4)
    return table


def add_rule(doc):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(8)
    para_bottom_border(p, color="D8DBDF", size=6)


# --------------------------------------------------------------------------
# markdown walk
# --------------------------------------------------------------------------

def split_table_row(line):
    cells = [c.strip() for c in line.strip().strip("|").split("|")]
    return cells


def is_separator_row(line):
    return bool(re.match(r"^\s*\|?[\s:\-|]+\|[\s:\-|]+$", line)) and "-" in line


def build(md_path, out_path):
    with open(md_path, encoding="utf-8") as f:
        lines = f.read().split("\n")

    doc = Document()

    section = doc.sections[0]
    section.page_width = Inches(8.5)
    section.page_height = Inches(11)
    section.left_margin = Inches(0.85)
    section.right_margin = Inches(0.85)
    section.top_margin = Inches(0.8)
    section.bottom_margin = Inches(0.8)
    usable_emu = section.page_width - section.left_margin - section.right_margin
    page_width_dxa = int(usable_emu / 635)   # 914400 EMU/in ÷ 1440 dxa/in

    normal = doc.styles["Normal"]
    normal.font.name = BODY_FONT
    normal.font.size = Pt(10.5)
    normal.font.color.rgb = INK

    i = 0
    n = len(lines)
    skipped_title = False

    while i < n:
        line = lines[i]
        stripped = line.strip()

        if not stripped:
            i += 1
            continue

        # horizontal rule
        if re.match(r"^-{3,}$", stripped):
            add_rule(doc)
            i += 1
            continue

        # heading
        hm = re.match(r"^(#{1,6})\s+(.*)$", stripped)
        if hm:
            level = len(hm.group(1))
            text = hm.group(2).strip()
            if not skipped_title and level == 1:
                # title block
                p = doc.add_paragraph()
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                p.paragraph_format.space_after = Pt(2)
                run = p.add_run(text)
                style_run(run, size=20, bold=True, color=CMU_RED)
                skipped_title = True
                i += 1
                continue
            add_heading(doc, level, text)
            i += 1
            continue

        # table
        if stripped.startswith("|") and i + 1 < n and is_separator_row(lines[i + 1]):
            rows = [split_table_row(stripped)]
            i += 2
            while i < n and lines[i].strip().startswith("|"):
                rows.append(split_table_row(lines[i].strip()))
                i += 1
            add_table(doc, rows, page_width_dxa)
            continue

        # blockquote
        if stripped.startswith(">"):
            block = []
            while i < n and lines[i].strip().startswith(">"):
                block.append(lines[i].strip().lstrip(">").strip())
                i += 1
            block = [b for b in block if b]
            if block:
                add_quote(doc, block)
            continue

        # ordered list
        om = re.match(r"^(\s*)(\d+)\.\s+(.*)$", line)
        if om:
            indent_sp, num, text = om.groups()
            add_bullet(doc, text, level=len(indent_sp) // 2,
                       ordered=True, number=num)
            i += 1
            continue

        # unordered list
        um = re.match(r"^(\s*)[-*]\s+(.*)$", line)
        if um:
            indent_sp, text = um.groups()
            add_bullet(doc, text, level=len(indent_sp) // 2)
            i += 1
            continue

        # italic-only trailing note
        if stripped.startswith("*") and stripped.endswith("*") and stripped.count("*") == 2:
            add_body(doc, stripped.strip("*"), italic=True, color=SLATE, size=9.5)
            i += 1
            continue

        add_body(doc, stripped)
        i += 1

    doc.save(out_path)
    return out_path


if __name__ == "__main__":
    path = build(SRC, OUT)
    print(f"wrote {path}  ({os.path.getsize(path):,} bytes)")
