"""Operational brief export to Markdown (T-28; FR-47)."""

from __future__ import annotations

import re
from pathlib import Path

from cell.doctrine.retriever import DoctrinePassage
from cell.llm.brief import Brief


def render_brief_markdown(
    brief: Brief,
    passages: list[DoctrinePassage] | None = None,
) -> str:
    """Render full markdown document with brief body and citations appendix (FR-47)."""
    body = brief.markdown.strip()

    lines: list[str] = [body, "", "---", "", "## ANNEXE : EXTRAITS DOCTRINAUX CITÉS"]

    # Detect cited [D#] in the markdown body
    cited_ids = set(re.findall(r"\[D(\d+)\]", body))
    cited_full = {f"D{cid}" for cid in cited_ids}

    available_passages = passages or []
    # Filter passages to those cited, or include all if none specifically matched
    relevant_passages = [p for p in available_passages if p.citation_id in cited_full]
    if not relevant_passages and available_passages:
        relevant_passages = available_passages

    if not relevant_passages:
        lines.append("*Aucune citation doctrinale explicite n'a été rattachée à cette note.*")
    else:
        for p in relevant_passages:
            lines.append(f"### [{p.citation_id}] {p.title} — {p.section}")
            lines.append(f"- **Document source :** `{p.source_file}`")
            if p.rerank_score is not None:
                lines.append(f"- **Score de pertinence :** {p.rerank_score:.2f}")
            lines.append(f"> {p.text.strip()}")
            lines.append("")

    return "\n".join(lines)


def export_brief_markdown(
    brief: Brief,
    passages: list[DoctrinePassage] | None = None,
    output_path: Path | str | None = None,
) -> Path:
    """Export brief to a Markdown file."""
    content = render_brief_markdown(brief, passages)
    target = Path(output_path) if output_path else Path(f"brief_v{brief.version}.md")
    target.parent.mkdir(parents=True, exist_ok=True)
    with open(target, "w", encoding="utf-8") as f:
        f.write(content)
    return target
