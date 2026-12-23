"""Render a checked draft to a one-page PDF, adding the contact details the agent never saw."""

import io
from xml.sax.saxutils import escape

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import HRFlowable, KeepTogether, Paragraph, SimpleDocTemplate, Table

from grounded_cv.checks import Block
from grounded_cv.source import Profile, Source

INK, MUTED = HexColor("#1a1a1a"), HexColor("#5f6368")
BODY = ParagraphStyle("body", fontName="Helvetica", fontSize=9.5, leading=13, textColor=INK)
MUTED_RIGHT = ParagraphStyle("right", BODY, textColor=MUTED, alignment=2)
BULLET = ParagraphStyle("bullet", BODY, leftIndent=10, bulletIndent=1)
SECTION = ParagraphStyle("section", BODY, fontName="Helvetica-Bold", fontSize=11, spaceBefore=11, spaceAfter=3)
NAME = ParagraphStyle("name", BODY, fontName="Helvetica-Bold", fontSize=19, leading=24)
MARGIN = 20 * mm


def render(draft: list[Block], source: Source, profile: Profile) -> tuple[bytes, int]:
    """-> (PDF, number of pages)."""
    contact = " · ".join(filter(None, (profile.email, profile.phone, profile.city)))
    story = [
        Paragraph(escape(profile.name), NAME),
        Paragraph(escape(contact), ParagraphStyle("contact", BODY, textColor=MUTED)),
        HRFlowable(width="100%", thickness=0.6, color=MUTED, spaceBefore=6, spaceAfter=0),
    ]
    section = None
    for block in draft:
        entry = source.entries[block.entry]
        part = []
        if entry.section != section:
            section = entry.section
            part.append(Paragraph(escape(section), SECTION))
        title, *details = map(escape, entry.heading)
        row = [Paragraph(f"<b>{title}</b>", BODY), Paragraph(" · ".join(details), MUTED_RIGHT)]
        padding = [("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0)]
        part.append(Table([row], colWidths=["45%", "55%"], style=[*padding, ("BOTTOMPADDING", (0, 0), (-1, -1), 1)]))
        part += [Paragraph(escape(b.text.strip()), BULLET, bulletText="•") for b in block.bullets]
        story.append(KeepTogether(part))

    buffer = io.BytesIO()
    document = SimpleDocTemplate(
        buffer, pagesize=A4, leftMargin=MARGIN, rightMargin=MARGIN, topMargin=MARGIN, bottomMargin=MARGIN,
        title="CV", author=profile.name,
    )  # fmt: skip
    document.build(story)
    return buffer.getvalue(), document.page
