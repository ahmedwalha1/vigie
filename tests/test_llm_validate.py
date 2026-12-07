"""Tests for LLM output checks (FR-45, M-4)."""

from cell.llm.validate import check_output


def test_flags_unknown_citation_and_unseen_number():
    ctx = "Surface 120.5 ha, ETA T+45min, vitesse 12,0 m/min"
    out = check_output("1. SITUATION\nSurface 120,5 ha [D1], ETA 45 min [D2], 99 m [D1].", ctx, {"D1"})
    assert any("D2" in w for w in out)
    assert any("99" in w and "120" not in w and "45" not in w for w in out)


def test_clean_output_has_no_warnings():
    assert check_output("Front à 45 min [D1].", "T+45min", {"D1"}) == []


def test_french_number_format_and_bold_headings_are_not_flagged():
    text = "**6. COMMANDEMENT**\nSurface brûlée : 19 959,5 ha.\nH+45\n120 bâtiments"
    assert check_output(text, "area_ha: 19959.5, eta 45, buildings 120", set()) == []
    assert check_output("45\n120", "45120", set())  # a line break never joins two numbers


def test_grouped_citations_are_read_one_by_one():
    ctx = "Surface 19959 ha."
    assert check_output("Surface 19959 ha [D15, D16, D17].", ctx, {"D15", "D16", "D17"}) == []  # 15, 16, 17 are not numbers
    assert "D18" in check_output("Voir [D15, D18].", ctx, {"D15"})[0]
