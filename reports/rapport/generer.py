"""Génère le rapport PitchGraph depuis les sources et les résultats du dépôt."""
import csv
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.utils import ImageReader
from reportlab.platypus import (
    Image,
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

REPORTS = Path(__file__).resolve().parents[1]
INK = colors.HexColor("#222222")
MUTED = colors.HexColor("#4d4d4d")
BODY = ParagraphStyle("body", fontName="Times-Roman", fontSize=12, leading=16, textColor=INK, spaceAfter=10)
H1 = ParagraphStyle("section", parent=BODY, fontName="Times-Bold", fontSize=17, leading=21, spaceBefore=5, spaceAfter=10,
                    keepWithNext=True)
CAPTION = ParagraphStyle("caption", parent=BODY, fontSize=9, leading=12, textColor=MUTED, alignment=TA_CENTER)
TITLE = ParagraphStyle("title", parent=H1, fontSize=28, leading=34, alignment=TA_CENTER)
COVER = ParagraphStyle("cover", parent=BODY, alignment=TA_CENTER)
AUTHORS = ("Guellaf Nasr eddine", "El baida Ayman", "Bouzadi Badreddine", "Larhlimi Aya")
PAGES = {1, 4, 5, 7, 8, 9, 10, 11}


def figure(path, caption, height=355):
    w, h = ImageReader(str(path)).getSize()
    scale = min(478 / w, height / h)
    return KeepTogether([Image(str(path), w * scale, h * scale), Spacer(1, 7), Paragraph(escape(caption), CAPTION)])


def metrics():
    path = REPORTS.parent / "models/metrics.csv"
    rows = [["Candidat", "RMSE CV", "MAE test", "RMSE test", "R² test"]]
    with path.open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            values = [f"{float(row[key]):.4f}".replace(".", ",") for key in ("cv_rmse_mean", "test_mae", "test_rmse", "test_r2")]
            rows.append([row["model"], *values])
    table = Table(rows, colWidths=[177, 77, 73, 77, 69], repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eeeeee")), ("LINEBELOW", (0, 0), (-1, 0), .5, MUTED),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"), ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7), ("TOPPADDING", (0, 0), (-1, -1), 7),
    ]))
    return [KeepTogether([table, Spacer(1, 7), Paragraph("Tableau 1. Comparaison des six configurations.", CAPTION)])]


def footer(canvas, doc):
    if doc.page == 1:
        return
    width, _ = A4
    canvas.setFillColor(MUTED)
    canvas.setFont("Helvetica", 9)
    canvas.drawCentredString(width / 2, 34, str(doc.page))


def main():
    source = (REPORTS / "rapport/contenu.txt").read_text(encoding="utf-8").splitlines()
    story = [
        Spacer(1, 165), Paragraph("Rapport de projet", COVER),
        Paragraph("PitchGraph", TITLE),
        Paragraph("Analyse des occasions de but en Premier League, saison 2024/25", COVER),
        Spacer(1, 44), Paragraph("<br/>".join(AUTHORS), COVER),
        Paragraph("Cognitive Computing et Graphes de Connaissances", COVER),
    ]
    captions = [
        "Le tableau de bord présente le classement par xG cumulé.",
        "La carte situe les tirs retenus par les filtres.",
        "Exemple d’un tir dont le xG est estimé à 0,226.",
        "Résultats d’une requête dans Streamlit avec NetworkX.",
    ]
    figure_number = 0
    for line in source:
        if line.startswith("# "):
            number = int(line.split()[1].rstrip("."))
            if number in PAGES:
                story.append(PageBreak())
            story.append(Paragraph(escape(line[2:]), H1))
        elif line == "@metrics":
            story.extend(metrics())
        elif line == "@app":
            screenshots = sorted((REPORTS / "figures/app").glob("0[1-4]_*.png"))
            if len(screenshots) != len(captions):
                raise ValueError("Les quatre captures Streamlit sont requises.")
            for index, (path, caption) in enumerate(zip(screenshots, captions)):
                if index == 2:
                    story.append(PageBreak())
                    story.append(Paragraph("10. Application (suite)", H1))
                figure_number += 1
                story.append(figure(path, f"Figure {figure_number}. {caption}", height=225))
                story.append(Spacer(1, 13))
        elif line.startswith("@"):
            path, caption = line[1:].split("|", 1)
            figure_number += 1
            story.append(figure(REPORTS / path, f"Figure {figure_number}. {caption}", height=192 if "figures/graph/" in path else 355))
        elif line == "Références":
            story.append(Paragraph(line, H1))
        elif line:
            story.append(Paragraph(escape(line), BODY))
    document = SimpleDocTemplate(
        str(REPORTS / "rapport.pdf"), pagesize=A4, leftMargin=55, rightMargin=55, topMargin=58, bottomMargin=57,
        title="PitchGraph - Rapport de projet", author=", ".join(AUTHORS),
    )
    document.build(story, onFirstPage=footer, onLaterPages=footer)


if __name__ == "__main__":
    main()
