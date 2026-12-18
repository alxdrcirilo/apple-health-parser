from dataclasses import dataclass
from importlib.metadata import version
from io import BytesIO

from fpdf import FPDF

from apple_health_parser.scripts.recap.metrics.definitions import (
    METRIC_DEFINITIONS,
)


@dataclass
class PdfSectionData:
    year: int
    image_data: BytesIO
    box_image_data: BytesIO
    stats_text: str
    quantiles: tuple[float, float, float, float, float]
    # Optional: the web export omits it when the reader has the heatmap hidden
    heatmap_image_data: BytesIO | None = None


# fpdf2 Arial font only supports latin-1
_LATIN1_SAFE_REPLACEMENTS = {
    "—": "-",
    "–": "-",
    "‘": "'",
    "’": "'",
    "“": '"',
    "”": '"',
    "…": "...",
}


def _to_latin1_safe(text: str) -> str:
    """
    Replace common typographic characters that fall outside latin-1 with a
    latin-1-safe equivalent, since fpdf2 core fonts can only render latin-1.

    Args:
        text (str): Text to sanitize

    Returns:
        str: `text` with any known non-latin-1 characters replaced
    """
    for char, replacement in _LATIN1_SAFE_REPLACEMENTS.items():
        text = text.replace(char, replacement)
    return text


class PDF(FPDF):
    def footer(self):
        self.set_y(-15)
        self.set_font("Arial", style="I", size=7)
        self.cell(0, 10, f"Page {self.page_no()}/{{nb}}", align="C")
        self.set_font("Arial", style="", size=7)
        self.set_text_color(100)
        footer_text = (
            f"Generated with **Apple Health Parser** {version('apple-health-parser')}"
        )
        self.cell(0, 10, footer_text, align="R", markdown=True)


def get_recap_report(
    pdf_section_data: dict[str, PdfSectionData],
) -> None:
    """
    Generate a PDF report for the year recap.

    Args:
        pdf_section_data (dict[str, PdfSectionData]): Data for each section of the report, keyed by flag
    """
    pdf = PDF(orientation="P", unit="mm", format="A4")
    pdf.set_author("Apple Health Parser")
    pdf.set_title(
        f"Apple Health Year Recap - {pdf_section_data[next(iter(pdf_section_data))].year}"
    )

    # Text block width
    pdf.set_left_margin(20)
    pdf.set_right_margin(20)
    WIDTH = (pdf.w - pdf.l_margin - pdf.r_margin) * 0.8
    TABLE_WIDTH = WIDTH * 0.8

    for page, (flag, section_data) in enumerate(pdf_section_data.items()):
        metric_metadata = METRIC_DEFINITIONS[flag]

        year, image_data, box_image_data, stats_text, quantiles = (
            section_data.year,
            section_data.image_data,
            section_data.box_image_data,
            section_data.stats_text,
            section_data.quantiles,
        )

        pdf.add_page()

        if page == 0:
            pdf.set_font("Arial", "B", 36)
            pdf.ln(10)
            pdf.cell(10, 10, "Year Recap")
            pdf.ln(14)
            pdf.set_font("Arial", "B", 24)
            pdf.cell(10, 10, f"{year}")
            # Title gets a page of its own: with the heatmap added, a metric no longer
            # fits alongside it
            pdf.add_page()

        pdf.set_font("Arial", "B", 18)
        pdf.cell(0, 10, _to_latin1_safe(metric_metadata.name))
        # Must match the cell height above: cell() does not advance y itself, so a
        # smaller value puts the description's top border through the title
        pdf.ln(10)

        metric_desc = _to_latin1_safe(metric_metadata.description)
        pdf.set_font("Arial", "I", 9)
        pdf.set_text_color(120)
        pdf.multi_cell(WIDTH, 5, metric_desc, border="T", padding=2)
        pdf.ln(6)

        pdf.image(image_data, w=WIDTH, keep_aspect_ratio=True)
        pdf.ln(6)

        pdf.set_font("Arial", size=9)
        pdf.set_text_color(1)
        pdf.multi_cell(WIDTH, 5, _to_latin1_safe(stats_text), markdown=True)
        pdf.ln(4)

        pdf.image(box_image_data, w=WIDTH, keep_aspect_ratio=True)
        pdf.ln(6)

        if section_data.heatmap_image_data is not None:
            pdf.image(
                section_data.heatmap_image_data, w=WIDTH, keep_aspect_ratio=True
            )
            pdf.ln(4)

        q_min, q1, q2, q3, q_max = quantiles
        unit = _to_latin1_safe(metric_metadata.unit)
        # One row of values under one row of headings: the unit moves to the caption,
        # since repeating it in five narrow columns does not fit
        table_data = (
            ("Min", "Q1", "Median", "Q3", "Max"),
            (
                f"{q_min:.2f}",
                f"{q1:.2f}",
                f"{q2:.2f}",
                f"{q3:.2f}",
                f"{q_max:.2f}",
            ),
        )

        # Keep the caption and the table itself together rather than letting the
        # page break fall between them (caption plus a heading and a value row)
        if pdf.will_page_break(25):
            pdf.add_page()

        pdf.set_font("Arial", size=7)
        pdf.set_text_color(60)
        pdf.set_draw_color(60)
        pdf.multi_cell(
            TABLE_WIDTH,
            5,
            text=f"__Table__ - Five-number summary ({unit})",
            border="B",
            align="C",
            padding=2,
            markdown=True,
        )
        pdf.ln(4)
        pdf.set_font("Arial", size=9)
        pdf.set_text_color(1)
        pdf.set_draw_color(1)
        with pdf.table(
            align="LEFT",
            width=TABLE_WIDTH,
            borders_layout="SINGLE_TOP_LINE",
            text_align="CENTER",
        ) as table:
            for data_row in table_data:
                row = table.row()
                for datum in data_row:
                    row.cell(datum)

        # Reset font color
        pdf.set_text_color(1)

    pdf.output("report.pdf")
