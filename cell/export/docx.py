"""Export operational brief to Microsoft Word (.docx) (T-30; FR-48, A-18)."""

from __future__ import annotations

import re
from pathlib import Path

import docx
from docx.shared import Inches, Pt, RGBColor

from cell.doctrine.retriever import DoctrinePassage
from cell.llm.brief import Brief


def export_brief_docx(
    brief: Brief,
    passages: list[DoctrinePassage] | None = None,
    output_path: Path | str | None = None,
) -> Path:
    """Generate Word (.docx) document formatted for fire commanders (FR-48)."""
    doc = docx.Document()

    # Document Title
    title_p = doc.add_heading("NOTE DE SITUATION OPÉRATIONNELLE", level=0)
    title_p.alignment = docx.enum.text.WD_ALIGN_PARAGRAPH.CENTER

    # Subtitle / Metadata
    meta_p = doc.add_paragraph()
    meta_p.alignment = docx.enum.text.WD_ALIGN_PARAGRAPH.CENTER
    meta_run = meta_p.add_run(
        f"Version : {brief.version} ({brief.source})  |  Date : {brief.created_at[:19].replace('T', ' ')}  |  Modèle : {brief.model}"
    )
    meta_run.font.size = Pt(9.5)
    meta_run.font.italic = True
    meta_run.font.color.rgb = RGBColor(100, 100, 100)

    doc.add_paragraph()  # spacer

    # Parse and write markdown body
    body = brief.markdown.strip()
    lines = body.split("\n")

    for line in lines:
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
            doc.add_paragraph(stripped[2:], style="List Bullet")
        elif stripped.startswith("> "):
            # Callout style
            callout_p = doc.add_paragraph()
            callout_p.paragraph_format.left_indent = Inches(0.4)
            c_run = callout_p.add_run(stripped[2:])
            c_run.font.italic = True
            c_run.font.color.rgb = RGBColor(180, 40, 40)
        else:
            doc.add_paragraph(stripped)

    # Citations Appendix
    doc.add_page_break()
    annexe_heading = doc.add_heading("ANNEXE : EXTRAITS DOCTRINAUX CITÉS", level=1)
    annexe_heading.paragraph_format.space_before = Pt(12)

    cited_ids = set(re.findall(r"\[D(\d+)\]", body))
    cited_full = {f"D{cid}" for cid in cited_ids}

    available_passages = passages or []
    relevant_passages = [p for p in available_passages if p.citation_id in cited_full]
    if not relevant_passages and available_passages:
        relevant_passages = available_passages

    if not relevant_passages:
        doc.add_paragraph("Aucune citation doctrinale explicite n'a été rattachée à cette note.")
    else:
        for p in relevant_passages:
            doc.add_heading(f"[{p.citation_id}] {p.title} — {p.section}", level=2)
            sub_p = doc.add_paragraph()
            sub_run = sub_p.add_run(f"Document : {p.source_file}")
            sub_run.font.bold = True
            sub_run.font.size = Pt(9.5)
            if p.rerank_score is not None:
                sub_p.add_run(f" | Score pertinence : {p.rerank_score:.2f}")

            quote_p = doc.add_paragraph()
            quote_p.paragraph_format.left_indent = Inches(0.3)
            q_run = quote_p.add_run(f"« {p.text.strip()} »")
            q_run.font.italic = True

    # Save
    target_path = Path(output_path) if output_path else Path(f"brief_v{brief.version}.docx")
    target_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(target_path))
    return target_path
