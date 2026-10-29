"""Trigger engine evaluating rules against Situation findings and attaching doctrine (T-26; F-6, FR-41, FR-42, FR-43)."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field

from cell.config import AppConfig, load_config
from cell.doctrine.retriever import DoctrinePassage, DoctrineRetrieverProtocol
from cell.situation.model import Finding, SituationObject


class TriggerRule(BaseModel):
    """Trigger rule definition from rules.yaml."""

    id: str
    priority: int = 10
    when: dict[str, Any] = Field(default_factory=dict)
    query: str
    description: str = ""


class DoctrineReport(BaseModel):
    """Complete doctrine artifact (doctrine.json) (05 §3)."""

    passages: list[DoctrinePassage] = Field(default_factory=list)
    queries: list[dict[str, Any]] = Field(default_factory=list)
    retrieved_at: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())


def load_rules(rules_path: Path | str | None = None) -> list[TriggerRule]:
    """Load trigger rules from rules.yaml."""
    path = Path(rules_path) if rules_path else Path("rules.yaml")
    if not path.exists():
        # Fallback to local default
        return []
    with open(path, encoding="utf-8") as f:
        data = yaml.safe_load(f)
    raw_rules = data.get("rules", []) if isinstance(data, dict) else []
    return [TriggerRule(**r) for r in raw_rules]


_SEVERITY_ORDER = {"critical": 4, "high": 3, "medium": 2, "low": 1}


def _matches_condition(finding: Finding, when: dict[str, Any]) -> bool:
    """Check if finding satisfies the rule 'when' predicate."""
    rule_kind = when.get("kind")
    if rule_kind and finding.kind != rule_kind:
        return False

    min_sev = when.get("min_severity")
    if min_sev:
        target_val = _SEVERITY_ORDER.get(min_sev.lower(), 1)
        actual_val = _SEVERITY_ORDER.get(finding.severity.lower(), 1)
        if actual_val < target_val:
            return False

    if when.get("has_evac_window") is True:
        if finding.evac_window_min is None:
            return False

    return True


class TriggerEngine:
    """Evaluates rules against Situation findings and attaches doctrine citations."""

    def __init__(
        self,
        retriever: DoctrineRetrieverProtocol,
        rules: list[TriggerRule] | None = None,
        config: AppConfig | None = None,
    ) -> None:
        self.retriever = retriever
        self.rules = rules if rules is not None else load_rules()
        self.config = config or load_config()

    def run(self, situation: SituationObject) -> DoctrineReport:
        """Evaluate rules, retrieve passages, attach citation IDs, and return report."""
        registry = getattr(self.retriever, "registry", None)
        if registry is not None:
            registry.reset()  # ids D1.. are numbered per saved report
        findings = situation.all_findings()

        # Map rules to triggering findings
        rule_to_findings: dict[str, list[Finding]] = {}
        for rule in self.rules:
            matched: list[Finding] = []
            for f in findings:
                if _matches_condition(f, rule.when):
                    matched.append(f)
            if matched:
                rule_to_findings[rule.id] = matched

        # Build candidate queries
        # Sort rules by priority (ascending, 1 is highest), then by maximum finding severity
        active_rules = [r for r in self.rules if r.id in rule_to_findings]

        def sort_key(rule: TriggerRule) -> tuple[int, int]:
            matched_f = rule_to_findings[rule.id]
            max_sev = max(_SEVERITY_ORDER.get(f.severity, 0) for f in matched_f)
            return (rule.priority, -max_sev)

        active_rules.sort(key=sort_key)

        # Deduplicate and cap queries
        max_queries = self.config.thresholds.doctrine.max_queries
        top_k = self.config.thresholds.doctrine.top_k

        selected_rules = active_rules[:max_queries]

        seen_passages: dict[str, DoctrinePassage] = {}
        query_records: list[dict[str, Any]] = []

        for rule in selected_rules:
            matched_f = rule_to_findings[rule.id]
            f_ids = [f.id for f in matched_f]

            passages = self.retriever.retrieve(
                query=rule.query,
                k=top_k,
                rule_id=rule.id,
                finding_ids=f_ids,
            )

            p_ids: list[str] = []
            for p in passages:
                if p.citation_id not in seen_passages:
                    seen_passages[p.citation_id] = p
                else:
                    # Merge finding IDs if already seen
                    existing = seen_passages[p.citation_id]
                    for fid in f_ids:
                        if fid not in existing.finding_ids:
                            existing.finding_ids.append(fid)
                p_ids.append(p.citation_id)

                # Attach citation_id to the findings
                for f in matched_f:
                    if p.citation_id not in f.doctrine:
                        f.doctrine.append(p.citation_id)

            query_records.append({
                "rule_id": rule.id,
                "query": rule.query,
                "priority": rule.priority,
                "passage_ids": p_ids,
            })

        report = DoctrineReport(
            passages=list(seen_passages.values()),
            queries=query_records,
            retrieved_at=datetime.now(UTC).isoformat(),
        )

        return report

    def save_report(self, report: DoctrineReport, output_file: Path | str) -> Path:
        """Write doctrine.json to disk."""
        path = Path(output_file)
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(report.model_dump(), f, indent=2, ensure_ascii=False)
        return path
