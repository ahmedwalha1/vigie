"""Tests for Word (.docx) brief export (T-30; FR-48, A-18)."""

from pathlib import Path

import docx

from cell.doctrine.retriever import DoctrinePassage
from cell.export.docx import export_brief_docx
from cell.llm.brief import Brief


def test_export_brief_docx(tmp_path: Path):
    brief = Brief(
        version=1,
        markdown="""# NOTE DE SITUATION OPÉRATIONNELLE

## 1. SITUATION
Feu actif sur 45 ha.

## 2. ANTICIPATION
Risque d'accélération dans le talweg [D1].

- Mission 1 : protection
- Mission 2 : coupure
""",
    )

    p1 = DoctrinePassage(
        citation_id="D1",
        text="Interdiction d'engager des moyens en fond de talweg.",
        source_file="GDO_FDF_2020.pdf",
        title="Tactique",
        section="Talweg",
        rerank_score=0.92,
    )

    out_file = tmp_path / "brief.docx"
    result_path = export_brief_docx(brief, [p1], out_file)

    assert result_path.exists()
    assert result_path == out_file

    # Verify document contents by opening with docx
    doc = docx.Document(str(result_path))
    headings = [p.text for p in doc.paragraphs if p.style.name.startswith("Heading")]
    assert any("NOTE DE SITUATION" in h for h in headings)
    assert any("SITUATION" in h for h in headings)
    assert any("ANNEXE" in h for h in headings)

    full_text = "\n".join(p.text for p in doc.paragraphs)
    assert "Feu actif sur 45 ha" in full_text
    assert "[D1]" in full_text
    assert "GDO_FDF_2020.pdf" in full_text
    assert "Interdiction d'engager des moyens" in full_text
