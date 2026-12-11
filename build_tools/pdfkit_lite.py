"""Markdown -> HTML -> PDF through Microsoft Word (COM). A4, running header, page numbers, cover page.

Word gives reliable pagination of long tables and images. Requires Word on Windows + pywin32.
"""
from __future__ import annotations

import atexit
import re
from pathlib import Path

import markdown

CSS = """
body { font-family: 'Times New Roman', serif; font-size: 10.5pt; line-height: 1.25; color: #1d1d1d; }
h1 { font-family: 'Times New Roman'; font-size: 22pt; color: #0e3d7e; margin: 0 0 6pt 0; }
h2 { font-family: 'Times New Roman'; font-size: 15pt; color: #0e3d7e; margin: 16pt 0 5pt 0; border-bottom: 1px solid #9dc8f7; }
h3 { font-family: 'Times New Roman'; font-size: 12pt; color: #1b64be; margin: 11pt 0 3pt 0; }
h4 { font-family: 'Times New Roman'; font-size: 11pt; color: #333333; margin: 9pt 0 2pt 0; }
p { margin: 0 0 6pt 0; }
table, th, td, li, p, div, span, b, i, blockquote { font-family: 'Times New Roman'; }
li { margin: 0 0 2pt 0; }
table { border-collapse: collapse; margin: 3pt 0 9pt 0; width: 100%; }
th { background: #0e3d7e; color: #ffffff; font-size: 9pt; padding: 2pt 4pt; text-align: left; border: 1px solid #0e3d7e; }
td { font-size: 9pt; padding: 2pt 4pt; border: 1px solid #c9c9c9; vertical-align: top; }
code { font-family: 'Courier New'; font-size: 9pt; color: #8a2b0d; }
pre { font-family: 'Courier New'; font-size: 8pt; background: #f4f6f8; border: 1px solid #dddddd; padding: 4pt; margin: 3pt 0 8pt 0; }
pre code { color: #1d1d1d; font-size: 8pt; }
blockquote { background: #eef4fd; border-left: 3px solid #257de0; margin: 4pt 0 8pt 0; padding: 4pt 8pt; }
.caption { font-size: 9pt; color: #666666; text-align: center; margin: 2pt 0 10pt 0; }
.center { text-align: center; }
.cover-title { font-size: 30pt; color: #0e3d7e; font-weight: bold; margin-top: 90pt; }
.cover-sub { font-size: 15pt; color: #444444; margin-top: 8pt; }
.cover-meta { font-size: 11.5pt; color: #333333; margin-top: 40pt; margin-bottom: 14pt; line-height: 1.6; }
.small { font-size: 8.5pt; color: #555555; }
"""

_word = None


def _get_word():
    global _word
    if _word is None:
        import win32com.client
        _word = win32com.client.DispatchEx("Word.Application")
        _word.Visible = False
        _word.DisplayAlerts = 0
        atexit.register(_quit)
    return _word


def _quit():
    global _word
    if _word is not None:
        try:
            _word.Quit(0)
        except Exception:
            pass
        _word = None


LIST_RE = re.compile(r"^\s*([*-]|\d+\.)\s+")


def _fix_lists(md: str) -> str:
    """Python-Markdown needs a blank line before a list; add it where missing."""
    out = []
    prev = ""
    for line in md.splitlines():
        if LIST_RE.match(line) and prev.strip() and not LIST_RE.match(prev) and not prev.startswith((" ", "\t", "|")):
            out.append("")
        out.append(line)
        prev = line
    return "\n".join(out)


