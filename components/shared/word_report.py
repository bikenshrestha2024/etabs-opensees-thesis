"""Word documents with numbered headings, figure and table captions, cross-references and contents lists.

The class writes real Word fields (SEQ, REF, TOC), so the numbers stay right when somebody edits the document and updates the
fields. The page numbers in the contents lists come from a first build that LibreOffice turns into a PDF.

Text mark-up: ``**bold**``, ``*italic*``, ``~sub~``, ``^sup^``, `` `code` `` and ``[[key]]`` for a link to a figure, table or heading;
``[[#key]]`` shows only the number of a chapter. Numbers stay on one line with their units, and ``p. 22`` or ``IS 456`` are not split.

[REF docs/source/components/shared/word_report.py.md]
"""
from __future__ import annotations

from datetime import datetime
from functools import lru_cache
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import zipfile

from docx import Document
from docx.enum.section import WD_ORIENT
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Mm, Pt, RGBColor

INK, HEAD, MUTED, LINE, BAND, REVIEW, FAIL = "191919", "1F3A5F", "5F5E5A", "BDBCB6", "E9EEF5", "B45309", "B42318"
MARKUP = re.compile(r"(\*\*.+?\*\*|\*[^*\s][^*]*\*|~[^~\s]+~|\^[^^\s]+\^|`[^`]+`|\[\[[^\]]+\]\])")
SYMBOLS = {"fck": "f~ck~", "fyv": "f~yv~", "fyh": "f~yh~", "fyd": "f~yd~", "fyb": "f~yb~", "fy": "f~y~", "fu": "f~u~", "fco": "f~co~", "fcc": "f~cc~", "Rμ": "R~μ~", "Ωu": "Ω~u~", "Ωs": "Ω~s~", "τve": "τ~ve~", "τv": "τ~v~", "τc,max": "τ~c,max~", "τc": "τ~c~", "τbd": "τ~bd~",
           "xu,max": "x~u,max~", "xu": "x~u~", "Mu": "M~u~", "Mt": "M~t~", "Me": "M~e~", "Tu": "T~u~", "Vu": "V~u~", "Vg": "V~g~", "Vd": "V~d~", "Ve": "V~e~", "Vr": "V~r~", "VR": "V~R~", "VE": "V~E~", "VD": "V~D~", "VL": "V~L~", "Vo": "V~o~", "Va": "V~a~", "Vjh": "V~jh~", "Vjc": "V~jc~", "MR": "M~R~",
           "Ast,min": "A~st,min~", "Ast,p": "A~st,p~", "Ast": "A~st~", "Asc": "A~sc~", "Asd": "A~sd~", "Asv": "A~sv~", "Ash": "A~sh~", "Ah": "A~h~", "Ag": "A~g~", "Ac": "A~c~", "Aw": "A~w~", "Pu": "P~u~", "Puz": "P~uz~", "Mux1": "M~ux1~", "Muy1": "M~uy1~", "Mu1": "M~u1~", "Mux": "M~ux~", "Muy": "M~uy~",
           "tw": "t~w~", "dw": "d~w~", "Lw": "L~w~", "Ls": "L~s~", "ln": "l~n~", "Ld": "L~d~", "αn": "α~n~", "hst": "h~st~", "Es": "E~s~", "Ec": "E~c~", "db": "d~b~", "Dc": "D~c~", "Ch": "C~h~", "Cd": "C~d~", "Cs": "C~s~", "T1": "T~1~", "Tc": "T~c~", "Ta": "T~a~", "Td": "T~d~", "kt": "k~t~", "L_AB": "L~AB~",
           "l_o": "l~o~", "l_cl": "l~cl~", "l_dh": "l~dh~", "Mc": "M~c~", "Mb": "M~b~", "pt": "p~t~", "pv": "p~v~", "γov": "γ~ov~", "γm0": "γ~m0~", "Pd": "P~d~", "Rd": "R~d~", "Ry": "R~y~", "s,max": "s~max~", "ρcc": "ρ~cc~", "εcu": "ε~cu~", "εcc": "ε~cc~", "ke": "k~e~"}
