from pathlib import Path

from fpdf import FPDF

from sources.base import TrackMetadata


def generate_pdf(text: str, meta: TrackMetadata, output_path: Path) -> None:
    """Generate a lyrics PDF with song title at top and lyrics as body text."""
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    # Title
    pdf.set_font("Helvetica", "B", 18)
    pdf.cell(0, 12, meta.title, new_x="LMARGIN", new_y="NEXT", align="C")

    # Artist (if available)
    if meta.artist:
        pdf.set_font("Helvetica", "I", 12)
        pdf.cell(0, 8, meta.artist, new_x="LMARGIN", new_y="NEXT", align="C")

    pdf.ln(8)

    # Lyrics body
    pdf.set_font("Helvetica", "", 11)
    pdf.multi_cell(0, 6, text)

    pdf.output(str(output_path))
