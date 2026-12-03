"""Génère les schémas du rapport en PDF vectoriel dans figures/ (remplissent les cadres automatiquement).

Usage : python docs/rapport/figures/src/diagrams.py [--png DOSSIER]   (--png : aperçus PNG en plus, pour relecture)
"""

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Circle, Ellipse, FancyArrowPatch, FancyBboxPatch  # noqa: E402

OUT = Path(__file__).resolve().parent.parent

GREY, BLUE, ORANGE, GREEN, PURPLE = "#e8eaed", "#d6e4f5", "#fbe3c8", "#d8efd9", "#e6dcf3"
EDGE, TXT = "#4a4f57", "#1f2328"

# Gantt : semaines (début, fin) de chaque phase. Valeurs estimées : à ajuster aux dates réelles du stage.
GANTT = [
    ("Cadrage, documentation\net inspection des données", 1, 2),
    ("Moteur de situation\net application", 2, 7),
    ("Base doctrinale\net évaluation", 7, 11),
    ("Intégration, test Ribaute\net conteneurs", 11, 13),
]


def canvas(w, h):
    fig, ax = plt.subplots(figsize=(w, h))
    ax.set_xlim(0, w * 10)
    ax.set_ylim(0, h * 10)
    ax.axis("off")
    return fig, ax


def box(ax, x, y, w, h, text, color=BLUE, size: float = 9, bold=False, style="round,pad=0.02,rounding_size=0.8"):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle=style, fc=color, ec=EDGE, lw=1))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=size, color=TXT,
            fontweight="bold" if bold else "normal", linespacing=1.25)


def group(ax, x, y, w, h, label):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=1.2", fc="none",
                                ec="#9aa0a6", lw=1, ls=(0, (4, 3))))
    ax.text(x + 1, y + h - 1, label, ha="left", va="top", fontsize=8, color="#5f6368", style="italic")


def arrow(ax, p, q, label=None, rad=0.0, both=False, dy=1.0, size=7.5):
    ax.add_patch(FancyArrowPatch(p, q, arrowstyle="<|-|>" if both else "-|>", mutation_scale=11, lw=1,
                                 color=EDGE, connectionstyle=f"arc3,rad={rad}", shrinkA=2, shrinkB=2))
    if label:
        ax.text((p[0] + q[0]) / 2, (p[1] + q[1]) / 2 + dy, label, ha="center", va="bottom", fontsize=size,
                color="#3c4043")


def chaine_commandement():
    fig, ax = canvas(16, 3.2)
    w, h, y = 27, 17, 9
    xs = [3, 44, 85, 126]
    box(ax, xs[0], y, w, h, "Simulateur de\npropagation\n(SecuFire Action)", GREY, bold=True)
    box(ax, xs[1], y, w, h, "Assistant\n(ce stage)\nsituation chiffrée\n+ doctrine citée", BLUE, bold=True)
    box(ax, xs[2], y, w, h, "Cellule de\nplanification\n(analyste)", PURPLE, bold=True)
    box(ax, xs[3], y, w, h, "COS\n(décision)", GREEN, bold=True)
    arrow(ax, (xs[0] + w, y + h / 2), (xs[1], y + h / 2), "contours\nhoraires")
    arrow(ax, (xs[1] + w, y + h * 0.7), (xs[2], y + h * 0.7), "projet de note,\nconstats, carte", dy=0.6)
    arrow(ax, (xs[2], y + h * 0.3), (xs[1] + w, y + h * 0.3), "questions ciblées", dy=-3.2)
    arrow(ax, (xs[2] + w, y + h / 2), (xs[3], y + h / 2), "note SAOIECL\nvérifiée")
    ax.text(80, 2, "Aide à la décision : l'analyste vérifie et corrige, le COS décide. Le modèle de langage ne calcule "
            "aucun chiffre.", ha="center", fontsize=8, style="italic", color="#5f6368")
    return fig


def gantt():
    last = max(e for _, _, e in GANTT)
    fig, ax = plt.subplots(figsize=(12, 3.2))
    colors = [GREY, BLUE, ORANGE, GREEN]
    for i, (_, s, e) in enumerate(GANTT):
        y = len(GANTT) - 1 - i
        ax.barh(y, e - s + 1, left=s - 1, height=0.55, color=colors[i], edgecolor=EDGE)
    ax.set_yticks(range(len(GANTT)))
    ax.set_yticklabels([n for n, _, _ in reversed(GANTT)], fontsize=9)
    ax.set_xticks([k + 0.5 for k in range(last)])
    ax.set_xticklabels([f"S{k + 1}" for k in range(last)], fontsize=8)
    ax.set_xlim(0, last)
    ax.grid(axis="x", color="#dadce0", lw=0.6)
    ax.set_axisbelow(True)
    ax.set_xlabel("Semaines de stage", fontsize=9)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    fig.tight_layout()
    return fig


