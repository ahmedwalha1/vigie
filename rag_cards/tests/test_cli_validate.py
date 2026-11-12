import json

import yaml

from rag_cards import cli, pdf_pages

PAGE = "En dessous de 30 %, l'éclosion et la propagation du feu sont très fortement aggravées. Les cols sont des couloirs de feu."
Q1, Q2 = "En dessous de 30 %, l'éclosion et la propagation du feu sont très fortement aggravées.", "Les cols sont des couloirs de feu."


def setup(tmp_path, monkeypatch):
    work, cards = tmp_path / "work", tmp_path / "cards"
    for d in ("pages", "sections", "candidates"):
        (work / d).mkdir(parents=True)
    cards.mkdir()
    monkeypatch.setattr(pdf_pages, "WORK", work)
    monkeypatch.setattr(cli, "CARDS", cards)
    monkeypatch.setattr(cli, "REJECTED", cards / "_rejected.yaml")
    (work / "pages" / "doc.json").write_text(json.dumps({"file": "doc.pdf", "toc": [], "pages": [{"page": 1, "text": PAGE, "blocks": [], "img_cov": 0, "noise": None}]}))
    (work / "sections" / "doc.json").write_text(json.dumps([{"id": "s1", "doc": "doc", "path": ["2.3 Météo"], "pages": [1], "tags": {"tier": 1},
                                                             "blocks": [{"type": "text", "text": PAGE, "page": 1}]}]))
    cand = [{"id": "hygro_30", "kind": "rule", "source": {"page": 1, "quote": Q1}, "statement": "Sous 30 % le feu est aggravé.", "action": "",
             "when": [{"term": "relative_humidity_pct", "op": "<", "value": 30}]},
            {"id": "cols", "kind": "principle", "source": {"page": 1, "quote": Q2}, "statement": "Les cols sont des couloirs de feu.", "action": ""}]
    (work / "candidates" / "doc.jsonl").write_text(json.dumps({"section": "s1", "window": 0, "cards": cand}) + "\n")
    return cards


def test_review_survives_revalidation(tmp_path, monkeypatch):
    cards = setup(tmp_path, monkeypatch)
    cli.validate("doc")
    assert sorted(p.stem for p in cards.glob("*.yaml")) == ["cols", "hygro_30"]
    reviewed = yaml.safe_load((cards / "hygro_30.yaml").read_text(encoding="utf-8")) | {"status": "reviewed", "statement": "Edited by a person."}
    (cards / "hygro_30.yaml").write_text(yaml.safe_dump(reviewed, allow_unicode=True), encoding="utf-8")
    (cards / "cols.yaml").unlink()
    (cards / "_rejected.yaml").write_text(yaml.safe_dump([{"id": "cols", "doc": "doc", "page": 1, "quote": Q2, "reason": "test"}]), encoding="utf-8")
    cli.validate("doc")
    assert sorted(p.stem for p in cards.glob("*.yaml") if not p.name.startswith("_")) == ["hygro_30"]  # no copy, no comeback
    assert yaml.safe_load((cards / "hygro_30.yaml").read_text(encoding="utf-8"))["statement"] == "Edited by a person."