_SYMBOL = re.compile(r"(?<![\w,.^])(" + "|".join(sorted(map(re.escape, SYMBOLS), key=len, reverse=True)) + r")(?![\w])")


_CASE = re.compile(r"(?<![\w,.~])(?:(M)([XY]),|([NMV])u,|([NMVT]),)(EX|EY|ET|top|bot|D|L|E|a|h|s)(?!\w)")
_INDEX = re.compile(r"(?<![\w~.])([A-Za-zα-ωΑ-Ω])_([A-Za-z0-9]{1,4})(?![\w~])")
UNITS = "%|kN|MN|kPa|MPa|GPa|mm²|mm|m²|m³|cm|m|s|g|kJ|MJ|kg|t|mrad|Hz|h|days|years|times|storeys|modes"
_TIES = [(re.compile(a), b) for a, b in (
    (rf"(?<=\d) (?=(?:{UNITS})(?![\w]))", "\u00a0"), (r"(?<=[kM]N) (?=m(?!\w))", "\u00a0"), (r"(?<=[\d.]) (?=[DLEZ](?![\w']))", "\u00a0"),
    (r"\b(p\.|Eq\.|Fig\.|No\.|Table|Figure|Annex|IS|SP|NBC|ACI|AISC|EN|ASCE|chapter|chapters|Chapter|Chapters|storey|storeys|Storey|Storeys|floor|floors|Register|register) (?=[\dA-Z(])", "\\1\u00a0"),
    (r"(?<=p\.\u00a0)(\d+)-(?=\d)", "\\1\u2011"), (r"(?<=p\.\u00a0)(\d+) to (?=\d)", "\\1\u00a0to\u00a0"), (r"(?<=\d) (?=\(\w\))", "\u00a0"), (r"(?<=IS\u00a0)(456|800|1786|16700) (?=\d+\.\d)", "\\1\u00a0"), (r"(?<=\d) (?=T\d\d(?!\w))", "\u00a0"), (r"(?<=\d) (?=[γΩλφ])", "\u00a0"), (r"(?<=\w) (?=[=≤≥<>] )", "\u00a0"))]


def symbols(text):
    """Write the usual design symbols of a formula with subscripts."""
    text = _CASE.sub(lambda m: f"{m[1]}~{m[2]},{m[5]}~" if m[1] else f"{m[3]}~u,{m[5]}~" if m[3] else f"{m[4]}~{m[5]}~", str(text))
    text = _SYMBOL.sub(lambda m: SYMBOLS[m.group(1)], text)
    return re.sub(r"\^(\d(?:\.\d+)?)(?!\^)", r"^\1^", _INDEX.sub(r"\1~\2~", text))


def tie(text):
    """Put non-breaking spaces between numbers and units and inside references such as "p. 22"."""
    for pattern, new in _TIES:
        text = pattern.sub(new, text)
    return text


@lru_cache(maxsize=None)
def _font(name, bold):
    """Font with the metrics of the document font, for the check of column widths."""
    try:
        from PIL import ImageFont
    except ImportError:
        return None
    files = {"Times New Roman": ("timesbd.ttf", "LiberationSerif-Bold.ttf") if bold else ("times.ttf", "LiberationSerif-Regular.ttf"), "Arial": ("arialbd.ttf", "LiberationSans-Bold.ttf") if bold else ("arial.ttf", "LiberationSans-Regular.ttf")}
    for file in files.get(name, ()):
        try:
            return ImageFont.truetype(file, 200)
        except OSError:
            continue
    return None


def _field(paragraph, instruction, result="", *, bold=None, size=None, before=None):
    """Append a complex field with a stored result and return the result run."""
    def run(kind=None):
        r = paragraph.add_run()
        if bold is not None:
            r.bold = bold
        if size:
            r.font.size = Pt(size)
        if kind:
            char = OxmlElement("w:fldChar")
            char.set(qn("w:fldCharType"), kind)
            r._r.append(char)
        return r
    run("begin")
    r = run()
    text = OxmlElement("w:instrText")
    text.set(qn("xml:space"), "preserve")
    text.text = f" {instruction} "
    r._r.append(text)
    run("separate")
    out = run()
    out.text = result
    run("end")
    return out


