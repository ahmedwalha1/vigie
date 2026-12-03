"""Tests for SAOIECL brief generator and markdown export (T-28; FR-44..FR-47, AC F-7)."""

from pathlib import Path

from cell.config import load_config
from cell.doctrine.retriever import DoctrinePassage
from cell.doctrine.triggers import DoctrineReport
from cell.export.markdown import export_brief_markdown, render_brief_markdown
from cell.llm.brief import (
    build_brief,
    create_edited_brief,
    list_briefs,
    save_brief,
)
from cell.situation.model import SituationObject


def test_generate_and_save_brief(tmp_path: Path):
    sit = SituationObject(
        incident={"name": "Feu Test", "departement": "11"},
        spread={"area_ha": [25.0]},
    )
    p1 = DoctrinePassage(
        citation_id="D1",
        text="Règles d'engagement sur feux de talwegs",
        source_file="GDO_FDF.pdf",
        title="Topographie",
        section="Talweg",
    )
    doc_report = DoctrineReport(passages=[p1], queries=[])

    canned_brief = """# NOTE DE SITUATION OPÉRATIONNELLE

## 1. SITUATION
Feu en cours sur 25 ha dans l'Aude.

## 2. ANTICIPATION
Propagation active vers le nord.

## 3. OBJECTIFS
Sauvegarde des habitations.

## 4. IDÉE DE MANŒUVRE
Établissement sur piste DFCI selon la doctrine [D1].

## 5. EXÉCUTION
Engagement du GIFF 1.

## 6. COMMANDEMENT ET TRANSMISSIONS
PC de colonne établi à la croisée des chemins.

## 7. LOGISTIQUE
Alimentation sur citerne DFCI.
"""

    brief = build_brief(canned_brief, sit, doc_report, "rendu", load_config())

    assert brief.version == 1
    assert brief.source == "generated"
    assert "SITUATION" in brief.markdown
    assert "[D1]" in brief.markdown
    assert brief.situation_hash != ""
    assert brief.horizon_min is None  # whole simulation
    assert build_brief(canned_brief, sit, doc_report, "rendu", load_config(), horizon_min=240).horizon_min == 240

    # Test saving
    briefs_dir = tmp_path / "briefs"
    save_brief(brief, briefs_dir)
    assert (briefs_dir / "1.json").exists()

    # Test editing
    edited = create_edited_brief(briefs_dir, "# NOTE MODIFIÉE")
    assert edited.version == 2
    assert edited.source == "edited"
    assert (briefs_dir / "2.json").exists()

    all_b = list_briefs(briefs_dir)
    assert len(all_b) == 2


def test_render_and_export_markdown(tmp_path: Path):
    p1 = DoctrinePassage(
        citation_id="D1",
        text="Texte de doctrine sur le repli d'urgence",
        source_file="GDO_Securite.pdf",
        title="Sécurité",
        section="Repli",
        rerank_score=0.95,
    )
    from cell.llm.brief import Brief

    brief = Brief(
        version=1,
        markdown="Priorité absolue au repli tactique [D1].",
    )

    rendered = render_brief_markdown(brief, [p1])
    assert "Priorité absolue au repli tactique [D1]." in rendered
    assert "## ANNEXE : EXTRAITS DOCTRINAUX CITÉS" in rendered
    assert "[D1] Sécurité — Repli" in rendered
    assert "GDO_Securite.pdf" in rendered
    assert "Texte de doctrine sur le repli d'urgence" in rendered

    out_file = tmp_path / "brief.md"
    export_brief_markdown(brief, [p1], out_file)
    assert out_file.exists()
    assert out_file.read_text(encoding="utf-8") == rendered


def test_brief_drops_empty_bullets():
    """The model ended "7 Logistique" with a lone "*"; it showed as an empty bullet in the note and the Word export."""
    from tests.test_situation_render import _make_dummy_situation

    md = "## 7 Logistique\n* Points d'eau : 3\n*\n  - \n\nFin"
    b = build_brief(md, _make_dummy_situation(), DoctrineReport(), "ctx", load_config())
    assert b.markdown == "## 7 Logistique\n* Points d'eau : 3\n\nFin"
