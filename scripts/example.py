from pathlib import Path

from reportlab.lib.colors import HexColor
from reportlab.pdfgen.canvas import Canvas

root = Path(__file__).resolve().parents[1] / "examples"
pdf = Canvas(str(root / "repair.pdf"), invariant=True)
pdf.setTitle("Synthetic repair invoice")
pdf.setFillColor(HexColor("#172c4a"))
pdf.rect(0, 710, 600, 150, fill=True, stroke=False)
pdf.setFillColorRGB(1, 1, 1)
pdf.setFont("Helvetica-Bold", 22)
pdf.drawString(45, 765, "North Garage   /   Repair invoice")
pdf.setFillColor(HexColor("#172c4a"))
pdf.setFont("Helvetica", 15)
for i, line in enumerate((root / "repair.txt").read_text().splitlines()):
    pdf.drawString(45, 650 - i * 35, line)
pdf.setFont("Helvetica", 11)
pdf.drawString(45, 400, "Synthetic motor claim. Amount in INR. For demonstration only.")
pdf.save()
