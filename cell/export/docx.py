"""Export the operational brief to a branded Word report (T-30; FR-48, A-18).

With a ``ReportContext`` the report carries the logos, key figures, the situation map, the weather
table and the priority findings before the SAOIECL note. Without one it is the plain note.
"""

from __future__ import annotations

import io
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import docx
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Inches, Pt, RGBColor
from PIL import Image

from cell.doctrine.retriever import DoctrinePassage
from cell.llm.brief import Brief

BRAND = RGBColor(0x55, 0x15, 0x30)
BRAND_HEX = "551530"
LIGHT_HEX = "F7F0F3"
GOLD_HEX = "C9A24A"
MUTED = RGBColor(0x6C, 0x55, 0x60)
SEVERITY_FR = {"critical": "Critique", "high": "Élevé", "medium": "Moyen", "low": "Faible"}
SEVERITY_HEX = {"critical": "B42318", "high": "C2410C", "medium": "8A5A00", "low": "1D5FB8"}
CARDINALS = ["N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE", "S", "SSO", "SO", "OSO", "O", "ONO", "NO", "NNO"]


@dataclass
class ReportContext:
    """Everything the report shows besides the brief text."""

    title: str
    departement: str = ""
    t0_label: str = ""
    key_figures: list[tuple[str, str]] = field(default_factory=list)
    map_png: bytes | None = None
    weather_rows: list[list[str]] = field(default_factory=list)
    weather_note: str = ""
    findings: list[dict[str, Any]] = field(default_factory=list)
    data_gaps: list[str] = field(default_factory=list)
    logo_dir: Path | None = None


def cardinal(deg: float) -> str:
    return CARDINALS[round((deg % 360) / 22.5) % 16]


def _shade(cell: Any, hex_color: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_color)
    tc_pr.append(shd)


def _no_borders(table: Any) -> None:
    tbl_pr = table._tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = OxmlElement(f"w:{edge}")
        el.set(qn("w:val"), "nil")
        borders.append(el)
    tbl_pr.append(borders)


_XML_ILLEGAL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")


def _xml_safe(text: str) -> str:
    """Word's XML refuses control characters; PDF-extracted doctrine often has form feeds."""
    return _XML_ILLEGAL.sub(" ", text)


def _run(par: Any, text: str, *, bold: bool = False, size: float | None = None, color: RGBColor | None = None, italic: bool = False) -> Any:
    r = par.add_run(text)
    r.bold, r.italic = bold, italic
    if size:
        r.font.size = Pt(size)
    if color is not None:
        r.font.color.rgb = color
    return r


def _inline(par: Any, text: str) -> None:
    """Write text, honouring **bold** and *italic* markdown."""
    for part in re.split(r"(\*\*[^*]+\*\*|\*[^*\s][^*]*\*)", text):
        if part.startswith("**") and part.endswith("**") and len(part) > 4:
            par.add_run(part[2:-2]).bold = True
        elif part.startswith("*") and part.endswith("*") and len(part) > 2:
            par.add_run(part[1:-1]).italic = True
        elif part:
            par.add_run(part)


def _style_headings(doc: Any) -> None:
    normal = doc.styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(10.5)
    for name, size in (("Title", 22), ("Heading 1", 16), ("Heading 2", 13), ("Heading 3", 11.5)):
        st = doc.styles[name]
        st.font.name = "Georgia"
        st.element.rPr.rFonts.set(qn("w:eastAsia"), "Georgia")
        st.font.size = Pt(size)
        st.font.bold = True
        st.font.color.rgb = BRAND
        if name == "Heading 1":  # gold rule under each section title
            ppr = st.element.get_or_add_pPr()
            bdr = OxmlElement("w:pBdr")
            bottom = OxmlElement("w:bottom")
            for k, v in (("val", "single"), ("sz", "8"), ("space", "2"), ("color", GOLD_HEX)):
                bottom.set(qn(f"w:{k}"), v)
            bdr.append(bottom)
            ppr.append(bdr)


def _footer(doc: Any, text: str) -> None:
    par = doc.sections[0].footer.paragraphs[0]
    par.alignment = WD_ALIGN_PARAGRAPH.CENTER
    _run(par, text + "  ·  Page ", size=8, color=MUTED)
    r = par.add_run()
    r.font.size = Pt(8)
    for tag, txt in (("begin", None), (None, "PAGE"), ("end", None)):
        if tag:
            el = OxmlElement("w:fldChar")
            el.set(qn("w:fldCharType"), tag)
        else:
            el = OxmlElement("w:instrText")
            el.text = txt
        r._r.append(el)