def md_to_html(md: str, images_dir: Path | None = None) -> str:
    html = markdown.markdown(_fix_lists(md), extensions=["tables", "fenced_code", "sane_lists"])

    # image widths are given in points; Word reads HTML pixels (96 dpi). Height is set from the real
    # aspect ratio, otherwise Word keeps the native height and distorts the picture.
    def sized(m):
        src, w_pt = m.group(1), int(m.group(2))
        w_px = round(w_pt * 96 / 72)
        h_attr = ""
        if images_dir is not None and (images_dir / src).exists():
            from PIL import Image
            iw, ih = Image.open(images_dir / src).size
            h_px = round(w_px * ih / iw)
            max_h = 860                                        # keep inside one page
            if h_px > max_h:
                w_px, h_px = round(w_px * max_h / h_px), max_h
            h_attr = f' height="{h_px}"'
        return f'<p class="center"><img src="{src}" width="{w_px}"{h_attr}></p>'
    return re.sub(r'<img src="([^"]+)" width="(\d+)"\s*/?>', sized, html)


def render(md: str, out: Path, title: str, images_dir: Path, header: str = "University Library Analytics DW · Group 9",
           cover: bool = True) -> int:
    html = ("<html><head><meta charset='utf-8'><title>" + title + "</title><style>" + CSS + "</style></head><body>"
            + md_to_html(md, images_dir) + "</body></html>")
    tmp = images_dir / f"_{out.stem}.html"
    tmp.write_text(html, encoding="utf-8")
    word = _get_word()
    doc = word.Documents.Open(str(tmp.resolve()), False, True, False)
    try:
        doc.ActiveWindow.View.Type = 3                         # print layout
        ps = doc.PageSetup
        ps.PaperSize = 7                                       # A4
        ps.TopMargin = ps.BottomMargin = 56
        ps.LeftMargin = ps.RightMargin = 54
        ps.HeaderDistance = ps.FooterDistance = 24
        ps.DifferentFirstPageHeaderFooter = bool(cover)
        sec = doc.Sections(1)
        h = sec.Headers(1).Range                               # primary header
        h.Text = f"  {header}\t\t{title}"
        h.Font.Name = "Times New Roman"
        h.Font.Size = 8
        h.Font.Color = 0x666666
        logo = images_dir / "rp_emblem_header.png"             # RP emblem (DPI set for ~22 pt height)
        if logo.exists():
            r0 = sec.Headers(1).Range
            r0.Collapse(1)
            r0.InlineShapes.AddPicture(str(logo.resolve()), False, True)
        if cover:                                              # first page = cover: no header / footer
            sec.Headers(2).Range.Text = ""
            sec.Footers(2).Range.Text = ""
        for tbl in doc.Tables:                                 # compact table rows
            tbl.Range.ParagraphFormat.SpaceBefore = 0
            tbl.Range.ParagraphFormat.SpaceAfter = 0
            tbl.Range.ParagraphFormat.LineSpacingRule = 0
            tbl.TopPadding = tbl.BottomPadding = 1.5
        f = sec.Footers(1)
        f.PageNumbers.Add(1, True)                             # centred page number
        f.Range.Font.Size = 8.5
        f.Range.Font.Name = "Times New Roman"
        width = ps.PageWidth - ps.LeftMargin - ps.RightMargin
        for shp in doc.InlineShapes:                           # keep images inside the text width
            shp.LockAspectRatio = True
            shp.Range.ParagraphFormat.KeepWithNext = True         # image stays with its caption
            if shp.Width > width:
                shp.Width = width
        doc.Fields.Update()
        doc.ExportAsFixedFormat(str(out.resolve()), 17, False, 0)   # PDF, optimised for print
        pages = doc.ComputeStatistics(2)
    finally:
        doc.Close(0)
        tmp.unlink(missing_ok=True)
    if cover:                                                  # blank header/footer on the cover page
        import pymupdf
        pdf = pymupdf.open(str(out))
        pg = pdf[0]
        r = pg.rect
        pg.draw_rect(pymupdf.Rect(0, 0, r.width, 50), color=None, fill=(1, 1, 1))
        pg.draw_rect(pymupdf.Rect(0, r.height - 50, r.width, r.height), color=None, fill=(1, 1, 1))
        pdf.saveIncr()
        pdf.close()
    return pages
