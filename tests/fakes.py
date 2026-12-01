"""Test doubles. Canned doctrine lives here only: production never serves invented passages."""

from __future__ import annotations

from cell.doctrine.retriever import CitationRegistry, DoctrinePassage


class FakeRetriever:
    """Deterministic fake retriever for fast testing and CPU environments (FR-39)."""

    def __init__(self) -> None:
        self.registry = CitationRegistry()
        self.query_history: list[str] = []

    def retrieve(
        self,
        query: str,
        k: int = 3,
        rule_id: str | None = None,
        finding_ids: list[str] | None = None,
    ) -> list[DoctrinePassage]:
        self.query_history.append(query)
        f_ids = finding_ids or []

        q_lower = query.lower()
        passages: list[DoctrinePassage] = []

        if "cheminee" in q_lower or "talweg" in q_lower:
            cid = self.registry.get_citation_id("GDO_FDF_2020.pdf", "Topographie et aérologie", "Talwegs étroits")
            passages.append(
                DoctrinePassage(
                    citation_id=cid,
                    text="L'effet de cheminée accélère la propagation dans les talwegs étroits alignés dans le vent. Interdiction d'engager des moyens dans le fond de thalweg.",
                    source_file="GDO_FDF_2020.pdf",
                    title="Topographie et aérologie",
                    section="Talwegs étroits",
                    cosine_score=0.88,
                    rerank_score=0.94,
                    query=query,
                    rule_id=rule_id,
                    finding_ids=f_ids,
                )
            )
        elif "vent" in q_lower or "bascule" in q_lower:
            cid = self.registry.get_citation_id("GDO_FDF_2020.pdf", "Aérologie", "Bascule de vent")
            passages.append(
                DoctrinePassage(
                    citation_id=cid,
                    text="En cas de bascule de vent prévue, anticiper la transformation du flanc en nouvelle tête de feu et sécuriser les personnels sur les flancs exposés.",
                    source_file="GDO_FDF_2020.pdf",
                    title="Aérologie",
                    section="Bascule de vent",
                    cosine_score=0.85,
                    rerank_score=0.91,
                    query=query,
                    rule_id=rule_id,
                    finding_ids=f_ids,
                )
            )
        elif "evacuation" in q_lower or "erp" in q_lower or "ecole" in q_lower:
            cid = self.registry.get_citation_id("GTO_ERP_2019.pdf", "Protection des populations", "Évacuation des ERP")
            passages.append(
                DoctrinePassage(
                    citation_id=cid,
                    text="Pour les ERP et écoles, le confinement sur place dans des bâtiments étanches est privilégié si la fenêtre d'évacuation est inférieure au délai d'acheminement.",
                    source_file="GTO_ERP_2019.pdf",
                    title="Protection des populations",
                    section="Évacuation des ERP",
                    cosine_score=0.89,
                    rerank_score=0.96,
                    query=query,
                    rule_id=rule_id,
                    finding_ids=f_ids,
                )
            )
        else:
            cid = self.registry.get_citation_id("GDO_General.pdf", "Tactique opérationnelle", "Sécurité des équipes")
            passages.append(
                DoctrinePassage(
                    citation_id=cid,
                    text=f"Mesures doctrinales et règles d'engagement de sécurité civile relatives à : {query}.",
                    source_file="GDO_General.pdf",
                    title="Tactique opérationnelle",
                    section="Sécurité des équipes",
                    cosine_score=0.75,
                    rerank_score=0.80,
                    query=query,
                    rule_id=rule_id,
                    finding_ids=f_ids,
                )
            )

        return passages[:k]