def _banner(doc: Any, ctx: ReportContext | None, brief: Brief) -> None:
    """Maroon header band: EDHEC logo, title, Climate Innov logo."""
    table = doc.add_table(rows=1, cols=3)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    _no_borders(table)
    table.autofit = False
    widths = (Cm(4.2), Cm(8.8), Cm(4.2))
    for cell, w in zip(table.rows[0].cells, widths, strict=True):
        cell.width = w
        _shade(cell, BRAND_HEX)
    for c in table.rows[0].cells:  # gold edge under the maroon band
        borders = OxmlElement("w:tcBorders")
        edge = OxmlElement("w:bottom")
        for k, v in (("val", "single"), ("sz", "24"), ("color", GOLD_HEX)):
            edge.set(qn(f"w:{k}"), v)
        borders.append(edge)
        c._tc.get_or_add_tcPr().append(borders)
    left, mid, right = table.rows[0].cells
    logos = ctx.logo_dir if ctx and ctx.logo_dir else None
    for cell, fname, width in ((left, "edhec-white.png", Cm(3.4)), (right, "climateinnov-white.png", Cm(3.4))):
        par = cell.paragraphs[0]
        par.alignment = WD_ALIGN_PARAGRAPH.CENTER
        if logos and (logos / fname).exists():
            par.add_run().add_picture(str(logos / fname), width=width)
    p = mid.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    _run(p, "NOTE DE SITUATION OPÉRATIONNELLE\n", bold=True, size=14, color=RGBColor(255, 255, 255))
    sub = ctx.title if ctx else ""
    _run(p, f"{sub}\nFeux de forêt · aide à la décision · v{brief.version}", size=9, color=RGBColor(0xF3, 0xE9, 0xED))