def stick(ax, x, y, label):
    ax.add_patch(Circle((x, y + 9), 1.6, fc="white", ec=EDGE, lw=1.2))
    ax.plot([x, x], [y + 7.4, y + 2.5], color=EDGE, lw=1.2)
    ax.plot([x - 3, x + 3], [y + 6, y + 6], color=EDGE, lw=1.2)
    ax.plot([x, x - 2.5], [y + 2.5, y - 1.5], color=EDGE, lw=1.2)
    ax.plot([x, x + 2.5], [y + 2.5, y - 1.5], color=EDGE, lw=1.2)
    ax.text(x, y - 3, label, ha="center", va="top", fontsize=9, fontweight="bold")


def cas_utilisation():
    fig, ax = canvas(13, 9.5)
    ax.add_patch(FancyBboxPatch((28, 3), 72, 88, boxstyle="round,pad=0,rounding_size=1.5", fc="#fafbfc", ec=EDGE))
    ax.text(64, 89, "Assistant de cellule de planification", ha="center", va="top", fontsize=10, fontweight="bold")
    cases = ["Créer / ouvrir un incident", "Construire la situation", "Explorer la chronologie\nsur la carte",
             "Consulter les constats", "Actualiser la météo", "Générer la note SAOIECL",
             "Modifier et exporter la note", "Poser une question ciblée", "Consulter la doctrine applicable"]
    pos = {}
    for i, c in enumerate(cases):
        cy = 80 - i * 8.7
        ax.add_patch(Ellipse((64, cy), 46, 7, fc=BLUE, ec=EDGE, lw=1))
        ax.text(64, cy, c, ha="center", va="center", fontsize=8.5, linespacing=1.1)
        pos[c] = cy
    stick(ax, 12, 44, "Analyste\n(cellule)")
    for cy in pos.values():
        ax.plot([15, 41], [52, cy], color="#80868b", lw=0.7)
    ext = [(118, 72, "Open-Meteo", ["Construire la situation", "Actualiser la météo"]),
           (118, 40, "Ollama\n(modèle local)", ["Générer la note SAOIECL", "Poser une question ciblée"]),
           (118, 14, "COS\n(lecteur)", ["Modifier et exporter la note"])]
    for x, y, name, links in ext:
        if name.startswith("COS"):
            stick(ax, x, y, name)
            anchor = (x - 3, y + 6)
        else:
            box(ax, x - 9, y - 4, 18, 9, "«système»\n" + name, GREY, size=8)
            anchor = (x - 9, y + 0.5)
        for c in links:
            ax.plot([87, anchor[0]], [pos[c], anchor[1]], color="#80868b", lw=0.7)
    return fig


def architecture():
    fig, ax = canvas(16, 9)
    group(ax, 1, 4, 34, 82, "Entrées")
    box(ax, 4, 62, 28, 13, "Contours simulés\n(incident)", GREY)
    box(ax, 4, 38, 28, 17, "Couches du département\n(cache) : relief, combustible,\nOpenStreetMap, graphe routier",
        GREY, size=8)
    box(ax, 4, 15, 28, 13, "Météo horaire\n(Open-Meteo)", GREY)

    group(ax, 39, 4, 54, 82, "Calcul déterministe et testé (code Python)")
    box(ax, 44, 64, 44, 11, "Surface des temps d'arrivée\n+ cinétique du feu")
    box(ax, 44, 44, 44, 13, "7 analyses : exposition, accès, relief,\ncombustible, météo, eau, dangers")
    box(ax, 44, 26, 44, 11, "Objet situation\n(constats : sévérité, échéance, source)", bold=True)
    box(ax, 44, 9, 44, 11, "Règles de déclenchement\n(constat → requête doctrinale)")

    group(ax, 97, 4, 62, 82, "Doctrine, rédaction et restitution")
    box(ax, 101, 9, 26, 13, "Base doctrinale\nlocale (passages\n+ fiches-règles)", ORANGE)
    box(ax, 101, 30, 26, 17, "Modèle de langage\nlocal (Ollama)\nrédige et cite,\nne calcule rien", ORANGE)
    box(ax, 101, 55, 26, 13, "Contrôles : chiffres\net citations", ORANGE, size=8.5)
    box(ax, 131, 50, 25, 25, "Interface\ncarte, constats,\nnote, questions,\ndoctrine", GREEN)
    box(ax, 131, 20, 25, 15, "Exports\nMarkdown, Word", GREEN)

    arrow(ax, (32, 68), (44, 69))
    arrow(ax, (32, 46), (44, 50))
    arrow(ax, (32, 21), (44, 48))
    arrow(ax, (66, 64), (66, 57))
    arrow(ax, (66, 44), (66, 37))
    arrow(ax, (66, 26), (66, 20))
    arrow(ax, (88, 14), (101, 15), "requêtes", dy=0.4)
    arrow(ax, (114, 22), (114, 30), "passages")
    arrow(ax, (88, 31), (101, 38))
    ax.text(93, 29.5, "faits", fontsize=7.5, color="#3c4043")
    arrow(ax, (114, 47), (114, 55))
    arrow(ax, (127, 61), (131, 61))
    arrow(ax, (88, 33), (131, 55), rad=-0.25)
    arrow(ax, (143.5, 50), (143.5, 35))
    return fig


