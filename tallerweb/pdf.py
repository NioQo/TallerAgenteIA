import os
from html import escape
from io import BytesIO
from pathlib import Path

from django.conf import settings
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    Image,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from tallerweb import identity


ACCENT = colors.HexColor("#d62828")
INK = colors.HexColor("#20252b")
MUTED = colors.HexColor("#5c626a")
MONTHS = (
    "enero", "febrero", "marzo", "abril", "mayo", "junio",
    "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
)
SIGNATURE_ENV = "TALLER_SIGNATURE_PATH"
BARLOW_FONT = "FTMotorsBarlow"
BARLOW_FONT_PATH = (
    Path(settings.BASE_DIR) / "tallerweb" / "static" / "tallerweb" / "fonts"
    / "BarlowCondensed-SemiBoldItalic.ttf"
)

if BARLOW_FONT_PATH.is_file():
    try:
        pdfmetrics.registerFont(TTFont(BARLOW_FONT, str(BARLOW_FONT_PATH)))
    except (OSError, ValueError):
        pass


def _date_in_spanish(value):
    return f"{value.day} de {MONTHS[value.month - 1]} de {value.year}"


def _money(value):
    return f"ARS {value:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _paragraph(value, style):
    return Paragraph(escape(str(value)).replace("\n", "<br/>"), style)


def _signature_reader():
    configured_path = os.environ.get(SIGNATURE_ENV, "").strip()
    if not configured_path:
        return None
    try:
        path = Path(configured_path).expanduser().resolve()
        protected_paths = (
            Path(settings.BASE_DIR).resolve(),
            Path(settings.MEDIA_ROOT).resolve(),
        )
        if any(path.is_relative_to(root) for root in protected_paths):
            return None
        reader = ImageReader(str(path))
        reader.getSize()
        return reader
    except (OSError, ValueError, TypeError):
        return None


def _logo_flowable(max_width=62 * mm, max_height=20 * mm):
    """Return the PDF logo image, or None to fall back to the text logo."""
    if not identity.PDF_LOGO_STATIC_PATH:
        return None
    path = Path(settings.BASE_DIR) / "tallerweb" / "static" / identity.PDF_LOGO_STATIC_PATH
    try:
        width, height = ImageReader(str(path)).getSize()
    except (OSError, ValueError, TypeError):
        return None
    scale = min(max_width / width, max_height / height)
    logo = Image(str(path), width=width * scale, height=height * scale)
    logo.hAlign = "LEFT"
    return logo


def _draw_footer(canvas, doc, signature):
    canvas.saveState()
    left = doc.leftMargin
    right = A4[0] - doc.rightMargin
    footer_top = 31 * mm
    canvas.setStrokeColor(colors.HexColor("#c9cdd1"))
    canvas.setLineWidth(0.6)
    canvas.line(left, footer_top, right, footer_top)

    signature_y = 32 * mm
    signature_width = 42 * mm
    signature_height = 14 * mm
    if signature:
        try:
            width, height = signature.getSize()
            scale = min(signature_width / width, signature_height / height)
            canvas.drawImage(
                signature, left, signature_y,
                width=width * scale, height=height * scale,
                preserveAspectRatio=True, mask="auto",
            )
        except (OSError, ValueError, TypeError):
            signature = None
    if signature is None:
        canvas.setStrokeColor(INK)
        canvas.line(left, signature_y + 3 * mm, left + signature_width, signature_y + 3 * mm)
    canvas.setFont("Helvetica", 7)
    canvas.setFillColor(MUTED)
    canvas.drawString(left + signature_width + 2 * mm, signature_y + 3 * mm, "Firma")

    canvas.setFillColor(INK)
    canvas.setFont("Helvetica-Bold", 9)
    canvas.drawString(left, 27 * mm, identity.TITULAR)
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(MUTED)
    canvas.drawString(left, 22 * mm, f"CUIT {identity.CUIT}")
    canvas.drawString(left, 17 * mm, identity.ADDRESS)
    canvas.drawString(left, 12 * mm, f"Tel. {identity.PHONE}")
    canvas.restoreState()