def _key_figures(doc: Any, ctx: ReportContext) -> None:
    if not ctx.key_figures:
        return
    cols = min(4, len(ctx.key_figures))
    rows = -(-len(ctx.key_figures) // cols)
    table = doc.add_table(rows=rows, cols=cols)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    _no_borders(table)
    for row in table.rows:
        for c in row.cells:
            c.width = Cm(17.2 / cols)
    for i, (label, value) in enumerate(ctx.key_figures):
        cell = table.rows[i // cols].cells[i % cols]
        _shade(cell, LIGHT_HEX)
        par = cell.paragraphs[0]
        par.alignment = WD_ALIGN_PARAGRAPH.CENTER
        _run(par, f"{value}\n", bold=True, size=15, color=BRAND)
        _run(par, label, size=8.5, color=MUTED)


def _grid(doc: Any, header: list[str], rows: list[list[str]], widths: list[float] | None = None, sev_col: int | None = None) -> None:
    table = doc.add_table(rows=1, cols=len(header))
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    for c, text in zip(table.rows[0].cells, header, strict=True):
        _shade(c, BRAND_HEX)
        c.paragraphs[0].text = ""
        _run(c.paragraphs[0], text, bold=True, size=9, color=RGBColor(255, 255, 255))
    for n, r in enumerate(rows):
        cells = table.add_row().cells
        if n % 2:
            for c in cells:
                _shade(c, LIGHT_HEX)
        for j, (c, text) in enumerate(zip(cells, r, strict=True)):
            c.paragraphs[0].text = ""
            if sev_col is not None and j == sev_col:
                key = next((k for k, v in SEVERITY_FR.items() if v == text), "low")
                _run(c.paragraphs[0], text, bold=True, size=9, color=RGBColor.from_string(SEVERITY_HEX[key]))
            else:
                _run(c.paragraphs[0], text, size=9)
    if widths:
        for row in table.rows:
            for c, w in zip(row.cells, widths, strict=True):
                c.width = Cm(w)


def _body(doc: Any, markdown: str) -> None:
    for line in markdown.strip().split("\n"):
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith("### "):
            doc.add_heading(stripped[4:], level=3)
        elif stripped.startswith("## "):
            doc.add_heading(stripped[3:], level=2)
        elif stripped.startswith("# "):
            doc.add_heading(stripped[2:], level=1)
        elif stripped.startswith(("- ", "* ", "• ")):
            _inline(doc.add_paragraph(style="List Bullet"), stripped[2:])
        elif re.match(r"^\d+[.)] ", stripped):
            _inline(doc.add_paragraph(style="List Number"), re.sub(r"^\d+[.)] ", "", stripped))
        elif stripped.startswith("> "):
            par = doc.add_paragraph()
            par.paragraph_format.left_indent = Inches(0.4)
            _run(par, stripped[2:], italic=True, color=RGBColor(180, 40, 40))
        else:
            _inline(doc.add_paragraph(), stripped)


def export_brief_docx(
    brief: Brief,
    passages: list[DoctrinePassage] | None = None,
    output_path: Path | str | None = None,
    context: ReportContext | None = None,
) -> Path:
    """Write the Word report and return its path."""
    doc = docx.Document()
    _style_headings(doc)
    for s in doc.sections:
        s.page_width, s.page_height = Cm(21.0), Cm(29.7)
        s.left_margin = s.right_margin = Cm(1.9)
        s.top_margin, s.bottom_margin = Cm(1.5), Cm(1.6)
    _footer(doc, "Aide à la décision : le commandant des opérations décide")
    _banner(doc, context, brief)

    meta = doc.add_paragraph()
    meta.alignment = WD_ALIGN_PARAGRAPH.CENTER
    bits = [f"Version {brief.version} ({brief.source})", f"rédigée le {brief.created_at[:19].replace('T', ' ')}", f"modèle {brief.model}"]
    if context and context.t0_label:
        bits.insert(0, f"Début de simulation : {context.t0_label}")
    _run(meta, "  ·  ".join(bits), italic=True, size=8.5, color=MUTED)

    if context:
        _key_figures(doc, context)
        if context.map_png:
            doc.add_heading("Carte de situation", level=1)
            w_px, h_px = Image.open(io.BytesIO(context.map_png)).size
            doc.add_picture(io.BytesIO(context.map_png), width=Cm(min(17.2, 15.5 * w_px / h_px)))
            doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
            cap = doc.add_paragraph()
            cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
            _run(cap, "Périmètres du feu colorés par heure de simulation ; routes coupées en rouge ; bâtiments et sites atteints.", italic=True, size=8.5, color=MUTED)
        if context.weather_rows:
            doc.add_heading("Météo sur la période simulée", level=1)
            _grid(doc, ["Heure", "Vent (km/h)", "Direction", "Rafales (km/h)", "Temp. (°C)", "Humidité (%)"], context.weather_rows)
            if context.weather_note:
                _run(doc.add_paragraph(), context.weather_note, italic=True, size=8.5, color=MUTED)
        if context.findings:
            doc.add_heading("Constats prioritaires", level=1)
            _grid(
                doc,
                ["Gravité", "Constat", "Échéance"],
                [[SEVERITY_FR.get(f["severity"], f["severity"]), f["title"], f["eta"]] for f in context.findings],
                widths=[2.2, 12.2, 3.0],
                sev_col=0,
            )
        if context.data_gaps:
            doc.add_heading("Limites des données", level=2)
            for g in context.data_gaps:
                doc.add_paragraph(g, style="List Bullet")
        doc.add_page_break()

    _body(doc, _xml_safe(brief.markdown))

    doc.add_page_break()
    doc.add_heading("ANNEXE : EXTRAITS DOCTRINAUX CITÉS", level=1)
    cited = {f"D{n}" for n in re.findall(r"\[D(\d+)\]", brief.markdown)}
    available = passages or []
    relevant = [p for p in available if p.citation_id in cited] or available
    if not relevant:
        doc.add_paragraph("Aucune citation doctrinale explicite n'a été rattachée à cette note.")
    for p in relevant:
        doc.add_heading(_xml_safe(f"[{p.citation_id}] {p.title} — {p.section}"), level=2)
        sub = doc.add_paragraph()
        _run(sub, f"Document : {p.source_file}", bold=True, size=9.5)
        if p.rerank_score is not None:
            sub.add_run(f" | Score pertinence : {p.rerank_score:.2f}")
        quote = doc.add_paragraph()
        quote.paragraph_format.left_indent = Inches(0.3)
        _run(quote, f"« {_xml_safe(p.text.strip())} »", italic=True)

    target = Path(output_path) if output_path else Path(f"brief_v{brief.version}.docx")
    target.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(target))
    return target