def _bookmark(paragraph, name, number, start, stop):
    """Put a bookmark around the children ``start`` to ``stop`` of a paragraph."""
    first, last = OxmlElement("w:bookmarkStart"), OxmlElement("w:bookmarkEnd")
    first.set(qn("w:id"), str(number))
    first.set(qn("w:name"), name)
    last.set(qn("w:id"), str(number))
    children = list(paragraph._p)
    children[start].addprevious(first)
    children[stop].addnext(last)


def _shade(cell, color):
    shading = OxmlElement("w:shd")
    shading.set(qn("w:val"), "clear")
    shading.set(qn("w:color"), "auto")
    shading.set(qn("w:fill"), color)
    cell._tc.get_or_add_tcPr().append(shading)


class WordReport:
    """One Word document. ``known`` holds the numbers and pages found in an earlier pass of the same build."""

    def __init__(self, title, *, subject="", font="Times New Roman", size=11.5, known=None, footer="", created=None):
        self.document, self.known = Document(), known or {"labels": {}, "pages": {}}
        self.labels, self.entries, self.counts, self.chapter, self._mark = {}, [], {"Figure": 0, "Table": 0}, [0, 0, 0], 0
        self.narrow, self.together = [], 12                                                     # tables whose words do not fit; tables up to 12 rows stay on one page
        self.font, self.size = font, size
        section = self.document.sections[0]
        section.page_width, section.page_height, section.orientation = Mm(210), Mm(297), WD_ORIENT.PORTRAIT
        section.left_margin, section.right_margin, section.top_margin, section.bottom_margin = Mm(30), Mm(25), Mm(25), Mm(23)
        section.header_distance = section.footer_distance = Mm(12)
        section.different_first_page_header_footer = True
        self.width = 155.0
        self._styles()
        self._numbering()
        foot = section.footer.paragraphs[0]
        foot.style = self.document.styles["Footer"]
        old = self.document.styles["Footer"].element.get_or_add_pPr().find(qn("w:tabs"))
        if old is not None:
            old.getparent().remove(old)
        foot.paragraph_format.tab_stops.add_tab_stop(Mm(self.width), WD_TAB_ALIGNMENT.RIGHT)
        foot.add_run(footer + "\t")
        _field(foot, "PAGE", "1")
        core = self.document.core_properties
        core.title, core.subject, core.author, core.last_modified_by, core.comments, core.keywords = title, subject, "", "", "", ""
        core.created = core.modified = created or datetime.now().replace(microsecond=0)

    # ---------------------------------------------------------------- styles

    def _set(self, style, *, size, bold=None, italic=None, color=INK, before=0.0, after=6.0, line=None, keep=False, align=None):
        style.font.name, style.font.size, style.font.color.rgb = self.font, Pt(size), RGBColor.from_string(color)
        fonts = style.element.get_or_add_rPr().get_or_add_rFonts()
        for key in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
            fonts.set(qn(key), self.font)
        for key in ("w:asciiTheme", "w:hAnsiTheme", "w:cstheme", "w:eastAsiaTheme"):
            if fonts.get(qn(key)) is not None:
                del fonts.attrib[qn(key)]
        if bold is not None:
            style.font.bold = bold
        if italic is not None:
            style.font.italic = italic
        form = style.paragraph_format
        form.space_before, form.space_after, form.keep_with_next = Pt(before), Pt(after), keep
        form.widow_control = True
        if line:
            form.line_spacing = line
        if align is not None:
            form.alignment = align

    def _styles(self):
        s = self.document.styles
        self._set(s["Normal"], size=self.size, line=1.15, after=7)
        language = OxmlElement("w:lang")
        language.set(qn("w:val"), "en-GB")
        s["Normal"].element.get_or_add_rPr().append(language)
        self._set(s["Title"], size=26, bold=True, color=HEAD, before=0, after=8, line=1.05)
        border = s["Title"].element.get_or_add_pPr().find(qn("w:pBdr"))
        if border is not None:
            border.getparent().remove(border)
        self._set(s["Subtitle"], size=14, italic=False, color=MUTED, after=6)
        self._set(s["Heading 1"], size=17, bold=True, color=HEAD, before=0, after=10, keep=True)
        self._set(s["Heading 2"], size=13.5, bold=True, color=HEAD, before=14, after=5, keep=True)
        self._set(s["Heading 3"], size=12, bold=True, color=INK, before=10, after=4, keep=True)
        self._set(s["Caption"], size=10, bold=False, color=INK, before=4, after=3, line=1.0)
        self._set(s["Footer"], size=9, color=MUTED, after=0)
        self._set(s["List Bullet"], size=self.size, after=3, line=1.12)
        self._set(s["List Number"], size=self.size, after=3, line=1.12)
        for name in ("List Bullet", "List Number"):                                 # keep the space after the last line of a list
            close = s[name].element.get_or_add_pPr().find(qn("w:contextualSpacing"))
            if close is not None:
                close.getparent().remove(close)
        for name, size, color, before, after in (("Table Text", 9.5, INK, 0, 0), ("Source Note", 9, MUTED, 2, 12), ("Contents Title", 17, HEAD, 0, 10)):
            style = s.add_style(name, WD_STYLE_TYPE.PARAGRAPH)
            style.base_style = s["Normal"]
            self._set(style, size=size, color=color, before=before, after=after, line=1.0, bold=name == "Contents Title")
        style = s.add_style("Reference", WD_STYLE_TYPE.PARAGRAPH)
        style.base_style = s["Normal"]
        self._set(style, size=self.size - 0.5, after=5, line=1.05)
        style.paragraph_format.left_indent, style.paragraph_format.first_line_indent = Mm(8), Mm(-8)
        for name, indent, bold in (("TOC 1", 0, True), ("TOC 2", 7, False), ("Table of Figures", 0, False)):
            style = s[name] if name in [x.name for x in s] else s.add_style(name, WD_STYLE_TYPE.PARAGRAPH)
            style.base_style = s["Normal"]
            self._set(style, size=10.5, bold=bold, before=4 if bold else 0, after=1.5, line=1.0)
            style.paragraph_format.left_indent = Mm(indent)
            style.paragraph_format.right_indent = Mm(9)
            style.paragraph_format.tab_stops.add_tab_stop(Mm(self.width), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS)

    def _numbering(self):
        """Multilevel list 1, 1.1, 1.1.1 tied to the heading styles."""
        numbering = self.document.part.numbering_part.element
        abstract = OxmlElement("w:abstractNum")
        abstract.set(qn("w:abstractNumId"), "90")
        kind = OxmlElement("w:multiLevelType")
        kind.set(qn("w:val"), "multilevel")
        abstract.append(kind)
        for level in range(3):
            lvl = OxmlElement("w:lvl")
            lvl.set(qn("w:ilvl"), str(level))
            for tag, value in (("w:start", "1"), ("w:numFmt", "decimal"), ("w:pStyle", f"Heading{level + 1}"), ("w:suff", "tab"), ("w:lvlText", ".".join(f"%{i + 1}" for i in range(level + 1))), ("w:lvlJc", "left")):
                node = OxmlElement(tag)
                node.set(qn("w:val"), value)
                lvl.append(node)
            form, indent = OxmlElement("w:pPr"), OxmlElement("w:ind")
            indent.set(qn("w:left"), str((680, 794, 907)[level]))
            indent.set(qn("w:hanging"), str((680, 794, 907)[level]))
            form.append(indent)
            lvl.append(form)
            abstract.append(lvl)
        first = numbering.find(qn("w:num"))
        first.addprevious(abstract) if first is not None else numbering.append(abstract)
        num = OxmlElement("w:num")
        num.set(qn("w:numId"), "90")
        link = OxmlElement("w:abstractNumId")
        link.set(qn("w:val"), "90")
        num.append(link)
        numbering.append(num)
        for level in range(3):
            pr = self.document.styles[f"Heading {level + 1}"].element.get_or_add_pPr()
            node = OxmlElement("w:numPr")
            for tag, value in (("w:ilvl", level), ("w:numId", 90)):
                child = OxmlElement(tag)
                child.set(qn("w:val"), str(value))
                node.append(child)
            pr.append(node)

    def _steps(self):
        """New numbered list that starts at 1."""
        numbering = self.document.part.numbering_part.element
        style = self.document.styles["List Number"].element.pPr.numPr.numId.val
        source = next(n for n in numbering.findall(qn("w:num")) if n.get(qn("w:numId")) == str(style))
        new = max(int(n.get(qn("w:numId"))) for n in numbering.findall(qn("w:num"))) + 1
        num = OxmlElement("w:num")
        num.set(qn("w:numId"), str(new))
        link = OxmlElement("w:abstractNumId")
        link.set(qn("w:val"), source.find(qn("w:abstractNumId")).get(qn("w:val")))
        num.append(link)
        override, start = OxmlElement("w:lvlOverride"), OxmlElement("w:startOverride")
        override.set(qn("w:ilvl"), "0")
        start.set(qn("w:val"), "1")
        override.append(start)
        num.append(override)
        numbering.append(num)
        return new

    # ---------------------------------------------------------------- text

    def write(self, paragraph, text, *, size=None, bold=None, color=None):
        """Append marked-up text to a paragraph."""
        for part in MARKUP.split(str(text)):
            if not part:
                continue
            if part.startswith("[["):
                self._reference(paragraph, part[2:-2], size)
                continue
            kind = part[0] if MARKUP.fullmatch(part) else ""
            if kind and part.startswith("**"):
                self.write(paragraph, part[2:-2], size=size, bold=True, color=color)
                continue
            run = paragraph.add_run()
            self._text(run, part[1:-1] if kind in "`~^" and kind else tie(part[1:-1] if kind else part))
            if size:
                run.font.size = Pt(size)
            if color:
                run.font.color.rgb = RGBColor.from_string(color)
            if bold:
                run.bold = True
            if kind == "*":
                run.italic = True
            elif kind == "~":
                run.font.subscript = True
            elif kind == "^":
                run.font.superscript = True
            elif kind == "`":
                run.font.name = "Consolas"
                run._r.get_or_add_rPr().get_or_add_rFonts().set(qn("w:cs"), "Consolas")
                run.font.size = Pt((size or self.size) - 1)
        return paragraph

    @staticmethod
    def _text(run, text):
        """Text of a run; U+2011 becomes the non-breaking hyphen of Word."""
        for i, piece in enumerate(text.split("\u2011")):
            if i:
                run._r.append(OxmlElement("w:noBreakHyphen"))
            if piece:
                run._r.add_t(piece)

    def _reference(self, paragraph, key, size=None):
        bare, key = key.startswith("#"), key.lstrip("#")
        label = self.known["labels"].get(key) or self.labels.get(key) or "?"
        name = key.replace(":", "_")
        switch = "\\r \\h" if label.startswith("chapter") else "\\h"
        if label.startswith("chapter"):
            start = re.search(r"(^|[.:?!])\s*$", paragraph.text)                       # a sentence that begins with the reference
            run = paragraph.add_run("" if bare else "Chapter\u00a0" if start else "chapter\u00a0")
            if size:
                run.font.size = Pt(size)
            label = label.split(" ", 1)[1]
        _field(paragraph, f"REF {name} {switch}", label, size=size)

    def paragraph(self, text, style=None, *, keep=False, align=None):
        p = self.document.add_paragraph(style=style)
        self.write(p, text)
        if keep:
            p.paragraph_format.keep_with_next = True
        if align:
            p.alignment = align
        return p

    def bullets(self, items):
        for item in items:
            self.paragraph(item, "List Bullet")
        self.document.paragraphs[-1].paragraph_format.space_after = Pt(9)

    def steps(self, items):
        number = self._steps()
        for item in items:
            p = self.paragraph(item, "List Number")
            pr = p._p.get_or_add_pPr().get_or_add_numPr()
            pr.get_or_add_ilvl().val, pr.get_or_add_numId().val = 0, number
        self.document.paragraphs[-1].paragraph_format.space_after = Pt(9)

    def heading(self, text, level=1, key=None, *, numbered=True, new_page=None, short=None):
        """Heading of level 1 to 3. ``short`` is the first part of the text that references show, for example "Appendix A"."""
        p = self.document.add_heading(short or text, level)
        if short:
            p.add_run(text[len(short):])
        if new_page if new_page is not None else level == 1:
            p.paragraph_format.page_break_before = True
        number = ""
        if numbered:
            self.chapter[level - 1] += 1
            self.chapter[level:] = [0] * (3 - level)
            number = ".".join(str(x) for x in self.chapter[:level])
        else:
            pr = p._p.get_or_add_pPr().get_or_add_numPr()
            pr.get_or_add_ilvl().val, pr.get_or_add_numId().val = 0, 0
            p.paragraph_format.left_indent = p.paragraph_format.first_line_indent = Mm(0)
        self._mark += 1
        name = (key or f"head_{self._mark}").replace(":", "_")
        first = next(i for i, child in enumerate(p._p) if child.tag == qn("w:r"))
        _bookmark(p, name, self._mark, first, first if short else len(p._p) - 1)
        if key:
            self.labels[key] = f"chapter {number}" if numbered else short or text
        self.entries.append((f"head{level}", name, number, text))
        return p

    # ---------------------------------------------------------------- tables and figures

    def _caption(self, kind, key, text, *, keep):
        self.counts[kind] += 1
        number, name = self.counts[kind], key.replace(":", "_")
        p = self.document.add_paragraph(style="Caption")
        p.paragraph_format.keep_with_next = keep
        start = len(p._p)
        p.add_run(f"{kind} ").bold = True
        _field(p, f"SEQ {kind} \\* ARABIC", str(number), bold=True)
        self._mark += 1
        _bookmark(p, name, self._mark, start, len(p._p) - 1)
        p.add_run(". ").bold = True
        self.write(p, text)
        self.labels[key] = f"{kind} {number}"
        self.entries.append((kind, name, str(number), re.sub(r"[*~^`]", "", text)))
        return p

    def _least(self, text, size, bold):
        """Width in mm that the longest word of a cell needs."""
        font = _font(self.font, bold)
        words = re.split(r"[ \-]", tie(re.sub(r"\[\[[^\]]*\]\]", "Table 00", re.sub(r"\*\*|~|\^|`", "", text)))) if font else [""]
        return max(font.getlength(w) for w in words) / 200 * size * 25.4 / 72 + 3.6 if font else 0

    def fit(self, head, rows, widths, size):
        """Widen the columns that are narrower than their longest word; the other columns give the space."""
        least = [max([self._least(str(head[j]), size, True)] + [self._least(str(r[j]), size, str(r[j]).startswith("**") or str(r[j]) in ("REVIEW", "CHECK")) for r in rows if not isinstance(r, str) and r[j] is not None]) for j in range(len(head))]
        lack, spare = sum(max(0, b - a) for a, b in zip(widths, least)), [max(0, a - b) for a, b in zip(widths, least)]
        if not lack or sum(spare) < lack:
            if lack:
                self.narrow.append((head, [round(x, 1) for x in least]))
            return list(widths)
        return [b if b > a else a - lack * s / sum(spare) for a, b, s in zip(widths, least, spare)]

    def table(self, key, caption, head, rows, widths, *, align=None, source=None, size=9.5, formulas=(), total=False):
        """Table with a repeated head row. ``widths`` in mm; ``align`` one letter l, c or r for each column; ``formulas`` columns whose symbols get subscripts.
        A row that is a string becomes a subheading over the full width."""
        if abs(sum(widths) - self.width) > 0.6:
            raise ValueError(f"{key}: widths add up to {sum(widths)} mm, not {self.width}")
        widths = self.fit(head, rows, widths, size)
        if key:
            self._caption("Table", key, caption, keep=True)
        t = self.document.add_table(rows=0, cols=len(head))
        t.alignment, t.autofit = WD_TABLE_ALIGNMENT.LEFT, False
        props = t._tbl.tblPr
        borders = OxmlElement("w:tblBorders")
        for edge, weight in (("top", 8), ("bottom", 8), ("insideH", 4)):
            node = OxmlElement(f"w:{edge}")
            for name, value in (("val", "single"), ("sz", str(weight)), ("space", "0"), ("color", MUTED if weight == 8 else LINE)):
                node.set(qn(f"w:{name}"), value)
            borders.append(node)
        props.append(borders)
        margins = OxmlElement("w:tblCellMar")
        for edge, value in (("top", 40), ("left", 90), ("bottom", 40), ("right", 90)):
            node = OxmlElement(f"w:{edge}")
            node.set(qn("w:w"), str(value))
            node.set(qn("w:type"), "dxa")
            margins.append(node)
        props.append(margins)
        align = align or "l" * len(head)
        side = {"l": WD_ALIGN_PARAGRAPH.LEFT, "c": WD_ALIGN_PARAGRAPH.CENTER, "r": WD_ALIGN_PARAGRAPH.RIGHT}
        for i, row in enumerate([head, *rows]):
            line = t.add_row()
            for tag in ["w:cantSplit"] + (["w:tblHeader"] if i == 0 else []):
                line._tr.get_or_add_trPr().append(OxmlElement(tag))
            keep = i < 3 or i >= len(rows) - 1 or len(rows) <= self.together or isinstance(row, str)
            if isinstance(row, str):
                cell = line.cells[0].merge(line.cells[-1])
                cell.width = Mm(sum(widths))
                p = cell.paragraphs[0]
                p.style, p.paragraph_format.keep_with_next = self.document.styles["Table Text"], True
                self.write(p, row, size=size, bold=True)
                continue
            for j, value in enumerate(row):
                cell = line.cells[j]
                cell.width = Mm(widths[j])
                cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER if i == 0 else WD_CELL_VERTICAL_ALIGNMENT.TOP
                p = cell.paragraphs[0]
                p.style = self.document.styles["Table Text"]
                p.alignment = side[align[j]]
                p.paragraph_format.keep_with_next = keep and (i < len(rows) or bool(source))
                text = "" if value is None else str(value)
                color = {"REVIEW": REVIEW, "CHECK": FAIL}.get(text)
                self.write(p, symbols(text) if j in formulas and i else text, size=size, bold=i == 0 or bool(color) or (total and i == len(rows)), color=color)
                if i == 0:
                    _shade(cell, BAND)
        grid = t._tbl.tblGrid
        for column, width in zip(grid.findall(qn("w:gridCol")), widths):
            column.set(qn("w:w"), str(round(width * 56.6929)))
        self.note(source)
        return t

    def note(self, text):
        """Grey line with the source of a table or figure."""
        p = self.document.add_paragraph(style="Source Note")
        if text:
            self.write(p, text)
        else:
            p.paragraph_format.space_after = Pt(6)
        return p

    def figure(self, key, caption, path, *, width=150.0, source=None, alt=None):
        p = self.document.add_paragraph()
        p.alignment, p.paragraph_format.keep_with_next, p.paragraph_format.space_after, p.paragraph_format.space_before = WD_ALIGN_PARAGRAPH.CENTER, True, Pt(3), Pt(6)
        picture = p.add_run().add_picture(str(path), width=Mm(width))
        picture._inline.docPr.set("descr", alt or re.sub(r"[*~^`]", "", caption))
        self._caption("Figure", key, caption, keep=bool(source))
        self.note(source)

    # ---------------------------------------------------------------- contents

    def contents(self, title, kind, *, new_page=True):
        """Contents list (``kind`` "head", "Figure" or "Table") as a TOC field with stored entries."""
        p = self.document.add_paragraph(title, style="Contents Title")
        p.paragraph_format.page_break_before = new_page
        p.paragraph_format.keep_with_next = True
        p.paragraph_format.space_before = Pt(0 if new_page else 16)
        entries = [e for e in self.known.get("entries", []) if (e[0] in ("head1", "head2") if kind == "head" else e[0] == kind)]
        instruction = 'TOC \\o "1-2" \\h \\z \\u' if kind == "head" else f'TOC \\h \\z \\c "{kind}"'
        lines = entries or [("head1", "", "", "Update this field")]
        for i, (what, name, number, text) in enumerate(lines):
            style = {"head1": "TOC 1", "head2": "TOC 2"}.get(what, "Table of Figures")
            q = self.document.add_paragraph(style=style)
            if i == 0:
                for part in ("begin", "instr", "separate"):
                    run = q.add_run()
                    if part == "instr":
                        node = OxmlElement("w:instrText")
                        node.set(qn("xml:space"), "preserve")
                        node.text = f" {instruction} "
                    else:
                        node = OxmlElement("w:fldChar")
                        node.set(qn("w:fldCharType"), part)
                    run._r.append(node)
            link = OxmlElement("w:hyperlink")
            link.set(qn("w:anchor"), name)
            q._p.append(link)
            label = f"{kind} {number}. {text}" if kind != "head" else f"{number}  {text}" if number else text
            for piece in (label, "\t" + str(self.known["pages"].get(name, ""))):
                run = q.add_run(piece)
                link.append(run._r)
            if i == len(lines) - 1:
                run, node = q.add_run(), OxmlElement("w:fldChar")
                node.set(qn("w:fldCharType"), "end")
                run._r.append(node)

    def save(self, path):
        """Write the file without folder entries in the ZIP archive."""
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        self.document.save(path)
        with zipfile.ZipFile(path) as source:
            folders = any(name.endswith("/") for name in source.namelist())
        if folders:
            raise ValueError(f"{path} holds folder entries")
        return path