def ingestion():
    fig, ax = canvas(16, 5.4)
    box(ax, 2, 31, 18, 14, "PDF doctrinaux\n+ registre\n(rang, date)", GREY)
    steps = ["Extraction\nmise en page\n(blocs, tableaux)", "Filtrage des\npages inutiles\n(raison notée)",
             "Arbre des\nsections\n(TOC / polices)", "Passages\nétiquetés\n(texte exact)"]
    xs = [26, 50, 74, 98]
    for x, s in zip(xs, steps):
        box(ax, x, 30, 20, 16, s)
    box(ax, 124, 27, 32, 22, "Index hybride\nBM25 + vecteurs\n(Qwen3-Embedding)\n→ recherche du chat", GREEN)
    for a, b in zip([20] + [x + 20 for x in xs], xs + [124]):
        arrow(ax, (a, 38), (b, 38))
    box(ax, 74, 3, 20, 15, "Extraction des\nfiches-règles\n(LLM, JSON)", ORANGE)
    box(ax, 100, 3, 20, 15, "Contrôles code :\ncitation exacte,\nchiffres, termes", ORANGE, size=8.5)
    box(ax, 126, 3, 28, 15, "Revue humaine\nbrouillon → revue\n→ note du feu", GREEN, size=8.5)
    arrow(ax, (84, 30), (84, 18))
    ax.text(85.5, 23, "sections à règles", fontsize=7.5, color="#3c4043", va="center")
    arrow(ax, (94, 10.5), (100, 10.5))
    arrow(ax, (120, 10.5), (126, 10.5))
    ax.text(80, 51, "Hors ligne, une fois par document", ha="center", fontsize=8.5, style="italic", color="#5f6368")
    return fig


def docker():
    fig, ax = canvas(16, 7.5)
    box(ax, 2, 50, 18, 12, "Navigateur\nde l'analyste", GREY)
    group(ax, 26, 4, 132, 70, "Docker Compose (réseau interne)")
    box(ax, 30, 46, 26, 20, "frontend\nnginx : interface\n+ proxy /auth,\n/incidents…\n:8080 → :80", GREEN, size=8.5)
    box(ax, 66, 46, 26, 20, "backend\nFastAPI\nsituation, note,\nquestions\n:8001", BLUE, size=8.5)
    box(ax, 102, 50, 22, 16, "rag\nindex doctrinal\n+ recherche\n:8002", ORANGE, size=8.5)
    box(ax, 66, 10, 26, 18, "db\nPostgreSQL 16\ncomptes utilisateurs\nvolume pgdata", PURPLE, size=8.5)
    box(ax, 128, 30, 26, 20, "ollama\nmodèles de langage\nGPU NVIDIA\nvolume modèles\n:11434", ORANGE, size=8.5)
    box(ax, 102, 10, 22, 14, "./data (incidents,\ncaches) monté\ndans backend", GREY, size=8)
    arrow(ax, (20, 56), (30, 56), "HTTP", dy=0.5)
    arrow(ax, (56, 56), (66, 56))
    arrow(ax, (92, 58), (102, 58))
    arrow(ax, (79, 46), (79, 28))
    arrow(ax, (92, 50), (128, 42))
    arrow(ax, (124, 56), (134, 50))
    arrow(ax, (92, 47), (102, 20))
    return fig


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--png", type=Path)
    args = p.parse_args()
    for name, make in [("chaine-commandement", chaine_commandement), ("gantt", gantt),
                       ("cas-utilisation", cas_utilisation), ("architecture", architecture),
                       ("ingestion", ingestion), ("docker", docker)]:
        fig = make()
        fig.savefig(OUT / f"{name}.pdf", bbox_inches="tight", pad_inches=0.05)
        if args.png:
            args.png.mkdir(parents=True, exist_ok=True)
            fig.savefig(args.png / f"{name}.png", dpi=110, bbox_inches="tight")
        plt.close(fig)
        print("ok", name)


if __name__ == "__main__":
    main()
