from pathlib import Path

from fpdf import FPDF

from sources.base import TrackMetadata


def _latin1_safe(text: str) -> str:
    """Strip characters outside Latin-1 range so Helvetica doesn't crash.
    Unicode font support is a Phase 3 concern — for now just drop the symbols."""
    return "".join(c if ord(c) < 256 else "" for c in text)


def generate_pdf(text: str, meta: TrackMetadata, output_path: Path) -> None:
    """Generate a lyrics PDF with song title at top and lyrics as body text."""
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    # Title
    pdf.set_font("Helvetica", "B", 18)
    pdf.cell(0, 12, _latin1_safe(meta.title), new_x="LMARGIN", new_y="NEXT", align="C")

    # Artist (if available)
    if meta.artist:
        pdf.set_font("Helvetica", "I", 12)
        pdf.cell(0, 8, _latin1_safe(meta.artist), new_x="LMARGIN", new_y="NEXT", align="C")

    pdf.ln(8)

    # Lyrics body
    pdf.set_font("Helvetica", "", 11)
    pdf.multi_cell(0, 6, _latin1_safe(text))

    pdf.output(str(output_path))