def to_pdf(path, folder):
    """Convert a Word file with LibreOffice; returns None when LibreOffice is not installed."""
    office = shutil.which("soffice") or shutil.which("libreoffice")
    if not office:
        return None
    folder = Path(folder)
    subprocess.run([office, f"-env:UserInstallation={(folder / 'profile').as_uri()}", "--headless", "--convert-to", "pdf", "--outdir", str(folder), str(path)], check=True, capture_output=True, timeout=300)
    return folder / (Path(path).stem + ".pdf")


def find_pages(pdf, entries):
    """Page of every heading and caption in a PDF."""
    text = subprocess.run(["pdftotext", "-layout", str(pdf), "-"], check=True, capture_output=True, timeout=120).stdout.decode("utf-8", "replace")
    flat = lambda s: re.sub(r"\s+", "", s)                                                                                   # noqa: E731
    pages = [[flat(line) for line in page.splitlines() if not re.search(r"\.{4,}|…", line)] for page in text.split("\f")]
    found, at = {}, 0
    order = [e for e in entries if e[0].startswith("head")], [e for e in entries if e[0] == "Figure"], [e for e in entries if e[0] == "Table"]
    for group in order:
        at = 0
        for what, name, number, title in group:
            want = flat(f"{number}{title}" if what.startswith("head") else f"{what}{number}.{title}")[:38]
            for i in range(at, len(pages)):
                if any(line.startswith(want) or (len(line) > 18 and want.startswith(line) and not what.startswith("head")) for line in pages[i]):
                    found[name], at = i + 1, i
                    break
    return found, len(pages) - 1


def build(make, path, *, passes=3):
    """Build a document until its numbers and pages repeat. ``make(known)`` returns a filled WordReport."""
    known = {"labels": {}, "pages": {}, "entries": []}
    total = None
    with tempfile.TemporaryDirectory() as folder:
        for _ in range(passes):
            report = make(known)
            report.save(path)
            pdf = to_pdf(path, folder)
            pages, total = find_pages(pdf, report.entries) if pdf else ({}, None)
            new = {"labels": dict(report.labels), "pages": pages, "entries": list(report.entries)}
            if new == known:
                break
            known = new
    missing = [e for e in known["entries"] if e[1] not in known["pages"]] if total else []
    return {"pages": total, "missing": missing, "narrow": report.narrow, "entries": known["entries"], "labels": known["labels"]}
