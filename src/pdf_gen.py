from pathlib import Path

from fpdf import FPDF

from sources.base import TrackMetadata

NOTO_REGULAR = "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf"
NOTO_BOLD = "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf"


class _LyricsPDF(FPDF):
    def footer(self):
        self.set_y(-15)
        self.set_font("NotoSans", "", 9)
        self.cell(0, 10, f"Page {self.page_no()}/{{nb}}", align="C")


def generate_pdf(text: str, meta: TrackMetadata, output_path: Path) -> None:
    """Generate a print-ready lyrics PDF with Unicode font, margins, and page numbers."""
    pdf = _LyricsPDF()
    pdf.alias_nb_pages()                          # must precede add_page()
    pdf.set_auto_page_break(auto=True, margin=20) # reserve space for footer
    pdf.set_margins(left=25, top=25, right=25)    # ~1 inch, print-safe

    pdf.add_font("NotoSans", "", NOTO_REGULAR)
    pdf.add_font("NotoSans", "B", NOTO_BOLD)

    pdf.add_page()

    # Title block — shrink font for long titles so they fit on one line
    title = meta.title
    title_size = 18 if len(title) <= 50 else 14 if len(title) <= 80 else 11
    pdf.set_font("NotoSans", "B", title_size)
    pdf.multi_cell(0, title_size * 0.8, title, align="C")

    # Artist — centered, regular, 11pt (omitted if empty string)
    if meta.artist:
        pdf.set_font("NotoSans", "", 11)
        pdf.multi_cell(0, 9, meta.artist, align="C")

    pdf.ln(8)

    # Lyrics body — 12pt, multi_cell honors \n line breaks from whisper output
    pdf.set_font("NotoSans", "", 12)
    pdf.multi_cell(0, 7, text)

    pdf.output(str(output_path))
