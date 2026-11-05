from rag_cards.pdf_pages import _table_md, noise

BODY = "Le chef de groupe choisit le type d'attaque selon la puissance du feu, le vent et les enjeux. " * 3


def test_noise_rules():
    assert noise("54", 0.0) == "empty"
    assert noise("Carte des pélicandromes", 0.9) == "image_only"
    assert noise("SOMMAIRE\n" + BODY, 0.0) == "toc"
    assert noise("\n".join(f"{i}. Chapitre ........ {i * 4}" for i in range(1, 10)), 0.0) == "toc"
    assert noise("Comment utiliser le corpus doctrinal ?\n" + BODY, 0.0) == "front_matter"
    assert noise("| Date | Page(s) | Objet |\n|---|---|---|\n" + BODY, 0.0) == "revision_log"
    assert noise(BODY, 0.6) is None  # real text under a large figure is kept


class FakeTable:
    def __init__(self, rows):
        self.rows = rows

    def extract(self):
        return self.rows


def test_table_merged_cells_and_offset_headers():
    t = FakeTable([[None, "SOURCE", None, "RISQUE"],
                   ["Mains sales", None, "Intoxication", None],
                   ["Eau", "Eau", "Infection", None]])  # merged cell repeats its text
    assert _table_md(t).splitlines() == ["| SOURCE | RISQUE |", "|---|---|",
                                         "| Mains sales | Intoxication |", "| Eau | Infection |"]


def test_cover_and_garbled():
    assert noise("GUIDE DE DOCTRINE OPÉRATIONNELLE\nFeux de forêts et d'espaces naturels\nDirection générale de la sécurité civile", 0.1, 1) == "cover"
    assert noise("TTTToooouuuulllloooonnnn DDDDrrrraaaagggguuuuiiiiggggnnnnaaaannnn " * 3, 0.0) == "garbled"
    assert noise(BODY * 2, 0.0, 1) is None  # a long first page is real content


def test_table_without_text_gives_no_block():
    assert _table_md(FakeTable([[None, ""], ["", None]])) == ""