def budget_pdf(budget):
    """Render a new budget snapshot as a professional, printable A4 PDF."""
    output = BytesIO()
    doc = SimpleDocTemplate(
        output,
        pagesize=A4,
        rightMargin=18 * mm,
        leftMargin=18 * mm,
        topMargin=17 * mm,
        bottomMargin=43 * mm,
        title=f"Presupuesto {budget.number}",
        author=identity.NAME,
    )
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(
        name="WorkshopLogo", parent=styles["Heading1"], fontName=BARLOW_FONT
        if BARLOW_FONT in pdfmetrics.getRegisteredFontNames() else "Helvetica-BoldOblique",
        fontSize=25, leading=27, textColor=ACCENT, spaceAfter=0,
    ))
    styles.add(ParagraphStyle(
        name="WorkshopMeta", parent=styles["Normal"], fontSize=8, leading=11,
        textColor=MUTED,
    ))
    styles.add(ParagraphStyle(
        name="DocumentTitle", parent=styles["Heading1"], fontSize=19, leading=22,
        alignment=TA_RIGHT, textColor=INK, spaceAfter=2 * mm,
    ))
    styles.add(ParagraphStyle(
        name="SmallRight", parent=styles["Normal"], fontSize=8, leading=11,
        alignment=TA_RIGHT, textColor=MUTED,
    ))
    styles.add(ParagraphStyle(
        name="NoticeBox", parent=styles["Normal"], fontSize=8, leading=10,
        alignment=TA_CENTER, textColor=INK,
    ))
    styles.add(ParagraphStyle(
        name="BodyCompact", parent=styles["BodyText"], fontSize=9, leading=13,
        textColor=INK, spaceAfter=1.5 * mm,
    ))
    styles.add(ParagraphStyle(
        name="TableHeader", parent=styles["BodyText"], fontSize=7.5, leading=9,
        textColor=colors.white, alignment=TA_LEFT,
    ))
    styles.add(ParagraphStyle(
        name="TableCell", parent=styles["BodyText"], fontSize=8, leading=10,
        textColor=INK,
    ))
    styles.add(ParagraphStyle(
        name="TableRight", parent=styles["TableCell"], alignment=TA_RIGHT,
    ))
    styles.add(ParagraphStyle(
        name="TotalLabel", parent=styles["TableCell"], fontName="Helvetica-Bold",
        alignment=TA_RIGHT, textColor=colors.white,
    ))
    styles.add(ParagraphStyle(
        name="TotalValue", parent=styles["TableCell"], fontName="Helvetica-Bold",
        alignment=TA_RIGHT, textColor=colors.white,
    ))

    left_brand = [
        _logo_flowable() or _paragraph(identity.LOGO_TEXT, styles["WorkshopLogo"]),
        _paragraph(identity.TAGLINE, styles["WorkshopMeta"]),
    ]
    document_notice = Table(
        [[
            _paragraph("X", styles["NoticeBox"]),
            _paragraph("DOCUMENTO NO VÁLIDO COMO FACTURA", styles["SmallRight"]),
        ]],
        colWidths=[8 * mm, 91 * mm],
        hAlign="RIGHT",
    )
    document_notice.setStyle(TableStyle([
        ("BOX", (0, 0), (0, 0), 0.7, INK),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ALIGN", (0, 0), (0, 0), "CENTER"),
        ("LEFTPADDING", (0, 0), (-1, -1), 2),
        ("RIGHTPADDING", (0, 0), (-1, -1), 2),
        ("TOPPADDING", (0, 0), (-1, -1), 2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
    ]))
    right_title = [
        _paragraph("PRESUPUESTO", styles["DocumentTitle"]),
        document_notice,
        _paragraph(
            f"Nro. {escape(str(budget.number))}  |  Versión {budget.version}",
            styles["SmallRight"],
        ),
        _paragraph(
            f"Pilar, {_date_in_spanish(budget.created_at.date())}",
            styles["SmallRight"],
        ),
    ]
    header = Table(
        [[left_brand, right_title]],
        colWidths=[75 * mm, 99 * mm],
        hAlign="LEFT",
    )
    header.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ALIGN", (1, 0), (1, 0), "RIGHT"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
    ]))

    story = [header, Spacer(1, 8 * mm)]
    customer_lines = [_paragraph(budget.vehicle.customer_name, styles["BodyCompact"])]
    if budget.vehicle.customer_address:
        customer_lines.append(_paragraph(budget.vehicle.customer_address, styles["BodyCompact"]))
    if budget.vehicle.customer_cuit:
        customer_lines.append(_paragraph(f"CUIT: {budget.vehicle.customer_cuit}", styles["BodyCompact"]))
    customer_lines.append(_paragraph("Referencia: Mecánica", styles["BodyCompact"]))
    story.extend(customer_lines)
    story.extend([
        Spacer(1, 2 * mm),
        _paragraph(
            "De nuestra mayor consideración: Por la presente tenemos el agrado de "
            "presupuestar los siguientes trabajos solicitados por Usted, según el "
            "siguiente detalle:",
            styles["BodyCompact"],
        ),
        Spacer(1, 1 * mm),
        Paragraph(f"<b>Trabajo:</b> {escape(budget.description)}", styles["BodyCompact"]),
    ])
    vehicle_text = (
        f"<b>Vehículo:</b> {escape(budget.vehicle.plate)} · "
        f"{escape(budget.vehicle.make)} {escape(budget.vehicle.model)}"
    )
    if budget.vehicle.color:
        vehicle_text += f" · Color: {escape(budget.vehicle.color)}"
    story.extend([
        Paragraph(vehicle_text, styles["BodyCompact"]),
        Spacer(1, 3 * mm),
    ])

    headers = ("Repuesto", "Cant.", "Precio unit.", "Importe", "Observaciones")
    rows = [[_paragraph(value, styles["TableHeader"]) for value in headers]]
    for repuesto in budget.items.all():
        rows.append([
            _paragraph(repuesto.description, styles["TableCell"]),
            _paragraph(str(repuesto.quantity), styles["TableRight"]),
            _paragraph(_money(repuesto.unit_price), styles["TableRight"]),
            _paragraph(_money(repuesto.subtotal), styles["TableRight"]),
            _paragraph(repuesto.observation, styles["TableCell"]) if repuesto.observation else "",
        ])
    rows.append([
        _paragraph("Mano de obra", styles["TableCell"]),
        "",
        "",
        _paragraph(_money(budget.labor_amount), styles["TableRight"]),
        _paragraph(budget.labor_observation, styles["TableCell"])
        if budget.labor_observation else "",
    ])
    rows.append([
        "", "", "",
        _paragraph("TOTAL ARS", styles["TotalLabel"]),
        _paragraph(_money(budget.total), styles["TotalValue"]),
    ])
    table = Table(
        rows,
        colWidths=[42 * mm, 13 * mm, 31 * mm, 31 * mm, 57 * mm],
        repeatRows=1,
        hAlign="LEFT",
        splitByRow=1,
    )
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), INK),
        ("BACKGROUND", (0, -1), (-1, -1), ACCENT),
        ("GRID", (0, 0), (-1, -2), 0.35, colors.HexColor("#d6d9dc")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ALIGN", (1, 1), (3, -1), "RIGHT"),
        ("SPAN", (0, -1), (2, -1)),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(table)

    signature = _signature_reader()
    doc.build(
        story,
        onFirstPage=lambda canvas, page_doc: _draw_footer(canvas, page_doc, signature),
        onLaterPages=lambda canvas, page_doc: _draw_footer(canvas, page_doc, signature),
    )
    return output.getvalue()
