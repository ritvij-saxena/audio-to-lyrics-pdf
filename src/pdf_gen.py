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


def _reset_x(pdf: FPDF) -> None:
    """Reset x to left margin after multi_cell.

    fpdf2 leaves x at the end of the last rendered line, which can be at the
    right margin for text that fills a line exactly. Subsequent multi_cell(0, ...)
    calls compute effective_width = page_width - right_margin - x, which becomes
    zero or negative — causing FPDFException: Not enough horizontal space.
    """
    pdf.set_x(pdf.l_margin)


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
    _reset_x(pdf)

    # Artist — centered, regular, 11pt (omitted if empty string)
    if meta.artist:
        pdf.set_font("NotoSans", "", 11)
        pdf.multi_cell(0, 9, meta.artist, align="C")
        _reset_x(pdf)

    pdf.ln(8)

    # Lyrics body — 12pt, multi_cell honors \n line breaks from whisper output
    pdf.set_font("NotoSans", "", 12)
    pdf.multi_cell(0, 7, text)

    pdf.output(str(output_path))


def generate_combined_pdf(
    songs: list[tuple[TrackMetadata, str]],
    output_path: Path,
) -> None:
    """Build a single PDF containing all songs with section dividers.

    Each song starts on a new page. A track label and horizontal divider
    appear before each song's title block. Colours are reset explicitly
    before each song — fpdf2 does not auto-restore draw/text colours across
    add_page() calls.
    """
    pdf = _LyricsPDF()
    pdf.alias_nb_pages()
    pdf.set_auto_page_break(auto=True, margin=20)
    pdf.set_margins(left=25, top=25, right=25)
    pdf.add_font("NotoSans", "", NOTO_REGULAR)
    pdf.add_font("NotoSans", "B", NOTO_BOLD)

    total = len(songs)
    for i, (meta, text) in enumerate(songs):
        pdf.add_page()

        # Track number label — right-aligned, grey, small
        pdf.set_text_color(150, 150, 150)
        pdf.set_font("NotoSans", "", 9)
        pdf.cell(0, 8, f"Track {i + 1} of {total}", align="R")
        pdf.ln(2)

        # Horizontal divider line
        pdf.set_draw_color(200)       # light grey (grayscale shorthand)
        pdf.set_line_width(0.5)
        left_margin = 25
        right_x = pdf.w - 25          # mirror of left margin
        pdf.line(x1=left_margin, y1=pdf.get_y(), x2=right_x, y2=pdf.get_y())
        pdf.ln(6)

        # Title block — reset text colour, adaptive font size
        pdf.set_text_color(0)
        title = meta.title
        title_size = 18 if len(title) <= 50 else 14 if len(title) <= 80 else 11
        pdf.set_font("NotoSans", "B", title_size)
        pdf.multi_cell(0, title_size * 0.8, title, align="C")
        _reset_x(pdf)

        # Artist (omit if empty)
        if meta.artist:
            pdf.set_font("NotoSans", "", 11)
            pdf.multi_cell(0, 9, meta.artist, align="C")
            _reset_x(pdf)

        pdf.ln(8)

        # Lyrics body
        pdf.set_font("NotoSans", "", 12)
        pdf.multi_cell(0, 7, text)

    pdf.output(str(output_path))
